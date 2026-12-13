"""Vue de gestion du Cache HTTP Pédagogique (HIT, MISS, 304, max-age, no-cache, no-store) vs Cache Chromium."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from weblab.browser.interceptor import BrowserProfileController
from weblab.core.cache_manager import HttpCacheManager, get_header_ci
from weblab.core.http_engine import HttpEngine


def _make_stat_card(title: str, initial: str = "0") -> tuple[QFrame, QLabel]:
    card = QFrame()
    card.setObjectName("StatCard")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 10, 14, 10)
    lay.setSpacing(3)
    val = QLabel(initial)
    val.setObjectName("StatValue")
    lbl = QLabel(title)
    lbl.setObjectName("StatLabel")
    lay.addWidget(val)
    lay.addWidget(lbl)
    return card, val


class CacheManagerView(QWidget):
    """Console complète d'observation et de manipulation du Cache HTTP Pédagogique et distinction avec Chromium."""

    def __init__(
        self,
        cache: HttpCacheManager,
        engine: HttpEngine,
        profile_ctrl: BrowserProfileController,
        demo_base_url: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.cache = cache
        self.engine = engine
        self.profile_ctrl = profile_ctrl
        self.demo_base_url = demo_base_url.rstrip("/")
        self._entries_keys: list[str] = []
        self._build_ui()
        self.refresh_view()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Titre & Distinction Cache HTTP Pédagogique vs Cache Chromium
        top = QHBoxLayout()
        t_col = QVBoxLayout()
        lbl_t = QLabel("Gestionnaire de Cache HTTP Pédagogique")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Distingue le Cache HTTP Pédagogique WebLab (inspectable octet par octet, ETag, Last-Modified, 304) du cache interne opaque de Chromium."
        )
        lbl_s.setObjectName("SectionSubtitle")
        t_col.addWidget(lbl_t)
        t_col.addWidget(lbl_s)
        top.addLayout(t_col, 1)

        self.chk_enabled = QCheckBox("Cache HTTP Pédagogique Activé")
        self.chk_enabled.setChecked(self.cache.enabled)
        self.chk_enabled.toggled.connect(self._on_toggle_cache)
        top.addWidget(self.chk_enabled)

        btn_clear_chromium = QPushButton("Vider le cache interne Chromium")
        btn_clear_chromium.setToolTip("Appelle QWebEngineProfile.clearHttpCache() sans toucher au cache pédagogique")
        btn_clear_chromium.clicked.connect(self._clear_chromium_only)
        top.addWidget(btn_clear_chromium)
        root.addLayout(top)

        # Cartes KPI temps réel
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        c1, self.val_entries = _make_stat_card("Ressources en cache")
        c2, self.val_hits = _make_stat_card("Cache HIT directs")
        c3, self.val_misses = _make_stat_card("Cache MISS")
        c4, self.val_304 = _make_stat_card("Revalidations 304")
        c5, self.val_rate = _make_stat_card("Taux d'efficacité", "0 %")
        c6, self.val_saved = _make_stat_card("Données économisées", "0 o")
        for c in (c1, c2, c3, c4, c5, c6):
            kpi_row.addWidget(c)
        root.addLayout(kpi_row)

        # Barre d'actions & Démonstrations directes des directives Cache-Control
        act_card = QFrame()
        act_card.setObjectName("CardFrame")
        act_lay = QHBoxLayout(act_card)
        act_lay.setContentsMargins(12, 8, 12, 8)
        act_lay.setSpacing(8)

        btn_test_maxage = QPushButton("Tester max-age=15s")
        btn_test_maxage.setObjectName("PrimaryButton")
        btn_test_maxage.clicked.connect(lambda: self._quick_test_directive("?max_age=15"))

        btn_test_nocache = QPushButton("Tester no-cache")
        btn_test_nocache.clicked.connect(lambda: self._quick_test_directive("?cc=no-cache"))

        btn_test_nostore = QPushButton("Tester no-store")
        btn_test_nostore.clicked.connect(lambda: self._quick_test_directive("?cc=no-store"))

        act_lay.addWidget(btn_test_maxage)
        act_lay.addWidget(btn_test_nocache)
        act_lay.addWidget(btn_test_nostore)
        act_lay.addStretch(1)

        btn_expire_one = QPushButton("Expirer")
        btn_expire_one.setToolTip("Expirer manuellement la ressource sélectionnée")
        btn_expire_one.clicked.connect(self._expire_selected)

        btn_expire_all = QPushButton("Expirer tout")
        btn_expire_all.clicked.connect(self._expire_all)

        btn_del_one = QPushButton("Supprimer")
        btn_del_one.setToolTip("Supprimer la ressource sélectionnée du cache")
        btn_del_one.clicked.connect(self._delete_selected)

        btn_clear_all = QPushButton("Vider Cache HTTP")
        btn_clear_all.setObjectName("DangerButton")
        btn_clear_all.clicked.connect(self._clear_pedagogical_cache)

        btn_refresh = QPushButton("Actualiser")
        btn_refresh.clicked.connect(self.refresh_view)

        for b in (btn_expire_one, btn_expire_all, btn_del_one, btn_clear_all, btn_refresh):
            act_lay.addWidget(b)
        root.addWidget(act_card)

        # Tableau des ressources en cache + Inspection détaillée
        splitter = QSplitter(Qt.Orientation.Vertical)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["État", "URL de la ressource", "Taille", "TTL / Validité", "Cache-Control", "ETag", "Last-Modified", "Hits / Économisé"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col_i in range(2, 8):
            hh.setSectionResizeMode(col_i, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_row_selected)

        self.txt_preview = QTextEdit()
        self.txt_preview.setReadOnly(True)
        self.txt_preview.setPlaceholderText("Sélectionnez une ressource du cache pour inspecter ses en-têtes complets et un aperçu de son contenu...")
        self.txt_preview.setMaximumHeight(190)

        splitter.addWidget(self.table)
        splitter.addWidget(self.txt_preview)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

    @staticmethod
    def _fmt_bytes(num: int) -> str:
        if num < 1024:
            return f"{num} o"
        if num < 1024 * 1024:
            return f"{num / 1024:.1f} Ko"
        return f"{num / (1024 * 1024):.2f} Mo"

    def refresh_view(self) -> None:
        stats = self.cache.get_stats()
        self.chk_enabled.blockSignals(True)
        self.chk_enabled.setChecked(stats["enabled"])
        self.chk_enabled.blockSignals(False)

        self.val_entries.setText(str(stats["entries_count"]))
        self.val_hits.setText(str(stats["hits"]))
        self.val_misses.setText(str(stats["misses"]))
        self.val_304.setText(str(stats["revalidations_304"]))
        self.val_rate.setText(f"{stats['hit_rate_percent']} %")
        self.val_saved.setText(self._fmt_bytes(stats["total_bytes_saved"]))

        entries = self.cache.list_entries()
        self._entries_keys = [e.cache_key for e in entries]
        self.table.setRowCount(len(entries))

        for r, entry in enumerate(entries):
            fresh = entry.is_fresh()
            if entry.no_cache:
                state_txt, col = "REVALIDER (no-cache)", "#60A5FA"
            elif fresh:
                state_txt, col = "FRAIS (HIT)", "#10B981"
            else:
                state_txt, col = "EXPIRÉ (304/200)", "#F59E0B"

            rem = entry.remaining_seconds()
            ttl_str = f"{rem:.0f} s" if rem > 0 else ("Expiré manuellement" if entry.manually_expired else "Expiré")
            cc_val = get_header_ci(entry.headers, "Cache-Control") or "-"

            it_state = QTableWidgetItem(state_txt)
            it_state.setForeground(QColor(col))
            self.table.setItem(r, 0, it_state)
            self.table.setItem(r, 1, QTableWidgetItem(entry.url))
            self.table.setItem(r, 2, QTableWidgetItem(self._fmt_bytes(len(entry.body))))
            self.table.setItem(r, 3, QTableWidgetItem(ttl_str))
            self.table.setItem(r, 4, QTableWidgetItem(cc_val))
            self.table.setItem(r, 5, QTableWidgetItem(entry.etag or "-"))
            self.table.setItem(r, 6, QTableWidgetItem(entry.last_modified or "-"))
            self.table.setItem(r, 7, QTableWidgetItem(f"{entry.hit_count} hits ({self._fmt_bytes(entry.bytes_saved)})"))

    def _selected_key(self) -> str | None:
        r = self.table.currentRow()
        if 0 <= r < len(self._entries_keys):
            return self._entries_keys[r]
        return None

    def _on_row_selected(self) -> None:
        key = self._selected_key()
        if not key:
            return
        entry = self.cache.get_entry(key)
        if not entry:
            return
        stored_dt = datetime.fromtimestamp(entry.stored_at).strftime("%d/%m/%Y %H:%M:%S")
        exp_dt = (
            datetime.fromtimestamp(entry.expires_at).strftime("%d/%m/%Y %H:%M:%S")
            if entry.expires_at
            else "(Pas d'expiration fixe)"
        )
        hdr_lines = "\n".join(f"  {k}: {v}" for k, v in entry.headers.items())
        body_prev = entry.body[:600].decode("utf-8", errors="replace")
        self.txt_preview.setPlainText(
            f"Clé : {entry.cache_key}\n"
            f"Stockée le : {stored_dt}  |  Expire le : {exp_dt}  |  max-age : {entry.max_age}s\n"
            f"En-têtes mémorisés :\n{hdr_lines}\n\n"
            f"Aperçu des données ({len(entry.body)} octets) :\n{body_prev}"
        )

    def _on_toggle_cache(self, checked: bool) -> None:
        self.cache.enabled = checked
        self.refresh_view()

    def _expire_selected(self) -> None:
        key = self._selected_key()
        if key:
            self.cache.expire_entry_manually(key)
            self.refresh_view()

    def _expire_all(self) -> None:
        self.cache.expire_all_manually()
        self.refresh_view()

    def _delete_selected(self) -> None:
        key = self._selected_key()
        if key:
            self.cache.delete_entry(key)
            self.txt_preview.clear()
            self.refresh_view()

    def _clear_pedagogical_cache(self) -> None:
        self.cache.clear_all()
        self.cache.reset_stats()
        self.txt_preview.clear()
        self.refresh_view()

    def _clear_chromium_only(self) -> None:
        self.profile_ctrl.clear_chromium_cache()
        QMessageBox.information(
            self,
            "Cache Chromium vidé",
            "Le cache HTTP interne du moteur Chromium (QtWebEngine) a été purgé.\n"
            "Les entrées de votre Cache HTTP Pédagogique WebLab ont été préservées.",
        )

    def _quick_test_directive(self, query_suffix: str) -> None:
        url = f"{self.demo_base_url}/exercice/social.html{query_suffix}"
        self.cache.enabled = True
        self.engine.execute(
            "GET",
            url,
            use_cache=True,
            use_proxy=False,
            close_connection_after=True,
            source_module="Cache Lab",
            title=f"Test directive Cache : {query_suffix}",
        )
        self.refresh_view()
