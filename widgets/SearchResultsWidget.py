from qgis.PyQt.QtWidgets import QDialog, QVBoxLayout, QListWidget, QListWidgetItem, QPushButton, QHBoxLayout, QApplication, QFrame
from qgis.PyQt.QtCore import Qt, pyqtSignal, QPoint, QEvent, QTimer
from qgis.PyQt.QtGui import QColor, QFont
from ..ui.theme_manager import ThemeManager, styleExtras, ThemeShadowColors
from ..constants.button_props import ButtonVariant
from ..constants.file_paths import QssPaths
from ..languages.language_manager import LanguageManager
from ..languages.translation_keys import TranslationKeys
from ..utils.qt_events import global_pos

class SearchResultsWidget(QDialog):
    """
    Widget for displaying search results in a dropdown list below the search field.
    Groups results by module type with expandable sections.
    """
    resultClicked = pyqtSignal(str, str, str)  # module, id, title

    def __init__(self, parent=None):
        super().__init__(parent)
        # Use QDialog with translucent background for better popup control
        # Use ToolTip type to avoid stealing focus, but still float above
        self.setWindowFlags(
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
            )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)  # Enable translucent background
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)  # Keep focus on search field
        self.setModal(False)  # Non-modal dialog
        self.setObjectName("searchResultsWidget")
        self.setProperty("mapCanvasGlass", False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Never accept focus
        # Track expanded state for each module type

        self.expanded_modules = set()
        self._search_field = None  # the field the popup was last shown under
        self.anchor = None  # a widget to be as wide as and open under, instead of the field

        # Main layout
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(0)

        self.popup_frame = QFrame(self)
        self.popup_frame.setObjectName("SearchResultsGlassFrame")
        self.popup_frame.setProperty("mapCanvasGlass", False)
        layout = QVBoxLayout(self.popup_frame)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.setSpacing(4)

        # Header layout with close button
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(0)

        # Spacer to push close button to the right
        header_layout.addStretch()

        # Close button
        self.close_button = QPushButton("×")
        self.close_button.setObjectName("searchResultsCloseButton")
        self.close_button.setProperty("mapCanvasGlass", False)
        self.close_button.setProperty("variant", ButtonVariant.ICON)
        self.close_button.setProperty("iconRole", "close")
        self.close_button.setFixedSize(24, 24)
        self.close_button.setToolTip(LanguageManager().translate(TranslationKeys.SEARCH_RESULTS_WIDGET_CLOSE_TOOLTIP))
        self.close_button.clicked.connect(self.hide_results)
        header_layout.addWidget(self.close_button)

        layout.addLayout(header_layout)

        # Results list
        self.resultsList = QListWidget()
        self.resultsList.setObjectName("searchResultsList")
        self.resultsList.setProperty("mapCanvasGlass", False)
        self.resultsList.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.resultsList.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.resultsList.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.resultsList.setMouseTracking(True)
        self.resultsList.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        styleExtras.apply_chip_shadow(
            element=self.resultsList,
            blur_radius=16,
            x_offset=1,
            y_offset=2,
            color=ThemeShadowColors.BLUE,
            alpha_level='medium',
        )
        self.resultsList.itemClicked.connect(self._on_item_clicked)

        layout.addWidget(self.resultsList)
        root_layout.addWidget(self.popup_frame)
        # This prevents crashes during early initialization
        self._event_filter_installed = False
        self._focus_connection_made = False

        # Hide initially
        self.hide()

        # Apply ThemeManager styling for consistent appearance
        self.retheme_search_results()

    def set_glass_mode(self, enabled: bool) -> None:
        enabled = bool(enabled)
        for widget in (self, self.popup_frame, self.close_button, self.resultsList):
            widget.setProperty("mapCanvasGlass", enabled)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()
        if enabled:
            # The panel's field has its own cross, which also closes the list.
            self.close_button.hide()
            # On the see-through list the shadow would be cast by every letter and blur the text.
            self.resultsList.setGraphicsEffect(None)

    def _setup_application_connections(self):
        """Safely setup QApplication event filter and focus connections."""
        if self._event_filter_installed and self._focus_connection_made:
            return

        app = QApplication.instance()
        if app is None:
            return

        if not self._event_filter_installed:
            app.installEventFilter(self)
            self._event_filter_installed = True

        if not self._focus_connection_made:
            app.focusChanged.connect(self._on_application_focus_changed)
            self._focus_connection_made = True

    def show_results(self, results, search_field):
        """
        Show search results below the search field, grouped by module type.

        Args:
            results: Raw search data from API with module types and hits
            search_field: The QLineEdit widget to position below
        """
        self.expanded_modules.clear()
        if not results:
            self.hide()
            return

        self._results = results
        self._render_results(search_field)

    def _render_results(self, search_field):
        """List the current results, each group cut to its first five unless expanded."""
        # Ensure widget is visible (in case it was manually closed)
        self.ensure_visible()

        # Setup application connections safely (only when first shown)
        self._setup_application_connections()

        # Clear previous results
        self.resultsList.clear()

        # Group results by module type and display
        for module_data in self._results:
            module_type = module_data.get("type", "")
            total_hits = module_data.get("total", 0)
            hits = module_data.get("hits", [])

            if total_hits == 0:
                continue


            # Add module header
            header_item = QListWidgetItem()
            header_text = f"{LanguageManager().translate_module_name(module_type)} ({total_hits})"
            header_item.setText(header_text)
            header_item.setData(Qt.ItemDataRole.UserRole, {"type": "header", "module": module_type})

            # Style header
            font = header_item.font()
            font.setBold(True)
            font.setPointSize(font.pointSize() + 1)
            header_item.setFont(font)
            # Color styling handled via stylesheet; keep widget data clean

            self.resultsList.addItem(header_item)

            # Add results (limited to 5 initially, or all if expanded)
            is_expanded = module_type in self.expanded_modules
            display_hits = hits if is_expanded else hits[:5]

            for hit in display_hits:
                result_item = QListWidgetItem()
                title = hit.get("title", "").replace("\n", " ")
                result_item.setText(f"  {title}")
                result_item.setData(Qt.ItemDataRole.UserRole, {
                    "type": "result",
                    "module": module_type,
                    "id": hit.get("id", ""),
                    "title": hit.get("title", "")
                })
                self.resultsList.addItem(result_item)

            # Add "show more" if there are more results
            if not is_expanded and len(hits) > 5:
                more_item = QListWidgetItem()
                more_item.setText(LanguageManager().translate(TranslationKeys.SEARCH_SHOW_MORE).format(count=len(hits) - 5))
                more_item.setData(Qt.ItemDataRole.UserRole, {"type": "show_more", "module": module_type})
                more_item.setForeground(QColor("#666666"))
                more_font = QFont("Arial", 9)
                more_font.setItalic(True)
                more_item.setFont(more_font)
                self.resultsList.addItem(more_item)

        # Position below search field with increased width
        if search_field:
            self.set_size(search_field)
        self._refocus_search_field(search_field)

        self.resultsList.viewport().repaint()
        self.show()
        self.raise_()

        # log_debug(f"[DEBUG] SearchResultsWidget shown at position: {self.pos()}, visible: {self.isVisible()}")

    def show_no_results(self, search_term, search_field):
        """
        Show a "no results found" message.

        Args:
            search_term: The search term that returned no results
            search_field: The QLineEdit widget to position below
        """

        # Ensure widget is visible (in case it was manually closed)
        self.expanded_modules.clear()
        self.ensure_visible()

        # Setup application connections safely (only when first shown)
        self._setup_application_connections()

        # Clear previous results
        self.resultsList.clear()

        # Add "no results" message
        no_results_item = QListWidgetItem()
        template = LanguageManager().translate(TranslationKeys.SEARCH_NO_RESULTS)
        try:
            message = template.format(term=search_term)
        except (KeyError, IndexError, ValueError):
            message = template
        no_results_item.setText(message)
        no_results_item.setFlags(no_results_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)  # Make it non-selectable
        self.resultsList.addItem(no_results_item)

        # Position below search field
        if search_field:
            self.set_size(search_field)
        self._refocus_search_field(search_field)

        self.show()
        self.raise_()

    def show_status_message(self, message: str, search_field, *, is_error: bool = False):
        """Display a transient status/error message in the results popup."""
        self.expanded_modules.clear()
        self.ensure_visible()
        self._setup_application_connections()

        status_item = None
        if self.resultsList.count() == 1:
            candidate = self.resultsList.item(0)
            if candidate and candidate.data(Qt.ItemDataRole.UserRole) == "status_message":
                status_item = candidate

        if status_item is None:
            self.resultsList.clear()
            status_item = QListWidgetItem()
            status_item.setData(Qt.ItemDataRole.UserRole, "status_message")
            status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.resultsList.addItem(status_item)

        color = "#b3261e" if is_error else "#666666"
        status_item.setText(message)
        status_item.setForeground(QColor(color))

        if search_field:
            self.set_size(search_field)

        self.resultsList.viewport().repaint()
        if not self.isVisible():
            self.show()
            self.raise_()
        self._refocus_search_field(search_field)

    def keyPressEvent(self, event):
        """Handle key press events, specifically ESC to close."""
        if event.key() == Qt.Key.Key_Escape:
            self.hide_results()
            event.accept()  # Accept the event to prevent propagation
            return  # Don't call super() to prevent further processing
        else:
            super().keyPressEvent(event)

    def eventFilter(self, obj, event):
        """Filter events to detect clicks outside the dialog, but never take focus."""
        if not self._event_filter_installed:
            return False

        if event.type() == QEvent.Type.MouseButtonPress and self.isVisible():
            # Only hide if click is outside this widget
            position = global_pos(event)
            if self._is_on_anchor(position):
                return False  # a click on the panel that holds the field works as usual
            if not self.geometry().contains(position):
                widget_at_pos = QApplication.widgetAt(position)
                if widget_at_pos is None or not self.isAncestorOf(widget_at_pos):
                    self.hide_results()
                    return True
        # Never take focus, never respond to keyboard events
        if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut, QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            return False
        return False

    def _is_on_anchor(self, position) -> bool:
        anchor = self.anchor
        return anchor is not None and anchor.isVisible() and anchor.rect().contains(anchor.mapFromGlobal(position))

    def _on_application_focus_changed(self, old, new):
        """Handle application focus changes to close dialog when switching away from QGIS."""
        if not self._focus_connection_made:
            return

        if self.isVisible() and new is None:
            self.hide_results()
        elif self.isVisible() and new is not None:
            # If focus moves to the search field, do not hide
            if new == self._search_field:
                return
            self.hide_results()

    def _on_item_clicked(self, item):
        """Handle result item click."""
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        item_type = data.get("type", "")

        if item_type == "result":
            # Regular result item - emit signal
            module = data.get('module', '')
            item_id = data.get('id', '')
            title = data.get('title', '')
            self.resultClicked.emit(module, item_id, title)
            self.hide()

        elif item_type == "show_more":
            # Show more item - expand this module type
            module = data.get("module", "")
            self.expanded_modules.add(module)
            self._render_results(self._search_field)

        elif item_type == "header":
            # Header clicked - toggle expansion
            module = data.get("module", "")
            if module in self.expanded_modules:
                self.expanded_modules.remove(module)
            else:
                self.expanded_modules.add(module)
            self._render_results(self._search_field)


    def ensure_visible(self):
        """Ensure the widget is visible, useful for search functionality."""
        if not self.isVisible():
            # log_debug(f"[DEBUG] Forcing SearchResultsWidget to show")
            self.show()
            self.raise_()

    def hide_results(self):
        """Hide the search results widget."""
        # log_debug(f"[DEBUG] Hiding SearchResultsWidget, was visible: {self.isVisible()}")
        self.hide()

    def set_size(self, search_field):
        self._search_field = search_field
        if self.anchor is not None:
            margins = self.layout().contentsMargins()
            self.setFixedWidth(self.anchor.width() + margins.left() + margins.right())
            under = self.anchor.mapToGlobal(self.anchor.rect().bottomLeft())
            self.move(under - QPoint(margins.left(), margins.top() - 5))
            return
        width = int(search_field.width() * 1.5)
        self.setFixedWidth(width)
        pos = search_field.mapToGlobal(search_field.rect().bottomLeft())
        adjusted_pos = pos - QPoint(int(width * 0.25), -5)  # shift by quarter of added width
        self.move(adjusted_pos)

    def retheme_search_results(self):
        """Re-apply QSS styling for dynamic theme switching (following plugin standards)."""
        ThemeManager.apply_module_style(self, [QssPaths.SEARCH_RESULTS_WIDGET])

    def _refocus_search_field(self, search_field):
        if not search_field:
            return
        QTimer.singleShot(0, lambda: self._set_focus_if_alive(search_field))

    @staticmethod
    def _set_focus_if_alive(search_field) -> None:
        # The bar can close before the timer fires; an exception escaping a Qt callback aborts QGIS.
        try:
            search_field.setFocus(Qt.FocusReason.OtherFocusReason)
        except RuntimeError:
            pass
