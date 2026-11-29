"""The toolbar of a list module: its filters, its sort and group menus, its graph and numbers and its
own buttons. Where each stands and how wide it is depends on the toolbar's width (toolbar_layouts.py)."""

from typing import List, Optional

from qgis.PyQt.QtCore import QPoint, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..constants.file_paths import QssPaths
from ..languages.language_manager import LanguageManager
from ..languages.translation_keys import TranslationKeys
from .theme_manager import ThemeManager, styleExtras, ThemeShadowColors, AlphaLevel
from .toolbar_layouts import BUTTON, LAYOUTS, ROW, ToolbarLayout, layout_key

MINIMUM_WIDTH = 300
_ANY_WIDTH = 16777215
_STYLES = (QssPaths.MAIN, QssPaths.BUTTONS, QssPaths.COMBOBOX, QssPaths.MODULE_TOOLBAR)


class _FilterPopup(QFrame):
    """The filter box under its button, in a narrow window."""

    closed = pyqtSignal()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt override
        self.closed.emit()
        super().hideEvent(event)


class ModuleToolbarArea(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ToolbarArea")
        # The module may be narrower than the wide arrangement asks for; the arrangement then changes.
        self.setMinimumWidth(MINIMUM_WIDTH)
        lang = LanguageManager()
        self._lang = lang
        self.layout_key = ""

        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(2, 2, 2, 2)
        self._column.setSpacing(4)

        # The filter box: the filters and their refresh and clear buttons.
        self._left = QWidget(self)
        self._left.setObjectName("ToolbarLeft")
        self._left.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        left_row = QHBoxLayout(self._left)
        left_row.setContentsMargins(2, 2, 2, 2)
        left_row.setSpacing(2)
        self._left_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self._left_layout.setSpacing(0)
        left_row.addLayout(self._left_layout)
        self._left_widgets: List[QWidget] = []
        self._refresh_widget: Optional[QWidget] = None
        self._left.hide()

        self._filter_button = QPushButton(self)
        self._filter_button.setObjectName("ToolbarFilterButton")
        self._filter_button.setAutoDefault(False)
        self._filter_button.clicked.connect(self._open_filters)
        self._filter_button.hide()
        self._filter_popup: Optional[_FilterPopup] = None

        self._view: Optional[QWidget] = None  # the sort and group menus
        self._view_button = QPushButton(f"{lang.translate(TranslationKeys.LIST_VIEW)} ▾", self)
        self._view_button.setObjectName("ToolbarViewButton")
        self._view_button.setAutoDefault(False)
        self._view_button.clicked.connect(self._open_view_menu)
        self._view_button.hide()
        self._view_menu: Optional[QMenu] = None

        self._indicator: Optional[QWidget] = None

        # Right slot container
        self._right = QWidget(self)
        self._right.setObjectName("ToolbarRight")
        self._right_layout = QHBoxLayout(self._right)
        self._right_layout.setContentsMargins(0, 0, 0, 0)
        self._right_layout.setSpacing(2)
        self._right_buttons: list = []  # (button, full text, short text)

        self.retheme()
        styleExtras.apply_chip_shadow(
            self._left,
            blur_radius=10,
            x_offset=1,
            y_offset=2,
            color=ThemeShadowColors.BLUE,
            alpha_level=AlphaLevel.MEDIUM,
        )
        self.arrange("L")

    # --- the parts -----------------------------------------------------------------------
    def add_left(self, widget: QWidget) -> None:
        """A filter."""
        if widget is None:
            return
        widget.setParent(self._left)
        self._left_widgets.append(widget)
        self._left_layout.addWidget(widget)
        widget.show()
        self.arrange(self.layout_key)

    def add_right(self, widget: QWidget, short_text: str = "") -> None:
        """A button of the module; `short_text` replaces its text where there is little room."""
        if widget is None:
            return
        if short_text:
            self._right_buttons.append((widget, widget.text(), short_text))
        self._right_layout.addWidget(widget)
        self.arrange(self.layout_key)

    def set_indicator(self, widget: QWidget) -> None:
        """The module's graph and numbers, before the right-hand buttons."""
        self._indicator = widget
        widget.setParent(self)
        self.arrange(self.layout_key)

    def add_after_filters(self, widget: QWidget) -> None:
        """The sort and group menus (ListControls), beside the filter box."""
        if widget is None:
            return
        self._view = widget
        widget.setParent(self)
        menu = QMenu(self._view_button)
        for sub, key in ((widget.sort_menu, TranslationKeys.LIST_SORT), (widget.group_menu, TranslationKeys.LIST_GROUP)):
            sub.setTitle(self._lang.translate(key))
            menu.addMenu(sub)
        ThemeManager.apply_module_style(menu, [QssPaths.POPUP])
        self._view_menu = menu
        self.arrange(self.layout_key)

    def set_refresh_widget(self, widget: QWidget) -> None:
        """Place filter actions inside the filter box."""
        self.clear_refresh()
        if widget is not None:
            widget.setParent(self._left)
            widget.setObjectName(widget.objectName() or "FilterActionsContainer")
            widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            self._refresh_widget = widget
            self._left.layout().addWidget(widget, 0, Qt.AlignmentFlag.AlignTop)
            widget.show()
            self.arrange(self.layout_key)

    def clear_refresh(self) -> None:
        widget = self._refresh_widget
        if widget is None:
            return
        self._refresh_widget = None
        widget.setParent(None)
        widget.deleteLater()

    # --- the arrangement -----------------------------------------------------------------
    def arrange(self, key: str) -> None:
        """Place and size the parts as the width class `key` has them."""
        self.layout_key = key = key or "L"
        layout: ToolbarLayout = LAYOUTS[key]
        if self._filter_popup is not None:
            self._filter_popup.close()
        self._empty(self._column)
        top = Qt.AlignmentFlag.AlignTop
        first = QHBoxLayout()
        first.setSpacing(8)
        self._column.addLayout(first)

        self._left_layout.setDirection(
            QBoxLayout.Direction.LeftToRight if layout.filters == ROW else QBoxLayout.Direction.TopToBottom)
        for widget in self._left_widgets:
            self._fit_filter(widget, layout.filter_width)
        has_filters = bool(self._left_widgets) or self._refresh_widget is not None
        self._place(first, self._left, has_filters and layout.filters != BUTTON, top)
        self._place(first, self._filter_button, has_filters and layout.filters == BUTTON, top)
        self.update_filter_count()

        if self._view is not None:
            if layout.view != BUTTON:
                self._view.layout().setDirection(
                    QBoxLayout.Direction.LeftToRight if layout.view == ROW else QBoxLayout.Direction.TopToBottom)
            self._place(first, self._view, layout.view != BUTTON, top)
        self._place(first, self._view_button, self._view is not None and layout.view == BUTTON, top)
        first.addStretch(1)

        if self._indicator is not None:
            self._indicator.set_widths(layout.graph_width, layout.summary_width)
            if not layout.numbers_below:
                self._place(first, self._indicator, True, top)
        for button, full, short in self._right_buttons:
            button.setText(short if layout.short_buttons else full)
            button.setToolTip(full if layout.short_buttons else "")
        self._place(first, self._right, self._right_layout.count() > 0, top)
        if self._indicator is not None and layout.numbers_below:
            second = QHBoxLayout()
            self._column.addLayout(second)
            self._place(second, self._indicator, True, top)
            second.addStretch(1)
        self.updateGeometry()

    @staticmethod
    def _place(row, widget: QWidget, shown: bool, alignment) -> None:
        if shown:
            row.addWidget(widget, 0, alignment)
            widget.show()
            widget.updateGeometry()  # a part resized while hidden must be measured again
        elif widget.parentWidget() is not None:
            widget.hide()

    def _empty(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.layout() is not None:
                self._empty(item.layout())
                item.layout().deleteLater()

    @staticmethod
    def _fit_filter(widget: QWidget, width: int) -> None:
        selector = getattr(widget, "selector", None)
        if selector is not None:  # the status select keeps a width of its own otherwise
            selector.setMinimumWidth(0)
            selector.setMaximumWidth(_ANY_WIDTH)
        for label in widget.findChildren(QLabel):
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        widget.setFixedWidth(width)

    # --- the narrow window's buttons -------------------------------------------------------
    def update_filter_count(self) -> None:
        """The filters button says how many values are chosen."""
        count = 0
        for widget in self._left_widgets:
            selected = getattr(widget, "selected_ids", None)
            count += len(selected()) if callable(selected) else 0
        name = self._lang.translate(TranslationKeys.LIST_FILTERS)
        self._filter_button.setText(f"{name} · {count} ▾" if count else f"{name} ▾")

    def _open_filters(self, _checked: bool = False) -> None:
        popup = _FilterPopup(self, Qt.WindowType.Popup)
        popup.setObjectName("ToolbarArea")
        ThemeManager.apply_module_style(popup, list(_STYLES))
        column = QVBoxLayout(popup)
        column.setContentsMargins(4, 4, 4, 4)
        column.addWidget(self._left)
        self._left.show()
        popup.closed.connect(self._take_filters_back)
        self._filter_popup = popup
        popup.move(self._filter_button.mapToGlobal(QPoint(0, self._filter_button.height() + 2)))
        popup.show()

    def _take_filters_back(self) -> None:
        popup, self._filter_popup = self._filter_popup, None
        if popup is None:
            return
        self._left.hide()
        self._left.setParent(self)  # the popup must not take the filters with it
        popup.deleteLater()
        self.update_filter_count()

    def _open_view_menu(self, _checked: bool = False) -> None:
        if self._view_menu is not None:
            self._view_menu.popup(self._view_button.mapToGlobal(QPoint(0, self._view_button.height())))

    def retheme(self) -> None:
        """Re-apply toolbar QSS."""
        ThemeManager.apply_module_style(self, list(_STYLES))
        if self._view_menu is not None:
            ThemeManager.apply_module_style(self._view_menu, [QssPaths.POPUP])

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        super().resizeEvent(event)
        key = layout_key(event.size().width(), self.layout_key)
        if key != self.layout_key:
            self.arrange(key)
