"""Fixtures Pytest isolées pour tester tous les composants réseau, SQLite et UI de WebLab Browser."""

from __future__ import annotations

import os
from pathlib import Path

# Permet l'exécution automatisée de QtWebEngine sous conteneur/sandbox CI Windows imbriqué
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

import pytest

from weblab.core.cache_manager import HttpCacheManager
from weblab.core.cookie_jar import CookieJarManager
from weblab.core.dns_resolver import DnsResolver
from weblab.core.http_engine import HttpEngine
from weblab.core.tcp_pool import TcpConnectionPool
from weblab.demo_server.demo_http_server import DemoHttpServer
from weblab.demo_server.scenarios import ScenarioRunner
from weblab.logs.logger import NetworkLogger
from weblab.proxy.forward_proxy import ForwardProxyServer
from weblab.storage.database import DatabaseManager


@pytest.fixture()
def lab_env(tmp_path: Path):
    """Environnement complet isolé (SQLite temporaire, Serveur Démo et Forward Proxy sur ports éphémères)."""
    db = DatabaseManager(db_path=tmp_path / "test_weblab.sqlite3")
    logger = NetworkLogger(db)
    dns = DnsResolver(db)
    cookies = CookieJarManager(db)
    cache = HttpCacheManager(db, name="Test Cache")
    tcp_pool = TcpConnectionPool()
    engine = HttpEngine(tcp_pool=tcp_pool, cache=cache, cookies=cookies, logger=logger)

    demo = DemoHttpServer(port=0, logger=logger)
    demo.start(port=0)

    proxy = ForwardProxyServer(port=0, logger=logger)
    proxy.start(port=0)

    runner = ScenarioRunner(engine=engine, demo_server=demo, proxy_server=proxy, dns_resolver=dns)

    yield {
        "db": db,
        "logger": logger,
        "dns": dns,
        "cookies": cookies,
        "cache": cache,
        "tcp_pool": tcp_pool,
        "engine": engine,
        "demo": demo,
        "proxy": proxy,
        "runner": runner,
    }

    proxy.stop()
    demo.stop()
    tcp_pool.close_all_idle()
    db.close()
