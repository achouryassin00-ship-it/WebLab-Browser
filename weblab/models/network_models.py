"""Modèles de données réseau, événements de séquence, cache, cookies et DNS."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
import uuid


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class SequenceEvent:
    """Événement réseau unitaire observé réellement, servant à générer le diagramme de séquence."""

    source: str  # "Client", "Cache", "Proxy", "Serveur Web"
    target: str  # "Client", "Cache", "Proxy", "Serveur Web"
    event_type: str  # "tcp_open", "tcp_reuse", "tcp_close", "tls_handshake", "http_request", "http_response", "cache_hit", "cache_miss", "cache_revalidate", "note"
    label: str  # Ex: "GET /exercice/social.html HTTP/1.1" ou "HTTP/1.1 200 OK" ou "Établissement TCP"
    sublabel: str = ""  # Ex: "social.html (1 420 o)" ou "Location: /exercices/social.html"
    details: str = ""  # Contenu détaillé (en-têtes bruts, socket info)
    status_code: int | None = None
    timestamp_ms: float = 0.0
    duration_ms: float = 0.0


@dataclass
class HttpRequestData:
    """Représentation complète d'une requête HTTP réelle."""

    method: str = "GET"
    url: str = ""
    path: str = "/"
    http_version: str = "HTTP/1.1"
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""
    raw_wire: str = ""  # Texte exact envoyé sur la socket TCP/SSL


@dataclass
class HttpResponseData:
    """Représentation complète d'une réponse HTTP réelle."""

    http_version: str = "HTTP/1.1"
    status_code: int = 200
    reason_phrase: str = "OK"
    headers: dict[str, str] = field(default_factory=dict)
    set_cookies: list[str] = field(default_factory=list)
    body: bytes = b""
    raw_wire_headers: str = ""  # Ligne de statut + en-têtes bruts reçus
    raw_wire_body_preview: str = ""  # Aperçu brut sur le fil (incluant les tailles hexa si chunked !)
    is_chunked: bool = False
    from_cache: bool = False
    cache_status: str = "BYPASS"  # "HIT", "MISS", "REVALIDATED_304", "MODIFIED_200", "EXPIRED", "NO_STORE", "BYPASS"
    bytes_saved: int = 0
    elapsed_ms: float = 0.0
    tcp_connection_id: str = ""
    tcp_reused: bool = False
    local_addr: str = ""
    remote_addr: str = ""
    tls_version: str = ""
    tls_cipher: str = ""
    via_proxy: bool = False

    @property
    def text_preview(self) -> str:
        if not self.body:
            return ""
        ctype = self.headers.get("Content-Type", self.headers.get("content-type", "")).lower()
        if any(bin_t in ctype for bin_t in ("image/", "octet-stream", "pdf", "zip", "audio/", "video/")):
            return f"[Contenu binaire : {ctype or 'inconnu'} — {len(self.body)} octets]"
        for enc in ("utf-8", "iso-8859-1", "cp1252"):
            try:
                return self.body.decode(enc)
            except UnicodeDecodeError:
                continue
        return self.body.decode("utf-8", errors="replace")


@dataclass
class ExchangeTrace:
    """Trace complète d'un échange HTTP (incluant redirections, auth, cache, sous-ressources et événements TCP)."""

    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = ""
    started_at: str = field(default_factory=utc_now_iso)
    source_module: str = "HTTP Lab"  # "HTTP Lab", "Navigateur", "Scénario Démo", "Proxy"
    request: HttpRequestData = field(default_factory=HttpRequestData)
    response: HttpResponseData = field(default_factory=HttpResponseData)
    events: list[SequenceEvent] = field(default_factory=list)
    sub_exchanges: list["ExchangeTrace"] = field(default_factory=list)
    total_elapsed_ms: float = 0.0
    tcp_connections_opened: int = 0
    tcp_connections_reused: int = 0
    error: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CacheEntry:
    """Entrée du cache HTTP pédagogique."""

    cache_key: str  # Ex: "GET http://127.0.0.1:18080/exercice/social.html"
    url: str
    method: str
    status_code: int
    reason_phrase: str
    headers: dict[str, str]
    body: bytes
    stored_at: float  # timestamp epoch
    expires_at: float | None  # timestamp epoch (None si pas d'expiration explicite)
    max_age: int | None
    etag: str | None
    last_modified: str | None
    no_cache: bool = False
    no_store: bool = False
    hit_count: int = 0
    bytes_saved: int = 0
    manually_expired: bool = False

    def is_fresh(self, now_ts: float | None = None) -> bool:
        if self.manually_expired or self.no_cache or self.no_store:
            return False
        if self.expires_at is None:
            return False
        now = now_ts if now_ts is not None else datetime.now(timezone.utc).timestamp()
        return now < self.expires_at

    def remaining_seconds(self, now_ts: float | None = None) -> float:
        if self.manually_expired or self.expires_at is None:
            return -1.0
        now = now_ts if now_ts is not None else datetime.now(timezone.utc).timestamp()
        return round(self.expires_at - now, 1)


@dataclass
class CookieItem:
    """Cookie HTTP géré par le moteur pédagogique et synchronisable."""

    name: str
    value: str
    domain: str
    path: str = "/"
    expires_at: float | None = None  # None = cookie de session
    secure: bool = False
    http_only: bool = False
    same_site: str = "Lax"
    created_at: float = field(default_factory=lambda: datetime.now(timezone.utc).timestamp())
    raw_set_cookie: str = ""

    def is_expired(self, now_ts: float | None = None) -> bool:
        if self.expires_at is None:
            return False
        now = now_ts if now_ts is not None else datetime.now(timezone.utc).timestamp()
        return now >= self.expires_at


@dataclass
class DnsResolutionResult:
    """Résultat d'une résolution DNS réelle."""

    hostname: str
    fqdn: str
    tld: str
    canonical_name: str
    ipv4_addresses: list[str] = field(default_factory=list)
    ipv6_addresses: list[str] = field(default_factory=list)
    reverse_ptr: str = ""
    elapsed_ms: float = 0.0
    resolved_at: str = field(default_factory=utc_now_iso)
    error: str = ""
