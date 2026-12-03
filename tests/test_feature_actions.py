"""Copying, finding and deleting property features on real layers, and the helpers every layer flow shares."""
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
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsFields, QgsGeometry, QgsPointXY,
    QgsProject, QgsVectorLayer, QgsWkbTypes,
)

from Kavitro_dev.constants.cadastral_fields import Katastriyksus as F
from Kavitro_dev.utils import qt_objects
from Kavitro_dev.utils.MapTools import MapHelpers as maphelpers_module
from Kavitro_dev.utils.MapTools.MapHelpers import FeatureActions, LayerLookupError, MapHelpers
from Kavitro_dev.utils.property.ArchiveLayerHandler import GPKGHelpers


def numbered_layer(numbers=("1", "2", "3"), *, extra: str = "") -> QgsVectorLayer:
    layer = QgsVectorLayer(f"Point?crs=EPSG:3301&field={F.tunnus}:string{extra}", "kinnistud", "memory")
    features = []
    for number in numbers:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(int(number), 1)))
        feature[F.tunnus] = number
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


class LayerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)


class FindFeaturesTest(LayerCase):
    def test_the_wanted_numbers_are_found_and_the_others_are_not(self) -> None:
        found = MapHelpers.find_features_by_fields_and_values(numbered_layer(), F.tunnus, ["1", "3", "9"])

        self.assertEqual(sorted(feature[F.tunnus] for feature in found), ["1", "3"])

    def test_nothing_to_look_for_finds_nothing(self) -> None:
        self.assertEqual(MapHelpers.find_features_by_fields_and_values(numbered_layer(), F.tunnus, []), [])
        self.assertEqual(MapHelpers.find_features_by_fields_and_values(None, F.tunnus, ["1"]), [])

    def test_a_layer_without_the_field_gives_nothing_or_an_error_when_asked_to_be_strict(self) -> None:
        layer = numbered_layer()

        self.assertEqual(MapHelpers.find_features_by_fields_and_values(layer, "puudub", ["1"]), [])
        with self.assertRaises(LayerLookupError):
            MapHelpers.find_features_by_fields_and_values(layer, "puudub", ["1"], strict=True)

    def test_a_layer_that_cannot_be_read_is_a_miss_or_an_error_when_strict(self) -> None:
        layer = numbered_layer()
        with patch.object(QgsVectorLayer, "getFeatures", side_effect=RuntimeError("provider gone")), \
                patch.object(maphelpers_module, "PythonFailLogger"):
            self.assertEqual(MapHelpers.find_features_by_fields_and_values(layer, F.tunnus, ["1"]), [])
            with self.assertRaises(LayerLookupError):
                MapHelpers.find_features_by_fields_and_values(layer, F.tunnus, ["1"], strict=True)

    def test_quoting_keeps_a_quote_in_a_number_from_breaking_the_filter(self) -> None:
        self.assertEqual(MapHelpers.build_subset_in_clause("tunnus", ["a'b", None, "a'b", "c"]), "\"tunnus\" IN ('a''b','c')")
        self.assertEqual(MapHelpers.build_subset_in_clause("tunnus", []), "")


class DeleteFeaturesTest(LayerCase):
    def test_matching_features_are_deleted_and_the_change_is_saved(self) -> None:
        layer = numbered_layer()

        ok, ids, error = FeatureActions.delete_features_by_field_values(layer, F.tunnus, ["1", "2"])

        self.assertEqual((ok, len(ids), error), (True, 2, ""))
        self.assertEqual([feature[F.tunnus] for feature in layer.getFeatures()], ["3"])
        self.assertFalse(layer.isEditable())

    def test_nothing_to_delete_is_not_a_failure(self) -> None:
        layer = numbered_layer()

        self.assertEqual(FeatureActions.delete_features_by_field_values(layer, F.tunnus, ["9"]), (True, [], ""))
        self.assertEqual(FeatureActions.delete_features_by_field_values(layer, F.tunnus, []), (False, [], ""))
        self.assertEqual(layer.featureCount(), 3)

    def test_a_layer_the_user_is_editing_is_left_alone(self) -> None:
        layer = numbered_layer()
        layer.startEditing()

        ok, ids, error = FeatureActions.delete_features_by_field_values(layer, F.tunnus, ["1"])

        self.assertFalse(ok)
        self.assertEqual(len(ids), 1)
        self.assertIn(layer.name(), error)
        self.assertTrue(layer.isEditable())
        self.assertEqual(layer.featureCount(), 3)

    def test_a_failed_save_rolls_back_and_says_why(self) -> None:
        layer = numbered_layer()
        with patch.object(QgsVectorLayer, "commitChanges", return_value=False), \
                patch.object(QgsVectorLayer, "commitErrors", return_value=["locked", "disk"]):
            ok, ids, error = FeatureActions.delete_features_by_field_values(layer, F.tunnus, ["1"])

        self.assertEqual((ok, len(ids), error), (False, 1, "locked; disk"))
        self.assertFalse(layer.isEditable())
        self.assertEqual(layer.featureCount(), 3)

    def test_an_error_while_deleting_is_returned_after_a_rollback(self) -> None:
        layer = numbered_layer()
        with patch.object(QgsVectorLayer, "deleteFeatures", side_effect=RuntimeError("provider gone")):
            ok, _ids, error = FeatureActions.delete_features_by_field_values(layer, F.tunnus, ["1"])

        self.assertEqual((ok, error), (False, "provider gone"))
        self.assertFalse(layer.isEditable())


class CopyFeatureTest(LayerCase):
    def source_feature(self) -> QgsFeature:
        layer = numbered_layer(("5",), extra="&field=lisa:string")
        feature = next(layer.getFeatures())
        feature["lisa"] = "väärtus"
        return feature

    def test_a_layer_that_is_not_being_edited_gets_nothing(self) -> None:
        target = numbered_layer(())

        copied, error = FeatureActions.copy_feature_to_layer(self.source_feature(), target)

        self.assertFalse(copied)
        self.assertTrue(error)
        self.assertEqual(target.featureCount(), 0)

    def test_geometry_and_the_fields_both_layers_have_are_copied_and_overrides_win(self) -> None:
        target = numbered_layer((), extra="&field=lisa:string&field=oma:string")
        target.startEditing()

        copied, error = FeatureActions.copy_feature_to_layer(
            self.source_feature(), target, attribute_overrides={"oma": "ette antud", "puudub": "x"})

        self.assertEqual((copied, error), (True, ""))
        feature = next(target.getFeatures())
        self.assertEqual((feature[F.tunnus], feature["lisa"], feature["oma"]), ("5", "väärtus", "ette antud"))
        self.assertEqual(feature.geometry().asPoint(), QgsPointXY(5, 1))

    def test_a_legacy_fid_gets_the_next_free_number(self) -> None:
        target = numbered_layer((), extra=f"&field={F.fid}:integer")
        for number in (1, 2, 4):
            feature = QgsFeature(target.fields())
            feature[F.fid] = number
            target.dataProvider().addFeatures([feature])
        target.startEditing()

        FeatureActions.copy_feature_to_layer(self.source_feature(), target)

        self.assertEqual(sorted(int(feature[F.fid]) for feature in target.getFeatures()), [1, 2, 3, 4])

    def test_a_geopackage_fid_is_left_to_the_provider(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = os.path.join(folder, "k.gpkg")
            fields = QgsFields()
            fields.append(QgsField(F.tunnus, QMetaType.Type.QString))
            self.assertTrue(GPKGHelpers.create_empty_gpkg_layer(
                gpkg_path=path, layer_name="k", geometry_type=QgsWkbTypes.Type.Point,
                crs=QgsCoordinateReferenceSystem("EPSG:3301"), fields=fields, overwrite=False))
            target = GPKGHelpers.load_layer_from_gpkg(path, "k")
            target.startEditing()

            copied, error = FeatureActions.copy_feature_to_layer(self.source_feature(), target)
            self.assertEqual((copied, error), (True, ""))
            self.assertTrue(target.commitChanges())

            self.assertEqual([feature[F.tunnus] for feature in target.getFeatures()], ["5"])
            QgsProject.instance().removeMapLayer(target.id())

    def test_a_search_field_is_filled_when_the_layer_has_one(self) -> None:
        target = numbered_layer((), extra=f"&field={F.search_field}:string")
        target.startEditing()

        FeatureActions.copy_feature_to_layer(self.source_feature(), target)

        self.assertTrue(next(target.getFeatures())[F.search_field])


class LayerVisibilityTest(LayerCase):
    def test_a_hidden_layer_is_shown_and_made_the_active_one(self) -> None:
        layer = numbered_layer()
        QgsProject.instance().addMapLayer(layer)
        node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
        node.setItemVisibilityChecked(False)
        interface = Mock()
        with patch.object(maphelpers_module, "iface", interface):
            MapHelpers.ensure_layer_visible(layer, make_active=True)

        self.assertTrue(node.isVisible())
        interface.setActiveLayer.assert_called_once_with(layer)

    def test_without_a_gui_or_a_layer_in_the_tree_nothing_fails(self) -> None:
        layer = numbered_layer()
        with patch.object(maphelpers_module, "iface", None):
            MapHelpers.ensure_layer_visible(layer, make_active=True)
            MapHelpers.ensure_layer_visible(None, make_active=True)


class QtObjectsTest(LayerCase):
    def test_none_and_deleted_wrappers_are_deleted_and_a_plain_object_is_not_judged(self) -> None:
        from qgis.PyQt import sip
        from qgis.PyQt.QtWidgets import QWidget

        live = QWidget()
        self.assertFalse(qt_objects.is_deleted(live))
        self.assertTrue(qt_objects.is_usable(live))
        sip.delete(live)

        self.assertTrue(qt_objects.is_deleted(None))
        self.assertTrue(qt_objects.is_deleted(live))
        self.assertFalse(qt_objects.is_usable(live))
        self.assertFalse(qt_objects.is_deleted(object()))
        self.assertFalse(qt_objects.is_usable(object()))
        self.assertFalse(qt_objects.is_usable(None))

    def test_a_usable_layer_is_a_live_one_that_qgis_can_read(self) -> None:
        self.assertTrue(qt_objects.is_usable_layer(numbered_layer()))
        self.assertFalse(qt_objects.is_usable_layer(QgsVectorLayer("not-a-real-uri", "x", "ogr")))
        self.assertFalse(qt_objects.is_usable_layer(None))
        self.assertFalse(qt_objects.is_usable_layer(Mock()))


if __name__ == "__main__":
    unittest.main()
