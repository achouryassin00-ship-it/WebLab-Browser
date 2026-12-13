"""Tests unitaires et d'intégration du moteur HTTP bas niveau et des connexions TCP (HTTP/1.0 vs HTTP/1.1)."""

from __future__ import annotations


def test_all_http_methods_and_chunked(lab_env) -> None:
    engine = lab_env["engine"]
    base = lab_env["demo"].base_url

    # 1. GET
    t_get = engine.execute("GET", f"{base}/exercice/social.html", use_cache=False)
    assert t_get.response.status_code == 200
    assert b"Bienvenue" in t_get.response.body

    # 2. HEAD (métadonnées présentes, corps vide)
    t_head = engine.execute("HEAD", f"{base}/exercice/social.html", use_cache=False)
    assert t_head.response.status_code == 200
    assert int(t_head.response.headers["Content-Length"]) > 100
    assert t_head.response.body == b""

    # 3. POST avec réponse Transfer-Encoding: chunked
    t_post = engine.execute(
        "POST",
        f"{base}/choix.php",
        body="valeur1=Apache&valeur2=ISIMS",
        use_cache=False,
    )
    assert t_post.response.status_code == 201
    assert t_post.response.is_chunked is True
    assert "Apache" in t_post.response.text_preview

    # 4. PUT & GET & DELETE sur le serveur local
    t_put = engine.execute("PUT", f"{base}/api/files/test_doc.txt", body=b"Bonjour ISIMS", use_cache=False)
    assert t_put.response.status_code in (200, 201)

    t_check = engine.execute("GET", f"{base}/api/files/test_doc.txt", use_cache=False)
    assert t_check.response.status_code == 200
    assert t_check.response.body == b"Bonjour ISIMS"

    t_del = engine.execute("DELETE", f"{base}/api/files/test_doc.txt", use_cache=False)
    assert t_del.response.status_code == 200

    t_gone = engine.execute("GET", f"{base}/api/files/test_doc.txt", use_cache=False)
    assert t_gone.response.status_code == 404

    # 5. TRACE & OPTIONS
    t_trace = engine.execute("TRACE", f"{base}/exercice/social.html", headers={"X-Diagnostic": "WebLab"}, use_cache=False)
    assert t_trace.response.status_code == 200
    assert b"X-Diagnostic: WebLab" in t_trace.response.body

    t_opt = engine.execute("OPTIONS", f"{base}/exercice/social.html", use_cache=False)
    assert t_opt.response.status_code == 200
    assert "TRACE" in t_opt.response.headers.get("Allow", "")


def test_http10_vs_http11_keep_alive_tcp_reuse(lab_env) -> None:
    engine = lab_env["engine"]
    pool = lab_env["tcp_pool"]
    base = lab_env["demo"].base_url

    pool.close_all_idle()
    t10 = engine.execute(
        "GET",
        f"{base}/exercice/social.html",
        http_version="HTTP/1.0",
        use_cache=False,
        fetch_subresources=True,
    )
    assert len(t10.sub_exchanges) == 3  # style.css, logo.png, rs.jpg
    assert t10.tcp_connections_opened == 4
    assert t10.tcp_connections_reused == 0

    pool.close_all_idle()
    t11 = engine.execute(
        "GET",
        f"{base}/exercice/social.html",
        http_version="HTTP/1.1",
        use_cache=False,
        fetch_subresources=True,
        close_connection_after=True,
    )
    assert len(t11.sub_exchanges) == 3
    assert t11.tcp_connections_opened == 1
    assert t11.tcp_connections_reused == 3


def test_redirects_301_and_302_followed(lab_env) -> None:
    engine = lab_env["engine"]
    base = lab_env["demo"].base_url

    for code in (301, 302):
        t_no_follow = engine.execute("GET", f"{base}/redirect/{code}", use_cache=False, follow_redirects=False)
        assert t_no_follow.response.status_code == code
        assert "/exercices/social.html" in t_no_follow.response.headers.get("Location", "")

        t_follow = engine.execute("GET", f"{base}/redirect/{code}", use_cache=False, follow_redirects=True)
        assert t_follow.response.status_code == 200
        assert b"Bienvenue" in t_follow.response.body


def test_sensitive_methods_blocked_on_external_hosts_by_default(lab_env) -> None:
    engine = lab_env["engine"]
    for sensitive_method in ("PUT", "DELETE", "TRACE", "CONNECT"):
        trace = engine.execute(sensitive_method, "https://example.com/resource", use_cache=False)
        assert trace.error != ""
        assert "Sécurité WebLab" in trace.error
