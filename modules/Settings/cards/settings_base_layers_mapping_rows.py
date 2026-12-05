"""Shared sewer layer mapping of the project base layers card: the type field, the
kind/ids rows and their pending state.
"""
from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtWidgets import QComboBox, QHBoxLayout, QLineEdit, QPushButton, QWidget

from ....languages.translation_keys import TranslationKeys
from ....ui.theme_manager import ThemeManager
from ....utils.project_base_layers import ProjectBaseLayerKeys, ProjectBaseLayersService


class SettingsBaseLayersMappingRowsMixin:
    """Mixed into SettingsProjectBaseLayersCard, whose __init__ creates the sewer mapping
    PendingValues and _mapping_row_items, and whose _build_ui creates the widgets used here."""

    def _sync_shared_sewer_field_combo(self) -> None:
        sewer_layer = self._current_or_resolved_layer(ProjectBaseLayerKeys.SEWERPIPES)
        self._shared_sewer_field_combo.blockSignals(True)
        self._shared_sewer_field_combo.setLayer(sewer_layer)
        self._shared_sewer_field_combo.setField(self._sewer_mapping_field.pending)
        self._shared_sewer_field_combo.blockSignals(False)

    def _mapping_option_items(self) -> list[tuple[str, str]]:
        return [
            (kind, self.lang_manager.translate(self.MAPPING_KIND_TO_TRANSLATION[kind]))
            for kind in ProjectBaseLayerKeys.SEWER_MAPPING_KIND_ORDER
        ]

    def _default_ids_for_kind(self, kind: str) -> str:
        return str(ProjectBaseLayerKeys.DEFAULT_IDS_BY_KIND.get(kind) or "")

    def _rebuild_mapping_rows_ui(self) -> None:
        while self._mapping_rows_layout.count():
            item = self._mapping_rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        self._mapping_row_items = []

        for row_state in self._sewer_mapping_rows.pending:
            row_widget = QWidget(self._mapping_rows_host)
            row = QHBoxLayout(row_widget)
            row.setContentsMargins(self.SHARED_SECTION_OFFSET, 0, 0, 0)
            row.setSpacing(8)
            row.addSpacing(self.INDENT_WIDTH)

            combo = QComboBox(row_widget)
            combo.setObjectName("ModuleLayerCombo")
            combo.setMaximumWidth(self.MAPPING_KIND_MAX_WIDTH)
            for kind, label in self._mapping_option_items():
                combo.addItem(label, kind)

            row_kind = str(row_state.get("kind") or "").strip()
            combo_index = max(0, combo.findData(row_kind))
            combo.setCurrentIndex(combo_index)
            ThemeManager.apply_combo_popup_style(combo)
            row.addWidget(combo)

            ids_input = QLineEdit(row_widget)
            ids_input.setMaximumWidth(self.MAPPING_IDS_MAX_WIDTH)
            ids_input.setPlaceholderText(self.lang_manager.translate(TranslationKeys.SETTINGS_SHARED_SEWER_IDS_HINT))
            ids_input.setText(str(row_state.get("ids") or ""))
            row.addWidget(ids_input)
            remove_button = QPushButton("×", row_widget)
            remove_button.setObjectName("MappingRowRemoveButton")
            remove_button.setFixedWidth(28)
            remove_button.setToolTip(self.lang_manager.translate(TranslationKeys.SETTINGS_SHARED_SEWER_REMOVE_ROW))
            row.addWidget(remove_button)
            row.addStretch(1)

            row_item = {
                "widget": row_widget,
                "combo": combo,
                "ids_input": ids_input,
                "kind": combo.currentData(),
            }
            remove_button.clicked.connect(lambda _checked=False, item=row_item: self._on_remove_mapping_row(item))
            combo.currentIndexChanged.connect(
                lambda _idx, item=row_item: self._on_mapping_row_kind_changed(item)
            )
            ids_input.textChanged.connect(lambda _text, item=row_item: self._on_mapping_rows_changed(item))

            self._mapping_row_items.append(row_item)
            self._mapping_rows_layout.addWidget(row_widget)
            self._update_mapping_row_input_state(row_item)

        self._mapping_rows_host.setVisible(self._sewer_mapping_enabled.pending and bool(self._mapping_row_items))

    def _update_mapping_row_input_state(self, row_item: dict[str, object], *, enable_input: Optional[bool] = None) -> None:
        kind = str(row_item["combo"].currentData() or "").strip()
        ids_input = row_item["ids_input"]
        input_enabled = bool(enable_input) if enable_input is not None else True

        if kind == ProjectBaseLayerKeys.SEWER_KIND_OTHER:
            ids_input.blockSignals(True)
            ids_input.setText("")
            ids_input.setPlaceholderText(self.lang_manager.translate(TranslationKeys.SETTINGS_SHARED_SEWER_OTHER_VALUES))
            ids_input.blockSignals(False)
            ids_input.setEnabled(False)
            return

        ids_input.setPlaceholderText(self.lang_manager.translate(TranslationKeys.SETTINGS_SHARED_SEWER_IDS_HINT))
        ids_input.setEnabled(input_enabled)

    def _sync_mapping_rows_from_ui(self) -> None:
        rows: list[dict[str, str]] = []
        for row_item in self._mapping_row_items:
            kind = str(row_item["combo"].currentData() or "").strip()
            if not kind:
                continue
            ids_text = ""
            if kind != ProjectBaseLayerKeys.SEWER_KIND_OTHER:
                ids_text = str(row_item["ids_input"].text() or "").strip()
            rows.append({"kind": kind, "ids": ids_text})
        self._sewer_mapping_rows.pending = ProjectBaseLayersService.normalize_mapping_rows(rows)

    def _on_mapping_row_kind_changed(self, row_item: dict[str, object]) -> None:
        old_kind = str(row_item.get("kind") or "").strip()
        new_kind = str(row_item["combo"].currentData() or "").strip()
        ids_input = row_item["ids_input"]

        previous_default = self._default_ids_for_kind(old_kind)
        if new_kind != ProjectBaseLayerKeys.SEWER_KIND_OTHER:
            current_text = str(ids_input.text() or "").strip()
            if not current_text or current_text == previous_default:
                ids_input.blockSignals(True)
                ids_input.setText(self._default_ids_for_kind(new_kind))
                ids_input.blockSignals(False)

        row_item["kind"] = new_kind
        self._update_mapping_row_input_state(row_item)
        self._sync_mapping_rows_from_ui()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())

    def _on_mapping_rows_changed(self, _row_item: dict[str, object]) -> None:
        self._sync_mapping_rows_from_ui()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())

    def _on_add_mapping_row(self) -> None:
        used_kinds = {str(row.get("kind") or "").strip() for row in self._sewer_mapping_rows.pending}
        next_kind = next(
            (kind for kind in ProjectBaseLayerKeys.SEWER_MAPPING_KIND_ORDER if kind not in used_kinds),
            ProjectBaseLayerKeys.SEWER_KIND_SEWER,
        )
        self._sewer_mapping_rows.pending.append(
            {"kind": next_kind, "ids": self._default_ids_for_kind(next_kind)}
        )
        self._rebuild_mapping_rows_ui()
        self._update_controls_enabled()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())

    def _on_remove_mapping_row(self, row_item: dict[str, object]) -> None:
        if row_item not in self._mapping_row_items:
            return
        self._sync_mapping_rows_from_ui()
        index = self._mapping_row_items.index(row_item)
        if index < len(self._sewer_mapping_rows.pending):
            del self._sewer_mapping_rows.pending[index]
        self._rebuild_mapping_rows_ui()
        self._update_controls_enabled()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())

    def _on_shared_sewer_mapping_changed(self, _state: int) -> None:
        self._sewer_mapping_enabled.pending = bool(self._shared_sewer_checkbox.isChecked())
        self._sync_shared_sewer_field_combo()
        if self._sewer_mapping_enabled.pending and not self._sewer_mapping_rows.pending:
            self._rebuild_mapping_rows_ui()
        self._update_controls_enabled()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())

    def _on_shared_sewer_field_changed(self, field_name: str) -> None:
        self._sewer_mapping_field.pending = str(field_name or "").strip()
        self._update_status()
        self.pendingChanged.emit(self.has_pending_changes())
