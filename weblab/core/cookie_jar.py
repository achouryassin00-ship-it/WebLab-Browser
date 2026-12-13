"""Gestionnaire complet des Cookies HTTP (Création, Lecture, Expiration, Suppression, Domain, Path, Secure, HttpOnly)."""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import threading
import time
from urllib.parse import urlparse

from weblab.models.network_models import CookieItem
from weblab.storage.database import DatabaseManager


def parse_cookie_expires(raw_val: str) -> float | None:
    """Parse une date Expires HTTP standard RFC 1123/850 ou format pédagogique JJ/MM/AAAA HH:MM:SS."""
    val = raw_val.strip()
    if not val:
        return None
    try:
        dt = parsedate_to_datetime(val)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        pass
    for fmt in ("%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S"):
        try:
            dt = datetime.strptime(val, fmt).replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    return None


class CookieJarManager:
    """Tiroir à cookies HTTP persistant (SQLite) respectant Domain, Path, Expires, Max-Age, Secure et HttpOnly."""

    def __init__(self, db: DatabaseManager | None = None) -> None:
        self.db = db
        self._lock = threading.RLock()
        self._cookies: dict[tuple[str, str, str], CookieItem] = {}
        if self.db is not None:
            self._load_from_db()

    def _load_from_db(self) -> None:
        if self.db is None:
            return
        for row in self.db.load_cookies():
            item = CookieItem(
                name=row["name"],
                value=row["value"],
                domain=row["domain"],
                path=row["path"],
                expires_at=row["expires_at"],
                secure=bool(row["secure"]),
                http_only=bool(row["http_only"]),
                same_site=row.get("same_site", "Lax"),
                created_at=row.get("created_at", time.time()),
                raw_set_cookie=row.get("raw_set_cookie", ""),
            )
            if not item.is_expired():
                self._cookies[(item.name, item.domain.lower(), item.path)] = item
            else:
                self.db.delete_cookie(item.name, item.domain, item.path)

    def set_cookie(self, item: CookieItem) -> CookieItem:
        domain = item.domain.strip().lower().lstrip(".") or "127.0.0.1"
        path = item.path.strip() or "/"
        if not path.startswith("/"):
            path = "/" + path
        item.domain = domain
        item.path = path
        key = (item.name, domain, path)

        with self._lock:
            # Si le cookie est déjà expiré (ex. Max-Age <= 0 pour supprimer un cookie), on le supprime !
            if item.is_expired():
                self._cookies.pop(key, None)
                if self.db is not None:
                    self.db.delete_cookie(item.name, domain, path)
                return item

            self._cookies[key] = item
            if self.db is not None:
                self.db.save_cookie(
                    {
                        "name": item.name,
                        "value": item.value,
                        "domain": item.domain,
                        "path": item.path,
                        "expires_at": item.expires_at,
                        "secure": item.secure,
                        "http_only": item.http_only,
                        "same_site": item.same_site,
                        "created_at": item.created_at,
                        "raw_set_cookie": item.raw_set_cookie,
                    }
                )
        return item

    def store_from_set_cookie_header(self, raw_header: str, request_url: str) -> CookieItem | None:
        """Analyse un en-tête Set-Cookie reçu d'un serveur et stocke le cookie correspondant."""
        segments = [seg.strip() for seg in raw_header.split(";") if seg.strip()]
        if not segments or "=" not in segments[0]:
            return None

        name, value = segments[0].split("=", 1)
        name = name.strip()
        value = value.strip()
        if not name:
            return None

        parsed = urlparse(request_url)
        default_domain = (parsed.hostname or "127.0.0.1").lower()
        req_path = parsed.path or "/"
        default_path = req_path.rsplit("/", 1)[0] if "/" in req_path[1:] else "/"
        if not default_path:
            default_path = "/"

        domain = default_domain
        path = default_path
        expires_at: float | None = None
        max_age_at: float | None = None
        secure = False
        http_only = False
        same_site = "Lax"

        for attr in segments[1:]:
            if "=" in attr:
                k, v = attr.split("=", 1)
                k_low = k.strip().lower()
                v_clean = v.strip()
                if k_low == "domain" and v_clean:
                    domain = v_clean.lower().lstrip(".")
                elif k_low == "path" and v_clean:
                    path = v_clean
                elif k_low == "expires":
                    expires_at = parse_cookie_expires(v_clean)
                elif k_low == "max-age":
                    try:
                        sec = int(v_clean)
                        max_age_at = time.time() + sec
                    except ValueError:
                        pass
                elif k_low == "samesite":
                    same_site = v_clean
            else:
                flag = attr.strip().lower()
                if flag == "secure":
                    secure = True
                elif flag == "httponly":
                    http_only = True

        # En HTTP/1.1, Max-Age est prioritaire sur Expires
        final_expires = max_age_at if max_age_at is not None else expires_at

        cookie = CookieItem(
            name=name,
            value=value,
            domain=domain,
            path=path,
            expires_at=final_expires,
            secure=secure,
            http_only=http_only,
            same_site=same_site,
            raw_set_cookie=raw_header.strip(),
        )
        return self.set_cookie(cookie)

    @staticmethod
    def _domain_matches(req_host: str, cookie_domain: str) -> bool:
        h = req_host.lower().lstrip(".")
        cd = cookie_domain.lower().lstrip(".")
        if h == cd:
            return True
        return h.endswith("." + cd)

    @staticmethod
    def _path_matches(req_path: str, cookie_path: str) -> bool:
        rp = req_path or "/"
        cp = cookie_path or "/"
        if rp == cp:
            return True
        if rp.startswith(cp):
            if cp.endswith("/") or rp[len(cp) : len(cp) + 1] == "/":
                return True
        return False

    def get_cookies_for_url(self, url: str, for_javascript: bool = False) -> list[CookieItem]:
        """Retourne les cookies valides à envoyer pour une URL donnée."""
        parsed = urlparse(url)
        scheme = (parsed.scheme or "http").lower()
        host = (parsed.hostname or "127.0.0.1").lower()
        path = parsed.path or "/"
        now = time.time()

        matched: list[CookieItem] = []
        expired_keys: list[tuple[str, str, str]] = []

        with self._lock:
            for key, item in self._cookies.items():
                if item.is_expired(now):
                    expired_keys.append(key)
                    continue
                if item.secure and scheme != "https":
                    continue
                if for_javascript and item.http_only:
                    continue
                if not self._domain_matches(host, item.domain):
                    continue
                if not self._path_matches(path, item.path):
                    continue
                matched.append(item)

            for k in expired_keys:
                old = self._cookies.pop(k, None)
                if old and self.db is not None:
                    self.db.delete_cookie(old.name, old.domain, old.path)

        # Les chemins les plus spécifiques d'abord
        matched.sort(key=lambda c: len(c.path), reverse=True)
        return matched

    def build_cookie_header(self, url: str) -> str:
        cookies = self.get_cookies_for_url(url, for_javascript=False)
        if not cookies:
            return ""
        return "; ".join(f"{c.name}={c.value}" for c in cookies)

    def delete_cookie(self, name: str, domain: str, path: str = "/") -> bool:
        key = (name, domain.lower().lstrip("."), path)
        with self._lock:
            existed = self._cookies.pop(key, None) is not None
            if self.db is not None:
                self.db.delete_cookie(name, domain.lower().lstrip("."), path)
            return existed

    def expire_cookie_now(self, name: str, domain: str, path: str = "/") -> bool:
        """Force l'expiration immédiate d'un cookie existant (démonstration pédagogique)."""
        key = (name, domain.lower().lstrip("."), path)
        with self._lock:
            item = self._cookies.get(key)
            if not item:
                return False
            item.expires_at = time.time() - 1.0
            # Purge lors de la prochaine lecture ou immédiatement via purge_expired
            return True

    def purge_expired(self) -> int:
        now = time.time()
        removed = 0
        with self._lock:
            keys = [k for k, v in self._cookies.items() if v.is_expired(now)]
            for k in keys:
                item = self._cookies.pop(k)
                removed += 1
                if self.db is not None:
                    self.db.delete_cookie(item.name, item.domain, item.path)
        return removed

    def clear_all(self) -> None:
        with self._lock:
            self._cookies.clear()
            if self.db is not None:
                self.db.clear_cookies()

    def list_all(self, include_expired: bool = True) -> list[CookieItem]:
        with self._lock:
            if not include_expired:
                self.purge_expired()
            return sorted(self._cookies.values(), key=lambda c: (c.domain, c.name))
