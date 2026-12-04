"""Changing a record's location on a temporary layer: the shared session, its controller, and Works as a point."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qgis.core import QgsApplication, QgsGeometry, QgsPointXY, QgsProject, QgsRectangle, QgsVectorLayer, QgsWkbTypes

from Kavitro_dev.engines.LayerCreationEngine import MailablGroupFolders
from Kavitro_dev.languages.translation_keys import TranslationKeys
from Kavitro_dev.modules.works import works_location
from Kavitro_dev.ui.map_tools import geometry_edit_controller as controller_module
from Kavitro_dev.ui.map_tools.geometry_edit_controller import GeometryEditController
from Kavitro_dev.utils.layers import geometry_edit_session as session_module
from Kavitro_dev.utils.layers.geometry_edit_session import (
    GEOMETRY_EDIT_PROPERTY, GeometryEditError, GeometryEditSession, GeometryKind, GeometrySpec, GeometrySpecs,
)

POINT = {"type": "Point", "coordinates": [542000.0, 6588000.0], "icon": "x", "color": "#111111"}
SQUARE = {"type": "Polygon", "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]}


def spec(kind=GeometryKind.POLYGON, **options) -> GeometrySpec:
    return GeometrySpec(kind=kind, save=options.pop("save", Mock(return_value=True)), **options)


class QgisCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)

    def session(self, geometry=None, kind=GeometryKind.POLYGON, **options) -> GeometryEditSession:
        item = {"id": "12", "geometry": geometry}
        made = GeometryEditSession(module_name="works", item=item, spec=spec(kind, **options), layer_name="Asukoht · 12")
        self.addCleanup(made.close)
        return made

    def layer_names(self) -> list[str]:
        return sorted(layer.name() for layer in QgsProject.instance().mapLayers().values())


class SessionLayerTest(QgisCase):
    def test_the_current_location_is_put_on_a_temporary_layer_in_the_temporary_group(self) -> None:
        session = self.session(POINT, GeometryKind.POINT)

        layer = session.layer
        self.assertEqual(layer.featureCount(), 1)
        self.assertEqual(layer.geometryType(), QgsWkbTypes.GeometryType.PointGeometry)
        self.assertEqual(layer.crs().authid(), "EPSG:3301")
        self.assertEqual(layer.customProperty(GEOMETRY_EDIT_PROPERTY), "works:12")
        parent = QgsProject.instance().layerTreeRoot().findLayer(layer.id()).parent()
        self.assertEqual((parent.name(), parent.parent().name()), (MailablGroupFolders.SANDBOXING, MailablGroupFolders.MAILABL_MAIN))

    def test_a_record_without_a_location_gets_an_empty_layer_of_the_module_kind(self) -> None:
        session = self.session(None, GeometryKind.LINE)

        self.assertFalse(session.has_shape)
        self.assertEqual(session.kind, GeometryKind.LINE)
        self.assertEqual(session.layer.geometryType(), QgsWkbTypes.GeometryType.LineGeometry)

    def test_a_location_of_another_kind_keeps_its_own_kind(self) -> None:
        session = self.session(POINT, GeometryKind.POLYGON)

        self.assertEqual(session.kind, GeometryKind.POINT)

    def test_a_location_given_as_json_text_is_read_and_broken_text_counts_as_none(self) -> None:
        self.assertTrue(self.session(json.dumps(SQUARE)).has_shape)
        self.assertFalse(self.session("{not json").has_shape)

    def test_closing_removes_the_layer_and_closing_again_or_after_the_user_did_is_safe(self) -> None:
        session = self.session(SQUARE)
        session.layer.startEditing()

        session.close()
        session.close()

        self.assertEqual(self.layer_names(), [])
        other = self.session(SQUARE)
        QgsProject.instance().removeMapLayer(other.layer.id())
        other.layer = None
        other.close()


class SessionPayloadTest(QgisCase):
    def test_unsaved_edits_are_what_is_sent(self) -> None:
        session = self.session(SQUARE)
        layer = session.layer
        layer.startEditing()
        feature = next(layer.getFeatures())
        layer.changeGeometry(feature.id(), QgsGeometry.fromRect(QgsRectangle(0, 0, 20, 10)))

        payload = session.payload()

        self.assertEqual(payload["type"], "Polygon")
        self.assertAlmostEqual(QgsGeometry.fromPolygonXY([[QgsPointXY(*xy) for xy in payload["coordinates"][0]]]).area(), 200)

    def test_several_areas_are_joined_into_one(self) -> None:
        session = self.session(SQUARE)
        layer = session.layer
        layer.startEditing()
        extra = next(layer.getFeatures())
        extra.setGeometry(QgsGeometry.fromRect(QgsRectangle(5, 0, 15, 10)))
        layer.addFeature(extra)

        geometry = session.edited_geometry()

        self.assertAlmostEqual(geometry.area(), 150.0)
        self.assertEqual(session.payload()["type"], "Polygon")

    def test_several_lines_are_kept_together(self) -> None:
        session = self.session({"type": "LineString", "coordinates": [[0, 0], [5, 0]]}, GeometryKind.LINE)
        layer = session.layer
        layer.startEditing()
        extra = next(layer.getFeatures())
        extra.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(0, 5), QgsPointXY(5, 5)]))
        layer.addFeature(extra)

        self.assertEqual(session.payload()["type"], "MultiLineString")

    def test_nothing_drawn_or_two_points_cannot_be_sent(self) -> None:
        with self.assertRaises(GeometryEditError) as empty:
            self.session(None).payload()
        self.assertEqual(empty.exception.args[0], "GEOMETRY_EDIT_EMPTY")

        session = self.session(POINT, GeometryKind.POINT)
        session.layer.startEditing()
        session.layer.addFeature(next(session.layer.getFeatures()))
        with self.assertRaises(GeometryEditError) as two:
            session.payload()
        self.assertEqual(two.exception.args[0], "GEOMETRY_EDIT_ONE_POINT")
        self.assertTrue(hasattr(TranslationKeys, "GEOMETRY_EDIT_EMPTY") and hasattr(TranslationKeys, "GEOMETRY_EDIT_ONE_POINT"))

    def test_the_record_keeps_its_style_unless_the_module_sets_one(self) -> None:
        kept = self.session(POINT, GeometryKind.POINT).payload()
        self.assertEqual((kept["icon"], kept["color"]), ("x", "#111111"))
        self.assertEqual(kept["coordinates"], [542000.0, 6588000.0])

        styled = self.session(POINT, GeometryKind.POINT, style=lambda payload, item: {**payload, "icon": "y"}).payload()
        self.assertEqual(styled["icon"], "y")
        self.assertNotIn("color", styled)


class WorksLocationTest(QgisCase):
    def test_a_work_is_a_point_with_the_works_icon_and_its_status_colour(self) -> None:
        spec_ = works_location.works_geometry_spec()
        self.assertEqual(spec_.kind, GeometryKind.POINT)

        payload = spec_.style({"type": "Point", "coordinates": [1, 2]}, {"status": {"color": "#00ff00"}})

        self.assertEqual(payload["icon"], works_location.WorksLayerService.BACKEND_GEOMETRY_ICON)
        self.assertEqual(payload["iconColor"].lower(), "#00ff00")
        self.assertEqual(spec_.style({"type": "Point", "coordinates": [1, 2]}, {})["icon"],
                         works_location.WorksLayerService.BACKEND_GEOMETRY_ICON)

    def test_saving_a_work_does_not_write_the_works_layer(self) -> None:
        self.assertFalse(hasattr(works_location, "WorksSyncService"))


class ModeRuleTest(QgisCase):
    def test_only_geospatial_mode_changes_locations_through_kavitro(self) -> None:
        for mode, expected in (("geospatial", True), ("manual", False)):
            with self.subTest(mode=mode), patch.object(session_module, "SettingsService") as settings:
                settings.return_value.geospatial_setup_mode.return_value = mode
                self.assertIs(session_module.edits_through_kavitro(), expected)

    def test_the_module_layer_is_read_again_after_saving(self) -> None:
        layer = Mock(spec=QgsVectorLayer)
        layer.isValid.return_value = True
        with patch.object(session_module, "SettingsService"), \
                patch.object(session_module.MapHelpers, "resolve_unique_layer", return_value=layer):
            session_module.refresh_module_layer("project")
        layer.dataProvider.return_value.reloadData.assert_called_once_with()
        layer.triggerRepaint.assert_called_once_with()

    def test_a_missing_module_layer_is_not_an_error(self) -> None:
        with patch.object(session_module, "SettingsService"), \
                patch.object(session_module.MapHelpers, "resolve_unique_layer", return_value=None):
            session_module.refresh_module_layer("project")


class ControllerTest(QgisCase):
    MODULE = "test_location"

    def setUp(self) -> None:
        super().setUp()
        self.save = Mock(return_value=True)
        GeometrySpecs.register(self.MODULE, GeometrySpec(kind=GeometryKind.POINT, save=self.save))
        self.refresh = patch.object(controller_module, "refresh_module_layer").start()
        self.addCleanup(GeometrySpecs._specs.pop, self.MODULE, None)
        self.addCleanup(GeometryEditController.close_all)
        interface = Mock()
        interface.mainWindow.return_value = None
        self.dialogs = patch.object(controller_module, "ModernMessageDialog").start()
        patch.object(controller_module, "iface", interface).start()
        self.edit_tool = patch.object(controller_module.ModuleFeatureEditController, "_trigger_edit_action").start()
        self.add_tool = patch.object(controller_module.ModuleFeatureDrawController, "_trigger_iface_action").start()
        patch.object(controller_module, "start_worker", side_effect=lambda worker: worker.run()).start()
        self.addCleanup(patch.stopall)

    def start(self, geometry=POINT) -> GeometryEditController:
        self.assertTrue(GeometryEditController.start(self.MODULE, {"id": "12", "geometry": geometry}, title="T-12"))
        return GeometryEditController._active[(self.MODULE, "12")]

    def test_a_module_without_a_location_or_a_record_without_id_does_not_start(self) -> None:
        self.assertFalse(GeometryEditController.start("letter", {"id": "1"}, title="x"))
        self.assertFalse(GeometryEditController.start(self.MODULE, {"id": ""}, title="x"))
        self.assertEqual(self.layer_names(), [])

    def test_an_existing_location_opens_the_edit_tool_and_an_empty_one_the_draw_tool(self) -> None:
        controller = self.start()
        layer = controller._session.layer
        self.assertTrue(layer.isEditable())
        self.edit_tool.assert_called_once_with(layer)
        controller._finish()

        self.start(geometry=None)
        self.add_tool.assert_called_once_with("actionAddFeature")

    def test_opening_the_same_record_again_reuses_its_layer(self) -> None:
        first = self.start()
        self.assertTrue(GeometryEditController.start(self.MODULE, {"id": "12", "geometry": POINT}, title="T-12"))

        self.assertIs(GeometryEditController._active[(self.MODULE, "12")], first)
        self.assertEqual(len(self.layer_names()), 1)

    def test_saving_writes_kavitro_then_reads_the_module_layer_again_and_removes_the_temporary_one(self) -> None:
        controller = self.start()

        controller._save()

        item_id, payload = self.save.call_args.args
        self.assertEqual((item_id, payload["type"]), ("12", "Point"))
        self.refresh.assert_called_once_with(self.MODULE)
        self.assertEqual(self.layer_names(), [])
        self.assertNotIn((self.MODULE, "12"), GeometryEditController._active)
        self.dialogs.show_info.assert_called_once()

    def test_a_failed_save_keeps_the_layer_to_try_again(self) -> None:
        self.save.return_value = False
        controller = self.start()

        controller._save()

        self.assertEqual(len(self.layer_names()), 1)
        self.assertFalse(controller._panel._busy)
        self.refresh.assert_not_called()
        self.dialogs.show_warning.assert_called_once()

    def test_nothing_drawn_is_not_sent(self) -> None:
        controller = self.start(geometry=None)

        controller._save()

        self.save.assert_not_called()
        self.dialogs.show_warning.assert_called_once()

    def test_cancel_or_closing_the_window_drops_the_layer_without_saving(self) -> None:
        controller = self.start()
        controller._panel.close()

        self.assertEqual(self.layer_names(), [])
        self.save.assert_not_called()

    def test_the_window_stays_while_kavitro_is_written(self) -> None:
        controller = self.start()
        controller._panel.set_busy(True)

        controller._panel.close()

        self.assertIn((self.MODULE, "12"), GeometryEditController._active)

    def test_removing_the_temporary_layer_ends_the_session(self) -> None:
        controller = self.start()

        QgsProject.instance().removeMapLayer(controller._session.layer.id())

        self.assertNotIn((self.MODULE, "12"), GeometryEditController._active)

    def test_a_new_qgis_project_ends_every_session(self) -> None:
        self.start()

        QgsProject.instance().clear()

        self.assertEqual(GeometryEditController._active, {})


if __name__ == "__main__":
    unittest.main()
