"""Fenêtre principale de WebLab Browser orchestrant le navigateur Chromium et tous les modules réseau."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from weblab.browser.interceptor import BrowserProfileController
from weblab.config import APP_NAME, APP_SUBTITLE, APP_VERSION
from weblab.core.cache_manager import HttpCacheManager
from weblab.core.cookie_jar import CookieJarManager
from weblab.core.dns_resolver import DnsResolver
from weblab.core.http_engine import HttpEngine
from weblab.core.tcp_pool import TcpConnectionPool
from weblab.demo_server.demo_http_server import DemoHttpServer
from weblab.demo_server.scenarios import ScenarioRunner
from weblab.logs.logger import NetworkLogger
from weblab.models.network_models import ExchangeTrace
from weblab.proxy.forward_proxy import ForwardProxyServer
from weblab.storage.database import DatabaseManager
from weblab.ui.icons import load_brand_icon
from weblab.ui.theme import DARK_PALETTE, LIGHT_PALETTE, build_stylesheet
from weblab.ui.views import (
    BrowserWorkspaceView,
    CacheManagerView,
    CookiesAndAuthView,
    DashboardView,
    DiagramStudioView,
    DnsTcpStatusView,
    HttpLabView,
    LogsAndApacheView,
    ProxyConsoleView,
    ScenariosView,
)
from weblab.ui.widgets.sidebar import ModernSidebar


class WebLabMainWindow(QMainWindow):
    """Fenêtre principale redimensionnable sans chevauchement ni débordement."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        super().__init__()
        self.dark_mode = True

        # 1. Initialisation des services et moteurs réels
        self.db = DatabaseManager(db_path=db_path)
        self.logger = NetworkLogger(self.db)
        self.dns_resolver = DnsResolver(self.db)
        self.cookie_jar = CookieJarManager(self.db)
        self.http_cache = HttpCacheManager(self.db, name="Cache HTTP Pédagogique WebLab")
        self.tcp_pool = TcpConnectionPool()
        self.http_engine = HttpEngine(
            tcp_pool=self.tcp_pool,
            cache=self.http_cache,
            cookies=self.cookie_jar,
            logger=self.logger,
        )

        # Démarrage automatique du serveur Web pédagogique local (127.0.0.1)
        self.demo_server = DemoHttpServer(logger=self.logger)
        self.demo_server.start()

        # Initialisation du serveur Forward Proxy local (activable à la demande)
        self.proxy_server = ForwardProxyServer(logger=self.logger)

        self.scenario_runner = ScenarioRunner(
            engine=self.http_engine,
            demo_server=self.demo_server,
            proxy_server=self.proxy_server,
            dns_resolver=self.dns_resolver,
        )

        self.profile_ctrl = BrowserProfileController(logger=self.logger, parent=self)

        # 2. Configuration de la fenêtre
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} — {APP_SUBTITLE}")
        self.setWindowIcon(load_brand_icon())
        self.setMinimumSize(1080, 680)
        self.resize(1380, 860)

        self._build_ui()
        self._register_shortcuts()
        self.apply_theme(dark_mode=True)
        self._update_sidebar_badges()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Barre latérale moderne
        self.sidebar = ModernSidebar()
        self.sidebar.sectionSelected.connect(self.switch_to_section)
        self.sidebar.themeToggleRequested.connect(self.toggle_theme)
        main_layout.addWidget(self.sidebar)

        # Pile des vues principales
        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack, 1)

        base_url = self.demo_server.base_url

        self.view_browser = BrowserWorkspaceView(
            db=self.db,
            profile_ctrl=self.profile_ctrl,
            http_engine=self.http_engine,
            home_url=base_url + "/",
        )
        self.view_http_lab = HttpLabView(engine=self.http_engine, demo_base_url=base_url)
        self.view_scenarios = ScenariosView(runner=self.scenario_runner, demo_base_url=base_url)
        self.view_diagrams = DiagramStudioView(engine=self.http_engine)
        self.view_cache = CacheManagerView(
            cache=self.http_cache,
            engine=self.http_engine,
            profile_ctrl=self.profile_ctrl,
            demo_base_url=base_url,
        )
        self.view_proxy = ProxyConsoleView(
            proxy=self.proxy_server,
            engine=self.http_engine,
            profile_ctrl=self.profile_ctrl,
            db=self.db,
            demo_base_url=base_url,
        )
        self.view_cookies_auth = CookiesAndAuthView(
            cookies=self.cookie_jar,
            engine=self.http_engine,
            proxy=self.proxy_server,
            demo_base_url=base_url,
        )
        self.view_dns_tcp = DnsTcpStatusView(
            dns_resolver=self.dns_resolver,
            tcp_pool=self.tcp_pool,
            engine=self.http_engine,
            scenario_runner=self.scenario_runner,
            demo_base_url=base_url,
        )
        self.view_dashboard = DashboardView(
            db=self.db,
            engine=self.http_engine,
            cache=self.http_cache,
            tcp_pool=self.tcp_pool,
            proxy=self.proxy_server,
            dns=self.dns_resolver,
        )
        self.view_logs_apache = LogsAndApacheView(db=self.db)

        self._section_map: dict[str, QWidget] = {
            "browser": self.view_browser,
            "http_lab": self.view_http_lab,
            "scenarios": self.view_scenarios,
            "diagrams": self.view_diagrams,
            "cache": self.view_cache,
            "proxy": self.view_proxy,
            "cookies_auth": self.view_cookies_auth,
            "dns_tcp": self.view_dns_tcp,
            "dashboard": self.view_dashboard,
            "logs_apache": self.view_logs_apache,
        }
        for widget in self._section_map.values():
            self.stack.addWidget(widget)

        # Connexions inter-modules fluides
        self.view_browser.openUrlInHttpLab.connect(self._open_url_in_lab)
        self.view_browser.openTraceInDiagrams.connect(self._open_trace_in_diagrams)
        self.view_http_lab.openTraceInDiagrams.connect(self._open_trace_in_diagrams)
        self.view_scenarios.openExerciseInBrowser.connect(self._open_url_in_browser)
        self.view_proxy.proxyStateChanged.connect(self._update_sidebar_badges)

    def _register_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+T"), self, activated=lambda: self._new_browser_tab())
        QShortcut(QKeySequence("Ctrl+L"), self, activated=lambda: self._focus_address_bar())
        QShortcut(QKeySequence("F5"), self, activated=lambda: self.view_browser._reload_tab())
        QShortcut(QKeySequence("F12"), self, activated=lambda: self.view_browser._toggle_inspector())
        QShortcut(QKeySequence("Ctrl+Shift+T"), self, activated=self.toggle_theme)

    def _new_browser_tab(self) -> None:
        self.sidebar.select_section("browser")
        self.view_browser.add_new_tab(self.demo_server.base_url + "/")

    def _focus_address_bar(self) -> None:
        self.sidebar.select_section("browser")
        self.view_browser.nav_bar.address_bar.setFocus()
        self.view_browser.nav_bar.address_bar.selectAll()

    def _open_url_in_lab(self, url: str) -> None:
        self.view_http_lab.load_url_into_lab(url)
        self.sidebar.select_section("http_lab")

    def _open_trace_in_diagrams(self, trace: ExchangeTrace) -> None:
        self.view_diagrams.display_trace(trace, animate=True)
        self.sidebar.select_section("diagrams")

    def _open_url_in_browser(self, url: str) -> None:
        self.sidebar.select_section("browser")
        self.view_browser.add_new_tab(url, "social.html (ISIMS)")

    def _update_sidebar_badges(self) -> None:
        self.sidebar.update_service_badges(
            demo_port=self.demo_server.port,
            proxy_running=self.proxy_server.is_running,
            proxy_port=self.proxy_server.port,
            proxy_auth=self.proxy_server.require_auth,
        )

    def switch_to_section(self, key: str) -> None:
        widget = self._section_map.get(key)
        if widget is None:
            return
        self.stack.setCurrentWidget(widget)

        # Rafraîchissement automatique des vues dynamiques à l'affichage
        if key == "cache":
            self.view_cache.refresh_view()
        elif key == "proxy":
            self.view_proxy.refresh_view()
        elif key == "cookies_auth":
            self.view_cookies_auth.refresh_cookies()
        elif key == "dns_tcp":
            self.view_dns_tcp.refresh_all()
        elif key == "dashboard":
            self.view_dashboard.refresh_dashboard()
        elif key == "logs_apache":
            self.view_logs_apache.refresh_logs()

    def toggle_theme(self) -> None:
        self.apply_theme(not self.dark_mode)

    def apply_theme(self, dark_mode: bool) -> None:
        self.dark_mode = dark_mode
        palette = DARK_PALETTE if dark_mode else LIGHT_PALETTE
        self.setStyleSheet(build_stylesheet(palette))
        self.sidebar.refresh_icons(dark_mode)
        self.view_browser.set_theme_mode(dark_mode)
        self.view_scenarios.set_theme_mode(dark_mode)
        self.view_diagrams.set_theme_mode(dark_mode)
        self.view_dashboard.set_theme_mode(dark_mode)

    def shutdown_services(self) -> None:
        self.profile_ctrl.apply_local_proxy_to_chromium(False)
        self.proxy_server.stop()
        self.demo_server.stop()
        self.tcp_pool.close_all_idle()
        self.db.close()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.shutdown_services()
        super().closeEvent(event)
