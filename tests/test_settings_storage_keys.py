"""Saved settings must stay where users saved them: the module label keys are fixed storage names that
equal what the old window texts normalised to, and a key never changes with the window's wording."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication

from Kavitro_dev.constants.settings_keys import ModuleLabelKeys, module_setting_key
from Kavitro_dev.utils.settings_service import SettingsService

_APP = QgsApplication.instance() or QgsApplication([], False)

# What users have saved so far: the English window text of each setting, made into a key by the old code.
OLD_TEXT_TO_STORED_KEY = {
    "Projects source folder": ModuleLabelKeys.PROJECTS_SOURCE_FOLDER,
    "Projects target folder": ModuleLabelKeys.PROJECTS_TARGET_FOLDER,
    "name structure rule": ModuleLabelKeys.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE_RULE,
    "easement layer status mapping": ModuleLabelKeys.EASEMENT_LAYER_STATUS_MAPPING,
    "project board not started statuses": ModuleLabelKeys.PROJECT_BOARD_NOT_STARTED_STATUSES,
}


class StoredKeysTest(unittest.TestCase):
    def test_every_label_key_is_where_the_old_text_stored_it(self) -> None:
        for old_text, key in OLD_TEXT_TO_STORED_KEY.items():
            with self.subTest(old_text):
                old_stored = SettingsService._normalize_label_key(old_text)
                self.assertEqual(SettingsService._normalize_label_key(key), old_stored)
                self.assertEqual(key, old_stored)  # already in its stored form

    def test_a_label_lives_under_the_module_labels_path(self) -> None:
        class Memory:
            def __init__(self): self.data = {}
            def value(self, key, default=None): return self.data.get(key, default)
            def setValue(self, key, value): self.data[key] = value
            def remove(self, key): self.data.pop(key, None)

        memory = Memory()
        SettingsService(memory).module_label_value(
            "project", ModuleLabelKeys.PROJECTS_SOURCE_FOLDER, value="C:/lähe")
        self.assertEqual(
            memory.data, {module_setting_key("project", "labels/projects_source_folder"): "C:/lähe"})


if __name__ == "__main__":
    unittest.main()
