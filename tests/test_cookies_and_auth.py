"""Tests de la gestion des Cookies (Domain, Path, Expiration, Secure, HttpOnly) et de l'Authentification 401."""

from __future__ import annotations

import time

from weblab.config import DEMO_SERVER_AUTH_PASS, DEMO_SERVER_AUTH_USER
from weblab.models.network_models import CookieItem


def test_cookies_lifecycle_secure_httponly_path_and_expiration(lab_env) -> None:
    cookies = lab_env["cookies"]
    engine = lab_env["engine"]
    base = lab_env["demo"].base_url

    cookies.clear_all()

    # 1. Cycle complet via le serveur démo (Set-Cookie -> Cookie)
    t_login = engine.execute("POST", f"{base}/cookies/login", body="username=mohamed", use_cookies=True)
    assert t_login.response.status_code == 201
    assert len(t_login.response.set_cookies) >= 2

    t_prof = engine.execute("GET", f"{base}/cookies/profile", use_cookies=True, use_cache=False)
    assert t_prof.response.status_code == 200
    assert "SESSID=hkm4c" in t_prof.request.headers.get("Cookie", "")

    # 2. Attribut Secure (transmis uniquement en https://) et HttpOnly (invisible au JS)
    cookies.set_cookie(
        CookieItem(
            name="JETON_TLS",
            value="secret99",
            domain="exemple-sec.local",
            path="/admin",
            secure=True,
            http_only=True,
        )
    )
    # Sur http:// -> refusé à cause de Secure
    assert cookies.get_cookies_for_url("http://exemple-sec.local/admin/panel") == []
    # Sur https:// mais mauvais Path -> refusé
    assert cookies.get_cookies_for_url("https://exemple-sec.local/public") == []
    # Sur https:// et bon Path -> transmis sur HTTP, mais masqué pour JavaScript (HttpOnly)
    assert len(cookies.get_cookies_for_url("https://exemple-sec.local/admin/panel", for_javascript=False)) == 1
    assert cookies.get_cookies_for_url("https://exemple-sec.local/admin/panel", for_javascript=True) == []

    # 3. Expiration et suppression
    cookies.set_cookie(
        CookieItem(
            name="TEMP",
            value="123",
            domain="exemple-sec.local",
            path="/",
            expires_at=time.time() - 10,
        )
    )
    assert cookies.get_cookies_for_url("https://exemple-sec.local/") == []


def test_server_authentication_401_vs_authorized_200(lab_env) -> None:
    engine = lab_env["engine"]
    base = lab_env["demo"].base_url

    t_unauth = engine.execute("GET", f"{base}/prive/secret.html", use_cache=False)
    assert t_unauth.response.status_code == 401
    assert 'Basic realm="isims"' in t_unauth.response.headers.get("WWW-Authenticate", "")

    bad_hdr = {"Authorization": engine.encode_basic_auth("mohamed", "mauvais_mdp")}
    t_wrong = engine.execute("GET", f"{base}/prive/secret.html", headers=bad_hdr, use_cache=False)
    assert t_wrong.response.status_code == 401

    good_hdr = {"Authorization": engine.encode_basic_auth(DEMO_SERVER_AUTH_USER, DEMO_SERVER_AUTH_PASS)}
    t_ok = engine.execute("GET", f"{base}/prive/secret.html", headers=good_hdr, use_cache=False)
    assert t_ok.response.status_code == 200
    assert "Bienvenue mohamed" in t_ok.response.text_preview
