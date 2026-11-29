"""The header's ground: a glow in the status colour whose curved edge fades across the card, and a line
under it that fades the same way. Painted, because a style sheet gradient is stretched with the card
and has no true angle. The shape is the user's choice of 2026-11-29."""
from __future__ import annotations

import math
from typing import Optional

from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from qgis.PyQt.QtWidgets import QFrame, QWidget

from .tones import Tones

_ANGLE = 51  # of the glow's edge: 90 would stand upright
_REACH = 1.15  # where the edge passes the middle of the height, of the width
_SOFT = 0.92  # the share of the glow that fades out
_CURVE = 0.60
LINE_HEIGHT = 2  # the header's content stands above the line
_LINE_ALPHA = 0.8
_LINE_SOLID = 0.51  # the line starts to fade here


def glow_brush(colors: tuple, width: float, height: float) -> QBrush:
    first, middle, end = colors
    angle = math.radians(_ANGLE)
    across = (math.sin(angle), math.cos(angle))

    def along(x: float, y: float) -> float:
        return x * across[0] + y * across[1]

    nearest = min(along(x, y) for x in (0.0, width) for y in (0.0, height))
    length = max(1.0, along(width * _REACH, height / 2) - nearest)
    # A circle whose rim is the edge; the stronger the bend, the smaller the circle.
    radius = length + height * 0.6 + (1 - _CURVE) ** 2 * width * 3
    start = QPointF(across[0] * nearest, across[1] * nearest)
    edge = start + QPointF(across[0] * length, across[1] * length)
    gradient = QRadialGradient(edge - QPointF(across[0] * radius, across[1] * radius), radius)
    inner, share = (radius - length) / radius, length / radius
    gradient.setColorAt(0.0, first)
    for position, color in ((0.0, first), (1 - _SOFT, middle), (1.0, end)):
        gradient.setColorAt(min(1.0, max(0.0, inner + position * share)), color)
    return QBrush(gradient)


class HeaderBand(QFrame):
    def __init__(self, radius: int, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("RecordHeader")
        self._radius = radius
        self._tones: Optional[Tones] = None

    def set_tones(self, tones: Tones) -> None:
        self._tones = tones
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        if self._tones is None:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            area = QRectF(self.rect())
            corners = QPainterPath()  # rounded above, square below
            corners.addRoundedRect(area.adjusted(0, 0, 0, self._radius), self._radius, self._radius)
            painter.setClipPath(corners)
            ground = area.adjusted(0, 0, 0, -LINE_HEIGHT)
            painter.fillRect(ground, self._tones.ground)
            painter.fillRect(ground, glow_brush(self._tones.glow, area.width(), area.height()))
            solid = QColor(self._tones.status)
            solid.setAlphaF(_LINE_ALPHA)
            gone = QColor(solid)
            gone.setAlpha(0)
            fade = QLinearGradient(0, 0, area.width(), 0)
            fade.setColorAt(0.0, solid)
            fade.setColorAt(_LINE_SOLID, solid)
            fade.setColorAt(1.0, gone)
            painter.fillRect(QRectF(0, area.height() - LINE_HEIGHT, area.width(), LINE_HEIGHT), QBrush(fade))
        finally:
            painter.end()
