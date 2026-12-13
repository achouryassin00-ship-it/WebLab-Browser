"""Onglet de navigation Web réelle basé sur QtWebEngineView (Chromium)."""

from __future__ import annotations

from urllib.parse import quote_plus

from PySide6.QtCore import QUrl, Signal
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QProgressBar, QVBoxLayout, QWidget

from weblab.browser.interceptor import BrowserProfileController


class WebLabEnginePage(QWebEnginePage):
    """Page Chromium personnalisée gérant l'ouverture de liens target=_blank dans un nouvel onglet."""

    newTabRequested = Signal(QUrl)

    def __init__(self, profile, parent=None) -> None:
        super().__init__(profile, parent)
        self._popup_page: QWebEnginePage | None = None

    def createWindow(self, _type) -> QWebEnginePage:  # noqa: N802
        popup = QWebEnginePage(self.profile(), self)
        popup.urlChanged.connect(self._forward_popup_url)
        self._popup_page = popup
        return popup

    def _forward_popup_url(self, qurl: QUrl) -> None:
        if qurl.isValid() and not qurl.isEmpty():
            self.newTabRequested.emit(qurl)
        if self._popup_page is not None:
            self._popup_page.deleteLater()
            self._popup_page = None


class BrowserTabWidget(QWidget):
    """Composant d'onglet individuel intégrant QWebEngineView et une barre de progression fine."""

    urlChangedSignal = Signal(str)
    titleChangedSignal = Signal(str)
    loadFinishedSignal = Signal(bool, str, str)  # ok, title, url
    newTabUrlRequested = Signal(str)

    def __init__(
        self,
        profile_ctrl: BrowserProfileController,
        initial_url: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.profile_ctrl = profile_ctrl

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(3)
        self.progress.setRange(0, 100)
        self.progress.hide()

        self.webview = QWebEngineView(self)
        self.page = WebLabEnginePage(profile_ctrl.profile, self.webview)
        self.webview.setPage(self.page)

        # Activer les fonctionnalités modernes HTML5 / CSS3 / JS / WebGL
        settings = self.webview.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ErrorPageEnabled, True)

        layout.addWidget(self.progress)
        layout.addWidget(self.webview, 1)

        # Connexion des signaux
        self.webview.urlChanged.connect(lambda qurl: self.urlChangedSignal.emit(qurl.toString()))
        self.webview.titleChanged.connect(self.titleChangedSignal.emit)
        self.webview.loadStarted.connect(self._on_load_started)
        self.webview.loadProgress.connect(self._on_load_progress)
        self.webview.loadFinished.connect(self._on_load_finished)
        self.page.newTabRequested.connect(lambda qurl: self.newTabUrlRequested.emit(qurl.toString()))

        if initial_url:
            self.navigate(initial_url)

    @staticmethod
    def normalize_input_to_url(raw_text: str, home_url: str) -> str:
        text = raw_text.strip()
        if not text:
            return home_url
        if text.startswith(("http://", "https://", "file://", "about:")):
            return text
        if text.startswith(("localhost", "127.0.0.1", "[::1]")):
            return "http://" + text
        # S'il contient un point et pas d'espace, traiter comme un nom de domaine Web réel
        if "." in text and " " not in text:
            return "https://" + text
        # Sinon lancer une véritable recherche Web
        return f"https://duckduckgo.com/?q={quote_plus(text)}"

    def navigate(self, url_or_query: str, home_url: str = "http://127.0.0.1:18080/") -> None:
        final_url = self.normalize_input_to_url(url_or_query, home_url)
        self.webview.setUrl(QUrl(final_url))

    def current_url(self) -> str:
        return self.webview.url().toString()

    def current_title(self) -> str:
        return self.webview.title() or self.current_url() or "Nouvel onglet"

    def _on_load_started(self) -> None:
        self.progress.setValue(10)
        self.progress.show()

    def _on_load_progress(self, val: int) -> None:
        self.progress.setValue(val)

    def _on_load_finished(self, ok: bool) -> None:
        self.progress.hide()
        self.loadFinishedSignal.emit(ok, self.current_title(), self.current_url())
