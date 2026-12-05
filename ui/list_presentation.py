"""The sort and group menus of a module list, and its cards under their group headings."""
from qgis.PyQt.QtCore import QObject, QPoint, QTimer, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QActionGroup, QMenu, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from ..constants.file_paths import QssPaths
from ..feed.list_view_service import LOCAL_SORTS, ListChoices, ListProfile, group_loaded_items
from ..languages.translation_keys import TranslationKeys as K
from .group_header import GroupHeader, group_info
from .module_card_factory import ModuleCardFactory
from .theme_manager import ThemeManager


FIELD_LABELS = {
    "default": K.LIST_SORT_DEFAULT, "title": K.LIST_SORT_TITLE, "number": K.LIST_SORT_NUMBER,
    "due": K.LIST_SORT_DUE, "start": K.LIST_SORT_START,
    "created": K.LIST_SORT_CREATED, "updated": K.LIST_SORT_UPDATED,
    "status": K.LIST_SORT_STATUS, "type": K.LIST_SORT_TYPE,
    "priority": K.LIST_SORT_PRIORITY, "responsible": K.LIST_SORT_RESPONSIBLE,
    "none": K.LIST_GROUP_NONE, "deadline": K.LIST_GROUP_DEADLINE,
}


class ListControls(QWidget):
    choicesChanged = pyqtSignal(object)
    groupExpansionRequested = pyqtSignal(bool)

    def __init__(self, lang, profile: ListProfile, parent=None):
        super().__init__(parent)
        self.lang = lang
        self.choices = ListChoices()
        # One above the other unless the toolbar turns them side by side.
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        self.sort_button = QToolButton(self)
        self.sort_button.setObjectName("FeedSortButton")
        self.sort_button.setText(lang.translate(K.LIST_SORT))
        self.group_button = QToolButton(self)
        self.group_button.setObjectName("FeedGroupButton")
        self.group_button.setText(lang.translate(K.LIST_GROUP))
        for button in (self.sort_button, self.group_button):
            button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            layout.addWidget(button)
        self.sort_menu = QMenu(self.sort_button)
        self.sort_menu.setToolTipsVisible(True)
        self.sort_button.setMenu(self.sort_menu)
        sort_group = QActionGroup(self)
        self.sort_actions = {}
        default = self.sort_menu.addAction(lang.translate(K.LIST_SORT_DEFAULT))
        self._add_sort_action(default, sort_group, "default", False)
        for fields, section in ((profile.remote_sorts, K.LIST_SORT_GLOBAL),
                                (profile.local_sorts, K.LIST_SORT_LOCAL)):
            self.sort_menu.addSection(lang.translate(section))
            for name in fields:
                title = lang.translate(FIELD_LABELS[name])
                if name in LOCAL_SORTS:
                    title += " · " + lang.translate(K.LIST_SORT_LOCAL).lower()
                submenu = self.sort_menu.addMenu(title)
                for descending, label in zip((False, True), self._direction_labels(name)):
                    self._add_sort_action(submenu.addAction(lang.translate(label)), sort_group, name, descending)
        self.group_menu = QMenu(self.group_button)
        self.group_button.setMenu(self.group_menu)
        group_actions = QActionGroup(self)
        self.group_actions = {}
        for name in profile.groups:
            action = self.group_menu.addAction(lang.translate(FIELD_LABELS[name]))
            action.setCheckable(True)
            group_actions.addAction(action)
            action.triggered.connect(lambda _checked=False, field=name: self._choose_group(field))
            self.group_actions[name] = action
        self.group_menu.addSeparator()
        self.expand_action = self.group_menu.addAction(lang.translate(K.LIST_GROUP_EXPAND_ALL))
        self.collapse_action = self.group_menu.addAction(lang.translate(K.LIST_GROUP_COLLAPSE_ALL))
        self.expand_action.triggered.connect(lambda: self.groupExpansionRequested.emit(True))
        self.collapse_action.triggered.connect(lambda: self.groupExpansionRequested.emit(False))
        self.set_choices(self.choices)
        self.retheme()

    def _add_sort_action(self, action, group, name, descending):
        action.setCheckable(True)
        group.addAction(action)
        action.triggered.connect(lambda _checked=False, field=name, reverse=descending: self._choose_sort(field, reverse))
        self.sort_actions[(name, descending)] = action

    @staticmethod
    def _direction_labels(name):
        if name == "priority":
            return K.LIST_SORT_ASC_PRIORITY, K.LIST_SORT_DESC_PRIORITY
        if name in ("due", "start", "created", "updated"):
            return K.LIST_SORT_ASC_DATE, K.LIST_SORT_DESC_DATE
        return K.LIST_SORT_ASC_TEXT, K.LIST_SORT_DESC_TEXT

    def _choose_sort(self, name, descending):
        self.set_choices(ListChoices(name, descending, self.choices.group))
        self.choicesChanged.emit(self.choices)

    def _choose_group(self, name):
        self.set_choices(ListChoices(self.choices.sort, self.choices.descending, name))
        self.choicesChanged.emit(self.choices)

    def set_choices(self, choices):
        self.choices = choices
        self.sort_actions[(choices.sort, choices.descending if choices.sort != "default" else False)].setChecked(True)
        self.group_actions[choices.group].setChecked(True)
        sort_text = self.lang.translate(FIELD_LABELS[choices.sort])
        if choices.sort != "default":
            sort_text += " · " + self.lang.translate(self._direction_labels(choices.sort)[int(choices.descending)])
        sort_text += "\n" + self.lang.translate(K.LIST_SORT_LOCAL if choices.sort in LOCAL_SORTS else K.LIST_SORT_GLOBAL)
        group_text = self.lang.translate(FIELD_LABELS[choices.group])
        if choices.group != "none":
            group_text += "\n" + self.lang.translate(K.LIST_GROUP_SCOPE)
        for button, text, active in ((self.sort_button, sort_text, choices.sort != "default"),
                                     (self.group_button, group_text, choices.group != "none")):
            button.setToolTip(text)
            button.setAccessibleName(button.text() + ": " + text)
            button.setProperty("active", active)
            button.style().unpolish(button)
            button.style().polish(button)
        self.expand_action.setEnabled(choices.group != "none")
        self.collapse_action.setEnabled(choices.group != "none")

    def retheme(self):
        ThemeManager.apply_module_style(self, [QssPaths.MODULE_TOOLBAR])
        for menu in (self.sort_menu, self.group_menu, *self.sort_menu.findChildren(QMenu)):
            menu.setObjectName("CardActionsMenu")
            ThemeManager.apply_module_style(menu, [QssPaths.POPUP])


class ListView(QObject):
    changed = pyqtSignal()
    # New cards built per timer tick. A card takes tens of milliseconds to build, so a page built in one
    # go froze the list; between ticks the user can scroll and click.
    CARDS_PER_TICK = 2
    TICK_MS = 16

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.choices = ListChoices()
        self.items = {}
        self.cards = {}
        self.headers = {}
        self.closed_groups = set()
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self._render_step)
        self._anchor_timer = QTimer(self)
        self._anchor_timer.setSingleShot(True)
        self._anchor_timer.timeout.connect(self._restore_anchor)
        self._anchor = None
        # The heading of the group at the top stays in sight while its cards scroll.
        self.sticky = None
        self._sticky_timer = QTimer(self)
        self._sticky_timer.setSingleShot(True)
        self._sticky_timer.timeout.connect(self.update_sticky)
        owner.scroll_area.verticalScrollBar().valueChanged.connect(self._scrolled)

    @property
    def all_collapsed(self):
        return bool(self.headers) and all(key in self.closed_groups for key in self.headers)

    def add_item(self, item, insert_at_top=False):
        key = str(item["id"])
        if key in self.items:
            return
        if insert_at_top:
            self.items = {key: item, **self.items}
        else:
            self.items[key] = item
        if not self._render_timer.isActive():
            self._render_timer.start(self.TICK_MS)

    def clear(self):
        self._render_timer.stop()
        self._anchor_timer.stop()
        self._anchor = None
        self._sticky_timer.stop()
        self._hide_sticky()
        for widget in (*self.cards.values(), *self.headers.values()):
            self.owner.feed_layout.removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        self.items.clear()
        self.cards.clear()
        self.headers.clear()

    def update_item(self, item):
        item_id = str(item["id"])
        if item_id not in self.items:
            return  # A late edit result must not resurrect a cleared feed.
        self.items[item_id] = dict(item)
        for key in [key for key in self.cards if key[1] == item_id]:
            card = self.cards.pop(key)
            self.owner.feed_layout.removeWidget(card)
            card.hide()
            card.deleteLater()
        self._render_timer.start(0)

    def set_choices(self, choices):
        if self.choices.group != choices.group:
            self.closed_groups.clear()
        self.choices = choices
        self.render(preserve_anchor=False)

    def set_groups_expanded(self, expanded):
        self.closed_groups = set() if expanded else set(self.headers)
        self.render(preserve_anchor=False)
        if expanded and self.owner._activated:
            self.owner._initial_autofill_tick()

    def _toggle_group(self, key):
        if key in self.closed_groups:
            self.closed_groups.remove(key)
        else:
            self.closed_groups.add(key)
        self.render(preserve_anchor=False)
        if key not in self.closed_groups and self.owner._activated:
            self.owner._initial_autofill_tick()

    def _render_step(self):
        """A timer tick: build at most CARDS_PER_TICK new cards; the next tick builds the rest."""
        self.render(new_card_budget=self.CARDS_PER_TICK)

    def render(self, preserve_anchor=True, new_card_budget=None):
        """Place the cards and headings in their groups and order.

        `new_card_budget` limits how many new cards this call builds; the records left without a card
        get one on the next timer tick. None builds them all (a regrouping or a direct call).
        """
        self._render_timer.stop()
        waiting = False
        owner = self.owner
        viewport = owner.scroll_area.viewport()
        self._anchor = None
        if preserve_anchor:
            for key, card in self.cards.items():
                y = card.mapTo(viewport, QPoint(0, 0)).y()
                if card.isVisible() and y + card.height() > 0 and y < viewport.height():
                    self._anchor = (key, y)
                    break
        previous_guard = owner._ignore_scroll_event
        owner._ignore_scroll_event = True
        try:
            groups = group_loaded_items(self.items.values(), self.choices, owner.lang_manager)
            old_cards, old_headers = dict(self.cards), dict(self.headers)
            self.cards, self.headers = {}, {}
            position = 1
            for group in groups:
                expanded = group.key not in self.closed_groups
                if self.choices.group != "none":
                    header = old_headers.pop(group.key, None)
                    if header is None:
                        header = GroupHeader(owner.feed_content)
                        header.clicked.connect(lambda _checked=False, key=group.key: self._toggle_group(key))
                    header.show_group(group_info(group))
                    header.setChecked(expanded)
                    self.headers[group.key] = header
                    if owner.feed_layout.indexOf(header) != position:
                        owner.feed_layout.insertWidget(position, header)
                    header.show()
                    position += 1
                for item in group.items:
                    key = (group.key, str(item["id"]))
                    card = old_cards.pop(key, None)
                    if card is None:
                        # Reuse an existing instance when the grouping changes.
                        reusable = next((old_key for old_key in old_cards if old_key[1] == key[1]), None)
                        if reusable is not None:
                            card = old_cards.pop(reusable)
                        elif new_card_budget is not None and new_card_budget <= 0:
                            waiting = True  # built on the next tick, in this same place
                            continue
                        else:
                            card = ModuleCardFactory.create_item_card(item, module_name=owner.module_key)
                            if new_card_budget is not None:
                                new_card_budget -= 1
                    self.cards[key] = card
                    card._item_update_handler = owner._on_list_item_updated
                    if owner.feed_layout.indexOf(card) != position:
                        owner.feed_layout.insertWidget(position, card)
                    card.setVisible(expanded)
                    position += 1
            for widget in (*old_cards.values(), *old_headers.values()):
                owner.feed_layout.removeWidget(widget)
                widget.hide()
                widget.deleteLater()
            owner.feed_layout.activate()
            if self._anchor is not None:
                self._anchor_timer.start(0)
        finally:
            owner._ignore_scroll_event = previous_guard
        if waiting:
            self._render_timer.start(self.TICK_MS)
        self._sticky_timer.start(0)  # once the headings have their new places
        self.changed.emit()

    def _restore_anchor(self):
        if self._anchor is None:
            return
        key, old_y = self._anchor
        self._anchor = None
        card = self.cards.get(key)
        if card is None or not card.isVisible():
            return
        owner = self.owner
        previous_guard = owner._ignore_scroll_event
        owner._ignore_scroll_event = True
        try:
            y = card.mapTo(owner.scroll_area.viewport(), QPoint(0, 0)).y()
            bar = owner.scroll_area.verticalScrollBar()
            bar.setValue(bar.value() + y - old_y)
        finally:
            owner._ignore_scroll_event = previous_guard

    # --- the heading that stays at the top -----------------------------------------
    def _scrolled(self, _value: int) -> None:
        self.update_sticky()

    def update_sticky(self) -> None:
        """Show over the list the heading whose group is scrolled past its own heading."""
        area = self.owner.scroll_area
        at = area.verticalScrollBar().value()
        above = [(header.y(), key) for key, header in self.headers.items() if header.y() < at]
        if not above:
            self._hide_sticky()
            return
        key = max(above, key=lambda found: found[0])[1]
        source = self.headers[key]
        if self.sticky is None:
            self.sticky = GroupHeader(area.viewport())
            self.sticky.clicked.connect(self._close_from_sticky)
        self.sticky.show_group(source.info)
        self.sticky.setChecked(source.isChecked())
        self.sticky.backdrop = QColor("#1f262d" if ThemeManager.effective_theme() == "dark" else "#f5f7f9")
        self.sticky.setGeometry(source.x(), 0, source.width(), source.height())
        self.sticky.show()
        self.sticky.raise_()

    def _hide_sticky(self) -> None:
        if self.sticky is not None:
            self.sticky.hide()

    def _close_from_sticky(self, _checked: bool = False) -> None:
        """Close the group and bring its heading to the top, where the user clicked."""
        key = self.sticky.info.key
        self._toggle_group(key)
        header = self.headers.get(key)
        if header is not None:
            self.owner.scroll_area.verticalScrollBar().setValue(header.y())

    def retheme(self):
        for header in self.headers.values():
            header.retheme()
        if self.sticky is not None:
            self.update_sticky()
