"""The off-thread Shapefile import trial: the copy runs on a worker thread and the project only
ever receives the finished layer, with its spatial index, style and scale limit."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT.parent))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import (
    QgsApplication,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsGeometry,
    QgsProject,
    QgsRectangle,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

FEATURES = 12001  # three full batches of 5000 and a remainder
COUNTIES = ("Harju maakond", "Tartu maakond", "Pärnu maakond")  # feature i is in COUNTIES[i % 3]
HARJU_FEATURES = 4001


def _write_shapefile(folder: str) -> str:
    layer = QgsVectorLayer(
        "Polygon?crs=EPSG:3301&field=tunnus:string(20)&field=mk_nimi:string(100)", "allikas", "memory"
    )
    features = []
    for index in range(FEATURES):
        feature = QgsFeature(layer.fields())
        feature.setAttributes([f"T{index}", COUNTIES[index % 3]])
        x = 500000 + index * 10
        feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(x, 6500000, x + 5, 6500005)))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    path = os.path.join(folder, "Allikas.shp")
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "ESRI Shapefile"
    options.fileEncoding = "UTF-8"
    error = QgsVectorFileWriter.writeAsVectorFormatV3(layer, path, QgsCoordinateTransformContext(), options)
    assert error[0] == QgsVectorFileWriter.WriterError.NoError, error
    return path


def _flush_deleted_widgets() -> None:
    from qgis.PyQt.QtCore import QCoreApplication, QEvent

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


class OffThreadImportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QgsApplication.instance() or QgsApplication([], False)
        QgsApplication.initQgis()
        from Kavitro_dev.constants.layer_constants import IMPORT_LAYER_MIN_SCALE
        from Kavitro_dev.engines.LayerCreationEngine import ShapefileCopyState, copy_shapefile_off_thread
        from Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow import SHPLayerLoader
        from Kavitro_dev.modules.Property.FlowControllers import shp_county_filter

        cls.counties = shp_county_filter

        cls.min_scale = IMPORT_LAYER_MIN_SCALE
        cls.copy_state = ShapefileCopyState
        cls.copy = staticmethod(copy_shapefile_off_thread)
        cls.loader_class = SHPLayerLoader
        cls.folder = tempfile.mkdtemp(prefix="kavitro_shp_")
        cls.path = _write_shapefile(cls.folder)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.folder, ignore_errors=True)

    def tearDown(self) -> None:
        QgsProject.instance().removeAllMapLayers()

    def _loader(self):
        return self.loader_class(None, off_thread=True)

    def test_the_project_gets_the_whole_layer_with_index_and_scale_limit(self) -> None:
        loader = self._loader()
        with patch("Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow._ImportProgressWindow"):
            layer, cancelled = loader._import_off_thread(self.path, "Allikas", [])

        self.assertFalse(cancelled)
        self.assertIsNotNone(layer)
        self.assertEqual(layer.providerType(), "memory")
        self.assertEqual(layer.name(), "Allikas_memory")
        self.assertEqual(layer.featureCount(), FEATURES)
        self.assertIs(QgsProject.instance().mapLayer(layer.id()), layer)
        self.assertIs(layer.thread(), QgsApplication.instance().thread())
        self.assertTrue(layer.hasScaleBasedVisibility())
        self.assertEqual(layer.minimumScale(), self.min_scale)
        self.assertNotEqual(int(layer.dataProvider().hasSpatialIndex()), 0)

    def test_the_finished_import_keeps_its_scale_limit(self) -> None:
        # Loading the QML again in _finish_import cleared the limit: loadNamedStyle resets it.
        loader = self._loader()
        flow = "Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow"
        with patch(f"{flow}._ImportProgressWindow"), patch(f"{flow}.ModernMessageDialog"):
            layer, _ = loader._import_off_thread(self.path, "Allikas", [])
            result = loader._finish_import(layer, "Allikas", "")

        self.assertTrue(result.success)
        self.assertTrue(layer.hasScaleBasedVisibility())
        self.assertEqual(layer.minimumScale(), self.min_scale)

    def test_a_new_import_replaces_the_layer_of_the_same_name(self) -> None:
        loader = self._loader()
        with patch("Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow._ImportProgressWindow"):
            first, _ = loader._import_off_thread(self.path, "Allikas", [])
            first_id = first.id()
            second, _ = loader._import_off_thread(self.path, "Allikas", [])

        names = [layer.name() for layer in QgsProject.instance().mapLayers().values()]
        self.assertEqual(names, ["Allikas_memory"])
        self.assertIsNone(QgsProject.instance().mapLayer(first_id))
        self.assertIsNotNone(QgsProject.instance().mapLayer(second.id()))

    def test_a_cancel_request_stops_the_copy_without_a_layer(self) -> None:
        state = self.copy_state()
        state.cancel_requested.set()
        self.assertIsNone(self.copy(self.path, "Allikas", state))
        self.assertLess(state.done, FEATURES)

    def test_a_county_filter_copies_only_those_counties(self) -> None:
        state = self.copy_state()
        expression = self.counties.county_filter_expression(["Harju maakond"])
        layer = self.copy(self.path, "Allikas", state, expression)

        self.assertEqual(layer.featureCount(), HARJU_FEATURES)
        values = {feature["mk_nimi"] for feature in layer.getFeatures()}
        self.assertEqual(values, {"Harju maakond"})
        self.assertEqual((state.done, state.total, state.copied), (FEATURES, FEATURES, HARJU_FEATURES))

    def test_a_filtered_import_records_its_counties_on_the_layer(self) -> None:
        loader = self._loader()
        with patch("Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow._ImportProgressWindow"):
            layer, _ = loader._import_off_thread(self.path, "Allikas", ["Harju maakond", "Pärnu maakond"])

        self.assertEqual(layer.featureCount(), FEATURES - HARJU_FEATURES + 1)
        self.assertEqual(self.counties.import_counties(layer), ("Harju maakond", "Pärnu maakond"))

    def test_a_whole_import_records_no_counties(self) -> None:
        loader = self._loader()
        with patch("Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow._ImportProgressWindow"):
            layer, _ = loader._import_off_thread(self.path, "Allikas", [])
        self.assertEqual(self.counties.import_counties(layer), ())

    def test_the_counties_of_the_file_are_read_sorted(self) -> None:
        self.assertEqual(self.counties.read_counties(self.path), sorted(COUNTIES))

    def test_the_county_choice(self) -> None:
        loader = self._loader()
        picker = "Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow.ShpCountyPickerDialog.choose"
        cases = (
            (["Harju maakond"], (False, ["Harju maakond"])),
            (sorted(COUNTIES), (False, [])),  # all of them: no filter
            (None, (True, [])),  # cancelled
        )
        for answer, expected in cases:
            with self.subTest(answer=answer), patch(picker, return_value=answer):
                self.assertEqual(loader._choose_counties(self.path), expected)
                _flush_deleted_widgets()

    def test_a_file_without_county_field_asks_nothing(self) -> None:
        loader = self._loader()
        picker = "Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow.ShpCountyPickerDialog.choose"
        reader = "Kavitro_dev.modules.Property.FlowControllers.property_shp_import_flow.read_counties"
        with patch(picker) as choose, patch(reader, return_value=[]):
            self.assertEqual(loader._choose_counties(self.path), (False, []))
        choose.assert_not_called()
        _flush_deleted_widgets()

    def test_an_unreadable_source_gives_no_layer(self) -> None:
        state = self.copy_state()
        self.assertIsNone(self.copy(os.path.join(self.folder, "puudub.shp"), "Puudub", state))


class CountyPickerDialogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QgsApplication.instance() or QgsApplication([], False)
        from Kavitro_dev.modules.Property.dialogs.shp_county_picker_dialog import ShpCountyPickerDialog

        cls.dialog_class = ShpCountyPickerDialog

    def setUp(self) -> None:
        self.dialog = self.dialog_class(list(COUNTIES))

    def tearDown(self) -> None:
        self.dialog.hide()
        self.dialog.deleteLater()
        _flush_deleted_widgets()

    def test_all_counties_are_chosen_at_first(self) -> None:
        self.assertEqual(self.dialog.selected_counties(), list(COUNTIES))
        self.assertTrue(self.dialog.load_button.isEnabled())

    def test_load_is_off_while_nothing_is_chosen(self) -> None:
        from qgis.PyQt.QtCore import Qt

        self.dialog.all_checkbox.click()
        self.assertEqual(self.dialog.selected_counties(), [])
        self.assertFalse(self.dialog.load_button.isEnabled())

        self.dialog.county_list.item(1).setCheckState(Qt.CheckState.Checked)
        self.assertEqual(self.dialog.selected_counties(), ["Tartu maakond"])
        self.assertTrue(self.dialog.load_button.isEnabled())
        self.assertEqual(self.dialog.all_checkbox.checkState(), Qt.CheckState.PartiallyChecked)


class ArchivePlanPartialImportWarningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QgsApplication.instance() or QgsApplication([], False)
        from Kavitro_dev.modules.Property.dialogs.PropertyArchivePlanDialog import PropertyArchivePlanDialog

        cls.dialog_class = PropertyArchivePlanDialog

    def _warning_texts(self, import_counties) -> list[str]:
        from qgis.PyQt.QtWidgets import QLabel

        scope = Mock(county="Harju maakond", municipality="Saue vald", settlements=("Alliku küla",))
        dialog = self.dialog_class(scope=scope, candidates=[], import_counties=import_counties)
        try:
            return [label.text() for label in dialog.findChildren(QLabel) if label.objectName() == "PartialImportWarning"]
        finally:
            dialog.deleteLater()
            _flush_deleted_widgets()

    def test_a_partial_import_is_named_in_the_plan(self) -> None:
        texts = self._warning_texts(("Harju maakond", "Rapla maakond"))
        self.assertEqual(len(texts), 1)
        self.assertIn("Harju maakond, Rapla maakond", texts[0])

    def test_a_whole_import_shows_no_warning(self) -> None:
        self.assertEqual(self._warning_texts(()), [])


if __name__ == "__main__":
    unittest.main()
