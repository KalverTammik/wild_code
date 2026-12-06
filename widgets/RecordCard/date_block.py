"""The most important date of a record - deadline, else start, else creation or change - in the style of
the number-and-status block. Hovering it lists the other dates."""
from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple, Optional

from qgis.PyQt.QtCore import QEvent, QLocale, Qt, QTimer
from qgis.PyQt.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...python.responses import DataDisplayExtractors
from ...ui.window_state.popup_helpers import PopupHelpers
from ...utils.date_helpers import DateHelpers
from ..DataDisplayWidgets.DatesWidget import DatesPopupWidget
from .tones import Tones

_LATE, _SOON = "#c62828", "#8a5d00"
_SHORT_WIDTH = 64


class _Entry(NamedTuple):
    label: str
    moment: datetime
    due: bool


class DateBlock(QFrame):
    def __init__(self, item_data: dict, radius: int, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("RecordDate")
        self._lang = LanguageManager()
        self._radius = radius
        self._edge, self._short = True, False
        self._tones: Optional[Tones] = None
        self.hover_popup = None
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)

        dates = DataDisplayExtractors.extract_dates(item_data)
        found = []
        for key, value, due in ((TranslationKeys.DUE, dates.due_at, True), (TranslationKeys.START, dates.start_at, False),
                                (TranslationKeys.CREATED, dates.created_at, False),
                                (TranslationKeys.UPDATED, dates.updated_at, False)):
            moment = DateHelpers.parse_iso(value)
            if moment is not None:
                found.append(_Entry(self._lang.translate(key), moment, due))
        self.primary = found[0] if found else None
        self.other_dates = [(f"{entry.label}:", entry.moment) for entry in found[1:]]

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.label = QLabel(self)
        self.label.setObjectName("RecordDateLabel")
        self.value = QLabel(self)
        self.value.setObjectName("RecordDateValue")
        for part in (self.label, self.value):
            part.setTextFormat(Qt.TextFormat.PlainText)
            part.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(self.label, 1)
        column.addWidget(self.value)
        if self.primary is None:
            self.label.hide()
            self.value.setText(self._lang.translate(TranslationKeys.DATA_DISPLAY_WIDGETS_DATES_EMPTY))
        else:
            self.label.setText(self.primary.label)
            self.setToolTip(DateHelpers.build_label(self.primary.label, self.primary.moment, QLocale.system()))
        PopupHelpers.bind_hide_timeout_attr_for(
            "dates", owner=self, attr_name="hover_popup", timer=self._hide_timer,
            anchor_getter=lambda: self, event_filter_owner=self)
        self.installEventFilter(self)
        self.set_mode(edge=True, short=False)

    def state(self) -> str:
        """"overdue" or "soon" for a deadline that asks for attention, else ""."""
        if self.primary is None or not self.primary.due:
            return ""
        state = DateHelpers.due_state(self.primary.moment.date())
        return "" if state == "ok" else state

    def relative(self, today: date) -> str:
        days = (self.primary.moment.date() - today).days
        if days == 0:
            return self._lang.translate(TranslationKeys.CARD_TODAY)
        if self.primary.due:
            key = TranslationKeys.CARD_DAYS_OVERDUE if days < 0 else TranslationKeys.CARD_DAYS_LEFT
        else:
            key = TranslationKeys.CARD_DAYS_AGO if days < 0 else TranslationKeys.CARD_DAYS_AHEAD
        return self._lang.translate(key).format(days=abs(days))

    def set_mode(self, *, edge: bool, short: bool) -> None:
        """`edge`: it fills the header's end; `short`: the day and month only."""
        self._edge, self._short = edge, short
        self.setSizePolicy(QSizePolicy.Policy.Fixed,
                           QSizePolicy.Policy.Expanding if edge and self.primary else QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(_SHORT_WIDTH if short and self.primary else 0)
        if self.primary is not None:
            text = self.primary.moment.strftime("%d.%m")
            if not short:
                text = f"{text} · {self.relative(date.today())}"
            self.value.setText(text)
        if self._tones is not None:
            self.restyle(self._tones)

    def restyle(self, tones: Tones) -> None:
        self._tones = tones
        if self.primary is None:
            self.setStyleSheet(
                "QFrame#RecordDate { background: transparent; border: none; }"
                f"QLabel#RecordDateValue {{ color: {tones.muted}; font-size: 11px; background: transparent;"
                "border: none; padding: 0px 8px; }")
            return
        warning = {"overdue": _LATE, "soon": _SOON}.get(self.state(), "")
        radius = 0 if self._edge else 2
        top = f"border-top-right-radius: {self._radius}px;" if self._edge else ""
        edge = "none" if self._edge else f"1px solid {warning or tones.tile_edge}"
        # Grey strips; only a deadline that asks for attention is coloured, and only its value.
        value_ink = ("#ff8a80" if warning == _LATE else "#ffc65c") if warning and tones.dark else \
            warning or tones.date_value_ink
        self.setStyleSheet(
            f"QFrame#RecordDate {{ background: {tones.ground.name()}; border: {edge}; border-radius: {radius}px;"
            f"{top} }}"
            f"QLabel#RecordDateLabel {{ background: {tones.date_label_fill}; color: {tones.date_label_ink};"
            f"border: none; {top} font-size: 11px; font-weight: 700; padding: 1px 8px; }}"
            f"QLabel#RecordDateValue {{ background: transparent; color: {value_ink}; border: none;"
            "font-size: 11px; font-weight: 700; padding: 1px 8px; }")

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        PopupHelpers.handle_popup_hover_event(
            obj, event, popup_widget=self.hover_popup, timer=self._hide_timer,
            anchor_matcher=lambda widget: widget is self,
            on_anchor_enter=self.show_dates_popup,
            delay_ms=PopupHelpers.popup_delay("dates"),
            close_on_deactivate=PopupHelpers.popup_close_on_deactivate("dates"),
            on_popup_deactivate=lambda: PopupHelpers.hide_popup_attr(self, "hover_popup", self._hide_timer, self),
        )
        if event.type() == QEvent.Type.Hide and obj is self:
            PopupHelpers.hide_popup_attr(self, "hover_popup", self._hide_timer, self)
        return super().eventFilter(obj, event)

    def show_dates_popup(self, anchor_widget) -> None:
        if not self.other_dates:
            return
        self.hover_popup = PopupHelpers.show_popup_for(
            "dates", timer=self._hide_timer, current_popup=self.hover_popup, anchor_widget=anchor_widget,
            popup_factory=lambda: DatesPopupWidget(self.other_dates, self.window()), event_filter_owner=self)

    def retheme(self) -> None:
        if self.hover_popup is not None:
            self.hover_popup.retheme()
