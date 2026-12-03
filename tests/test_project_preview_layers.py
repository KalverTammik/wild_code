"""The project area preview on real layers: the layers it makes, where they go, and that none are left behind."""
from __future__ import annotations

import contextlib
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsProject, QgsRectangle, QgsVectorLayer

from Kavitro_dev.constants.cadastral_fields import Katastriyksus as F
from Kavitro_dev.engines.LayerCreationEngine import MailablGroupFolders
from Kavitro_dev.modules.projects import project_preview_dialog as dialog_module
from Kavitro_dev.modules.projects.project_preview_dialog import ProjectPreviewDialog
from Kavitro_dev.utils.MapTools import item_selector_tools as selector_module

MAIN = MailablGroupFolders.MAILABL_MAIN
SANDBOX = MailablGroupFolders.SANDBOXING


def two_squares() -> QgsVectorLayer:
    """Two touching 10 x 10 m properties: together 20 x 10 = 200 square metres."""
    layer = QgsVectorLayer(f"Polygon?crs=EPSG:3301&field={F.tunnus}:string", "Kinnistud", "memory")
    features = []
    for index, number in enumerate(("1", "2")):
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(index * 10, 0, index * 10 + 10, 10)))
        feature[F.tunnus] = number
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


def area_of(layer: QgsVectorLayer) -> float:
    return sum(feature.geometry().area() for feature in layer.getFeatures())


class PreviewLayerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)
        try:
            from processing.core.Processing import Processing
            from qgis.analysis import QgsNativeAlgorithms
            Processing.initialize()
            if not QgsApplication.processingRegistry().providerById("native"):
                QgsApplication.processingRegistry().addProvider(QgsNativeAlgorithms())
            # A headless QgsApplication without initQgis() fails its first processing run ("Could not load
            # source layer"); QGIS itself is initialised, so only the tests need this warm-up.
            import processing
            with contextlib.suppress(Exception):  # the warm-up run itself may fail once
                processing.run("native:buffer", {"INPUT": two_squares(), "DISTANCE": 1, "OUTPUT": "memory:"})
        except Exception as exc:  # noqa: BLE001 - no processing in this environment
            raise unittest.SkipTest(f"QGIS processing unavailable: {exc}") from exc

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)
        self.properties = two_squares()
        QgsProject.instance().addMapLayer(self.properties)
        self.properties.selectAll()
        self.dialog = ProjectPreviewDialog(item_data={"id": "7", "projectNumber": "P-7", "name": "Test"})
        self.addCleanup(self.dialog.deleteLater)
        self.dialog._buffer_distance_spin.setValue(0)
        self.dialog._rounded_corners_checkbox.setChecked(False)

    def names(self) -> list[str]:
        return sorted(layer.name() for layer in QgsProject.instance().mapLayers().values())

    def parents_of(self, layer: QgsVectorLayer) -> list[str]:
        root = QgsProject.instance().layerTreeRoot()
        names, node = [], root.findLayer(layer.id()).parent()
        while node is not None and node is not root:
            names.append(node.name())
            node = node.parent()
        return names


class PreviewLayerNamesTest(PreviewLayerCase):
    def test_the_layer_names_carry_the_project_number(self) -> None:
        for name in (self.dialog._preview_layer_name(), self.dialog._base_preview_layer_name(),
                     self.dialog._rounded_preview_layer_name()):
            self.assertTrue(name.endswith("· P-7"), name)
        self.assertEqual(len({self.dialog._preview_layer_name(), self.dialog._base_preview_layer_name(),
                              self.dialog._rounded_preview_layer_name()}), 3)


class CreatePreviewLayerTest(PreviewLayerCase):
    def test_the_selected_properties_become_one_area_in_the_temporary_group(self) -> None:
        layer = self.dialog._create_preview_layer(self.properties)

        self.assertEqual(layer.name(), self.dialog._preview_layer_name())
        self.assertEqual(layer.featureCount(), 1)
        self.assertAlmostEqual(area_of(layer), 200.0, delta=0.5)
        self.assertEqual(self.parents_of(layer), [SANDBOX, MAIN])
        self.assertEqual(layer.customProperty("kavitro/project_stage"), "final")
        self.assertEqual(layer.customProperty("kavitro/project_id"), "7")

    def test_only_the_final_layer_stays_in_the_project(self) -> None:
        self.dialog._create_preview_layer(self.properties)

        self.assertEqual(self.names(), sorted(["Kinnistud", self.dialog._preview_layer_name()]))

    def test_a_buffer_widens_the_area_in_metres(self) -> None:
        self.dialog._buffer_distance_spin.setValue(2)

        layer = self.dialog._create_preview_layer(self.properties)

        self.assertAlmostEqual(area_of(layer), 24 * 14, delta=1.0)  # 2 m on every side, sharp corners

    def test_rounded_corners_keep_the_buffer_and_leave_no_intermediate_layer(self) -> None:
        self.dialog._buffer_distance_spin.setValue(2)
        self.dialog._rounded_corners_checkbox.setChecked(True)
        self.dialog._corner_radius_spin.setValue(1)

        layer = self.dialog._create_preview_layer(self.properties)

        self.assertTrue(24 * 14 - 8 < area_of(layer) < 24 * 14, area_of(layer))
        self.assertEqual(self.names(), sorted(["Kinnistud", self.dialog._preview_layer_name()]))

    def test_a_new_preview_replaces_the_old_one(self) -> None:
        self.dialog._create_preview_layer(self.properties)
        self.dialog._create_preview_layer(self.properties)

        self.assertEqual(len(QgsProject.instance().mapLayersByName(self.dialog._preview_layer_name())), 1)

    def test_a_failing_buffer_step_leaves_nothing_behind(self) -> None:
        self.dialog._buffer_distance_spin.setValue(2)
        with patch.object(dialog_module.LayerProcessingService, "buffer_layer", return_value=None):
            self.assertIsNone(self.dialog._create_preview_layer(self.properties))

        self.assertIn("Kinnistud", self.names())

    def test_a_failing_rounding_step_removes_the_intermediate_layers(self) -> None:
        self.dialog._rounded_corners_checkbox.setChecked(True)
        self.dialog._corner_radius_spin.setValue(1)
        real = dialog_module.LayerProcessingService.buffer_layer
        calls = []

        def second_call_fails(*args, **kwargs):
            calls.append(kwargs["result_layer_name"])
            return None if len(calls) == 1 else real(*args, **kwargs)

        with patch.object(dialog_module.LayerProcessingService, "buffer_layer", side_effect=second_call_fails):
            self.assertIsNone(self.dialog._create_preview_layer(self.properties))

        self.assertEqual(self.names(), ["Kinnistud"])


class PreviewLifecycleTest(PreviewLayerCase):
    def test_clearing_removes_the_preview_and_says_how_many(self) -> None:
        self.dialog._create_preview_layer(self.properties)

        self.dialog._clear_preview()

        self.assertEqual(self.names(), ["Kinnistud"])
        self.assertTrue(self.dialog._status_label.text())
        self.dialog._clear_preview()
        self.assertEqual(self.dialog._status_label.text(), "")

    def test_the_preview_layer_is_found_by_its_name(self) -> None:
        self.assertIsNone(self.dialog._preview_layer())
        made = self.dialog._create_preview_layer(self.properties)

        self.assertIs(self.dialog._preview_layer(), made)

    def test_loading_selects_the_connected_properties_and_builds_the_preview(self) -> None:
        self.properties.removeSelection()
        self.dialog._connected_property_numbers = ["1", "2"]
        settings = Mock()
        settings.module_main_layer_name.return_value = self.properties.id()
        with patch.object(selector_module, "SettingsService", return_value=settings), \
                patch.object(selector_module.MapHelpers, "zoom_canvas_to_extent"), \
                patch.object(selector_module.MapHelpers, "ensure_layer_visible"):
            self.dialog._load_connected_property_preview(refresh_from_backend=False)

        self.assertEqual(self.properties.selectedFeatureCount(), 2)
        self.assertIsNotNone(self.dialog._preview_layer())
        self.assertTrue(self.dialog._status_label.text())

    def test_without_connected_properties_there_is_no_preview_and_a_message(self) -> None:
        self.dialog._create_preview_layer(self.properties)
        self.dialog._connected_property_numbers = []

        self.dialog._load_connected_property_preview(refresh_from_backend=False)

        self.assertIsNone(self.dialog._preview_layer())
        self.assertTrue(self.dialog._status_label.text())

    def test_a_property_layer_that_cannot_be_found_says_so(self) -> None:
        self.dialog._connected_property_numbers = ["1"]
        with patch.object(dialog_module.PropertiesSelectors, "show_connected_properties_on_map", return_value=None):
            self.dialog._load_connected_property_preview(refresh_from_backend=False)

        self.assertIsNone(self.dialog._property_layer)
        self.assertIsNone(self.dialog._preview_layer())
        self.assertTrue(self.dialog._status_label.text())

    def test_the_target_layer_label_follows_the_projects_layer(self) -> None:
        target = QgsVectorLayer("Polygon?crs=EPSG:3301", "Projektid", "memory")
        with patch.object(dialog_module.ProjectsLayerService, "resolve_main_layer", return_value=target):
            self.dialog._refresh_target_layer_label()
        self.assertEqual(self.dialog._target_layer_label.text(), "Projektid")
        with patch.object(dialog_module.ProjectsLayerService, "resolve_main_layer", return_value=None):
            self.dialog._refresh_target_layer_label()
        self.assertEqual(self.dialog._target_layer_label.text(), "-")

    def test_the_connected_property_summary_lists_five_and_counts_the_rest(self) -> None:
        self.dialog._connected_property_numbers = [str(n) for n in range(8)]

        self.dialog._refresh_connected_properties_label()

        text = self.dialog._connected_properties_label.text()
        self.assertIn("0, 1, 2, 3, 4", text)
        self.assertIn("+3", text)

    def test_the_corner_radius_is_zero_unless_rounding_is_on(self) -> None:
        self.dialog._corner_radius_spin.setValue(3)
        self.assertEqual(self.dialog._rounded_corner_radius(), 0.0)
        self.dialog._rounded_corners_checkbox.setChecked(True)
        self.assertEqual(self.dialog._rounded_corner_radius(), 3.0)
        self.assertTrue(self.dialog._corner_radius_spin.isEnabled())


if __name__ == "__main__":
    unittest.main()
