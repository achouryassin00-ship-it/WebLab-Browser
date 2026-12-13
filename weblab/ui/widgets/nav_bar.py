"""Barre de navigation supérieure moderne (Précédent, Suivant, Actualiser, Accueil, Barre d'adresse, Favoris, Analyse HTTP)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from weblab.ui.icons import make_icon


class BrowserNavBar(QFrame):
    """Barre de navigation du navigateur inspirée de Chrome, Brave et Arc."""

    backClicked = Signal()
    forwardClicked = Signal()
    reloadClicked = Signal()
    homeClicked = Signal()
    newTabClicked = Signal()
    urlSubmitted = Signal(str)
    bookmarkToggled = Signal()
    historyRequested = Signal()
    analyzePageRequested = Signal()
    inspectorToggled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopNavBar")
        self._dark_mode = True
        self._is_bookmarked = False
        self._build_ui()
        self.refresh_icons(True)

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        self.btn_back = QPushButton()
        self.btn_back.setObjectName("NavIconButton")
        self.btn_back.setToolTip("Page précédente (Alt+Gauche)")
        self.btn_back.clicked.connect(self.backClicked.emit)

        self.btn_forward = QPushButton()
        self.btn_forward.setObjectName("NavIconButton")
        self.btn_forward.setToolTip("Page suivante (Alt+Droite)")
        self.btn_forward.clicked.connect(self.forwardClicked.emit)

        self.btn_reload = QPushButton()
        self.btn_reload.setObjectName("NavIconButton")
        self.btn_reload.setToolTip("Actualiser la page (F5)")
        self.btn_reload.clicked.connect(self.reloadClicked.emit)

        self.btn_home = QPushButton()
        self.btn_home.setObjectName("NavIconButton")
        self.btn_home.setToolTip("Accueil pédagogique local")
        self.btn_home.clicked.connect(self.homeClicked.emit)

        for b in (self.btn_back, self.btn_forward, self.btn_reload, self.btn_home):
            b.setIconSize(QSize(18, 18))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            layout.addWidget(b)

        # Badge de sécurité protocole (HTTPS / Local / HTTP)
        self.lbl_security = QLabel("Local")
        self.lbl_security.setObjectName("PillBadgeOk")
        self.lbl_security.setToolTip("État de sécurité de la connexion courante")
        layout.addWidget(self.lbl_security)

        # Barre d'adresse intelligente (Omnibox)
        self.address_bar = QLineEdit()
        self.address_bar.setObjectName("AddressBar")
        self.address_bar.setPlaceholderText(
            "Saisissez une URL (https://..., http://127.0.0.1:18080/exercice/social.html) ou une recherche Web..."
        )
        self.address_bar.returnPressed.connect(self._on_return_pressed)
        layout.addWidget(self.address_bar, 1)

        # Bouton Favori (Étoile)
        self.btn_bookmark = QPushButton()
        self.btn_bookmark.setObjectName("NavIconButton")
        self.btn_bookmark.setToolTip("Ajouter ou retirer des favoris")
        self.btn_bookmark.setIconSize(QSize(18, 18))
        self.btn_bookmark.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_bookmark.clicked.connect(self.bookmarkToggled.emit)
        layout.addWidget(self.btn_bookmark)

        # Bouton Historique & Favoris
        self.btn_history = QPushButton()
        self.btn_history.setObjectName("NavIconButton")
        self.btn_history.setToolTip("Consulter l'historique et les favoris")
        self.btn_history.setIconSize(QSize(18, 18))
        self.btn_history.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_history.clicked.connect(self.historyRequested.emit)
        layout.addWidget(self.btn_history)

        # Bouton Nouvel Onglet
        self.btn_new_tab = QPushButton()
        self.btn_new_tab.setObjectName("NavIconButton")
        self.btn_new_tab.setToolTip("Ouvrir un nouvel onglet (Ctrl+T)")
        self.btn_new_tab.setIconSize(QSize(18, 18))
        self.btn_new_tab.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new_tab.clicked.connect(self.newTabClicked.emit)
        layout.addWidget(self.btn_new_tab)

        # Bouton Analyse HTTP + Diagramme de la page active
        self.btn_analyze = QPushButton("Analyser HTTP + Diagramme")
        self.btn_analyze.setObjectName("PrimaryButton")
        self.btn_analyze.setToolTip(
            "Capture la page courante et ses ressources avec le moteur HTTP bas niveau et génère son diagramme de séquence"
        )
        self.btn_analyze.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_analyze.clicked.connect(self.analyzePageRequested.emit)
        layout.addWidget(self.btn_analyze)

        # Bouton Tiroir d'Inspection Réseau intégré
        self.btn_inspector = QPushButton("Inspecteur")
        self.btn_inspector.setToolTip("Afficher / Masquer le panneau d'inspection réseau intégré")
        self.btn_inspector.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_inspector.clicked.connect(self.inspectorToggled.emit)
        layout.addWidget(self.btn_inspector)

    def _on_return_pressed(self) -> None:
        self.urlSubmitted.emit(self.address_bar.text().strip())

    def set_url_display(self, url: str, bookmarked: bool = False) -> None:
        if not self.address_bar.hasFocus():
            self.address_bar.setText(url)
        self._is_bookmarked = bookmarked

        low = url.lower()
        if low.startswith("https://"):
            self.lbl_security.setText("🔒 HTTPS")
            self.lbl_security.setObjectName("PillBadgeOk")
        elif "127.0.0.1" in low or "localhost" in low:
            self.lbl_security.setText("⚡ Local Démo")
            self.lbl_security.setObjectName("PillBadgeOk")
        elif low.startswith("http://"):
            self.lbl_security.setText("HTTP Clair")
            self.lbl_security.setObjectName("PillBadgeWarn")
        else:
            self.lbl_security.setText("WebLab")
            self.lbl_security.setObjectName("PillBadgeOff")

        self.lbl_security.style().unpolish(self.lbl_security)
        self.lbl_security.style().polish(self.lbl_security)
        self._update_star_icon()

    def _update_star_icon(self) -> None:
        fg = "#F59E0B" if self._is_bookmarked else ("#CBD5E1" if self._dark_mode else "#334155")
        self.btn_bookmark.setIcon(make_icon("star", fg, 18, filled=self._is_bookmarked))

    def refresh_icons(self, dark_mode: bool) -> None:
        self._dark_mode = dark_mode
        fg = "#CBD5E1" if dark_mode else "#334155"
        self.btn_back.setIcon(make_icon("back", fg, 18))
        self.btn_forward.setIcon(make_icon("forward", fg, 18))
        self.btn_reload.setIcon(make_icon("refresh", fg, 18))
        self.btn_home.setIcon(make_icon("home", fg, 18))
        self.btn_history.setIcon(make_icon("history", fg, 18))
        self.btn_new_tab.setIcon(make_icon("plus", fg, 18))
        self.btn_inspector.setIcon(make_icon("inspector", fg, 16))
        self._update_star_icon()
