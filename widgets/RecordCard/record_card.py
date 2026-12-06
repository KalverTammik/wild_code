"""One record of a module list. Its widgets are made once; the card's width decides where each of them
stands and in which form (rules.py), and the status colour decides every colour (tones.py)."""
from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLayout, QSizePolicy, QVBoxLayout, QWidget,
)

from ...constants.file_paths import QssPaths
from ...constants.module_icons import MiscIcons
from ...constants.module_names import Module
from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...python.responses import DataDisplayExtractors
from ...ui.theme_manager import ThemeManager
from ..DataDisplayWidgets.ContactsWidget import ClientWidget, ContactsWidget
from ..DataDisplayWidgets.ExtraInfoWidget import ExtraInfoFrame
from ..DataDisplayWidgets.InfoCardHeader import ElidedLabel
from ..DataDisplayWidgets.MembersView import MembersView
from ..DataDisplayWidgets.ModuleConnectionActions import ModuleConnectionActions
from ..DataDisplayWidgets.PriorityWidget import PriorityWidget
from ..Tags.record_tags import RecordTagsView
from .date_block import DateBlock
from .header_band import LINE_HEIGHT, HeaderBand
from .parts import Chip, ContactInitials, TwoLineName, contact_lines
from .rules import WIDE, CardRules, rules_for
from .status_block import StatusBlock
from .tones import Tones, tones_for

RADIUS = 10
MINIMUM_WIDTH = 300
_NAME_GAP, _NARROW_NAME_GAP = 11, 7
_SHADOW_BLUR, _SHADOW_OFFSET = 14, (1, 2)
_SHADOW_ALPHA = {False: 60, True: 140}  # by theme
_EDGE_HEIGHT = 3  # the card's lower edge, in a tone of the status colour
_TAGS_MARK = "/* grey group names */"


def _empty(layout: QLayout) -> None:
    """Take everything out of a row; the widgets stay with the card, hidden until placed again."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
        elif item.layout() is not None:
            _empty(item.layout())


def _put(layout, widget: Optional[QWidget], stretch: int = 0, alignment=None) -> None:
    if widget is None:
        return
    if alignment is None:
        layout.addWidget(widget, stretch)
    else:
        layout.addWidget(widget, stretch, alignment)
    widget.show()


class RecordCard(QFrame):
    def __init__(self, item_data: dict, module_name: Optional[str] = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        item = dict(item_data or {})
        item_id = item.get("id")
        if item_id is None:
            raise ValueError("Module feed items must include an 'id' field")
        self.setObjectName("ModuleInfoCard")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        # The list may be narrower than the card's widest form asks for; the form then changes.
        self.setMinimumWidth(MINIMUM_WIDTH)
        self._item = item
        self._module = str(getattr(module_name, "value", module_name) or "").strip().lower()
        self._lang = LanguageManager()
        self.rules: Optional[CardRules] = None
        self.tones: Tones = self._read_tones()
        self._build_widgets(item_id)
        self._build_frame()
        self.apply_rules(WIDE)
        # The contact tiles and the tags styled themselves when they were built; theming them again here
        # rebuilt every tile and chip a second time (about a fifth of a card's build time).
        self._retheme_parts(self.date_block, self.members, self.actions, self.extra_info)
        self._restyle()

    @property
    def item_id(self) -> str:
        return str(self._item.get("id"))

    @property
    def module_key(self) -> str:
        return self._module

    # ---- the widgets, once ---------------------------------------------------------
    def _build_widgets(self, item_id) -> None:
        item, module = self._item, self._module
        self.band = HeaderBand(RADIUS, self)
        self.status_block = StatusBlock(item, module, RADIUS, self.band)
        self.date_block = DateBlock(item, RADIUS, self.band)

        self.private_icon: Optional[QLabel] = None
        if module != Module.PROJECT.value and DataDisplayExtractors.extract_is_public(item):
            self.private_icon = QLabel(self.band)
            self.private_icon.setObjectName("ProjectPrivateIcon")
            self.private_icon.setToolTip(
                self._lang.translate(TranslationKeys.DATA_DISPLAY_WIDGETS_INFOCARDHEADER_TOOLTIP))
            self.private_icon.setPixmap(ThemeManager.get_qicon(MiscIcons.ICON_IS_PRIVATE).pixmap(12, 12))
        priority = PriorityWidget(item, parent=self.band)
        self.priority = None if priority.isHidden() else priority
        if self.priority is None:
            priority.deleteLater()

        name = str(DataDisplayExtractors.extract_item_name(item) or "")
        self.name_line = ElidedLabel(name, self.band)
        self.name_line.setObjectName("RecordName")
        self.name_line.setMinimumWidth(80)
        self.name_line.setToolTip(name)
        self.name_lines = TwoLineName(name, self.band)

        client = DataDisplayExtractors.extract_client(item)
        self.client = ClientWidget(client, self.band) if client is not None else None
        self.members = MembersView(item, self)

        contacts = [one for one in (DataDisplayExtractors.extract_contacts(item) or []) if one.name]
        self.contact_tiles = self.contact_initials = self.contact_count = None
        if contacts:
            total = max(len(contacts), DataDisplayExtractors.extract_contact_total(item) or 0)
            self.contact_tiles = ContactsWidget(item, parent=self)
            self.contact_initials = ContactInitials(contacts, total, self)
            self.contact_count = Chip(self._lang.translate(TranslationKeys.CARD_CONTACT_COUNT).format(count=total),
                                      contact_lines(contacts), self)

        type_name = str(DataDisplayExtractors.extract_type(item).name or "").strip()
        self.type_chip = None
        if type_name not in ("", "-"):
            self.type_chip = Chip(type_name, type_name, self)
            # A narrow card has no room for the chip: the name's tooltip says the type there.
            for label in (self.name_line, self.name_lines):
                label.setToolTip(name + "\n" + type_name)
        tags = DataDisplayExtractors.extract_tags(item)
        self.tags_view = self.tag_count = None
        if tags:
            self.tags_view = RecordTagsView(module, tags, self)
            self.tag_count = Chip(self._lang.translate(TranslationKeys.CARD_TAG_COUNT).format(count=len(tags)),
                                  ", ".join(tag.name for tag in tags), self)

        self.actions = ModuleConnectionActions(module, item_id, item, parent=self)
        self.extra_info = ExtraInfoFrame(item, module, parent=self)
        self.actions.item_changed.connect(self.extra_info.invalidate_detail)

    def _build_frame(self) -> None:
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)

        self._head = QHBoxLayout(self.band)
        # Nothing may cover the line under the header.
        self._head.setContentsMargins(0, 0, 0, LINE_HEIGHT)
        self._words = QVBoxLayout()
        self._words.setContentsMargins(0, 2, 0, 3)
        self._words.setSpacing(1)
        self._name_row = QHBoxLayout()
        self._name_row.setSpacing(6)
        self._under_row = QHBoxLayout()
        self._under_row.setSpacing(8)
        column.addWidget(self.band)

        body = QVBoxLayout()
        body.setContentsMargins(4, 5, 4, 4)
        body.setSpacing(5)
        self._people_row = QHBoxLayout()
        self._people_row.setSpacing(14)
        self._foot_row = QHBoxLayout()
        self._foot_row.setSpacing(8)
        body.addLayout(self._people_row)
        body.addLayout(self._foot_row)
        column.addLayout(body)
        column.addWidget(self.extra_info)

    # ---- where each part stands ------------------------------------------------------
    def apply_rules(self, rules: CardRules) -> None:
        if rules == self.rules:
            return
        self.rules = rules
        for row in (self._head, self._people_row, self._foot_row):
            _empty(row)
        # What the new rules do not place stays hidden.
        for part in (self.private_icon, self.priority, self.client, self.name_line, self.name_lines, self.date_block,
                     self.members, self.contact_tiles, self.contact_initials, self.contact_count, self.type_chip,
                     self.tags_view, self.tag_count, self.extra_info.handle, self.actions):
            if part is not None:
                part.hide()
        self.status_block.set_form(narrow=rules.narrow_block, in_row=rules.status_row)
        self.date_block.set_mode(edge=rules.date != "under", short=rules.date != "full")
        self.actions.set_form(rules.actions)
        self._fill_header(rules)
        self._fill_body(rules)

    def _fill_header(self, rules: CardRules) -> None:
        center = Qt.AlignmentFlag.AlignVCenter
        # The two rows of words are rebuilt inside the column, and the column inside the header.
        self._words = QVBoxLayout()
        self._words.setContentsMargins(0, 2, 0, 3)
        self._words.setSpacing(1)
        self._name_row = QHBoxLayout()
        self._name_row.setSpacing(6)
        self._under_row = QHBoxLayout()
        self._under_row.setSpacing(8)
        self._head.setSpacing(_NARROW_NAME_GAP if rules.narrow_block else _NAME_GAP)
        _put(self._head, self.status_block, 0, center)

        _put(self._name_row, self.private_icon, 0, center)
        _put(self._name_row, self.priority, 0, center)
        two = rules.name_lines == 2
        _put(self._name_row, self.name_lines if two else self.name_line, 1 if two else 0, center)
        if rules.client == "name":
            _put(self._name_row, self.client, 0, center)
        if not two:
            self._name_row.addStretch(1)
        if rules.client == "under":
            _put(self._under_row, self.client, 0, center)
        if rules.date == "under":
            _put(self._under_row, self.date_block, 0, center)
        self._under_row.addStretch(1)

        self._words.addStretch(1)
        self._words.addLayout(self._name_row)
        self._words.addLayout(self._under_row)
        self._words.addStretch(1)
        self._head.addLayout(self._words, 1)
        if rules.members == "head":
            _put(self._head, self.members, 0, center)
        if rules.date != "under":
            _put(self._head, self.date_block)  # no alignment: the header's whole height

    def _fill_body(self, rules: CardRules) -> None:
        center = Qt.AlignmentFlag.AlignVCenter
        if rules.contacts == "tiles":
            _put(self._people_row, self.contact_tiles, 1, center)
        else:  # initials or a count, on a line of their own: beside the buttons they would not fit
            _put(self._people_row, self.contact_initials if rules.contacts == "avatars" else self.contact_count,
                 0, center)
            self._people_row.addStretch(1)
        if rules.type_shown:
            _put(self._foot_row, self.type_chip, 0, center)
        spread = rules.tags == "show" and self.tags_view is not None
        _put(self._foot_row, self.tags_view if rules.tags == "show" else self.tag_count, 1 if spread else 0, center)
        if not spread:
            self._foot_row.addStretch(1)
        if rules.members == "foot":
            _put(self._foot_row, self.members, 0, center)
        _put(self._foot_row, self.extra_info.handle, 0, center)
        _put(self._foot_row, self.actions, 0, center)

    # ---- colours -------------------------------------------------------------------
    def _read_tones(self) -> Tones:
        return tones_for(DataDisplayExtractors.extract_status(self._item).color)

    def apply_status(self, item_data: dict) -> None:
        """Show a status the record got after its card was built."""
        self._item = dict(item_data or {})
        self.status_block.apply_status(self._item)
        self._restyle()

    def retheme(self) -> None:
        # Parts that carry a stylesheet of their own first: the card's colours lie over some of them.
        self._retheme_parts(self.date_block, self.contact_tiles, self.tags_view, self.members,
                            self.actions, self.extra_info)
        self._restyle()

    @staticmethod
    def _retheme_parts(*parts) -> None:
        for part in parts:
            if part is not None:
                part.retheme()

    def _restyle(self) -> None:
        tones = self.tones = self._read_tones()
        self.setStyleSheet(ThemeManager.qss_text([QssPaths.MODULE_CARD]) + (
            f"\nQFrame#ModuleInfoCard {{ background: {tones.ground.name()}; border: none;"
            f"border-bottom: {_EDGE_HEIGHT}px solid {tones.edge}; border-radius: {RADIUS}px; margin: 0px; }}"
            f"\nQFrame#ModuleInfoCard:hover {{ background: {tones.ground.name()}; }}"))
        effect = QGraphicsDropShadowEffect(self)
        effect.setOffset(*_SHADOW_OFFSET)
        effect.setBlurRadius(_SHADOW_BLUR)
        effect.setColor(QColor(0, 0, 0, _SHADOW_ALPHA[tones.dark]))
        self.setGraphicsEffect(effect)

        self.band.set_tones(tones)
        self.status_block.restyle(tones)
        self.date_block.restyle(tones)
        self.name_line.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tones.ink};"
                                     "background: transparent; border: none;")
        self.name_lines.set_ink(tones.ink)
        self.name_line.updateGeometry()  # the name's font sets the room it asks for
        if self.client is not None:
            self._style_client(tones)
        self._style_tags(tones)
        for chip in (self.contact_initials, self.contact_count, self.type_chip, self.tag_count):
            if chip is not None:
                chip.restyle(tones)
        self.actions.apply_tones(tones)
        self.extra_info.apply_tones(tones)

    def _style_client(self, tones: Tones) -> None:
        """The client in the header is a neutral tile: the card's own ground and a grey border."""
        ink, muted = ("#f2f5f8", "#b8c4d2") if tones.dark else ("#14181f", "#4b5563")
        self.client.setStyleSheet(self.client.style_text() + "".join((
            f"\nQFrame#ContactTile {{ background: {tones.ground.name()}; border: 1px solid {tones.tile_edge}; }}",
            f"\nQLabel#ContactName {{ color: {ink}; }}",
            f"\nQLabel#ContactRole {{ color: {muted}; }}")))

    def _style_tags(self, tones: Tones) -> None:
        """The group names of the tags are one grey, so that the status stays the only strong colour."""
        if self.tags_view is None:
            return
        grey = "#6b7683" if tones.dark else "#7b8794"
        base = self.tags_view.styleSheet().split(_TAGS_MARK)[0]  # the earlier grey, when styled before
        rules = "".join(f'\nQLabel#TagCapsuleName[tone="{tone}"] {{ background: {grey}; }}' for tone in "01234")
        self.tags_view.setStyleSheet(f"{base}\n{_TAGS_MARK}{rules}")

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self.apply_rules(rules_for(event.size().width(), self.rules))
