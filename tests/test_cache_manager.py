"""Tests complets du Cache HTTP Pédagogique (MISS, HIT, Expiration, 304 Not Modified, 200 après modification, directives)."""

from __future__ import annotations


def test_cache_miss_hit_304_and_modified_200(lab_env) -> None:
    engine = lab_env["engine"]
    cache = lab_env["cache"]
    demo = lab_env["demo"]
    url = f"{demo.base_url}/exercice/social.html"

    cache.clear_all()
    cache.reset_stats()

    # 1. Premier appel -> Cache MISS
    t1 = engine.execute("GET", url, use_cache=True)
    assert t1.response.status_code == 200
    assert t1.response.cache_status == "MISS"

    # 2. Deuxième appel immédiat -> Cache HIT (0 connexion TCP !)
    t2 = engine.execute("GET", url, use_cache=True)
    assert t2.response.status_code == 200
    assert t2.response.cache_status == "HIT"
    assert t2.response.from_cache is True
    assert t2.tcp_connections_opened == 0
    assert t2.response.bytes_saved == len(t1.response.body)

    # 3. Expiration manuelle + Revalidation -> 304 Not Modified
    key = cache.make_key("GET", url)
    assert cache.expire_entry_manually(key) is True
    t3 = engine.execute("GET", url, use_cache=True)
    assert t3.response.status_code == 304
    assert t3.response.cache_status == "REVALIDATED_304"
    assert b"Bienvenue" in t3.response.body

    # 4. Modification réelle sur le serveur + Expiration -> 200 OK avec nouveau contenu
    demo.mutate_social_resource("Nouveau produit WebLab 2026")
    cache.expire_entry_manually(key)
    t4 = engine.execute("GET", url, use_cache=True)
    assert t4.response.status_code == 200
    assert t4.response.cache_status == "MODIFIED_200"
    assert "Nouveau produit WebLab 2026" in t4.response.text_preview

    stats = cache.get_stats()
    assert stats["hits"] >= 1
    assert stats["misses"] >= 1
    assert stats["revalidations_304"] >= 1
    assert stats["revalidations_200"] >= 1
    assert stats["total_bytes_saved"] > 0


def test_cache_control_no_store_and_no_cache(lab_env) -> None:
    engine = lab_env["engine"]
    cache = lab_env["cache"]
    base = lab_env["demo"].base_url

    cache.clear_all()

    # no-store : ne doit jamais être stocké
    url_ns = f"{base}/exercice/social.html?cc=no-store"
    t_ns = engine.execute("GET", url_ns, use_cache=True)
    assert t_ns.response.cache_status == "NO_STORE"
    assert cache.get_entry(cache.make_key("GET", url_ns)) is None

    # no-cache : stocké mais revalidé systématiquement (304 dès le 2e appel)
    url_nc = f"{base}/exercice/social.html?cc=no-cache"
    t_nc1 = engine.execute("GET", url_nc, use_cache=True)
    assert t_nc1.response.status_code == 200
    t_nc2 = engine.execute("GET", url_nc, use_cache=True)
    assert t_nc2.response.status_code == 304
    assert t_nc2.response.cache_status == "REVALIDATED_304"
