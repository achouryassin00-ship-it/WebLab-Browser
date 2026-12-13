"""Widget interactif et animé de diagrammes de séquence réseau avec export PNG et SVG."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from weblab.config import EXPORT_DIR
from weblab.diagrams.sequence_builder import (
    DiagramStep,
    SequenceDiagramModel,
    build_diagram_model,
    save_diagram_svg,
)
from weblab.models.network_models import ExchangeTrace


class SequenceCanvas(QWidget):
    """Canevas QPainter haute précision avec animation fluide du trajet des paquets et sélection au clic."""

    stepSelected = Signal(object)  # DiagramStep | None

    COL_SPACING = 195
    MARGIN_X = 95
    HEADER_Y = 76
    FIRST_STEP_Y = 158
    ROW_HEIGHT = 68

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.dark_mode = True
        self.zoom_factor = 1.0
        self.model = build_diagram_model(None, dark_mode=True)
        self.selected_step_index: int = -1

        # État d'animation : active_anim_step (0..N-1) et anim_progress (0.0..1.0)
        self.is_animating = False
        self.anim_step_idx = -1
        self.anim_progress = 1.0
        self._hit_zones: list[tuple[QRectF, DiagramStep]] = []

        self.setMouseTracking(True)
        self._update_canvas_size()

    def set_model(self, model: SequenceDiagramModel, reset_anim: bool = True) -> None:
        self.model = model
        if reset_anim:
            self.is_animating = False
            self.anim_step_idx = len(model.steps) - 1 if model.steps else -1
            self.anim_progress = 1.0
            self.selected_step_index = 0 if model.steps else -1
        self._update_canvas_size()
        self.update()
        if model.steps and self.selected_step_index == 0:
            self.stepSelected.emit(model.steps[0])

    def set_zoom(self, factor: float) -> None:
        self.zoom_factor = max(0.6, min(1.8, factor))
        self._update_canvas_size()
        self.update()

    def _logical_dimensions(self) -> tuple[int, int]:
        cols = max(2, len(self.model.participants))
        w = max(720, self.MARGIN_X * 2 + (cols - 1) * self.COL_SPACING)
        h = max(360, self.FIRST_STEP_Y + len(self.model.steps) * self.ROW_HEIGHT + 76)
        return w, h

    def _update_canvas_size(self) -> None:
        lw, lh = self._logical_dimensions()
        self.setMinimumSize(int(lw * self.zoom_factor), int(lh * self.zoom_factor))
        self.resize(int(lw * self.zoom_factor), int(lh * self.zoom_factor))

    def render_to_png(self, file_path: Path | str) -> Path:
        """Exporte l'intégralité du diagramme en PNG haute résolution (2x HiDPI)."""
        out = Path(file_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        lw, lh = self._logical_dimensions()
        scale = 2.0
        img = QImage(int(lw * scale), int(lh * scale), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("#0B1120" if self.dark_mode else "#FFFFFF"))

        prev_anim = (self.is_animating, self.anim_step_idx, self.anim_progress)
        self.is_animating = False
        self.anim_step_idx = len(self.model.steps) - 1
        self.anim_progress = 1.0
        try:
            painter = QPainter(img)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            painter.scale(scale, scale)
            self._paint_diagram(painter, lw, lh)
            painter.end()
        finally:
            self.is_animating, self.anim_step_idx, self.anim_progress = prev_anim

        img.save(str(out), "PNG")
        return out

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.scale(self.zoom_factor, self.zoom_factor)
        lw, lh = self._logical_dimensions()
        self._paint_diagram(painter, lw, lh)
        painter.end()

    def _paint_diagram(self, painter: QPainter, width: int, height: int) -> None:
        self._hit_zones.clear()

        bg_col = QColor("#0B1120" if self.dark_mode else "#FFFFFF")
        card_col = QColor("#152036" if self.dark_mode else "#F8FAFC")
        border_col = QColor("#334155" if self.dark_mode else "#CBD5E1")
        text_main = QColor("#F8FAFC" if self.dark_mode else "#0F172A")
        text_muted = QColor("#94A3B8" if self.dark_mode else "#475569")
        lifeline_col = QColor("#293852" if self.dark_mode else "#CBD5E1")

        painter.fillRect(QRectF(0, 0, width, height), bg_col)

        # Titre & sous-titre
        f_title = QFont("Segoe UI", 13, QFont.Weight.Bold)
        painter.setFont(f_title)
        painter.setPen(text_main)
        painter.drawText(QPointF(28, 32), self.model.title)

        f_sub = QFont("Segoe UI", 9)
        painter.setFont(f_sub)
        painter.setPen(text_muted)
        painter.drawText(QPointF(28, 52), self.model.subtitle)

        col_x: dict[str, float] = {}
        for idx, actor in enumerate(self.model.participants):
            col_x[actor] = float(self.MARGIN_X + idx * self.COL_SPACING)

        # En-têtes des participants (Client, Cache, Proxy, Serveur Web) + Lignes de vie
        bottom_y = float(height - 38)
        f_actor = QFont("Segoe UI", 10, QFont.Weight.Bold)
        actor_badges = {
            "Client": "#38BDF8",
            "Cache": "#A78BFA",
            "Proxy": "#F59E0B",
            "Serveur Web": "#34D399",
        }

        for actor in self.model.participants:
            cx = col_x[actor]
            pen_life = QPen(lifeline_col, 1.8, Qt.PenStyle.DashLine)
            painter.setPen(pen_life)
            painter.drawLine(QPointF(cx, self.HEADER_Y + 42), QPointF(cx, bottom_y))

            box_rect = QRectF(cx - 78, self.HEADER_Y, 156, 40)
            accent = QColor(actor_badges.get(actor, "#38BDF8"))
            painter.setBrush(QBrush(card_col))
            painter.setPen(QPen(accent, 1.8))
            painter.drawRoundedRect(box_rect, 10, 10)

            # Petit point lumineux d'acteur
            painter.setBrush(QBrush(accent))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(cx - 60, self.HEADER_Y + 20), 4.5, 4.5)

            painter.setFont(f_actor)
            painter.setPen(text_main)
            painter.drawText(box_rect.adjusted(12, 0, 0, 0), Qt.AlignmentFlag.AlignCenter, actor)

        if not self.model.steps:
            painter.setFont(QFont("Segoe UI", 11))
            painter.setPen(text_muted)
            painter.drawText(
                QRectF(0, 180, width, 100),
                Qt.AlignmentFlag.AlignCenter,
                "Aucun événement réseau à représenter.\nLancez une requête dans le Laboratoire HTTP ou cliquez sur un Scénario de démonstration.",
            )
            return

        f_msg = QFont("Consolas", 9, QFont.Weight.Bold)
        f_sub_msg = QFont("Segoe UI", 8)
        fm_msg = QFontMetrics(f_msg)

        max_visible_idx = self.anim_step_idx if self.anim_step_idx >= 0 else len(self.model.steps) - 1

        for idx, step in enumerate(self.model.steps):
            if idx > max_visible_idx:
                break

            y = float(self.FIRST_STEP_Y + idx * self.ROW_HEIGHT)
            col = QColor(step.color_hex)
            is_selected = idx == self.selected_step_index
            is_current_anim = self.is_animating and idx == self.anim_step_idx

            # Zone cliquable de la ligne
            row_rect = QRectF(24, y - 26, width - 48, 52)
            self._hit_zones.append((row_rect, step))

            if is_selected:
                hl = QColor(col)
                hl.setAlpha(28 if self.dark_mode else 22)
                painter.setBrush(QBrush(hl))
                painter.setPen(QPen(col, 1.0, Qt.PenStyle.DotLine))
                painter.drawRoundedRect(row_rect, 8, 8)

            # Cas 1 : Bannière de séparation de phase
            if step.event_type == "note" and step.source != step.target:
                banner_rect = QRectF(self.MARGIN_X - 50, y - 16, width - 2 * (self.MARGIN_X - 50), 32)
                painter.setBrush(QBrush(card_col))
                painter.setPen(QPen(border_col, 1.3))
                painter.drawRoundedRect(banner_rect, 7, 7)
                painter.setFont(f_msg)
                painter.setPen(text_main)
                painter.drawText(banner_rect, Qt.AlignmentFlag.AlignCenter, step.label)
                continue

            # Cas 2 : Note locale sur un même acteur (ex: Cache interne Proxy)
            if step.is_self_note and step.source == step.target:
                cx = col_x[step.source]
                note_rect = QRectF(cx - 155, y - 19, 310, 38)
                painter.setBrush(QBrush(card_col))
                painter.setPen(QPen(col, 1.6, Qt.PenStyle.DashLine if step.dashed else Qt.PenStyle.SolidLine))
                painter.drawRoundedRect(note_rect, 8, 8)
                painter.setFont(f_msg)
                painter.setPen(col)
                painter.drawText(
                    note_rect.adjusted(6, 2, -6, -16),
                    Qt.AlignmentFlag.AlignCenter,
                    fm_msg.elidedText(step.label, Qt.TextElideMode.ElideRight, 294),
                )
                if step.sublabel:
                    painter.setFont(f_sub_msg)
                    painter.setPen(text_muted)
                    painter.drawText(
                        note_rect.adjusted(6, 18, -6, -2),
                        Qt.AlignmentFlag.AlignCenter,
                        step.sublabel[:56],
                    )
                continue

            # Cas 3 : Flèche directionnelle entre deux participants
            x1 = col_x[step.source]
            x2 = col_x[step.target]
            prog = self.anim_progress if is_current_anim else 1.0
            cur_x2 = x1 + (x2 - x1) * prog

            pen_style = Qt.PenStyle.DashLine if step.dashed else Qt.PenStyle.SolidLine
            painter.setPen(QPen(col, 2.5 if is_selected else 2.1, pen_style))
            painter.drawLine(QPointF(x1, y), QPointF(cur_x2, y))

            # Pointe de flèche
            going_right = x2 >= x1
            tip = QPointF(cur_x2, y)
            dx = -10.0 if going_right else 10.0
            arrow_poly = QPolygonF([tip, QPointF(cur_x2 + dx, y - 5.0), QPointF(cur_x2 + dx, y + 5.0)])
            painter.setBrush(QBrush(col))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(arrow_poly)

            # Orbe lumineux animé représentant le paquet réseau en transit !
            if is_current_anim and prog < 1.0:
                glow = QColor(col)
                glow.setAlpha(90)
                painter.setBrush(QBrush(glow))
                painter.drawEllipse(tip, 11.0, 11.0)
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(tip, 4.5, 4.5)

            # Étiquette principale au-dessus de la flèche
            mid_x = (x1 + x2) / 2.0
            span_w = max(210.0, abs(x2 - x1) + 90.0)
            lbl = f"[{step.index}] {step.label}"
            painter.setFont(f_msg)
            painter.setPen(col)
            lbl_rect = QRectF(mid_x - span_w / 2.0, y - 24.0, span_w, 18.0)
            painter.drawText(
                lbl_rect,
                Qt.AlignmentFlag.AlignCenter,
                fm_msg.elidedText(lbl, Qt.TextElideMode.ElideRight, int(span_w)),
            )

            # Sous-étiquette (nom de ressource, Location, ETag, octets...) au-dessous de la flèche
            if step.sublabel:
                painter.setFont(f_sub_msg)
                painter.setPen(text_muted)
                sub_rect = QRectF(mid_x - span_w / 2.0, y + 5.0, span_w, 16.0)
                sub_fm = QFontMetrics(f_sub_msg)
                painter.drawText(
                    sub_rect,
                    Qt.AlignmentFlag.AlignCenter,
                    sub_fm.elidedText(step.sublabel, Qt.TextElideMode.ElideRight, int(span_w)),
                )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position() / self.zoom_factor
            for rect, step in self._hit_zones:
                if rect.contains(pos):
                    self.selected_step_index = step.index - 1
                    self.update()
                    self.stepSelected.emit(step)
                    return
        super().mousePressEvent(event)


class SequenceDiagramWidget(QWidget):
    """Composant complet de visualisation, animation pas-à-pas et export PNG / SVG des diagrammes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.dark_mode = True
        self._current_trace: ExchangeTrace | None = None
        self._speed_multiplier = 1.0

        self._timer = QTimer(self)
        self._timer.setInterval(25)  # ~40 FPS fluide
        self._timer.timeout.connect(self._on_anim_tick)

        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Barre d'outils d'animation et d'export
        toolbar = QFrame()
        toolbar.setObjectName("CardFrame")
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(12, 8, 12, 8)
        tb_layout.setSpacing(8)

        self.btn_play = QPushButton("▶ Animer")
        self.btn_play.setObjectName("PrimaryButton")
        self.btn_play.clicked.connect(self.toggle_animation)

        self.btn_step_prev = QPushButton("⏮ Préc.")
        self.btn_step_prev.setToolTip("Étape précédente")
        self.btn_step_prev.clicked.connect(self.step_backward)

        self.btn_step_next = QPushButton("Suiv. ⏭")
        self.btn_step_next.setToolTip("Étape suivante")
        self.btn_step_next.clicked.connect(self.step_forward)

        self.btn_show_all = QPushButton("Tout")
        self.btn_show_all.setToolTip("Afficher l'intégralité du diagramme")
        self.btn_show_all.clicked.connect(self.show_full_diagram)

        self.combo_speed = QComboBox()
        self.combo_speed.addItems(["0.5x", "1x", "2x"])
        self.combo_speed.setCurrentIndex(1)
        self.combo_speed.setToolTip("Vitesse d'animation")
        self.combo_speed.currentIndexChanged.connect(self._on_speed_changed)

        self.chk_all_actors = QCheckBox("4 colonnes")
        self.chk_all_actors.setToolTip("Afficher en permanence Client, Cache, Proxy et Serveur Web")
        self.chk_all_actors.setChecked(True)
        self.chk_all_actors.toggled.connect(self._rebuild_model)

        self.btn_zoom_out = QPushButton("−")
        self.btn_zoom_out.setFixedWidth(30)
        self.btn_zoom_out.setToolTip("Zoom arrière")
        self.btn_zoom_out.clicked.connect(lambda: self.canvas.set_zoom(self.canvas.zoom_factor - 0.15))

        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_in.setFixedWidth(30)
        self.btn_zoom_in.setToolTip("Zoom avant")
        self.btn_zoom_in.clicked.connect(lambda: self.canvas.set_zoom(self.canvas.zoom_factor + 0.15))

        self.btn_export_svg = QPushButton("SVG")
        self.btn_export_svg.setToolTip("Exporter le diagramme vectoriel en SVG")
        self.btn_export_svg.clicked.connect(self.export_svg_dialog)

        self.btn_export_png = QPushButton("PNG")
        self.btn_export_png.setToolTip("Exporter le diagramme en image PNG haute résolution")
        self.btn_export_png.clicked.connect(self.export_png_dialog)

        tb_layout.addWidget(self.btn_play)
        tb_layout.addWidget(self.btn_step_prev)
        tb_layout.addWidget(self.btn_step_next)
        tb_layout.addWidget(self.btn_show_all)
        tb_layout.addWidget(self.combo_speed)
        tb_layout.addWidget(self.chk_all_actors)
        tb_layout.addStretch(1)
        tb_layout.addWidget(self.btn_zoom_out)
        tb_layout.addWidget(self.btn_zoom_in)
        tb_layout.addWidget(self.btn_export_svg)
        tb_layout.addWidget(self.btn_export_png)
        root.addWidget(toolbar)

        # Zone centrale : Canevas scrollable + Panneau de détails de l'étape sélectionnée
        splitter = QSplitter(Qt.Orientation.Vertical)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(False)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.canvas = SequenceCanvas()
        self.canvas.stepSelected.connect(self._on_step_selected)
        self.scroll.setWidget(self.canvas)

        detail_box = QFrame()
        detail_box.setObjectName("CardFrame")
        d_layout = QVBoxLayout(detail_box)
        d_layout.setContentsMargins(12, 8, 12, 8)
        d_layout.setSpacing(4)

        self.lbl_step_header = QLabel(
            "Cliquez sur une flèche du diagramme pour inspecter la trame HTTP / TCP réelle correspondante."
        )
        self.lbl_step_header.setObjectName("SectionSubtitle")
        self.txt_step_details = QTextEdit()
        self.txt_step_details.setReadOnly(True)
        self.txt_step_details.setMaximumHeight(150)
        self.txt_step_details.setPlaceholderText("Détails bruts de l'événement réseau sélectionné...")

        d_layout.addWidget(self.lbl_step_header)
        d_layout.addWidget(self.txt_step_details)

        splitter.addWidget(self.scroll)
        splitter.addWidget(detail_box)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

    def set_theme_mode(self, dark_mode: bool) -> None:
        self.dark_mode = dark_mode
        self.canvas.dark_mode = dark_mode
        self._rebuild_model()

    def set_trace(self, trace: ExchangeTrace | None, auto_animate: bool = False) -> None:
        self._timer.stop()
        self.btn_play.setText("▶ Animer")
        self._current_trace = trace
        self._rebuild_model()
        if auto_animate and trace is not None and trace.events:
            self.start_animation()

    def _rebuild_model(self) -> None:
        model = build_diagram_model(
            self._current_trace,
            show_all_participants=self.chk_all_actors.isChecked(),
            dark_mode=self.dark_mode,
        )
        self.canvas.set_model(model, reset_anim=True)

    def _on_speed_changed(self, idx: int) -> None:
        self._speed_multiplier = [0.5, 1.0, 2.0][idx] if 0 <= idx < 3 else 1.0

    def toggle_animation(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.canvas.is_animating = False
            self.btn_play.setText("▶ Reprendre")
            self.canvas.update()
        else:
            self.start_animation()

    def start_animation(self) -> None:
        if not self.canvas.model.steps:
            return
        if (
            not self.canvas.is_animating
            or self.canvas.anim_step_idx >= len(self.canvas.model.steps) - 1
            and self.canvas.anim_progress >= 1.0
        ):
            self.canvas.anim_step_idx = 0
            self.canvas.anim_progress = 0.0
        self.canvas.is_animating = True
        self.canvas.selected_step_index = self.canvas.anim_step_idx
        self._on_step_selected(self.canvas.model.steps[self.canvas.anim_step_idx])
        self.btn_play.setText("⏸ Pause")
        self._timer.start()

    def _on_anim_tick(self) -> None:
        steps = self.canvas.model.steps
        if not steps:
            self._timer.stop()
            return

        self.canvas.anim_progress += 0.045 * self._speed_multiplier
        if self.canvas.anim_progress >= 1.0:
            self.canvas.anim_progress = 1.0
            if self.canvas.anim_step_idx < len(steps) - 1:
                self.canvas.anim_step_idx += 1
                self.canvas.anim_progress = 0.0
                self.canvas.selected_step_index = self.canvas.anim_step_idx
                cur_step = steps[self.canvas.anim_step_idx]
                self._on_step_selected(cur_step)
                # Faire défiler automatiquement vers la flèche en cours
                y_px = int(
                    (self.canvas.FIRST_STEP_Y + self.canvas.anim_step_idx * self.canvas.ROW_HEIGHT)
                    * self.canvas.zoom_factor
                )
                self.scroll.ensureVisible(200, y_px, 50, 90)
            else:
                self._timer.stop()
                self.canvas.is_animating = False
                self.btn_play.setText("▶ Rejouer")
        self.canvas.update()

    def step_backward(self) -> None:
        self._timer.stop()
        self.canvas.is_animating = False
        self.btn_play.setText("▶ Animer")
        steps = self.canvas.model.steps
        if not steps:
            return
        new_idx = max(0, self.canvas.anim_step_idx - 1)
        self.canvas.anim_step_idx = new_idx
        self.canvas.anim_progress = 1.0
        self.canvas.selected_step_index = new_idx
        self._on_step_selected(steps[new_idx])
        self.canvas.update()

    def step_forward(self) -> None:
        self._timer.stop()
        self.canvas.is_animating = False
        self.btn_play.setText("▶ Animer")
        steps = self.canvas.model.steps
        if not steps:
            return
        new_idx = min(len(steps) - 1, self.canvas.anim_step_idx + 1)
        self.canvas.anim_step_idx = new_idx
        self.canvas.anim_progress = 1.0
        self.canvas.selected_step_index = new_idx
        self._on_step_selected(steps[new_idx])
        self.canvas.update()

    def show_full_diagram(self) -> None:
        self._timer.stop()
        self.canvas.is_animating = False
        self.btn_play.setText("▶ Animer")
        if self.canvas.model.steps:
            self.canvas.anim_step_idx = len(self.canvas.model.steps) - 1
            self.canvas.anim_progress = 1.0
        self.canvas.update()

    def _on_step_selected(self, step: DiagramStep | None) -> None:
        if step is None:
            self.lbl_step_header.setText("Aucune étape sélectionnée.")
            self.txt_step_details.clear()
            return
        self.lbl_step_header.setText(
            f"Étape [{step.index}] {step.source} ➔ {step.target}  |  {step.label}  (t = +{step.timestamp_ms:.1f} ms)"
        )
        content = step.details or step.sublabel or step.label
        self.txt_step_details.setPlainText(content)

    def export_svg_dialog(self) -> None:
        if self._current_trace is None:
            QMessageBox.information(self, "Export SVG", "Aucun échange réseau à exporter pour le moment.")
            return
        default_path = str(EXPORT_DIR / f"diagramme_{self._current_trace.trace_id}.svg")
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter le diagramme de séquence en SVG", default_path, "Fichier Vectoriel SVG (*.svg)"
        )
        if path:
            saved = save_diagram_svg(
                self._current_trace,
                path,
                show_all_participants=self.chk_all_actors.isChecked(),
                dark_mode=self.dark_mode,
            )
            QMessageBox.information(self, "Export SVG réussi", f"Diagramme vectoriel enregistré :\n{saved}")

    def export_png_dialog(self) -> None:
        if self._current_trace is None:
            QMessageBox.information(self, "Export PNG", "Aucun échange réseau à exporter pour le moment.")
            return
        default_path = str(EXPORT_DIR / f"diagramme_{self._current_trace.trace_id}.png")
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter le diagramme de séquence en PNG", default_path, "Image PNG Haute Résolution (*.png)"
        )
        if path:
            saved = self.canvas.render_to_png(path)
            QMessageBox.information(self, "Export PNG réussi", f"Image PNG enregistrée :\n{saved}")
