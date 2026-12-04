from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import QDate, QDateTime, Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qgis.PyQt.QtCore import QMetaType
from qgis.core import (
    Qgis,
    QgsCoordinateTransform,
    QgsProject,
    QgsVectorLayer,
)

from ...Logs.python_fail_logger import PythonFailLogger
from ...utils.layers.field_types import field_type_label
from ...constants.file_paths import QssPaths
from ...languages.translation_keys import TranslationKeys
from ...ui.messages_helper import ModernMessageDialog
from ...constants.module_names import Module
from ...widgets.layer_tree_picker import LayerTreePicker
from ...ui.theme_manager import ThemeManager
from .geospatial_field_matching import GeospatialFieldMatchingMixin
from .geospatial_layer_transfer import GeospatialLayerTransferMixin


class _DefaultValueEditor(QWidget):
    def __init__(self, field, *, lang_manager, parent=None):
        super().__init__(parent)
        self._field = field
        self._lang = lang_manager
        self._mode = "text"
        self._line_edit: Optional[QLineEdit] = None
        self._bool_combo: Optional[QComboBox] = None
        self._enable_checkbox: Optional[QCheckBox] = None
        self._date_edit: Optional[QDateEdit] = None
        self._datetime_edit: Optional[QDateTimeEdit] = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        field_type = self._field.type() if self._field is not None else None

        if field_type == QMetaType.Type.Bool:
            self._mode = "bool"
            combo = QComboBox(self)
            combo.addItem(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NO_DEFAULT), None)
            combo.addItem(self._lang.translate(TranslationKeys.NO), False)
            combo.addItem(self._lang.translate(TranslationKeys.YES), True)
            ThemeManager.apply_form_combo_popup_style(combo)
            self._bool_combo = combo
            layout.addWidget(combo)
            return

        if field_type == QMetaType.Type.QDate:
            self._mode = "date"
            enable = QCheckBox(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_USE_DEFAULT), self)
            edit = QDateEdit(self)
            edit.setCalendarPopup(True)
            edit.setDate(QDate.currentDate())
            edit.setEnabled(False)
            enable.toggled.connect(edit.setEnabled)
            self._enable_checkbox = enable
            self._date_edit = edit
            layout.addWidget(enable)
            layout.addWidget(edit)
            return

        if field_type == QMetaType.Type.QDateTime:
            self._mode = "datetime"
            enable = QCheckBox(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_USE_DEFAULT), self)
            edit = QDateTimeEdit(self)
            edit.setCalendarPopup(True)
            edit.setDateTime(QDateTime.currentDateTime())
            edit.setEnabled(False)
            enable.toggled.connect(edit.setEnabled)
            self._enable_checkbox = enable
            self._datetime_edit = edit
            layout.addWidget(enable)
            layout.addWidget(edit)
            return

        line_edit = QLineEdit(self)
        line_edit.setPlaceholderText(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_OPTIONAL_DEFAULT))
        self._line_edit = line_edit
        layout.addWidget(line_edit)

    def has_value(self) -> bool:
        if self._mode == "bool":
            return self._bool_combo is not None and self._bool_combo.currentData() is not None
        if self._mode == "date":
            return bool(self._enable_checkbox and self._enable_checkbox.isChecked() and self._date_edit is not None)
        if self._mode == "datetime":
            return bool(self._enable_checkbox and self._enable_checkbox.isChecked() and self._datetime_edit is not None)
        return bool(self._line_edit and str(self._line_edit.text() or "").strip())

    def value(self):
        if self._mode == "bool":
            return self._bool_combo.currentData() if self._bool_combo is not None else None
        if self._mode == "date":
            return self._date_edit.date() if self.has_value() and self._date_edit is not None else None
        if self._mode == "datetime":
            return self._datetime_edit.dateTime() if self.has_value() and self._datetime_edit is not None else None
        return str(self._line_edit.text() or "").strip() if self._line_edit is not None else ""


class GeospatialLayerMapperDialog(GeospatialLayerTransferMixin, GeospatialFieldMatchingMixin, QDialog):
    """Dialog UI of the layer mapper; the transfer and field matching live in the mixins."""

    def __init__(self, *, lang_manager, module_name: str, target_layer: QgsVectorLayer, parent=None):
        super().__init__(parent)
        self._lang = lang_manager
        self._module_name = str(module_name or "").strip().lower()
        self._target_layer = target_layer
        self._last_transfer_written = False
        self._source_combo: Optional[LayerTreePicker] = None
        self._table: Optional[QTableWidget] = None
        self._target_fields: list = []
        self._source_field_combos: dict[str, QComboBox] = {}
        self._default_editors: dict[str, _DefaultValueEditor] = {}

        self.setWindowTitle(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_DIALOG_TITLE))
        self.resize(980, 640)
        self._build_ui()
        ThemeManager.apply_module_style(self, [QssPaths.MAIN, QssPaths.BUTTONS, QssPaths.MODULE_INFO, QssPaths.LAYER_TREE_PICKER])

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        description = QLabel(
            self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_DIALOG_DESCRIPTION).format(
                module=self._module_name,
                target=self._layer_label(self._target_layer),
            ),
            self,
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        source_row = QHBoxLayout()
        source_label = QLabel(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SOURCE_LAYER), self)
        source_row.addWidget(source_label)
        source_combo = LayerTreePicker(self)
        source_combo.setProject(QgsProject.instance())
        source_combo.setAllowEmptyLayer(True, self._lang.translate(TranslationKeys.SELECT_LAYER))
        source_combo.setShowCrs(False)
        source_combo.setFilters(Qgis.LayerFilter.HasGeometry)
        # The target is not a source: copying a layer into itself doubles its features.
        source_combo.setExceptedLayerList([self._target_layer])
        source_combo.layerChanged.connect(self._rebuild_mapping_rows)
        self._source_combo = source_combo
        source_row.addWidget(source_combo, 1)
        layout.addLayout(source_row)

        self._table = QTableWidget(0, 3, self)
        self._table.setHorizontalHeaderLabels(
            [
                self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TARGET_FIELD),
                self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SOURCE_FIELD),
                self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_DEFAULT_VALUE),
            ]
        )
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._table.verticalHeader().setVisible(False)
        layout.addWidget(self._table, 1)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, parent=self)
        run_button = button_box.button(QDialogButtonBox.StandardButton.Ok)
        if run_button is not None:
            run_button.setText(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_RUN_BUTTON))
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        self._rebuild_mapping_rows()

    def _rebuild_mapping_rows(self) -> None:
        if self._table is None:
            return

        source_layer = self._source_combo.currentLayer() if self._source_combo is not None else None
        source_fields = self._list_mappable_fields(source_layer)
        source_names = [field.name() for field in source_fields]
        source_fields_by_name = {field.name(): field for field in source_fields}

        self._target_fields = self._list_mappable_fields(self._target_layer)
        self._source_field_combos.clear()
        self._default_editors.clear()
        self._table.setRowCount(len(self._target_fields))

        for row_index, field in enumerate(self._target_fields):
            field_name = field.name()
            item = QTableWidgetItem(field_name)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            item.setToolTip(field_type_label(field.type()))
            self._table.setItem(row_index, 0, item)

            source_combo = QComboBox(self._table)
            source_combo.addItem(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NONE_OPTION), "")
            for source_name in source_names:
                source_combo.addItem(source_name, source_name)
            guessed_match = self._guess_source_field(field, source_fields_by_name)
            if guessed_match:
                source_combo.setCurrentIndex(max(0, source_combo.findData(guessed_match)))
            ThemeManager.apply_form_combo_popup_style(source_combo)
            self._table.setCellWidget(row_index, 1, source_combo)
            self._source_field_combos[field_name] = source_combo

            default_editor = _DefaultValueEditor(field, lang_manager=self._lang, parent=self._table)
            self._table.setCellWidget(row_index, 2, default_editor)
            self._default_editors[field_name] = default_editor

    def _on_accept(self) -> None:
        source_layer = self._source_combo.currentLayer() if self._source_combo is not None else None
        blocker = self._transfer_blocker(source_layer)
        if blocker:
            ModernMessageDialog.show_warning(self._lang.translate(TranslationKeys.ERROR), blocker, parent=self)
            return

        mapping_rows = self._collect_mapping_rows()
        if not self._confirm_transfer(source_layer):
            return

        inserted, updated, skipped, errors = self._transfer_features(source_layer, mapping_rows)
        self._show_transfer_result(inserted, updated, skipped, errors)

    def _transfer_blocker(self, source_layer) -> str:
        """Why the chosen source cannot be transferred into the target, or "" when it can."""
        if not isinstance(source_layer, QgsVectorLayer) or not source_layer.isValid():
            return self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SOURCE_REQUIRED)
        transform_problem = self._geometry_transform_problem(source_layer, self._target_layer)
        if transform_problem:
            return transform_problem
        if isinstance(self._target_layer, QgsVectorLayer) and self._target_layer.isEditable():
            # A transfer into the user's own session would stay unsaved there, mixed with their edits.
            return self._lang.translate(TranslationKeys.LAYER_ALREADY_EDITING).format(layer=self._target_layer.name())
        if isinstance(self._target_layer, QgsVectorLayer) and source_layer.id() == self._target_layer.id():
            return self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SAME_LAYER)
        return ""

    def _confirm_transfer(self, source_layer: QgsVectorLayer) -> bool:
        feature_count = int(source_layer.featureCount()) if source_layer is not None else 0
        return ModernMessageDialog.ask_yes_no(
            self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_CONFIRM_TITLE),
            self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_CONFIRM_BODY).format(
                source=self._layer_label(source_layer),
                target=self._layer_label(self._target_layer),
                count=feature_count,
            ),
            yes_label=self._lang.translate(TranslationKeys.OK),
            no_label=self._lang.translate(TranslationKeys.CANCEL_BUTTON),
            default=self._lang.translate(TranslationKeys.OK),
        )

    def _show_transfer_result(self, inserted: int, updated: int, skipped: int, errors: list[str]) -> None:
        if errors and not self._last_transfer_written:
            # Nothing reached the layer, so a second try cannot double anything: the dialog stays open.
            ModernMessageDialog.show_warning(
                self._lang.translate(TranslationKeys.ERROR),
                self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NOTHING_WRITTEN).format(
                    errors="\n".join(errors[:5])),
                parent=self,
            )
            return
        if errors:
            # Saved with fields left empty: the dialog closes, so the same transfer is not run twice.
            ModernMessageDialog.show_warning(
                self._lang.translate(TranslationKeys.ERROR),
                self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_RESULT_WITH_ERRORS).format(
                    inserted=inserted,
                    updated=updated,
                    skipped=skipped,
                    errors="\n".join(errors[:5]),
                ),
                parent=self,
            )
            self.accept()
            return

        ModernMessageDialog.show_info(
            self._lang.translate(TranslationKeys.SUCCESS),
            self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_RESULT_SUCCESS).format(
                inserted=inserted,
                updated=updated,
                skipped=skipped,
            ),
        )
        self.accept()

    def _collect_mapping_rows(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for field in self._target_fields:
            field_name = field.name()
            source_combo = self._source_field_combos.get(field_name)
            default_editor = self._default_editors.get(field_name)
            rows.append(
                {
                    "target": field_name,
                    "source": str(source_combo.currentData() or "").strip() if source_combo is not None else "",
                    "has_default": bool(default_editor and default_editor.has_value()),
                    "default": default_editor.value() if default_editor is not None else None,
                }
            )
        return rows

    def _geometry_transform_problem(self, source_layer, target_layer) -> str:
        """Why the features cannot be put in the right place, or "" (audit 2026-11-24).

        A transform that cannot be built used to mean "copy as is": the features then landed in the wrong place.
        """
        try:
            source_crs, target_crs = source_layer.crs(), target_layer.crs()
            if not source_crs.isValid() or not target_crs.isValid():
                return self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_CRS_MISSING)
            if source_crs == target_crs:
                return ""
            transform = QgsCoordinateTransform(source_crs, target_crs, QgsProject.instance().transformContext())
            if transform.isValid():
                return ""
        except (AttributeError, RuntimeError) as exc:
            PythonFailLogger.log_exception(exc, module=Module.SETTINGS.value, event="geospatial_mapper_transform_build_failed")
        return self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TRANSFORM_UNAVAILABLE).format(
            source=self._layer_label(source_layer), target=self._layer_label(target_layer))

    @staticmethod
    def _layer_label(layer: Optional[QgsVectorLayer]) -> str:
        if not isinstance(layer, QgsVectorLayer):
            return "-"
        try:
            return str(layer.name() or "").strip() or "-"
        except RuntimeError:
            return "-"

    @classmethod
    def open_for_module(cls, *, lang_manager, module_name: str, target_layer: Optional[QgsVectorLayer], parent=None) -> bool:
        if not isinstance(target_layer, QgsVectorLayer) or not target_layer.isValid():
            ModernMessageDialog.show_warning(
                lang_manager.translate(TranslationKeys.ERROR),
                lang_manager.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TARGET_REQUIRED),
                parent=parent,
            )
            return False

        target_fields = cls._list_mappable_fields(target_layer)
        if not target_fields:
            ModernMessageDialog.show_warning(
                lang_manager.translate(TranslationKeys.ERROR),
                lang_manager.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NO_TARGET_FIELDS),
                parent=parent,
            )
            return False

        dialog = cls(
            lang_manager=lang_manager,
            module_name=module_name,
            target_layer=target_layer,
            parent=parent,
        )
        return dialog.exec() == QDialog.DialogCode.Accepted
