"""Mode Démonstration Pédagogique : les 17 scénarios du cours en 1 clic avec diagramme animé en direct."""

from __future__ import annotations

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from weblab.demo_server.scenarios import SCENARIOS_CATALOG, ScenarioRunResult, ScenarioRunner
from weblab.diagrams.diagram_widget import SequenceDiagramWidget


class _ScenarioWorker(QThread):
    finishedRun = Signal(object)  # ScenarioRunResult

    def __init__(self, runner: ScenarioRunner, scenario_id: str, parent=None) -> None:
        super().__init__(parent)
        self.runner = runner
        self.scenario_id = scenario_id

    def run(self) -> None:
        res = self.runner.run(self.scenario_id)
        self.finishedRun.emit(res)


class ScenariosView(QWidget):
    """Interface en 1 clic pour exécuter les 17 scénarios hors-ligne et observer immédiatement le diagramme réseau."""

    openExerciseInBrowser = Signal(str)

    def __init__(self, runner: ScenarioRunner, demo_base_url: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.runner = runner
        self.demo_base_url = demo_base_url.rstrip("/")
        self._worker: _ScenarioWorker | None = None
        self._scenario_buttons: list[QPushButton] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        t_col = QVBoxLayout()
        lbl_t = QLabel("Mode Démonstration Pédagogique (100 % Local & Sans Internet)")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Reproduction concrète des exercices de M. Mohamed Hadj Kacem (social.html, style.css, logo.png, rs.jpg) en un clic."
        )
        lbl_s.setObjectName("SectionSubtitle")
        t_col.addWidget(lbl_t)
        t_col.addWidget(lbl_s)
        top.addLayout(t_col, 1)

        btn_open_social = QPushButton("🌐 Ouvrir social.html dans le Navigateur")
        btn_open_social.setObjectName("PrimaryButton")
        btn_open_social.clicked.connect(
            lambda: self.openExerciseInBrowser.emit(f"{self.demo_base_url}/exercice/social.html")
        )
        top.addWidget(btn_open_social)
        root.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- Colonne Gauche : Liste claire des 17 boutons de scénarios classés par thème ---
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMinimumWidth(315)
        scroll.setMaximumWidth(370)

        btn_container = QWidget()
        cat_layout = QVBoxLayout(btn_container)
        cat_layout.setContentsMargins(2, 2, 8, 2)
        cat_layout.setSpacing(10)

        categories: dict[str, list] = {}
        for sc in SCENARIOS_CATALOG:
            categories.setdefault(sc.category, []).append(sc)

        for cat_name, items in categories.items():
            card = QFrame()
            card.setObjectName("CardFrame")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(12, 10, 12, 10)
            c_lay.setSpacing(6)

            lbl_cat = QLabel(cat_name)
            lbl_cat.setObjectName("SectionTitle")
            c_lay.addWidget(lbl_cat)

            for sc in items:
                btn = QPushButton(f"▶  {sc.button_label}")
                btn.setToolTip(f"{sc.title}\n{sc.description}\nRéf. : {sc.course_reference}")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setStyleSheet("text-align: left; padding: 7px 11px;")
                sid = sc.scenario_id
                btn.clicked.connect(lambda _c=False, s=sid: self.launch_scenario(s))
                self._scenario_buttons.append(btn)
                c_lay.addWidget(btn)
            cat_layout.addWidget(card)

        cat_layout.addStretch(1)
        scroll.setWidget(btn_container)

        # --- Colonne Droite : Synthèse pédagogique + Diagramme de séquence animé ---
        right_split = QSplitter(Qt.Orientation.Vertical)

        summary_card = QFrame()
        summary_card.setObjectName("CardFrame")
        s_lay = QVBoxLayout(summary_card)
        s_lay.setContentsMargins(12, 10, 12, 10)

        self.lbl_active_sc = QLabel("Sélectionnez un des 17 scénarios à gauche pour lancer l'échange réel.")
        self.lbl_active_sc.setObjectName("SectionTitle")
        self.txt_summary = QTextBrowser()
        self.txt_summary.setMaximumHeight(185)
        self.txt_summary.setMarkdown(
            "Chaque bouton exécute de **véritables échanges TCP/HTTP** contre le serveur Web local intégré "
            "(`127.0.0.1`) ou le Forward Proxy local, sans jamais simuler ni inventer d'événements."
        )
        s_lay.addWidget(self.lbl_active_sc)
        s_lay.addWidget(self.txt_summary)

        self.diagram_widget = SequenceDiagramWidget()

        right_split.addWidget(summary_card)
        right_split.addWidget(self.diagram_widget)
        right_split.setStretchFactor(0, 1)
        right_split.setStretchFactor(1, 4)

        splitter.addWidget(scroll)
        splitter.addWidget(right_split)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 5)
        root.addWidget(splitter, 1)

    def launch_scenario(self, scenario_id: str) -> None:
        for b in self._scenario_buttons:
            b.setEnabled(False)
        self.lbl_active_sc.setText("Exécution réseau du scénario en cours...")
        self._worker = _ScenarioWorker(self.runner, scenario_id, self)
        self._worker.finishedRun.connect(self._on_scenario_done)
        self._worker.start()

    def _on_scenario_done(self, res: ScenarioRunResult) -> None:
        for b in self._scenario_buttons:
            b.setEnabled(True)
        self.lbl_active_sc.setText(f"{res.scenario.title}  •  Réf. : {res.scenario.course_reference}")
        self.txt_summary.setMarkdown(res.summary_markdown)
        self.diagram_widget.set_trace(res.primary_trace, auto_animate=True)

    def set_theme_mode(self, dark_mode: bool) -> None:
        self.diagram_widget.set_theme_mode(dark_mode)
