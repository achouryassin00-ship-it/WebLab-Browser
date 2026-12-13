"""Atelier Cookies (Domain, Path, Expiration, Secure, HttpOnly) & Comparateur Authentification 401 vs 407."""

from __future__ import annotations

from datetime import datetime
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from weblab.config import (
    DEMO_PROXY_AUTH_PASS,
    DEMO_PROXY_AUTH_USER,
    DEMO_SERVER_AUTH_PASS,
    DEMO_SERVER_AUTH_USER,
)
from weblab.core.cookie_jar import CookieJarManager
from weblab.core.http_engine import HttpEngine
from weblab.models.network_models import CookieItem
from weblab.proxy.forward_proxy import ForwardProxyServer


class CookiesAndAuthView(QWidget):
    """Gestionnaire complet des Cookies HTTP et démonstrateur comparatif 401 Unauthorized vs 407 Proxy Auth."""

    def __init__(
        self,
        cookies: CookieJarManager,
        engine: HttpEngine,
        proxy: ForwardProxyServer,
        demo_base_url: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.cookies = cookies
        self.engine = engine
        self.proxy = proxy
        self.demo_base_url = demo_base_url.rstrip("/")
        self._cookie_items: list[CookieItem] = []
        self._build_ui()
        self.refresh_cookies()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        lbl_t = QLabel("Gestion des Cookies HTTP & Authentification (401 vs 407)")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Expérimentez le maintien de session (Set-Cookie / Cookie) et la différence fondamentale entre l'authentification Serveur Web (401) et Proxy (407)."
        )
        lbl_s.setObjectName("SectionSubtitle")
        root.addWidget(lbl_t)
        root.addWidget(lbl_s)

        tabs = QTabWidget()
        tabs.addTab(self._build_cookies_tab(), "🍪 Gestionnaire de Cookies (RFC && Cours)")
        tabs.addTab(self._build_auth_tab(), "🔐 Comparateur 401 (Serveur) vs 407 (Proxy)")
        root.addWidget(tabs, 1)

    def _build_cookies_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        # Formulaire de création / modification de cookie
        form_card = QFrame()
        form_card.setObjectName("CardFrame")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(12, 10, 12, 10)
        f_lay.setSpacing(8)

        r1 = QHBoxLayout()
        self.edit_c_name = QLineEdit("SESSID")
        self.edit_c_name.setPlaceholderText("Nom")
        self.edit_c_val = QLineEdit("hkm4c")
        self.edit_c_val.setPlaceholderText("Valeur")
        self.edit_c_domain = QLineEdit("127.0.0.1")
        self.edit_c_domain.setPlaceholderText("Domaine")
        self.edit_c_path = QLineEdit("/")
        self.edit_c_path.setPlaceholderText("Path")
        self.edit_c_path.setFixedWidth(90)

        self.spin_c_ttl = QSpinBox()
        self.spin_c_ttl.setRange(0, 86400 * 30)
        self.spin_c_ttl.setValue(3600)
        self.spin_c_ttl.setSuffix(" s (0=Session)")

        self.chk_c_secure = QCheckBox("Secure (HTTPS seul)")
        self.chk_c_httponly = QCheckBox("HttpOnly (Interdit au JS)")
        self.chk_c_httponly.setChecked(True)

        r1.addWidget(QLabel("Nom :"))
        r1.addWidget(self.edit_c_name)
        r1.addWidget(QLabel("Valeur :"))
        r1.addWidget(self.edit_c_val)
        r1.addWidget(QLabel("Domaine :"))
        r1.addWidget(self.edit_c_domain)
        r1.addWidget(QLabel("Path :"))
        r1.addWidget(self.edit_c_path)
        r1.addWidget(QLabel("Validité :"))
        r1.addWidget(self.spin_c_ttl)
        r1.addWidget(self.chk_c_secure)
        r1.addWidget(self.chk_c_httponly)
        f_lay.addLayout(r1)

        r2 = QHBoxLayout()
        btn_create = QPushButton("+ Enregistrer Cookie")
        btn_create.setObjectName("PrimaryButton")
        btn_create.clicked.connect(self._create_cookie_manual)

        btn_demo_login = QPushButton("▶ Login Serveur (Set-Cookie)")
        btn_demo_login.clicked.connect(self._trigger_server_set_cookie)

        btn_demo_send = QPushButton("▶ Lire Profil (Cookie)")
        btn_demo_send.clicked.connect(self._trigger_client_send_cookie)

        r2.addWidget(btn_create)
        r2.addWidget(btn_demo_login)
        r2.addWidget(btn_demo_send)
        r2.addStretch(1)

        btn_expire = QPushButton("Expirer")
        btn_expire.clicked.connect(self._expire_selected_cookie)
        btn_purge = QPushButton("Purger expirés")
        btn_purge.clicked.connect(self._purge_expired)
        btn_del = QPushButton("Supprimer")
        btn_del.clicked.connect(self._delete_selected_cookie)
        btn_clear = QPushButton("Tout vider")
        btn_clear.setObjectName("DangerButton")
        btn_clear.clicked.connect(self._clear_all_cookies)

        for b in (btn_expire, btn_purge, btn_del, btn_clear):
            r2.addWidget(b)
        f_lay.addLayout(r2)
        lay.addWidget(form_card)

        self.tbl_cookies = QTableWidget(0, 8)
        self.tbl_cookies.setHorizontalHeaderLabels(
            ["État", "Nom", "Valeur", "Domaine", "Path", "Expiration", "Secure", "HttpOnly"]
        )
        self.tbl_cookies.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_cookies.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_cookies.verticalHeader().setVisible(False)
        self.tbl_cookies.setAlternatingRowColors(True)
        hh = self.tbl_cookies.horizontalHeader()
        for col in (0, 1, 3, 4, 5, 6, 7):
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl_cookies, 1)

        self.lbl_cookie_status = QLabel("Prêt.")
        self.lbl_cookie_status.setObjectName("SectionSubtitle")
        lay.addWidget(self.lbl_cookie_status)
        return page

    def _build_auth_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        # Tableau synthèse pédagogique
        comp_card = QFrame()
        comp_card.setObjectName("CardFrame")
        c_lay = QVBoxLayout(comp_card)
        c_lay.setContentsMargins(14, 10, 14, 10)
        lbl_comp = QLabel(
            "Synthèse du cours (Chapitre II, p. 111-128) :\n"
            "• 401 Unauthorized : émis par le SERVEUR WEB final ➔ Défi : WWW-Authenticate: Basic realm=\"isims\" ➔ Réponse client : Authorization: Basic Base64(user:pass).\n"
            "• 407 Proxy Authentication Required : émis par le SERVEUR PROXY intermédiaire ➔ Défi : Proxy-Authenticate: Basic realm=\"private\" ➔ Réponse client : Proxy-Authorization: Basic Base64(user:pass) (consommé par le Proxy et JAMAIS transmis au Serveur Web !)."
        )
        lbl_comp.setWordWrap(True)
        c_lay.addWidget(lbl_comp)
        lay.addWidget(comp_card)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Colonne 401
        box_401 = QFrame()
        box_401.setObjectName("CardFrame")
        l401 = QVBoxLayout(box_401)
        l401.addWidget(QLabel("1. Authentification Serveur Web (401)"))
        row_u1 = QHBoxLayout()
        self.u401 = QLineEdit(DEMO_SERVER_AUTH_USER)
        self.p401 = QLineEdit(DEMO_SERVER_AUTH_PASS)
        row_u1.addWidget(QLabel("Login :"))
        row_u1.addWidget(self.u401)
        row_u1.addWidget(QLabel("Pass :"))
        row_u1.addWidget(self.p401)
        l401.addLayout(row_u1)

        row_b1 = QHBoxLayout()
        b_401_fail = QPushButton("Tester sans Authorization (401)")
        b_401_fail.clicked.connect(lambda: self._run_401_demo(with_creds=False))
        b_401_ok = QPushButton("Tester avec Authorization (200)")
        b_401_ok.setObjectName("PrimaryButton")
        b_401_ok.clicked.connect(lambda: self._run_401_demo(with_creds=True))
        row_b1.addWidget(b_401_fail)
        row_b1.addWidget(b_401_ok)
        l401.addLayout(row_b1)

        self.txt_401 = QTextEdit()
        self.txt_401.setReadOnly(True)
        self.txt_401.setPlaceholderText("Trame brute observée lors de l'accès à /prive/secret.html...")
        l401.addWidget(self.txt_401, 1)

        # Colonne 407
        box_407 = QFrame()
        box_407.setObjectName("CardFrame")
        l407 = QVBoxLayout(box_407)
        l407.addWidget(QLabel("2. Authentification Forward Proxy (407)"))
        row_u2 = QHBoxLayout()
        self.u407 = QLineEdit(DEMO_PROXY_AUTH_USER)
        self.p407 = QLineEdit(DEMO_PROXY_AUTH_PASS)
        row_u2.addWidget(QLabel("Login Proxy :"))
        row_u2.addWidget(self.u407)
        row_u2.addWidget(QLabel("Pass Proxy :"))
        row_u2.addWidget(self.p407)
        l407.addLayout(row_u2)

        row_b2 = QHBoxLayout()
        b_407_fail = QPushButton("Tester sans Proxy-Auth (407)")
        b_407_fail.clicked.connect(lambda: self._run_407_demo(with_creds=False))
        b_407_ok = QPushButton("Tester avec Proxy-Auth (200)")
        b_407_ok.setObjectName("PrimaryButton")
        b_407_ok.clicked.connect(lambda: self._run_407_demo(with_creds=True))
        row_b2.addWidget(b_407_fail)
        row_b2.addWidget(b_407_ok)
        l407.addLayout(row_b2)

        self.txt_407 = QTextEdit()
        self.txt_407.setReadOnly(True)
        self.txt_407.setPlaceholderText("Trame brute observée lors de la traversée du Forward Proxy local...")
        l407.addWidget(self.txt_407, 1)

        splitter.addWidget(box_401)
        splitter.addWidget(box_407)
        lay.addWidget(splitter, 1)
        return page

    # --- Actions Cookies ---
    def _create_cookie_manual(self) -> None:
        name = self.edit_c_name.text().strip()
        if not name:
            return
        ttl = self.spin_c_ttl.value()
        exp = (time.time() + ttl) if ttl > 0 else None
        item = CookieItem(
            name=name,
            value=self.edit_c_val.text().strip(),
            domain=self.edit_c_domain.text().strip() or "127.0.0.1",
            path=self.edit_c_path.text().strip() or "/",
            expires_at=exp,
            secure=self.chk_c_secure.isChecked(),
            http_only=self.chk_c_httponly.isChecked(),
        )
        self.cookies.set_cookie(item)
        self.lbl_cookie_status.setText(f"Cookie '{item.name}' enregistré pour {item.domain}{item.path}.")
        self.refresh_cookies()

    def _trigger_server_set_cookie(self) -> None:
        trace = self.engine.execute(
            "POST",
            f"{self.demo_base_url}/cookies/login",
            body="username=mohamed",
            use_cache=False,
            use_cookies=True,
            use_proxy=False,
            close_connection_after=True,
            source_module="Cookies Lab",
            title="Création de Cookies par Set-Cookie (/cookies/login)",
        )
        self.lbl_cookie_status.setText(
            f"Réponse {trace.response.status_code} : {len(trace.response.set_cookies)} en-tête(s) Set-Cookie traités."
        )
        self.refresh_cookies()

    def _trigger_client_send_cookie(self) -> None:
        trace = self.engine.execute(
            "GET",
            f"{self.demo_base_url}/cookies/profile",
            use_cache=False,
            use_cookies=True,
            use_proxy=False,
            close_connection_after=True,
            source_module="Cookies Lab",
            title="Envoi automatique de l'en-tête Cookie (/cookies/profile)",
        )
        sent = trace.request.headers.get("Cookie", "(aucun cookie éligible — vérifiez Expiration ou attribut Secure)")
        self.lbl_cookie_status.setText(f"En-tête envoyé au serveur : Cookie: {sent}")
        self.refresh_cookies()

    def _selected_cookie(self) -> CookieItem | None:
        r = self.tbl_cookies.currentRow()
        if 0 <= r < len(self._cookie_items):
            return self._cookie_items[r]
        return None

    def _expire_selected_cookie(self) -> None:
        c = self._selected_cookie()
        if c:
            self.cookies.expire_cookie_now(c.name, c.domain, c.path)
            self.lbl_cookie_status.setText(
                f"Cookie '{c.name}' marqué comme expiré : il ne sera plus transmis dans les futures requêtes."
            )
            self.refresh_cookies()

    def _purge_expired(self) -> None:
        n = self.cookies.purge_expired()
        self.lbl_cookie_status.setText(f"{n} cookie(s) expiré(s) purgé(s).")
        self.refresh_cookies()

    def _delete_selected_cookie(self) -> None:
        c = self._selected_cookie()
        if c:
            self.cookies.delete_cookie(c.name, c.domain, c.path)
            self.refresh_cookies()

    def _clear_all_cookies(self) -> None:
        self.cookies.clear_all()
        self.refresh_cookies()

    def refresh_cookies(self) -> None:
        self._cookie_items = self.cookies.list_all(include_expired=True)
        self.tbl_cookies.setRowCount(len(self._cookie_items))
        now = time.time()
        for r, c in enumerate(self._cookie_items):
            expired = c.is_expired(now)
            st_txt = "EXPIRÉ" if expired else ("SESSION" if c.expires_at is None else "ACTIF")
            st_col = "#EF4444" if expired else ("#38BDF8" if c.expires_at is None else "#10B981")
            exp_str = (
                "Fin de session"
                if c.expires_at is None
                else datetime.fromtimestamp(c.expires_at).strftime("%d/%m/%Y %H:%M:%S")
            )
            it_st = QTableWidgetItem(st_txt)
            it_st.setForeground(QColor(st_col))
            self.tbl_cookies.setItem(r, 0, it_st)
            self.tbl_cookies.setItem(r, 1, QTableWidgetItem(c.name))
            self.tbl_cookies.setItem(r, 2, QTableWidgetItem(c.value))
            self.tbl_cookies.setItem(r, 3, QTableWidgetItem(c.domain))
            self.tbl_cookies.setItem(r, 4, QTableWidgetItem(c.path))
            self.tbl_cookies.setItem(r, 5, QTableWidgetItem(exp_str))
            self.tbl_cookies.setItem(r, 6, QTableWidgetItem("Oui (HTTPS)" if c.secure else "Non"))
            self.tbl_cookies.setItem(r, 7, QTableWidgetItem("Oui" if c.http_only else "Non"))

    # --- Actions Comparateur 401 vs 407 ---
    def _run_401_demo(self, with_creds: bool) -> None:
        hdrs = {}
        if with_creds:
            hdrs["Authorization"] = self.engine.encode_basic_auth(self.u401.text(), self.p401.text())
        trace = self.engine.execute(
            "GET",
            f"{self.demo_base_url}/prive/secret.html",
            headers=hdrs,
            use_cache=False,
            use_proxy=False,
            close_connection_after=True,
            source_module="Auth 401 Lab",
        )
        self.txt_401.setPlainText(
            f">>> REQUÊTE ENVOYÉE AU SERVEUR WEB :\n{trace.request.raw_wire}\n"
            f"<<< RÉPONSE DU SERVEUR WEB :\n{trace.response.raw_wire_headers}\n{trace.response.text_preview}"
        )

    def _run_407_demo(self, with_creds: bool) -> None:
        if not self.proxy.is_running:
            self.proxy.start()
        prev_auth = self.proxy.require_auth
        prev_u, prev_p = self.proxy.auth_username, self.proxy.auth_password
        prev_cfg = (
            self.engine.proxy_enabled,
            self.engine.proxy_host,
            self.engine.proxy_port,
            self.engine.proxy_auth_user,
            self.engine.proxy_auth_pass,
        )
        try:
            self.proxy.require_auth = True
            u = self.u407.text() if with_creds else ""
            p = self.p407.text() if with_creds else ""
            self.engine.configure_proxy(True, "127.0.0.1", self.proxy.port, u, p)
            trace = self.engine.execute(
                "GET",
                f"{self.demo_base_url}/TRACE_CHECK" if False else f"{self.demo_base_url}/exercice/social.html",
                use_cache=False,
                use_proxy=True,
                close_connection_after=True,
                source_module="Auth 407 Lab",
            )
        finally:
            self.proxy.require_auth = prev_auth
            self.proxy.auth_username, self.proxy.auth_password = prev_u, prev_p
            self.engine.configure_proxy(*prev_cfg)

        self.txt_407.setPlainText(
            f">>> REQUÊTE ENVOYÉE AU PROXY LOCAL :\n{trace.request.raw_wire}\n"
            f"<<< RÉPONSE REÇUE VIA LE PROXY :\n{trace.response.raw_wire_headers}"
        )
