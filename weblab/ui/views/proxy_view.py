"""Console d'administration du serveur Forward Proxy local (Activation, Auth Basic 407, Filtrage, CONNECT, Via, Cache partagé)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from weblab.browser.interceptor import BrowserProfileController
from weblab.core.http_engine import HttpEngine
from weblab.proxy.forward_proxy import ForwardProxyServer
from weblab.storage.database import DatabaseManager


class ProxyConsoleView(QWidget):
    """Panneau de contrôle complet du Forward Proxy HTTP/HTTPS local (127.0.0.1 uniquement)."""

    proxyStateChanged = Signal()

    def __init__(
        self,
        proxy: ForwardProxyServer,
        engine: HttpEngine,
        profile_ctrl: BrowserProfileController,
        db: DatabaseManager,
        demo_base_url: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.proxy = proxy
        self.engine = engine
        self.profile_ctrl = profile_ctrl
        self.db = db
        self.demo_base_url = demo_base_url.rstrip("/")
        self._build_ui()
        self.refresh_view()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        t_col = QVBoxLayout()
        lbl_t = QLabel("Forward Proxy Local (HTTP / Tunnel HTTPS CONNECT)")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Écoute strictement sur 127.0.0.1 • Sécurité TLS préservée de bout en bout • Ajoute Via: 1.1 WebLab-Proxy • Retire Proxy-Authorization vers l'amont."
        )
        lbl_s.setObjectName("SectionSubtitle")
        t_col.addWidget(lbl_t)
        t_col.addWidget(lbl_s)
        top.addLayout(t_col, 1)

        self.lbl_state_badge = QLabel("○ Proxy Arrêté")
        self.lbl_state_badge.setObjectName("PillBadgeOff")
        top.addWidget(self.lbl_state_badge)

        self.btn_toggle_srv = QPushButton("Démarrer le Proxy Local")
        self.btn_toggle_srv.setObjectName("PrimaryButton")
        self.btn_toggle_srv.clicked.connect(self._toggle_proxy_server)
        top.addWidget(self.btn_toggle_srv)
        root.addLayout(top)

        # Barre de configuration (Port, Routage client, Auth 407, Cache partagé)
        cfg_card = QFrame()
        cfg_card.setObjectName("CardFrame")
        cfg_lay = QVBoxLayout(cfg_card)
        cfg_lay.setContentsMargins(14, 10, 14, 10)
        cfg_lay.setSpacing(8)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Adresse locale : 127.0.0.1  |  Port :"))
        self.spin_port = QSpinBox()
        self.spin_port.setRange(1024, 65535)
        self.spin_port.setValue(self.proxy.port)
        r1.addWidget(self.spin_port)

        self.chk_route_engine = QCheckBox("Router le Moteur HTTP via ce Proxy")
        self.chk_route_engine.toggled.connect(self._sync_routing)
        r1.addWidget(self.chk_route_engine)

        self.chk_route_chromium = QCheckBox("Router aussi le Navigateur Chromium via ce Proxy")
        self.chk_route_chromium.toggled.connect(self._sync_routing)
        r1.addWidget(self.chk_route_chromium)

        self.chk_shared_cache = QCheckBox("Cache partagé côté Proxy")
        self.chk_shared_cache.setChecked(self.proxy.shared_cache.enabled)
        self.chk_shared_cache.toggled.connect(self._on_toggle_proxy_cache)
        r1.addWidget(self.chk_shared_cache)
        r1.addStretch(1)
        cfg_lay.addLayout(r1)

        r2 = QHBoxLayout()
        self.chk_require_auth = QCheckBox("Exiger Authentification Basic (Code 407)")
        self.chk_require_auth.setChecked(self.proxy.require_auth)
        self.chk_require_auth.toggled.connect(self._on_auth_config_changed)

        self.edit_realm = QLineEdit(self.proxy.auth_realm)
        self.edit_realm.setFixedWidth(110)
        self.edit_realm.setPlaceholderText("Realm")
        self.edit_user = QLineEdit(self.proxy.auth_username)
        self.edit_user.setFixedWidth(120)
        self.edit_user.setPlaceholderText("Identifiant")
        self.edit_pass = QLineEdit(self.proxy.auth_password)
        self.edit_pass.setFixedWidth(120)
        self.edit_pass.setPlaceholderText("Mot de passe")
        self.chk_send_creds = QCheckBox("Auto-envoyer côté client")
        self.chk_send_creds.setChecked(True)
        self.chk_send_creds.toggled.connect(self._sync_routing)

        for w in (self.edit_realm, self.edit_user, self.edit_pass):
            w.textChanged.connect(self._on_auth_config_changed)

        r2.addWidget(self.chk_require_auth)
        r2.addWidget(QLabel("Realm :"))
        r2.addWidget(self.edit_realm)
        r2.addWidget(QLabel("Login :"))
        r2.addWidget(self.edit_user)
        r2.addWidget(QLabel("Mot de passe :"))
        r2.addWidget(self.edit_pass)
        r2.addWidget(self.chk_send_creds)
        r2.addStretch(1)
        cfg_lay.addLayout(r2)

        # Boutons de démonstration instantanée du Proxy
        r3 = QHBoxLayout()
        btn_test_relay = QPushButton("▶ Tester Relais HTTP + En-tête Via")
        btn_test_relay.clicked.connect(self._test_proxy_relay)
        btn_test_407 = QPushButton("▶ Tester Erreur 407 (Sans identifiants)")
        btn_test_407.clicked.connect(self._test_proxy_407)
        btn_test_block = QPushButton("▶ Tester Domaine Filtré (403 Forbidden)")
        btn_test_block.clicked.connect(self._test_blocked_domain)
        btn_clear_pcache = QPushButton("Vider le cache partagé du Proxy")
        btn_clear_pcache.clicked.connect(self._clear_proxy_cache)

        r3.addWidget(btn_test_relay)
        r3.addWidget(btn_test_407)
        r3.addWidget(btn_test_block)
        r3.addStretch(1)
        r3.addWidget(btn_clear_pcache)
        cfg_lay.addLayout(r3)
        root.addWidget(cfg_card)

        # Splitter : Filtrage des domaines à gauche | Statistiques & Journaux Proxy à droite
        splitter = QSplitter(Qt.Orientation.Horizontal)

        filter_card = QFrame()
        filter_card.setObjectName("CardFrame")
        f_lay = QVBoxLayout(filter_card)
        f_lay.setContentsMargins(12, 10, 12, 10)
        lbl_f = QLabel("Filtrage des Domaines Bloqués (403)")
        lbl_f.setObjectName("SectionTitle")
        f_lay.addWidget(lbl_f)

        add_dom_row = QHBoxLayout()
        self.edit_domain = QLineEdit()
        self.edit_domain.setPlaceholderText("ex: reseau-bloque.local")
        btn_add_dom = QPushButton("Bloquer")
        btn_add_dom.clicked.connect(self._add_domain)
        add_dom_row.addWidget(self.edit_domain, 1)
        add_dom_row.addWidget(btn_add_dom)
        f_lay.addLayout(add_dom_row)

        self.list_domains = QListWidget()
        f_lay.addWidget(self.list_domains, 1)

        btn_rem_dom = QPushButton("Débloquer le domaine sélectionné")
        btn_rem_dom.clicked.connect(self._remove_domain)
        f_lay.addWidget(btn_rem_dom)

        # Panneau droit : Compteurs & Logs Proxy
        logs_card = QFrame()
        logs_card.setObjectName("CardFrame")
        l_lay = QVBoxLayout(logs_card)
        l_lay.setContentsMargins(12, 10, 12, 10)

        top_l = QHBoxLayout()
        self.lbl_stats_line = QLabel("Requêtes : 0 | Défis 407 : 0 | Bloqués 403 : 0 | Tunnels CONNECT : 0 | Cache Proxy HIT : 0")
        self.lbl_stats_line.setObjectName("SectionTitle")
        btn_ref = QPushButton("Actualiser les journaux")
        btn_ref.clicked.connect(self.refresh_view)
        top_l.addWidget(self.lbl_stats_line, 1)
        top_l.addWidget(btn_ref)
        l_lay.addLayout(top_l)

        self.tbl_logs = QTableWidget(0, 5)
        self.tbl_logs.setHorizontalHeaderLabels(["Méthode", "Cible / URL", "Statut", "Octets", "Détails du Proxy"])
        self.tbl_logs.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_logs.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_logs.verticalHeader().setVisible(False)
        self.tbl_logs.setAlternatingRowColors(True)
        self.tbl_logs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_logs.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_logs.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_logs.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_logs.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        l_lay.addWidget(self.tbl_logs, 1)

        splitter.addWidget(filter_card)
        splitter.addWidget(logs_card)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 5)
        root.addWidget(splitter, 1)

    def _toggle_proxy_server(self) -> None:
        if self.proxy.is_running:
            self.proxy.stop()
            self.chk_route_engine.setChecked(False)
            self.chk_route_chromium.setChecked(False)
        else:
            port = self.proxy.start(self.spin_port.value())
            self.spin_port.setValue(port)
            self.chk_route_engine.setChecked(True)
        self._sync_routing()
        self.refresh_view()
        self.proxyStateChanged.emit()

    def _on_toggle_proxy_cache(self, enabled: bool) -> None:
        self.proxy.shared_cache.enabled = enabled
        self.refresh_view()

    def _on_auth_config_changed(self) -> None:
        self.proxy.require_auth = self.chk_require_auth.isChecked()
        self.proxy.auth_realm = self.edit_realm.text().strip() or "private"
        self.proxy.auth_username = self.edit_user.text().strip()
        self.proxy.auth_password = self.edit_pass.text().strip()
        self._sync_routing()
        self.proxyStateChanged.emit()

    def _sync_routing(self) -> None:
        running = self.proxy.is_running
        u = self.proxy.auth_username if (self.proxy.require_auth and self.chk_send_creds.isChecked()) else ""
        p = self.proxy.auth_password if (self.proxy.require_auth and self.chk_send_creds.isChecked()) else ""

        self.engine.configure_proxy(
            enabled=running and self.chk_route_engine.isChecked(),
            host="127.0.0.1",
            port=self.proxy.port,
            username=u,
            password=p,
        )
        self.profile_ctrl.apply_local_proxy_to_chromium(
            enabled=running and self.chk_route_chromium.isChecked(),
            host="127.0.0.1",
            port=self.proxy.port,
            username=u,
            password=p,
        )

    def _add_domain(self) -> None:
        d = self.edit_domain.text().strip()
        if d:
            self.proxy.add_blocked_domain(d)
            self.edit_domain.clear()
            self.refresh_view()

    def _remove_domain(self) -> None:
        item = self.list_domains.currentItem()
        if item:
            self.proxy.remove_blocked_domain(item.text())
            self.refresh_view()

    def _clear_proxy_cache(self) -> None:
        self.proxy.shared_cache.clear_all()
        self.refresh_view()

    def _ensure_started_for_test(self) -> None:
        if not self.proxy.is_running:
            port = self.proxy.start(self.spin_port.value())
            self.spin_port.setValue(port)
            self.proxyStateChanged.emit()

    def _test_proxy_relay(self) -> None:
        self._ensure_started_for_test()
        prev_cfg = (
            self.engine.proxy_enabled,
            self.engine.proxy_host,
            self.engine.proxy_port,
            self.engine.proxy_auth_user,
            self.engine.proxy_auth_pass,
        )
        try:
            u = self.proxy.auth_username if self.proxy.require_auth else ""
            p = self.proxy.auth_password if self.proxy.require_auth else ""
            self.engine.configure_proxy(True, "127.0.0.1", self.proxy.port, u, p)
            trace = self.engine.execute(
                "GET",
                f"{self.demo_base_url}/exercice/social.html",
                use_cache=False,
                use_proxy=True,
                close_connection_after=True,
                source_module="Proxy Lab",
                title="Test Relais Forward Proxy + En-tête Via",
            )
        finally:
            self.engine.configure_proxy(*prev_cfg)
        self.refresh_view()
        via_val = trace.response.headers.get("Via", "-")
        QMessageBox.information(
            self,
            "Test Relais Proxy réussi",
            f"Code reçu : {trace.response.status_code} {trace.response.reason_phrase}\n"
            f"En-tête Via observé : {via_val}\n"
            f"Octets reçus : {len(trace.response.body)}",
        )

    def _test_proxy_407(self) -> None:
        self._ensure_started_for_test()
        prev_auth = self.proxy.require_auth
        prev_cfg = (
            self.engine.proxy_enabled,
            self.engine.proxy_host,
            self.engine.proxy_port,
            self.engine.proxy_auth_user,
            self.engine.proxy_auth_pass,
        )
        try:
            self.proxy.require_auth = True
            self.engine.configure_proxy(True, "127.0.0.1", self.proxy.port, "", "")
            trace = self.engine.execute(
                "GET",
                f"{self.demo_base_url}/exercice/social.html",
                use_cache=False,
                use_proxy=True,
                close_connection_after=True,
                source_module="Proxy Lab",
                title="Test Défi 407 Proxy Authentication Required",
            )
        finally:
            self.proxy.require_auth = prev_auth
            self.engine.configure_proxy(*prev_cfg)
        self.refresh_view()
        p_auth = trace.response.headers.get("Proxy-Authenticate", "-")
        QMessageBox.information(
            self,
            "Défi 407 observé",
            f"Le Proxy a refusé le relais sans identifiants :\n"
            f"• Statut : {trace.response.status_code} {trace.response.reason_phrase}\n"
            f"• En-tête reçu : Proxy-Authenticate: {p_auth}",
        )

    def _test_blocked_domain(self) -> None:
        self._ensure_started_for_test()
        blocked_host = next(iter(self.proxy.blocked_domains), "pub-interdite.local")
        self.proxy.add_blocked_domain(blocked_host)
        prev_cfg = (
            self.engine.proxy_enabled,
            self.engine.proxy_host,
            self.engine.proxy_port,
            self.engine.proxy_auth_user,
            self.engine.proxy_auth_pass,
        )
        try:
            u = self.proxy.auth_username if self.proxy.require_auth else ""
            p = self.proxy.auth_password if self.proxy.require_auth else ""
            self.engine.configure_proxy(True, "127.0.0.1", self.proxy.port, u, p)
            trace = self.engine.execute(
                "GET",
                f"http://{blocked_host}/banniere.html",
                use_cache=False,
                use_proxy=True,
                close_connection_after=True,
                source_module="Proxy Lab",
                title=f"Test Filtrage Domaine Bloqué ({blocked_host})",
            )
        finally:
            self.engine.configure_proxy(*prev_cfg)
        self.refresh_view()
        QMessageBox.information(
            self,
            "Filtrage Domaine testé",
            f"Domaine testé : {blocked_host}\n"
            f"Réponse du Proxy : {trace.response.status_code} {trace.response.reason_phrase}",
        )

    def refresh_view(self) -> None:
        st = self.proxy.get_stats()
        running = st["running"]
        self.spin_port.setEnabled(not running)
        if running:
            self.lbl_state_badge.setText(f"● Actif sur 127.0.0.1:{st['port']}")
            self.lbl_state_badge.setObjectName("PillBadgeOk")
            self.btn_toggle_srv.setText("Arrêter le Proxy Local")
        else:
            self.lbl_state_badge.setText("○ Proxy Arrêté")
            self.lbl_state_badge.setObjectName("PillBadgeOff")
            self.btn_toggle_srv.setText("Démarrer le Proxy Local")
        self.lbl_state_badge.style().unpolish(self.lbl_state_badge)
        self.lbl_state_badge.style().polish(self.lbl_state_badge)

        self.lbl_stats_line.setText(
            f"Requêtes : {st['total_requests']}  |  Défis 407 : {st['auth_407_count']}  |  "
            f"Bloqués 403 : {st['blocked_403_count']}  |  Tunnels CONNECT : {st['connect_tunnels_count']}  |  "
            f"Cache Proxy HIT : {st['proxy_cache_hits']}  |  Relayé : {st['bytes_relayed']} o"
        )

        self.list_domains.clear()
        for dom in st["blocked_domains"]:
            self.list_domains.addItem(dom)

        logs = self.db.list_logs(component="Proxy", limit=80)
        self.tbl_logs.setRowCount(len(logs))
        for r, lg in enumerate(logs):
            code = lg["status_code"]
            col = "#10B981" if 200 <= code < 300 else ("#F59E0B" if code == 407 else "#EF4444")
            self.tbl_logs.setItem(r, 0, QTableWidgetItem(lg["method"]))
            self.tbl_logs.setItem(r, 1, QTableWidgetItem(lg["url"]))
            it_c = QTableWidgetItem(str(code))
            it_c.setForeground(QColor(col))
            self.tbl_logs.setItem(r, 2, it_c)
            self.tbl_logs.setItem(r, 3, QTableWidgetItem(str(lg["bytes_transferred"])))
            self.tbl_logs.setItem(r, 4, QTableWidgetItem(lg["details"]))
