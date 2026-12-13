"""Persistance SQLite thread-safe pour WebLab Browser (Historique, Favoris, Cache, Cookies, Logs, DNS)."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any

from weblab.config import DB_PATH


class DatabaseManager:
    """Gestionnaire SQLite centralisé et thread-safe."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                visited_at REAL NOT NULL,
                status_code INTEGER DEFAULT 200
            );

            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                folder TEXT DEFAULT 'Barre personnelle',
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cookies (
                name TEXT NOT NULL,
                domain TEXT NOT NULL,
                path TEXT NOT NULL,
                value TEXT NOT NULL,
                expires_at REAL,
                secure INTEGER DEFAULT 0,
                http_only INTEGER DEFAULT 0,
                same_site TEXT DEFAULT 'Lax',
                created_at REAL NOT NULL,
                raw_set_cookie TEXT DEFAULT '',
                PRIMARY KEY (name, domain, path)
            );

            CREATE TABLE IF NOT EXISTS http_cache (
                cache_key TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                method TEXT NOT NULL,
                status_code INTEGER NOT NULL,
                reason_phrase TEXT NOT NULL,
                headers_json TEXT NOT NULL,
                body BLOB NOT NULL,
                stored_at REAL NOT NULL,
                expires_at REAL,
                max_age INTEGER,
                etag TEXT,
                last_modified TEXT,
                no_cache INTEGER DEFAULT 0,
                no_store INTEGER DEFAULT 0,
                hit_count INTEGER DEFAULT 0,
                bytes_saved INTEGER DEFAULT 0,
                manually_expired INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS network_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                component TEXT NOT NULL,
                method TEXT DEFAULT '',
                url TEXT DEFAULT '',
                http_version TEXT DEFAULT 'HTTP/1.1',
                status_code INTEGER DEFAULT 0,
                elapsed_ms REAL DEFAULT 0.0,
                bytes_transferred INTEGER DEFAULT 0,
                cache_status TEXT DEFAULT '',
                via_proxy INTEGER DEFAULT 0,
                apache_line TEXT DEFAULT '',
                details TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS dns_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hostname TEXT NOT NULL,
                fqdn TEXT NOT NULL,
                tld TEXT NOT NULL,
                ipv4_json TEXT NOT NULL,
                ipv6_json TEXT NOT NULL,
                reverse_ptr TEXT DEFAULT '',
                elapsed_ms REAL NOT NULL,
                resolved_at REAL NOT NULL,
                error TEXT DEFAULT ''
            );
            """
        )
        self._conn.commit()

    # --- Historique ---
    def add_history(self, title: str, url: str, status_code: int = 200) -> None:
        if not url or url.startswith("about:"):
            return
        with self._lock:
            self._conn.execute(
                "INSERT INTO history (title, url, visited_at, status_code) VALUES (?, ?, ?, ?)",
                (title or url, url, time.time(), status_code),
            )
            self._conn.commit()

    def list_history(self, search: str = "", limit: int = 200) -> list[dict[str, Any]]:
        with self._lock:
            if search.strip():
                q = f"%{search.strip()}%"
                rows = self._conn.execute(
                    "SELECT * FROM history WHERE title LIKE ? OR url LIKE ? ORDER BY visited_at DESC LIMIT ?",
                    (q, q, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM history ORDER BY visited_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def clear_history(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM history")
            self._conn.commit()

    # --- Favoris ---
    def add_bookmark(self, title: str, url: str, folder: str = "Barre personnelle") -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO bookmarks (title, url, folder, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET title=excluded.title, folder=excluded.folder
                """,
                (title or url, url, folder, time.time()),
            )
            self._conn.commit()

    def remove_bookmark(self, url: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM bookmarks WHERE url = ?", (url,))
            self._conn.commit()

    def is_bookmarked(self, url: str) -> bool:
        with self._lock:
            row = self._conn.execute("SELECT 1 FROM bookmarks WHERE url = ?", (url,)).fetchone()
            return row is not None

    def list_bookmarks(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM bookmarks ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    # --- Cookies ---
    def save_cookie(self, cookie_dict: dict[str, Any]) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO cookies
                (name, domain, path, value, expires_at, secure, http_only, same_site, created_at, raw_set_cookie)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cookie_dict["name"],
                    cookie_dict["domain"],
                    cookie_dict["path"],
                    cookie_dict["value"],
                    cookie_dict.get("expires_at"),
                    int(bool(cookie_dict.get("secure", False))),
                    int(bool(cookie_dict.get("http_only", False))),
                    cookie_dict.get("same_site", "Lax"),
                    cookie_dict.get("created_at", time.time()),
                    cookie_dict.get("raw_set_cookie", ""),
                ),
            )
            self._conn.commit()

    def delete_cookie(self, name: str, domain: str, path: str) -> None:
        with self._lock:
            self._conn.execute(
                "DELETE FROM cookies WHERE name = ? AND domain = ? AND path = ?",
                (name, domain, path),
            )
            self._conn.commit()

    def clear_cookies(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM cookies")
            self._conn.commit()

    def load_cookies(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM cookies ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    # --- Cache HTTP ---
    def save_cache_entry(self, entry_dict: dict[str, Any]) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO http_cache
                (cache_key, url, method, status_code, reason_phrase, headers_json, body,
                 stored_at, expires_at, max_age, etag, last_modified, no_cache, no_store,
                 hit_count, bytes_saved, manually_expired)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_dict["cache_key"],
                    entry_dict["url"],
                    entry_dict["method"],
                    entry_dict["status_code"],
                    entry_dict["reason_phrase"],
                    json.dumps(entry_dict["headers"]),
                    entry_dict["body"],
                    entry_dict["stored_at"],
                    entry_dict.get("expires_at"),
                    entry_dict.get("max_age"),
                    entry_dict.get("etag"),
                    entry_dict.get("last_modified"),
                    int(bool(entry_dict.get("no_cache", False))),
                    int(bool(entry_dict.get("no_store", False))),
                    entry_dict.get("hit_count", 0),
                    entry_dict.get("bytes_saved", 0),
                    int(bool(entry_dict.get("manually_expired", False))),
                ),
            )
            self._conn.commit()

    def delete_cache_entry(self, cache_key: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM http_cache WHERE cache_key = ?", (cache_key,))
            self._conn.commit()

    def clear_cache_entries(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM http_cache")
            self._conn.commit()

    def load_cache_entries(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM http_cache ORDER BY stored_at DESC").fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["headers"] = json.loads(d.pop("headers_json", "{}"))
                result.append(d)
            return result

    # --- Logs Réseau ---
    def insert_log(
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
        apache_line: str = "",
        details: str = "",
    ) -> int:
        with self._lock:
            cur = self._conn.execute(
                """
                INSERT INTO network_logs
                (timestamp, component, method, url, http_version, status_code, elapsed_ms,
                 bytes_transferred, cache_status, via_proxy, apache_line, details)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    time.time(),
                    component,
                    method,
                    url,
                    http_version,
                    status_code,
                    elapsed_ms,
                    bytes_transferred,
                    cache_status,
                    int(bool(via_proxy)),
                    apache_line,
                    details,
                ),
            )
            self._conn.commit()
            return int(cur.lastrowid or 0)

    def list_logs(self, component: str = "", limit: int = 500) -> list[dict[str, Any]]:
        with self._lock:
            if component and component != "Tous":
                rows = self._conn.execute(
                    "SELECT * FROM network_logs WHERE component = ? ORDER BY id DESC LIMIT ?",
                    (component, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM network_logs ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def clear_logs(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM network_logs")
            self._conn.commit()

    # --- DNS ---
    def add_dns_record(
        self,
        hostname: str,
        fqdn: str,
        tld: str,
        ipv4: list[str],
        ipv6: list[str],
        reverse_ptr: str,
        elapsed_ms: float,
        error: str = "",
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO dns_history
                (hostname, fqdn, tld, ipv4_json, ipv6_json, reverse_ptr, elapsed_ms, resolved_at, error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hostname,
                    fqdn,
                    tld,
                    json.dumps(ipv4),
                    json.dumps(ipv6),
                    reverse_ptr,
                    elapsed_ms,
                    time.time(),
                    error,
                ),
            )
            self._conn.commit()

    def list_dns_history(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM dns_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["ipv4"] = json.loads(d.pop("ipv4_json", "[]"))
                d["ipv6"] = json.loads(d.pop("ipv6_json", "[]"))
                out.append(d)
            return out

    def close(self) -> None:
        with self._lock:
            self._conn.close()
