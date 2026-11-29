"""The heading of a group in a grouped list: a tab in the group's colour on a line across the list.

A status has its own colour, a deadline group is red or amber, a responsible shows their initials and a
priority its flag; the heading also says how many of its records are overdue or due soon."""
from __future__ import annotations

from datetime import date
from typing import NamedTuple, Optional

from qgis.PyQt.QtCore import QRectF, QSize, Qt
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPixmap
from qgis.PyQt.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from ..constants.module_icons import IconNames
from ..languages.language_manager import LanguageManager
from ..languages.translation_keys import TranslationKeys as K
from ..utils.date_helpers import DateHelpers
from ..widgets.DataDisplayWidgets.ContactsWidget import avatar_color, initials
from ..widgets.RecordCard.tones import tones_for

HEIGHT = 30
_LINE = 2
_RADIUS = 9
_SOON_DAYS = 3
_NEUTRAL = "5f6b7a"
# the deadline groups of the list (feed/list_view_service.py), by their rank
_DEADLINE_COLORS = {0: "c62828", 1: "d97706", 2: "d97706", 3: "ca8a04", 4: "3b7dd8", 5: "3b7dd8",
                    7: "8b949e", 8: "8b949e"}
_PRIORITY_COLORS = {"URGENT": "c62828", "HIGH": "d97706", "MEDIUM": "3b7dd8", "LOW": "8b949e"}
_PRIORITY_ICONS = {"URGENT": IconNames.PRIORITY_URGENT, "HIGH": IconNames.PRIORITY_HIGH,
                   "MEDIUM": IconNames.PRIORITY_MEDIUM, "LOW": IconNames.PRIORITY_LOW}


class GroupInfo(NamedTuple):
    key: tuple
    name: str
    count: int
    color: str
    late: int
    soon: int


def _days_left(item: dict, today: date) -> Optional[int]:
    """Days to the deadline of an open record; None without one or when the record is closed."""
    if str((item.get("status") or {}).get("type", "")).upper() == "CLOSED":
        return None
    due = DateHelpers.parse_iso(str(item.get("dueAt") or "").strip() or None)
    return None if due is None else (due.date() - today).days


def group_info(group, *, today: Optional[date] = None) -> GroupInfo:
    """`group`: a ListGroup of the list's grouping."""
    today = today or date.today()
    kind = group.key[0]
    value = group.key[1] if len(group.key) > 1 else ""
    color = _NEUTRAL
    if kind == "status" and group.items:
        color = str((group.items[0].get("status") or {}).get("color") or _NEUTRAL).lstrip("#")
    elif kind == "deadline":
        color = _DEADLINE_COLORS.get(value, _NEUTRAL)
    elif kind == "priority":
        color = _PRIORITY_COLORS.get(value, _NEUTRAL)
    left = [_days_left(item, today) for item in group.items]
    return GroupInfo(group.key, group.label, len(group.items), color,
                     sum(1 for days in left if days is not None and days < 0),
                     sum(1 for days in left if days is not None and 0 <= days <= _SOON_DAYS))


class GroupHeader(QAbstractButton):
    """A click or Space opens or closes the group; checked means open."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("FeedGroupHeader")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(HEIGHT)
        self._lang = LanguageManager()
        self.info: Optional[GroupInfo] = None
        self.backdrop: Optional[QColor] = None  # painted under the heading while it stays at the top
        self._tones = tones_for(_NEUTRAL)

    def show_group(self, info: GroupInfo) -> None:
        self.info = info
        self._tones = tones_for(info.color)
        text = self._lang.translate(K.LIST_GROUP_COUNT).format(name=info.name, count=info.count)
        self.setText(text)
        self.setAccessibleName(text)
        self.setToolTip("\n".join(part for part in (text, self.summary(), self._lang.translate(K.LIST_GROUP_SCOPE))
                                  if part))
        self.update()

    def summary(self) -> str:
        if self.info is None:
            return ""
        parts = [self._lang.translate(key).format(count=count) for key, count in
                 ((K.LIST_GROUP_LATE, self.info.late), (K.LIST_GROUP_SOON, self.info.soon)) if count]
        return " · ".join(parts)

    def retheme(self) -> None:
        if self.info is not None:
            self._tones = tones_for(self.info.color)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return QSize(200, HEIGHT)

    def _font(self, size: int) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(size)
        font.setBold(True)
        return font

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.info is None:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            self._paint(painter)
        finally:
            painter.end()  # an unfinished painter would break every later paint

    def _paint(self, painter: QPainter) -> None:
        info, tones = self.info, self._tones
        width, height = float(self.width()), float(self.height())
        if self.backdrop is not None:
            painter.fillRect(self.rect(), self.backdrop)
        line = QColor("#" + info.color)
        if not line.isValid():
            line = QColor("#" + _NEUTRAL)

        name_font, small = self._font(12), self._font(11)
        mark = self._mark_width()
        count = str(info.count)
        count_width = max(20, QFontMetrics(small).horizontalAdvance(count) + 14)
        fixed = 12 + 14 + mark + 8 + count_width + 14
        name = QFontMetrics(name_font).elidedText(
            info.name, Qt.TextElideMode.ElideRight, max(20, int(width - fixed - 8)))
        name_width = QFontMetrics(name_font).horizontalAdvance(name)
        tab_width = min(width, fixed + name_width)

        bottom = height - _LINE
        tab = QRectF(0, 2, tab_width, bottom - 2)
        corners = QPainterPath()  # rounded above, square on the line
        corners.addRoundedRect(tab.adjusted(0, 0, 0, _RADIUS), _RADIUS, _RADIUS)
        painter.save()
        painter.setClipRect(tab)
        fill = QLinearGradient(tab.topLeft(), tab.bottomRight())
        deep = QColor(tones.base).darker(129)
        fill.setColorAt(0.0, deep)
        fill.setColorAt(1.0, QColor(tones.base))
        painter.fillPath(corners, QBrush(fill))
        if self.underMouse():
            painter.fillPath(corners, QColor(255, 255, 255, 28))
        painter.restore()
        painter.fillRect(QRectF(0, bottom, width, _LINE), line)

        ink = QColor(tones.number_ink)
        painter.setPen(ink)
        painter.setFont(self._font(12))
        at = 12.0
        painter.drawText(QRectF(at, tab.top(), 12, tab.height()), Qt.AlignmentFlag.AlignVCenter,
                         "▾" if self.isChecked() else "▸")
        at += 14
        if mark:
            self._paint_mark(painter, at, tab)
            at += mark
        painter.setPen(ink)
        painter.setFont(name_font)
        painter.drawText(QRectF(at, tab.top(), name_width + 2, tab.height()), Qt.AlignmentFlag.AlignVCenter, name)
        at += name_width + 8
        pill = QRectF(at, tab.center().y() - 8, count_width, 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawRoundedRect(pill, 8, 8)
        painter.setPen(QColor(tones.base))
        painter.setFont(small)
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, count)

        summary = self.summary()
        room = width - tab_width - 16
        if summary and QFontMetrics(small).horizontalAdvance(summary) <= room:
            painter.setPen(QColor(tones.accent))
            painter.drawText(QRectF(tab_width + 8, tab.top(), room, tab.height()),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, summary)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QColor(tones.accent))
            painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), _RADIUS, _RADIUS)

    def _mark_value(self) -> tuple[str, str]:
        key = self.info.key
        return key[0], str(key[1]) if len(key) > 1 else ""

    def _mark_width(self) -> int:
        """Room for the group's own sign: initials or a priority flag."""
        kind, value = self._mark_value()
        if kind == "responsible" and value:
            return 24
        if kind == "priority" and value in _PRIORITY_ICONS:
            return 20
        return 0

    def _paint_mark(self, painter: QPainter, at: float, tab: QRectF) -> None:
        kind, value = self._mark_value()
        middle = tab.center().y()
        if kind == "responsible":
            circle = QRectF(at, middle - 9, 18, 18)
            painter.setPen(QColor("#ffffff"))
            painter.setBrush(QColor(avatar_color(self.info.name)))
            painter.drawEllipse(circle)
            painter.setFont(self._font(8))
            painter.drawText(circle, Qt.AlignmentFlag.AlignCenter, initials(self.info.name))
            return
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(at - 1, middle - 9, 18, 18))
        icon = QPixmap(IconNames.get_icon(_PRIORITY_ICONS[value]))
        if not icon.isNull():
            painter.drawPixmap(QRectF(at + 1, middle - 7, 14, 14), icon, QRectF(icon.rect()))
