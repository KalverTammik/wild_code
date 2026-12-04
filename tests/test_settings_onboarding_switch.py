"""Leaving Settings for a module that is not set up yet: unsaved settings are asked about before the
"set up first" check, because saving them may be what makes the module ready (found 2026-12-04)."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.ui import module_switch_helper as helper_module
from Kavitro_dev.ui.module_switch_helper import ModuleSwitchHelper


class FakeModule:
    def __init__(self):
        self._active_token = 1
        self._widget = object()

    def get_widget(self):
        return self._widget


class FakeModuleManager:
    def __init__(self, instances: dict, *, active: str):
        self.instances = instances
        self.active = active
        self.modules: dict[str, dict] = {}

    def getActiveModuleName(self):
        return self.active

    def activateModule(self, name):
        self.active = name

    def getActiveModuleInstance(self, name):
        return self.instances.get(name) if name == self.active else None


class FakeStack:
    def __init__(self, current):
        self.widgets = [current]
        self.current = current

    def currentWidget(self):
        return self.current

    def indexOf(self, widget):
        return self.widgets.index(widget) if widget in self.widgets else -1

    def addWidget(self, widget):
        self.widgets.append(widget)

    def setCurrentWidget(self, widget):
        self.current = widget

    def update(self):
        pass


class LeavingSettingsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = FakeModule()
        self.works = FakeModule()
        self.manager = FakeModuleManager({"settings": self.settings, "works": self.works}, active="settings")
        self.dialog = Mock(lang_manager=LanguageManager("et"))
        self.dialog.moduleStack = FakeStack(self.settings.get_widget())
        self.saved = {"done": False}
        self.order: list[str] = []

        def confirm(_previous, _dialog):
            self.order.append("confirm")
            return self.answer

        def is_ready(_module, _registration, **_kwargs):
            self.order.append("ready-check")
            return self.saved["done"]

        self.answer = True
        self.warning = Mock()
        for patcher in (
            patch.multiple(ModuleSwitchHelper, _is_switching=False, _dialog_resolver=None,
                           _confirm_unsaved_handler=confirm, _settings_focus_handler=Mock(),
                           _pending_login_listener=None),
            patch.object(helper_module, "ModuleManager", lambda: self.manager),
            patch.object(helper_module.SessionManager, "is_session_valid", return_value=True),
            patch.object(helper_module.SettingsSetupGuard, "is_ready", side_effect=is_ready),
            patch.object(helper_module.SettingsSetupGuard, "redirect_warning_text", return_value=("t", "m")),
            patch.object(helper_module.SwitchLogger, "log"),
            patch.object(helper_module.ModernMessageDialog, "show_warning", self.warning),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_unsaved_settings_are_asked_about_before_the_setup_check(self) -> None:
        ModuleSwitchHelper.switch_module("WORKS", dialog=self.dialog)

        self.assertEqual(self.order[:2], ["confirm", "ready-check"])

    def test_saving_the_settings_that_make_the_module_ready_opens_it(self) -> None:
        def save_then_continue(_previous, _dialog):
            self.saved["done"] = True
            return True

        ModuleSwitchHelper._confirm_unsaved_handler = save_then_continue

        ModuleSwitchHelper.switch_module("WORKS", dialog=self.dialog)

        self.assertEqual(self.manager.active, "works")
        self.warning.assert_not_called()

    def test_staying_in_settings_shows_no_setup_warning(self) -> None:
        self.answer = False

        ModuleSwitchHelper.switch_module("WORKS", dialog=self.dialog)

        self.assertEqual(self.manager.active, "settings")
        self.warning.assert_not_called()
        self.assertNotIn("ready-check", self.order)

    def test_settings_still_incomplete_after_the_question_send_the_user_back_with_the_warning(self) -> None:
        ModuleSwitchHelper.switch_module("WORKS", dialog=self.dialog)

        self.warning.assert_called_once()
        self.assertEqual(self.manager.active, "settings")


if __name__ == "__main__":
    unittest.main()
