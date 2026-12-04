from __future__ import annotations

from typing import Dict, List

from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qgis.core import Qgis, QgsMapLayer, QgsProject
from qgis.gui import QgsFieldComboBox

from ....constants.button_props import ButtonSize, ButtonVariant
from ....utils.settings_service import SettingsService
from .SettingsBaseCard import SettingsBaseCard
from .settings_base_layers_geospatial_mode import SettingsBaseLayersGeospatialModeMixin
from .settings_base_layers_mapping_rows import SettingsBaseLayersMappingRowsMixin
from .settings_base_layers_pending import SettingsBaseLayersPendingMixin
from ..settings_layer_helper import SettingsLayerHelper
from ....languages.translation_keys import TranslationKeys
from ....utils.project_base_layers import ProjectBaseLayerKeys, ProjectBaseLayersService
from ....widgets.layer_tree_picker import LayerTreePicker
from ....ui.theme_manager import ThemeManager
from ....constants.settings_keys import SETUP_MODE_GEOSPATIAL, SETUP_MODE_MANUAL


class SettingsProjectBaseLayersCard(
    SettingsBaseLayersPendingMixin,
    SettingsBaseLayersGeospatialModeMixin,
    SettingsBaseLayersMappingRowsMixin,
    SettingsBaseCard,
):
    """Project base layers card: layer pickers and their UI state; the pending state,
    the setup mode and the shared sewer mapping rows live in the mixins."""

    pendingChanged = pyqtSignal(bool)
    geospatialModeChanged = pyqtSignal(bool)
    LABEL_WIDTH = 220
    INDENT_WIDTH = 228
    SHARED_SECTION_OFFSET = 24
    TYPE_FIELD_MAX_WIDTH = 360
    MAPPING_KIND_MAX_WIDTH = 420
    MAPPING_IDS_MAX_WIDTH = 140
    SETUP_MODE_MANUAL = SETUP_MODE_MANUAL
    SETUP_MODE_GEOSPATIAL = SETUP_MODE_GEOSPATIAL

    LAYER_KEY_TO_TRANSLATION = {
        ProjectBaseLayerKeys.WATERPIPES: TranslationKeys.SETTINGS_BASE_LAYER_WATERPIPES,
        ProjectBaseLayerKeys.SEWERPIPES: TranslationKeys.SETTINGS_BASE_LAYER_SEWERPIPES,
        ProjectBaseLayerKeys.PRESSURE_SEWERPIPES: TranslationKeys.SETTINGS_BASE_LAYER_PRESSURE_SEWERPIPES,
        ProjectBaseLayerKeys.RAINWATERPIPES: TranslationKeys.SETTINGS_BASE_LAYER_RAINWATERPIPES,
        ProjectBaseLayerKeys.SEWAGE_PUMPING: TranslationKeys.SETTINGS_BASE_LAYER_SEWAGE_PUMPING,
        ProjectBaseLayerKeys.SEWAGE_DUMP: TranslationKeys.SETTINGS_BASE_LAYER_SEWAGE_DUMP,
        ProjectBaseLayerKeys.SEWAGE_PLANT: TranslationKeys.SETTINGS_BASE_LAYER_SEWAGE_PLANT,
        ProjectBaseLayerKeys.WATER_STATION: TranslationKeys.SETTINGS_BASE_LAYER_WATER_STATION,
        ProjectBaseLayerKeys.RAIN_PUMP: TranslationKeys.SETTINGS_BASE_LAYER_RAIN_PUMP,
    }

    MAPPING_KIND_TO_TRANSLATION = {
        ProjectBaseLayerKeys.SEWER_KIND_SEWER: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_SEWER,
        ProjectBaseLayerKeys.SEWER_KIND_SEWER_PRESSURE: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_SEWER_PRESSURE,
        ProjectBaseLayerKeys.SEWER_KIND_COMBINED: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_COMBINED,
        ProjectBaseLayerKeys.SEWER_KIND_COMBINED_PRESSURE: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_COMBINED_PRESSURE,
        ProjectBaseLayerKeys.SEWER_KIND_RAINWATER: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_RAINWATER,
        ProjectBaseLayerKeys.SEWER_KIND_RAINWATER_PRESSURE: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_RAINWATER_PRESSURE,
        ProjectBaseLayerKeys.SEWER_KIND_DRAINAGE: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_DRAINAGE,
        ProjectBaseLayerKeys.SEWER_KIND_OTHER: TranslationKeys.SETTINGS_SHARED_SEWER_KIND_OTHER,
    }

    def __init__(self, lang_manager):
        super().__init__(
            lang_manager,
            lang_manager.translate(TranslationKeys.SETTINGS_PROJECT_BASE_LAYERS_TITLE),
            None,
        )
        self._service = ProjectBaseLayersService()
        self._settings_service = SettingsService()
        self._layer_combos: Dict[str, LayerTreePicker] = {}
        self._layer_row_widgets: Dict[str, QWidget] = {}
        self._project_bound = False
        self._layer_signals_connected = False

        self._orig_setup_mode = self.SETUP_MODE_MANUAL
        self._pend_setup_mode = self.SETUP_MODE_MANUAL
        self._orig_enabled = False
        self._pend_enabled = False
        self._orig_layers = {key: "" for key in ProjectBaseLayerKeys.ORDER}
        self._pend_layers = dict(self._orig_layers)
        self._orig_sewer_mapping_enabled = False
        self._pend_sewer_mapping_enabled = False
        self._orig_sewer_mapping_field = ""
        self._pend_sewer_mapping_field = ""
        self._orig_sewer_mapping_rows: List[dict[str, str]] = []
        self._pend_sewer_mapping_rows: List[dict[str, str]] = []
        self._mapping_row_items: List[dict[str, object]] = []

        self._build_ui()

    def _build_ui(self) -> None:
        content = self.content_widget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(8)

        description = QLabel(self.lang_manager.translate(TranslationKeys.SETTINGS_PROJECT_BASE_LAYERS_DESCRIPTION), content)
        description.setWordWrap(True)
        description.setObjectName("SetupCardDescription")
        layout.addWidget(description)

        layout.addWidget(self._build_geospatial_row(content))
        layout.addWidget(self._build_toggle_row(content))
        layout.addWidget(self._build_layers_frame(content))
        layout.addStretch(1)

        reset_btn = self.reset_button()
        reset_btn.setToolTip(self.lang_manager.translate(TranslationKeys.RESET_ALL_SETTINGS))
        reset_btn.setVisible(True)
        reset_btn.clicked.connect(self._on_reset_settings)

    def _build_geospatial_row(self, content: QWidget) -> QWidget:
        self._geospatial_row = QWidget(content)
        geospatial_row = QHBoxLayout(self._geospatial_row)
        geospatial_row.setContentsMargins(0, 0, 0, 0)
        geospatial_row.setSpacing(8)

        self._geospatial_status_label = QLabel(self._geospatial_row)
        self._geospatial_status_label.setWordWrap(True)
        geospatial_row.addWidget(self._geospatial_status_label, 1)

        self._geospatial_button = QPushButton(
            self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_CONNECT_BUTTON),
            self._geospatial_row,
        )
        self._geospatial_button.setProperty("variant", ButtonVariant.PRIMARY)
        self._geospatial_button.setProperty("btnSize", ButtonSize.SMALL)
        self._geospatial_button.clicked.connect(self._on_geospatial_button_clicked)
        geospatial_row.addWidget(self._geospatial_button)
        return self._geospatial_row

    def _build_toggle_row(self, content: QWidget) -> QWidget:
        self._toggle_row_widget = QWidget(content)
        toggle_row = QHBoxLayout(self._toggle_row_widget)
        toggle_row.setContentsMargins(0, 0, 0, 0)
        toggle_row.setSpacing(8)
        self._enabled_checkbox = QCheckBox(
            self.lang_manager.translate(TranslationKeys.SETTINGS_EVEL_LAYER_SETUP_ENABLED),
            self._toggle_row_widget,
        )
        self._enabled_checkbox.stateChanged.connect(self._on_enabled_changed)
        toggle_row.addWidget(self._enabled_checkbox)
        toggle_row.addStretch(1)
        return self._toggle_row_widget

    def _build_layers_frame(self, content: QWidget) -> QFrame:
        """The layer pickers, then the shared sewer field row and the mapping rows under them."""
        self._layers_frame = QFrame(content)
        layers_layout = QVBoxLayout(self._layers_frame)
        layers_layout.setContentsMargins(0, 0, 0, 0)
        layers_layout.setSpacing(6)
        self._layers_layout = layers_layout

        for key in ProjectBaseLayerKeys.ORDER:
            layers_layout.addWidget(self._build_layer_row(key))

        layers_layout.addWidget(self._build_shared_sewer_field_row())

        self._mapping_rows_host = QWidget(self._layers_frame)
        self._mapping_rows_layout = QVBoxLayout(self._mapping_rows_host)
        self._mapping_rows_layout.setContentsMargins(0, 0, 0, 0)
        self._mapping_rows_layout.setSpacing(6)
        layers_layout.addWidget(self._mapping_rows_host)
        return self._layers_frame

    def _build_layer_row(self, key: str) -> QWidget:
        row_widget = QWidget(self._layers_frame)
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        label = QLabel(self.lang_manager.translate(self.LAYER_KEY_TO_TRANSLATION[key]), row_widget)
        label.setMinimumWidth(self.LABEL_WIDTH)
        row.addWidget(label)

        combo = self._create_layer_combobox(row_widget)
        combo.layerChanged.connect(lambda layer, layer_key=key: self._on_layer_changed(layer_key, layer))
        row.addWidget(combo, 1)
        self._layer_combos[key] = combo
        self._layer_row_widgets[key] = row_widget

        if key == ProjectBaseLayerKeys.SEWERPIPES:
            self._shared_sewer_checkbox = QCheckBox(
                self.lang_manager.translate(TranslationKeys.SETTINGS_SHARED_SEWER_MAPPING),
                row_widget,
            )
            self._shared_sewer_checkbox.stateChanged.connect(self._on_shared_sewer_mapping_changed)
            row.addWidget(self._shared_sewer_checkbox)
        return row_widget

    def _build_shared_sewer_field_row(self) -> QWidget:
        self._shared_sewer_field_row = QWidget(self._layers_frame)
        field_row = QHBoxLayout(self._shared_sewer_field_row)
        field_row.setContentsMargins(self.SHARED_SECTION_OFFSET, 0, 0, 0)
        field_row.setSpacing(8)

        field_label = QLabel(self.lang_manager.translate(TranslationKeys.SETTINGS_SHARED_SEWER_FIELD), self._shared_sewer_field_row)
        field_label.setMinimumWidth(self.LABEL_WIDTH)
        field_row.addWidget(field_label)

        self._shared_sewer_field_combo = QgsFieldComboBox(self._shared_sewer_field_row)
        self._shared_sewer_field_combo.setMaximumWidth(self.TYPE_FIELD_MAX_WIDTH)
        self._shared_sewer_field_combo.fieldChanged.connect(self._on_shared_sewer_field_changed)
        ThemeManager.apply_combo_popup_style(self._shared_sewer_field_combo)
        field_row.addWidget(self._shared_sewer_field_combo)

        self._add_mapping_button = QPushButton(
            self.lang_manager.translate(TranslationKeys.SETTINGS_SHARED_SEWER_ADD_ROW),
            self._shared_sewer_field_row,
        )
        self._add_mapping_button.clicked.connect(self._on_add_mapping_row)
        field_row.addWidget(self._add_mapping_button)

        field_row.addStretch(1)
        return self._shared_sewer_field_row

    def _create_layer_combobox(self, parent: QWidget) -> LayerTreePicker:
        combo = LayerTreePicker(parent)
        combo.setAllowEmptyLayer(True, self.lang_manager.translate(TranslationKeys.SELECT_LAYER))
        combo.setShowCrs(False)
        combo.setFilters(Qgis.LayerFilter.HasGeometry)
        return combo

    def on_settings_activate(self) -> None:
        project = QgsProject.instance() if QgsProject else None
        if project is not None and not self._project_bound:
            for combo in self._layer_combos.values():
                SettingsLayerHelper.set_combo_project(combo, project)
            self._project_bound = True

        if not self._layer_signals_connected:
            self._layer_signals_connected = SettingsLayerHelper.connect_project_layer_signals(
                project=project,
                handler=self._on_project_layers_changed,
            )

        self._orig_setup_mode = self._normalize_setup_mode(self._settings_service.geospatial_setup_mode())
        self._pend_setup_mode = self._orig_setup_mode
        state = self._service.get_state()
        self._orig_enabled = bool(state.get("evel_enabled"))
        self._pend_enabled = self._orig_enabled
        self._orig_layers = {key: str((state.get("layers") or {}).get(key) or "") for key in ProjectBaseLayerKeys.ORDER}
        self._pend_layers = dict(self._orig_layers)
        sewer_mapping = state.get("sewer_mapping") if isinstance(state.get("sewer_mapping"), dict) else {}
        self._orig_sewer_mapping_enabled = bool((sewer_mapping or {}).get("enabled"))
        self._pend_sewer_mapping_enabled = self._orig_sewer_mapping_enabled
        self._orig_sewer_mapping_field = str((sewer_mapping or {}).get("field") or "")
        self._pend_sewer_mapping_field = self._orig_sewer_mapping_field
        rows_state = (sewer_mapping or {}).get("rows") if isinstance((sewer_mapping or {}).get("rows"), list) else []
        self._orig_sewer_mapping_rows = ProjectBaseLayersService.normalize_mapping_rows(rows_state)
        self._pend_sewer_mapping_rows = [dict(row) for row in self._orig_sewer_mapping_rows]
        self._restore_state_to_ui()
        self._update_status()
        self.pendingChanged.emit(False)

    def on_settings_deactivate(self) -> None:
        if self._layer_signals_connected:
            project = QgsProject.instance() if QgsProject else None
            SettingsLayerHelper.disconnect_project_layer_signals(project=project, handler=self._on_project_layers_changed)
            self._layer_signals_connected = False

    def _restore_state_to_ui(self) -> None:
        self._enabled_checkbox.blockSignals(True)
        self._enabled_checkbox.setChecked(self._pend_enabled)
        self._enabled_checkbox.blockSignals(False)

        self._shared_sewer_checkbox.blockSignals(True)
        self._shared_sewer_checkbox.setChecked(self._pend_sewer_mapping_enabled)
        self._shared_sewer_checkbox.blockSignals(False)

        for key, combo in self._layer_combos.items():
            layer = ProjectBaseLayersService.resolve_layer(
                key,
                state={"evel_enabled": self._pend_enabled, "layers": self._pend_layers},
            )
            combo.blockSignals(True)
            combo.setLayer(layer)
            combo.blockSignals(False)

        self._sync_shared_sewer_field_combo()

        self._rebuild_mapping_rows_ui()

        self._update_controls_enabled()
        self._update_geospatial_mode_ui()

    def _update_controls_enabled(self) -> None:
        geospatial_active = self._pend_setup_mode == self.SETUP_MODE_GEOSPATIAL
        manual_layers_enabled = not bool(self._pend_enabled) and not geospatial_active
        for combo in self._layer_combos.values():
            enabled = manual_layers_enabled
            combo.setEnabled(enabled)

        self._toggle_row_widget.setVisible(not geospatial_active)
        self._layers_frame.setVisible(not geospatial_active)

        self._layer_row_widgets[ProjectBaseLayerKeys.PRESSURE_SEWERPIPES].setVisible(
            not geospatial_active and not self._pend_sewer_mapping_enabled
        )
        self._layer_row_widgets[ProjectBaseLayerKeys.RAINWATERPIPES].setVisible(
            not geospatial_active and not self._pend_sewer_mapping_enabled
        )

        sewer_layer = self._current_or_resolved_layer(ProjectBaseLayerKeys.SEWERPIPES)
        has_sewer_layer = sewer_layer is not None
        mapping_controls_enabled = self._pend_sewer_mapping_enabled and has_sewer_layer and not geospatial_active
        available_kind_count = len(
            {
                str(row.get("kind") or "").strip()
                for row in self._pend_sewer_mapping_rows
                if str(row.get("kind") or "").strip()
            }
        ) < len(ProjectBaseLayerKeys.SEWER_MAPPING_KIND_ORDER)

        self._shared_sewer_checkbox.setEnabled(has_sewer_layer and not geospatial_active)
        self._add_mapping_button.setVisible(self._pend_sewer_mapping_enabled and not geospatial_active)
        self._add_mapping_button.setEnabled(mapping_controls_enabled and available_kind_count)
        self._shared_sewer_field_row.setVisible(self._pend_sewer_mapping_enabled and not geospatial_active)
        self._shared_sewer_field_combo.setEnabled(mapping_controls_enabled)
        self._mapping_rows_host.setVisible(
            self._pend_sewer_mapping_enabled and not geospatial_active and bool(self._mapping_row_items)
        )

        for row_item in self._mapping_row_items:
            combo = row_item["combo"]
            combo.setEnabled(mapping_controls_enabled)
            self._update_mapping_row_input_state(row_item, enable_input=mapping_controls_enabled)

    def _current_or_resolved_layer(self, key: str) -> QgsMapLayer | None:
        combo = self._layer_combos.get(key)
        if combo is not None:
            current_layer = combo.currentLayer()
            if current_layer is not None:
                return current_layer
        return ProjectBaseLayersService.resolve_layer(
            key,
            state={"evel_enabled": self._pend_enabled, "layers": self._pend_layers},
        )

    def _on_enabled_changed(self, _state: int) -> None:
        self._pend_enabled = bool(self._enabled_checkbox.isChecked())
        if self._pend_enabled:
            self._pend_layers = self._service.detect_evel_layer_ids()
            if not self._pend_sewer_mapping_enabled:
                default_mapping = self._service.default_evel_sewer_mapping_state()
                self._pend_sewer_mapping_enabled = bool(default_mapping.get("enabled"))
                self._pend_sewer_mapping_field = str(default_mapping.get("field") or "")
                rows_state = default_mapping.get("rows") if isinstance(default_mapping.get("rows"), list) else []
                self._pend_sewer_mapping_rows = ProjectBaseLayersService.normalize_mapping_rows(rows_state)
            self._restore_state_to_ui()
        self._update_controls_enabled()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())

    def _on_layer_changed(self, key: str, layer: QgsMapLayer | None) -> None:
        self._pend_layers[key] = layer.id() if layer else ""
        if key == ProjectBaseLayerKeys.SEWERPIPES:
            self._sync_shared_sewer_field_combo()
        self._update_controls_enabled()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())

    def _on_project_layers_changed(self, *args) -> None:
        self._restore_state_to_ui()
        self._update_status()
