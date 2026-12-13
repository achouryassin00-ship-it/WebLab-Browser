"""Cache HTTP pédagogique complet (HIT, MISS, Expiré, Revalidation 304/200, max-age, no-cache, no-store, Expires)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime
import threading
import time
from typing import Any

from weblab.models.network_models import CacheEntry, HttpResponseData
from weblab.storage.database import DatabaseManager


def parse_http_date(date_str: str | None) -> float | None:
    if not date_str:
        return None
    try:
        dt = parsedate_to_datetime(date_str.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def parse_cache_control(header_val: str | None) -> dict[str, str | bool]:
    """Extrait les directives d'un en-tête Cache-Control (ex: 'public, max-age=3600, no-cache')."""
    directives: dict[str, str | bool] = {}
    if not header_val:
        return directives
    for part in header_val.split(","):
        token = part.strip()
        if not token:
            continue
        if "=" in token:
            k, v = token.split("=", 1)
            directives[k.strip().lower()] = v.strip().strip('"')
        else:
            directives[token.lower()] = True
    return directives


def get_header_ci(headers: dict[str, str], target_key: str) -> str | None:
    low = target_key.lower()
    for k, v in headers.items():
        if k.lower() == low:
            return v
    return None


@dataclass
class CacheLookupDecision:
    status: str  # "HIT", "MISS", "REVALIDATE", "BYPASS"
    entry: CacheEntry | None = None
    conditional_headers: dict[str, str] | None = None
    reason: str = ""


class HttpCacheManager:
    """
    Cache HTTP personnalisé indépendant du cache interne de Chromium.
    Gère aussi bien le cache local du navigateur/labo que le cache partagé du Proxy.
    """

    def __init__(
        self,
        db: DatabaseManager | None = None,
        name: str = "Cache HTTP Client",
        default_ttl_seconds: int | None = 300,
        persist_to_db: bool = True,
    ) -> None:
        self.db = db if persist_to_db else None
        self.name = name
        self.default_ttl_seconds = default_ttl_seconds
        self.enabled = True
        self._lock = threading.RLock()
        self._entries: dict[str, CacheEntry] = {}

        # Compteurs statistiques 100 % réels
        self.hits = 0
        self.misses = 0
        self.revalidations_304 = 0
        self.revalidations_200 = 0
        self.no_store_skips = 0
        self.total_bytes_saved = 0

        if self.db is not None:
            self._load_from_db()

    def _load_from_db(self) -> None:
        if self.db is None:
            return
        for row in self.db.load_cache_entries():
            entry = CacheEntry(
                cache_key=row["cache_key"],
                url=row["url"],
                method=row["method"],
                status_code=row["status_code"],
                reason_phrase=row["reason_phrase"],
                headers=row["headers"],
                body=bytes(row["body"]),
                stored_at=row["stored_at"],
                expires_at=row["expires_at"],
                max_age=row["max_age"],
                etag=row["etag"],
                last_modified=row["last_modified"],
                no_cache=bool(row["no_cache"]),
                no_store=bool(row["no_store"]),
                hit_count=row["hit_count"],
                bytes_saved=row["bytes_saved"],
                manually_expired=bool(row["manually_expired"]),
            )
            self._entries[entry.cache_key] = entry
            self.total_bytes_saved += entry.bytes_saved

    @staticmethod
    def make_key(method: str, url: str) -> str:
        return f"{method.upper()} {url.strip()}"

    def lookup(self, method: str, url: str, request_headers: dict[str, str] | None = None) -> CacheLookupDecision:
        """Évalue si une requête peut être servie depuis le cache (HIT), revalidée (REVALIDATE) ou transmise (MISS/BYPASS)."""
        if not self.enabled:
            return CacheLookupDecision(status="BYPASS", reason="Cache HTTP désactivé.")

        m = method.upper()
        if m not in ("GET", "HEAD"):
            return CacheLookupDecision(status="BYPASS", reason=f"La méthode {m} n'est pas cachable.")

        req_hdrs = request_headers or {}
        req_cc = parse_cache_control(get_header_ci(req_hdrs, "Cache-Control"))
        req_pragma = (get_header_ci(req_hdrs, "Pragma") or "").lower()

        if req_cc.get("no-store"):
            self.no_store_skips += 1
            return CacheLookupDecision(status="BYPASS", reason="Requête avec Cache-Control: no-store.")

        key = self.make_key("GET", url)  # HEAD peut exploiter les métadonnées d'un GET en cache
        now = time.time()

        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self.misses += 1
                return CacheLookupDecision(
                    status="MISS",
                    reason="Ressource absente du cache (Cache MISS).",
                )

            force_revalidate = (
                bool(req_cc.get("no-cache"))
                or req_cc.get("max-age") == "0"
                or "no-cache" in req_pragma
                or entry.no_cache
                or entry.manually_expired
            )

            if not force_revalidate and entry.is_fresh(now):
                self.hits += 1
                saved = len(entry.body) if m == "GET" else 0
                entry.hit_count += 1
                entry.bytes_saved += saved
                self.total_bytes_saved += saved
                self._persist_entry(entry)
                return CacheLookupDecision(
                    status="HIT",
                    entry=entry,
                    reason=f"Cache HIT — ressource fraîche ({entry.remaining_seconds(now):.0f}s restantes).",
                )

            # L'entrée est expirée ou marquée no-cache : construire une requête GET conditionnelle !
            cond: dict[str, str] = {}
            if entry.last_modified:
                cond["If-Modified-Since"] = entry.last_modified
            if entry.etag:
                cond["If-None-Match"] = entry.etag

            if cond:
                why = "expirée manuellement" if entry.manually_expired else (
                    "directive no-cache" if (entry.no_cache or force_revalidate) else "durée de validité écoulée"
                )
                return CacheLookupDecision(
                    status="REVALIDATE",
                    entry=entry,
                    conditional_headers=cond,
                    reason=f"Cache expiré ({why}) — Revalidation conditionnelle auprès du serveur.",
                )

            # Expirée sans ETag ni Last-Modified => nouveau MISS complet
            self.misses += 1
            return CacheLookupDecision(
                status="MISS",
                entry=entry,
                reason="Entrée expirée sans validateur (ETag/Last-Modified) — Rechargement complet.",
            )

    def build_cached_response(self, entry: CacheEntry, method: str = "GET") -> HttpResponseData:
        headers = dict(entry.headers)
        headers["X-WebLab-Cache"] = "HIT"
        body = b"" if method.upper() == "HEAD" else entry.body
        raw_hdrs = f"HTTP/1.1 {entry.status_code} {entry.reason_phrase}\r\n" + "".join(
            f"{k}: {v}\r\n" for k, v in headers.items()
        )
        return HttpResponseData(
            http_version="HTTP/1.1",
            status_code=entry.status_code,
            reason_phrase=entry.reason_phrase,
            headers=headers,
            body=body,
            raw_wire_headers=raw_hdrs,
            from_cache=True,
            cache_status="HIT",
            bytes_saved=len(body),
            elapsed_ms=0.2,
        )

    def handle_server_response(
        self,
        method: str,
        url: str,
        request_headers: dict[str, str],
        response: HttpResponseData,
        previous_entry: CacheEntry | None = None,
    ) -> HttpResponseData:
        """Met à jour le cache après réception de la réponse du serveur (200 OK ou 304 Not Modified)."""
        if not self.enabled or method.upper() not in ("GET", "HEAD"):
            return response

        req_cc = parse_cache_control(get_header_ci(request_headers, "Cache-Control"))
        resp_cc = parse_cache_control(get_header_ci(response.headers, "Cache-Control"))

        if req_cc.get("no-store") or resp_cc.get("no-store"):
            with self._lock:
                self.no_store_skips += 1
            response.cache_status = "NO_STORE"
            return response

        key = self.make_key("GET", url)
        now = time.time()

        # Cas 1 : 304 Not Modified suite à une revalidation
        if response.status_code == 304 and previous_entry is not None:
            with self._lock:
                self.revalidations_304 += 1
                saved = len(previous_entry.body) if method.upper() == "GET" else 0
                previous_entry.hit_count += 1
                previous_entry.bytes_saved += saved
                self.total_bytes_saved += saved

                # Mettre à jour les en-têtes de fraîcheur reçus dans le 304
                merged_headers = dict(previous_entry.headers)
                for k, v in response.headers.items():
                    if k.lower() in ("date", "cache-control", "expires", "etag", "last-modified"):
                        merged_headers[k] = v

                max_age, expires_at, no_cache = self._compute_freshness(merged_headers, now)
                previous_entry.headers = merged_headers
                previous_entry.stored_at = now
                previous_entry.max_age = max_age
                previous_entry.expires_at = expires_at
                previous_entry.no_cache = no_cache
                previous_entry.manually_expired = False
                new_etag = get_header_ci(merged_headers, "ETag")
                if new_etag:
                    previous_entry.etag = new_etag

                self._entries[key] = previous_entry
                self._persist_entry(previous_entry)

            # Le code HTTP observé sur le réseau reste fidèlement 304 Not Modified,
            # et on fournit le corps récupéré du cache local !
            response.body = b"" if method.upper() == "HEAD" else previous_entry.body
            response.from_cache = True
            response.cache_status = "REVALIDATED_304"
            response.bytes_saved = saved
            return response

        # Cas 2 : 200 OK (MISS initial ou ressource modifiée sur le serveur)
        if response.status_code == 200 and method.upper() == "GET":
            max_age, expires_at, no_cache = self._compute_freshness(response.headers, now)
            etag = get_header_ci(response.headers, "ETag")
            last_mod = get_header_ci(response.headers, "Last-Modified")

            entry = CacheEntry(
                cache_key=key,
                url=url,
                method="GET",
                status_code=response.status_code,
                reason_phrase=response.reason_phrase,
                headers=dict(response.headers),
                body=response.body,
                stored_at=now,
                expires_at=expires_at,
                max_age=max_age,
                etag=etag,
                last_modified=last_mod,
                no_cache=no_cache,
                no_store=False,
                hit_count=0,
                bytes_saved=0,
                manually_expired=False,
            )
            with self._lock:
                if previous_entry is not None:
                    self.revalidations_200 += 1
                    response.cache_status = "MODIFIED_200"
                else:
                    response.cache_status = "MISS"
                self._entries[key] = entry
                self._persist_entry(entry)

        return response

    def _compute_freshness(
        self, headers: dict[str, str], now: float
    ) -> tuple[int | None, float | None, bool]:
        cc = parse_cache_control(get_header_ci(headers, "Cache-Control"))
        pragma = (get_header_ci(headers, "Pragma") or "").lower()
        no_cache = bool(cc.get("no-cache")) or "no-cache" in pragma

        max_age: int | None = None
        expires_at: float | None = None

        if "max-age" in cc and isinstance(cc["max-age"], str):
            try:
                max_age = int(cc["max-age"])
                expires_at = now + max_age
            except ValueError:
                pass

        if expires_at is None:
            exp_hdr = get_header_ci(headers, "Expires")
            exp_ts = parse_http_date(exp_hdr)
            if exp_ts is not None:
                expires_at = exp_ts

        if expires_at is None and not no_cache and self.default_ttl_seconds is not None:
            expires_at = now + self.default_ttl_seconds

        return max_age, expires_at, no_cache

    def _persist_entry(self, entry: CacheEntry) -> None:
        if self.db is None:
            return
        self.db.save_cache_entry(
            {
                "cache_key": entry.cache_key,
                "url": entry.url,
                "method": entry.method,
                "status_code": entry.status_code,
                "reason_phrase": entry.reason_phrase,
                "headers": entry.headers,
                "body": entry.body,
                "stored_at": entry.stored_at,
                "expires_at": entry.expires_at,
                "max_age": entry.max_age,
                "etag": entry.etag,
                "last_modified": entry.last_modified,
                "no_cache": entry.no_cache,
                "no_store": entry.no_store,
                "hit_count": entry.hit_count,
                "bytes_saved": entry.bytes_saved,
                "manually_expired": entry.manually_expired,
            }
        )

    # --- Opérations manuelles (UI & Scénarios) ---
    def list_entries(self) -> list[CacheEntry]:
        with self._lock:
            return sorted(self._entries.values(), key=lambda e: e.stored_at, reverse=True)

    def get_entry(self, cache_key: str) -> CacheEntry | None:
        with self._lock:
            return self._entries.get(cache_key)

    def expire_entry_manually(self, cache_key: str) -> bool:
        with self._lock:
            entry = self._entries.get(cache_key)
            if entry is None:
                return False
            entry.manually_expired = True
            entry.expires_at = time.time() - 1.0
            self._persist_entry(entry)
            return True

    def expire_all_manually(self) -> int:
        count = 0
        with self._lock:
            now = time.time()
            for entry in self._entries.values():
                entry.manually_expired = True
                entry.expires_at = now - 1.0
                self._persist_entry(entry)
                count += 1
        return count

    def delete_entry(self, cache_key: str) -> bool:
        with self._lock:
            removed = self._entries.pop(cache_key, None) is not None
            if self.db is not None:
                self.db.delete_cache_entry(cache_key)
            return removed

    def clear_all(self) -> None:
        with self._lock:
            self._entries.clear()
            if self.db is not None:
                self.db.clear_cache_entries()

    def reset_stats(self) -> None:
        with self._lock:
            self.hits = 0
            self.misses = 0
            self.revalidations_304 = 0
            self.revalidations_200 = 0
            self.no_store_skips = 0
            self.total_bytes_saved = 0

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            total_lookups = self.hits + self.misses + self.revalidations_304 + self.revalidations_200
            effective_hits = self.hits + self.revalidations_304
            hit_rate = round((effective_hits / total_lookups) * 100.0, 1) if total_lookups > 0 else 0.0
            total_stored_bytes = sum(len(e.body) for e in self._entries.values())
            return {
                "name": self.name,
                "enabled": self.enabled,
                "entries_count": len(self._entries),
                "stored_bytes": total_stored_bytes,
                "hits": self.hits,
                "misses": self.misses,
                "revalidations_304": self.revalidations_304,
                "revalidations_200": self.revalidations_200,
                "no_store_skips": self.no_store_skips,
                "total_bytes_saved": self.total_bytes_saved,
                "hit_rate_percent": hit_rate,
            }
