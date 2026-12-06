"""The header's ground: the card's own colour, with a line in the status colour under it. Painted, because
the line stands inside the rounded corners. Calm look chosen 2026-12-06 (the glow of 2026-11-29 is gone)."""
from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter, QPainterPath
from qgis.PyQt.QtWidgets import QFrame, QWidget

from .tones import Tones

LINE_HEIGHT = 3  # the header's content stands above the line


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
            painter.fillRect(area, self._tones.ground)
            painter.fillRect(QRectF(0, area.height() - LINE_HEIGHT, area.width(), LINE_HEIGHT),
                             QColor(self._tones.status))
        finally:
            painter.end()
