"""Works on the layer whose tasks Kavitro no longer returns (the user's log: 120, 121, 19245 on every
sync, seen by nobody). The module now asks once per session whether to remove them from the layer."""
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

from qgis.PyQt.QtCore import QCoreApplication
from qgis.core import QgsApplication, QgsFeature, QgsVectorLayer

from Kavitro_dev.modules.works.works_layer_service import WorksLayerService
from Kavitro_dev.modules.works.works_sync_service import WorksSyncService
from Kavitro_dev.utils.SessionManager import SessionManager

_APP = QgsApplication.instance() or QgsApplication([], False)


def works_layer(*task_ids: str) -> QgsVectorLayer:
    layer = QgsVectorLayer("Point?crs=EPSG:3301&field=ext_job_id:string&field=ext_job_name:string", "works", "memory")
    for task_id in task_ids:
        feature = QgsFeature(layer.fields())
        feature.setAttributes([task_id, f"Töö {task_id}"])
        layer.dataProvider().addFeatures([feature])
    return layer


class MissingTasksTest(unittest.TestCase):
    def setUp(self) -> None:
        WorksSyncService._reported_missing_tasks.clear()
        self.addCleanup(WorksSyncService._reported_missing_tasks.clear)
        self.layer = works_layer("1", "120", "121")
        p = patch.object(WorksLayerService, "resolve_main_layer", return_value=self.layer)
        p.start()
        self.addCleanup(p.stop)
        self.service = WorksSyncService()
        self.addCleanup(self.service.detach)
        self.found = []
        self.service.missing_tasks_found.connect(self.found.append)

    def answer(self, tasks_by_id: dict) -> None:
        """Run the sync's answer handling as if the worker had returned tasks_by_id."""
        self.service.attach()
        features = list(self.layer.getFeatures())
        self.service._sync_snapshot = (self.layer, "ext_job_id", features, ["1", "120", "121"],
                                       SessionManager.session_signature())
        self.service._on_backend_tasks(tasks_by_id)
        QCoreApplication.processEvents()

    def test_tasks_kavitro_did_not_return_are_reported_once(self) -> None:
        self.answer({"1": {"id": "1", "name": "Töö 1"}})
        self.assertEqual(self.found, [["120", "121"]])

        self.answer({"1": {"id": "1", "name": "Töö 1"}})  # the next sync in the same session
        self.assertEqual(self.found, [["120", "121"]])

    def test_an_empty_answer_is_a_failed_read_not_deleted_tasks(self) -> None:
        self.answer({})
        self.assertEqual(self.found, [])

    def test_confirmed_removal_deletes_only_those_features(self) -> None:
        ok, count, error = self.service.remove_missing_task_features(["120", "121"])

        self.assertEqual((ok, count, error), (True, 2, ""))
        self.assertEqual([f["ext_job_id"] for f in self.layer.getFeatures()], ["1"])

    def test_removal_refuses_a_layer_with_the_users_own_edits(self) -> None:
        self.layer.startEditing()
        self.addCleanup(self.layer.rollBack)
        ok, _count, error = self.service.remove_missing_task_features(["120"])
        self.assertFalse(ok)
        self.assertTrue(error)


class WorksModuleQuestionTest(unittest.TestCase):
    def ask(self, confirmed: bool):
        from Kavitro_dev.modules.works import WorksUi as works_ui_module

        module = Mock()
        module.lang_manager.translate.side_effect = lambda key: key
        module._sync_service.remove_missing_task_features.return_value = (True, 2, "")
        dialogs = Mock()
        dialogs.ask_yes_no.return_value = confirmed
        with patch.object(works_ui_module, "ModernMessageDialog", dialogs):
            works_ui_module.WorksModule._on_missing_tasks_found(module, ["120", "121"])
        return module, dialogs

    def test_nothing_is_removed_without_a_yes(self) -> None:
        module, _dialogs = self.ask(False)
        module._sync_service.remove_missing_task_features.assert_not_called()

    def test_a_yes_removes_and_tells_how_many(self) -> None:
        module, dialogs = self.ask(True)
        module._sync_service.remove_missing_task_features.assert_called_once_with(["120", "121"])
        dialogs.show_info.assert_called_once()


if __name__ == "__main__":
    unittest.main()
