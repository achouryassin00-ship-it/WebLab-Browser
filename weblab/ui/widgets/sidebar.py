"""Barre latérale moderne style Arc Browser avec animation fluide de réduction/extension."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from weblab.ui.icons import load_brand_logo_pixmap, make_icon


SIDEBAR_SECTIONS: list[tuple[str, str, str]] = [
    ("browser", "globe", "Navigateur Web"),
    ("http_lab", "lab", "Laboratoire HTTP"),
    ("scenarios", "scenarios", "Démos && Cours"),
    ("diagrams", "diagram", "Diagrammes Réseau"),
    ("cache", "cache", "Cache HTTP"),
    ("proxy", "proxy", "Serveur Proxy"),
    ("cookies_auth", "cookie", "Cookies && Auth"),
    ("dns_tcp", "dns", "DNS, TCP && Statuts"),
    ("dashboard", "dashboard", "Tableau de bord"),
    ("logs_apache", "logs", "Logs && Apache 2.4"),
]


class ModernSidebar(QFrame):
    """Barre latérale moderne rétractable avec animation fluide et indicateurs temps réel."""

    sectionSelected = Signal(str)
    themeToggleRequested = Signal()

    EXPANDED_WIDTH = 228
    COLLAPSED_WIDTH = 64

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SidebarFrame")
        self._expanded = True
        self._dark_mode = True
        self._active_key = "browser"
        self._buttons: dict[str, QPushButton] = {}

        self.setMinimumWidth(self.EXPANDED_WIDTH)
        self.setMaximumWidth(self.EXPANDED_WIDTH)

        self._anim_min = QPropertyAnimation(self, b"minimumWidth", self)
        self._anim_max = QPropertyAnimation(self, b"maximumWidth", self)
        for anim in (self._anim_min, self._anim_max):
            anim.setDuration(190)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._build_ui()
        self.refresh_icons(dark_mode=True)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(5)

        # En-tête de marque avec Logo original WebLab
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(4, 2, 2, 10)
        brand_row.setSpacing(10)

        self.lbl_logo = QLabel()
        self.lbl_logo.setPixmap(load_brand_logo_pixmap(32))
        self.lbl_logo.setFixedSize(34, 34)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(0)
        self.lbl_brand = QLabel("WebLab")
        self.lbl_brand.setStyleSheet("font-size: 16px; font-weight: 800; letter-spacing: 0.3px;")
        self.lbl_sub = QLabel("Navigateur & Réseau")
        self.lbl_sub.setObjectName("SectionSubtitle")
        self.lbl_sub.setStyleSheet("font-size: 11px;")
        title_col.addWidget(self.lbl_brand)
        title_col.addWidget(self.lbl_sub)

        self.btn_collapse = QPushButton()
        self.btn_collapse.setObjectName("NavIconButton")
        self.btn_collapse.setToolTip("Réduire / Étendre la barre latérale")
        self.btn_collapse.setFixedSize(30, 30)
        self.btn_collapse.clicked.connect(self.toggle_collapsed)

        brand_row.addWidget(self.lbl_logo)
        brand_row.addLayout(title_col, 1)
        brand_row.addWidget(self.btn_collapse)
        layout.addLayout(brand_row)

        # Boutons de navigation
        for key, _icon_name, label in SIDEBAR_SECTIONS:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("SidebarItem")
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(label)
            btn.setProperty("active", "true" if key == self._active_key else "false")
            btn.clicked.connect(lambda _checked=False, k=key: self.select_section(k))
            self._buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch(1)

        # Indicateurs d'état en direct (Serveur Démo & Forward Proxy)
        self.status_card = QFrame()
        self.status_card.setObjectName("CardFrame")
        st_layout = QVBoxLayout(self.status_card)
        st_layout.setContentsMargins(10, 8, 10, 8)
        st_layout.setSpacing(5)

        self.lbl_demo_status = QLabel("● Démo : 127.0.0.1:18080")
        self.lbl_demo_status.setObjectName("PillBadgeOk")
        self.lbl_proxy_status = QLabel("○ Proxy : Désactivé")
        self.lbl_proxy_status.setObjectName("PillBadgeOff")

        st_layout.addWidget(self.lbl_demo_status)
        st_layout.addWidget(self.lbl_proxy_status)
        layout.addWidget(self.status_card)

        # Bouton de bascule Thème Sombre / Clair
        self.btn_theme = QPushButton("  Thème Clair / Sombre")
        self.btn_theme.setObjectName("SidebarItem")
        self.btn_theme.setIconSize(QSize(18, 18))
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme.setToolTip("Basculer entre le thème sombre et le thème clair")
        self.btn_theme.clicked.connect(self.themeToggleRequested.emit)
        layout.addWidget(self.btn_theme)

    def select_section(self, key: str) -> None:
        if key not in self._buttons:
            return
        self._active_key = key
        for k, btn in self._buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.refresh_icons(self._dark_mode)
        self.sectionSelected.emit(key)

    def toggle_collapsed(self) -> None:
        self._expanded = not self._expanded
        target_w = self.EXPANDED_WIDTH if self._expanded else self.COLLAPSED_WIDTH

        self.lbl_brand.setVisible(self._expanded)
        self.lbl_sub.setVisible(self._expanded)
        self.lbl_logo.setVisible(self._expanded)
        self.status_card.setVisible(self._expanded)

        for key, _icon_name, label in SIDEBAR_SECTIONS:
            btn = self._buttons[key]
            btn.setText(f"  {label}" if self._expanded else "")

        self.btn_theme.setText("  Thème Clair / Sombre" if self._expanded else "")

        for anim in (self._anim_min, self._anim_max):
            anim.stop()
            anim.setStartValue(self.width())
            anim.setEndValue(target_w)
            anim.start()

    def refresh_icons(self, dark_mode: bool) -> None:
        self._dark_mode = dark_mode
        normal_col = "#CBD5E1" if dark_mode else "#334155"
        active_col = "#38BDF8" if dark_mode else "#1D4ED8"

        self.btn_collapse.setIcon(make_icon("sidebar", normal_col, 18))
        self.btn_theme.setIcon(make_icon("theme", normal_col, 18))
        for key, icon_name, _label in SIDEBAR_SECTIONS:
            col = active_col if key == self._active_key else normal_col
            self._buttons[key].setIcon(make_icon(icon_name, col, 18))

    def update_service_badges(self, demo_port: int, proxy_running: bool, proxy_port: int, proxy_auth: bool) -> None:
        self.lbl_demo_status.setText(f"● Démo : 127.0.0.1:{demo_port}")
        if proxy_running:
            auth_tag = " (Auth 407)" if proxy_auth else ""
            self.lbl_proxy_status.setText(f"● Proxy : :{proxy_port}{auth_tag}")
            self.lbl_proxy_status.setObjectName("PillBadgeWarn" if proxy_auth else "PillBadgeOk")
        else:
            self.lbl_proxy_status.setText("○ Proxy : Désactivé")
            self.lbl_proxy_status.setObjectName("PillBadgeOff")
        self.lbl_proxy_status.style().unpolish(self.lbl_proxy_status)
        self.lbl_proxy_status.style().polish(self.lbl_proxy_status)
