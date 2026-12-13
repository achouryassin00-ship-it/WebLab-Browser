"""Configuration globale et constantes de WebLab Browser."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "WebLab Browser"
APP_VERSION = "1.0.0"
APP_SUBTITLE = "Navigateur Web & Laboratoire Réseau HTTP / TCP / Cache / Proxy"
DEFAULT_USER_AGENT = (
    "WebLabBrowser/1.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
APACHE_DIR = PROJECT_ROOT / "apache"
DOCS_DIR = PROJECT_ROOT / "docs"

DATA_DIR = Path(os.environ.get("WEBLAB_DATA_DIR", str(PROJECT_ROOT / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "weblab_browser.sqlite3"
CHROMIUM_PROFILE_DIR = DATA_DIR / "chromium_profile"
DEMO_STORAGE_DIR = DATA_DIR / "demo_uploads"
EXPORT_DIR = DATA_DIR / "exports"

for _folder in (CHROMIUM_PROFILE_DIR, DEMO_STORAGE_DIR, EXPORT_DIR):
    _folder.mkdir(parents=True, exist_ok=True)

# Serveurs locaux (écoutent strictement sur 127.0.0.1 pour la sécurité)
LOCAL_HOST = "127.0.0.1"
DEFAULT_DEMO_PORT = 18080
DEFAULT_PROXY_PORT = 18888

# Identifiants fictifs de démonstration (conformes au cours du Prof. Mohamed Hadj Kacem)
DEMO_SERVER_AUTH_REALM = "isims"
DEMO_SERVER_AUTH_USER = "mohamed"
DEMO_SERVER_AUTH_PASS = "hkm4c"

DEMO_PROXY_AUTH_REALM = "private"
DEMO_PROXY_AUTH_USER = "isims2026"
DEMO_PROXY_AUTH_PASS = "weblab"

# Sécurité : les méthodes modifiant les ressources ne sont autorisées par défaut que sur l'hôte local
SENSITIVE_HTTP_METHODS = {"PUT", "DELETE", "CONNECT", "TRACE"}
LOCAL_SAFE_HOSTS = {"127.0.0.1", "localhost", "::1", "www.isims.local"}
