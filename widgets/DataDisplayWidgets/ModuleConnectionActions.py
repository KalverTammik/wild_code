from typing import Optional
from qgis.PyQt.QtCore import QSize, pyqtSignal
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QHBoxLayout, QSizePolicy, QWidget

from .module_action_buttons import (
    OpenFolderActionButton,
    OpenWebActionButton,
    ShowOnMapActionButton,
    MoreActionsButton
)
from ...python.responses import DataDisplayExtractors
from ...constants.module_names import Module
from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...constants.file_paths import QssPaths
from ...ui.theme_manager import ThemeManager

FULL, ICONS, MENU = "full", "icons", "menu"
_HEIGHT = 22  # inside the 1 px frame


class ModuleConnectionActions(QWidget):
    """The folder, web, map and "more" buttons of one record.

    Three forms: each with its word, icons only, or everything in the "more" menu.
    """

    # A link or folder change made from this card: its loaded detail is out of date.
    item_changed = pyqtSignal()

    def __init__(
        self,
        module_key: str,
        item_id: str,
        item_data: Optional[dict],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        lang_manager = LanguageManager()
        module_key = str(module_key or "").strip().lower()
        action_payload = dict(item_data or {})
        if item_id and not action_payload.get("id"):
            action_payload["id"] = item_id
        self._action_payload = action_payload

        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._lang = lang_manager
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(4)
        self._form = ICONS

        folder_btn = None
        supports_folder_action = module_key not in (Module.ASBUILT.value, Module.WORKS.value)
        if supports_folder_action:
            file_path = DataDisplayExtractors.extract_files_path(action_payload)
            folder_btn = OpenFolderActionButton(file_path, lang_manager)
        self._folder_button = folder_btn

        web_btn = OpenWebActionButton(module_key, item_id, lang_manager)
        self._web_button = web_btn

        has_connections = DataDisplayExtractors.extract_properties_connection_count(action_payload)

        map_btn = ShowOnMapActionButton(
            module_key,
            item_id,
            lang_manager,
            has_connections=has_connections,
        )
        self._map_button = map_btn

        actions_btn = MoreActionsButton(
            item_data=action_payload,
            module=module_key,
            on_properties_linked=self.set_connected_properties,
            on_files_path_updated=self.set_files_path,
        )
        self._more_actions_button = actions_btn
        map_btn.set_link_properties_callback(actions_btn.start_property_linking)

        self._buttons = tuple(
            button for button in (folder_btn, web_btn, map_btn, actions_btn) if button is not None
        )
        for button in self._buttons:
            button.setIconSize(QSize(14, 14))
            self._layout.addWidget(button)
        actions_btn.setIcon(QIcon())
        actions_btn.setText("⋯")
        # The same actions as menu rows, for the form that shows only the menu button.
        self._menu_rows: list = []
        menu = actions_btn.menu()
        first = menu.actions()[0] if menu.actions() else None
        for button, key in ((folder_btn, TranslationKeys.CARD_ACTION_FOLDER),
                            (web_btn, TranslationKeys.CARD_ACTION_WEB), (map_btn, None)):
            if button is None:
                continue
            row = QAction(lang_manager.translate(key) if key else "", self)
            row.triggered.connect(lambda _checked=False, target=button: target.click())
            menu.insertAction(first, row)
            self._menu_rows.append((row, button))
        self._menu_separator = menu.insertSeparator(first)
        self.setStyleSheet(self._style(None))
        self.set_form(ICONS)

    def set_files_path(self, files_path: str) -> None:
        """Update only this card's local folder action after a verified mutation."""
        resolved_path = str(files_path or "").strip()
        if not resolved_path:
            return
        self._action_payload["filesPath"] = resolved_path
        if self._folder_button is not None:
            self._folder_button.set_file_path(resolved_path)
        self._show_words()
        self.item_changed.emit()

    def set_connected_properties(self, property_numbers: list[str]) -> None:
        """Switch only this card from linking mode to map-display mode."""
        self._map_button.set_connection_count(len(property_numbers or []))
        self._show_words()
        self.item_changed.emit()

    @property
    def form(self) -> str:
        return self._form

    def set_form(self, form: str) -> None:
        self._form = form
        for button in self._buttons:
            button.setVisible(form != MENU or button is self._more_actions_button)
        for row, _button in self._menu_rows:
            row.setVisible(form == MENU)
        self._menu_separator.setVisible(form == MENU)
        self._show_words()

    def _show_words(self) -> None:
        linked = self._map_button.connection_mode == ShowOnMapActionButton.SHOW_MODE
        map_word = self._lang.translate(
            TranslationKeys.CARD_ACTION_ON_MAP if linked else TranslationKeys.CARD_ACTION_LINK)
        words = {}
        if self._form == FULL:
            words[self._map_button] = map_word
            for button, word_key in ((self._folder_button, TranslationKeys.CARD_ACTION_FOLDER),
                                     (self._web_button, TranslationKeys.CARD_ACTION_WEB)):
                if button is not None:
                    words[button] = self._lang.translate(word_key)
        for button in self._buttons:
            if button is not self._more_actions_button:
                word = words.get(button, "")
                button.setText(f" {word}" if word else "")
        for row, button in self._menu_rows:
            if button is self._map_button:
                row.setText(map_word)
            row.setIcon(button.icon())
            row.setEnabled(button.isEnabled())
        self.updateGeometry()

    def apply_tones(self, tones) -> None:
        """Wear the colours of the record's status (widgets/RecordCard/tones.py)."""
        self.setStyleSheet(self._style(tones))

    @staticmethod
    def _style(tones) -> str:
        pale = tones.pale if tones else "rgba(60,80,100,0.08)"
        ink = tones.accent if tones else "#374151"
        edge = tones.base if tones else "#8b949e"
        return (
            f"QPushButton {{ background: {pale}; color: {ink}; border: 1px solid transparent; border-radius: 6px;"
            f"padding: 0px 7px; margin: 0px; min-width: 12px; max-width: 400px; min-height: {_HEIGHT}px;"
            f"max-height: {_HEIGHT}px; font-size: 11px; font-weight: 600; }}"
            f"QPushButton:hover {{ border: 1px solid {edge}; }}"
            "QPushButton:disabled { background: transparent; color: #8b949e; border: 1px dashed #aab4c0; }"
            # The same box as the other buttons, so their edges stand on one line.
            "QPushButton#MoreActionsButton { background: transparent; font-size: 14px; font-weight: 700; }"
            "QPushButton#MoreActionsButton::menu-indicator { image: none; width: 0px; }"
        )

    def retheme(self) -> None:
        for button in self._buttons:
            if button is not self._more_actions_button:
                button.retheme()
        menu = self._more_actions_button.menu()
        if menu is not None:
            ThemeManager.apply_module_style(menu, [QssPaths.POPUP])
        self._show_words()

    @property
    def buttons(self):
        """Expose the created action buttons for optional external tweaks."""
        return self._buttons
