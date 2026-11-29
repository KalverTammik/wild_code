"""The panel at the top right of the map: the unified search and three actions on one line, collapsible
to a single button. The settings decide whether it has the search, the actions or both."""
from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import QEvent, QPoint, QSize, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QColor, QIcon, QKeySequence
from qgis.PyQt.QtWidgets import QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLineEdit, QToolButton

try:
    from qgis.PyQt.QtGui import QShortcut
except ImportError:  # Qt5 has it among the widgets
    from qgis.PyQt.QtWidgets import QShortcut

from ..constants.file_paths import QssPaths
from ..constants.module_icons import IconNames
from ..languages.translation_keys import TranslationKeys as K
from ..Logs.python_fail_logger import PythonFailLogger
from ..utils.search.UnifiedSearchController import UnifiedSearchController
from ..utils.settings_service import SettingsService
from ..widgets.SearchResultsWidget import SearchResultsWidget
from . import map_canvas_actions as actions
from . import map_canvas_icons as icons
from .map_canvas_glass_overlay import MapCanvasGlassOverlayBase
from .map_pending_works_counter import PendingWorksCounter
from .map_tools.module_identify_tool import ModuleIdentifyToolController
from .theme_manager import ThemeManager, is_dark

SHORTCUT = "Ctrl+Shift+K"  # Ctrl+K is the QGIS locator
FIELD_WIDTH = 287
BUTTON = 31
_GLYPH = 17
_MINIMUM_QUERY = 3
# room around the surface for its shadow
_SIDE, _TOP, _BOTTOM = 12, 8, 17
# the icon colours; the other colours are in MapCanvasPanel.qss
_INK = {False: ("#1c3446", "#708391"), True: ("#e6eef3", "#93a6b3")}
_SHADOW = QColor(0, 20, 35, 176)


class MapCanvasPanel(MapCanvasGlassOverlayBase):
    resultClicked = pyqtSignal(str, str, str)

    START_Y = -70

    def __init__(self, *, parent=None) -> None:
        super().__init__(object_name="MapCanvasPanel", parent=parent)
        settings = SettingsService()
        self._search_on = settings.map_canvas_search_bar_enabled()
        self._actions_on = settings.map_canvas_glass_action_bar_enabled()
        self._collapsed = settings.map_canvas_panel_collapsed()
        self._pending = 0
        self._active_token = None
        self._activated = True
        self._search_results: Optional[SearchResultsWidget] = None

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self._perform_search)
        self._tool_timer = QTimer(self)  # a new map tool is in place only after its signal
        self._tool_timer.setSingleShot(True)
        self._tool_timer.timeout.connect(self._sync_identify)

        self.search_controller = UnifiedSearchController(self)
        self.search_controller.searchSucceeded.connect(self._on_search_success)
        self.search_controller.searchFailed.connect(self._on_search_error)
        self.search_controller.searchStatus.connect(self._on_search_status)
        self.resultClicked.connect(self._open_result_in_plugin)
        self.pending_counter = PendingWorksCounter(self)
        self.pending_counter.counted.connect(self.show_pending_count)

        self._finish_init()
        if self._canvas is not None:
            self._canvas.mapToolSet.connect(self._on_map_tool_set)
        if self._actions_on:
            self.pending_counter.schedule()

    # --- building ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(_SIDE, _TOP, _SIDE, _BOTTOM)
        root.setSpacing(0)

        self.surface = self._new_surface()
        row = QHBoxLayout(self.surface)
        row.setContentsMargins(6, 6, 6, 6)
        row.setSpacing(4)
        self._build_field(row)
        self._line = QFrame(self.surface)
        self._line.setObjectName("MapCanvasPanelLine")
        self._line.setFixedSize(1, round(BUTTON * 0.7))
        row.addSpacing(3)
        row.addWidget(self._line)
        row.addSpacing(3)
        self.new_work_button = self._new_button(K.WORKS_CREATE_ON_MAP_BUTTON, row)
        self.new_work_button.clicked.connect(lambda _checked=False: actions.start_new_work(self))
        self.identify_button = self._new_button(K.MAP_IDENTIFY_BUTTON, row)
        self.identify_button.setCheckable(True)  # stays down while its map tool is active
        self.identify_button.clicked.connect(self._toggle_identify)
        self.pending_button = self._new_button(K.WORKS_PENDING_GIS_ACTION, row)
        self.pending_button.clicked.connect(self._review_pending)
        self.pending_badge = QLabel(self.pending_button)
        self.pending_badge.setObjectName("MapCanvasPanelBadge")
        self.pending_badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.pending_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pending_badge.hide()
        self.collapse_button = self._new_button(K.MAP_PANEL_COLLAPSE, row)
        self.collapse_button.setProperty("narrow", True)
        self.collapse_button.clicked.connect(lambda _checked=False: self.set_collapsed(True))
        root.addWidget(self.surface)

        self.closed_surface = self._new_surface()
        holder = QHBoxLayout(self.closed_surface)
        holder.setContentsMargins(5, 5, 5, 5)
        self.open_button = self._new_button(K.MAP_PANEL_OPEN, holder)
        self.open_button.setIcon(QIcon(IconNames.get_icon(IconNames.KAVITRO_ICON)))
        self.open_button.setIconSize(QSize(round(BUTTON * 0.74), round(BUTTON * 0.74)))
        self.open_button.clicked.connect(lambda _checked=False: self.set_collapsed(False))
        root.addWidget(self.closed_surface)

        self.shortcut = QShortcut(QKeySequence(SHORTCUT), self)
        self.shortcut.activated.connect(self.focus_search)
        self.retheme()
        self._apply_parts()

    def _new_surface(self) -> QFrame:
        surface = QFrame(self)
        surface.setObjectName("MapCanvasPanelSurface")
        shadow = QGraphicsDropShadowEffect(surface)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 5)
        shadow.setColor(_SHADOW)
        surface.setGraphicsEffect(shadow)
        return surface

    def _new_button(self, tooltip_key: str, row: QHBoxLayout) -> QToolButton:
        button = QToolButton(row.parentWidget())
        button.setObjectName("MapCanvasPanelButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        tip = self._lang.translate(tooltip_key)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.setIconSize(QSize(_GLYPH, _GLYPH))
        row.addWidget(button)
        return button

    def _build_field(self, row: QHBoxLayout) -> None:
        self.field = QFrame(self.surface)
        self.field.setObjectName("MapCanvasPanelField")
        self.field.setFixedSize(FIELD_WIDTH, BUTTON)
        inner = QHBoxLayout(self.field)
        inner.setContentsMargins(9, 0, 4, 0)
        inner.setSpacing(7)
        self._glass = QLabel(self.field)
        inner.addWidget(self._glass)
        self.search_edit = QLineEdit(self.field)
        self.search_edit.setObjectName("MapCanvasPanelEdit")
        self.search_edit.setPlaceholderText(
            f"{self._lang.translate(K.SEARCH_PLACEHOLDER)}  ({SHORTCUT})")
        self.search_edit.setToolTip(self._lang.translate(K.SEARCH_TOOLTIP))
        self.search_edit.textChanged.connect(self._on_search_text_changed)
        self.search_edit.returnPressed.connect(self._perform_search)
        self.search_edit.installEventFilter(self)
        inner.addWidget(self.search_edit, 1)
        self.clear_button = QToolButton(self.field)
        self.clear_button.setObjectName("MapCanvasPanelClear")
        self.clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_button.setToolTip(self._lang.translate(K.SEARCH_CLEAR))
        self.clear_button.setIconSize(QSize(12, 12))
        self.clear_button.clicked.connect(self.search_edit.clear)
        policy = self.clear_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.clear_button.setSizePolicy(policy)
        self.clear_button.hide()
        inner.addWidget(self.clear_button)
        row.addWidget(self.field)

    def retheme(self) -> None:
        ThemeManager.apply_module_style(self, [QssPaths.MAP_CANVAS_PANEL])
        ink, faint = _INK[is_dark(ThemeManager.effective_theme())]
        self._glass.setPixmap(icons.line_pixmap(icons.SEARCH, faint, 15))
        self.clear_button.setIcon(icons.line_icon(icons.CLEAR, faint, 12))
        self.collapse_button.setIcon(icons.line_icon(icons.COLLAPSE, faint, 14))
        self.collapse_button.setIconSize(QSize(14, 14))
        for button, name in ((self.new_work_button, icons.NEW_WORK), (self.identify_button, icons.IDENTIFY),
                             (self.pending_button, icons.UNLINKED)):
            button.setIcon(icons.line_icon(name, ink, _GLYPH, "#ffffff"))
        palette = self.search_edit.palette()
        palette.setColor(palette.ColorRole.PlaceholderText, QColor(faint))
        self.search_edit.setPalette(palette)
        if self._search_results is not None:
            self._search_results.retheme_search_results()

    # --- parts, size and place -------------------------------------------------------
    def set_parts(self, *, search: bool, actions_on: bool) -> None:
        if (search, actions_on) == (self._search_on, self._actions_on):
            return
        self._search_on, self._actions_on = search, actions_on
        if not search:
            self.search_edit.clear()
        if actions_on:
            self.pending_counter.schedule()
        self._apply_parts()

    def set_collapsed(self, collapsed: bool) -> None:
        self._collapsed = collapsed
        SettingsService().map_canvas_panel_collapsed(collapsed)
        if collapsed:
            self._hide_results()
        self._apply_parts()

    def _apply_parts(self) -> None:
        self.surface.setVisible(not self._collapsed)
        self.closed_surface.setVisible(self._collapsed)
        self.field.setVisible(self._search_on)
        self._line.setVisible(self._search_on and self._actions_on)
        for button in (self.new_work_button, self.identify_button, self.pending_button):
            button.setVisible(self._actions_on)
        self.shortcut.setEnabled(self._search_on)
        self._fit()

    def _fit(self) -> None:
        for surface in (self.surface, self.closed_surface):
            surface.layout().invalidate()
            surface.updateGeometry()  # the outer layout keeps the surface's old size otherwise
        self.layout().invalidate()
        self.layout().activate()
        self.setFixedSize(self.layout().sizeHint())
        if self.isVisible():
            self.move(self._target_pos())

    def _target_pos(self) -> QPoint:
        right, top = self.TARGET_MARGIN.x() - _SIDE, self.TARGET_MARGIN.y() - _TOP
        if self._canvas is not None:
            return QPoint(max(0, self._canvas.width() - self.width() - right), top)
        screen = self.screen()
        if screen is None:
            return self.TARGET_MARGIN
        geometry = screen.availableGeometry()
        return QPoint(geometry.right() - self.width() - right, geometry.top() + top)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt override
        if watched is getattr(self, "search_edit", None):
            kind = event.type()
            if kind in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
                self.field.setProperty("focused", kind == QEvent.Type.FocusIn)
                self.field.style().unpolish(self.field)
                self.field.style().polish(self.field)
            elif kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
                self.search_edit.clear()
                return True
        return super().eventFilter(watched, event)

    # --- the actions -------------------------------------------------------------------
    def show_pending_count(self, count: int) -> None:
        self._pending = count
        tip = self._lang.translate(K.WORKS_PENDING_GIS_ACTION)
        self.pending_button.setToolTip(f"{tip} ({count})" if count else tip)
        self.pending_badge.setText("99+" if count > 99 else str(count))
        width = max(15, 7 * len(self.pending_badge.text()) + 8)
        self.pending_badge.setFixedSize(width, 15)
        self.pending_badge.move(BUTTON - width + 1, 0)
        self.pending_badge.setVisible(count > 0)

    def _review_pending(self, _checked: bool = False) -> None:
        actions.review_pending_gis_works(self, self.pending_button)
        self.pending_counter.schedule()

    def _toggle_identify(self, checked: bool = False) -> None:
        if not checked:
            ModuleIdentifyToolController.cancel_active()
            return
        self.identify_button.setChecked(actions.start_identify(self))

    def _on_map_tool_set(self, *_tools) -> None:
        self._tool_timer.start(0)

    def _sync_identify(self) -> None:
        tool = self._canvas.mapTool() if self._canvas is not None else None
        self.identify_button.setChecked(ModuleIdentifyToolController.owns_tool(tool))

    # --- the search --------------------------------------------------------------------
    @property
    def search_results_widget(self) -> SearchResultsWidget:
        if self._search_results is None:
            self._search_results = SearchResultsWidget(self)
            self._search_results.set_glass_mode(True)
            self._search_results.anchor = self.surface  # as wide as the panel and right under it
            self._search_results.setVisible(False)
            self._search_results.resultClicked.connect(self.resultClicked.emit)
        return self._search_results

    def focus_search(self) -> None:
        if not self._search_on:
            return
        if self._collapsed:
            self.set_collapsed(False)
        self.search_edit.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.search_edit.selectAll()

    def is_token_active(self, token) -> bool:
        if token is None:
            return True
        return bool(self._activated) and token == self._active_token

    def _hide_results(self) -> None:
        if self._search_results is not None:
            self._search_results.hide_results()

    def _on_search_text_changed(self, text: str) -> None:
        self.clear_button.setVisible(bool(text))
        if len(str(text or "").strip()) < _MINIMUM_QUERY:
            self._hide_results()
            self._search_timer.stop()
            self.search_controller.invalidate()
            return
        self._search_timer.start(500)

    def _perform_search(self) -> None:
        query = self.search_edit.text().strip()
        if len(query) < _MINIMUM_QUERY:
            self._hide_results()
            return
        self.search_controller.search(query)

    def _on_search_status(self, message: str) -> None:
        self.search_results_widget.show_status_message(message, self.search_edit)

    def _on_search_success(self, search_data) -> None:
        if search_data and any(module.get("total", 0) > 0 for module in search_data):
            self.search_results_widget.show_results(search_data, self.search_edit)
        else:
            self.search_results_widget.show_no_results(self.search_edit.text().strip(), self.search_edit)

    def _on_search_error(self, message: str) -> None:
        self.search_results_widget.show_status_message(message, self.search_edit, is_error=True)

    def _open_result_in_plugin(self, module: str, item_id: str, title: str) -> None:
        try:
            from ..dialog import PluginDialog
            from .search_result_router import SearchUIController

            SearchUIController.handle_search_result(PluginDialog.get_instance(), module, item_id, title)
        except Exception as exc:
            # Signal slot calling project code: stays broad, but the click must leave a trace.
            PythonFailLogger.log_exception(exc, module="map", event="map_search_result_open_failed")
            # Deferred: the results popup hides itself right after emitting the click.
            QTimer.singleShot(0, self._show_result_open_failed)

    def _show_result_open_failed(self) -> None:
        try:
            self.search_results_widget.show_status_message(
                self._lang.translate(K.SEARCH_RESULT_OPEN_FAILED),
                self.search_edit,
                is_error=True,
            )
        except RuntimeError:  # panel closed before the deferred message ran
            pass

    # --- one panel per session -------------------------------------------------------
    @classmethod
    def sync(cls, *, search: bool, actions_on: bool) -> None:
        """Show the panel with these parts, or close it when it would have none."""
        if not (search or actions_on):
            cls.close_active()
            return
        cls.show_for_session(on_ready=lambda panel: panel.set_parts(search=search, actions_on=actions_on))

    @classmethod
    def sync_with_settings(cls) -> None:
        settings = SettingsService()
        cls.sync(search=settings.map_canvas_search_bar_enabled(),
                 actions_on=settings.map_canvas_glass_action_bar_enabled())

    @classmethod
    def retheme_active(cls) -> None:
        if cls._active_instance is None:
            return
        try:
            cls._active_instance.retheme()
        except RuntimeError:  # overlay already deleted
            cls._active_instance = None

    @classmethod
    def close_active(cls) -> None:
        if cls._active_instance is not None:
            try:
                cls._active_instance._hide_results()
            except RuntimeError:  # results widget already deleted
                pass
        super().close_active()
