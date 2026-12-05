from __future__ import annotations

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ....constants.button_props import ButtonSize, ButtonVariant
from ....constants.file_paths import QssPaths
from ....languages.language_manager import LanguageManager
from ....languages.translation_keys import TranslationKeys
from ....ui.theme_manager import ThemeManager


class PropertyArchivePlanDialog(QDialog):
    """Read-only review of missing-property actions before they are applied."""

    def __init__(self, *, scope, candidates: list[dict], import_counties: tuple[str, ...] = (), parent=None):
        super().__init__(parent)
        self._lang = LanguageManager()
        self.setWindowTitle(self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_TITLE))
        self.setModal(True)
        self.resize(900, 480)
        self.setMinimumSize(720, 380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        layout.addWidget(self._build_scope_label(scope))
        layout.addWidget(self._build_intro(len(candidates)))
        if import_counties:
            layout.addWidget(self._build_partial_import_warning(import_counties))
        layout.addWidget(self._build_table(candidates), 1)
        completeness_checkbox = self._build_completeness_checkbox()
        layout.addWidget(completeness_checkbox)
        layout.addLayout(self._build_buttons(completeness_checkbox))

        ThemeManager.apply_app_style(self, [QssPaths.MAIN, QssPaths.BUTTONS])

    def _build_scope_label(self, scope) -> QLabel:
        scope_text = self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_SCOPE).format(
            county=scope.county,
            municipality=scope.municipality,
            settlements=", ".join(scope.settlements),
        )
        scope_label = QLabel(scope_text, self)
        scope_label.setObjectName("FilterTitle")
        scope_label.setWordWrap(True)
        return scope_label

    def _build_intro(self, count: int) -> QLabel:
        intro = QLabel(
            self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_INTRO).format(
                count=count,
            ),
            self,
        )
        intro.setWordWrap(True)
        intro.setObjectName("SelectionInfo")
        return intro

    def _build_partial_import_warning(self, import_counties: tuple[str, ...]) -> QLabel:
        """The import holds only some counties: a property that moved to another one looks deleted."""
        warning = QLabel(
            self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_PARTIAL_IMPORT).format(
                counties=", ".join(import_counties),
            ),
            self,
        )
        warning.setWordWrap(True)
        warning.setObjectName("PartialImportWarning")
        return warning

    def _build_table(self, candidates: list[dict]) -> QTableWidget:
        table = QTableWidget(len(candidates), 5, self)
        table.setObjectName("PropertyArchivePlanTable")
        table.setHorizontalHeaderLabels(
            [
                self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_TUNNUS),
                self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_SETTLEMENT),
                self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_MAP),
                self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_BACKEND),
                self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_NOTE),
            ]
        )
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        self._fill_table(table, candidates)

        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        table.resizeRowsToContents()
        return table

    def _fill_table(self, table: QTableWidget, candidates: list[dict]) -> None:
        for row, candidate in enumerate(candidates):
            values = (
                candidate.get("tunnus") or "",
                candidate.get("settlement") or "",
                self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_MAP_MOVE),
                candidate.get("backend_label") or "",
                candidate.get("note") or "",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter))
                table.setItem(row, column, item)

    def _build_completeness_checkbox(self) -> QCheckBox:
        return QCheckBox(
            self._lang.translate(
                TranslationKeys.PROPERTY_ARCHIVE_PLAN_COMPLETENESS_CONFIRM
            ),
            self,
        )

    def _build_buttons(self, completeness_checkbox: QCheckBox) -> QHBoxLayout:
        """Cancel and confirm; confirm stays off until the list is confirmed complete."""
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel_button = QPushButton(
            self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_CANCEL), self
        )
        cancel_button.setProperty("variant", ButtonVariant.GHOST)
        cancel_button.setProperty("btnSize", ButtonSize.SMALL)
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(cancel_button)

        confirm_button = QPushButton(
            self._lang.translate(TranslationKeys.PROPERTY_ARCHIVE_PLAN_CONFIRM), self
        )
        confirm_button.setObjectName("ConfirmButton")
        confirm_button.setProperty("variant", ButtonVariant.SUCCESS)
        confirm_button.clicked.connect(self.accept)
        confirm_button.setDefault(True)
        confirm_button.setEnabled(False)
        completeness_checkbox.toggled.connect(confirm_button.setEnabled)
        buttons.addWidget(confirm_button)
        return buttons

    @classmethod
    def confirm(cls, *, scope, candidates: list[dict], import_counties: tuple[str, ...] = (), parent=None) -> bool:
        dialog = cls(
            scope=scope,
            candidates=candidates,
            import_counties=import_counties,
            parent=parent,
        )
        return dialog.exec() == QDialog.DialogCode.Accepted
