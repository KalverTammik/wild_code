"""The number above, the status below, at the header's start. Where the module can change statuses the
status line is a button that opens the list of statuses. A record without a number (a task) has the
status alone, over the whole block."""
from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QFrame, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...python.responses import DataDisplayExtractors
from ..DataDisplayWidgets.status_change_controller import StatusChangeController
from .tones import Tones


class StatusBlock(QFrame):
    def __init__(self, item_data: dict, module_name: str, radius: int, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("RecordStatusBlock")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self._radius = radius
        self._lang = LanguageManager()
        self._tones: Optional[Tones] = None
        self._narrow = False
        self._busy = False
        self._changes = StatusChangeController(self, item_data, module_name)
        self._changes.busy_changed.connect(self._set_busy)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        number = str(DataDisplayExtractors.extract_item_number(item_data) or "")
        self.has_number = bool(number)
        self.number_label = QLabel(number, self)
        self.number_label.setObjectName("RecordNumber")
        self.number_label.setTextFormat(Qt.TextFormat.PlainText)
        self.number_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(self.number_label, 1)
        self.number_label.setVisible(self.has_number)

        self.editable = self._changes.can_edit_status()
        if self.editable:
            self.status_widget = QPushButton(self)
            self.status_widget.setAutoDefault(False)
            self.status_widget.setCursor(Qt.CursorShape.PointingHandCursor)
            self.status_widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            tip = self._lang.translate(TranslationKeys.CARD_STATUS_CHANGE)
            self.status_widget.setToolTip(tip)
            self.status_widget.setAccessibleName(tip)
            self.status_widget.clicked.connect(self._open_menu)
        else:
            self.status_widget = QLabel(self)
            self.status_widget.setTextFormat(Qt.TextFormat.PlainText)
            self.status_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_widget.setObjectName("RecordStatus")
        column.addWidget(self.status_widget, 0 if self.has_number else 1)
        if not self.has_number:
            self.status_widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        self.status_name = "-"
        self._read_status(item_data)

    def _read_status(self, item_data: dict) -> None:
        self.status_name = str(DataDisplayExtractors.extract_status(item_data).name or "-").strip() or "-"
        self._show_status()

    def _show_status(self) -> None:
        if self._busy:
            text = "…"
        else:
            text = f"{self.status_name} ▾" if self.editable else self.status_name
        # A button reads "&" as the mark of a shortcut.
        self.status_widget.setText(text.replace("&", "&&") if self.editable else text)

    def _open_menu(self, _checked: bool = False) -> None:
        self._changes.show_status_menu(anchor_widget=self.status_widget)

    def _set_busy(self, busy: bool) -> None:
        """The status line shows that a status list or a status change is loading."""
        self._busy = bool(busy)
        self.status_widget.setCursor(Qt.CursorShape.BusyCursor if self._busy else Qt.CursorShape.PointingHandCursor)
        self._show_status()

    def apply_status(self, item_data: dict) -> None:
        self._changes.set_item_data(item_data)
        self._read_status(item_data)

    def set_narrow(self, narrow: bool) -> None:
        self._narrow = narrow
        if self._tones is not None:
            self.restyle(self._tones)

    def restyle(self, tones: Tones) -> None:
        self._tones = tones
        pad = 4 if self._narrow else 8
        number_size, status_size = (10, 9) if self._narrow else (11, 11)
        corner = f"border-top-left-radius: {self._radius}px;"
        below = tones.ground.name()
        # Alone, the status wears the number's colours.
        fill, ink = (below, tones.accent) if self.has_number else (tones.number_fill, tones.number_ink)
        status = (f"background: {fill}; color: {ink}; border: none; border-radius: 0px;"
                  f"{'' if self.has_number else corner}"
                  f"padding: 1px {pad}px; font-size: {status_size}px; font-weight: 700;"
                  "min-width: 0px; min-height: 0px; margin: 0px;")
        focus = tones.pale if self.has_number else tones.base
        self.setStyleSheet(
            f"QFrame#RecordStatusBlock {{ background: {below}; border: none; {corner} }}"
            f"QLabel#RecordNumber {{ background: {tones.number_fill}; color: {tones.number_ink}; border: none;"
            f"{corner} padding: 1px {pad}px; font-size: {number_size}px; font-weight: 700; }}"
            f"QLabel#RecordStatus {{ {status} }}"
            f"QPushButton#RecordStatus {{ {status} outline: none; }}"
            f"QPushButton#RecordStatus:focus {{ background: {focus}; border: none; }}"
            f"QPushButton#RecordStatus:hover {{ background: {tones.base}; color: #ffffff; }}")
