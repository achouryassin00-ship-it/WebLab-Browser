"""Système de journalisation réseau centralisé (Format Apache Combined Log + SQLite + observateurs temps réel)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
import threading
from typing import Any

from weblab.storage.database import DatabaseManager


def format_apache_combined_log(
    client_ip: str,
    user: str,
    method: str,
    path: str,
    http_version: str,
    status_code: int,
    size_bytes: int,
    referer: str = "-",
    user_agent: str = "-",
) -> str:
    """Formate une entrée au format standard Apache Combined Log étudié dans le Chapitre I & III."""
    now_str = datetime.now(timezone.utc).strftime("%d/%b/%Y:%H:%M:%S +0000")
    u = user if user else "-"
    ref = referer if referer else "-"
    ua = user_agent if user_agent else "-"
    return f'{client_ip} - {u} [{now_str}] "{method} {path} {http_version}" {status_code} {size_bytes} "{ref}" "{ua}"'


class NetworkLogger:
    """Journalise tous les événements réels (Client HTTP, Navigateur, Cache, Proxy, Serveur Démo)."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self._lock = threading.RLock()
        self._subscribers: list[Callable[[dict[str, Any]], None]] = []

    def subscribe(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback not in self._subscribers:
                self._subscribers.append(callback)

    def log_event(
        self,
        component: str,
        method: str = "",
        url: str = "",
        http_version: str = "HTTP/1.1",
        status_code: int = 0,
        elapsed_ms: float = 0.0,
        bytes_transferred: int = 0,
        cache_status: str = "",
        via_proxy: bool = False,
        client_ip: str = "127.0.0.1",
        user: str = "-",
        referer: str = "-",
        user_agent: str = "-",
        details: str = "",
    ) -> dict[str, Any]:
        apache_line = ""
        if method:
            apache_line = format_apache_combined_log(
                client_ip=client_ip,
                user=user,
                method=method,
                path=url or "/",
                http_version=http_version,
                status_code=status_code,
                size_bytes=bytes_transferred,
                referer=referer,
                user_agent=user_agent,
            )

        row_id = self.db.insert_log(
            component=component,
            method=method,
            url=url,
            http_version=http_version,
            status_code=status_code,
            elapsed_ms=round(elapsed_ms, 2),
            bytes_transferred=bytes_transferred,
            cache_status=cache_status,
            via_proxy=via_proxy,
            apache_line=apache_line,
            details=details,
        )
        record = {
            "id": row_id,
            "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
            "component": component,
            "method": method,
            "url": url,
            "http_version": http_version,
            "status_code": status_code,
            "elapsed_ms": round(elapsed_ms, 2),
            "bytes_transferred": bytes_transferred,
            "cache_status": cache_status,
            "via_proxy": via_proxy,
            "apache_line": apache_line,
            "details": details,
        }
        with self._lock:
            subs = list(self._subscribers)
        for cb in subs:
            try:
                cb(record)
            except Exception:
                pass
        return record
