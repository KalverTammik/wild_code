from qgis.PyQt.QtWidgets import QComboBox, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget
from qgis.gui import QgsCheckableComboBox
from ....languages.language_manager import LanguageManager
from ....ui.theme_manager import ThemeManager
from ....widgets.layer_tree_picker import LayerTreePicker
from ....widgets.Filters.filter_widget_parts import FilterLoadingMixin
from ....constants.file_paths import QssPaths
from ....constants.button_props import ButtonVariant, ButtonSize
from qgis.PyQt.QtGui import  QPixmap
from ....languages.translation_keys import TranslationKeys
from ....Logs.python_fail_logger import PythonFailLogger
from ....constants.module_names import Module

class SettingsBaseCard(QFrame):
    """Reusable SetupCard base with header, content area and confirm footer."""
    _pixmap_cache = {}
    def __init__(self, lang_manager: LanguageManager, title_text: str, icon_path: str = None):
        super().__init__()
        self.lang_manager = lang_manager
        self.setObjectName("SetupCard")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._confirm_btn = None
        self._content = None
        self._title_text = ""
        self._build(title_text, icon_path)
        try:
            ThemeManager.apply_module_style(self, [QssPaths.BUTTONS, QssPaths.SETUP_CARD])
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_card_theme_failed",
            )

    def card_title(self) -> str:
        """The translated card title, as shown in the card header."""
        return self._title_text

    def _build(self, title_text: str, icon_path: str = None):
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(10, 10, 10, 10)  # Slightly tighter margins
        self.lay.setSpacing(6)  # Reduced spacing

        # Header with separator frame
        header_frame = QFrame(self)
        header_frame.setObjectName("SetupCardHeader")
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(1, 1, 1, 1)
        header_layout.setSpacing(8)

        title_frame = QFrame(header_frame)
        title_frame.setObjectName("SetupCardTitleColumn")
        title_layout = QHBoxLayout(title_frame)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(0)

        if icon_path:
            icon_label = QLabel()
            cache_key = (icon_path, 18, 18)
            pixmap = self._pixmap_cache.get(cache_key)
            if pixmap is None:
                pixmap = QPixmap(icon_path).scaled(18, 18)
                self._pixmap_cache[cache_key] = pixmap
            icon_label.setPixmap(pixmap)  # Smaller icons
            title_layout.addWidget(icon_label, 0)
            title_layout.addSpacing(6)

        # Use translation key if title_text matches the default literal
        if title_text == "Settings":
            title_text = self.lang_manager.translate(TranslationKeys.SETTINGS_BASE_CARD_TEXT)
        self._title_text = str(title_text or "")
        title = QLabel(title_text)
        title.setObjectName("SetupCardTitle")
        title_layout.addWidget(title, 0)
        title_layout.addStretch(1)
        header_layout.addWidget(title_frame, 0)

        self._meta_row = self._build_footer_row()
        header_layout.addWidget(self._meta_row, 1)
        self.lay.addWidget(header_frame)

        # Content
        self._content = QFrame(self)
        self._content.setObjectName("SetupCardContent")
        self.lay.addWidget(self._content)

    def retheme(self):
        ThemeManager.apply_module_style(self, [QssPaths.BUTTONS, QssPaths.SETUP_CARD])
        for combo in self.findChildren(QComboBox):
            if isinstance(combo, QgsCheckableComboBox):
                ThemeManager.apply_checkable_combo_popup_style(combo)
            else:
                ThemeManager.apply_combo_popup_style(combo)
        for picker in self.findChildren(LayerTreePicker):
            picker.retheme()
        # Filter pickers colour themselves inline, and a card inside this one (property management)
        # keeps its own stylesheet: neither follows the theme unless asked to.
        for widget in self.findChildren(QWidget):
            if isinstance(widget, (FilterLoadingMixin, SettingsBaseCard)):
                widget.retheme()


    def _build_footer_row(self):
        """Build the compact status/actions row shown under the title."""
        row = QFrame(self)
        row.setObjectName("SetupCardMetaRow")
        ftr = QHBoxLayout(row)
        ftr.setContentsMargins(0, 0, 0, 0)
        ftr.setSpacing(8)

        # Left side - status/info area (can be used by subclasses)
        self._footer_left = QFrame(self)
        self._footer_left.setObjectName("SetupCardFooterLeft")
        self._footer_left.setVisible(False)  # Hidden by default
        footer_left_layout = QVBoxLayout(self._footer_left)
        footer_left_layout.setContentsMargins(0, 0, 0, 0)
        footer_left_layout.setSpacing(2)

        self._status_label = QLabel("", self)
        self._status_label.setObjectName("SetupCardStatus")
        self._status_label.setWordWrap(True)
        footer_left_layout.addWidget(self._status_label)

        ftr.addWidget(self._footer_left, 1)  # Expands to fill space

        # Right side - buttons
        buttons_frame = QFrame(self)
        buttons_frame.setObjectName("SetupCardFooterRight")
        buttons_layout = QHBoxLayout(buttons_frame)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(6)
        buttons_layout.addStretch(1)

        # Reset button (can be shown/hidden by subclasses)
        self._reset_btn = QPushButton(self.lang_manager.translate(TranslationKeys.RESET))
        self._reset_btn.setObjectName("ResetButton")
        self._reset_btn.setProperty("variant", ButtonVariant.GHOST)
        self._reset_btn.setProperty("btnSize", ButtonSize.SMALL)

        self._reset_btn.setVisible(False)  # Hidden by default
        buttons_layout.addWidget(self._reset_btn)

        # Confirm button
        self._confirm_btn = QPushButton(self.lang_manager.translate(TranslationKeys.CONFIRM))
        self._confirm_btn.setVisible(False)
        self._confirm_btn.setObjectName("ConfirmButton")  # For QSS styling
        self._confirm_btn.setProperty("variant", ButtonVariant.PRIMARY)
        self._confirm_btn.setProperty("btnSize", ButtonSize.SMALL)
        buttons_layout.addWidget(self._confirm_btn)

        ftr.addWidget(buttons_frame, 0)  # No expansion
        return row

    def content_widget(self) -> QFrame:
        return self._content

    def confirm_button(self) -> QPushButton:
        return self._confirm_btn

    def reset_button(self) -> QPushButton:
        return self._reset_btn

    def set_status_text(self, text: str, visible: bool = True):
        """Set status text in footer area."""
        self._status_label.setText(text)
        self._footer_left.setVisible(visible and bool(text))
