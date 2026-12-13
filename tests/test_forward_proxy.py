"""Tests du serveur Forward Proxy local (Relais, Via, Auth 407, Retrait Proxy-Authorization, Filtrage 403, Tunnel CONNECT, Cache partagé)."""

from __future__ import annotations

from weblab.config import DEMO_PROXY_AUTH_PASS, DEMO_PROXY_AUTH_USER


def test_proxy_relay_via_header_and_shared_cache(lab_env) -> None:
    engine = lab_env["engine"]
    proxy = lab_env["proxy"]
    base = lab_env["demo"].base_url

    proxy.require_auth = False
    proxy.shared_cache.clear_all()
    proxy.shared_cache.enabled = True

    engine.configure_proxy(True, "127.0.0.1", proxy.port)

    # 1er passage -> Relais vers serveur démo (PROXY_MISS) + ajout de Via
    t1 = engine.execute("GET", f"{base}/exercice/social.html", use_cache=False, use_proxy=True)
    assert t1.response.status_code == 200
    assert "1.1 WebLab-Proxy" in t1.response.headers.get("Via", "")

    # 2e passage -> Servi par le cache partagé du Proxy !
    t2 = engine.execute("GET", f"{base}/exercice/social.html", use_cache=False, use_proxy=True)
    assert t2.response.status_code == 200
    assert t2.response.headers.get("X-WebLab-Proxy-Cache") == "HIT"
    assert proxy.proxy_cache_hits >= 1


def test_proxy_auth_407_and_header_stripping_rule(lab_env) -> None:
    """Vérifie le code 407 ET la règle du cours : Proxy-Authorization ne doit jamais être transmis au serveur Web."""
    engine = lab_env["engine"]
    proxy = lab_env["proxy"]
    base = lab_env["demo"].base_url

    proxy.require_auth = True
    proxy.shared_cache.enabled = False

    # 1. Sans identifiants -> 407 Proxy Authentication Required
    engine.configure_proxy(True, "127.0.0.1", proxy.port, "", "")
    t_407 = engine.execute("GET", f"{base}/exercice/social.html", use_cache=False, use_proxy=True)
    assert t_407.response.status_code == 407
    assert "Basic" in t_407.response.headers.get("Proxy-Authenticate", "")

    # 2. Avec identifiants sur TRACE -> le serveur d'origine renvoie exactement les en-têtes qu'il a reçus !
    engine.configure_proxy(True, "127.0.0.1", proxy.port, DEMO_PROXY_AUTH_USER, DEMO_PROXY_AUTH_PASS)
    t_trace = engine.execute("TRACE", f"{base}/exercice/social.html", use_cache=False, use_proxy=True)
    assert t_trace.response.status_code == 200
    origin_received = t_trace.response.text_preview
    assert "Via: 1.1 WebLab-Proxy" in origin_received
    assert "Proxy-Authorization" not in origin_received


def test_proxy_domain_filtering_403_and_connect_tunnel(lab_env) -> None:
    engine = lab_env["engine"]
    proxy = lab_env["proxy"]
    demo = lab_env["demo"]

    proxy.require_auth = False
    proxy.add_blocked_domain("interdit.isims.local")
    engine.configure_proxy(True, "127.0.0.1", proxy.port)

    t_blocked = engine.execute("GET", "http://interdit.isims.local/page.html", use_cache=False, use_proxy=True)
    assert t_blocked.response.status_code == 403

    # Test de la méthode CONNECT vers le serveur local
    t_conn = engine.execute("CONNECT", f"127.0.0.1:{demo.port}", use_cache=False, use_proxy=True)
    assert t_conn.response.status_code == 200
    assert proxy.connect_tunnels_count >= 1
