"""The "set up first" check: which settings a module still needs before it can be opened.

The module registration and the saved settings are faked, so nothing here reads the developer's QGIS
settings or the backend.
"""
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

from Kavitro_dev.constants.module_names import ModuleSupports
from Kavitro_dev.constants.setting_placeholders import SettingDialogPlaceholders
from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.languages.translation_keys import TranslationKeys
from Kavitro_dev.utils import settings_setup_guard as guard_module
from Kavitro_dev.utils.settings_setup_guard import SettingsSetupGuard

SOURCE = SettingDialogPlaceholders.PROJECTS_SOURCE_FOLDER
TARGET = SettingDialogPlaceholders.PROJECTS_TARGET_FOLDER
RULE = SettingDialogPlaceholders.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE_RULE


def _registration(**flags) -> dict:
    registration = {
        "supports_types": False,
        "supports_statuses": False,
        "supports_tags": False,
        "supports_archive_layer": False,
        "module_labels": [],
    }
    registration.update(flags)
    return registration


class _FakeSettings:
    """The saved settings of one module, as SettingsLogic hands them out."""

    def __init__(self) -> None:
        self.layers = {"element": "", "archive": ""}
        self.preferences = {
            ModuleSupports.STATUSES.value: [],
            ModuleSupports.TYPES.value: [],
            ModuleSupports.TAGS.value: [],
        }
        self.labels: dict[str, str] = {}
        self.layer_calls: list[tuple[str, bool]] = []

    def get_module_layer_ids(self, key, include_archive=False):
        self.layer_calls.append((key, include_archive))
        return dict(self.layers)

    def load_module_preference_ids(self, _key, support_key=None):
        return list(self.preferences[support_key])

    def load_module_label_value(self, _key, label_key):
        return self.labels.get(label_key, "")

    def fill_everything(self) -> None:
        self.layers = {"element": "layer-1", "archive": "layer-2"}
        for support_key in self.preferences:
            self.preferences[support_key] = ["id-1"]


class _GuardCase(unittest.TestCase):
    def setUp(self) -> None:
        self.modules: dict[str, dict] = {}
        self.settings = _FakeSettings()
        self.not_started: list[str] = []
        for patcher in (
            patch.object(guard_module, "SettingsLogic", lambda: self.settings),
            patch.object(
                guard_module.ProjectBoardStatusRules,
                "load_not_started_status_ids",
                side_effect=lambda _key: list(self.not_started),
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def registration(self, key) -> dict | None:
        # The caller looks the registration up the way ModuleManager().modules is keyed.
        return self.modules.get(str(key or "").strip().lower())

    def missing(self, key: str = "works", **kwargs) -> list[str]:
        return SettingsSetupGuard.missing_requirements(key, self.registration(key), **kwargs)

    def is_ready(self, key: str = "works", **kwargs) -> bool:
        return SettingsSetupGuard.is_ready(key, self.registration(key), **kwargs)


class ModulesThatNeedNoSetupTest(_GuardCase):
    def test_home_settings_blank_and_unknown_modules_need_nothing(self) -> None:
        self.modules["home"] = _registration()
        self.modules["settings"] = _registration()
        for key in ("home", "HOME", "settings", " Settings ", "", None, "no-such-module"):
            with self.subTest(key=key):
                self.assertEqual(self.missing(key), [])
                self.assertTrue(self.is_ready(key))

    def test_home_and_settings_need_nothing_even_with_a_registration_that_asks_for_layers(self) -> None:
        demanding = _registration(supports_archive_layer=True, supports_tags=True)
        for key in ("home", "settings"):
            with self.subTest(key=key):
                self.assertEqual(SettingsSetupGuard.missing_requirements(key, demanding), [])
        self.assertEqual(self.settings.layer_calls, [])
        # Not even the saved settings are read for them.
        self.assertEqual(self.settings.layer_calls, [])


class LayersTest(_GuardCase):
    def test_a_module_without_its_main_layer_is_not_ready(self) -> None:
        self.modules["works"] = _registration()

        self.assertEqual(self.missing(), ["main-layer"])
        self.assertFalse(self.is_ready("works"))

    def test_a_blank_layer_id_counts_as_missing(self) -> None:
        self.modules["works"] = _registration()
        self.settings.layers["element"] = "   "

        self.assertEqual(self.missing(), ["main-layer"])

    def test_a_module_with_its_main_layer_and_nothing_else_to_set_is_ready(self) -> None:
        self.modules["works"] = _registration()
        self.settings.layers["element"] = "layer-1"

        self.assertEqual(self.missing(), [])
        self.assertTrue(self.is_ready("works"))

    def test_the_archive_layer_is_asked_only_from_a_module_that_has_one(self) -> None:
        self.settings.layers["element"] = "layer-1"
        self.modules["works"] = _registration()
        self.modules["property"] = _registration(supports_archive_layer=True)

        self.assertEqual(self.missing("works"), [])
        self.assertEqual(self.missing("property"), ["archive-layer"])
        self.assertEqual(self.settings.layer_calls, [("works", False), ("property", True)])

        self.settings.layers["archive"] = "layer-2"
        self.assertEqual(self.missing("property"), [])

    def test_the_module_key_is_matched_case_and_space_insensitively(self) -> None:
        self.modules["works"] = _registration()

        self.assertEqual(self.missing("  WORKS "), ["main-layer"])
        self.assertEqual(self.settings.layer_calls, [("works", False)])


class PreferencesTest(_GuardCase):
    def setUp(self) -> None:
        super().setUp()
        self.settings.layers["element"] = "layer-1"

    def test_a_module_with_statuses_needs_preferred_and_not_started_statuses(self) -> None:
        self.modules["project"] = _registration(supports_statuses=True)

        self.assertEqual(self.missing("project"), ["preferred-statuses", "not-started-statuses"])

        self.settings.preferences[ModuleSupports.STATUSES.value] = ["status-1"]
        self.assertEqual(self.missing("project"), ["not-started-statuses"])

        self.not_started.append("status-2")
        self.assertEqual(self.missing("project"), [])

    def test_statuses_are_not_asked_from_a_module_without_them(self) -> None:
        self.modules["works"] = _registration()

        self.assertEqual(self.missing(), [])

    def test_a_module_with_types_needs_preferred_types(self) -> None:
        self.modules["works"] = _registration(supports_types=True)

        self.assertEqual(self.missing(), ["preferred-types"])
        self.settings.preferences[ModuleSupports.TYPES.value] = ["type-1"]
        self.assertEqual(self.missing(), [])

    def test_a_module_with_tags_needs_preferred_tags(self) -> None:
        self.modules["works"] = _registration(supports_tags=True)

        self.assertEqual(self.missing(), ["preferred-tags"])
        self.settings.preferences[ModuleSupports.TAGS.value] = ["tag-1"]
        self.assertEqual(self.missing(), [])

    def test_everything_missing_is_listed_in_a_stable_order(self) -> None:
        self.settings.layers["element"] = ""
        self.modules["project"] = _registration(
            supports_types=True,
            supports_statuses=True,
            supports_tags=True,
            supports_archive_layer=True,
            module_labels=[{"key": "contact"}],
        )

        self.assertEqual(
            self.missing("project"),
            [
                "main-layer",
                "archive-layer",
                "preferred-statuses",
                "not-started-statuses",
                "preferred-types",
                "preferred-tags",
                "label:contact",
            ],
        )


class ModuleLabelsTest(_GuardCase):
    def setUp(self) -> None:
        super().setUp()
        self.settings.fill_everything()

    def test_each_empty_module_label_is_missing(self) -> None:
        self.modules["works"] = _registration(module_labels=[{"key": "contact"}, {"key": "region"}])
        self.settings.labels = {"contact": "Mari", "region": "  "}

        self.assertEqual(self.missing(), ["label:region"])

    def test_label_definitions_without_a_key_are_ignored(self) -> None:
        self.modules["works"] = _registration(module_labels=["contact", {"title": "no key"}, {"key": ""}, None])

        self.assertEqual(self.missing(), [])

    def test_project_folder_labels_can_be_left_out_of_the_check(self) -> None:
        self.modules["project"] = _registration(
            module_labels=[{"key": SOURCE}, {"key": TARGET}, {"key": RULE}, {"key": "contact"}],
        )

        self.assertEqual(
            self.missing("project"),
            [f"label:{SOURCE}", f"label:{TARGET}", f"label:{RULE}", "label:contact"],
        )
        self.assertEqual(self.missing("project", include_project_folder_labels=False), ["label:contact"])

        self.settings.labels["contact"] = "Mari"
        self.assertFalse(self.is_ready("project"))
        self.assertTrue(self.is_ready("project", include_project_folder_labels=False))


class ProjectFolderSettingsTest(_GuardCase):
    def test_all_three_folder_settings_are_missing_when_nothing_is_set(self) -> None:
        self.assertEqual(
            SettingsSetupGuard.missing_project_folder_settings("project"),
            sorted([f"label:{SOURCE}", f"label:{TARGET}", f"label:{RULE}"]),
        )

    def test_only_the_empty_folder_settings_are_listed(self) -> None:
        self.settings.labels = {SOURCE: "C:/source", TARGET: " ", RULE: "{number}"}

        self.assertEqual(SettingsSetupGuard.missing_project_folder_settings("project"), [f"label:{TARGET}"])

    def test_layers_statuses_and_tags_are_not_asked_for_the_folder_action(self) -> None:
        self.modules["project"] = _registration(supports_statuses=True, supports_tags=True)
        self.settings.labels = {SOURCE: "C:/source", TARGET: "C:/target", RULE: "{number}"}

        self.assertEqual(SettingsSetupGuard.missing_project_folder_settings("project"), [])
        self.assertNotEqual(self.missing("project"), [])


class RedirectWarningTextTest(unittest.TestCase):
    def test_the_warning_names_the_module_and_adds_the_note_after_a_blank_line(self) -> None:
        texts = {
            TranslationKeys.SETTINGS_SETUP_MISSING_TITLE: "Title",
            TranslationKeys.SETTINGS_SETUP_MISSING_MESSAGE: "Set up {module} first.",
            TranslationKeys.SETTINGS_SETUP_MISSING_NOTE: "Note.",
        }
        lang = Mock()
        lang.translate.side_effect = texts.__getitem__
        lang.translate_module_name.return_value = "Tööd"

        title, message = SettingsSetupGuard.redirect_warning_text(lang, "  WORKS ")

        lang.translate_module_name.assert_called_once_with("works")
        self.assertEqual(title, "Title")
        self.assertEqual(message, "Set up Tööd first.\n\nNote.")

    def test_every_language_has_the_texts_and_names_the_module(self) -> None:
        for language in ("et", "en"):
            with self.subTest(language=language):
                lang = LanguageManager(language)
                module_name = lang.translate_module_name("works")

                title, message = SettingsSetupGuard.redirect_warning_text(lang, "works")

                self.assertEqual(title, lang.translate(TranslationKeys.SETTINGS_SETUP_MISSING_TITLE))
                body, note = message.split("\n\n", 1)
                self.assertIn(module_name, body)
                self.assertNotIn("{module}", body)
                self.assertEqual(note, lang.translate(TranslationKeys.SETTINGS_SETUP_MISSING_NOTE))


if __name__ == "__main__":
    unittest.main()
