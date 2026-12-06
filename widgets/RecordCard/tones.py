"""Every colour of a record card comes from its status colour and the theme. Texts stay legible on any
status colour: their grounds are lightened or darkened only as far as the text needs (WCAG contrast).
Only the status is a strong colour; the rest of the card is the card's own white and grey (the user's
choice of 2026-12-06: a calmer card whose borders read clearly)."""
from __future__ import annotations

from typing import NamedTuple

from qgis.PyQt.QtGui import QColor

from ...ui.theme_manager import ThemeManager

_DARK_TEXT = "#14181f"
_WHITE = "#ffffff"
_NO_STATUS = "8b949e"
_GROUNDS = {False: "#ffffff", True: "#1f262d"}  # the card in the light and in the dark theme
_PILL_STRENGTH = 0.9  # of the status colour in the status pill
_EDGE_STRENGTH = 0.45  # of the status colour in the card's lower edge
# neutral greys by theme: (date label ground, date label text, date value text, the border of a tile)
_NEUTRAL = {False: ("#eef0f3", "#59636e", "#1f2933", "#d5dbe3"), True: ("#2b323b", "#aab4c0", "#e6ebf1", "#3a424d")}


def mix(color: QColor, ground: QColor, share: float) -> QColor:
    """`share` of the colour over the ground, as one solid colour."""
    return QColor(*(round(a * share + b * (1 - share)) for a, b in (
        (color.red(), ground.red()), (color.green(), ground.green()), (color.blue(), ground.blue()))))


def _luminance(color: QColor) -> float:
    def channel(value: int) -> float:
        part = value / 255
        return part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(color.red()) + 0.7152 * channel(color.green()) + 0.0722 * channel(color.blue())


def contrast(first: QColor, second: QColor) -> float:
    """The WCAG contrast ratio of two colours, 1 to 21."""
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable(grounds: list[QColor], light_text: bool | None = None) -> tuple[str, list[QColor]]:
    """(text colour, grounds) legible together; without `light_text` the text that needs less change."""
    if light_text is None:
        light_text = min(contrast(ground, QColor(_WHITE)) for ground in grounds) > \
            min(contrast(ground, QColor(_DARK_TEXT)) for ground in grounds)
    ink = QColor(_WHITE if light_text else _DARK_TEXT)
    toward = QColor("#000000" if light_text else _WHITE)
    needed = 4.5 if light_text else 6.0  # dark text on a coloured ground wants more room
    fixed = []
    for ground in grounds:
        step = 0
        while contrast(ground, ink) < needed and step < 20:
            ground = mix(toward, ground, 0.1)
            step += 1
        fixed.append(ground)
    return ink.name(), fixed


class Tones(NamedTuple):
    dark: bool
    status: QColor
    ground: QColor  # the card
    ink: str  # the name on the card
    muted: str  # small grey texts
    number_fill: str  # a style sheet gradient
    number_ink: str
    base: str  # the status colour deep enough to carry white text
    accent: str  # the status colour as text on the card
    pale: str  # a faint ground in the status tone
    line: str  # a frame in the status tone
    pill_fill: str  # the status pill
    pill_ink: str
    edge: str  # the card's lower edge, where the next card begins
    date_label_fill: str  # the date's label strip: neutral grey, not the status colour
    date_label_ink: str
    date_value_ink: str
    tile_edge: str  # the border of a neutral tile, such as the client


def _is_dark_theme() -> bool:
    return ThemeManager.effective_theme() == "dark"


def tones_for(status_color: str) -> Tones:
    dark = _is_dark_theme()
    status = QColor("#" + str(status_color or _NO_STATUS).lstrip("#"))
    if not status.isValid():
        status = QColor("#" + _NO_STATUS)
    ground = QColor(_GROUNDS[dark])

    ink = "#f2f5f8" if dark else _DARK_TEXT
    pill_ink, (pill_fill,) = readable([mix(status, ground, _PILL_STRENGTH)], True if dark else None)
    label_fill, label_ink, value_ink, tile_edge = _NEUTRAL[dark]

    # Yellow and pale grey statuses too must carry white text, and be legible as text on white.
    _ink, (base,) = readable([status.darker(150)], True)
    deep, light = base.darker(129), base.lighter(100)
    number_fill = (f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {deep.name()},"
                   f" stop:0.5 {mix(light, deep, 0.5).name()}, stop:1 {light.name()})")
    number_ink = max((_WHITE, _DARK_TEXT),
                     key=lambda one: min(contrast(end, QColor(one)) for end in (deep, light)))
    accent = base
    if dark:
        _ignored, (accent,) = readable([mix(base, QColor(_WHITE), 0.5)], False)
    return Tones(dark, status, ground, ink, "#9aa7b8" if dark else "#5f6b7a",
                 number_fill, number_ink, base.name(), accent.name(),
                 mix(base, ground, 0.22 if dark else 0.12).name(), mix(base, ground, 0.65 if dark else 0.45).name(),
                 pill_fill.name(), pill_ink, mix(status, ground, _EDGE_STRENGTH).name(),
                 label_fill, label_ink, value_ink, tile_edge)
