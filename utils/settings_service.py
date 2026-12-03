from typing import Optional

from qgis.core import QgsSettings
from ..constants.layer_constants import GEOSPATIAL_PROJECT_LAYER_NAME
from ..constants.module_names import Module, ModuleSupports
from ..Logs.python_fail_logger import PythonFailLogger
from ..constants.settings_keys import (
    PLUGIN,
    PREFERRED_MODULE,
    INDICATOR_DESIGN,
    INDICATOR_PALETTE,
    LANGUAGE,
    GEOSPATIAL_SETUP_MODE,
    SETUP_MODE_GEOSPATIAL,
    SETUP_MODE_MANUAL,
    MAP_CANVAS_GLASS_ACTION_BAR_ENABLED,
    MAP_CANVAS_PANEL_COLLAPSED,
    MAP_CANVAS_SEARCH_BAR_ENABLED,
    MODULE_SETTING_MAIN_LAYER,
    MODULE_SETTING_ARCHIVE_LAYER,
    MODULE_SETTING_PREFERRED_STATUSES,
    MODULE_SETTING_PREFERRED_TYPES,
    MODULE_SETTING_PREFERRED_TAGS,
    MODULE_SETTING_LABEL_PREFIX,
    module_setting_key,
)


_UNSET = object()


class SettingsService:
    """Central engine for every persistent setting the plugin touches."""

    def __init__(self, settings: Optional[QgsSettings] = None):
        self._settings = settings or QgsSettings()

    # --- Low level primitives -------------------------------------------------
    def get_setting(self, key: str, default=None):
        return self._settings.value(key, default)

    def set_setting(self, key: str, value):
        self._settings.setValue(key, value)

    def clear_setting(self, key: str):
        self._settings.remove(key)

    # --- Generic helpers ------------------------------------------------------
    def plugin_setting(self, suffix: str, value=_UNSET, *, clear: bool = False, default=None):
        key = f"{PLUGIN}/{suffix.lstrip('/')}"

        if clear:
            self.clear_setting(key)
            return None

        if value is _UNSET:
            return self.get_setting(key, default)

        self.set_setting(key, value)
        return value

    def module_setting(
        self,
        module_name: str,
        suffix: str,
        value=_UNSET,
        *,
        clear: bool = False,
        default=None,
    ):
        key = module_setting_key(module_name, suffix)

        if clear:
            self.clear_setting(key)
            return None

        if value is _UNSET:
            return self.get_setting(key, default)

        self.set_setting(key, value)
        return value

    # --- Named helpers --------------------------------------------------------
    def preferred_module(self, value=_UNSET, *, clear: bool = False, default: str = ""):
        return self.plugin_setting(PREFERRED_MODULE, value=value, clear=clear, default=default)

    def language(self, value=_UNSET, *, clear: bool = False, default: str = ""):
        """Language code of the last signed-in account; shows the login window in it before the next sign-in."""
        if clear:
            self.clear_setting(LANGUAGE)
            return default
        if value is _UNSET:
            return str(self.get_setting(LANGUAGE, default) or default)
        self.set_setting(LANGUAGE, value)
        return value

    def indicator_design(self, value=_UNSET, *, clear: bool = False, default: str = ""):
        return self.plugin_setting(INDICATOR_DESIGN, value=value, clear=clear, default=default)

    def indicator_palette(self, value=_UNSET, *, clear: bool = False, default: str = ""):
        return self.plugin_setting(INDICATOR_PALETTE, value=value, clear=clear, default=default)

    def geospatial_setup_mode(self, value=_UNSET, *, clear: bool = False, default: str = SETUP_MODE_MANUAL):
        return self.plugin_setting(GEOSPATIAL_SETUP_MODE, value=value, clear=clear, default=default)

    def map_canvas_glass_action_bar_enabled(self, value=_UNSET, *, clear: bool = False, default: bool = True) -> bool:
        if clear:
            self.clear_setting(MAP_CANVAS_GLASS_ACTION_BAR_ENABLED)
            return bool(default)

        if value is _UNSET:
            stored = self.get_setting(MAP_CANVAS_GLASS_ACTION_BAR_ENABLED, default)
            if isinstance(stored, bool):
                return stored
            if isinstance(stored, str):
                return stored.strip().lower() in ("1", "true", "yes", "y", "on")
            if isinstance(stored, (int, float)):
                return bool(stored)
            return bool(stored) if stored is not None else bool(default)

        resolved = bool(value)
        self.set_setting(MAP_CANVAS_GLASS_ACTION_BAR_ENABLED, resolved)
        return resolved

    def map_canvas_search_bar_enabled(self, value=_UNSET, *, clear: bool = False, default: bool = True) -> bool:
        if clear:
            self.clear_setting(MAP_CANVAS_SEARCH_BAR_ENABLED)
            return bool(default)

        if value is _UNSET:
            stored = self.get_setting(MAP_CANVAS_SEARCH_BAR_ENABLED, default)
            if isinstance(stored, bool):
                return stored
            if isinstance(stored, str):
                return stored.strip().lower() in ("1", "true", "yes", "y", "on")
            if isinstance(stored, (int, float)):
                return bool(stored)
            return bool(stored) if stored is not None else bool(default)

        resolved = bool(value)
        self.set_setting(MAP_CANVAS_SEARCH_BAR_ENABLED, resolved)
        return resolved

    def map_canvas_panel_collapsed(self, value=_UNSET) -> bool:
        if value is _UNSET:
            return str(self.get_setting(MAP_CANVAS_PANEL_COLLAPSED, False)).strip().lower() in ("1", "true")
        self.set_setting(MAP_CANVAS_PANEL_COLLAPSED, bool(value))
        return bool(value)

    def module_preferred_statuses(self, module_name: str, value=_UNSET, *, clear: bool = False):
        return self.module_setting(
            module_name,
            MODULE_SETTING_PREFERRED_STATUSES,
            value=value,
            clear=clear,
            default="",
        )

    def module_preferred_types(self, module_name: str, value=_UNSET, *, clear: bool = False):
        return self.module_setting(
            module_name,
            MODULE_SETTING_PREFERRED_TYPES,
            value=value,
            clear=clear,
            default="",
        )

    def module_preferred_tags(self, module_name: str, value=_UNSET, *, clear: bool = False):
        return self.module_setting(
            module_name,
            MODULE_SETTING_PREFERRED_TAGS,
            value=value,
            clear=clear,
            default="",
        )

    def module_main_layer_name(self, module_name: str, value=_UNSET, *, clear: bool = False):
        return self.module_setting(
            module_name,
            MODULE_SETTING_MAIN_LAYER,
            value=value,
            clear=clear,
            default="",
        )

    def effective_main_layer_name(self, module_name: str) -> str:
        """The layer a module works on: in Geospatial mode the projects layer is found by its name, else the setting."""
        if module_name == Module.PROJECT.value and self.geospatial_setup_mode() == SETUP_MODE_GEOSPATIAL:
            return GEOSPATIAL_PROJECT_LAYER_NAME
        return self.module_main_layer_name(module_name) or ""

    def module_archive_layer_name(self, module_name: str, value=_UNSET, *, clear: bool = False):
        return self.module_setting(
            module_name,
            MODULE_SETTING_ARCHIVE_LAYER,
            value=value,
            clear=clear,
            default="",
        )

    @staticmethod
    def _normalize_label_key(label_key: str) -> str:
        raw = (label_key or "").strip().lower()
        return "".join(ch if ch.isalnum() or ch in {"-", "_", "."} else "_" for ch in raw)

    def module_label_value(self, module_name: str, label_key: str, value=_UNSET, *, clear: bool = False, default: str = ""):
        """Instance helper for module label storage (mirrors other module_* helpers)."""
        if not label_key:
            return default
        normalized_key = SettingsService._normalize_label_key(label_key)
        suffix = f"{MODULE_SETTING_LABEL_PREFIX}/{normalized_key}"
        return self.module_setting(
            module_name,
            suffix,
            value=value,
            clear=clear,
            default=default,
        )



    @staticmethod
    def load_preferred_ids_by_key(key, module) -> None:
        loaders = {
            ModuleSupports.TAGS.value: SettingsService().module_preferred_tags,
            ModuleSupports.STATUSES.value: SettingsService().module_preferred_statuses,
            ModuleSupports.TYPES.value: SettingsService().module_preferred_types,
        }
        loader = loaders.get(key)
        if not loader:
            return

        preferred_raw = loader(module) or ""
        ids = [token.strip() for token in str(preferred_raw).split(",") if token.strip()]
        return ids

    @staticmethod
    def save_preferred_ids_by_key(key, module, ids) -> bool:
        """Return False when the write failed, so the settings Confirm keeps the card pending."""
        service = SettingsService()
        writers = {
            ModuleSupports.TAGS.value: service.module_preferred_tags,
            ModuleSupports.STATUSES.value: service.module_preferred_statuses,
            ModuleSupports.TYPES.value: service.module_preferred_types,
        }
        writer = writers.get(key)
        if not writer:
            return False

        try:
            cleaned = sorted({str(v).strip() for v in (ids or []) if str(v).strip()})
            if cleaned:
                writer(module, value=",".join(cleaned))
            else:
                writer(module, clear=True)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module="settings",
                event="settings_save_preferred_ids_failed",
            )
            return False
        return True





# Utility-specific settings ----------------------------------------------------
