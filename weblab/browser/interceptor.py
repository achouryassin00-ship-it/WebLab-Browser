"""Intercepteur réseau et gestionnaire de profil Chromium (QtWebEngine) pour WebLab Browser."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QNetworkProxy
from PySide6.QtWebEngineCore import (
    QWebEngineProfile,
    QWebEngineUrlRequestInfo,
    QWebEngineUrlRequestInterceptor,
)

from weblab.config import CHROMIUM_PROFILE_DIR, DEFAULT_USER_AGENT
from weblab.logs.logger import NetworkLogger


_RESOURCE_TYPE_NAMES: dict[QWebEngineUrlRequestInfo.ResourceType, str] = {
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame: "Document HTML",
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeSubFrame: "Sous-cadre (iframe)",
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeStylesheet: "Feuille CSS",
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeScript: "Script JS",
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeImage: "Image",
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeFontResource: "Police Web",
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeXhr: "XHR / Fetch",
    QWebEngineUrlRequestInfo.ResourceType.ResourceTypeFavicon: "Favicon",
}


class ChromiumRequestInterceptor(QWebEngineUrlRequestInterceptor):
    """Capture en temps réel toutes les requêtes émises par le moteur Chromium (navigation réelle)."""

    requestCaptured = Signal(dict)

    def __init__(self, logger: NetworkLogger | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.logger = logger
        self.captured_requests: list[dict[str, Any]] = []

    def interceptRequest(self, info: QWebEngineUrlRequestInfo) -> None:  # noqa: N802
        url_str = info.requestUrl().toString()
        if url_str.startswith("data:") or url_str.startswith("devtools:"):
            return

        method = bytes(info.requestMethod()).decode("ascii", errors="replace")
        res_type = _RESOURCE_TYPE_NAMES.get(info.resourceType(), "Ressource Web")
        first_party = info.firstPartyUrl().toString()

        # Ajouter un en-tête d'identification pédagogique discret
        info.setHttpHeader(b"X-Client-Engine", b"WebLab-Chromium")

        entry = {
            "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
            "method": method,
            "url": url_str,
            "resource_type": res_type,
            "initiator": first_party,
        }
        self.captured_requests.append(entry)
        if len(self.captured_requests) > 500:
            self.captured_requests = self.captured_requests[-500:]

        self.requestCaptured.emit(entry)
        if self.logger is not None:
            self.logger.log_event(
                component="Chromium",
                method=method,
                url=url_str,
                http_version="HTTP/1.1+",
                status_code=200,
                referer=first_party or "-",
                user_agent=DEFAULT_USER_AGENT,
                details=f"Navigation Chromium ({res_type})",
            )


class BrowserProfileController(QObject):
    """Gère le profil persistant Chromium, son cache interne (distinct du cache HTTP WebLab) et le routage Proxy."""

    chromiumCookieAdded = Signal(dict)

    def __init__(self, logger: NetworkLogger | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.logger = logger
        self.profile = QWebEngineProfile("WebLabProfile", self)
        self.profile.setPersistentStoragePath(str(CHROMIUM_PROFILE_DIR))
        self.profile.setCachePath(str(CHROMIUM_PROFILE_DIR / "http_cache"))
        self.profile.setHttpUserAgent(DEFAULT_USER_AGENT)
        self.profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
        )

        self.interceptor = ChromiumRequestInterceptor(logger=logger, parent=self)
        self.profile.setUrlRequestInterceptor(self.interceptor)

        self.chromium_cookies_count = 0
        cookie_store = self.profile.cookieStore()
        cookie_store.cookieAdded.connect(self._on_cookie_added)
        cookie_store.loadAllCookies()

    def _on_cookie_added(self, qcookie) -> None:
        self.chromium_cookies_count += 1
        data = {
            "name": bytes(qcookie.name()).decode("utf-8", errors="replace"),
            "value": bytes(qcookie.value()).decode("utf-8", errors="replace"),
            "domain": qcookie.domain(),
            "path": qcookie.path(),
            "secure": qcookie.isSecure(),
            "http_only": qcookie.isHttpOnly(),
        }
        self.chromiumCookieAdded.emit(data)

    def clear_chromium_cache(self) -> None:
        """Vide spécifiquement le cache HTTP interne de Chromium (sans toucher au Cache HTTP Pédagogique WebLab)."""
        self.profile.clearHttpCache()

    def apply_local_proxy_to_chromium(
        self,
        enabled: bool,
        host: str = "127.0.0.1",
        port: int = 18888,
        username: str = "",
        password: str = "",
    ) -> None:
        """Route (ou désactive le routage de) la navigation Chromium à travers le Forward Proxy local WebLab."""
        if enabled:
            proxy = QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy, host, port, username, password)
            QNetworkProxy.setApplicationProxy(proxy)
        else:
            QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
