from qgis.PyQt.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QFrame, QLineEdit
from qgis.PyQt.QtCore import Qt, pyqtSignal, QSize
from ..ui.theme_manager import IntensityLevels, ThemeManager, styleExtras, ThemeShadowColors
from ..constants.button_props import ButtonVariant, ButtonSize
from ..constants.file_paths import QssPaths
from ..constants.module_icons import IconNames

from ..languages.language_manager import LanguageManager
from ..languages.translation_keys import TranslationKeys
from .search_field_binding import SearchFieldBinding


class HeaderWidget(QWidget):
    """
    This widget supports dynamic theme switching via ThemeManager.apply_module_style.
    Call retheme_header() to re-apply QSS after a theme change.
    """
    helpRequested = pyqtSignal()
    searchResultClicked = pyqtSignal(str, str, str)  # module, id, title

    def __init__(self, title, switch_callback, logout_callback, parent=None):
        super().__init__(parent)
        self.lang_manager = LanguageManager()

        # Outer frame (lets us draw the bottom glow/separator via QSS)
        frame = QFrame(self)
        frame.setObjectName("headerWidgetFrame")

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)

        # Title (fixed width is okay if you want consistent center balance)
        self.titleLabel = QLabel(title)
        self.titleLabel.setObjectName("headerTitleLabel")
        self.titleLabel.setFixedWidth(180)
        self.titleLabel.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.titleFrame = QFrame()
        self.titleFrame.setObjectName("headerTitleFrame")
        frame_layout = QHBoxLayout(self.titleFrame)
        frame_layout.setContentsMargins(8, 2, 8, 2)
        frame_layout.setSpacing(6)
        frame_layout.addWidget(self.titleLabel)

        # Help button next to title
        self.helpButton = QPushButton()
        self.helpButton.setObjectName("headerHelpButton")
        # Prevent help button from being the default button that triggers on Return key
        self.helpButton.setAutoDefault(False)
        self.helpButton.setDefault(False)
        self.helpButton.setProperty("variant", ButtonVariant.ICON)
        self.helpButton.setProperty("btnSize", ButtonSize.SMALL)

        # Add help icon and text
        self.helpButton.setIcon(ThemeManager.get_qicon(IconNames.ICON_HELP))
        self.helpButton.setIconSize(QSize(18, 18))
        self.helpButton.setText(self.lang_manager.translate(TranslationKeys.HEADER_WIDGET_ABI))

        # Add tooltip
        tooltip = self.lang_manager.translate(TranslationKeys.HEADER_HELP_BUTTON_TOOLTIP)
        if tooltip:
            self.helpButton.setToolTip(tooltip)

        self.helpButton.clicked.connect(self.helpRequested.emit)
        frame_layout.addWidget(self.helpButton)
        layout.addWidget(self.titleFrame, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        # Search (center)
        self.searchEdit = QLineEdit()

        placeholder = self.lang_manager.translate(TranslationKeys.SEARCH_PLACEHOLDER)
        self.searchEdit.setPlaceholderText(placeholder)
        self.searchEdit.setObjectName("headerSearchEdit")
        self.searchEdit.setFixedWidth(240)

        styleExtras.apply_chip_shadow(
            element=self.searchEdit,
            color=ThemeShadowColors.GRAY,
            blur_radius=15,
            x_offset=1,
            y_offset=1,
            alpha_level=IntensityLevels.MEDIUM
            )
        # Rakenda tooltip keelefailist
        tooltip = self.lang_manager.translate(TranslationKeys.SEARCH_TOOLTIP)
        self.searchEdit.setToolTip(tooltip)

        # Ensure search field maintains focus and handles Return key properly
        self.searchEdit.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._active_token = None
        self._activated = True
        self.search = SearchFieldBinding(self, self.searchEdit)
        self.search.resultClicked.connect(self.searchResultClicked.emit)

        layout.addWidget(self.searchEdit, 1, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)

        # Right: theme switch + logout
        self.switchButton = QPushButton()
        self.switchButton.setObjectName("themeSwitchButton")
        # Prevent button from being triggered by Return key
        self.switchButton.setAutoDefault(False)
        self.switchButton.setDefault(False)
        self.switchButton.setProperty("variant", ButtonVariant.ICON)
        self.switchButton.setProperty("btnSize", ButtonSize.SMALL)
        self.switchButton.clicked.connect(switch_callback)
        # Rakenda tooltip keelefailist
        tooltip = self.lang_manager.translate(TranslationKeys.THEME_SWITCH_TOOLTIP)
        self.switchButton.setToolTip(tooltip)
        layout.addWidget(self.switchButton, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.logoutButton = QPushButton()
        self.logoutButton.setObjectName("logoutButton")
        # Prevent button from being triggered by Return key
        self.logoutButton.setAutoDefault(False)
        self.logoutButton.setDefault(False)
        self.logoutButton.setProperty("variant", ButtonVariant.ICON)
        self.logoutButton.setProperty("btnSize", ButtonSize.SMALL)
        self.logoutButton.clicked.connect(logout_callback)

        # Rakenda tooltip keelefailist
        tooltip = self.lang_manager.translate(TranslationKeys.LOGOUT_BUTTON_TOOLTIP)
        self.logoutButton.setToolTip(tooltip)
        layout.addWidget(self.logoutButton, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # Outer zero-margin wrapper (consistent with footer structure)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)

        self.retheme_header()


    def retheme_header(self):
        ThemeManager.apply_module_style(self,[QssPaths.MAIN, QssPaths.BUTTONS, QssPaths.HEADER])
        theme = ThemeManager.effective_theme()
        ThemeManager._update_header_icons(theme, self.switchButton, self.logoutButton)
        if self.search.has_results:
            self.search.results.retheme_search_results()

    def set_title(self, text):
        '''
        Set the header title text form dialog.
        '''
        self.titleLabel.setText(text)

    def set_active_token(self, token):
        self._active_token = token

    def is_token_active(self, token):
        if token is None:
            return True
        return self._activated and token == self._active_token
