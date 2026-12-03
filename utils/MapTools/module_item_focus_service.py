from __future__ import annotations

from typing import Optional

from qgis.core import QgsVectorLayer

from ..settings_service import SettingsService
from ...Logs.python_fail_logger import PythonFailLogger
from ...constants.layer_constants import GEOSPATIAL_PROJECT_ID_FIELD
from ...constants.settings_keys import SETUP_MODE_GEOSPATIAL
from ...constants.module_names import Module
from .MapHelpers import MapHelpers


class ModuleItemFocusService:
    LAYER_MISSING = "missing"
    LAYER_AMBIGUOUS = "ambiguous"

    @staticmethod
    def layer_id_field_candidates(module_name: Optional[str]) -> tuple[str, ...]:
        normalized = str(module_name or "").strip().lower()
        if not normalized:
            return tuple()

        candidates = [f"ext_{normalized}_id"]
        # Geospatial's own project layer names the id differently and is used as it is, without the mapper.
        if normalized == Module.PROJECT.value and SettingsService().geospatial_setup_mode() == SETUP_MODE_GEOSPATIAL:
            candidates.insert(0, GEOSPATIAL_PROJECT_ID_FIELD)
        if normalized in (Module.WORKS.value, Module.ASBUILT.value):
            candidates.append("ext_job_id")
        candidates.extend(("ext_id", "external_id"))

        deduped: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            key = str(candidate or "").strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(str(candidate))
        return tuple(deduped)

    @staticmethod
    def supports_layer_focus(module_name: Optional[str]) -> bool:
        normalized = str(module_name or "").strip().lower()
        return normalized in {Module.PROJECT.value, Module.WORKS.value, Module.ASBUILT.value, Module.EASEMENT.value}

    @classmethod
    def geospatial_layer_problem(cls, module_name: Optional[str]) -> Optional[str]:
        """Why Geospatial mode cannot find a module's layer by its name: LAYER_MISSING, LAYER_AMBIGUOUS, or None."""
        normalized = str(module_name or "").strip().lower()
        settings = SettingsService()
        if normalized != Module.PROJECT.value or settings.geospatial_setup_mode() != SETUP_MODE_GEOSPATIAL:
            return None
        layers = [
            layer for layer in MapHelpers.layers_by_identifier(settings.effective_main_layer_name(normalized))
            if isinstance(layer, QgsVectorLayer) and layer.isValid()
        ]
        if not layers:
            return cls.LAYER_MISSING
        return cls.LAYER_AMBIGUOUS if len(layers) > 1 else None

    @classmethod
    def focus_item_on_map(cls, module_name: Optional[str], item_id: Optional[str]) -> bool:
        normalized = str(module_name or "").strip().lower()
        item_id_text = str(item_id or "").strip()
        if not normalized or not item_id_text or not cls.supports_layer_focus(normalized):
            return False

        layer_identifier = SettingsService().effective_main_layer_name(normalized)
        layer = MapHelpers.resolve_unique_layer(layer_identifier)
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False

        try:
            field_map = {field.name().lower(): field.name() for field in layer.fields()}
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=normalized,
                event="module_item_focus_field_map_failed",
            )
            return False

        identity_field = None
        for candidate in cls.layer_id_field_candidates(normalized):
            identity_field = field_map.get(candidate.lower())
            if identity_field:
                break
        if not identity_field:
            return False

        try:
            matches = MapHelpers.find_features_by_fields_and_values(layer, identity_field, [item_id_text])
            target_feature = matches[0] if matches else None
            if target_feature is None:
                return False

            MapHelpers.ensure_layer_visible(layer, make_active=True)
            MapHelpers.select_features_by_ids(layer, [int(target_feature.id())], zoom=True)
            return True
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=normalized,
                event="module_item_focus_failed",
                extra={"item_id": item_id_text, "field": identity_field},
            )
            return False
