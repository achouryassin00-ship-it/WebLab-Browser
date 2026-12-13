"""Serveur HTTP/1.1 & HTTP/1.0 local intégré pour les démonstrations pédagogiques hors-ligne."""

from __future__ import annotations

import base64
from email.utils import formatdate, parsedate_to_datetime
from datetime import timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import time
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from weblab.config import (
    DEFAULT_DEMO_PORT,
    DEMO_SERVER_AUTH_PASS,
    DEMO_SERVER_AUTH_REALM,
    DEMO_SERVER_AUTH_USER,
    DEMO_STORAGE_DIR,
    LOCAL_HOST,
)
from weblab.core.knowledge import explain_status
from weblab.demo_server.assets_gen import ensure_demo_images
from weblab.logs.logger import NetworkLogger


class _QuietThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class DemoHttpServer:
    """
    Serveur Web local intégré reproduisant fidèlement les exercices du Prof. Mohamed Hadj Kacem :
    - /exercice/social.html, style.css, logo.png, rs.jpg (et /exercices/...)
    - Redirections 301 et 302
    - Cache HTTP (Cache-Control: max-age, no-cache, no-store, Expires, ETag, Last-Modified, 304 Not Modified)
    - Modification dynamique d'une ressource pour illustrer le passage 304 -> 200 OK
    - Authentification Basic 401 (WWW-Authenticate: Basic realm="isims", mohamed:hkm4c)
    - Cookies (Set-Cookie, Cookie, session SESSID, compteur de visites, Path, Secure, HttpOnly)
    - Transfer-Encoding: chunked (comme dans l'exercice choix.php du cours)
    - Méthodes GET, HEAD, POST, PUT, DELETE, TRACE, OPTIONS
    - Simulateur pour tous les codes de statut étudiés (200..504)
    """

    COURSE_HOST_DATE = "Thu, 02 Oct 2015 11:49:26 GMT"

    def __init__(self, port: int = DEFAULT_DEMO_PORT, logger: NetworkLogger | None = None) -> None:
        self.host = LOCAL_HOST
        self.port = port
        self.logger = logger
        self.static_dir = Path(__file__).resolve().parent / "static"
        ensure_demo_images(self.static_dir)

        self._lock = threading.RLock()
        self._server: _QuietThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

        # État dynamique des ressources (pour démontrer 304 Not Modified puis 200 OK après modification !)
        self._resource_overrides: dict[str, bytes] = {}
        self._resource_lastmod: dict[str, str] = {
            "social.html": self.COURSE_HOST_DATE,
            "style.css": self.COURSE_HOST_DATE,
            "logo.png": self.COURSE_HOST_DATE,
            "rs.jpg": self.COURSE_HOST_DATE,
        }
        self._social_redirect_mode: int | None = None  # None, 301, ou 302
        self._uploaded_files: dict[str, tuple[bytes, str, str]] = {}  # filename -> (bytes, content_type, last_mod)
        self._posts_store: list[dict[str, Any]] = []
        self.requests_served = 0

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def is_running(self) -> bool:
        return self._server is not None

    def reset_course_state(self) -> None:
        """Restaure l'état initial exact de l'exercice social.html du cours."""
        with self._lock:
            self._resource_overrides.clear()
            for name in ("social.html", "style.css", "logo.png", "rs.jpg"):
                self._resource_lastmod[name] = self.COURSE_HOST_DATE
            self._social_redirect_mode = None

    def mutate_social_resource(self, note_text: str | None = None) -> dict[str, str]:
        """Modifie réellement social.html sur le serveur local (nouveau contenu, nouvel ETag et Last-Modified)."""
        base_bytes = (self.static_dir / "social.html").read_bytes()
        stamp = formatdate(usegmt=True)
        banner = note_text or f"Mise à jour serveur effectuée à {stamp}"
        injected = base_bytes.decode("utf-8").replace(
            "<h2>Liste des produits</h2>",
            f"<h2>Liste des produits</h2><p style='color:#059669;font-weight:600;margin-top:6px;'>✦ {banner}</p>",
        )
        new_bytes = injected.encode("utf-8")
        new_etag = f'"{hashlib.md5(new_bytes).hexdigest()[:16]}"'
        with self._lock:
            self._resource_overrides["social.html"] = new_bytes
            self._resource_lastmod["social.html"] = stamp
        return {"last_modified": stamp, "etag": new_etag, "size": str(len(new_bytes))}

    def set_social_redirect_mode(self, code: int | None) -> None:
        with self._lock:
            self._social_redirect_mode = code

    def start(self, port: int | None = None) -> int:
        with self._lock:
            if self._server is not None:
                return self.port
            target_port = port if port is not None else self.port
            demo_ref = self

            class Handler(BaseHTTPRequestHandler):
                protocol_version = "HTTP/1.1"
                server_version = "Apache/3.2 (WebLab-Demo)"
                sys_version = ""

                def log_message(self, format: str, *args: Any) -> None:
                    # Désactive la sortie stderr brute; la journalisation passe par NetworkLogger
                    return

                def do_GET(self) -> None:
                    demo_ref._dispatch(self, "GET")

                def do_HEAD(self) -> None:
                    demo_ref._dispatch(self, "HEAD")

                def do_POST(self) -> None:
                    demo_ref._dispatch(self, "POST")

                def do_PUT(self) -> None:
                    demo_ref._dispatch(self, "PUT")

                def do_DELETE(self) -> None:
                    demo_ref._dispatch(self, "DELETE")

                def do_OPTIONS(self) -> None:
                    demo_ref._dispatch(self, "OPTIONS")

                def do_TRACE(self) -> None:
                    demo_ref._dispatch(self, "TRACE")

            try:
                srv = _QuietThreadingHTTPServer((LOCAL_HOST, target_port), Handler)
            except OSError:
                srv = _QuietThreadingHTTPServer((LOCAL_HOST, 0), Handler)

            self.port = int(srv.server_address[1])
            self._server = srv
            self._thread = threading.Thread(
                target=srv.serve_forever,
                name="WebLab-DemoHttpServer",
                daemon=True,
            )
            self._thread.start()

        if self.logger is not None:
            self.logger.log_event(
                component="Serveur Démo",
                method="START",
                url=self.base_url,
                status_code=200,
                details=f"Serveur Web pédagogique démarré sur {self.base_url}",
            )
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

    # --- Traitement des requêtes HTTP entrantes ---
    def _dispatch(self, handler: BaseHTTPRequestHandler, method: str) -> None:
        t0 = time.perf_counter()
        with self._lock:
            self.requests_served += 1

        parsed = urlparse(handler.path)
        path = unquote(parsed.path or "/")
        query = parse_qs(parsed.query)

        # Déterminer la politique de connexion TCP (HTTP/1.0 vs HTTP/1.1 Keep-Alive)
        req_ver = handler.request_version.upper()
        conn_hdr = (handler.headers.get("Connection") or "").lower()
        if req_ver == "HTTP/1.0":
            keep_alive = conn_hdr == "keep-alive"
        else:
            keep_alive = conn_hdr != "close"
        handler.close_connection = not keep_alive

        # Lecture éventuelle du corps de requête
        req_body = b""
        cl = handler.headers.get("Content-Length")
        if cl:
            try:
                n = max(0, int(cl))
                if n > 0:
                    req_body = handler.rfile.read(n)
            except Exception:
                pass

        # 1) Méthode OPTIONS
        if method == "OPTIONS":
            self._respond(
                handler,
                200,
                b"",
                keep_alive=keep_alive,
                extra_headers={
                    "Allow": "GET, HEAD, POST, PUT, DELETE, TRACE, OPTIONS",
                    "Access-Control-Allow-Methods": "GET, HEAD, POST, PUT, DELETE, TRACE, OPTIONS",
                },
                send_body=False,
                t0=t0,
            )
            return

        # 2) Méthode TRACE (retourne exactement la requête reçue — p. 51 & 144 du cours)
        if method == "TRACE":
            echo_lines = [f"{handler.command} {handler.path} {handler.request_version}"]
            for hk, hv in handler.headers.items():
                echo_lines.append(f"{hk}: {hv}")
            echo_payload = ("\r\n".join(echo_lines) + "\r\n\r\n").encode("iso-8859-1", errors="replace") + req_body
            self._respond(
                handler,
                200,
                echo_payload,
                content_type="message/http",
                keep_alive=keep_alive,
                t0=t0,
            )
            return

        # 3) Portail d'accueil local /
        if path in ("/", "/index.html"):
            if method not in ("GET", "HEAD"):
                self._respond_405(handler, "GET, HEAD, OPTIONS, TRACE", keep_alive, t0)
                return
            portal_html = self._build_home_portal_html().encode("utf-8")
            self._respond(
                handler,
                200,
                portal_html,
                content_type="text/html; charset=UTF-8",
                keep_alive=keep_alive,
                send_body=(method == "GET"),
                t0=t0,
            )
            return

        # 4) Redirections explicites 301 et 302
        if path == "/redirect/301":
            target = query.get("to", [f"{self.base_url}/exercices/social.html"])[0]
            body = f"<html><body>Redirection permanente 301 vers <a href='{target}'>{target}</a></body></html>".encode("utf-8")
            self._respond(
                handler,
                301,
                body,
                content_type="text/html; charset=UTF-8",
                keep_alive=keep_alive,
                extra_headers={"Location": target},
                send_body=(method == "GET"),
                t0=t0,
            )
            return

        if path == "/redirect/302":
            target = query.get("to", [f"{self.base_url}/exercices/social.html"])[0]
            body = f"<html><body>Redirection temporaire 302 vers <a href='{target}'>{target}</a></body></html>".encode("utf-8")
            self._respond(
                handler,
                302,
                body,
                content_type="text/html; charset=UTF-8",
                keep_alive=keep_alive,
                extra_headers={"Location": target},
                send_body=(method == "GET"),
                t0=t0,
            )
            return

        # 5) Ressources de l'exercice social.html (/exercice/... et /exercices/...)
        if path.startswith("/exercice/") or path.startswith("/exercices/"):
            if method not in ("GET", "HEAD"):
                self._respond_405(handler, "GET, HEAD", keep_alive, t0)
                return
            is_old_dir = path.startswith("/exercice/")
            rel_name = path.split("/", 2)[2]
            if rel_name == "sr.jpg":
                rel_name = "rs.jpg"  # Compatibilité avec la variante sr.jpg des diapositives

            # Si le mode redirection dynamique (Q2=302, Q3=301) est actif sur /exercice/social.html
            with self._lock:
                redir_mode = self._social_redirect_mode
            if is_old_dir and rel_name == "social.html" and redir_mode in (301, 302):
                new_loc = f"{self.base_url}/exercices/social.html"
                msg = f"<html><body>Document déplacé ({redir_mode}) vers {new_loc}</body></html>".encode("utf-8")
                self._respond(
                    handler,
                    redir_mode,
                    msg,
                    content_type="text/html; charset=UTF-8",
                    keep_alive=keep_alive,
                    extra_headers={"Location": new_loc},
                    send_body=(method == "GET"),
                    t0=t0,
                )
                return

            self._serve_course_static_resource(handler, method, rel_name, query, keep_alive, t0)
            return

        # 6) Espace protégé par Authentification Basic 401 (/prive/... ou /auth/basic)
        if path.startswith("/prive") or path == "/auth/basic":
            auth_hdr = handler.headers.get("Authorization", "")
            authenticated_user = self._verify_basic_auth(auth_hdr)
            if not authenticated_user:
                err_html = (
                    "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                    "<title>Erreur 401 : Nécessite une autorisation</title></head>"
                    "<body style='font-family:sans-serif;padding:28px;'>"
                    "<h2>Erreur 401 : Non autorisé (Unauthorized)</h2>"
                    "<p>Ce répertoire est protégé par un identifiant et un mot de passe Basic "
                    f"(<code>realm=\"{DEMO_SERVER_AUTH_REALM}\"</code>).</p>"
                    f"<p>Identifiants de démonstration du cours : <b>{DEMO_SERVER_AUTH_USER}</b> / <b>{DEMO_SERVER_AUTH_PASS}</b></p>"
                    "</body></html>"
                ).encode("utf-8")
                self._respond(
                    handler,
                    401,
                    err_html,
                    content_type="text/html; charset=UTF-8",
                    keep_alive=keep_alive,
                    extra_headers={"WWW-Authenticate": f'Basic realm="{DEMO_SERVER_AUTH_REALM}"'},
                    send_body=(method == "GET"),
                    t0=t0,
                )
                return

            ok_html = (
                "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                "<title>Espace Privé ISIMS — Authentifié</title></head>"
                "<body style='font-family:sans-serif;padding:28px;background:#f0fdf4;color:#064e3b;'>"
                f"<h2>Accès Autorisé (200 OK) — Bienvenue {authenticated_user} !</h2>"
                "<p>Votre en-tête <code>Authorization: Basic ...</code> a été validé avec succès par le serveur Web.</p>"
                "</body></html>"
            ).encode("utf-8")
            self._respond(
                handler,
                200,
                ok_html,
                content_type="text/html; charset=UTF-8",
                keep_alive=keep_alive,
                user=authenticated_user,
                send_body=(method == "GET"),
                t0=t0,
            )
            return

        # 7) Démonstration Cookies (/cookies/login, /cookies/profile, /cookies_exemple.html)
        if path in ("/cookies/login", "/login.cgi"):
            params = parse_qs(req_body.decode("utf-8", errors="replace")) if req_body else query
            username = params.get("username", [DEMO_SERVER_AUTH_USER])[0]
            exp_gmt = formatdate(time.time() + 3600, usegmt=True)
            set_cookies = [
                f"SESSID=hkm4c; Path=/; Expires={exp_gmt}; Max-Age=3600; HttpOnly",
                f"visites=1; Path=/; Max-Age=3600",
                f"utilisateur={username}; Path=/; Max-Age=3600",
            ]
            html_body = (
                "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>Session créée</title></head>"
                "<body style='font-family:sans-serif;padding:24px;'>"
                f"<h2>201 Créé — Session ouverte pour {username}</h2>"
                "<p>Le serveur a envoyé les en-têtes <code>Set-Cookie</code> (SESSID, visites, utilisateur).</p>"
                "<p><a href='/cookies/profile'>Consulter le profil avec envoi du Cookie</a></p>"
                "</body></html>"
            ).encode("utf-8")
            self._respond(
                handler,
                201,
                html_body,
                content_type="text/html; charset=UTF-8",
                keep_alive=keep_alive,
                set_cookies=set_cookies,
                send_body=(method != "HEAD"),
                t0=t0,
            )
            return

        if path in ("/cookies/profile", "/cookies_exemple.html"):
            raw_cookie = handler.headers.get("Cookie", "")
            parsed_cookies: dict[str, str] = {}
            for pair in raw_cookie.split(";"):
                if "=" in pair:
                    ck, cv = pair.split("=", 1)
                    parsed_cookies[ck.strip()] = cv.strip()
            visites = int(parsed_cookies.get("visites", "0")) + 1 if parsed_cookies.get("visites", "").isdigit() else 1
            nom = parsed_cookies.get("utilisateur", parsed_cookies.get("nom", "Invite"))
            sess = parsed_cookies.get("SESSID", "(aucune session)")

            items_li = "".join(f"<li><b>{k}</b> = <code>{v}</code></li>" for k, v in parsed_cookies.items())
            if not items_li:
                items_li = "<li><i>Aucun en-tête Cookie reçu dans la requête.</i></li>"

            html_body = (
                "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                "<title>Profil Session & Cookies</title></head>"
                "<body style='font-family:sans-serif;padding:24px;'>"
                f"<h2>Profil Utilisateur : {nom} (Visite n°{visites})</h2>"
                f"<p>Session active : <code>SESSID={sess}</code></p>"
                f"<h3>Cookies reçus par le serveur :</h3><ul>{items_li}</ul>"
                "</body></html>"
            ).encode("utf-8")
            self._respond(
                handler,
                200,
                html_body,
                content_type="text/html; charset=UTF-8",
                keep_alive=keep_alive,
                set_cookies=[f"visites={visites}; Path=/; Max-Age=3600"],
                send_body=(method != "HEAD"),
                t0=t0,
            )
            return

        # 8) Formulaire POST & Transfer-Encoding: chunked (/choix.php, /form_post.php, /chunked)
        if path in ("/choix.php", "/form_post.php", "/chunked"):
            if path in ("/choix.php", "/form_post.php") and method == "POST":
                form_data = parse_qs(req_body.decode("utf-8", errors="replace"))
                val1 = form_data.get("valeur1", ["Apache 2.4"])[0]
                val2 = form_data.get("valeur2", ["Etudiants ISIMS"])[0]
                with self._lock:
                    self._posts_store.append({"path": path, "data": form_data, "ts": time.time()})
                chunks = [
                    "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>Réponse Chunked POST</title></head><body style='font-family:sans-serif;padding:24px;'>",
                    "<h2>201 Créé — Récapitulatif des informations saisies (Chunked)</h2>",
                    f"<p><b>Valeur 1 :</b> {val1}</p>",
                    f"<p><b>Valeur 2 :</b> {val2}</p>",
                    "</body></html>",
                ]
                self._respond_chunked(handler, 201, "Created", chunks, keep_alive=keep_alive, t0=t0)
                return
            else:
                chunks = [
                    "Création et ",
                    "Administration des serveurs Web — ",
                    "Démonstration réelle Transfer-Encoding: chunked (HTTP/1.1).",
                ]
                self._respond_chunked(
                    handler,
                    200,
                    "OK",
                    chunks,
                    content_type="text/plain; charset=UTF-8",
                    keep_alive=keep_alive,
                    t0=t0,
                )
                return

        # 9) API REST locale pour POST, PUT et DELETE (/api/files/<nom> et /api/items)
        if path == "/api/items":
            if method == "POST":
                text_in = req_body.decode("utf-8", errors="replace")
                with self._lock:
                    item_id = len(self._posts_store) + 1
                    self._posts_store.append({"id": item_id, "payload": text_in})
                resp_json = f'{{"status": "created", "id": {item_id}, "received": {len(req_body)}}}'.encode("utf-8")
                self._respond(
                    handler,
                    201,
                    resp_json,
                    content_type="application/json; charset=UTF-8",
                    keep_alive=keep_alive,
                    extra_headers={"Location": f"{self.base_url}/api/items/{item_id}"},
                    t0=t0,
                )
                return
            elif method in ("GET", "HEAD"):
                with self._lock:
                    count = len(self._posts_store)
                resp_json = f'{{"count": {count}}}'.encode("utf-8")
                self._respond(
                    handler,
                    200,
                    resp_json,
                    content_type="application/json; charset=UTF-8",
                    keep_alive=keep_alive,
                    send_body=(method == "GET"),
                    t0=t0,
                )
                return
            self._respond_405(handler, "GET, HEAD, POST", keep_alive, t0)
            return

        if path.startswith("/api/files/"):
            fname = Path(path.split("/api/files/", 1)[1]).name or "ressource.txt"
            safe_disk_path = DEMO_STORAGE_DIR / fname
            if method == "PUT":
                ctype = handler.headers.get("Content-Type", "application/octet-stream")
                now_gmt = formatdate(usegmt=True)
                with self._lock:
                    already_existed = fname in self._uploaded_files or safe_disk_path.exists()
                    self._uploaded_files[fname] = (req_body, ctype, now_gmt)
                    safe_disk_path.write_bytes(req_body)
                code = 200 if already_existed else 201
                msg = f'{{"file": "{fname}", "bytes": {len(req_body)}, "action": "{"updated" if already_existed else "created"}"}}'.encode("utf-8")
                self._respond(
                    handler,
                    code,
                    msg,
                    content_type="application/json; charset=UTF-8",
                    keep_alive=keep_alive,
                    extra_headers={"Location": f"{self.base_url}/api/files/{fname}", "Last-Modified": now_gmt},
                    t0=t0,
                )
                return
            elif method in ("GET", "HEAD"):
                with self._lock:
                    stored = self._uploaded_files.get(fname)
                if stored is None and safe_disk_path.exists():
                    stored = (safe_disk_path.read_bytes(), "application/octet-stream", formatdate(usegmt=True))
                if stored is None:
                    self._respond_404(handler, path, keep_alive, method, t0)
                    return
                data, ctype, lmod = stored
                self._respond(
                    handler,
                    200,
                    data,
                    content_type=ctype,
                    keep_alive=keep_alive,
                    extra_headers={"Last-Modified": lmod},
                    send_body=(method == "GET"),
                    t0=t0,
                )
                return
            elif method == "DELETE":
                with self._lock:
                    existed = self._uploaded_files.pop(fname, None) is not None
                    if safe_disk_path.exists():
                        safe_disk_path.unlink(missing_ok=True)
                        existed = True
                if not existed:
                    self._respond_404(handler, path, keep_alive, method, t0)
                    return
                msg = f'{{"deleted": "{fname}", "status": "ok"}}'.encode("utf-8")
                self._respond(
                    handler,
                    200,
                    msg,
                    content_type="application/json; charset=UTF-8",
                    keep_alive=keep_alive,
                    t0=t0,
                )
                return
            else:
                self._respond_405(handler, "GET, HEAD, PUT, DELETE", keep_alive, t0)
                return

        # 10) Simulateur pédagogique de tous les codes de statut HTTP (/status/<code>)
        if path.startswith("/status/"):
            code_part = path.split("/status/", 1)[1].strip("/")
            if code_part.isdigit():
                code = int(code_part)
                self._serve_status_demo(handler, method, code, keep_alive, t0)
                return

        # Sinon : véritable erreur 404 personnalisée (Chapitre I, p. 21)
        self._respond_404(handler, path, keep_alive, method, t0)

    def _serve_course_static_resource(
        self,
        handler: BaseHTTPRequestHandler,
        method: str,
        rel_name: str,
        query: dict[str, list[str]],
        keep_alive: bool,
        t0: float,
    ) -> None:
        allowed_files = {
            "social.html": "text/html; charset=UTF-8",
            "style.css": "text/css; charset=UTF-8",
            "logo.png": "image/png",
            "rs.jpg": "image/jpeg",
        }
        if rel_name not in allowed_files:
            self._respond_404(handler, handler.path, keep_alive, method, t0)
            return

        with self._lock:
            if rel_name in self._resource_overrides:
                content = self._resource_overrides[rel_name]
            else:
                content = (self.static_dir / rel_name).read_bytes()
            last_mod_str = self._resource_lastmod.get(rel_name, self.COURSE_HOST_DATE)

        etag = f'"{hashlib.md5(content).hexdigest()[:16]}"'

        # Paramétrage flexible des directives Cache-Control pour tester max-age, no-cache, no-store
        cc_mode = query.get("cc", [""])[0].lower()
        max_age_param = query.get("max_age", ["432000"])[0]  # 5 jours = 432000s (Exercice.pdf !)
        try:
            max_age_sec = int(max_age_param)
        except ValueError:
            max_age_sec = 432000

        if cc_mode == "no-store":
            cc_header = "no-store"
            expires_hdr = "0"
        elif cc_mode == "no-cache":
            cc_header = "no-cache"
            expires_hdr = formatdate(time.time() - 60, usegmt=True)
        else:
            cc_header = f"public, max-age={max_age_sec}"
            expires_hdr = formatdate(time.time() + max_age_sec, usegmt=True)

        cache_headers = {
            "Cache-Control": cc_header,
            "Expires": expires_hdr,
            "Last-Modified": last_mod_str,
            "ETag": etag,
            "Accept-Ranges": "bytes",
        }

        # Vérification des en-têtes conditionnels If-None-Match et If-Modified-Since -> 304 Not Modified !
        inm = handler.headers.get("If-None-Match")
        ims = handler.headers.get("If-Modified-Since")

        not_modified = False
        if inm:
            candidates = [x.strip() for x in inm.split(",")]
            if etag in candidates or "*" in candidates:
                not_modified = True
        elif ims:
            try:
                ims_dt = parsedate_to_datetime(ims.strip())
                if ims_dt.tzinfo is None:
                    ims_dt = ims_dt.replace(tzinfo=timezone.utc)
                res_dt = parsedate_to_datetime(last_mod_str)
                if res_dt.tzinfo is None:
                    res_dt = res_dt.replace(tzinfo=timezone.utc)
                if int(res_dt.timestamp()) <= int(ims_dt.timestamp()):
                    not_modified = True
            except Exception:
                pass

        if not_modified:
            self._respond(
                handler,
                304,
                b"",
                keep_alive=keep_alive,
                extra_headers=cache_headers,
                send_body=False,
                t0=t0,
            )
            return

        self._respond(
            handler,
            200,
            content,
            content_type=allowed_files[rel_name],
            keep_alive=keep_alive,
            extra_headers=cache_headers,
            send_body=(method == "GET"),
            t0=t0,
        )

    def _serve_status_demo(
        self,
        handler: BaseHTTPRequestHandler,
        method: str,
        code: int,
        keep_alive: bool,
        t0: float,
    ) -> None:
        info = explain_status(code)
        extra: dict[str, str] = {}
        if code in (301, 302):
            extra["Location"] = f"{self.base_url}/exercice/social.html"
        elif code == 401:
            extra["WWW-Authenticate"] = f'Basic realm="{DEMO_SERVER_AUTH_REALM}"'
        elif code == 405:
            extra["Allow"] = "GET, HEAD"
        elif code == 407:
            extra["Proxy-Authenticate"] = 'Basic realm="private"'
        elif code == 206:
            extra["Content-Range"] = "bytes 0-127/512"

        if code in (204, 304):
            self._respond(
                handler,
                code,
                b"",
                reason=info.phrase_en,
                keep_alive=keep_alive,
                extra_headers=extra,
                send_body=False,
                t0=t0,
            )
            return

        html = (
            "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
            f"<title>HTTP {code} — {info.phrase_fr}</title></head>"
            "<body style='font-family:Segoe UI,sans-serif;padding:28px;background:#f8fafc;color:#0f172a;'>"
            "<div style='max-width:680px;margin:0 auto;background:#fff;border:1px solid #cbd5e1;"
            "border-radius:12px;padding:24px;'>"
            f"<span style='font-size:0.85rem;font-weight:700;color:#2563eb;'>{info.family}</span>"
            f"<h1 style='margin:8px 0;'>HTTP {code} {info.phrase_en} ({info.phrase_fr})</h1>"
            f"<p style='line-height:1.6;margin:12px 0;'>{info.explanation}</p>"
            f"<p style='background:#f1f5f9;padding:12px;border-radius:8px;font-size:0.9rem;'>"
            f"<b>Rapport avec le cours :</b> {info.course_use_case}</p>"
            "</div></body></html>"
        ).encode("utf-8")

        self._respond(
            handler,
            code,
            html,
            reason=info.phrase_en,
            content_type="text/html; charset=UTF-8",
            keep_alive=keep_alive,
            extra_headers=extra,
            send_body=(method != "HEAD"),
            t0=t0,
        )

    @staticmethod
    def _verify_basic_auth(auth_header: str) -> str | None:
        if not auth_header or not auth_header.lower().startswith("basic "):
            return None
        b64_token = auth_header.split(" ", 1)[1].strip().split(" ", 1)[0].strip()
        try:
            decoded = base64.b64decode(b64_token).decode("utf-8", errors="replace")
            if ":" not in decoded:
                return None
            u, p = decoded.split(":", 1)
            if u == DEMO_SERVER_AUTH_USER and p == DEMO_SERVER_AUTH_PASS:
                return u
            return None
        except Exception:
            return None

    def _respond_404(
        self,
        handler: BaseHTTPRequestHandler,
        path: str,
        keep_alive: bool,
        method: str,
        t0: float,
    ) -> None:
        html_404 = (
            "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>404 Non trouvé</title></head>"
            "<body style='font-family:Segoe UI,sans-serif;padding:28px;background:#fef2f2;color:#7f1d1d;'>"
            "<h2>Erreur 404 — Ressource non trouvée (Not Found)</h2>"
            f"<p>Le document demandé <code>{path}</code> n'existe pas sur ce serveur Web.</p>"
            "<p><a href='/'>Retour à l'accueil du serveur pédagogique</a> | "
            "<a href='/exercice/social.html'>Ouvrir l'exercice social.html</a></p>"
            "</body></html>"
        ).encode("utf-8")
        self._respond(
            handler,
            404,
            html_404,
            reason="Not Found",
            content_type="text/html; charset=UTF-8",
            keep_alive=keep_alive,
            send_body=(method != "HEAD"),
            t0=t0,
        )

    def _respond_405(
        self, handler: BaseHTTPRequestHandler, allow: str, keep_alive: bool, t0: float
    ) -> None:
        body = f"405 Method Not Allowed. Methodes autorisees : {allow}".encode("utf-8")
        self._respond(
            handler,
            405,
            body,
            reason="Method Not Allowed",
            content_type="text/plain; charset=UTF-8",
            keep_alive=keep_alive,
            extra_headers={"Allow": allow},
            t0=t0,
        )

    def _respond(
        self,
        handler: BaseHTTPRequestHandler,
        status_code: int,
        body: bytes,
        reason: str | None = None,
        content_type: str | None = None,
        keep_alive: bool = True,
        extra_headers: dict[str, str] | None = None,
        set_cookies: list[str] | None = None,
        user: str = "-",
        send_body: bool = True,
        t0: float = 0.0,
    ) -> None:
        phrase = reason or explain_status(status_code).phrase_en
        handler.send_response_only(status_code, phrase)
        handler.send_header("Date", formatdate(usegmt=True))
        handler.send_header("Server", "Apache/3.2 (WebLab-Demo)")
        if content_type:
            handler.send_header("Content-Type", content_type)
        if status_code not in (204, 304):
            handler.send_header("Content-Length", str(len(body)))
        if keep_alive:
            handler.send_header("Connection", "Keep-Alive")
            handler.send_header("Keep-Alive", "timeout=15, max=100")
        else:
            handler.send_header("Connection", "close")

        if extra_headers:
            for hk, hv in extra_headers.items():
                handler.send_header(hk, hv)
        if set_cookies:
            for sc in set_cookies:
                handler.send_header("Set-Cookie", sc)
        handler.end_headers()

        if send_body and body and status_code not in (204, 304):
            handler.wfile.write(body)
        handler.wfile.flush()

        if self.logger is not None:
            elapsed = (time.perf_counter() - t0) * 1000.0 if t0 else 0.0
            self.logger.log_event(
                component="Serveur Démo",
                method=handler.command,
                url=handler.path,
                http_version=handler.request_version,
                status_code=status_code,
                elapsed_ms=elapsed,
                bytes_transferred=len(body) if (send_body and status_code not in (204, 304)) else 0,
                client_ip=handler.client_address[0],
                user=user,
                referer=handler.headers.get("Referer", "-"),
                user_agent=handler.headers.get("User-Agent", "-"),
                details=f"{status_code} {phrase}",
            )

    def _respond_chunked(
        self,
        handler: BaseHTTPRequestHandler,
        status_code: int,
        reason: str,
        chunks: list[str],
        content_type: str = "text/html; charset=UTF-8",
        keep_alive: bool = True,
        t0: float = 0.0,
    ) -> None:
        handler.send_response_only(status_code, reason)
        handler.send_header("Date", formatdate(usegmt=True))
        handler.send_header("Server", "Apache/3.2 (WebLab-Demo)")
        handler.send_header("Content-Type", content_type)
        handler.send_header("Transfer-Encoding", "chunked")
        handler.send_header("Connection", "Keep-Alive" if keep_alive else "close")
        handler.end_headers()

        total_bytes = 0
        for idx, text_chunk in enumerate(chunks):
            data = text_chunk.encode("utf-8")
            total_bytes += len(data)
            comment = "; WebLab-Chunk" if idx == 0 else ""
            size_line = f"{len(data):X}{comment}\r\n".encode("ascii")
            handler.wfile.write(size_line + data + b"\r\n")
        handler.wfile.write(b"0\r\n\r\n")
        handler.wfile.flush()

        if self.logger is not None:
            elapsed = (time.perf_counter() - t0) * 1000.0 if t0 else 0.0
            self.logger.log_event(
                component="Serveur Démo",
                method=handler.command,
                url=handler.path,
                http_version=handler.request_version,
                status_code=status_code,
                elapsed_ms=elapsed,
                bytes_transferred=total_bytes,
                client_ip=handler.client_address[0],
                details=f"{status_code} {reason} (Transfer-Encoding: chunked, {len(chunks)} blocs)",
            )

    def _build_home_portal_html(self) -> str:
        return f"""<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <title>WebLab Browser — Portail Pédagogique Local</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
            background: #0b1120;
            color: #f8fafc;
            padding: 36px 24px;
            line-height: 1.6;
        }}
        .container {{ max-width: 1020px; margin: 0 auto; }}
        .hero {{
            background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
            border: 1px solid #334155;
            border-radius: 18px;
            padding: 28px 32px;
            margin-bottom: 26px;
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.35);
        }}
        .pill {{
            display: inline-block;
            background: rgba(56, 189, 248, 0.15);
            color: #38bdf8;
            border: 1px solid rgba(56, 189, 248, 0.35);
            border-radius: 999px;
            padding: 3px 12px;
            font-size: 0.8rem;
            font-weight: 700;
            margin-bottom: 10px;
        }}
        h1 {{ font-size: 2rem; margin-bottom: 8px; color: #ffffff; }}
        p.sub {{ color: #94a3b8; font-size: 1rem; }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
            gap: 18px;
        }}
        .card {{
            background: #131c31;
            border: 1px solid #26334d;
            border-radius: 14px;
            padding: 20px;
            transition: transform 0.15s ease, border-color 0.15s ease;
        }}
        .card:hover {{ transform: translateY(-2px); border-color: #38bdf8; }}
        .card h3 {{ color: #e2e8f0; margin-bottom: 8px; font-size: 1.08rem; }}
        .card p {{ color: #94a3b8; font-size: 0.88rem; margin-bottom: 14px; }}
        a.btn {{
            display: inline-block;
            background: #2563eb;
            color: #ffffff;
            text-decoration: none;
            padding: 7px 14px;
            border-radius: 8px;
            font-size: 0.86rem;
            font-weight: 600;
            margin-right: 6px;
            margin-top: 4px;
        }}
        a.btn.alt {{ background: #1e293b; border: 1px solid #475569; }}
        a.btn:hover {{ background: #1d4ed8; }}
        .status-strip {{
            margin-top: 24px;
            background: #131c31;
            border: 1px solid #26334d;
            border-radius: 14px;
            padding: 18px 20px;
        }}
        .status-strip h3 {{ margin-bottom: 10px; font-size: 1rem; }}
        .codes {{ display: flex; flex-wrap: wrap; gap: 8px; }}
        .codes a {{
            background: #1e293b;
            color: #cbd5e1;
            border: 1px solid #334155;
            border-radius: 6px;
            padding: 4px 10px;
            font-size: 0.82rem;
            text-decoration: none;
            font-family: Consolas, monospace;
        }}
        .codes a:hover {{ border-color: #38bdf8; color: #fff; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="hero">
            <span class="pill">SERVEUR WEB LOCAL ACTIF • {self.base_url}</span>
            <h1>Bienvenue sur WebLab Browser</h1>
            <p class="sub">
                Environnement de navigation Web Chromium et laboratoire d'analyse HTTP/1.0, HTTP/1.1,
                Cache, Proxy, Cookies, Authentification, DNS et Connexions TCP basé sur le cours de M. Mohamed Hadj Kacem.
            </p>
        </div>

        <div class="grid">
            <div class="card">
                <h3>1. Exercice Réseaux Sociaux (ISIMS)</h3>
                <p>Page complète composée de <code>social.html</code>, <code>style.css</code>, <code>logo.png</code> et <code>rs.jpg</code> avec Keep-Alive, ETag et Cache-Control.</p>
                <a class="btn" href="/exercice/social.html">Ouvrir social.html</a>
                <a class="btn alt" href="/redirect/302">Tester 302</a>
                <a class="btn alt" href="/redirect/301">Tester 301</a>
            </div>

            <div class="card">
                <h3>2. Authentification &amp; Sécurité (401)</h3>
                <p>Répertoire protégé par <code>WWW-Authenticate: Basic realm="isims"</code> (identifiants démo : <code>mohamed</code> / <code>hkm4c</code>).</p>
                <a class="btn" href="/prive/secret.html">Accéder à /prive/</a>
                <a class="btn alt" href="/status/403">Erreur 403</a>
            </div>

            <div class="card">
                <h3>3. Gestion des Sessions &amp; Cookies</h3>
                <p>Création de session via <code>Set-Cookie</code> (<code>SESSID</code>, <code>HttpOnly</code>, <code>Max-Age</code>) et lecture automatique de l'en-tête <code>Cookie</code>.</p>
                <a class="btn" href="/cookies/login">Créer Session (201)</a>
                <a class="btn alt" href="/cookies/profile">Voir Profil Cookies</a>
            </div>

            <div class="card">
                <h3>4. Encodage par blocs (Chunked)</h3>
                <p>Démonstration réelle de <code>Transfer-Encoding: chunked</code> avec tailles hexadécimales sur connexion HTTP/1.1.</p>
                <a class="btn" href="/chunked">Tester Chunked</a>
                <a class="btn alt" href="/exercice/introuvable.html">Tester 404</a>
            </div>
        </div>

        <div class="status-strip">
            <h3>Simulateur direct des codes de statut HTTP étudiés dans le cours :</h3>
            <div class="codes">
                <a href="/status/200">200</a>
                <a href="/status/201">201</a>
                <a href="/status/202">202</a>
                <a href="/status/204">204</a>
                <a href="/status/206">206</a>
                <a href="/status/301">301</a>
                <a href="/status/302">302</a>
                <a href="/status/304">304</a>
                <a href="/status/400">400</a>
                <a href="/status/401">401</a>
                <a href="/status/403">403</a>
                <a href="/status/404">404</a>
                <a href="/status/405">405</a>
                <a href="/status/407">407</a>
                <a href="/status/408">408</a>
                <a href="/status/409">409</a>
                <a href="/status/500">500</a>
                <a href="/status/502">502</a>
                <a href="/status/503">503</a>
                <a href="/status/504">504</a>
            </div>
        </div>
    </div>
</body>
</html>"""
