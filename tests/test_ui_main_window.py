"""Tests graphiques PySide6 (pytest-qt) de la fenêtre principale WebLabMainWindow."""

from __future__ import annotations

from pathlib import Path

from weblab.ui.main_window import WebLabMainWindow
from weblab.ui.widgets.sidebar import SIDEBAR_SECTIONS


def test_main_window_startup_navigation_themes_and_layout(qtbot, tmp_path: Path) -> None:
    win = WebLabMainWindow(db_path=tmp_path / "ui_test.sqlite3")
    qtbot.addWidget(win)
    win.show()

    assert win.demo_server.is_running
    assert win.width() >= 1080
    assert win.height() >= 680

    # Parcourir les 10 sections de la barre latérale et vérifier l'absence d'erreur et de chevauchement
    for section_key, _icon, _label in SIDEBAR_SECTIONS:
        win.sidebar.select_section(section_key)
        current_view = win.stack.currentWidget()
        assert current_view is not None
        assert current_view.width() > 400
        assert current_view.height() > 400

    # Basculer Thème Sombre -> Clair -> Sombre
    assert win.dark_mode is True
    win.toggle_theme()
    assert win.dark_mode is False
    win.toggle_theme()
    assert win.dark_mode is True

    # Tester la réduction/extension de la barre latérale
    win.sidebar.toggle_collapsed()
    win.sidebar.toggle_collapsed()

    win.shutdown_services()
