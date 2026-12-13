"""Espace principal du Navigateur Web Chromium multi-onglets avec Favoris, Historique et Inspecteur Réseau."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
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
    QVBoxLayout,
    QWidget,
)

from weblab.browser.interceptor import BrowserProfileController
from weblab.browser.web_tab import BrowserTabWidget
from weblab.core.http_engine import HttpEngine
from weblab.models.network_models import ExchangeTrace
from weblab.storage.database import DatabaseManager
from weblab.ui.widgets.inspector_drawer import NetworkInspectorDrawer
from weblab.ui.widgets.nav_bar import BrowserNavBar


class _HttpTraceWorker(QThread):
    """Exécute l'analyse HTTP bas niveau d'une page Web en arrière-plan sans figer l'interface."""

    finishedTrace = Signal(object)

    def __init__(self, engine: HttpEngine, url: str, parent=None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.url = url

    def run(self) -> None:
        trace = self.engine.execute(
            method="GET",
            url=self.url,
            http_version="HTTP/1.1",
            use_cache=True,
            use_cookies=True,
            follow_redirects=True,
            fetch_subresources=True,
            close_connection_after=True,
            source_module="Navigateur",
            title=f"Analyse Navigateur : {self.url}",
        )
        self.finishedTrace.emit(trace)


class HistoryBookmarksDialog(QDialog):
    """Fenêtre de consultation et de gestion de l'Historique et des Favoris SQLite."""

    openUrlRequested = Signal(str)

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Historique & Favoris — WebLab Browser")
        self.resize(820, 500)
        self._build_ui()
        self.refresh_tables()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        # Onglet Favoris
        bm_page = QWidget()
        bm_lay = QVBoxLayout(bm_page)
        bm_top = QHBoxLayout()
        btn_open_bm = QPushButton("Ouvrir le favori sélectionné")
        btn_open_bm.setObjectName("PrimaryButton")
        btn_open_bm.clicked.connect(self._open_selected_bookmark)
        btn_del_bm = QPushButton("Supprimer des favoris")
        btn_del_bm.setObjectName("DangerButton")
        btn_del_bm.clicked.connect(self._delete_selected_bookmark)
        bm_top.addWidget(btn_open_bm)
        bm_top.addWidget(btn_del_bm)
        bm_top.addStretch(1)
        bm_lay.addLayout(bm_top)

        self.tbl_bookmarks = QTableWidget(0, 3)
        self.tbl_bookmarks.setHorizontalHeaderLabels(["Titre", "URL", "Ajouté le"])
        self.tbl_bookmarks.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_bookmarks.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_bookmarks.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_bookmarks.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_bookmarks.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_bookmarks.cellDoubleClicked.connect(lambda r, _c: self._emit_url_from(self.tbl_bookmarks, r, 1))
        bm_lay.addWidget(self.tbl_bookmarks)

        # Onglet Historique
        hist_page = QWidget()
        hist_lay = QVBoxLayout(hist_page)
        hist_top = QHBoxLayout()
        self.search_hist = QLineEdit()
        self.search_hist.setPlaceholderText("Filtrer l'historique par titre ou URL...")
        self.search_hist.textChanged.connect(self.refresh_tables)
        btn_open_h = QPushButton("Ouvrir la page")
        btn_open_h.setObjectName("PrimaryButton")
        btn_open_h.clicked.connect(self._open_selected_history)
        btn_clear_h = QPushButton("Effacer l'historique")
        btn_clear_h.setObjectName("DangerButton")
        btn_clear_h.clicked.connect(self._clear_history)
        hist_top.addWidget(self.search_hist, 1)
        hist_top.addWidget(btn_open_h)
        hist_top.addWidget(btn_clear_h)
        hist_lay.addLayout(hist_top)

        self.tbl_history = QTableWidget(0, 3)
        self.tbl_history.setHorizontalHeaderLabels(["Date & Heure", "Titre", "URL"])
        self.tbl_history.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_history.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_history.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_history.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_history.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_history.cellDoubleClicked.connect(lambda r, _c: self._emit_url_from(self.tbl_history, r, 2))
        hist_lay.addWidget(self.tbl_history)

        tabs.addTab(bm_page, "★ Favoris")
        tabs.addTab(hist_page, "🕒 Historique de navigation")
        layout.addWidget(tabs)

    def refresh_tables(self) -> None:
        bms = self.db.list_bookmarks()
        self.tbl_bookmarks.setRowCount(len(bms))
        for r, b in enumerate(bms):
            dt = datetime.fromtimestamp(b["created_at"]).strftime("%d/%m/%Y %H:%M")
            self.tbl_bookmarks.setItem(r, 0, QTableWidgetItem(b["title"]))
            self.tbl_bookmarks.setItem(r, 1, QTableWidgetItem(b["url"]))
            self.tbl_bookmarks.setItem(r, 2, QTableWidgetItem(dt))

        hists = self.db.list_history(search=self.search_hist.text())
        self.tbl_history.setRowCount(len(hists))
        for r, h in enumerate(hists):
            dt = datetime.fromtimestamp(h["visited_at"]).strftime("%d/%m/%Y %H:%M:%S")
            self.tbl_history.setItem(r, 0, QTableWidgetItem(dt))
            self.tbl_history.setItem(r, 1, QTableWidgetItem(h["title"]))
            self.tbl_history.setItem(r, 2, QTableWidgetItem(h["url"]))

    def _emit_url_from(self, tbl: QTableWidget, row: int, col: int) -> None:
        item = tbl.item(row, col)
        if item:
            self.openUrlRequested.emit(item.text())
            self.accept()

    def _open_selected_bookmark(self) -> None:
        r = self.tbl_bookmarks.currentRow()
        if r >= 0:
            self._emit_url_from(self.tbl_bookmarks, r, 1)

    def _delete_selected_bookmark(self) -> None:
        r = self.tbl_bookmarks.currentRow()
        if r >= 0 and self.tbl_bookmarks.item(r, 1):
            self.db.remove_bookmark(self.tbl_bookmarks.item(r, 1).text())
            self.refresh_tables()

    def _open_selected_history(self) -> None:
        r = self.tbl_history.currentRow()
        if r >= 0:
            self._emit_url_from(self.tbl_history, r, 2)

    def _clear_history(self) -> None:
        self.db.clear_history()
        self.refresh_tables()


class BrowserWorkspaceView(QWidget):
    """Espace complet de navigation Web par onglets avec barre de favoris et tiroir d'inspection réseau."""

    openUrlInHttpLab = Signal(str)
    openTraceInDiagrams = Signal(object)  # ExchangeTrace

    def __init__(
        self,
        db: DatabaseManager,
        profile_ctrl: BrowserProfileController,
        http_engine: HttpEngine,
        home_url: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.profile_ctrl = profile_ctrl
        self.http_engine = http_engine
        self.home_url = home_url
        self._workers: list[_HttpTraceWorker] = []

        self._ensure_default_bookmarks()
        self._build_ui()

        # Connecter les flux réseau à l'inspecteur intégré
        self.profile_ctrl.interceptor.requestCaptured.connect(self.inspector.add_chromium_request)
        self.http_engine.add_trace_listener(self._on_engine_trace)

        # Ouvrir le premier onglet sur le portail local
        self.add_new_tab(self.home_url, "Accueil WebLab")

    def _ensure_default_bookmarks(self) -> None:
        existing = self.db.list_bookmarks()
        if not existing:
            self.db.add_bookmark("Portail Local WebLab", self.home_url)
            self.db.add_bookmark("Exercice social.html (ISIMS)", f"{self.home_url.rstrip('/')}/exercice/social.html")
            self.db.add_bookmark("Profil Cookies", f"{self.home_url.rstrip('/')}/cookies/profile")
            self.db.add_bookmark("Wikipédia (HTTPS)", "https://fr.wikipedia.org")
            self.db.add_bookmark("Example.com (IANA)", "https://example.com")

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Barre de navigation principale
        self.nav_bar = BrowserNavBar()
        self.nav_bar.backClicked.connect(self._go_back)
        self.nav_bar.forwardClicked.connect(self._go_forward)
        self.nav_bar.reloadClicked.connect(self._reload_tab)
        self.nav_bar.homeClicked.connect(lambda: self.navigate_current(self.home_url))
        self.nav_bar.newTabClicked.connect(lambda: self.add_new_tab(self.home_url))
        self.nav_bar.urlSubmitted.connect(self.navigate_current)
        self.nav_bar.bookmarkToggled.connect(self._toggle_bookmark)
        self.nav_bar.historyRequested.connect(self._show_history_dialog)
        self.nav_bar.analyzePageRequested.connect(self._analyze_active_url_with_engine)
        self.nav_bar.inspectorToggled.connect(self._toggle_inspector)
        layout.addWidget(self.nav_bar)

        # 2. Barre rapide des Favoris
        self.bookmarks_bar = QFrame()
        self.bookmarks_bar.setObjectName("TopNavBar")
        self.bm_layout = QHBoxLayout(self.bookmarks_bar)
        self.bm_layout.setContentsMargins(12, 4, 12, 4)
        self.bm_layout.setSpacing(6)
        layout.addWidget(self.bookmarks_bar)
        self.refresh_bookmarks_bar()

        # 3. Splitter vertical : Onglets Chromium en haut + Inspecteur Réseau intégré en bas
        self.splitter = QSplitter(Qt.Orientation.Vertical)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("BrowserTabs")
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_current_tab_changed)

        self.inspector = NetworkInspectorDrawer()
        self.inspector.openInHttpLabRequested.connect(self.openUrlInHttpLab.emit)
        self.inspector.openTraceDiagramRequested.connect(self.openTraceInDiagrams.emit)

        self.splitter.addWidget(self.tabs)
        self.splitter.addWidget(self.inspector)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([580, 220])
        layout.addWidget(self.splitter, 1)

    def refresh_bookmarks_bar(self) -> None:
        while self.bm_layout.count():
            item = self.bm_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        lbl = QLabel("Favoris :")
        lbl.setObjectName("SectionSubtitle")
        self.bm_layout.addWidget(lbl)

        for bm in self.db.list_bookmarks()[:8]:
            title = bm["title"] if len(bm["title"]) <= 26 else bm["title"][:24] + "…"
            btn = QPushButton(f"★ {title}")
            btn.setToolTip(bm["url"])
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet("padding: 3px 10px; font-size: 11.8px; border-radius: 7px;")
            url = bm["url"]
            btn.clicked.connect(lambda _c=False, u=url: self.navigate_current(u))
            self.bm_layout.addWidget(btn)

        self.bm_layout.addStretch(1)

    def add_new_tab(self, url: str = "", label: str = "Nouvel onglet") -> BrowserTabWidget:
        target = url or self.home_url
        tab = BrowserTabWidget(self.profile_ctrl, initial_url=target)
        idx = self.tabs.addTab(tab, label)
        self.tabs.setCurrentIndex(idx)

        tab.urlChangedSignal.connect(lambda u, t=tab: self._on_tab_url_changed(t, u))
        tab.titleChangedSignal.connect(lambda title, t=tab: self._on_tab_title_changed(t, title))
        tab.loadFinishedSignal.connect(self._on_tab_load_finished)
        tab.newTabUrlRequested.connect(lambda u: self.add_new_tab(u))
        return tab

    def close_tab(self, index: int) -> None:
        if self.tabs.count() <= 1:
            self.navigate_current(self.home_url)
            return
        w = self.tabs.widget(index)
        self.tabs.removeTab(index)
        if w is not None:
            w.deleteLater()

    def current_tab(self) -> BrowserTabWidget | None:
        w = self.tabs.currentWidget()
        return w if isinstance(w, BrowserTabWidget) else None

    def navigate_current(self, url_or_query: str) -> None:
        tab = self.current_tab()
        if tab is None:
            tab = self.add_new_tab(url_or_query)
        else:
            tab.navigate(url_or_query, home_url=self.home_url)

    def _go_back(self) -> None:
        tab = self.current_tab()
        if tab:
            tab.webview.back()

    def _go_forward(self) -> None:
        tab = self.current_tab()
        if tab:
            tab.webview.forward()

    def _reload_tab(self) -> None:
        tab = self.current_tab()
        if tab:
            tab.webview.reload()

    def _on_tab_url_changed(self, tab: BrowserTabWidget, url: str) -> None:
        if tab is self.current_tab():
            self.nav_bar.set_url_display(url, bookmarked=self.db.is_bookmarked(url))

    def _on_tab_title_changed(self, tab: BrowserTabWidget, title: str) -> None:
        idx = self.tabs.indexOf(tab)
        if idx >= 0:
            short = title if len(title) <= 24 else title[:22] + "…"
            self.tabs.setTabText(idx, short or "Onglet")
            self.tabs.setTabToolTip(idx, title)

    def _on_tab_load_finished(self, ok: bool, title: str, url: str) -> None:
        if ok and url:
            self.db.add_history(title=title, url=url, status_code=200)
        tab = self.current_tab()
        if tab:
            cur_u = tab.current_url()
            self.nav_bar.set_url_display(cur_u, bookmarked=self.db.is_bookmarked(cur_u))

    def _on_current_tab_changed(self, _index: int) -> None:
        tab = self.current_tab()
        if tab:
            u = tab.current_url()
            self.nav_bar.set_url_display(u, bookmarked=self.db.is_bookmarked(u))

    def _toggle_bookmark(self) -> None:
        tab = self.current_tab()
        if not tab:
            return
        url = tab.current_url()
        if not url:
            return
        if self.db.is_bookmarked(url):
            self.db.remove_bookmark(url)
        else:
            self.db.add_bookmark(tab.current_title(), url)
        self.nav_bar.set_url_display(url, bookmarked=self.db.is_bookmarked(url))
        self.refresh_bookmarks_bar()

    def _show_history_dialog(self) -> None:
        dlg = HistoryBookmarksDialog(self.db, self)
        dlg.openUrlRequested.connect(self.navigate_current)
        dlg.exec()
        self.refresh_bookmarks_bar()

    def _toggle_inspector(self) -> None:
        self.inspector.setVisible(not self.inspector.isVisible())

    def _analyze_active_url_with_engine(self) -> None:
        tab = self.current_tab()
        url = tab.current_url() if tab else self.home_url
        if not url or not url.startswith(("http://", "https://")):
            url = self.home_url
        self.nav_bar.btn_analyze.setEnabled(False)
        self.nav_bar.btn_analyze.setText("Analyse en cours...")
        worker = _HttpTraceWorker(self.http_engine, url, self)
        worker.finishedTrace.connect(self._on_worker_trace_done)
        self._workers.append(worker)
        worker.start()

    def _on_worker_trace_done(self, trace: ExchangeTrace) -> None:
        self.nav_bar.btn_analyze.setEnabled(True)
        self.nav_bar.btn_analyze.setText("Analyser HTTP + Diagramme")
        self.inspector.setVisible(True)
        self.openTraceInDiagrams.emit(trace)

    def _on_engine_trace(self, trace: ExchangeTrace) -> None:
        # Appelé potentiellement depuis un thread worker : planifier via QTimer/slot si nécessaire
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, lambda t=trace: self.inspector.add_http_trace(t))

    def set_theme_mode(self, dark_mode: bool) -> None:
        self.nav_bar.refresh_icons(dark_mode)
