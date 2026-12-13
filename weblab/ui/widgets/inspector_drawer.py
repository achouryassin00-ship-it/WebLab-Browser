"""Panneau d'inspection réseau intégré au navigateur (Trafic Chromium + Traces HTTP + Explications pédagogiques)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from weblab.core.knowledge import explain_header, explain_status
from weblab.models.network_models import ExchangeTrace


class NetworkInspectorDrawer(QFrame):
    """Panneau d'inspection réseau ancré sous le navigateur (style Chrome DevTools enrichi pour le cours)."""

    openInHttpLabRequested = Signal(str)
    openTraceDiagramRequested = Signal(object)  # ExchangeTrace

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CardFrame")
        self._rows_meta: list[dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        # Barre supérieure de l'inspecteur
        header = QHBoxLayout()
        lbl = QLabel("Inspecteur Réseau Intégré")
        lbl.setObjectName("SectionTitle")

        self.lbl_counter = QLabel("0 requête capturée")
        self.lbl_counter.setObjectName("SectionSubtitle")

        self.btn_send_lab = QPushButton("Ouvrir dans Labo HTTP")
        self.btn_send_lab.clicked.connect(self._on_open_in_lab)

        self.btn_show_diag = QPushButton("Voir Diagramme")
        self.btn_show_diag.clicked.connect(self._on_open_diagram)
        self.btn_show_diag.setEnabled(False)

        self.btn_clear = QPushButton("Effacer")
        self.btn_clear.clicked.connect(self.clear_entries)

        header.addWidget(lbl)
        header.addSpacing(10)
        header.addWidget(self.lbl_counter)
        header.addStretch(1)
        header.addWidget(self.btn_send_lab)
        header.addWidget(self.btn_show_diag)
        header.addWidget(self.btn_clear)
        root.addLayout(header)

        # Splitter horizontal : Tableau des requêtes à gauche, Détails & Explications à droite
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Heure", "Source", "Méthode", "Statut / Type", "Cache / Durée", "URL"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.setAlternatingRowColors(True)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)

        self.detail_tabs = QTabWidget()
        self.txt_pedagogy = QTextEdit()
        self.txt_pedagogy.setReadOnly(True)
        self.txt_pedagogy.setPlaceholderText(
            "Sélectionnez une ligne à gauche pour lire l'explication pédagogique des en-têtes et du code HTTP..."
        )
        self.txt_raw = QTextEdit()
        self.txt_raw.setReadOnly(True)
        self.txt_raw.setPlaceholderText("Trames HTTP brutes (Requête & Réponse) lorsque capturées via le moteur HTTP...")

        self.detail_tabs.addTab(self.txt_pedagogy, "Explication Pédagogique")
        self.detail_tabs.addTab(self.txt_raw, "Trame Brute HTTP")

        splitter.addWidget(self.table)
        splitter.addWidget(self.detail_tabs)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        root.addWidget(splitter, 1)

    def add_chromium_request(self, entry: dict[str, Any]) -> None:
        meta = {"kind": "chromium", "url": entry["url"], "data": entry, "trace": None}
        self._append_row(
            time_str=entry["timestamp"],
            source="Chromium",
            method=entry["method"],
            status_str=entry["resource_type"],
            cache_str="Flux WebEngine",
            url=entry["url"],
            color="#38BDF8",
            meta=meta,
        )

    def add_http_trace(self, trace: ExchangeTrace) -> None:
        code = trace.response.status_code
        col = "#10B981" if 200 <= code < 300 else ("#F59E0B" if 300 <= code < 400 else "#EF4444")
        meta = {"kind": "trace", "url": trace.request.url, "data": None, "trace": trace}
        self._append_row(
            time_str=trace.started_at[11:19],
            source=trace.source_module,
            method=trace.request.method,
            status_str=f"{code} {trace.response.reason_phrase}",
            cache_str=f"{trace.response.cache_status} • {trace.total_elapsed_ms:.1f} ms",
            url=trace.request.url or trace.title,
            color=col,
            meta=meta,
        )

    def _append_row(
        self,
        time_str: str,
        source: str,
        method: str,
        status_str: str,
        cache_str: str,
        url: str,
        color: str,
        meta: dict[str, Any],
    ) -> None:
        if len(self._rows_meta) >= 300:
            self.table.removeRow(0)
            self._rows_meta.pop(0)

        row = self.table.rowCount()
        self.table.insertRow(row)
        self._rows_meta.append(meta)

        vals = [time_str, source, method, status_str, cache_str, url]
        for col_idx, val in enumerate(vals):
            item = QTableWidgetItem(val)
            if col_idx in (2, 3):
                item.setForeground(QColor(color))
            self.table.setItem(row, col_idx, item)

        self.table.scrollToBottom()
        self.lbl_counter.setText(f"{len(self._rows_meta)} échange(s) capturé(s)")

    def clear_entries(self) -> None:
        self.table.setRowCount(0)
        self._rows_meta.clear()
        self.txt_pedagogy.clear()
        self.txt_raw.clear()
        self.btn_show_diag.setEnabled(False)
        self.lbl_counter.setText("0 requête capturée")

    def _selected_meta(self) -> dict[str, Any] | None:
        row = self.table.currentRow()
        if 0 <= row < len(self._rows_meta):
            return self._rows_meta[row]
        return None

    def _on_selection_changed(self) -> None:
        meta = self._selected_meta()
        if meta is None:
            self.btn_show_diag.setEnabled(False)
            return

        if meta["kind"] == "chromium":
            self.btn_show_diag.setEnabled(False)
            d = meta["data"]
            self.txt_pedagogy.setPlainText(
                f"Flux de navigation Chromium intercepté en direct :\n"
                f"• Méthode : {d['method']}\n"
                f"• URL : {d['url']}\n"
                f"• Type de ressource : {d['resource_type']}\n"
                f"• Page initiatrice (Referer) : {d['initiator'] or '(Navigation directe)'}\n\n"
                f"Astuce : Cliquez sur « Analyser HTTP + Diagramme » dans la barre d'adresse ou sur "
                f"« Ouvrir l'URL sélectionnée dans le Labo HTTP » pour inspecter la trame TCP/HTTP brute exacte "
                f"et générer le diagramme de séquence complet."
            )
            self.txt_raw.setPlainText(
                f"{d['method']} {d['url']}\nInitiateur : {d['initiator']}\nMoteur : QtWebEngine (Chromium)"
            )
            return

        trace: ExchangeTrace = meta["trace"]
        self.btn_show_diag.setEnabled(True)
        st_exp = explain_status(trace.response.status_code)
        lines = [
            f"=== CODE DE STATUT : {trace.response.status_code} {st_exp.phrase_en} ({st_exp.phrase_fr}) ===",
            f"Explication : {st_exp.explanation}",
            f"Cas du cours : {st_exp.course_use_case}",
            f"Cache : {trace.response.cache_status} | Connexion TCP : {trace.response.tcp_connection_id or 'Cache local'} "
            f"({'Réutilisée Keep-Alive' if trace.response.tcp_reused else 'Nouvelle'})",
            "",
            "=== EN-TÊTES DE REQUÊTE EXPLIQUÉS ===",
        ]
        for hk, hv in trace.request.headers.items():
            exp = explain_header(hk)
            desc = f" -> {exp.summary}" if exp else ""
            lines.append(f"• {hk}: {hv}{desc}")

        lines.append("\n=== EN-TÊTES DE RÉPONSE EXPLIQUÉS ===")
        for hk, hv in trace.response.headers.items():
            exp = explain_header(hk)
            desc = f" -> {exp.summary}" if exp else ""
            lines.append(f"• {hk}: {hv}{desc}")

        self.txt_pedagogy.setPlainText("\n".join(lines))
        self.txt_raw.setPlainText(
            "--- REQUÊTE ENVOYÉE ---\n"
            + (trace.request.raw_wire or "(Vide)")
            + "\n\n--- RÉPONSE REÇUE ---\n"
            + (trace.response.raw_wire_headers or "")
            + "\n"
            + (trace.response.raw_wire_body_preview or "")
        )

    def _on_open_in_lab(self) -> None:
        meta = self._selected_meta()
        if meta and meta.get("url"):
            self.openInHttpLabRequested.emit(meta["url"])

    def _on_open_diagram(self) -> None:
        meta = self._selected_meta()
        if meta and meta.get("trace") is not None:
            self.openTraceDiagramRequested.emit(meta["trace"])
