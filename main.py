"""Point d'entrée officiel de l'application WebLab Browser."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from weblab.config import APP_NAME, APP_VERSION
from weblab.ui.icons import load_brand_icon
from weblab.ui.main_window import WebLabMainWindow


def main() -> int:
    # Assurer un rendu net sur les écrans haute densité (HiDPI)
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(load_brand_icon())

    window = WebLabMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
