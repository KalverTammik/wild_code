"""Pending state of the project base layers card: the pending check, Confirm (apply),
Discard (revert), the reset to empty settings and the status summary of the pending values.
"""
from __future__ import annotations

from ....Logs.python_fail_logger import PythonFailLogger
from ....constants.module_names import Module
from ....languages.translation_keys import TranslationKeys
from ....ui.messages_helper import ModernMessageDialog
from ....utils.project_base_layers import ProjectBaseLayerKeys, ProjectBaseLayersService
from .pending_value import PendingValue


class SettingsBaseLayersPendingMixin:
    """Mixed into SettingsProjectBaseLayersCard, whose __init__ creates the PendingValue
    of each setting and the settings services used here."""

    def _pending_values(self) -> tuple[PendingValue, ...]:
        """Every setting of the card; they are saved and discarded together."""
        return (
            self._setup_mode,
            self._evel_enabled,
            self._layer_ids,
            self._sewer_mapping_enabled,
            self._sewer_mapping_field,
            self._sewer_mapping_rows,
        )

    def is_geospatial_mode_pending(self) -> bool:
        """True when the picked setup mode, saved or not, is the Geospatial one."""
        return self._setup_mode.pending == self.SETUP_MODE_GEOSPATIAL

    def has_pending_changes(self) -> bool:
        return any(value.is_changed() for value in self._pending_values())

    def apply(self) -> bool:
        """Save the pending values; True on success.

        A failed write keeps the card pending (the saved values stay as they were), so
        the settings view can name this card and the next Confirm writes it again.
        """
        try:
            if self.is_geospatial_mode_pending():
                self._settings_service.geospatial_setup_mode(value=self._setup_mode.pending)
            else:
                self._settings_service.geospatial_setup_mode(clear=True)
            self._service.save_state(
                evel_enabled=self._evel_enabled.pending,
                layers=self._layer_ids.pending,
                sewer_mapping={
                    "enabled": self._sewer_mapping_enabled.pending,
                    "field": self._sewer_mapping_field.pending,
                    "rows": self._sewer_mapping_rows.pending,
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
        for value in self._pending_values():
            value.commit()
        self._restore_state_to_ui()
        self._update_status()
        self.geospatialModeChanged.emit(self.is_geospatial_mode_pending())
        self.pendingChanged.emit(False)
        return True

    def revert(self) -> None:
        for value in self._pending_values():
            value.revert()
        self._restore_state_to_ui()
        self._update_status()
        self.geospatialModeChanged.emit(self.is_geospatial_mode_pending())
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
        self._setup_mode.pending = self.SETUP_MODE_MANUAL
        self._evel_enabled.pending = False
        self._layer_ids.pending = {key: "" for key in ProjectBaseLayerKeys.ORDER}
        self._sewer_mapping_enabled.pending = False
        self._sewer_mapping_field.pending = ""
        self._sewer_mapping_rows.pending = []
        self._restore_state_to_ui()
        self.set_status_text(self.lang_manager.translate(TranslationKeys.SETTINGS_RESET_PENDING), True)
        self.pendingChanged.emit(self.has_pending_changes())

    def _update_status(self) -> None:
        if self.is_geospatial_mode_pending():
            self.set_status_text(
                self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_STATUS_ACTIVE),
                True,
            )
            return

        state = {
            "evel_enabled": self._evel_enabled.pending,
            "layers": self._layer_ids.pending,
            "sewer_mapping": {
                "enabled": self._sewer_mapping_enabled.pending,
                "field": self._sewer_mapping_field.pending,
                "rows": self._sewer_mapping_rows.pending,
            },
        }
        include_legacy = bool(self._evel_enabled.pending)

        parts = []
        water_part = self._layer_status_part(ProjectBaseLayerKeys.WATERPIPES, state, include_legacy)
        if water_part:
            parts.append(water_part)
        parts.extend(self._sewer_status_parts(state, include_legacy))
        for key in ProjectBaseLayerKeys.ORDER:
            if key in (ProjectBaseLayerKeys.WATERPIPES, *ProjectBaseLayerKeys.SEWER_TYPE_ORDER):
                continue
            part = self._layer_status_part(key, state, include_legacy)
            if part:
                parts.append(part)

        if parts:
            self.set_status_text(" · ".join(parts), True)
            return

        self.set_status_text(self.lang_manager.translate(TranslationKeys.SETTINGS_PROJECT_BASE_LAYERS_EMPTY), True)

    def _layer_status_part(self, key: str, state: dict, include_legacy: bool) -> str:
        """The "<layer label>: <layer name>" entry for a resolved layer, or "" when none is set."""
        layer = ProjectBaseLayersService.resolve_layer(
            key,
            state=state,
            include_legacy=include_legacy,
        )
        if layer is None:
            return ""
        label = self.lang_manager.translate(self.LAYER_KEY_TO_TRANSLATION[key])
        return f"{label}: {layer.name()}"

    def _sewer_status_parts(self, state: dict, include_legacy: bool) -> list[str]:
        """One shared sewer entry with its mapping, or one entry per separate sewer layer."""
        if not self._sewer_mapping_enabled.pending:
            parts = [
                self._layer_status_part(key, state, include_legacy) for key in ProjectBaseLayerKeys.SEWER_TYPE_ORDER
            ]
            return [part for part in parts if part]

        sewer_cfg = ProjectBaseLayersService.resolve_layer_config(
            ProjectBaseLayerKeys.SEWERPIPES,
            state=state,
            include_legacy=include_legacy,
        )
        sewer_layer = sewer_cfg.get("layer")
        if sewer_layer is None:
            return []
        mapping_parts = self._sewer_mapping_status_parts()
        suffix = f" ({'; '.join(mapping_parts)})" if mapping_parts else ""
        label = self.lang_manager.translate(self.LAYER_KEY_TO_TRANSLATION[ProjectBaseLayerKeys.SEWERPIPES])
        return [f"{label}: {sewer_layer.name()}{suffix}"]

    def _sewer_mapping_status_parts(self) -> list[str]:
        """The mapping field and the first four kinds, each with its ids when given."""
        mapping_parts = []
        if self._sewer_mapping_field.pending:
            mapping_parts.append(f"field={self._sewer_mapping_field.pending}")
        for row in self._sewer_mapping_rows.pending[:4]:
            kind = str(row.get("kind") or "").strip()
            label_key = self.MAPPING_KIND_TO_TRANSLATION.get(kind)
            if not label_key:
                continue
            label = self.lang_manager.translate(label_key)
            ids_text = str(row.get("ids") or "").strip()
            mapping_parts.append(f"{label}={ids_text}" if ids_text else label)
        return mapping_parts
