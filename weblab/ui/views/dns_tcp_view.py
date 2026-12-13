"""Vue DNS Réel (IPv4/IPv6/PTR/Temps), Connexions TCP (HTTP/1.0 vs 1.1 Keep-Alive) et Codes de Statut HTTP (200..504)."""

from __future__ import annotations

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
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

from weblab.core.dns_resolver import DnsResolver
from weblab.core.http_engine import HttpEngine
from weblab.core.knowledge import DNS_RECORD_TYPES_KNOWLEDGE, HTTP_STATUS_KNOWLEDGE
from weblab.core.tcp_pool import TcpConnectionPool
from weblab.demo_server.scenarios import ScenarioRunner
from weblab.models.network_models import DnsResolutionResult


class _DnsWorker(QThread):
    resolved = Signal(object)

    def __init__(self, resolver: DnsResolver, host: str, parent=None) -> None:
        super().__init__(parent)
        self.resolver = resolver
        self.host = host

    def run(self) -> None:
        res = self.resolver.resolve(self.host)
        self.resolved.emit(res)


class DnsTcpStatusView(QWidget):
    """Module regroupant le Résolveur DNS réel, l'Analyseur de Connexions TCP/SSL et le Référentiel des Statuts HTTP."""

    def __init__(
        self,
        dns_resolver: DnsResolver,
        tcp_pool: TcpConnectionPool,
        engine: HttpEngine,
        scenario_runner: ScenarioRunner,
        demo_base_url: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.dns = dns_resolver
        self.tcp_pool = tcp_pool
        self.engine = engine
        self.scenario_runner = scenario_runner
        self.demo_base_url = demo_base_url.rstrip("/")
        self._dns_worker: _DnsWorker | None = None
        self._build_ui()
        self.refresh_all()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        lbl_t = QLabel("Résolution DNS, Connexions TCP Persistantes & Codes de Statut HTTP")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Mesures réseau réelles : résolution IPv4/IPv6 chronométrée, réutilisation des sockets TCP Keep-Alive et test en direct des 19+ codes HTTP."
        )
        lbl_s.setObjectName("SectionSubtitle")
        root.addWidget(lbl_t)
        root.addWidget(lbl_s)

        tabs = QTabWidget()
        tabs.addTab(self._build_dns_tab(), "🌐 Résolveur DNS && Resource Records")
        tabs.addTab(self._build_tcp_tab(), "🔌 Connexions TCP (HTTP/1.0 vs HTTP/1.1)")
        tabs.addTab(self._build_status_tab(), "📊 Codes de Statut HTTP (200..504)")
        root.addWidget(tabs, 1)

    def _build_dns_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        bar = QFrame()
        bar.setObjectName("CardFrame")
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(12, 8, 12, 8)
        self.edit_dns_host = QLineEdit("localhost")
        self.edit_dns_host.setPlaceholderText("Nom de domaine ou URL (ex: localhost, wikipedia.org, www.google.com)")
        self.edit_dns_host.returnPressed.connect(self.run_dns_lookup)

        self.btn_dns_run = QPushButton("Résoudre le nom de domaine")
        self.btn_dns_run.setObjectName("PrimaryButton")
        self.btn_dns_run.clicked.connect(self.run_dns_lookup)

        b_lay.addWidget(QLabel("Domaine :"))
        b_lay.addWidget(self.edit_dns_host, 1)
        b_lay.addWidget(self.btn_dns_run)

        for sample in ("localhost", "example.com", "fr.wikipedia.org"):
            btn_q = QPushButton(sample)
            btn_q.clicked.connect(lambda _c=False, h=sample: self._quick_dns(h))
            b_lay.addWidget(btn_q)
        lay.addWidget(bar)

        # Carte de résultat DNS
        res_card = QFrame()
        res_card.setObjectName("CardFrame")
        r_lay = QVBoxLayout(res_card)
        r_lay.setContentsMargins(14, 10, 14, 10)
        self.lbl_dns_result = QLabel("Saisissez un nom d'hôte et cliquez sur « Résoudre » pour mesurer la résolution DNS réelle.")
        self.lbl_dns_result.setWordWrap(True)
        r_lay.addWidget(self.lbl_dns_result)
        lay.addWidget(res_card)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Historique des résolutions réelles
        hist_box = QFrame()
        hist_box.setObjectName("CardFrame")
        hl = QVBoxLayout(hist_box)
        hl.addWidget(QLabel("Historique des résolutions DNS mesurées"))
        self.tbl_dns_hist = QTableWidget(0, 5)
        self.tbl_dns_hist.setHorizontalHeaderLabels(["FQDN", "TLD", "IPv4 (A)", "IPv6 (AAAA)", "Temps (ms)"])
        self.tbl_dns_hist.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_dns_hist.verticalHeader().setVisible(False)
        self.tbl_dns_hist.setAlternatingRowColors(True)
        self.tbl_dns_hist.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_dns_hist.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_dns_hist.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_dns_hist.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tbl_dns_hist.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hl.addWidget(self.tbl_dns_hist, 1)

        # Référentiel des Resource Records (RR) du cours
        rr_box = QFrame()
        rr_box.setObjectName("CardFrame")
        rl = QVBoxLayout(rr_box)
        rl.addWidget(QLabel("Enregistrements DNS (Resource Records — Chapitre II)"))
        self.tbl_rr = QTableWidget(len(DNS_RECORD_TYPES_KNOWLEDGE), 3)
        self.tbl_rr.setHorizontalHeaderLabels(["Type RR", "Rôle dans le cours", "Exemple de zone"])
        self.tbl_rr.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_rr.verticalHeader().setVisible(False)
        self.tbl_rr.setAlternatingRowColors(True)
        self.tbl_rr.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_rr.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_rr.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        for idx, rr in enumerate(DNS_RECORD_TYPES_KNOWLEDGE):
            it_t = QTableWidgetItem(rr["type"])
            it_t.setForeground(QColor("#38BDF8"))
            self.tbl_rr.setItem(idx, 0, it_t)
            self.tbl_rr.setItem(idx, 1, QTableWidgetItem(f"{rr['title']} — {rr['description']}"))
            self.tbl_rr.setItem(idx, 2, QTableWidgetItem(rr["example"]))
        rl.addWidget(self.tbl_rr, 1)

        splitter.addWidget(hist_box)
        splitter.addWidget(rr_box)
        lay.addWidget(splitter, 1)
        return page

    def _build_tcp_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        ctrl = QFrame()
        ctrl.setObjectName("CardFrame")
        c_lay = QHBoxLayout(ctrl)
        c_lay.setContentsMargins(12, 10, 12, 10)

        self.lbl_tcp_stats = QLabel("Connexions établies : 0 | Réutilisées (Keep-Alive) : 0 | Fermées : 0 | TLS : 0")
        self.lbl_tcp_stats.setObjectName("SectionTitle")

        btn_cmp = QPushButton("▶ Lancer Comparatif Réel HTTP/1.0 (4 TCP) vs HTTP/1.1 (1 TCP)")
        btn_cmp.setObjectName("PrimaryButton")
        btn_cmp.clicked.connect(self._run_tcp_comparison)

        btn_close_idle = QPushButton("Libérer les sockets Keep-Alive")
        btn_close_idle.clicked.connect(self._close_idle_sockets)

        btn_ref = QPushButton("Actualiser")
        btn_ref.clicked.connect(self.refresh_tcp_table)

        c_lay.addWidget(self.lbl_tcp_stats, 1)
        c_lay.addWidget(btn_cmp)
        c_lay.addWidget(btn_close_idle)
        c_lay.addWidget(btn_ref)
        lay.addWidget(ctrl)

        self.lbl_tcp_compare_banner = QLabel(
            "En HTTP/1.0, Connection: close ferme la socket après chaque fichier. En HTTP/1.1, Connection: Keep-Alive réutilise la même socket TCP."
        )
        self.lbl_tcp_compare_banner.setObjectName("SectionSubtitle")
        lay.addWidget(self.lbl_tcp_compare_banner)

        self.tbl_tcp = QTableWidget(0, 7)
        self.tbl_tcp.setHorizontalHeaderLabels(
            ["Heure", "ID Socket", "Événement", "Socket Locale", "Serveur Distant", "Requêtes sur Socket", "Détails / Latence"]
        )
        self.tbl_tcp.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_tcp.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_tcp.verticalHeader().setVisible(False)
        self.tbl_tcp.setAlternatingRowColors(True)
        for col in range(6):
            self.tbl_tcp.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_tcp.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl_tcp, 1)
        return page

    def _build_status_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Vertical)

        codes = sorted(HTTP_STATUS_KNOWLEDGE.values(), key=lambda s: s.code)
        self.tbl_status = QTableWidget(len(codes), 5)
        self.tbl_status.setHorizontalHeaderLabels(
            ["Code", "Libellé Officiel & Français", "Famille", "Explication simple & Cas du cours", "Test Réel"]
        )
        self.tbl_status.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_status.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_status.verticalHeader().setVisible(False)
        self.tbl_status.setAlternatingRowColors(True)
        self.tbl_status.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_status.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_status.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_status.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tbl_status.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        for r, st in enumerate(codes):
            col = (
                "#10B981"
                if 200 <= st.code < 300
                else ("#F59E0B" if 300 <= st.code < 400 else ("#FB7185" if 400 <= st.code < 500 else "#EF4444"))
            )
            it_c = QTableWidgetItem(str(st.code))
            it_c.setForeground(QColor(col))
            self.tbl_status.setItem(r, 0, it_c)
            self.tbl_status.setItem(r, 1, QTableWidgetItem(f"{st.phrase_en} ({st.phrase_fr})"))
            self.tbl_status.setItem(r, 2, QTableWidgetItem(st.family))
            self.tbl_status.setItem(r, 3, QTableWidgetItem(f"{st.explanation} [Cours : {st.course_use_case}]"))

            btn = QPushButton(f"Tester {st.code}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            code_num = st.code
            btn.clicked.connect(lambda _c=False, c=code_num: self._test_status_live(c))
            self.tbl_status.setCellWidget(r, 4, btn)

        self.txt_status_live = QTextEdit()
        self.txt_status_live.setReadOnly(True)
        self.txt_status_live.setMaximumHeight(175)
        self.txt_status_live.setPlaceholderText(
            "Cliquez sur « Tester <code > » à droite de n'importe quel code HTTP pour interroger réellement le serveur local et inspecter la réponse brute..."
        )

        splitter.addWidget(self.tbl_status)
        splitter.addWidget(self.txt_status_live)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)
        lay.addWidget(splitter, 1)
        return page

    # --- Actions DNS ---
    def _quick_dns(self, host: str) -> None:
        self.edit_dns_host.setText(host)
        self.run_dns_lookup()

    def run_dns_lookup(self) -> None:
        host = self.edit_dns_host.text().strip()
        if not host:
            return
        self.btn_dns_run.setEnabled(False)
        self.btn_dns_run.setText("Résolution...")
        self._dns_worker = _DnsWorker(self.dns, host, self)
        self._dns_worker.resolved.connect(self._on_dns_resolved)
        self._dns_worker.start()

    def _on_dns_resolved(self, res: DnsResolutionResult) -> None:
        self.btn_dns_run.setEnabled(True)
        self.btn_dns_run.setText("Résoudre le nom de domaine")
        if res.error:
            self.lbl_dns_result.setText(f"❌ {res.hostname} : {res.error} ({res.elapsed_ms:.2f} ms)")
        else:
            v4 = ", ".join(res.ipv4_addresses) or "Aucune adresse IPv4"
            v6 = ", ".join(res.ipv6_addresses) or "Aucune adresse IPv6"
            self.lbl_dns_result.setText(
                f"✅ Hôte : {res.hostname}  |  FQDN : {res.fqdn}  |  TLD : {res.tld}  |  Temps mesuré : {res.elapsed_ms:.2f} ms\n"
                f"• Adresses IPv4 (Type A) : {v4}\n"
                f"• Adresses IPv6 (Type AAAA) : {v6}\n"
                f"• Résolution inverse (Type PTR) : {res.reverse_ptr}"
            )
        self.refresh_dns_history()

    def refresh_dns_history(self) -> None:
        if self.dns.db is None:
            return
        rows = self.dns.db.list_dns_history(limit=50)
        self.tbl_dns_hist.setRowCount(len(rows))
        for r, item in enumerate(rows):
            self.tbl_dns_hist.setItem(r, 0, QTableWidgetItem(item["fqdn"]))
            self.tbl_dns_hist.setItem(r, 1, QTableWidgetItem(item["tld"]))
            self.tbl_dns_hist.setItem(r, 2, QTableWidgetItem(", ".join(item["ipv4"]) or "-"))
            self.tbl_dns_hist.setItem(r, 3, QTableWidgetItem(", ".join(item["ipv6"]) or "-"))
            self.tbl_dns_hist.setItem(r, 4, QTableWidgetItem(f"{item['elapsed_ms']:.2f} ms"))

    # --- Actions TCP ---
    def _run_tcp_comparison(self) -> None:
        res = self.scenario_runner.run("compare_http10_11")
        d = res.extra_data
        self.lbl_tcp_compare_banner.setText(
            f"✅ Mesure réelle terminée sur les 4 fichiers de social.html : "
            f"HTTP/1.0 a ouvert {d.get('http10_tcp')} connexions TCP distinctes, tandis que "
            f"HTTP/1.1 Keep-Alive n'a ouvert qu'{d.get('http11_tcp')} seule connexion TCP (réutilisée 3 fois) !"
        )
        self.refresh_tcp_table()

    def _close_idle_sockets(self) -> None:
        closed = self.tcp_pool.close_all_idle()
        self.lbl_tcp_compare_banner.setText(f"{closed} connexion(s) Keep-Alive en attente fermée(s) proprement.")
        self.refresh_tcp_table()

    def refresh_tcp_table(self) -> None:
        st = self.tcp_pool.get_stats()
        self.lbl_tcp_stats.setText(
            f"Connexions établies : {st['connections_established']}  |  "
            f"Réutilisées (Keep-Alive) : {st['connections_reused']}  |  "
            f"Fermées : {st['connections_closed']}  |  "
            f"Sockets actives en pool : {st['active_idle_connections']}  |  "
            f"Handshakes TLS : {st['tls_handshakes']}"
        )
        events = st["recent_events"]
        self.tbl_tcp.setRowCount(len(events))
        colors = {"OPEN": "#34D399", "REUSE": "#38BDF8", "CLOSE": "#F87171", "TLS_UPGRADE": "#A78BFA"}
        for r, ev in enumerate(events):
            self.tbl_tcp.setItem(r, 0, QTableWidgetItem(ev["timestamp"]))
            self.tbl_tcp.setItem(r, 1, QTableWidgetItem(ev["conn_id"]))
            it_act = QTableWidgetItem(ev["action"])
            it_act.setForeground(QColor(colors.get(ev["action"], "#CBD5E1")))
            self.tbl_tcp.setItem(r, 2, it_act)
            self.tbl_tcp.setItem(r, 3, QTableWidgetItem(ev["local_addr"]))
            self.tbl_tcp.setItem(r, 4, QTableWidgetItem(ev["remote_addr"]))
            self.tbl_tcp.setItem(r, 5, QTableWidgetItem(str(ev["requests_count"])))
            detail = f"{ev['connect_ms']:.2f} ms" if ev["connect_ms"] else ev["reason"]
            self.tbl_tcp.setItem(r, 6, QTableWidgetItem(detail))

    # --- Actions Statuts HTTP ---
    def _test_status_live(self, code: int) -> None:
        trace = self.engine.execute(
            "GET",
            f"{self.demo_base_url}/status/{code}",
            use_cache=False,
            use_proxy=False,
            follow_redirects=False,
            close_connection_after=True,
            source_module="Statuts Lab",
            title=f"Démonstration réelle du code HTTP {code}",
        )
        self.txt_status_live.setPlainText(
            f">>> REQUÊTE ENVOYÉE :\n{trace.request.raw_wire.strip()}\n\n"
            f"<<< RÉPONSE REÇUE ({trace.total_elapsed_ms:.1f} ms) :\n{trace.response.raw_wire_headers.strip()}\n"
            f"Taille du corps reçu : {len(trace.response.body)} octets"
        )
        self.refresh_tcp_table()

    def refresh_all(self) -> None:
        self.refresh_dns_history()
        self.refresh_tcp_table()
