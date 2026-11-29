"""What the buttons of the map canvas panel start."""
from __future__ import annotations

from typing import Callable

from qgis.PyQt.QtWidgets import QWidget

from ..constants.module_names import Module
from ..languages.language_manager import LanguageManager
from ..languages.translation_keys import TranslationKeys
from ..Logs.python_fail_logger import PythonFailLogger
from ..module_manager import ModuleManager
from .map_tools.module_identify_tool import ModuleIdentifyToolController
from .messages_helper import ModernMessageDialog
from .module_switch_helper import ModuleSwitchHelper


def start_new_work(parent: QWidget) -> None:
    _run_in_works(parent, lambda works: works.start_create_on_map(),
                  failed=TranslationKeys.WORKS_CREATE_START_FAILED,
                  event="map_canvas_action_bar_works_create_failed")


def review_pending_gis_works(parent: QWidget, anchor: QWidget) -> None:
    _run_in_works(parent, lambda works: works.review_pending_gis_works(progress_anchor=anchor),
                  failed=TranslationKeys.WORKS_PENDING_GIS_START_FAILED,
                  event="map_canvas_action_bar_pending_gis_failed")


def start_identify(parent: QWidget) -> bool:
    """True when the identify map tool is now active."""
    try:
        from ..dialog import PluginDialog

        return bool(ModuleIdentifyToolController.start_for_active_module(parent_window=PluginDialog.get_instance()))
    except Exception as exc:  # button click calling project code: nothing may escape
        PythonFailLogger.log_exception(
            exc,
            module=ModuleManager().getActiveModuleName() or "map",
            event="map_canvas_action_bar_identify_failed",
        )
        _warn(parent, TranslationKeys.MAP_IDENTIFY_OPEN_FAILED)
        return False


def _run_in_works(parent: QWidget, action: Callable, *, failed: str, event: str) -> None:
    try:
        from ..dialog import PluginDialog

        dialog = PluginDialog.get_instance()
        ModuleSwitchHelper.switch_module(Module.WORKS.name, dialog=dialog)
        works_module = ModuleManager().getActiveModuleInstance(Module.WORKS.value)
        if works_module is not None:
            action(works_module)
            return
    except Exception as exc:  # button click calling project code: nothing may escape
        PythonFailLogger.log_exception(exc, module=Module.WORKS.value, event=event)
    _warn(parent, failed)


def _warn(parent: QWidget, key: str) -> None:
    lang = LanguageManager()
    ModernMessageDialog.show_warning(lang.translate(TranslationKeys.ERROR), lang.translate(key), parent=parent)
