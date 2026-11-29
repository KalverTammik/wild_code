"""Small parts of a record card: the two-line name of a narrow card, and contacts and tags as initials
or as a count."""
from __future__ import annotations

from typing import Optional, Sequence

from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter, QTextLayout, QTextOption
from qgis.PyQt.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QWidget

from ...python.responses import ContactInfo
from ..DataDisplayWidgets.ContactsWidget import contact_avatar
from .tones import Tones

_SHOWN_INITIALS = 4


class TwoLineName(QWidget):
    """The name on up to two lines, the second one cut with "…"."""

    def __init__(self, text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("RecordName")
        self.text = text
        self._ink = QColor("#14181f")
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(text)

    def set_ink(self, ink: str) -> None:
        self._ink = QColor(ink)
        font = self.font()
        font.setPixelSize(14)
        font.setBold(True)
        self.setFont(font)
        self._fit()
        self.update()

    def lines(self, width: int) -> list[str]:
        layout = QTextLayout(self.text, self.font())
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        first = layout.createLine()
        first.setLineWidth(max(1, width))
        end = first.textStart() + first.textLength()
        layout.endLayout()
        if end >= len(self.text):
            return [self.text]
        rest = self.fontMetrics().elidedText(self.text[end:].strip(), Qt.TextElideMode.ElideRight, width)
        return [self.text[:end].strip(), rest]

    def _fit(self) -> None:
        height = len(self.lines(self.width())) * self.fontMetrics().height() + 2
        if height != self.maximumHeight():
            self.setFixedHeight(height)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._fit()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        try:
            painter.setFont(self.font())
            painter.setPen(self._ink)
            step = self.fontMetrics().height()
            for index, line in enumerate(self.lines(self.width())):
                painter.drawText(QRectF(0, 1 + index * step, self.width(), step),
                                 Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, line)
        finally:
            painter.end()


class Chip(QLabel):
    """A short note in a frame: a count, or the record's type."""

    def __init__(self, text: str, tip: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("RecordChip")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setToolTip(tip)

    def restyle(self, tones: Tones) -> None:
        line = "rgba(150,150,160,0.35)" if tones.dark else "rgba(60,80,100,0.18)"
        soft = "rgba(150,150,160,0.12)" if tones.dark else "rgba(60,80,100,0.06)"
        ink = "#d4d4de" if tones.dark else "#374151"
        self.setStyleSheet(f"QLabel#RecordChip {{ background: {soft}; border: 1px solid {line}; border-radius: 6px;"
                           f"padding: 2px 8px; font-size: 11px; color: {ink}; }}")


class ContactInitials(QWidget):
    """The first contacts as initials; the tooltip names them all."""

    def __init__(self, contacts: Sequence[ContactInfo], total: int, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        for contact in contacts[:_SHOWN_INITIALS]:
            row.addWidget(contact_avatar(contact, self))
        self.more: Optional[Chip] = None
        if total > _SHOWN_INITIALS:
            self.more = Chip(f"+{total - _SHOWN_INITIALS}", contact_lines(contacts), self)
            row.addWidget(self.more)

    def restyle(self, tones: Tones) -> None:
        if self.more is not None:
            self.more.restyle(tones)


def contact_lines(contacts: Sequence[ContactInfo]) -> str:
    return "\n".join(f"{one.name} · {one.notes}" if one.notes else one.name for one in contacts)
