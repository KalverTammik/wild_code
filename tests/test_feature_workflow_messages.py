"""The attach, draw and edit messages of the projects, as-built and easements map workflows now come
from one builder; they read as before."""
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

from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.languages.translation_keys import TranslationKeys as K
from Kavitro_dev.modules.easements.easement_attach_existing_controller import EasementAttachExistingController
from Kavitro_dev.modules.projects.projects_feature_map_controller import ProjectsFeatureMapController

_APP = QgsApplication.instance() or QgsApplication([], False)
LANG = LanguageManager()


class FeatureWorkflowMessagesTest(unittest.TestCase):
    def test_a_project_attaches_and_edits_with_the_draw_texts(self) -> None:
        config = ProjectsFeatureMapController()._build_workflow_config()
        success = LANG.translate(K.PROJECT_DRAW_NEW_SUCCESS).format(item_id="{item_id}")
        self.assertEqual(config.draw_messages.success, success)
        self.assertEqual(config.attach_messages.success, success)
        self.assertEqual(config.edit_messages.ready, success)
        self.assertEqual(config.attach_messages.feature_not_found, "")
        self.assertEqual(config.edit_messages.not_found, "")
        self.assertEqual(
            config.draw_messages.layer_save_failed_template,
            LANG.translate(K.PROJECT_DRAW_NEW_LAYER_SAVE_FAILED).format(item_id="{item_id}", error="{error}"),
        )
        self.assertEqual(config.attach_messages.title_warning, LANG.translate(K.WARNING))

    def test_an_easement_keeps_its_own_attach_and_edit_texts(self) -> None:
        config = EasementAttachExistingController()._build_workflow_config()
        self.assertEqual(config.attach_messages.start_failed, LANG.translate(K.EASEMENT_ATTACH_EXISTING_START_FAILED))
        self.assertEqual(config.attach_messages.feature_not_found,
                         LANG.translate(K.EASEMENT_ATTACH_EXISTING_FEATURE_NOT_FOUND))
        self.assertEqual(config.edit_messages.not_found,
                         LANG.translate(K.EASEMENT_EDIT_GEOMETRY_NOT_FOUND).format(item_id="{item_id}"))
        self.assertEqual(config.draw_messages.start_failed, LANG.translate(K.EASEMENT_DRAW_NEW_START_FAILED))
        self.assertIsNotNone(config.before_attach)


if __name__ == "__main__":
    unittest.main()
