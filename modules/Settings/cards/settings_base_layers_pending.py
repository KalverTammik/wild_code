"""Pending state of the project base layers card: the pending check, Confirm (apply),
Discard (revert), the reset to empty settings and the status summary of the pending values.
"""
from __future__ import annotations

from ....Logs.python_fail_logger import PythonFailLogger
from ....constants.module_names import Module
from ....languages.translation_keys import TranslationKeys
from ....ui.messages_helper import ModernMessageDialog
from ....utils.project_base_layers import ProjectBaseLayerKeys, ProjectBaseLayersService


class SettingsBaseLayersPendingMixin:
    """Mixed into SettingsProjectBaseLayersCard, whose __init__ creates the _orig_*/_pend_*
    values and the settings services used here."""

    def has_pending_changes(self) -> bool:
        return (
            self._pend_setup_mode != self._orig_setup_mode
            or self._pend_enabled != self._orig_enabled
            or self._pend_layers != self._orig_layers
            or self._pend_sewer_mapping_enabled != self._orig_sewer_mapping_enabled
            or self._pend_sewer_mapping_field != self._orig_sewer_mapping_field
            or self._pend_sewer_mapping_rows != self._orig_sewer_mapping_rows
        )

    def apply(self) -> bool:
        """Save the pending values; True on success.

        A failed write keeps the card pending (the saved values stay as they were), so
        the settings view can name this card and the next Confirm writes it again.
        """
        try:
            if self._pend_setup_mode == self.SETUP_MODE_GEOSPATIAL:
                self._settings_service.geospatial_setup_mode(value=self._pend_setup_mode)
            else:
                self._settings_service.geospatial_setup_mode(clear=True)
            self._service.save_state(
                evel_enabled=self._pend_enabled,
                layers=self._pend_layers,
                sewer_mapping={
                    "enabled": self._pend_sewer_mapping_enabled,
                    "field": self._pend_sewer_mapping_field,
                    "rows": self._pend_sewer_mapping_rows,
                },
            )
        except Exception as exc:  # settings/project write boundary: the write errors are not known in advance
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_project_base_layers_apply_failed",
            )
            self.pendingChanged.emit(self.has_pending_changes())
            return False
        self._orig_setup_mode = self._pend_setup_mode
        self._orig_enabled = self._pend_enabled
        self._orig_layers = dict(self._pend_layers)
        self._orig_sewer_mapping_enabled = self._pend_sewer_mapping_enabled
        self._orig_sewer_mapping_field = self._pend_sewer_mapping_field
        self._orig_sewer_mapping_rows = [dict(row) for row in self._pend_sewer_mapping_rows]
        self._restore_state_to_ui()
        self._update_status()
        self.geospatialModeChanged.emit(self._pend_setup_mode == self.SETUP_MODE_GEOSPATIAL)
        self.pendingChanged.emit(False)
        return True

    def revert(self) -> None:
        self._pend_setup_mode = self._orig_setup_mode
        self._pend_enabled = self._orig_enabled
        self._pend_layers = dict(self._orig_layers)
        self._pend_sewer_mapping_enabled = self._orig_sewer_mapping_enabled
        self._pend_sewer_mapping_field = self._orig_sewer_mapping_field
        self._pend_sewer_mapping_rows = [dict(row) for row in self._orig_sewer_mapping_rows]
        self._restore_state_to_ui()
        self._update_status()
        self.geospatialModeChanged.emit(self._pend_setup_mode == self.SETUP_MODE_GEOSPATIAL)
        self.pendingChanged.emit(False)

    def _on_reset_settings(self) -> None:
        """Empty the base layer settings as a pending change: Confirm saves it, Discard restores them."""
        if not ModernMessageDialog.ask_yes_no(
            self.lang_manager.translate(TranslationKeys.RESET),
            self.lang_manager.translate(TranslationKeys.SETTINGS_RESET_CONFIRM),
            yes_label=self.lang_manager.translate(TranslationKeys.RESET),
            no_label=self.lang_manager.translate(TranslationKeys.CANCEL_BUTTON),
            default=self.lang_manager.translate(TranslationKeys.CANCEL_BUTTON),
        ):
            return
        self._pend_setup_mode = self.SETUP_MODE_MANUAL
        self._pend_enabled = False
        self._pend_layers = {key: "" for key in ProjectBaseLayerKeys.ORDER}
        self._pend_sewer_mapping_enabled = False
        self._pend_sewer_mapping_field = ""
        self._pend_sewer_mapping_rows = []
        self._restore_state_to_ui()
        self.set_status_text(self.lang_manager.translate(TranslationKeys.SETTINGS_RESET_PENDING), True)
        self.pendingChanged.emit(self.has_pending_changes())

    def _update_status(self) -> None:
        if self._pend_setup_mode == self.SETUP_MODE_GEOSPATIAL:
            self.set_status_text(
                self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_STATUS_ACTIVE),
                True,
            )
            return

        state = {
            "evel_enabled": self._pend_enabled,
            "layers": self._pend_layers,
            "sewer_mapping": {
                "enabled": self._pend_sewer_mapping_enabled,
                "field": self._pend_sewer_mapping_field,
                "rows": self._pend_sewer_mapping_rows,
            },
        }

        parts = []
        include_legacy = True if self._pend_enabled else False

        water_layer = ProjectBaseLayersService.resolve_layer(
            ProjectBaseLayerKeys.WATERPIPES,
            state=state,
            include_legacy=include_legacy,
        )
        if water_layer is not None:
            parts.append(f"{self.lang_manager.translate(self.LAYER_KEY_TO_TRANSLATION[ProjectBaseLayerKeys.WATERPIPES])}: {water_layer.name()}")

        if self._pend_sewer_mapping_enabled:
            sewer_cfg = ProjectBaseLayersService.resolve_layer_config(
                ProjectBaseLayerKeys.SEWERPIPES,
                state=state,
                include_legacy=include_legacy,
            )
            sewer_layer = sewer_cfg.get("layer")
            if sewer_layer is not None:
                mapping_parts = []
                if self._pend_sewer_mapping_field:
                    mapping_parts.append(f"field={self._pend_sewer_mapping_field}")
                for row in self._pend_sewer_mapping_rows[:4]:
                    kind = str(row.get("kind") or "").strip()
                    label_key = self.MAPPING_KIND_TO_TRANSLATION.get(kind)
                    if not label_key:
                        continue
                    label = self.lang_manager.translate(label_key)
                    ids_text = str(row.get("ids") or "").strip()
                    if ids_text:
                        mapping_parts.append(f"{label}={ids_text}")
                    else:
                        mapping_parts.append(label)
                suffix = f" ({'; '.join(mapping_parts)})" if mapping_parts else ""
                parts.append(f"{self.lang_manager.translate(self.LAYER_KEY_TO_TRANSLATION[ProjectBaseLayerKeys.SEWERPIPES])}: {sewer_layer.name()}{suffix}")
        else:
            for key in ProjectBaseLayerKeys.SEWER_TYPE_ORDER:
                layer = ProjectBaseLayersService.resolve_layer(
                    key,
                    state=state,
                    include_legacy=include_legacy,
                )
                if layer is None:
                    continue
                label = self.lang_manager.translate(self.LAYER_KEY_TO_TRANSLATION[key])
                parts.append(f"{label}: {layer.name()}")

        for key in ProjectBaseLayerKeys.ORDER:
            if key in (ProjectBaseLayerKeys.WATERPIPES, *ProjectBaseLayerKeys.SEWER_TYPE_ORDER):
                continue
            layer = ProjectBaseLayersService.resolve_layer(
                key,
                state=state,
                include_legacy=include_legacy,
            )
            if layer is None:
                continue
            label = self.lang_manager.translate(self.LAYER_KEY_TO_TRANSLATION[key])
            parts.append(f"{label}: {layer.name()}")

        if parts:
            self.set_status_text(" · ".join(parts), True)
            return

        self.set_status_text(self.lang_manager.translate(TranslationKeys.SETTINGS_PROJECT_BASE_LAYERS_EMPTY), True)
