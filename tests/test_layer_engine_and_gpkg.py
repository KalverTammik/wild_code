"""The shared layer machinery on real objects: GeoPackage files, the Mailabl group tree, result layers."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qgis.PyQt.QtCore import QMetaType
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsFields, QgsGeometry, QgsPointXY,
    QgsProject, QgsVectorLayer, QgsWkbTypes,
)

from Kavitro_dev.engines.LayerCreationEngine import MailablGroupFolders, get_layer_engine
from Kavitro_dev.utils.layers.memory_layer_result_service import MemoryLayerResultService
from Kavitro_dev.utils.MapTools.MapHelpers import MapHelpers
from Kavitro_dev.utils.property.ArchiveLayerHandler import GPKGHelpers

CRS = QgsCoordinateReferenceSystem("EPSG:3301")
MAIN = MailablGroupFolders.MAILABL_MAIN


def one_field() -> QgsFields:
    fields = QgsFields()
    fields.append(QgsField("a", QMetaType.Type.QString))
    return fields


class LayerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.root = QgsProject.instance().layerTreeRoot()
        self.engine = get_layer_engine()
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # Windows keeps an open GPKG
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(QgsProject.instance().clear)
        self.path = os.path.join(self.folder.name, "t.gpkg")

    def make_gpkg_layer(self, name: str, *, overwrite: bool = False) -> bool:
        return GPKGHelpers.create_empty_gpkg_layer(
            gpkg_path=self.path, layer_name=name, geometry_type=QgsWkbTypes.Type.Polygon, crs=CRS,
            fields=one_field(), overwrite=overwrite)

    def names_in_tree(self, group) -> list[str]:
        return [child.name() for child in group.children()]


class GpkgFileTest(LayerTestCase):
    def test_a_second_layer_goes_into_the_same_file_beside_the_first(self) -> None:
        self.assertTrue(self.make_gpkg_layer("Esimene"))
        self.assertTrue(self.make_gpkg_layer("Teine"))

        self.assertEqual(sorted(GPKGHelpers.gpkg_layer_names(self.path)), ["Esimene", "Teine"])

    def test_overwrite_starts_the_file_again(self) -> None:
        self.make_gpkg_layer("Esimene")

        self.assertTrue(self.make_gpkg_layer("Uus", overwrite=True))

        self.assertEqual(GPKGHelpers.gpkg_layer_names(self.path), ["Uus"])

    def test_layer_lookup_in_a_missing_or_broken_file(self) -> None:
        self.assertEqual(GPKGHelpers.gpkg_layer_names(self.path), [])
        self.assertFalse(GPKGHelpers.gpkg_layer_exists(self.path, "x"))
        Path(self.path).write_text("not a geopackage")

        self.assertFalse(GPKGHelpers.gpkg_layer_exists(self.path, "x"))
        self.assertIsNone(GPKGHelpers.gpkg_layer_names(self.path))

    def test_layer_exists_only_for_its_own_name(self) -> None:
        self.make_gpkg_layer("Esimene")

        self.assertTrue(GPKGHelpers.gpkg_layer_exists(self.path, "Esimene"))
        self.assertFalse(GPKGHelpers.gpkg_layer_exists(self.path, "Teine"))

    def test_delete_takes_the_layer_out_of_the_project_and_the_file_and_frees_the_file(self) -> None:
        self.make_gpkg_layer("Esimene")
        self.make_gpkg_layer("Teine")
        GPKGHelpers.load_layer_from_gpkg(self.path, "Esimene")
        self.assertEqual(len(QgsProject.instance().mapLayersByName("Esimene")), 1)

        self.assertTrue(GPKGHelpers.delete_layer_from_gpkg(self.path, "Esimene"))

        self.assertEqual(QgsProject.instance().mapLayersByName("Esimene"), [])
        self.assertEqual(GPKGHelpers.gpkg_layer_names(self.path), ["Teine"])

    def test_delete_says_no_for_a_missing_file_a_missing_layer_and_a_broken_file(self) -> None:
        self.assertFalse(GPKGHelpers.delete_layer_from_gpkg(self.path, "x"))
        self.make_gpkg_layer("Esimene")
        self.assertFalse(GPKGHelpers.delete_layer_from_gpkg(self.path, "Puudub"))
        Path(self.path).write_text("not a geopackage")
        self.assertFalse(GPKGHelpers.delete_layer_from_gpkg(self.path, "Esimene"))

    def test_loading_a_layer_that_is_not_there_gives_nothing_and_adds_nothing(self) -> None:
        self.make_gpkg_layer("Esimene")

        self.assertIsNone(GPKGHelpers.load_layer_from_gpkg(self.path, "Puudub", group_name=MailablGroupFolders.ARCHIVE))

        self.assertEqual(len(QgsProject.instance().mapLayers()), 0)
        self.assertIsNone(self.root.findGroup(MAIN))

    def test_a_layer_loaded_without_a_group_goes_to_the_top(self) -> None:
        self.make_gpkg_layer("Esimene")

        layer = GPKGHelpers.load_layer_from_gpkg(self.path, "Esimene")

        self.assertEqual(self.names_in_tree(self.root), [layer.name()])


class RemoveLayersTest(LayerTestCase):
    def add(self, name: str) -> QgsVectorLayer:
        layer = QgsVectorLayer("Point?crs=EPSG:3301", name, "memory")
        QgsProject.instance().addMapLayer(layer)
        return layer

    def test_it_removes_what_the_test_accepts_and_returns_their_names(self) -> None:
        self.add("a")
        self.add("b")
        keep = self.add("c")

        removed = self.engine.remove_layers(lambda layer: layer.name() in ("a", "b"))

        self.assertEqual(sorted(removed), ["a", "b"])
        self.assertEqual(list(QgsProject.instance().mapLayers()), [keep.id()])

    def test_nothing_accepted_removes_nothing(self) -> None:
        self.add("a")

        self.assertEqual(self.engine.remove_layers(lambda layer: False), [])
        self.assertEqual(len(QgsProject.instance().mapLayers()), 1)

    def test_a_layer_that_disappears_while_it_is_looked_at_is_skipped_and_logged(self) -> None:
        self.add("a")
        keep = self.add("b")

        def accept(layer) -> bool:
            if layer.name() == "a":
                raise RuntimeError("wrapped C/C++ object has been deleted")
            return False

        with patch("Kavitro_dev.engines.LayerCreationEngine.PythonFailLogger") as logger:
            self.assertEqual(self.engine.remove_layers(accept), [])

        self.assertEqual(logger.log_exception.call_args.kwargs["event"], "layer_remove_skipped")
        self.assertIn(keep.id(), QgsProject.instance().mapLayers())

    def test_the_other_removal_helpers_use_it(self) -> None:
        tagged = self.add("tühi")
        tagged.setCustomProperty("tag", "true")
        self.add("Pind")

        self.assertEqual(MapHelpers.cleanup_empty_import_layers("tag"), 1)
        self.assertEqual(MemoryLayerResultService.remove_existing("Pind"), 1)
        self.assertEqual(len(QgsProject.instance().mapLayers()), 0)


class MailablGroupTreeTest(LayerTestCase):
    def test_the_structure_has_every_subgroup_once_in_order(self) -> None:
        self.engine.get_or_create_group(MAIN)
        self.engine.ensure_mailabl_structure_exists()
        self.engine.ensure_mailabl_structure_exists()

        main = self.root.findGroup(MAIN)
        self.assertEqual(self.names_in_tree(main), list(MailablGroupFolders.SUBGROUPS))
        self.assertEqual(self.names_in_tree(self.root), [MAIN])

    def test_a_missing_subgroup_is_made_again_and_the_others_stay(self) -> None:
        self.engine.ensure_mailabl_structure_exists()
        main = self.root.findGroup(MAIN)
        main.removeChildNode(main.findGroup(MailablGroupFolders.IMPORT))

        self.engine.ensure_mailabl_structure_exists()

        self.assertEqual(sorted(self.names_in_tree(main)), sorted(MailablGroupFolders.SUBGROUPS))

    def test_group_for_returns_the_same_group_each_time(self) -> None:
        for name in (MailablGroupFolders.SANDBOXING, "Minu rühm", MAIN):
            with self.subTest(group=name):
                self.assertIs(self.engine.group_for(name), self.engine.group_for(name))

    def test_a_copy_for_properties_is_a_memory_layer_in_its_subgroup(self) -> None:
        template = QgsVectorLayer("Polygon?crs=EPSG:3301&field=tunnus:string", "src", "memory")

        copy = self.engine.create_import_layer(
            "src_memory", MailablGroupFolders.NEW_PROPERTIES, template)

        self.assertEqual(copy.providerType(), "memory")
        self.assertEqual([field.name() for field in copy.fields()], ["tunnus"])
        group = self.root.findGroup(MAIN).findGroup(MailablGroupFolders.NEW_PROPERTIES)
        self.assertEqual(self.names_in_tree(group), ["src_memory"])

    def test_a_memory_layer_replaces_an_older_one_of_the_same_name(self) -> None:
        first = self.engine.create_memory_layer_from_template("kiht", geometry_type="Polygon")
        second = self.engine.create_memory_layer_from_template("kiht", geometry_type="Polygon")

        self.assertIsNotNone(first)
        self.assertEqual([layer.id() for layer in QgsProject.instance().mapLayersByName("kiht")], [second.id()])

    def test_a_style_file_that_is_not_there_is_not_applied(self) -> None:
        layer = QgsVectorLayer("Point?crs=EPSG:3301", "p", "memory")

        self.assertFalse(self.engine.apply_qml_style(layer, os.path.join(self.folder.name, "puudub.qml")))

    def test_a_saved_style_is_applied_to_a_layer(self) -> None:
        source = QgsVectorLayer("Point?crs=EPSG:3301", "s", "memory")
        qml = os.path.join(self.folder.name, "s.qml")
        source.saveNamedStyle(qml)

        self.assertTrue(self.engine.apply_qml_style(QgsVectorLayer("Point?crs=EPSG:3301", "p", "memory"), qml))


class ResultLayerTest(LayerTestCase):
    def memory_layer(self, name: str = "x") -> QgsVectorLayer:
        layer = QgsVectorLayer("Point?crs=EPSG:3301", name, "memory")
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(1, 2)))
        layer.dataProvider().addFeatures([feature])
        return layer

    def test_a_new_result_replaces_the_old_one_of_the_same_name(self) -> None:
        for _ in range(2):
            MemoryLayerResultService.prepare_result_layer(
                self.memory_layer(), layer_name="Eelvaade", group_name=MailablGroupFolders.SANDBOXING)

        self.assertEqual(len(QgsProject.instance().mapLayersByName("Eelvaade")), 1)

    def test_remove_existing_leaves_layers_of_other_providers_and_counts_the_rest(self) -> None:
        self.make_gpkg_layer("Pind")
        GPKGHelpers.load_layer_from_gpkg(self.path, "Pind")
        QgsProject.instance().addMapLayer(self.memory_layer("Pind"))

        self.assertEqual(MemoryLayerResultService.remove_existing("Pind"), 1)

        remaining = QgsProject.instance().mapLayersByName("Pind")
        self.assertEqual([layer.providerType() for layer in remaining], ["ogr"])

    def test_a_layer_moves_to_the_end_of_its_own_group_only(self) -> None:
        first = MemoryLayerResultService.prepare_result_layer(
            self.memory_layer("a"), layer_name="a", group_name=MailablGroupFolders.SANDBOXING)
        MemoryLayerResultService.prepare_result_layer(
            self.memory_layer("b"), layer_name="b", group_name=MailablGroupFolders.SANDBOXING)

        self.assertTrue(MemoryLayerResultService.move_layer_to_group_end(first, group_name=MailablGroupFolders.SANDBOXING))
        self.assertFalse(MemoryLayerResultService.move_layer_to_group_end(first, group_name=MailablGroupFolders.ARCHIVE))

        group = self.root.findGroup(MAIN).findGroup(MailablGroupFolders.SANDBOXING)
        self.assertEqual(self.names_in_tree(group), ["b", "a"])

    def test_only_empty_tagged_memory_layers_are_cleaned_up(self) -> None:
        empty = QgsVectorLayer("Point?crs=EPSG:3301", "tühi", "memory")
        full = self.memory_layer("täis")
        untagged = QgsVectorLayer("Point?crs=EPSG:3301", "sildita", "memory")
        for layer in (empty, full):
            layer.setCustomProperty("tag", "true")
        for layer in (empty, full, untagged):
            QgsProject.instance().addMapLayer(layer)

        self.assertEqual(MapHelpers.cleanup_empty_import_layers("tag"), 1)

        self.assertEqual(sorted(layer.name() for layer in QgsProject.instance().mapLayers().values()), ["sildita", "täis"])


if __name__ == "__main__":
    unittest.main()
