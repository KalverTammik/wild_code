"""What a list's toolbar does with its parts at each width: the same four classes as the record card
(widgets/RecordCard/rules.py), picked by the toolbar's own width. The measures are the user's choice of
2026-11-29."""
from __future__ import annotations

from typing import NamedTuple

from ..widgets.RecordCard.rules import rules_for

COLUMN, ROW, BUTTON = "column", "row", "button"


class ToolbarLayout(NamedTuple):
    filters: str  # COLUMN: one above the other, ROW: side by side, BUTTON: behind one button
    filter_width: int
    view: str  # the sort and group menus: COLUMN, ROW or one BUTTON for both
    numbers_below: bool  # the graph and the numbers on a line of their own
    graph_width: int  # the widest the graph grows; 0: not shown
    summary_width: int
    short_buttons: bool  # the module's own buttons show their short text


LAYOUTS = {
    "L": ToolbarLayout(COLUMN, 210, COLUMN, False, 260, 260, False),
    "M": ToolbarLayout(COLUMN, 150, COLUMN, False, 180, 180, True),
    "S": ToolbarLayout(ROW, 96, COLUMN, True, 200, 210, True),
    "XS": ToolbarLayout(BUTTON, 220, BUTTON, True, 0, 250, True),
}


def layout_key(width: int, current: str = "") -> str:
    """The class of a toolbar this wide; like the card it passes a border clearly before widening."""
    now = None
    if current:
        borders = {"L": 900, "M": 640, "S": 460, "XS": 0}
        now = rules_for(borders[current])
    return rules_for(width, now).key
