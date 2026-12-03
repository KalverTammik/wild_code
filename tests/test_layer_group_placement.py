"""A layer added to a Mailabl group always lands inside the main group, even when the project has none yet."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qgis.PyQt.QtCore import QMetaType
from qgis.core import QgsCoordinateReferenceSystem, QgsField, QgsFields, QgsApplication, QgsProject, QgsVectorLayer, QgsWkbTypes

from Kavitro_dev.engines.LayerCreationEngine import MailablGroupFolders, get_layer_engine
from Kavitro_dev.utils.layers.memory_layer_result_service import MemoryLayerResultService
from Kavitro_dev.utils.property.ArchiveLayerHandler import GPKGHelpers

MAIN = MailablGroupFolders.MAILABL_MAIN
SANDBOX = MailablGroupFolders.SANDBOXING


class GroupPlacementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.root = QgsProject.instance().layerTreeRoot()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(QgsProject.instance().clear)

    def gpkg_layer(self, group_name: str) -> QgsVectorLayer:
        path = os.path.join(self.folder.name, "t.gpkg")
        fields = QgsFields()
        fields.append(QgsField("a", QMetaType.Type.QString))
        self.assertTrue(GPKGHelpers.create_empty_gpkg_layer(
            gpkg_path=path, layer_name="Ajutine", geometry_type=QgsWkbTypes.Type.Polygon,
            crs=QgsCoordinateReferenceSystem("EPSG:3301"), fields=fields, overwrite=False))
        layer = GPKGHelpers.load_layer_from_gpkg(path, "Ajutine", group_name=group_name)
        self.assertIsNotNone(layer)
        return layer

    def parent_names(self, layer: QgsVectorLayer) -> list[str]:
        names, node = [], self.root.findLayer(layer.id()).parent()
        while node is not None and node is not self.root:
            names.append(node.name())
            node = node.parent()
        return names

    def test_a_gpkg_layer_gets_the_main_group_when_the_project_has_none(self) -> None:
        self.assertIsNone(self.root.findGroup(MAIN))

        layer = self.gpkg_layer(SANDBOX)

        self.assertEqual(self.parent_names(layer), [SANDBOX, MAIN])
        self.assertEqual([child.name() for child in self.root.children()], [MAIN])

    def test_the_main_group_is_not_made_twice(self) -> None:
        self.gpkg_layer(SANDBOX)
        get_layer_engine().group_for(MailablGroupFolders.ARCHIVE)

        self.assertEqual([child.name() for child in self.root.children()], [MAIN])

    def test_a_result_layer_goes_to_the_main_group_itself(self) -> None:
        layer = QgsVectorLayer("Polygon?crs=EPSG:3301", "x", "memory")

        MemoryLayerResultService.prepare_result_layer(layer, layer_name="Kavitro projektid", group_name=MAIN)

        self.assertEqual(self.parent_names(layer), [MAIN])

    def test_another_group_name_stays_at_the_top(self) -> None:
        layer = self.gpkg_layer("Minu rühm")

        self.assertEqual(self.parent_names(layer), ["Minu rühm"])


if __name__ == "__main__":
    unittest.main()
