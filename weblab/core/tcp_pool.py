"""Gestionnaire réel de connexions Sockets TCP et SSL/TLS (HTTP/1.0 vs HTTP/1.1, Keep-Alive vs close)."""

from __future__ import annotations

from dataclasses import dataclass, field
import select
import socket
import ssl
import threading
import time
from typing import Any


@dataclass
class ManagedSocket:
    """Connexion TCP (ou TLS sur TCP) suivie par le laboratoire."""

    conn_id: str
    key: tuple[str, str, int]  # (scheme_or_tunnel, host, port)
    sock: socket.socket
    local_addr: str
    remote_addr: str
    is_tls: bool = False
    tls_version: str = ""
    tls_cipher: str = ""
    created_at: float = field(default_factory=time.time)
    last_used_at: float = field(default_factory=time.time)
    requests_count: int = 0
    closed: bool = False


class TcpConnectionPool:
    """
    Pool de sockets TCP/TLS permettant de démontrer concrètement :
    - HTTP/1.0 (nouvelle connexion TCP par requête par défaut)
    - HTTP/1.1 (réutilisation d'une connexion persistante Keep-Alive)
    - Fermeture explicite (Connection: close)
    - Sécurité TLS stricte (certificats vérifiés via ssl.create_default_context)
    """

    def __init__(self, idle_timeout: float = 30.0) -> None:
        self.idle_timeout = idle_timeout
        self._lock = threading.RLock()
        self._counter = 0
        self._idle_pool: dict[tuple[str, str, int], list[ManagedSocket]] = {}
        self._history: list[dict[str, Any]] = []

        # Statistiques réelles
        self.connections_established = 0
        self.connections_reused = 0
        self.connections_closed = 0
        self.tls_handshakes = 0

    @staticmethod
    def _is_socket_alive(sock: socket.socket) -> bool:
        """Vérifie sans bloquer si la socket distante n'a pas été fermée (FIN reçu)."""
        try:
            readable, _, errored = select.select([sock], [], [sock], 0.0)
            if errored:
                return False
            if readable:
                # Si la socket est lisible alors qu'aucune requête n'est en cours, c'est un EOF (FIN) ou résidu
                try:
                    data = sock.recv(1, socket.MSG_PEEK)
                    if not data:
                        return False
                except BlockingIOError:
                    return True
                except Exception:
                    return False
                return False
            return True
        except Exception:
            return False

    def acquire(
        self,
        scheme: str,
        host: str,
        port: int,
        allow_reuse: bool = True,
        timeout: float = 10.0,
        server_hostname: str | None = None,
    ) -> tuple[ManagedSocket, bool, float]:
        """
        Retourne (managed_socket, was_reused, connect_duration_ms).
        Si allow_reuse=True et qu'une connexion Keep-Alive valide existe dans le pool, elle est réutilisée.
        """
        norm_scheme = scheme.lower()
        key = (norm_scheme, host.lower(), int(port))
        now = time.time()

        if allow_reuse:
            with self._lock:
                bucket = self._idle_pool.get(key, [])
                while bucket:
                    candidate = bucket.pop()
                    if (now - candidate.last_used_at) <= self.idle_timeout and self._is_socket_alive(candidate.sock):
                        candidate.last_used_at = now
                        candidate.requests_count += 1
                        self.connections_reused += 1
                        self._record_event(candidate, "REUSE")
                        return candidate, True, 0.0
                    else:
                        self._close_socket_internal(candidate, reason="Expiration Keep-Alive / FIN distant")

        # Création d'une véritable connexion TCP (et handshake TLS si HTTPS direct)
        t0 = time.perf_counter()
        raw_sock = socket.create_connection((host, port), timeout=timeout)
        raw_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

        is_tls = norm_scheme == "https"
        tls_ver = ""
        tls_ciph = ""
        final_sock: socket.socket = raw_sock

        if is_tls:
            ctx = ssl.create_default_context()
            sni_host = server_hostname or host
            tls_sock = ctx.wrap_socket(raw_sock, server_hostname=sni_host)
            tls_ver = tls_sock.version() or "TLS"
            cipher_info = tls_sock.cipher()
            tls_ciph = cipher_info[0] if cipher_info else ""
            final_sock = tls_sock

        connect_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        try:
            l_ip, l_port = final_sock.getsockname()[:2]
            local_addr = f"{l_ip}:{l_port}"
        except Exception:
            local_addr = "127.0.0.1:0"

        try:
            r_ip, r_port = final_sock.getpeername()[:2]
            remote_addr = f"{r_ip}:{r_port}"
        except Exception:
            remote_addr = f"{host}:{port}"

        with self._lock:
            self._counter += 1
            conn_id = f"TCP-{self._counter:03d}"
            self.connections_established += 1
            if is_tls:
                self.tls_handshakes += 1

            managed = ManagedSocket(
                conn_id=conn_id,
                key=key,
                sock=final_sock,
                local_addr=local_addr,
                remote_addr=remote_addr,
                is_tls=is_tls,
                tls_version=tls_ver,
                tls_cipher=tls_ciph,
                requests_count=1,
            )
            self._record_event(managed, "OPEN", connect_ms=connect_ms)
            return managed, False, connect_ms

    def upgrade_to_tls(self, managed: ManagedSocket, server_hostname: str) -> float:
        """Transforme un tunnel TCP CONNECT établi via Proxy en canal TLS vérifié de bout en bout."""
        t0 = time.perf_counter()
        ctx = ssl.create_default_context()
        tls_sock = ctx.wrap_socket(managed.sock, server_hostname=server_hostname)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        with self._lock:
            managed.sock = tls_sock
            managed.is_tls = True
            managed.tls_version = tls_sock.version() or "TLS"
            ciph = tls_sock.cipher()
            managed.tls_cipher = ciph[0] if ciph else ""
            managed.key = ("https_tunneled", server_hostname.lower(), managed.key[2])
            self.tls_handshakes += 1
            self._record_event(managed, "TLS_UPGRADE", connect_ms=elapsed_ms)
        return elapsed_ms

    def release(self, managed: ManagedSocket, keep_alive: bool) -> bool:
        """Remet la connexion dans le pool Keep-Alive ou la ferme réellement. Retourne True si fermée."""
        if not keep_alive:
            self.close_connection(managed, reason="Connection: close / Fin d'échange")
            return True

        with self._lock:
            if managed.closed:
                return True
            managed.last_used_at = time.time()
            self._idle_pool.setdefault(managed.key, []).append(managed)
            return False

    def close_connection(self, managed: ManagedSocket, reason: str = "Fermeture explicite") -> None:
        with self._lock:
            self._close_socket_internal(managed, reason=reason)

    def _close_socket_internal(self, managed: ManagedSocket, reason: str = "") -> None:
        if managed.closed:
            return
        managed.closed = True
        try:
            managed.sock.close()
        except Exception:
            pass
        self.connections_closed += 1
        self._record_event(managed, "CLOSE", reason=reason)

    def close_all_idle(self) -> int:
        """Ferme toutes les connexions Keep-Alive en attente dans le pool."""
        closed_count = 0
        with self._lock:
            for bucket in self._idle_pool.values():
                while bucket:
                    m = bucket.pop()
                    self._close_socket_internal(m, reason="Libération TCP fin de session")
                    closed_count += 1
            self._idle_pool.clear()
        return closed_count

    def _record_event(
        self, managed: ManagedSocket, action: str, connect_ms: float = 0.0, reason: str = ""
    ) -> None:
        entry = {
            "timestamp": time.strftime("%H:%M:%S"),
            "conn_id": managed.conn_id,
            "action": action,
            "local_addr": managed.local_addr,
            "remote_addr": managed.remote_addr,
            "target": f"{managed.key[0]}://{managed.key[1]}:{managed.key[2]}",
            "is_tls": managed.is_tls,
            "tls_version": managed.tls_version,
            "requests_count": managed.requests_count,
            "connect_ms": connect_ms,
            "reason": reason,
        }
        self._history.append(entry)
        if len(self._history) > 300:
            self._history = self._history[-300:]

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            idle_sockets = sum(len(b) for b in self._idle_pool.values())
            return {
                "connections_established": self.connections_established,
                "connections_reused": self.connections_reused,
                "connections_closed": self.connections_closed,
                "tls_handshakes": self.tls_handshakes,
                "active_idle_connections": idle_sockets,
                "recent_events": list(reversed(self._history[-60:])),
            }
