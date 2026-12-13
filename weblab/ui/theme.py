"""Système de design premium (Thème Sombre 'Obsidian Arc' et Thème Clair 'Daylight Frost') pour PySide6."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    name: str
    is_dark: bool
    bg_app: str
    bg_sidebar: str
    bg_surface: str
    bg_card: str
    bg_input: str
    bg_hover: str
    border: str
    border_focus: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    success: str
    warning: str
    danger: str
    info: str


DARK_PALETTE = ThemePalette(
    name="Sombre (Obsidian Arc)",
    is_dark=True,
    bg_app="#0B1120",
    bg_sidebar="#0F172A",
    bg_surface="#111827",
    bg_card="#152036",
    bg_input="#0D1526",
    bg_hover="#1E293B",
    border="#26334D",
    border_focus="#38BDF8",
    text_primary="#F8FAFC",
    text_secondary="#CBD5E1",
    text_muted="#94A3B8",
    accent="#2563EB",
    accent_hover="#1D4ED8",
    accent_soft="#1E3A8A",
    success="#10B981",
    warning="#F59E0B",
    danger="#EF4444",
    info="#38BDF8",
)


LIGHT_PALETTE = ThemePalette(
    name="Clair (Daylight Frost)",
    is_dark=False,
    bg_app="#F1F5F9",
    bg_sidebar="#E2E8F0",
    bg_surface="#F8FAFC",
    bg_card="#FFFFFF",
    bg_input="#FFFFFF",
    bg_hover="#E2E8F0",
    border="#CBD5E1",
    border_focus="#2563EB",
    text_primary="#0F172A",
    text_secondary="#334155",
    text_muted="#64748B",
    accent="#2563EB",
    accent_hover="#1D4ED8",
    accent_soft="#DBEAFE",
    success="#059669",
    warning="#D97706",
    danger="#DC2626",
    info="#0284C7",
)


def build_stylesheet(p: ThemePalette) -> str:
    """Génère une feuille de style QSS moderne, cohérente et sans débordement."""
    sel_text = "#FFFFFF" if not p.is_dark else "#F8FAFC"
    nav_active_bg = "#1E3A8A" if p.is_dark else "#DBEAFE"
    nav_active_fg = "#38BDF8" if p.is_dark else "#1D4ED8"

    return f"""
    QMainWindow, QWidget {{
        background-color: {p.bg_app};
        color: {p.text_primary};
        font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
        font-size: 13px;
    }}

    QFrame#SidebarFrame {{
        background-color: {p.bg_sidebar};
        border-right: 1px solid {p.border};
    }}

    QFrame#TopNavBar {{
        background-color: {p.bg_card};
        border-bottom: 1px solid {p.border};
    }}

    QFrame#CardFrame {{
        background-color: {p.bg_card};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}

    QFrame#StatCard {{
        background-color: {p.bg_card};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}

    QLabel {{
        background: transparent;
        color: {p.text_primary};
    }}

    QLabel#PageTitle {{
        font-size: 19px;
        font-weight: 700;
        color: {p.text_primary};
    }}

    QLabel#SectionTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {p.text_primary};
    }}

    QLabel#SectionSubtitle {{
        font-size: 12px;
        color: {p.text_muted};
    }}

    QLabel#StatValue {{
        font-size: 22px;
        font-weight: 800;
        color: {p.info};
    }}

    QLabel#StatLabel {{
        font-size: 11.5px;
        font-weight: 600;
        color: {p.text_muted};
    }}

    QLabel#PillBadgeOk {{
        background-color: rgba(16, 185, 129, 0.16);
        color: {p.success};
        border: 1px solid rgba(16, 185, 129, 0.4);
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11.5px;
        font-weight: 700;
    }}

    QLabel#PillBadgeWarn {{
        background-color: rgba(245, 158, 11, 0.16);
        color: {p.warning};
        border: 1px solid rgba(245, 158, 11, 0.4);
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11.5px;
        font-weight: 700;
    }}

    QLabel#PillBadgeOff {{
        background-color: {p.bg_hover};
        color: {p.text_muted};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11.5px;
        font-weight: 600;
    }}

    /* Boutons de la barre latérale */
    QPushButton#SidebarItem {{
        background-color: transparent;
        color: {p.text_secondary};
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 8px 12px;
        text-align: left;
        font-weight: 600;
        font-size: 12.8px;
    }}
    QPushButton#SidebarItem:hover {{
        background-color: {p.bg_hover};
        color: {p.text_primary};
    }}
    QPushButton#SidebarItem[active="true"] {{
        background-color: {nav_active_bg};
        color: {nav_active_fg};
        border: 1px solid {p.border_focus};
        font-weight: 700;
    }}

    /* Boutons standards & primaires */
    QPushButton {{
        background-color: {p.bg_hover};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 6px 13px;
        font-weight: 600;
        min-height: 20px;
    }}
    QPushButton:hover {{
        border-color: {p.border_focus};
        background-color: {p.bg_card};
    }}
    QPushButton:disabled {{
        color: {p.text_muted};
        opacity: 0.55;
    }}

    QPushButton#PrimaryButton {{
        background-color: {p.accent};
        color: #FFFFFF;
        border: 1px solid {p.accent};
        font-weight: 700;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {p.accent_hover};
        border-color: {p.accent_hover};
    }}

    QPushButton#DangerButton {{
        background-color: rgba(239, 68, 68, 0.14);
        color: {p.danger};
        border: 1px solid rgba(239, 68, 68, 0.45);
        font-weight: 700;
    }}
    QPushButton#DangerButton:hover {{
        background-color: {p.danger};
        color: #FFFFFF;
    }}

    QPushButton#NavIconButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 5px;
        min-width: 28px;
        min-height: 28px;
    }}
    QPushButton#NavIconButton:hover {{
        background-color: {p.bg_hover};
        border-color: {p.border};
    }}

    /* Champs de saisie */
    QLineEdit, QComboBox, QSpinBox {{
        background-color: {p.bg_input};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 6px 10px;
        min-height: 20px;
        selection-background-color: {p.accent};
        selection-color: {sel_text};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1.5px solid {p.border_focus};
    }}

    QLineEdit#AddressBar {{
        background-color: {p.bg_input};
        border: 1.5px solid {p.border};
        border-radius: 16px;
        padding: 6px 16px;
        font-size: 13.5px;
    }}
    QLineEdit#AddressBar:focus {{
        border: 1.5px solid {p.border_focus};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.bg_card};
        color: {p.text_primary};
        border: 1px solid {p.border};
        selection-background-color: {p.accent};
        selection-color: #FFFFFF;
    }}

    QTextEdit, QPlainTextEdit {{
        background-color: {p.bg_input};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 8px;
        font-family: Consolas, "Cascadia Mono", "Courier New", monospace;
        font-size: 12.2px;
    }}

    /* Tableaux de données */
    QTableWidget {{
        background-color: {p.bg_input};
        alternate-background-color: {p.bg_card};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 8px;
        gridline-color: {p.border};
        selection-background-color: {p.accent};
        selection-color: #FFFFFF;
    }}
    QHeaderView::section {{
        background-color: {p.bg_sidebar};
        color: {p.text_secondary};
        border: none;
        border-bottom: 1px solid {p.border};
        border-right: 1px solid {p.border};
        padding: 7px 10px;
        font-weight: 700;
        font-size: 12px;
    }}

    /* Onglets (Navigateur & Sous-vues) */
    QTabWidget::pane {{
        border: 1px solid {p.border};
        border-radius: 8px;
        background-color: {p.bg_card};
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: {p.bg_sidebar};
        color: {p.text_muted};
        border: 1px solid {p.border};
        border-bottom: none;
        border-top-left-radius: 9px;
        border-top-right-radius: 9px;
        padding: 7px 14px;
        margin-right: 3px;
        font-weight: 600;
    }}
    QTabWidget#BrowserTabs QTabBar::tab {{
        max-width: 220px;
    }}
    QTabBar::tab:selected {{
        background-color: {p.bg_card};
        color: {p.text_primary};
        border-color: {p.border_focus};
        font-weight: 700;
    }}
    QTabBar::tab:hover:!selected {{
        background-color: {p.bg_hover};
        color: {p.text_primary};
    }}

    /* Splitter & Barres de défilement */
    QSplitter::handle {{
        background-color: {p.border};
    }}
    QSplitter::handle:horizontal {{
        width: 3px;
    }}
    QSplitter::handle:vertical {{
        height: 3px;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border};
        min-height: 28px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p.text_muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {p.border};
        min-width: 28px;
        border-radius: 4px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QCheckBox {{
        spacing: 7px;
        color: {p.text_primary};
        background: transparent;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1.5px solid {p.border};
        background-color: {p.bg_input};
    }}
    QCheckBox::indicator:checked {{
        background-color: {p.accent};
        border-color: {p.accent};
    }}
    """
