from __future__ import annotations

from ...ui.window_state.dialog_helpers import DialogHelpers
from ...constants.module_names import Module


class SettingsUIController:
    @staticmethod
    def can_close(dialog) -> bool:
        from ...Logs.python_fail_logger import PythonFailLogger

        try:
            module_name = dialog.moduleManager.getActiveModuleName() or ""
            return bool(DialogHelpers.confirm_settings_navigation(module_name, dialog))
        except Exception as exc:  # dialog close guard: an escaping error would abort the close event
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_close_guard_failed",
            )
            return False
