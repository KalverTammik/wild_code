"""How a record card behaves at different widths. The card's own width, not the window's, picks one of
four classes; each class says in which form every part stands (the user's agreement of 2026-11-29).
The number, the status and the name are shown at every width."""
from __future__ import annotations

from typing import NamedTuple, Optional


class CardRules(NamedTuple):
    key: str
    name_lines: int
    client: str  # "name": after the name, "under": below it, "hidden"
    date: str  # "full" and "short": the header's end; "under": below the name
    members: str  # "head", "foot", "hidden"
    contacts: str  # "tiles", "avatars", "count"
    tags: str  # "show", "count"
    actions: str  # "full", "icons", "menu"
    narrow_block: bool  # a tighter number-and-status block
    type_shown: bool  # the record's type beside the tags
    status_row: bool = False  # the number and the status pill side by side, else the pill under the number


WIDE = CardRules("L", 1, "name", "full", "head", "tiles", "show", "full", False, True, True)
MEDIUM = CardRules("M", 1, "under", "full", "head", "tiles", "show", "icons", False, True)
NARROW = CardRules("S", 2, "under", "short", "foot", "avatars", "show", "icons", True, False)
TIGHT = CardRules("XS", 2, "hidden", "under", "hidden", "count", "count", "menu", True, False)

# the narrowest width of each class, widest first; anything below the last one is TIGHT
_BORDERS = ((900, WIDE), (640, MEDIUM), (460, NARROW))
# A card that is already narrower must pass a border by this much, so it does not flicker on it.
HYSTERESIS = 20


def rules_for(width: int, current: Optional[CardRules] = None) -> CardRules:
    order = [rules for _border, rules in _BORDERS] + [TIGHT]
    for border, rules in _BORDERS:
        widening = current is not None and order.index(rules) < order.index(current)
        if width >= border + (HYSTERESIS if widening else 0):
            return rules
    return TIGHT
