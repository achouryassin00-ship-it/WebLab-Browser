"""Tests de la résolution DNS réelle, des 23 en-têtes HTTP expliqués et des 19 codes de statut HTTP."""

from __future__ import annotations

from weblab.core.knowledge import explain_header, explain_status


REQUIRED_23_HEADERS = [
    "Host",
    "User-Agent",
    "Accept",
    "Accept-Language",
    "Accept-Encoding",
    "Connection",
    "Content-Type",
    "Content-Length",
    "Date",
    "Server",
    "Location",
    "Authorization",
    "Proxy-Authorization",
    "WWW-Authenticate",
    "Proxy-Authenticate",
    "Cookie",
    "Set-Cookie",
    "Cache-Control",
    "Expires",
    "Last-Modified",
    "If-Modified-Since",
    "ETag",
    "If-None-Match",
]

REQUIRED_19_STATUS_CODES = [
    200, 201, 202, 204,
    301, 302, 304,
    400, 401, 403, 404, 405, 407, 408, 409,
    500, 502, 503, 504,
]


def test_real_dns_resolution_localhost(lab_env) -> None:
    dns = lab_env["dns"]
    res = dns.resolve("http://localhost:18080/exercice/social.html")
    assert res.error == ""
    assert res.hostname == "localhost"
    assert res.fqdn == "localhost."
    assert res.elapsed_ms >= 0.0
    assert ("127.0.0.1" in res.ipv4_addresses) or ("::1" in res.ipv6_addresses)


def test_all_23_required_headers_explained() -> None:
    for h_name in REQUIRED_23_HEADERS:
        info = explain_header(h_name)
        assert info is not None, f"En-tête manquant dans la base pédagogique : {h_name}"
        assert len(info.summary) > 10
        assert len(info.course_detail) > 15


def test_all_19_required_status_codes_live_and_explained(lab_env) -> None:
    engine = lab_env["engine"]
    base = lab_env["demo"].base_url

    for code in REQUIRED_19_STATUS_CODES:
        st_info = explain_status(code)
        assert st_info.code == code
        assert len(st_info.explanation) > 10

        trace = engine.execute(
            "GET",
            f"{base}/status/{code}",
            use_cache=False,
            use_proxy=False,
            follow_redirects=False,
            close_connection_after=True,
        )
        assert trace.response.status_code == code
        if code in (204, 304):
            assert trace.response.body == b""
