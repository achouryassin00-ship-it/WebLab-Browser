"""Moteur HTTP pédagogique bas niveau sur sockets TCP/TLS brutes (HTTP/1.0 & HTTP/1.1, Cache, Cookies, Proxy, Trace)."""

from __future__ import annotations

import base64
from collections.abc import Callable
import gzip
from html.parser import HTMLParser
import time
from typing import Any
from urllib.parse import urljoin, urlparse
import zlib

from weblab.config import (
    DEFAULT_USER_AGENT,
    LOCAL_SAFE_HOSTS,
    SENSITIVE_HTTP_METHODS,
)
from weblab.core.cache_manager import HttpCacheManager, get_header_ci
from weblab.core.cookie_jar import CookieJarManager
from weblab.core.tcp_pool import ManagedSocket, TcpConnectionPool
from weblab.logs.logger import NetworkLogger
from weblab.models.network_models import (
    ExchangeTrace,
    HttpRequestData,
    HttpResponseData,
    SequenceEvent,
)


class _SubResourceHTMLParser(HTMLParser):
    """Extrait les feuilles CSS (<link rel='stylesheet'>) et images (<img>) d'une page HTML réelle."""

    def __init__(self) -> None:
        super().__init__()
        self.resources: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "").strip()
            if "stylesheet" in rel and href and not href.startswith("data:"):
                self.resources.append(href)
        elif t == "img":
            src = attr_map.get("src", "").strip()
            if src and not src.startswith("data:"):
                self.resources.append(src)


class SocketStreamReader:
    """Lecteur bufferisé sur socket TCP/TLS permettant de lire exactement les lignes CRLF et blocs HTTP."""

    def __init__(self, sock: Any) -> None:
        self.sock = sock
        self.buf = bytearray()

    def read_until(self, delimiter: bytes = b"\r\n\r\n", max_bytes: int = 262144) -> bytes:
        while delimiter not in self.buf:
            if len(self.buf) > max_bytes:
                raise ValueError("En-têtes HTTP trop volumineux.")
            chunk = self.sock.recv(8192)
            if not chunk:
                # Connexion fermée avant le délimiteur
                out = bytes(self.buf)
                self.buf.clear()
                return out
            self.buf.extend(chunk)
        idx = self.buf.index(delimiter) + len(delimiter)
        out = bytes(self.buf[:idx])
        del self.buf[:idx]
        return out

    def read_line(self) -> bytes:
        while b"\r\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                out = bytes(self.buf)
                self.buf.clear()
                return out
            self.buf.extend(chunk)
        idx = self.buf.index(b"\r\n") + 2
        out = bytes(self.buf[:idx])
        del self.buf[:idx]
        return out

    def read_exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(min(65536, max(4096, n - len(self.buf))))
            if not chunk:
                break
            self.buf.extend(chunk)
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def read_to_eof(self, max_bytes: int = 20 * 1024 * 1024) -> bytes:
        while len(self.buf) < max_bytes:
            chunk = self.sock.recv(16384)
            if not chunk:
                break
            self.buf.extend(chunk)
        out = bytes(self.buf)
        self.buf.clear()
        return out


class HttpEngine:
    """
    Moteur HTTP pédagogique exécutant de véritables requêtes HTTP/1.0 et HTTP/1.1 sur sockets TCP/SSL.
    Enregistre fidèlement chaque événement réseau réel pour le générateur de diagrammes de séquence.
    """

    def __init__(
        self,
        tcp_pool: TcpConnectionPool,
        cache: HttpCacheManager,
        cookies: CookieJarManager,
        logger: NetworkLogger | None = None,
    ) -> None:
        self.tcp_pool = tcp_pool
        self.cache = cache
        self.cookies = cookies
        self.logger = logger

        # Configuration Proxy active
        self.proxy_enabled = False
        self.proxy_host = "127.0.0.1"
        self.proxy_port = 18888
        self.proxy_auth_user = ""
        self.proxy_auth_pass = ""

        # Historique des traces pour les diagrammes et le tableau de bord
        self.traces: list[ExchangeTrace] = []
        self._trace_listeners: list[Callable[[ExchangeTrace], None]] = []

    def add_trace_listener(self, callback: Callable[[ExchangeTrace], None]) -> None:
        if callback not in self._trace_listeners:
            self._trace_listeners.append(callback)

    def configure_proxy(
        self,
        enabled: bool,
        host: str = "127.0.0.1",
        port: int = 18888,
        username: str = "",
        password: str = "",
    ) -> None:
        self.proxy_enabled = enabled
        self.proxy_host = host
        self.proxy_port = port
        self.proxy_auth_user = username
        self.proxy_auth_pass = password

    @staticmethod
    def encode_basic_auth(username: str, password: str) -> str:
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        return f"Basic {token}"

    @staticmethod
    def _validate_target_safety(method: str, host: str, allow_external_sensitive: bool) -> None:
        m = method.upper()
        h = host.lower()
        if m in SENSITIVE_HTTP_METHODS and not allow_external_sensitive:
            if h not in LOCAL_SAFE_HOSTS and not h.endswith(".local") and not h.endswith(".isims.com"):
                raise PermissionError(
                    f"Sécurité WebLab : la méthode sensible '{m}' est limitée par défaut au serveur local "
                    f"de démonstration (127.0.0.1 / localhost). Cible refusée : {host}."
                )

    def execute(
        self,
        method: str,
        url: str,
        http_version: str = "HTTP/1.1",
        headers: dict[str, str] | None = None,
        body: bytes | str = b"",
        use_cache: bool = True,
        use_cookies: bool = True,
        use_proxy: bool | None = None,
        follow_redirects: bool = False,
        max_redirects: int = 5,
        fetch_subresources: bool = False,
        close_connection_after: bool = False,
        allow_external_sensitive: bool = False,
        source_module: str = "HTTP Lab",
        title: str = "",
        timeout: float = 12.0,
    ) -> ExchangeTrace:
        """Exécute un échange HTTP complet et retourne sa trace réseau véridique."""
        t_start = time.perf_counter()
        m = method.upper().strip()
        ver = http_version.upper().strip()
        if ver not in ("HTTP/1.0", "HTTP/1.1"):
            ver = "HTTP/1.1"

        if "://" not in url and m != "CONNECT":
            url = "http://" + url

        raw_body = body.encode("utf-8") if isinstance(body, str) else bytes(body)
        proxy_active = self.proxy_enabled if use_proxy is None else use_proxy

        trace = ExchangeTrace(
            title=title or f"{m} {url} ({ver})",
            source_module=source_module,
        )

        last_managed_sock: ManagedSocket | None = None
        last_kept_alive = False

        try:
            current_url = url
            current_method = m
            current_body = raw_body
            base_headers = dict(headers or {})
            redirects_followed = 0

            while True:
                req_data, resp_data, managed_sock, kept_alive = self._execute_single_hop(
                    trace=trace,
                    t_origin=t_start,
                    method=current_method,
                    url=current_url,
                    http_version=ver,
                    custom_headers=base_headers,
                    body=current_body,
                    use_cache=use_cache,
                    use_cookies=use_cookies,
                    proxy_active=proxy_active,
                    allow_external_sensitive=allow_external_sensitive,
                    timeout=timeout,
                )
                trace.request = req_data
                trace.response = resp_data
                if managed_sock is not None:
                    last_managed_sock = managed_sock
                    last_kept_alive = kept_alive

                # Vérifier les redirections 301, 302, 303, 307, 308
                if (
                    follow_redirects
                    and resp_data.status_code in (301, 302, 303, 307, 308)
                    and redirects_followed < max_redirects
                ):
                    loc = get_header_ci(resp_data.headers, "Location")
                    if loc:
                        redirects_followed += 1
                        next_url = urljoin(current_url, loc.strip())
                        # Pour 301/302/303, un navigateur passe en GET sans corps
                        if resp_data.status_code in (301, 302, 303) and current_method not in ("GET", "HEAD"):
                            current_method = "GET"
                            current_body = b""
                        # Retirer un Host codé en dur si l'hôte change
                        for hk in list(base_headers.keys()):
                            if hk.lower() == "host":
                                base_headers.pop(hk)
                        current_url = next_url
                        continue
                break

            # Chargement optionnel des sous-ressources HTML (style.css, logo.png, rs.jpg...)
            if (
                fetch_subresources
                and current_method == "GET"
                and trace.response.status_code in (200, 304)
                and trace.response.body
            ):
                ctype = (get_header_ci(trace.response.headers, "Content-Type") or "").lower()
                if "text/html" in ctype or trace.response.body.lstrip().startswith(b"<"):
                    parser = _SubResourceHTMLParser()
                    try:
                        parser.feed(trace.response.body.decode("utf-8", errors="replace"))
                    except Exception:
                        pass

                    seen_sub: set[str] = set()
                    for rel_link in parser.resources:
                        sub_url = urljoin(current_url, rel_link)
                        if sub_url in seen_sub:
                            continue
                        seen_sub.add(sub_url)
                        sub_headers = {
                            k: v
                            for k, v in base_headers.items()
                            if k.lower() not in ("if-modified-since", "if-none-match", "content-length", "content-type", "host")
                        }
                        sub_req, sub_resp, sub_sock, sub_ka = self._execute_single_hop(
                            trace=trace,
                            t_origin=t_start,
                            method="GET",
                            url=sub_url,
                            http_version=ver,
                            custom_headers=sub_headers,
                            body=b"",
                            use_cache=use_cache,
                            use_cookies=use_cookies,
                            proxy_active=proxy_active,
                            allow_external_sensitive=allow_external_sensitive,
                            timeout=timeout,
                        )
                        if sub_sock is not None:
                            last_managed_sock = sub_sock
                            last_kept_alive = sub_ka
                        sub_trace = ExchangeTrace(
                            title=f"Sous-ressource GET {rel_link}",
                            source_module=source_module,
                            request=sub_req,
                            response=sub_resp,
                        )
                        trace.sub_exchanges.append(sub_trace)

            # Si demandé (ex: fin de chargement d'une page complète comme dans les schémas du cours), libérer TCP
            if close_connection_after and last_managed_sock is not None and last_kept_alive:
                self.tcp_pool.close_connection(last_managed_sock, reason="Libération TCP en fin de séquence")
                # Retirer du pool idle également
                with self.tcp_pool._lock:
                    bucket = self.tcp_pool._idle_pool.get(last_managed_sock.key, [])
                    if last_managed_sock in bucket:
                        bucket.remove(last_managed_sock)
                dest_actor = "Proxy" if proxy_active else "Serveur Web"
                trace.events.append(
                    SequenceEvent(
                        source=dest_actor,
                        target="Client",
                        event_type="tcp_close",
                        label="Libération TCP",
                        sublabel=f"Fermeture {last_managed_sock.conn_id}",
                        timestamp_ms=round((time.perf_counter() - t_start) * 1000.0, 2),
                    )
                )

        except Exception as exc:
            trace.error = str(exc)
            trace.response = HttpResponseData(
                http_version=ver,
                status_code=0,
                reason_phrase="Erreur Réseau / Sécurité",
                body=str(exc).encode("utf-8"),
            )
            trace.events.append(
                SequenceEvent(
                    source="Client",
                    target="Client",
                    event_type="note",
                    label=f"Erreur : {exc}",
                    timestamp_ms=round((time.perf_counter() - t_start) * 1000.0, 2),
                )
            )

        trace.total_elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        self._record_trace(trace)
        return trace

    def _execute_single_hop(
        self,
        trace: ExchangeTrace,
        t_origin: float,
        method: str,
        url: str,
        http_version: str,
        custom_headers: dict[str, str],
        body: bytes,
        use_cache: bool,
        use_cookies: bool,
        proxy_active: bool,
        allow_external_sensitive: bool,
        timeout: float,
    ) -> tuple[HttpRequestData, HttpResponseData, ManagedSocket | None, bool]:
        """Exécute un saut HTTP unique (avec consultation du cache, cookies, proxy éventuel et socket TCP/TLS)."""
        if method == "CONNECT":
            # Format CONNECT host:port HTTP/1.1
            target_hp = url.replace("https://", "").replace("http://", "").split("/")[0]
            if ":" in target_hp:
                host, port_s = target_hp.split(":", 1)
                port = int(port_s)
            else:
                host, port = target_hp, 443
            scheme = "http"
            path_with_query = f"{host}:{port}"
        else:
            parsed = urlparse(url)
            scheme = (parsed.scheme or "http").lower()
            host = parsed.hostname or "127.0.0.1"
            port = parsed.port or (443 if scheme == "https" else 80)
            path_with_query = parsed.path or "/"
            if parsed.query:
                path_with_query += f"?{parsed.query}"

        self._validate_target_safety(method, host, allow_external_sensitive)

        # Construction des en-têtes
        req_headers: dict[str, str] = {}
        default_host_hdr = host if port in (80, 443) else f"{host}:{port}"
        req_headers["Host"] = default_host_hdr
        req_headers["User-Agent"] = DEFAULT_USER_AGENT
        req_headers["Accept"] = "text/html, application/xhtml+xml, application/json, text/css, image/*, */*;q=0.8"
        req_headers["Accept-Language"] = "fr, en;q=0.8"
        req_headers["Accept-Encoding"] = "gzip, deflate, identity"

        # Politique de connexion par défaut selon la version HTTP du cours !
        if http_version == "HTTP/1.0":
            req_headers["Connection"] = "close"
        else:
            req_headers["Connection"] = "Keep-Alive"

        # Appliquer les en-têtes personnalisés de l'utilisateur (insensible à la casse pour remplacer les défauts)
        for ck, cv in custom_headers.items():
            for existing_k in list(req_headers.keys()):
                if existing_k.lower() == ck.lower():
                    req_headers.pop(existing_k)
            req_headers[ck] = cv

        # Injection automatique des cookies si activé et non surchargé manuellement
        if use_cookies and get_header_ci(req_headers, "Cookie") is None and method != "CONNECT":
            cookie_hdr = self.cookies.build_cookie_header(url)
            if cookie_hdr:
                req_headers["Cookie"] = cookie_hdr

        # Authentification Proxy automatique si configurée et non présente manuellement
        if (
            proxy_active
            and self.proxy_auth_user
            and get_header_ci(req_headers, "Proxy-Authorization") is None
        ):
            req_headers["Proxy-Authorization"] = self.encode_basic_auth(
                self.proxy_auth_user, self.proxy_auth_pass
            )

        if body and get_header_ci(req_headers, "Content-Length") is None:
            req_headers["Content-Length"] = str(len(body))
        if body and get_header_ci(req_headers, "Content-Type") is None:
            req_headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"

        # 1) Consultation du Cache HTTP pédagogique
        cache_entry = None
        short_res = path_with_query.split("?")[0].rsplit("/", 1)[-1] or "/"
        if use_cache and self.cache.enabled and method in ("GET", "HEAD"):
            decision = self.cache.lookup(method, url, req_headers)
            now_ms = round((time.perf_counter() - t_origin) * 1000.0, 2)

            if decision.status == "HIT" and decision.entry is not None:
                trace.events.append(
                    SequenceEvent(
                        source="Client",
                        target="Cache",
                        event_type="http_request",
                        label=f"{method} {path_with_query} {http_version}",
                        sublabel="Consultation du cache local",
                        timestamp_ms=now_ms,
                    )
                )
                cached_resp = self.cache.build_cached_response(decision.entry, method=method)
                trace.events.append(
                    SequenceEvent(
                        source="Cache",
                        target="Client",
                        event_type="cache_hit",
                        label=f"Cache HIT — {cached_resp.status_code} {cached_resp.reason_phrase}",
                        sublabel=f"{short_res} ({len(cached_resp.body)} octets économisés, 0 connexion TCP)",
                        details=decision.reason,
                        status_code=cached_resp.status_code,
                        timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                    )
                )
                req_obj = HttpRequestData(
                    method=method,
                    url=url,
                    path=path_with_query,
                    http_version=http_version,
                    headers=req_headers,
                    body=body,
                    raw_wire=f"[Servi directement par le Cache HTTP local — aucune trame envoyée sur le réseau]\r\n"
                    f"{method} {path_with_query} {http_version}\r\n"
                    + "".join(f"{k}: {v}\r\n" for k, v in req_headers.items()),
                )
                self._log_exchange("Cache HTTP", req_obj, cached_resp)
                return req_obj, cached_resp, None, False

            elif decision.status == "MISS":
                trace.events.append(
                    SequenceEvent(
                        source="Client",
                        target="Cache",
                        event_type="cache_miss",
                        label=f"Cache MISS ({short_res})",
                        sublabel=decision.reason,
                        timestamp_ms=now_ms,
                    )
                )
            elif decision.status == "REVALIDATE" and decision.entry is not None:
                cache_entry = decision.entry
                for hk, hv in (decision.conditional_headers or {}).items():
                    if get_header_ci(req_headers, hk) is None:
                        req_headers[hk] = hv
                cond_summary = ", ".join(f"{k}: {v}" for k, v in (decision.conditional_headers or {}).items())
                trace.events.append(
                    SequenceEvent(
                        source="Client",
                        target="Cache",
                        event_type="cache_revalidate",
                        label=f"Cache Expiré — Revalidation ({short_res})",
                        sublabel=cond_summary,
                        details=decision.reason,
                        timestamp_ms=now_ms,
                    )
                )

        # 2) Acquisition ou établissement de la connexion TCP / SSL
        conn_hdr = (get_header_ci(req_headers, "Connection") or "").lower()
        want_keep_alive = (http_version == "HTTP/1.1" and conn_hdr != "close") or (
            http_version == "HTTP/1.0" and conn_hdr == "keep-alive"
        )

        network_peer_actor = "Proxy" if proxy_active else "Serveur Web"

        if proxy_active:
            connect_scheme = "http"
            connect_host = self.proxy_host
            connect_port = self.proxy_port
            # Pour HTTPS via Proxy, on ouvre un tunnel CONNECT dédié
            allow_pool_reuse = want_keep_alive and (scheme != "https" and method != "CONNECT")
        else:
            connect_scheme = scheme
            connect_host = host
            connect_port = port
            allow_pool_reuse = want_keep_alive and method != "CONNECT"

        t_hop = time.perf_counter()
        managed_sock, was_reused, tcp_ms = self.tcp_pool.acquire(
            scheme=connect_scheme,
            host=connect_host,
            port=connect_port,
            allow_reuse=allow_pool_reuse,
            timeout=timeout,
            server_hostname=host if not proxy_active else None,
        )

        if was_reused:
            trace.tcp_connections_reused += 1
            trace.events.append(
                SequenceEvent(
                    source="Client",
                    target=network_peer_actor,
                    event_type="tcp_reuse",
                    label=f"Réutilisation connexion {managed_sock.conn_id} (Keep-Alive)",
                    sublabel=f"{managed_sock.local_addr} ⇄ {managed_sock.remote_addr}",
                    timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                )
            )
        else:
            trace.tcp_connections_opened += 1
            tls_note = f" + {managed_sock.tls_version}" if managed_sock.is_tls else ""
            trace.events.append(
                SequenceEvent(
                    source="Client",
                    target=network_peer_actor,
                    event_type="tcp_open",
                    label=f"Établissement TCP{tls_note}",
                    sublabel=f"{managed_sock.conn_id} ({managed_sock.remote_addr}) en {tcp_ms:.1f} ms",
                    timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                    duration_ms=tcp_ms,
                )
            )

        # Cas particulier : HTTPS à travers le Forward Proxy -> Tunnel HTTP CONNECT + TLS de bout en bout
        if proxy_active and scheme == "https" and method != "CONNECT":
            tunnel_target = f"{host}:{port}"
            connect_lines = [
                f"CONNECT {tunnel_target} {http_version}",
                f"Host: {tunnel_target}",
                f"User-Agent: {req_headers.get('User-Agent', DEFAULT_USER_AGENT)}",
            ]
            p_auth = get_header_ci(req_headers, "Proxy-Authorization")
            if p_auth:
                connect_lines.append(f"Proxy-Authorization: {p_auth}")
            connect_wire = "\r\n".join(connect_lines) + "\r\n\r\n"

            trace.events.append(
                SequenceEvent(
                    source="Client",
                    target="Proxy",
                    event_type="http_request",
                    label=f"CONNECT {tunnel_target} {http_version}",
                    sublabel="Demande d'ouverture de tunnel TCP pour TLS",
                    details=connect_wire,
                    timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                )
            )
            managed_sock.sock.sendall(connect_wire.encode("iso-8859-1"))
            tunnel_reader = SocketStreamReader(managed_sock.sock)
            tunnel_resp = self._parse_http_response(tunnel_reader, request_method="CONNECT")

            trace.events.append(
                SequenceEvent(
                    source="Proxy",
                    target="Client",
                    event_type="http_response",
                    label=f"{tunnel_resp.http_version} {tunnel_resp.status_code} {tunnel_resp.reason_phrase}",
                    sublabel="Réponse du Proxy au tunnel CONNECT",
                    details=tunnel_resp.raw_wire_headers,
                    status_code=tunnel_resp.status_code,
                    timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                )
            )

            if tunnel_resp.status_code != 200:
                # Ex: 407 Proxy Authentication Required ou 403 Domaine filtré
                self.tcp_pool.close_connection(managed_sock, reason=f"Tunnel refusé ({tunnel_resp.status_code})")
                tunnel_resp.via_proxy = True
                tunnel_resp.elapsed_ms = round((time.perf_counter() - t_hop) * 1000.0, 2)
                req_data = HttpRequestData(
                    method="CONNECT",
                    url=url,
                    path=tunnel_target,
                    http_version=http_version,
                    headers=req_headers,
                    raw_wire=connect_wire,
                )
                return req_data, tunnel_resp, managed_sock, False

            # Upgrade TLS de bout en bout vers le serveur Web réel (sans jamais désactiver TLS !)
            tls_ms = self.tcp_pool.upgrade_to_tls(managed_sock, server_hostname=host)
            trace.events.append(
                SequenceEvent(
                    source="Client",
                    target="Serveur Web",
                    event_type="tls_handshake",
                    label=f"Handshake {managed_sock.tls_version} à travers le tunnel Proxy",
                    sublabel=f"Chiffrement de bout en bout ({managed_sock.tls_cipher}) — {tls_ms:.1f} ms",
                    timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                    duration_ms=tls_ms,
                )
            )
            # Une fois le tunnel TLS établi, on parle directement au serveur Web d'origine :
            # on retire Proxy-Authorization pour ne jamais l'exposer à l'origine !
            for pk in list(req_headers.keys()):
                if pk.lower() == "proxy-authorization":
                    req_headers.pop(pk)
            network_peer_actor = "Serveur Web"

        # 3) Formatage de la requête HTTP réelle sur le fil
        if method == "CONNECT":
            request_target = path_with_query
        elif proxy_active and scheme == "http":
            # En HTTP via un forward proxy, la ligne de requête contient l'URL absolue (RFC 7230 / Cours Ch2)
            request_target = url
        else:
            request_target = path_with_query

        header_lines = [f"{method} {request_target} {http_version}"]
        for hk, hv in req_headers.items():
            header_lines.append(f"{hk}: {hv}")
        raw_head_str = "\r\n".join(header_lines) + "\r\n\r\n"
        wire_bytes = raw_head_str.encode("iso-8859-1", errors="replace") + body

        body_preview_str = ""
        if body:
            body_preview_str = body[:4096].decode("utf-8", errors="replace")
        raw_wire_display = raw_head_str + body_preview_str

        req_data = HttpRequestData(
            method=method,
            url=url,
            path=request_target,
            http_version=http_version,
            headers=req_headers,
            body=body,
            raw_wire=raw_wire_display,
        )

        # Annotations pédagogiques sur la flèche de requête du diagramme
        req_notes: list[str] = []
        if get_header_ci(req_headers, "If-Modified-Since"):
            req_notes.append(f"If-Modified-Since: {get_header_ci(req_headers, 'If-Modified-Since')}")
        if get_header_ci(req_headers, "If-None-Match"):
            req_notes.append(f"If-None-Match: {get_header_ci(req_headers, 'If-None-Match')}")
        if get_header_ci(req_headers, "Authorization"):
            req_notes.append("Authorization: Basic ***")
        if proxy_active and scheme == "http" and get_header_ci(req_headers, "Proxy-Authorization"):
            req_notes.append("Proxy-Authorization: Basic ***")
        if get_header_ci(req_headers, "Cookie"):
            req_notes.append(f"Cookie: {get_header_ci(req_headers, 'Cookie')}")

        trace.events.append(
            SequenceEvent(
                source="Client",
                target=network_peer_actor,
                event_type="http_request",
                label=f"{method} {request_target} {http_version}",
                sublabel=" | ".join(req_notes) if req_notes else f"Host: {req_headers.get('Host', host)}",
                details=raw_wire_display,
                timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
            )
        )

        # Envoi sur la socket (avec une tentative de reconnexion si une socket réutilisée venait juste de se fermer)
        try:
            managed_sock.sock.sendall(wire_bytes)
            reader = SocketStreamReader(managed_sock.sock)
            resp_data = self._parse_http_response(reader, request_method=method)
        except (ConnectionError, OSError, ValueError):
            if was_reused:
                self.tcp_pool.close_connection(managed_sock, reason="Socket Keep-Alive expirée côté serveur")
                managed_sock, was_reused, tcp_ms = self.tcp_pool.acquire(
                    scheme=connect_scheme,
                    host=connect_host,
                    port=connect_port,
                    allow_reuse=False,
                    timeout=timeout,
                    server_hostname=host if not proxy_active else None,
                )
                trace.tcp_connections_opened += 1
                managed_sock.sock.sendall(wire_bytes)
                reader = SocketStreamReader(managed_sock.sock)
                resp_data = self._parse_http_response(reader, request_method=method)
            else:
                self.tcp_pool.close_connection(managed_sock, reason="Erreur transmission HTTP")
                raise

        hop_ms = round((time.perf_counter() - t_hop) * 1000.0, 2)
        resp_data.elapsed_ms = hop_ms
        resp_data.tcp_connection_id = managed_sock.conn_id
        resp_data.tcp_reused = was_reused
        resp_data.local_addr = managed_sock.local_addr
        resp_data.remote_addr = managed_sock.remote_addr
        resp_data.tls_version = managed_sock.tls_version
        resp_data.tls_cipher = managed_sock.tls_cipher
        resp_data.via_proxy = proxy_active

        # Si la requête HTTP est passée par notre Forward Proxy local et a atteint le serveur d'origine
        # (présence de l'en-tête Via ou X-WebLab-Proxy-Hop), on illustre fidèlement le relais Proxy <-> Serveur Web !
        proxy_hop_status = get_header_ci(resp_data.headers, "X-WebLab-Proxy-Upstream")
        if proxy_active and scheme == "http" and resp_data.status_code != 407:
            if proxy_hop_status == "PROXY_CACHE_HIT":
                trace.events.append(
                    SequenceEvent(
                        source="Proxy",
                        target="Proxy",
                        event_type="cache_hit",
                        label=f"Cache Partagé Proxy HIT ({short_res})",
                        sublabel="Servi par le cache du Proxy sans solliciter le Serveur Web",
                        timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                    )
                )
            elif proxy_hop_status and proxy_hop_status != "BLOCKED":
                trace.events.append(
                    SequenceEvent(
                        source="Proxy",
                        target="Serveur Web",
                        event_type="http_request",
                        label=f"{method} {path_with_query} HTTP/1.1",
                        sublabel="Relais Proxy (sans Proxy-Authorization, avec Via: 1.1 WebLab-Proxy)",
                        timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                    )
                )
                trace.events.append(
                    SequenceEvent(
                        source="Serveur Web",
                        target="Proxy",
                        event_type="http_response",
                        label=f"{resp_data.http_version} {resp_data.status_code} {resp_data.reason_phrase}",
                        sublabel=f"{short_res} ({len(resp_data.body)} octets)",
                        status_code=resp_data.status_code,
                        timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                    )
                )

        # Annotations pédagogiques sur la flèche de réponse
        resp_notes: list[str] = [short_res] if method == "GET" and resp_data.status_code in (200, 304) else []
        if get_header_ci(resp_data.headers, "Location"):
            resp_notes.append(f"Location: {get_header_ci(resp_data.headers, 'Location')}")
        if get_header_ci(resp_data.headers, "WWW-Authenticate"):
            resp_notes.append(f"WWW-Authenticate: {get_header_ci(resp_data.headers, 'WWW-Authenticate')}")
        if get_header_ci(resp_data.headers, "Proxy-Authenticate"):
            resp_notes.append(f"Proxy-Authenticate: {get_header_ci(resp_data.headers, 'Proxy-Authenticate')}")
        if resp_data.set_cookies:
            resp_notes.append(f"Set-Cookie ({len(resp_data.set_cookies)})")
        if resp_data.is_chunked:
            resp_notes.append("Transfer-Encoding: chunked")

        trace.events.append(
            SequenceEvent(
                source=network_peer_actor,
                target="Client",
                event_type="http_response",
                label=f"{resp_data.http_version} {resp_data.status_code} {resp_data.reason_phrase}",
                sublabel=" | ".join(resp_notes) if resp_notes else f"{len(resp_data.body)} octets ({hop_ms:.1f} ms)",
                details=resp_data.raw_wire_headers + "\r\n" + resp_data.raw_wire_body_preview,
                status_code=resp_data.status_code,
                timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                duration_ms=hop_ms,
            )
        )

        # 4) Stockage des Cookies reçus (Set-Cookie)
        if use_cookies and resp_data.set_cookies:
            for raw_sc in resp_data.set_cookies:
                self.cookies.store_from_set_cookie_header(raw_sc, url)

        # 5) Mise à jour du Cache HTTP pédagogique (200 OK ou revalidation 304 Not Modified)
        if use_cache and self.cache.enabled and method in ("GET", "HEAD"):
            resp_data = self.cache.handle_server_response(
                method=method,
                url=url,
                request_headers=req_headers,
                response=resp_data,
                previous_entry=cache_entry,
            )

        # 6) Gestion de la persistance ou fermeture de la connexion TCP
        resp_conn = (get_header_ci(resp_data.headers, "Connection") or "").lower()
        if method == "CONNECT" or (proxy_active and scheme == "https"):
            server_allows_ka = False
        elif resp_data.http_version == "HTTP/1.0":
            server_allows_ka = want_keep_alive and resp_conn == "keep-alive"
        else:
            server_allows_ka = want_keep_alive and resp_conn != "close"

        was_closed = self.tcp_pool.release(managed_sock, keep_alive=server_allows_ka)
        if was_closed:
            trace.events.append(
                SequenceEvent(
                    source=network_peer_actor,
                    target="Client",
                    event_type="tcp_close",
                    label="Libération TCP",
                    sublabel=f"Fermeture {managed_sock.conn_id}",
                    timestamp_ms=round((time.perf_counter() - t_origin) * 1000.0, 2),
                )
            )

        self._log_exchange("Moteur HTTP", req_data, resp_data)
        return req_data, resp_data, managed_sock, not was_closed

    def _parse_http_response(self, reader: SocketStreamReader, request_method: str) -> HttpResponseData:
        """Lit et décode rigoureusement une réponse HTTP/1.0 ou HTTP/1.1 depuis la socket."""
        raw_header_block = reader.read_until(b"\r\n\r\n")
        if not raw_header_block:
            raise ConnectionError("Le serveur a fermé la connexion sans envoyer de réponse HTTP.")

        header_text = raw_header_block.decode("iso-8859-1", errors="replace")
        lines = header_text.split("\r\n")
        status_line = lines[0].strip()
        parts = status_line.split(" ", 2)
        if len(parts) < 2 or not parts[0].upper().startswith("HTTP/"):
            raise ValueError(f"Ligne de statut HTTP invalide : {status_line!r}")

        resp_ver = parts[0].upper()
        status_code = int(parts[1])
        reason = parts[2] if len(parts) > 2 else ""

        headers: dict[str, str] = {}
        set_cookies: list[str] = []
        for line in lines[1:]:
            if not line or ":" not in line:
                continue
            k, v = line.split(":", 1)
            k_clean = k.strip()
            v_clean = v.strip()
            if k_clean.lower() == "set-cookie":
                set_cookies.append(v_clean)
                if "Set-Cookie" in headers:
                    headers["Set-Cookie"] += f" | {v_clean}"
                else:
                    headers["Set-Cookie"] = v_clean
            else:
                headers[k_clean] = v_clean

        # Règles RFC 7230 : HEAD, CONNECT 200, 1xx, 204 et 304 n'ont JAMAIS de corps HTTP !
        no_body = (
            request_method.upper() == "HEAD"
            or (request_method.upper() == "CONNECT" and status_code == 200)
            or (100 <= status_code < 200)
            or status_code in (204, 304)
        )

        raw_wire_body_preview = ""
        is_chunked = False
        body_bytes = b""

        if not no_body:
            te = (get_header_ci(headers, "Transfer-Encoding") or "").lower()
            cl = get_header_ci(headers, "Content-Length")

            if "chunked" in te:
                is_chunked = True
                chunks: list[bytes] = []
                wire_preview_parts: list[str] = []
                while True:
                    size_line_bytes = reader.read_line()
                    if not size_line_bytes:
                        break
                    size_line_str = size_line_bytes.decode("iso-8859-1", errors="replace").strip()
                    wire_preview_parts.append(size_line_str)
                    # Ignorer les commentaires/extensions de chunk après ';' (étudié p. 181-185 du cours !)
                    hex_part = size_line_str.split(";", 1)[0].strip()
                    if not hex_part:
                        continue
                    chunk_size = int(hex_part, 16)
                    if chunk_size == 0:
                        # Lire le CRLF final / trailers éventuels
                        while True:
                            tr = reader.read_line()
                            if not tr or tr == b"\r\n":
                                break
                        break
                    chunk_data = reader.read_exact(chunk_size)
                    _crlf = reader.read_exact(2)
                    chunks.append(chunk_data)
                    if sum(len(x) for x in wire_preview_parts) < 2048:
                        wire_preview_parts.append(chunk_data[:512].decode("utf-8", errors="replace"))
                body_bytes = b"".join(chunks)
                raw_wire_body_preview = "\r\n".join(wire_preview_parts)
            elif cl is not None:
                try:
                    length = max(0, int(cl.strip()))
                except ValueError:
                    length = 0
                body_bytes = reader.read_exact(length) if length > 0 else b""
            else:
                # Lecture jusqu'à fermeture TCP (typique en HTTP/1.0 sans Content-Length)
                body_bytes = reader.read_to_eof()

        # Décompression transparente gzip / deflate si le serveur a compressé la réponse
        content_enc = (get_header_ci(headers, "Content-Encoding") or "").lower()
        if body_bytes and content_enc in ("gzip", "x-gzip"):
            try:
                body_bytes = gzip.decompress(body_bytes)
            except Exception:
                pass
        elif body_bytes and content_enc == "deflate":
            try:
                body_bytes = zlib.decompress(body_bytes)
            except Exception:
                try:
                    body_bytes = zlib.decompress(body_bytes, -zlib.MAX_WBITS)
                except Exception:
                    pass

        if not raw_wire_body_preview and body_bytes:
            ctype = (get_header_ci(headers, "Content-Type") or "").lower()
            if any(b_t in ctype for b_t in ("image/", "octet-stream", "pdf", "zip")):
                raw_wire_body_preview = f"[{len(body_bytes)} octets binaires ({ctype})]"
            else:
                raw_wire_body_preview = body_bytes[:2048].decode("utf-8", errors="replace")

        return HttpResponseData(
            http_version=resp_ver,
            status_code=status_code,
            reason_phrase=reason,
            headers=headers,
            set_cookies=set_cookies,
            body=body_bytes,
            raw_wire_headers=header_text,
            raw_wire_body_preview=raw_wire_body_preview,
            is_chunked=is_chunked,
        )

    def _log_exchange(self, component: str, req: HttpRequestData, resp: HttpResponseData) -> None:
        if self.logger is None:
            return
        self.logger.log_event(
            component=component,
            method=req.method,
            url=req.url,
            http_version=req.http_version,
            status_code=resp.status_code,
            elapsed_ms=resp.elapsed_ms,
            bytes_transferred=len(resp.body),
            cache_status=resp.cache_status,
            via_proxy=resp.via_proxy,
            referer=get_header_ci(req.headers, "Referer") or "-",
            user_agent=get_header_ci(req.headers, "User-Agent") or "-",
            details=f"{resp.reason_phrase} | TCP={resp.tcp_connection_id or 'Cache'}",
        )

    def _record_trace(self, trace: ExchangeTrace) -> None:
        self.traces.append(trace)
        if len(self.traces) > 250:
            self.traces = self.traces[-250:]
        for cb in list(self._trace_listeners):
            try:
                cb(trace)
            except Exception:
                pass
