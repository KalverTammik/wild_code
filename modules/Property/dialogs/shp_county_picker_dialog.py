"""Choose the counties a Shapefile import loads."""
from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from ....constants.button_props import ButtonSize, ButtonVariant
from ....constants.file_paths import QssPaths
from ....languages.language_manager import LanguageManager
from ....languages.translation_keys import TranslationKeys
from ....ui.theme_manager import ThemeManager
from ....widgets.Filters.select_all_checkbox import SelectAllCheckBox


class ShpCountyPickerDialog(QDialog):
    """A checklist of the file's counties, all checked at first; load stays off while none is checked."""

    def __init__(self, counties: list[str], parent=None):
        super().__init__(parent)
        self._lang = LanguageManager()
        self.setWindowTitle(self._lang.translate(TranslationKeys.SHP_COUNTY_PICKER_TITLE))
        self.setModal(True)
        self.setMinimumSize(380, 460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        intro = QLabel(self._lang.translate(TranslationKeys.SHP_COUNTY_PICKER_INTRO), self)
        intro.setWordWrap(True)
        intro.setObjectName("SelectionInfo")
        layout.addWidget(intro)

        self.all_checkbox = SelectAllCheckBox(self._lang.translate(TranslationKeys.SHP_COUNTY_PICKER_ALL), self)
        self.all_checkbox.setTristate(True)
        self.all_checkbox.setCheckState(Qt.CheckState.Checked)
        layout.addWidget(self.all_checkbox)

        self.county_list = QListWidget(self)
        self.county_list.setObjectName("ShpCountyList")
        for county in counties:
            item = QListWidgetItem(county, self.county_list)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
        layout.addWidget(self.county_list, 1)

        layout.addLayout(self._build_buttons())

        self.all_checkbox.clicked.connect(self._on_all_clicked)
        self.county_list.itemChanged.connect(self._on_item_changed)
        ThemeManager.apply_app_style(self, [QssPaths.MAIN, QssPaths.BUTTONS])

    def _build_buttons(self) -> QHBoxLayout:
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel_button = QPushButton(self._lang.translate(TranslationKeys.CANCEL_BUTTON), self)
        cancel_button.setProperty("variant", ButtonVariant.GHOST)
        cancel_button.setProperty("btnSize", ButtonSize.SMALL)
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(cancel_button)

        self.load_button = QPushButton(self._lang.translate(TranslationKeys.SHP_COUNTY_PICKER_LOAD), self)
        self.load_button.setObjectName("ConfirmButton")
        self.load_button.setProperty("variant", ButtonVariant.SUCCESS)
        self.load_button.setDefault(True)
        self.load_button.clicked.connect(self.accept)
        buttons.addWidget(self.load_button)
        return buttons

    def _items(self) -> list[QListWidgetItem]:
        return [self.county_list.item(row) for row in range(self.county_list.count())]

    def _on_all_clicked(self) -> None:
        state = self.all_checkbox.checkState()
        self.county_list.blockSignals(True)
        for item in self._items():
            item.setCheckState(state)
        self.county_list.blockSignals(False)
        self._sync()

    def _on_item_changed(self, _item) -> None:
        self._sync()

    def _sync(self) -> None:
        checked = len(self.selected_counties())
        total = self.county_list.count()
        if checked == 0:
            state = Qt.CheckState.Unchecked
        elif checked == total:
            state = Qt.CheckState.Checked
        else:
            state = Qt.CheckState.PartiallyChecked
        self.all_checkbox.setCheckState(state)
        self.load_button.setEnabled(checked > 0)

    def selected_counties(self) -> list[str]:
        return [item.text() for item in self._items() if item.checkState() == Qt.CheckState.Checked]

    @classmethod
    def choose(cls, counties: list[str], parent=None) -> Optional[list[str]]:
        """The checked counties, or None when the user cancelled."""
        dialog = cls(counties, parent)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.selected_counties()
