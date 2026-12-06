"""Which settings cards the signed-in user gets: read from the abilities, apart from the Settings view."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication

from Kavitro_dev.modules.Settings.settings_user_access import user_access

_APP = QgsApplication.instance() or QgsApplication([], False)


def logic(access: dict) -> Mock:
    return Mock(get_module_access_from_abilities=Mock(return_value=dict(access)),
                get_module_update_permissions=Mock(return_value={"Project": True}))


class UserAccessTest(unittest.TestCase):
    def test_the_task_sections_get_a_card_when_registered_even_without_the_ability(self) -> None:
        result = user_access(logic({"Project": True, "Works": False, "Asbuilt": False}), {}, {"works", "asbuilt"})
        self.assertTrue(result.access_map["Works"])
        self.assertTrue(result.access_map["Asbuilt"])

    def test_a_section_that_is_not_registered_is_left_as_it_is(self) -> None:
        result = user_access(logic({"Works": False}), {}, {"project"})
        self.assertFalse(result.access_map["Works"])
        self.assertNotIn("Asbuilt", result.access_map)

    def test_allowed_modules_are_the_ones_with_access(self) -> None:
        result = user_access(logic({"Project": True, "Contract": False}), {}, set())
        self.assertEqual(result.allowed_modules, ["Project"])
        self.assertEqual(result.update_permissions, {"Project": True})
        self.assertFalse(result.can_create_property)


if __name__ == "__main__":
    unittest.main()
