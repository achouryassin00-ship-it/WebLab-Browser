"""Laboratoire HTTP pédagogique intégré (8 méthodes, HTTP/1.0 & 1.1, En-têtes expliqués, Corps, Trames brutes)."""

from __future__ import annotations

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from weblab.config import DEMO_SERVER_AUTH_PASS, DEMO_SERVER_AUTH_USER
from weblab.core.http_engine import HttpEngine
from weblab.core.knowledge import HTTP_HEADERS_KNOWLEDGE, explain_header, explain_status
from weblab.models.network_models import ExchangeTrace


class _LabRequestThread(QThread):
    completed = Signal(object)

    def __init__(self, engine: HttpEngine, kwargs: dict, parent=None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.kwargs = kwargs

    def run(self) -> None:
        trace = self.engine.execute(**self.kwargs)
        self.completed.emit(trace)


class HttpLabView(QWidget):
    """Atelier d'expérimentation protocolaire HTTP/1.0 et HTTP/1.1 sur sockets TCP/TLS réelles."""

    openTraceInDiagrams = Signal(object)  # ExchangeTrace

    def __init__(self, engine: HttpEngine, demo_base_url: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.demo_base_url = demo_base_url.rstrip("/")
        self._last_trace: ExchangeTrace | None = None
        self._worker: _LabRequestThread | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # En-tête de vue
        top_hdr = QHBoxLayout()
        title_box = QVBoxLayout()
        lbl_t = QLabel("Laboratoire Protocolaire HTTP/1.0 & HTTP/1.1")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Forgez et inspectez de véritables requêtes sur sockets TCP/SSL brutes • Sélectionnez un en-tête pour afficher son explication du cours."
        )
        lbl_s.setObjectName("SectionSubtitle")
        title_box.addWidget(lbl_t)
        title_box.addWidget(lbl_s)
        top_hdr.addLayout(title_box, 1)

        # Modèles rapides
        self.combo_presets = QComboBox()
        self.combo_presets.addItems(
            [
                "Exemples rapides du cours...",
                "GET social.html (Exercice ISIMS)",
                "HEAD social.html (Métadonnées seules)",
                "POST /choix.php (Formulaire + Chunked)",
                "PUT /api/files/notes.txt (Création locale)",
                "DELETE /api/files/notes.txt (Suppression locale)",
                "TRACE /exercice/social.html (Diagnostic)",
                "OPTIONS /exercice/social.html (Capacités)",
                "CONNECT 127.0.0.1:18080 (Via Proxy local)",
                "GET /prive/secret.html (Défi 401 Basic)",
            ]
        )
        self.combo_presets.currentIndexChanged.connect(self._apply_preset)
        top_hdr.addWidget(self.combo_presets)
        root.addLayout(top_hdr)

        # Barre de commande HTTP (Méthode + URL + Version + Bouton Envoyer)
        cmd_card = QFrame()
        cmd_card.setObjectName("CardFrame")
        cmd_lay = QVBoxLayout(cmd_card)
        cmd_lay.setContentsMargins(12, 10, 12, 10)
        cmd_lay.setSpacing(8)

        row1 = QHBoxLayout()
        self.combo_method = QComboBox()
        self.combo_method.addItems(["GET", "POST", "HEAD", "PUT", "DELETE", "TRACE", "CONNECT", "OPTIONS"])
        self.combo_method.setFixedWidth(115)

        self.combo_version = QComboBox()
        self.combo_version.addItems(["HTTP/1.1", "HTTP/1.0"])
        self.combo_version.setFixedWidth(110)
        self.combo_version.currentTextChanged.connect(self._on_version_changed)

        self.edit_url = QLineEdit(f"{self.demo_base_url}/exercice/social.html")
        self.edit_url.setPlaceholderText("http://127.0.0.1:18080/exercice/social.html ou https://example.com")
        self.edit_url.returnPressed.connect(self.send_request)

        self.btn_send = QPushButton("Envoyer la requête HTTP")
        self.btn_send.setObjectName("PrimaryButton")
        self.btn_send.clicked.connect(self.send_request)

        self.btn_view_diag = QPushButton("Voir Diagramme Animé")
        self.btn_view_diag.setEnabled(False)
        self.btn_view_diag.clicked.connect(self._emit_diagram)

        row1.addWidget(self.combo_method)
        row1.addWidget(self.combo_version)
        row1.addWidget(self.edit_url, 1)
        row1.addWidget(self.btn_send)
        row1.addWidget(self.btn_view_diag)
        cmd_lay.addLayout(row1)

        # Options protocolaires
        row2 = QHBoxLayout()
        self.chk_cache = QCheckBox("Cache HTTP pédagogique")
        self.chk_cache.setChecked(True)
        self.chk_cookies = QCheckBox("Cookies automatiques")
        self.chk_cookies.setChecked(True)
        self.chk_proxy = QCheckBox("Forcer passage Proxy local")
        self.chk_proxy.setChecked(False)
        self.chk_redirects = QCheckBox("Suivre 3xx")
        self.chk_redirects.setChecked(False)
        self.chk_subres = QCheckBox("Sous-ressources HTML")
        self.chk_subres.setChecked(False)
        self.chk_close_tcp = QCheckBox("Fermer TCP après")
        self.chk_close_tcp.setChecked(False)

        for c in (
            self.chk_cache,
            self.chk_cookies,
            self.chk_proxy,
            self.chk_redirects,
            self.chk_subres,
            self.chk_close_tcp,
        ):
            row2.addWidget(c)
        row2.addStretch(1)
        cmd_lay.addLayout(row2)
        root.addWidget(cmd_card)

        # Splitter principal : Éditeur Requête (Gauche) | Résultat Réponse Réelle (Droite)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- Panneau Gauche : En-têtes, Aide pédagogique & Corps ---
        left_card = QFrame()
        left_card.setObjectName("CardFrame")
        left_lay = QVBoxLayout(left_card)
        left_lay.setContentsMargins(10, 10, 10, 10)

        self.req_tabs = QTabWidget()

        # Onglet En-têtes de requête assistés
        hdr_tab = QWidget()
        hdr_lay = QVBoxLayout(hdr_tab)
        add_row = QHBoxLayout()
        self.combo_add_hdr = QComboBox()
        self.combo_add_hdr.addItem("Choisir un en-tête étudié au cours...")
        for h_info in HTTP_HEADERS_KNOWLEDGE.values():
            self.combo_add_hdr.addItem(f"{h_info.name} ({h_info.direction})", h_info.name)
        self.combo_add_hdr.currentIndexChanged.connect(self._on_catalogue_header_picked)

        btn_insert_hdr = QPushButton("+ Insérer")
        btn_insert_hdr.clicked.connect(self._insert_selected_catalogue_header)
        btn_add_empty = QPushButton("+ Ligne libre")
        btn_add_empty.clicked.connect(lambda: self._add_header_row("", ""))
        btn_del_hdr = QPushButton("Supprimer ligne")
        btn_del_hdr.clicked.connect(self._remove_selected_header_row)

        add_row.addWidget(self.combo_add_hdr, 1)
        add_row.addWidget(btn_insert_hdr)
        add_row.addWidget(btn_add_empty)
        add_row.addWidget(btn_del_hdr)
        hdr_lay.addLayout(add_row)

        self.tbl_req_headers = QTableWidget(0, 2)
        self.tbl_req_headers.setHorizontalHeaderLabels(["Nom de l'en-tête", "Valeur"])
        self.tbl_req_headers.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_req_headers.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_req_headers.verticalHeader().setVisible(False)
        self.tbl_req_headers.itemSelectionChanged.connect(self._explain_selected_table_header)
        hdr_lay.addWidget(self.tbl_req_headers, 1)

        self.lbl_header_coach = QLabel(
            "💡 Sélectionnez un en-tête pour afficher son rôle dans le cours de M. Mohamed Hadj Kacem."
        )
        self.lbl_header_coach.setWordWrap(True)
        self.lbl_header_coach.setStyleSheet(
            "padding: 8px; border-radius: 8px; border: 1px solid #334155; font-size: 12px;"
        )
        hdr_lay.addWidget(self.lbl_header_coach)

        # Onglet Corps de la requête & Assistant Auth Basic
        body_tab = QWidget()
        body_lay = QVBoxLayout(body_tab)
        auth_helper = QHBoxLayout()
        self.edit_auth_user = QLineEdit(DEMO_SERVER_AUTH_USER)
        self.edit_auth_user.setPlaceholderText("Utilisateur")
        self.edit_auth_pass = QLineEdit(DEMO_SERVER_AUTH_PASS)
        self.edit_auth_pass.setPlaceholderText("Mot de passe")
        btn_inject_401 = QPushButton("Injecter Authorization Basic")
        btn_inject_401.clicked.connect(lambda: self._inject_basic_header("Authorization"))
        btn_inject_407 = QPushButton("Injecter Proxy-Authorization")
        btn_inject_407.clicked.connect(lambda: self._inject_basic_header("Proxy-Authorization"))
        auth_helper.addWidget(QLabel("Auth Basic :"))
        auth_helper.addWidget(self.edit_auth_user)
        auth_helper.addWidget(self.edit_auth_pass)
        auth_helper.addWidget(btn_inject_401)
        auth_helper.addWidget(btn_inject_407)
        body_lay.addLayout(auth_helper)

        self.txt_req_body = QTextEdit()
        self.txt_req_body.setPlaceholderText(
            "Corps de la requête (pour POST ou PUT), ex: valeur1=Bonjour&valeur2=Etudiants&submit=Envoyer"
        )
        body_lay.addWidget(self.txt_req_body, 1)

        self.req_tabs.addTab(hdr_tab, "En-têtes de Requête (23+)")
        self.req_tabs.addTab(body_tab, "Corps && Assistant Auth")
        left_lay.addWidget(self.req_tabs)

        # Pré-remplir des en-têtes initiaux réalistes
        self._add_header_row("Accept", "text/html, image/png, image/jpeg, */*;q=0.8")
        self._add_header_row("Accept-Language", "fr, en;q=0.8")
        self._add_header_row("Connection", "Keep-Alive")

        # --- Panneau Droit : Réponse HTTP Réelle ---
        right_card = QFrame()
        right_card.setObjectName("CardFrame")
        right_lay = QVBoxLayout(right_card)
        right_lay.setContentsMargins(10, 10, 10, 10)

        self.lbl_resp_summary = QLabel("En attente d'une requête HTTP...")
        self.lbl_resp_summary.setObjectName("SectionTitle")
        self.lbl_resp_meta = QLabel("TCP : -  |  Cache : -  |  Durée : -  |  Taille : -")
        self.lbl_resp_meta.setObjectName("SectionSubtitle")
        right_lay.addWidget(self.lbl_resp_summary)
        right_lay.addWidget(self.lbl_resp_meta)

        self.resp_tabs = QTabWidget()
        self.txt_wire_exchange = QTextEdit()
        self.txt_wire_exchange.setReadOnly(True)
        self.txt_wire_exchange.setPlaceholderText("Trame brute exacte envoyée et reçue sur la socket TCP/SSL...")

        self.txt_decoded_body = QTextEdit()
        self.txt_decoded_body.setReadOnly(True)
        self.txt_decoded_body.setPlaceholderText("Corps décodé de la réponse HTTP...")

        self.tbl_resp_headers = QTableWidget(0, 3)
        self.tbl_resp_headers.setHorizontalHeaderLabels(["En-tête reçu", "Valeur", "Explication du cours"])
        self.tbl_resp_headers.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_resp_headers.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_resp_headers.verticalHeader().setVisible(False)
        self.tbl_resp_headers.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_resp_headers.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_resp_headers.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

        self.resp_tabs.addTab(self.txt_wire_exchange, "Trames Brutes TCP/HTTP")
        self.resp_tabs.addTab(self.tbl_resp_headers, "En-têtes Réponse Expliqués")
        self.resp_tabs.addTab(self.txt_decoded_body, "Corps Décodé")
        right_lay.addWidget(self.resp_tabs, 1)

        splitter.addWidget(left_card)
        splitter.addWidget(right_card)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 6)
        root.addWidget(splitter, 1)

    def load_url_into_lab(self, url: str) -> None:
        self.edit_url.setText(url)
        self.combo_method.setCurrentText("GET")

    def _on_version_changed(self, ver: str) -> None:
        desired = "close" if ver == "HTTP/1.0" else "Keep-Alive"
        for r in range(self.tbl_req_headers.rowCount()):
            k_item = self.tbl_req_headers.item(r, 0)
            if k_item and k_item.text().strip().lower() == "connection":
                self.tbl_req_headers.setItem(r, 1, QTableWidgetItem(desired))
                return
        self._add_header_row("Connection", desired)

    def _add_header_row(self, key: str, value: str) -> None:
        # Mettre à jour si présent
        for r in range(self.tbl_req_headers.rowCount()):
            it = self.tbl_req_headers.item(r, 0)
            if it and key and it.text().strip().lower() == key.lower():
                self.tbl_req_headers.setItem(r, 1, QTableWidgetItem(value))
                return
        row = self.tbl_req_headers.rowCount()
        self.tbl_req_headers.insertRow(row)
        self.tbl_req_headers.setItem(row, 0, QTableWidgetItem(key))
        self.tbl_req_headers.setItem(row, 1, QTableWidgetItem(value))

    def _remove_selected_header_row(self) -> None:
        r = self.tbl_req_headers.currentRow()
        if r >= 0:
            self.tbl_req_headers.removeRow(r)

    def _on_catalogue_header_picked(self, idx: int) -> None:
        if idx <= 0:
            return
        h_name = self.combo_add_hdr.itemData(idx)
        info = explain_header(h_name or "")
        if info:
            self.lbl_header_coach.setText(
                f"📘 {info.name} [{info.category}] : {info.summary}\n"
                f"Cours : {info.course_detail}\nExemple : {info.example}"
            )

    def _insert_selected_catalogue_header(self) -> None:
        idx = self.combo_add_hdr.currentIndex()
        if idx <= 0:
            return
        h_name = self.combo_add_hdr.itemData(idx)
        info = explain_header(h_name or "")
        if info:
            sample_val = info.example.split(":", 1)[1].strip() if ":" in info.example else ""
            self._add_header_row(info.name, sample_val)

    def _explain_selected_table_header(self) -> None:
        r = self.tbl_req_headers.currentRow()
        if r < 0:
            return
        it = self.tbl_req_headers.item(r, 0)
        if not it:
            return
        info = explain_header(it.text())
        if info:
            self.lbl_header_coach.setText(
                f"📘 {info.name} [{info.category}] : {info.summary}\n"
                f"Cours : {info.course_detail}"
            )

    def _inject_basic_header(self, header_name: str) -> None:
        val = self.engine.encode_basic_auth(self.edit_auth_user.text(), self.edit_auth_pass.text())
        self._add_header_row(header_name, val)
        self.req_tabs.setCurrentIndex(0)

    def _apply_preset(self, idx: int) -> None:
        if idx <= 0:
            return
        b = self.demo_base_url
        if idx == 1:
            self.combo_method.setCurrentText("GET")
            self.edit_url.setText(f"{b}/exercice/social.html")
            self.chk_subres.setChecked(True)
        elif idx == 2:
            self.combo_method.setCurrentText("HEAD")
            self.edit_url.setText(f"{b}/exercice/social.html")
            self.chk_subres.setChecked(False)
        elif idx == 3:
            self.combo_method.setCurrentText("POST")
            self.edit_url.setText(f"{b}/choix.php")
            self.txt_req_body.setPlainText("valeur1=Apache+2.4&valeur2=ISIMS&submit=Envoyer")
            self.req_tabs.setCurrentIndex(1)
        elif idx == 4:
            self.combo_method.setCurrentText("PUT")
            self.edit_url.setText(f"{b}/api/files/notes.txt")
            self.txt_req_body.setPlainText("Contenu créé via la méthode PUT dans le Laboratoire HTTP WebLab.")
            self.req_tabs.setCurrentIndex(1)
        elif idx == 5:
            self.combo_method.setCurrentText("DELETE")
            self.edit_url.setText(f"{b}/api/files/notes.txt")
        elif idx == 6:
            self.combo_method.setCurrentText("TRACE")
            self.edit_url.setText(f"{b}/exercice/social.html")
        elif idx == 7:
            self.combo_method.setCurrentText("OPTIONS")
            self.edit_url.setText(f"{b}/exercice/social.html")
        elif idx == 8:
            self.combo_method.setCurrentText("CONNECT")
            self.edit_url.setText(b.replace("http://", ""))
            self.chk_proxy.setChecked(True)
        elif idx == 9:
            self.combo_method.setCurrentText("GET")
            self.edit_url.setText(f"{b}/prive/secret.html")

    def _collect_headers(self) -> dict[str, str]:
        hdrs: dict[str, str] = {}
        for r in range(self.tbl_req_headers.rowCount()):
            k_it = self.tbl_req_headers.item(r, 0)
            v_it = self.tbl_req_headers.item(r, 1)
            k = k_it.text().strip() if k_it else ""
            v = v_it.text().strip() if v_it else ""
            if k:
                hdrs[k] = v
        return hdrs

    def send_request(self) -> None:
        url = self.edit_url.text().strip()
        if not url:
            return
        method = self.combo_method.currentText()
        ver = self.combo_version.currentText()
        headers = self._collect_headers()
        body = self.txt_req_body.toPlainText() if method in ("POST", "PUT") else ""
        use_proxy = True if self.chk_proxy.isChecked() else None

        self.btn_send.setEnabled(False)
        self.btn_send.setText("Transmission...")

        kwargs = {
            "method": method,
            "url": url,
            "http_version": ver,
            "headers": headers,
            "body": body,
            "use_cache": self.chk_cache.isChecked(),
            "use_cookies": self.chk_cookies.isChecked(),
            "use_proxy": use_proxy,
            "follow_redirects": self.chk_redirects.isChecked(),
            "fetch_subresources": self.chk_subres.isChecked(),
            "close_connection_after": self.chk_close_tcp.isChecked(),
            "source_module": "HTTP Lab",
        }
        self._worker = _LabRequestThread(self.engine, kwargs, self)
        self._worker.completed.connect(self._on_request_completed)
        self._worker.start()

    def _on_request_completed(self, trace: ExchangeTrace) -> None:
        self.btn_send.setEnabled(True)
        self.btn_send.setText("Envoyer la requête HTTP")
        self._last_trace = trace
        self.btn_view_diag.setEnabled(True)

        if trace.error:
            self.lbl_resp_summary.setText(f"❌ {trace.error}")
            self.lbl_resp_meta.setText(f"Durée : {trace.total_elapsed_ms:.1f} ms")
            self.txt_wire_exchange.setPlainText(trace.error)
            return

        resp = trace.response
        st = explain_status(resp.status_code)
        self.lbl_resp_summary.setText(
            f"{resp.http_version} {resp.status_code} {resp.reason_phrase} — {st.phrase_fr} ({st.family})"
        )
        tcp_info = (
            "Servi par Cache Local (0 TCP)"
            if resp.cache_status == "HIT"
            else f"{resp.tcp_connection_id} ({'Réutilisée Keep-Alive' if resp.tcp_reused else 'Nouvelle connexion'})"
        )
        tls_tag = f" • {resp.tls_version}" if resp.tls_version else ""
        proxy_tag = " • Via Forward Proxy" if resp.via_proxy else ""
        self.lbl_resp_meta.setText(
            f"TCP : {tcp_info}{tls_tag}{proxy_tag}  |  Cache : {resp.cache_status}  |  "
            f"Durée : {trace.total_elapsed_ms:.2f} ms  |  Corps : {len(resp.body)} octets"
        )

        # Trame brute
        wire_txt = (
            "================ REQUÊTE HTTP ENVOYÉE ================\n"
            + (trace.request.raw_wire or "")
            + "\n================ RÉPONSE HTTP REÇUE ==================\n"
            + (resp.raw_wire_headers or "")
            + "\n"
            + (resp.raw_wire_body_preview or "")
        )
        if trace.sub_exchanges:
            wire_txt += f"\n\n=== + {len(trace.sub_exchanges)} SOUS-RESSOURCES CHARGÉES ===\n"
            for sub in trace.sub_exchanges:
                wire_txt += (
                    f"• {sub.request.method} {sub.request.path} -> "
                    f"{sub.response.status_code} {sub.response.reason_phrase} "
                    f"(TCP={sub.response.tcp_connection_id or 'Cache'}, Réutilisée={sub.response.tcp_reused})\n"
                )
        self.txt_wire_exchange.setPlainText(wire_txt)
        self.txt_decoded_body.setPlainText(resp.text_preview)

        # Tableau des en-têtes expliqués
        items = list(resp.headers.items())
        self.tbl_resp_headers.setRowCount(len(items))
        for r, (hk, hv) in enumerate(items):
            exp = explain_header(hk)
            desc = exp.summary if exp else "En-tête HTTP complémentaire."
            it_k = QTableWidgetItem(hk)
            it_k.setForeground(QColor("#38BDF8"))
            self.tbl_resp_headers.setItem(r, 0, it_k)
            self.tbl_resp_headers.setItem(r, 1, QTableWidgetItem(hv))
            self.tbl_resp_headers.setItem(r, 2, QTableWidgetItem(desc))

    def _emit_diagram(self) -> None:
        if self._last_trace is not None:
            self.openTraceInDiagrams.emit(self._last_trace)
