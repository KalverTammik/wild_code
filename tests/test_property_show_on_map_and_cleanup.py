"""Showing properties on the map, and the clean-up after a failed property layer creation, on real layers and files."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qgis.PyQt.QtCore import QMetaType
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsFields, QgsGeometry, QgsProject,
    QgsRectangle, QgsVectorLayer, QgsWkbTypes,
)

from Kavitro_dev.constants.layer_constants import IMPORT_PROPERTY_TAG
from Kavitro_dev.utils.MapTools import item_selector_tools as selector_module
from Kavitro_dev.utils.MapTools.item_selector_tools import PropertiesSelectors
from Kavitro_dev.utils.MapTools.MapHelpers import MapHelpers
from Kavitro_dev.utils.property.ArchiveLayerHandler import GPKGHelpers
from Kavitro_dev.utils.property.property_layer_bootstrap_service import PropertyLayerBootstrapService as Bootstrap


def property_layer(name: str = "Kinnistud", numbers=("1", "2", "3")) -> QgsVectorLayer:
    layer = QgsVectorLayer("Polygon?crs=EPSG:3301&field=tunnus:string", name, "memory")
    features = []
    for index, number in enumerate(numbers):
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(index * 10, 0, index * 10 + 5, 5)))
        feature["tunnus"] = number
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


class ShowOnMapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)
        self.layer = property_layer()
        QgsProject.instance().addMapLayer(self.layer)
        settings = Mock()
        settings.module_main_layer_name.return_value = self.layer.id()
        self.zoom = patch.object(MapHelpers, "zoom_canvas_to_extent").start()
        patch.object(MapHelpers, "ensure_layer_visible").start()
        patch.object(selector_module, "SettingsService", return_value=settings).start()
        self.addCleanup(patch.stopall)

    def selected_numbers(self) -> list[str]:
        return sorted(feature["tunnus"] for feature in self.layer.selectedFeatures())

    def test_the_wanted_properties_are_selected_and_shown(self) -> None:
        self.layer.selectByIds([1])

        result = PropertiesSelectors.show_connected_properties_on_map(["2", "3"])

        self.assertIs(result, self.layer)
        self.assertEqual(self.selected_numbers(), ["2", "3"])
        extent = self.zoom.call_args.args[1]
        self.assertAlmostEqual(extent.xMinimum(), 10)
        self.assertAlmostEqual(extent.xMaximum(), 25)

    def test_numbers_that_are_not_on_the_layer_leave_the_view_alone(self) -> None:
        self.layer.selectByIds([1])

        self.assertIsNone(PropertiesSelectors.show_connected_properties_on_map(["9"]))

        self.assertEqual(self.selected_numbers(), ["1"])
        self.zoom.assert_not_called()

    def test_only_the_found_numbers_are_selected(self) -> None:
        PropertiesSelectors.show_connected_properties_on_map(["1", "9"])

        self.assertEqual(self.selected_numbers(), ["1"])

    def test_no_layer_or_an_unreadable_one_gives_nothing(self) -> None:
        QgsProject.instance().removeMapLayer(self.layer.id())

        self.assertIsNone(PropertiesSelectors.show_connected_properties_on_map(["1"]))

    def test_the_import_layer_is_used_when_asked(self) -> None:
        imported = property_layer("Import", numbers=("7",))
        imported.setCustomProperty(IMPORT_PROPERTY_TAG, "true")
        QgsProject.instance().addMapLayer(imported)

        result = PropertiesSelectors.show_connected_properties_on_map(["7"], use_shp=True)

        self.assertIs(result, imported)
        self.assertEqual(self.selected_numbers(), [])


class FailedCreationCleanupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # Windows keeps an open GPKG
        self.addCleanup(self.folder.cleanup)
        self.path = os.path.join(self.folder.name, "k.gpkg")

    def add_layer(self, name: str) -> None:
        fields = QgsFields()
        fields.append(QgsField("a", QMetaType.Type.QString))
        self.assertTrue(GPKGHelpers.create_empty_gpkg_layer(
            gpkg_path=self.path, layer_name=name, geometry_type=QgsWkbTypes.Type.Polygon,
            crs=QgsCoordinateReferenceSystem("EPSG:3301"), fields=fields, overwrite=False))

    def test_a_file_made_by_the_failed_run_is_removed(self) -> None:
        self.add_layer(Bootstrap.DEFAULT_MAIN_LAYER_NAME)

        Bootstrap._cleanup_failed_creation(gpkg_path=self.path, file_existed=False)

        self.assertFalse(os.path.exists(self.path))

    def test_a_file_that_was_there_loses_only_the_layers_the_run_made(self) -> None:
        for name in ("Teise_oma", Bootstrap.DEFAULT_MAIN_LAYER_NAME, Bootstrap.DEFAULT_ARCHIVE_LAYER_NAME):
            self.add_layer(name)

        Bootstrap._cleanup_failed_creation(gpkg_path=self.path, file_existed=True)

        self.assertEqual(GPKGHelpers.gpkg_layer_names(self.path), ["Teise_oma"])

    def test_settings_go_back_to_what_they_were(self) -> None:
        settings = Mock()

        Bootstrap._restore_settings(settings, "Vana", "")

        settings.module_main_layer_name.assert_called_once_with("property", value="Vana")
        settings.module_archive_layer_name.assert_called_once_with("property", clear=True)

    def test_settings_that_were_empty_are_cleared_again(self) -> None:
        settings = Mock()

        Bootstrap._restore_settings(settings, "", "Arhiiv")

        settings.module_main_layer_name.assert_called_once_with("property", clear=True)
        settings.module_archive_layer_name.assert_called_once_with("property", value="Arhiiv")


if __name__ == "__main__":
    unittest.main()
