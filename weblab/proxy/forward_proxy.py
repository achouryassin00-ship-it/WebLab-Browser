"""Serveur Forward Proxy HTTP/HTTPS local (127.0.0.1 uniquement, Auth Basic 407, Filtrage, CONNECT TLS, Via, Cache partagé)."""

from __future__ import annotations

import base64
from email.utils import formatdate
import select
import socket
import socketserver
import threading
import time
from typing import Any
from urllib.parse import urlparse

from weblab.config import (
    DEFAULT_PROXY_PORT,
    DEMO_PROXY_AUTH_PASS,
    DEMO_PROXY_AUTH_REALM,
    DEMO_PROXY_AUTH_USER,
    LOCAL_HOST,
)
from weblab.core.cache_manager import HttpCacheManager, get_header_ci
from weblab.core.http_engine import SocketStreamReader
from weblab.logs.logger import NetworkLogger
from weblab.models.network_models import HttpResponseData


class _ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class ForwardProxyServer:
    """
    Véritable Forward Proxy local multi-threadé.
    - Écoute exclusivement sur 127.0.0.1 (sécurité locale stricte).
    - Ne désactive ni n'altère jamais la sécurité TLS (tunnel TCP CONNECT transparent de bout en bout).
    - Gère l'authentification Basic (407 Proxy Authentication Required + Proxy-Authenticate)
      et supprime Proxy-Authorization avant relais vers le serveur Web final (règle du cours).
    - Ajoute l'en-tête protocolaire Via: 1.1 WebLab-Proxy.
    - Filtre les domaines interdits (403 Forbidden).
    - Intègre un cache partagé côté Proxy activable/désactivable.
    """

    def __init__(
        self,
        port: int = DEFAULT_PROXY_PORT,
        logger: NetworkLogger | None = None,
    ) -> None:
        self.host = LOCAL_HOST
        self.port = port
        self.logger = logger

        # Configuration dynamique
        self.require_auth = False
        self.auth_realm = DEMO_PROXY_AUTH_REALM
        self.auth_username = DEMO_PROXY_AUTH_USER
        self.auth_password = DEMO_PROXY_AUTH_PASS
        self.blocked_domains: set[str] = {"malware-test.example", "pub-interdite.local"}
        self.shared_cache = HttpCacheManager(
            db=None,
            name="Cache Partagé Proxy",
            default_ttl_seconds=180,
            persist_to_db=False,
        )
        self.shared_cache.enabled = True

        # État serveur
        self._server: _ThreadingTCPServer | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.RLock()

        # Statistiques réelles
        self.total_requests = 0
        self.auth_407_count = 0
        self.blocked_403_count = 0
        self.connect_tunnels_count = 0
        self.proxy_cache_hits = 0
        self.bytes_relayed = 0

    @property
    def is_running(self) -> bool:
        return self._server is not None

    def start(self, port: int | None = None) -> int:
        with self._lock:
            if self._server is not None:
                return self.port
            target_port = port if port is not None else self.port
            proxy_ref = self

            class Handler(socketserver.BaseRequestHandler):
                def handle(self) -> None:
                    proxy_ref._handle_client_connection(self.request, self.client_address)

            try:
                srv = _ThreadingTCPServer((LOCAL_HOST, target_port), Handler)
            except OSError:
                # Si le port par défaut est déjà occupé, allouer un port local libre sur 127.0.0.1
                srv = _ThreadingTCPServer((LOCAL_HOST, 0), Handler)

            self.port = int(srv.server_address[1])
            self._server = srv
            self._thread = threading.Thread(
                target=srv.serve_forever,
                name="WebLab-ForwardProxy",
                daemon=True,
            )
            self._thread.start()

        self._log("Proxy", "START", f"http://{LOCAL_HOST}:{self.port}", 200, details="Forward Proxy local démarré")
        return self.port

    def stop(self) -> None:
        with self._lock:
            srv = self._server
            self._server = None
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
            self._log("Proxy", "STOP", f"http://{LOCAL_HOST}:{self.port}", 200, details="Forward Proxy local arrêté")

    def add_blocked_domain(self, domain: str) -> None:
        clean = domain.strip().lower().lstrip(".")
        if clean:
            with self._lock:
                self.blocked_domains.add(clean)

    def remove_blocked_domain(self, domain: str) -> None:
        clean = domain.strip().lower().lstrip(".")
        with self._lock:
            self.blocked_domains.discard(clean)

    def is_domain_blocked(self, host: str) -> bool:
        h = host.strip().lower().rstrip(".")
        with self._lock:
            for blocked in self.blocked_domains:
                if h == blocked or h.endswith("." + blocked):
                    return True
        return False

    def _check_proxy_auth(self, headers: dict[str, str]) -> tuple[bool, str]:
        if not self.require_auth:
            return True, "-"
        raw_auth = get_header_ci(headers, "Proxy-Authorization")
        if not raw_auth or not raw_auth.lower().startswith("basic "):
            return False, "-"
        b64_part = raw_auth.split(" ", 1)[1].strip().split(" ", 1)[0].strip()
        try:
            decoded = base64.b64decode(b64_part).decode("utf-8", errors="replace")
            if ":" not in decoded:
                return False, "-"
            user, pwd = decoded.split(":", 1)
            if user == self.auth_username and pwd == self.auth_password:
                return True, user
            return False, user
        except Exception:
            return False, "-"

    def _handle_client_connection(self, client_sock: socket.socket, client_addr: Any) -> None:
        client_sock.settimeout(15.0)
        reader = SocketStreamReader(client_sock)
        client_ip = client_addr[0] if isinstance(client_addr, tuple) else "127.0.0.1"

        # Boucle Keep-Alive pour servir plusieurs requêtes HTTP sur la même socket Client <-> Proxy
        while self.is_running:
            try:
                header_block = reader.read_until(b"\r\n\r\n")
            except (TimeoutError, socket.timeout, OSError):
                break
            if not header_block:
                break

            t0 = time.perf_counter()
            header_text = header_block.decode("iso-8859-1", errors="replace")
            lines = header_text.split("\r\n")
            req_line = lines[0].strip()
            parts = req_line.split(" ")
            if len(parts) < 3:
                self._send_simple_response(
                    client_sock, 400, "Bad Request", b"Requete HTTP malformee vers le Proxy."
                )
                break

            method, raw_target, http_ver = parts[0].upper(), parts[1], parts[2].upper()
            headers: dict[str, str] = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip()] = v.strip()

            # Lire le corps éventuel de la requête cliente
            req_body = b""
            cl_str = get_header_ci(headers, "Content-Length")
            if cl_str:
                try:
                    cl_val = max(0, int(cl_str))
                    if cl_val > 0:
                        req_body = reader.read_exact(cl_val)
                except ValueError:
                    pass

            with self._lock:
                self.total_requests += 1

            # 1) Vérification de l'authentification Proxy (407 Proxy Authentication Required)
            auth_ok, authed_user = self._check_proxy_auth(headers)
            if not auth_ok:
                with self._lock:
                    self.auth_407_count += 1
                html_407 = (
                    "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                    "<title>407 Authentification Proxy Nécessaire</title></head>"
                    "<body style='font-family:sans-serif;padding:24px;'>"
                    "<h2>407 Proxy Authentication Required</h2>"
                    f"<p>Le Forward Proxy local <b>WebLab-Proxy</b> exige une authentification Basic "
                    f"(realm=<code>{self.auth_realm}</code>).</p>"
                    "</body></html>"
                ).encode("utf-8")
                self._send_simple_response(
                    client_sock,
                    407,
                    "Proxy Authentication Required",
                    html_407,
                    extra_headers={
                        "Proxy-Authenticate": f'Basic realm="{self.auth_realm}"',
                        "Content-Type": "text/html; charset=UTF-8",
                    },
                )
                elapsed = (time.perf_counter() - t0) * 1000.0
                self._log(
                    "Proxy",
                    method,
                    raw_target,
                    407,
                    elapsed_ms=elapsed,
                    bytes_transferred=len(html_407),
                    client_ip=client_ip,
                    user=authed_user,
                    details=f'Défi 407 envoyé : Proxy-Authenticate: Basic realm="{self.auth_realm}"',
                )
                continue

            # 2) Détermination de l'hôte et du port cibles
            if method == "CONNECT":
                hp = raw_target.split(":", 1)
                target_host = hp[0].strip()
                target_port = int(hp[1]) if len(hp) > 1 else 443
                full_url = f"https://{target_host}:{target_port}"
                origin_path = raw_target
            else:
                if raw_target.startswith("http://") or raw_target.startswith("https://"):
                    parsed = urlparse(raw_target)
                    target_host = parsed.hostname or ""
                    target_port = parsed.port or (443 if parsed.scheme == "https" else 80)
                    origin_path = parsed.path or "/"
                    if parsed.query:
                        origin_path += f"?{parsed.query}"
                    full_url = raw_target
                else:
                    host_hdr = get_header_ci(headers, "Host") or "127.0.0.1"
                    if ":" in host_hdr:
                        target_host, p_str = host_hdr.rsplit(":", 1)
                        target_port = int(p_str)
                    else:
                        target_host, target_port = host_hdr, 80
                    origin_path = raw_target if raw_target.startswith("/") else f"/{raw_target}"
                    full_url = f"http://{host_hdr}{origin_path}"

            # 3) Filtrage des domaines bloqués (403 Forbidden)
            if self.is_domain_blocked(target_host):
                with self._lock:
                    self.blocked_403_count += 1
                html_403 = (
                    "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                    "<title>403 Domaine Filtré par WebLab Proxy</title></head>"
                    "<body style='font-family:sans-serif;padding:24px;'>"
                    "<h2>403 Forbidden — Domaine bloqué par le Proxy</h2>"
                    f"<p>L'accès au domaine <b>{target_host}</b> est interdit par la politique de filtrage du Proxy.</p>"
                    "</body></html>"
                ).encode("utf-8")
                self._send_simple_response(
                    client_sock,
                    403,
                    "Forbidden",
                    html_403,
                    extra_headers={
                        "Content-Type": "text/html; charset=UTF-8",
                        "X-WebLab-Proxy-Upstream": "BLOCKED",
                    },
                )
                elapsed = (time.perf_counter() - t0) * 1000.0
                self._log(
                    "Proxy",
                    method,
                    full_url,
                    403,
                    elapsed_ms=elapsed,
                    bytes_transferred=len(html_403),
                    client_ip=client_ip,
                    user=authed_user,
                    details=f"Domaine filtré/bloqué : {target_host}",
                )
                break

            # 4) Tunnel TCP CONNECT (HTTPS de bout en bout sans décryptage ni altération TLS)
            if method == "CONNECT":
                self._handle_connect_tunnel(
                    client_sock, target_host, target_port, client_ip, authed_user, t0
                )
                break

            # 5) Consultation du Cache Partagé du Proxy (pour GET / HEAD en HTTP)
            if self.shared_cache.enabled and method in ("GET", "HEAD"):
                cache_dec = self.shared_cache.lookup(method, full_url, headers)
                if cache_dec.status == "HIT" and cache_dec.entry is not None:
                    with self._lock:
                        self.proxy_cache_hits += 1
                    cached_resp = self.shared_cache.build_cached_response(cache_dec.entry, method=method)
                    out_headers = dict(cached_resp.headers)
                    out_headers["Via"] = "1.1 WebLab-Proxy"
                    out_headers["X-WebLab-Proxy-Cache"] = "HIT"
                    out_headers["X-WebLab-Proxy-Upstream"] = "PROXY_CACHE_HIT"
                    out_headers["Content-Length"] = str(len(cached_resp.body))
                    self._send_raw_http_response(
                        client_sock,
                        cached_resp.status_code,
                        cached_resp.reason_phrase,
                        out_headers,
                        cached_resp.body,
                    )
                    elapsed = (time.perf_counter() - t0) * 1000.0
                    self._log(
                        "Proxy",
                        method,
                        full_url,
                        cached_resp.status_code,
                        elapsed_ms=elapsed,
                        bytes_transferred=len(cached_resp.body),
                        cache_status="PROXY_HIT",
                        client_ip=client_ip,
                        user=authed_user,
                        details="Servi par le Cache Partagé du Proxy (0 requête amont)",
                    )
                    continue

            # 6) Relais de la requête vers le Serveur Web d'origine
            # RÈGLE FONDAMENTALE DU COURS : Ne jamais transmettre Proxy-Authorization au serveur Web !
            forwarded_headers: dict[str, str] = {}
            existing_via = ""
            for hk, hv in headers.items():
                low = hk.lower()
                if low in ("proxy-authorization", "proxy-connection", "connection", "keep-alive"):
                    continue
                if low == "via":
                    existing_via = hv
                    continue
                forwarded_headers[hk] = hv

            forwarded_headers["Via"] = f"{existing_via}, 1.1 WebLab-Proxy" if existing_via else "1.1 WebLab-Proxy"
            forwarded_headers["Connection"] = "close"
            if "Host" not in forwarded_headers and get_header_ci(forwarded_headers, "Host") is None:
                forwarded_headers["Host"] = (
                    target_host if target_port == 80 else f"{target_host}:{target_port}"
                )

            try:
                with socket.create_connection((target_host, target_port), timeout=10.0) as upstream_sock:
                    req_lines = [f"{method} {origin_path} HTTP/1.1"]
                    for fk, fv in forwarded_headers.items():
                        req_lines.append(f"{fk}: {fv}")
                    wire_up = ("\r\n".join(req_lines) + "\r\n\r\n").encode("iso-8859-1", errors="replace") + req_body
                    upstream_sock.sendall(wire_up)

                    up_reader = SocketStreamReader(upstream_sock)
                    up_resp = self._read_upstream_response(up_reader, method)

                # Mettre à jour le cache partagé du proxy si applicable
                if self.shared_cache.enabled and method in ("GET", "HEAD") and up_resp.status_code == 200:
                    self.shared_cache.handle_server_response(method, full_url, forwarded_headers, up_resp)

                resp_headers = dict(up_resp.headers)
                # Retirer Transfer-Encoding: chunked puisque le corps a été réassemblé proprement par le proxy
                for rk in list(resp_headers.keys()):
                    if rk.lower() in ("transfer-encoding", "content-length", "connection"):
                        resp_headers.pop(rk)
                prev_via = get_header_ci(resp_headers, "Via")
                resp_headers["Via"] = f"{prev_via}, 1.1 WebLab-Proxy" if prev_via else "1.1 WebLab-Proxy"
                resp_headers["X-WebLab-Proxy-Upstream"] = f"{target_host}:{target_port}"
                resp_headers["Content-Length"] = str(len(up_resp.body))

                client_conn_hdr = (get_header_ci(headers, "Connection") or "").lower()
                keep_client = http_ver == "HTTP/1.1" and client_conn_hdr != "close"
                resp_headers["Connection"] = "Keep-Alive" if keep_client else "close"

                self._send_raw_http_response(
                    client_sock, up_resp.status_code, up_resp.reason_phrase, resp_headers, up_resp.body
                )
                with self._lock:
                    self.bytes_relayed += len(up_resp.body)

                elapsed = (time.perf_counter() - t0) * 1000.0
                self._log(
                    "Proxy",
                    method,
                    full_url,
                    up_resp.status_code,
                    elapsed_ms=elapsed,
                    bytes_transferred=len(up_resp.body),
                    cache_status="PROXY_MISS",
                    client_ip=client_ip,
                    user=authed_user,
                    details=f"Relayé vers {target_host}:{target_port} (Via: 1.1 WebLab-Proxy)",
                )
                if not keep_client:
                    break

            except socket.timeout:
                self._send_simple_response(
                    client_sock,
                    504,
                    "Gateway Timeout",
                    b"504 Gateway Timeout : delai d'attente du serveur amont depasse.",
                )
                self._log("Proxy", method, full_url, 504, client_ip=client_ip, details="504 Gateway Timeout")
                break
            except OSError as exc:
                msg = f"502 Bad Gateway : impossible de joindre {target_host}:{target_port} ({exc}).".encode(
                    "utf-8", errors="replace"
                )
                self._send_simple_response(client_sock, 502, "Bad Gateway", msg)
                self._log("Proxy", method, full_url, 502, client_ip=client_ip, details=f"502 Bad Gateway: {exc}")
                break

    def _handle_connect_tunnel(
        self,
        client_sock: socket.socket,
        target_host: str,
        target_port: int,
        client_ip: str,
        authed_user: str,
        t0: float,
    ) -> None:
        """Établit un tunnel TCP transparent pour HTTPS (CONNECT) sans jamais compromettre TLS."""
        try:
            upstream = socket.create_connection((target_host, target_port), timeout=10.0)
        except OSError as exc:
            self._send_simple_response(
                client_sock,
                502,
                "Bad Gateway",
                f"Tunnel CONNECT impossible vers {target_host}:{target_port} ({exc})".encode("utf-8"),
            )
            self._log(
                "Proxy",
                "CONNECT",
                f"{target_host}:{target_port}",
                502,
                client_ip=client_ip,
                user=authed_user,
                details=f"Échec tunnel CONNECT : {exc}",
            )
            return

        with self._lock:
            self.connect_tunnels_count += 1

        established_reply = (
            "HTTP/1.1 200 Connection Established\r\n"
            "Via: 1.1 WebLab-Proxy\r\n"
            f"Date: {formatdate(usegmt=True)}\r\n"
            "\r\n"
        ).encode("iso-8859-1")
        client_sock.sendall(established_reply)

        relayed = 0
        sockets = [client_sock, upstream]
        try:
            client_sock.setblocking(False)
            upstream.setblocking(False)
            while self.is_running:
                readable, _, exceptional = select.select(sockets, [], sockets, 15.0)
                if exceptional or not readable:
                    break
                eof = False
                for src in readable:
                    dst = upstream if src is client_sock else client_sock
                    data = src.recv(16384)
                    if not data:
                        eof = True
                        break
                    dst.setblocking(True)
                    dst.sendall(data)
                    dst.setblocking(False)
                    relayed += len(data)
                if eof:
                    break
        except Exception:
            pass
        finally:
            try:
                upstream.close()
            except Exception:
                pass

        with self._lock:
            self.bytes_relayed += relayed
        elapsed = (time.perf_counter() - t0) * 1000.0
        self._log(
            "Proxy",
            "CONNECT",
            f"{target_host}:{target_port}",
            200,
            elapsed_ms=elapsed,
            bytes_transferred=relayed,
            client_ip=client_ip,
            user=authed_user,
            details=f"Tunnel TLS CONNECT fermé proprement ({relayed} octets chiffrés relayés)",
        )

    @staticmethod
    def _read_upstream_response(reader: SocketStreamReader, request_method: str) -> HttpResponseData:
        raw_hdr = reader.read_until(b"\r\n\r\n")
        if not raw_hdr:
            raise OSError("Réponse vide du serveur amont.")
        text = raw_hdr.decode("iso-8859-1", errors="replace")
        lines = text.split("\r\n")
        parts = lines[0].strip().split(" ", 2)
        ver = parts[0].upper() if parts else "HTTP/1.1"
        code = int(parts[1]) if len(parts) > 1 else 502
        reason = parts[2] if len(parts) > 2 else "OK"

        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                k_s, v_s = k.strip(), v.strip()
                if k_s in headers and k_s.lower() == "set-cookie":
                    headers[k_s] += f"\r\nSet-Cookie: {v_s}"
                else:
                    headers[k_s] = v_s

        body = b""
        if request_method != "HEAD" and code not in (204, 304) and not (100 <= code < 200):
            te = (get_header_ci(headers, "Transfer-Encoding") or "").lower()
            cl = get_header_ci(headers, "Content-Length")
            if "chunked" in te:
                chunks: list[bytes] = []
                while True:
                    sz_line = reader.read_line().decode("iso-8859-1", errors="replace").strip()
                    if not sz_line:
                        break
                    hex_sz = sz_line.split(";", 1)[0].strip()
                    if not hex_sz:
                        continue
                    n = int(hex_sz, 16)
                    if n == 0:
                        while True:
                            tr = reader.read_line()
                            if not tr or tr == b"\r\n":
                                break
                        break
                    chunks.append(reader.read_exact(n))
                    reader.read_exact(2)
                body = b"".join(chunks)
            elif cl is not None:
                body = reader.read_exact(max(0, int(cl)))
            else:
                body = reader.read_to_eof()

        return HttpResponseData(
            http_version=ver,
            status_code=code,
            reason_phrase=reason,
            headers=headers,
            body=body,
            raw_wire_headers=text,
        )

    @staticmethod
    def _send_raw_http_response(
        sock: socket.socket,
        status_code: int,
        reason: str,
        headers: dict[str, str],
        body: bytes,
    ) -> None:
        lines = [f"HTTP/1.1 {status_code} {reason}"]
        for k, v in headers.items():
            lines.append(f"{k}: {v}")
        raw = ("\r\n".join(lines) + "\r\n\r\n").encode("iso-8859-1", errors="replace") + body
        sock.sendall(raw)

    def _send_simple_response(
        self,
        sock: socket.socket,
        status_code: int,
        reason: str,
        body: bytes,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        hdrs = {
            "Date": formatdate(usegmt=True),
            "Server": "WebLab-ForwardProxy/1.0",
            "Via": "1.1 WebLab-Proxy",
            "Content-Type": "text/plain; charset=UTF-8",
            "Content-Length": str(len(body)),
            "Connection": "close",
        }
        if extra_headers:
            hdrs.update(extra_headers)
        self._send_raw_http_response(sock, status_code, reason, hdrs, body)

    def _log(
        self,
        component: str,
        method: str,
        url: str,
        status_code: int,
        elapsed_ms: float = 0.0,
        bytes_transferred: int = 0,
        cache_status: str = "",
        client_ip: str = "127.0.0.1",
        user: str = "-",
        details: str = "",
    ) -> None:
        if self.logger is not None:
            self.logger.log_event(
                component=component,
                method=method,
                url=url,
                http_version="HTTP/1.1",
                status_code=status_code,
                elapsed_ms=elapsed_ms,
                bytes_transferred=bytes_transferred,
                cache_status=cache_status,
                via_proxy=True,
                client_ip=client_ip,
                user=user,
                details=details,
            )

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running": self.is_running,
                "host": self.host,
                "port": self.port,
                "require_auth": self.require_auth,
                "auth_realm": self.auth_realm,
                "auth_username": self.auth_username,
                "blocked_domains": sorted(self.blocked_domains),
                "shared_cache_enabled": self.shared_cache.enabled,
                "total_requests": self.total_requests,
                "auth_407_count": self.auth_407_count,
                "blocked_403_count": self.blocked_403_count,
                "connect_tunnels_count": self.connect_tunnels_count,
                "proxy_cache_hits": self.proxy_cache_hits,
                "bytes_relayed": self.bytes_relayed,
                "shared_cache_stats": self.shared_cache.get_stats(),
            }
