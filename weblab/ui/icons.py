"""Générateur d'icônes vectorielles SVG haute netteté (HiDPI) et du logo original WebLab Browser."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from weblab.config import ASSETS_DIR


_ICON_PATHS: dict[str, str] = {
    "back": '<path d="M15 18l-6-6 6-6"/>',
    "forward": '<path d="M9 18l6-6-6-6"/>',
    "refresh": '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/>',
    "home": '<path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/>',
    "plus": '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
    "star": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><line x1="3" y1="12" x2="21" y2="12"/><path d="M12 3a14.5 14.5 0 0 0 0 18 14.5 14.5 0 0 0 0-18"/>',
    "lab": '<path d="M9 3h6"/><path d="M10 3v5.4L4.8 18.2A2 2 0 0 0 6.5 21h11a2 2 0 0 0 1.7-2.8L14 8.4V3"/><line x1="7.5" y1="15" x2="16.5" y2="15"/>',
    "scenarios": '<polygon points="5 3 19 12 5 21 5 3"/>',
    "diagram": '<circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><line x1="7.5" y1="6" x2="16.5" y2="6"/><line x1="6" y1="8.2" x2="10.8" y2="16"/><line x1="18" y1="8.2" x2="13.2" y2="16"/>',
    "cache": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 1.66 3.58 3 8 3s8-1.34 8-3V5"/><path d="M4 12v7c0 1.66 3.58 3 8 3s8-1.34 8-3v-7"/>',
    "proxy": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "cookie": '<path d="M12 2a10 10 0 1 0 10 10 4 4 0 0 1-5-5 4 4 0 0 1-5-5z"/><circle cx="8.5" cy="10.5" r="1"/><circle cx="13.5" cy="14.5" r="1"/><circle cx="10.5" cy="16.5" r="1"/>',
    "dns": '<rect x="2" y="3" width="20" height="6" rx="2"/><rect x="2" y="15" width="20" height="6" rx="2"/><circle cx="6" cy="6" r="1"/><circle cx="6" cy="18" r="1"/><line x1="12" y1="9" x2="12" y2="15"/>',
    "dashboard": '<rect x="3" y="12" width="4" height="8" rx="1"/><rect x="10" y="7" width="4" height="13" rx="1"/><rect x="17" y="4" width="4" height="16" rx="1"/>',
    "logs": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="14" y2="17"/>',
    "inspector": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "theme": '<circle cx="12" cy="12" r="4"/><line x1="12" y1="2" x2="12" y2="4"/><line x1="12" y1="20" x2="12" y2="22"/><line x1="4.93" y1="4.93" x2="6.34" y2="6.34"/><line x1="17.66" y1="17.66" x2="19.07" y2="19.07"/><line x1="2" y1="12" x2="4" y2="12"/><line x1="20" y1="12" x2="22" y2="12"/>',
    "sidebar": '<rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/>',
    "lock": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "history": '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/>',
}


def render_svg_bytes(svg_xml: str, size: int = 24) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg_xml.encode("utf-8")))
    scale = 2
    img = QImage(size * scale, size * scale, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    pix = QPixmap.fromImage(img)
    pix.setDevicePixelRatio(float(scale))
    return pix


def make_icon(name: str, color: str = "#CBD5E1", size: int = 20, filled: bool = False) -> QIcon:
    inner = _ICON_PATHS.get(name, _ICON_PATHS["globe"])
    fill_val = color if filled else "none"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="{fill_val}" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{inner}</svg>'
    )
    return QIcon(render_svg_bytes(svg, size=size))


def load_brand_logo_pixmap(size: int = 36) -> QPixmap:
    logo_file = ASSETS_DIR / "logo.svg"
    if logo_file.exists():
        return render_svg_bytes(logo_file.read_text(encoding="utf-8"), size=size)
    return render_svg_bytes(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="16" fill="#2563EB"/>'
        '<circle cx="32" cy="32" r="18" fill="none" stroke="#FFF" stroke-width="3"/></svg>',
        size=size,
    )


def load_brand_icon() -> QIcon:
    return QIcon(load_brand_logo_pixmap(64))
