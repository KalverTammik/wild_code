"""The line icons of the map canvas panel, drawn in the colour the theme needs."""
from __future__ import annotations

from qgis.PyQt.QtCore import QByteArray, QRectF
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPixmap
from qgis.PyQt.QtSvg import QSvgRenderer

SEARCH, CLEAR, COLLAPSE = "search", "clear", "collapse"
NEW_WORK, IDENTIFY, UNLINKED = "new_work", "identify", "unlinked"

# 24 x 24, two pixel strokes, round ends
_SHAPES = {
    SEARCH: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>',
    CLEAR: '<path d="M6 6l12 12M18 6L6 18"/>',
    COLLAPSE: '<path d="M9 5l7 7-7 7"/>',
    # a wrench with a plus: add a new work
    NEW_WORK: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94'
              'l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>'
              '<path d="M5 2.5v6M2 5.5h6"/>',
    # a pointer: what is this object
    IDENTIFY: '<path d="M4 4l6.5 16 2.2-6.3 6.3-2.2z"/><path d="M13.5 13.5L20 20"/>',
    # a broken link: GIS works not connected yet
    UNLINKED: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3A4 4 0 0 0 13 5.3l-1 1"/>'
              '<path d="M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1"/>'
              '<path d="M4 4l2.5 2.5M20 20l-2.5-2.5"/>',
}


def line_pixmap(name: str, color: str, size: int) -> QPixmap:
    text = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{_SHAPES[name]}</svg>')
    made = QPixmap(size * 2, size * 2)  # sharp on scaled screens too
    made.fill(QColor(0, 0, 0, 0))
    painter = QPainter(made)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        QSvgRenderer(QByteArray(text.encode("utf-8"))).render(painter, QRectF(0, 0, size * 2, size * 2))
    finally:
        painter.end()
    made.setDevicePixelRatio(2.0)
    return made


def line_icon(name: str, color: str, size: int, on_color: str = "") -> QIcon:
    """`on_color`: the colour while a checkable button is checked."""
    made = QIcon()
    made.addPixmap(line_pixmap(name, color, size), QIcon.Mode.Normal, QIcon.State.Off)
    made.addPixmap(line_pixmap(name, on_color or color, size), QIcon.Mode.Normal, QIcon.State.On)
    return made
