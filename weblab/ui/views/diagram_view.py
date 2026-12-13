"""Vue dédiée au Générateur Automatique de Diagrammes de Séquence Réseau (Animation & Export SVG/PNG)."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from weblab.core.http_engine import HttpEngine
from weblab.diagrams.diagram_widget import SequenceDiagramWidget
from weblab.models.network_models import ExchangeTrace


class DiagramStudioView(QWidget):
    """Studio complet de visualisation et d'exportation des diagrammes de séquence générés à partir d'échanges réels."""

    def __init__(self, engine: HttpEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self._traces: list[ExchangeTrace] = []
        self._build_ui()
        self.engine.add_trace_listener(self._on_new_trace_threadsafe)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # En-tête & Sélecteur d'échange réel
        top = QHBoxLayout()
        t_col = QVBoxLayout()
        lbl_t = QLabel("Diagrammes de Séquence Réseau Automatiques")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Générés exclusivement à partir des véritables événements TCP, TLS, Cache, Proxy et HTTP observés (inspirés des corrections du cours)."
        )
        lbl_s.setObjectName("SectionSubtitle")
        t_col.addWidget(lbl_t)
        t_col.addWidget(lbl_s)
        top.addLayout(t_col, 1)

        top.addWidget(QLabel("Échange observé :"))
        self.combo_traces = QComboBox()
        self.combo_traces.setMinimumWidth(360)
        self.combo_traces.currentIndexChanged.connect(self._on_trace_combo_changed)
        top.addWidget(self.combo_traces)

        btn_latest = QPushButton("Dernier échange")
        btn_latest.clicked.connect(self._select_latest)
        top.addWidget(btn_latest)
        root.addLayout(top)

        # Légende pédagogique des couleurs
        legend = QFrame()
        legend.setObjectName("CardFrame")
        leg_lay = QHBoxLayout(legend)
        leg_lay.setContentsMargins(14, 7, 14, 7)
        leg_lay.setSpacing(18)
        items = [
            ("#F87171", "● TCP Open / Close"),
            ("#22D3EE", "● Keep-Alive"),
            ("#38BDF8", "● Requête HTTP"),
            ("#34D399", "● 2xx / Cache HIT"),
            ("#FBBF24", "● 304 / Cache MISS"),
            ("#FB923C", "● Redirection 301/302"),
            ("#FB7185", "● Auth 401/407 & Erreurs"),
        ]
        for color, text in items:
            lbl = QLabel(text)
            lbl.setStyleSheet(f"color: {color}; font-weight: 700; font-size: 11.8px;")
            leg_lay.addWidget(lbl)
        leg_lay.addStretch(1)
        root.addWidget(legend)

        self.diagram_widget = SequenceDiagramWidget()
        root.addWidget(self.diagram_widget, 1)

    def _on_new_trace_threadsafe(self, trace: ExchangeTrace) -> None:
        QTimer.singleShot(0, lambda t=trace: self._register_trace(t))

    def _register_trace(self, trace: ExchangeTrace) -> None:
        if trace in self._traces:
            return
        self._traces.append(trace)
        time_tag = trace.started_at[11:19] if len(trace.started_at) >= 19 else ""
        label = f"[{time_tag}] {trace.title} ({len(trace.events)} évts)"
        self.combo_traces.addItem(label)
        self.combo_traces.setCurrentIndex(self.combo_traces.count() - 1)

    def display_trace(self, trace: ExchangeTrace, animate: bool = True) -> None:
        if trace not in self._traces:
            self._register_trace(trace)
        else:
            idx = self._traces.index(trace)
            self.combo_traces.setCurrentIndex(idx)
        self.diagram_widget.set_trace(trace, auto_animate=animate)

    def _on_trace_combo_changed(self, idx: int) -> None:
        if 0 <= idx < len(self._traces):
            self.diagram_widget.set_trace(self._traces[idx], auto_animate=False)

    def _select_latest(self) -> None:
        if self._traces:
            self.combo_traces.setCurrentIndex(len(self._traces) - 1)

    def set_theme_mode(self, dark_mode: bool) -> None:
        self.diagram_widget.set_theme_mode(dark_mode)
