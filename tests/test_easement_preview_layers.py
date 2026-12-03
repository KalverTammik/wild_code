"""The easement preview layers on real layers: names, the buffers, the final cut and the clean-up."""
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

from Kavitro_dev.engines.LayerCreationEngine import MailablGroupFolders
from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.languages.translation_keys import TranslationKeys
from Kavitro_dev.modules.easements.easement_preview_dialog import EasementPreviewDialog
from Kavitro_dev.modules.easements.preview_dialog import preview_layers_mixin as mixin_module
from Kavitro_dev.utils.layers import MemoryLayerResultService

D = EasementPreviewDialog
KEY = D._ROW_KEYS[0]
OTHER_KEY = D._ROW_KEYS[1]


def square(x: float, y: float, side: float, name: str, fields: str = "") -> QgsVectorLayer:
    layer = QgsVectorLayer(f"Polygon?crs=EPSG:3301{fields}", name, "memory")
    feature = QgsFeature(layer.fields())
    feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(x, y, x + side, y + side)))
    layer.dataProvider().addFeatures([feature])
    return layer


def host(**attrs) -> D:
    dialog = D.__new__(D)
    state = {
        "_lang": LanguageManager(), "_item_id": "5", "_item_number": "E-5",
        "_property_layer": None, "_final_preview_name": "", "_property_preview_name": "",
        "_preview_layer_names": set(), "_automation_running": False, "_calculated_property_area_sqm": {},
        "_final_area_sqm": 0.0, "_property_row_widgets": {},
        "_status_label": Mock(), "_distance_spin": Mock(), "_round_ends_checkbox": Mock(),
        "_rounded_corners_checkbox": Mock(), "_set_row_status": Mock(), "_refresh_layer_labels": Mock(),
        "_reset_area_calculations": Mock(), "_refresh_property_summary_card": Mock(),
        "_initialize_connected_property_flow": Mock(), "_clear_auto_selections": Mock(),
        "_finish_property_selection": Mock(),
    }
    state["_distance_spin"].value.return_value = 3.0
    state["_round_ends_checkbox"].isChecked.return_value = False
    state["_rounded_corners_checkbox"].isChecked.return_value = False
    state.update(attrs)
    for name, value in state.items():
        setattr(dialog, name, value)
    return dialog


class EasementPreviewLayerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)
        try:
            from processing.core.Processing import Processing
            from qgis.analysis import QgsNativeAlgorithms
            Processing.initialize()
            if not QgsApplication.processingRegistry().providerById("native"):
                QgsApplication.processingRegistry().addProvider(QgsNativeAlgorithms())
            import processing
            with contextlib.suppress(Exception):  # a headless run without initQgis() fails its first processing run
                processing.run("native:buffer", {"INPUT": square(0, 0, 1, "w"), "DISTANCE": 1, "OUTPUT": "memory:"})
        except Exception as exc:  # noqa: BLE001 - no processing in this environment
            raise unittest.SkipTest(f"QGIS processing unavailable: {exc}") from exc

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)
        self.dialog = host()

    def names(self) -> list[str]:
        return sorted(layer.name() for layer in QgsProject.instance().mapLayers().values())

    def add_named(self, name: str) -> QgsVectorLayer:
        layer = square(0, 0, 1, name)
        QgsProject.instance().addMapLayer(layer)
        return layer


class NamesAndStylesTest(EasementPreviewLayerCase):
    def test_each_layer_has_its_own_name_with_the_easement_number(self) -> None:
        names = {
            self.dialog._preview_name_for(KEY), self.dialog._preview_name_for(OTHER_KEY),
            self.dialog._cut_preview_name_for(KEY), self.dialog._merged_cut_preview_name(),
            self.dialog._final_preview_layer_name(),
        }

        self.assertEqual(len(names), 5)
        self.assertTrue(all("E-5" in name for name in names))

    def test_the_number_falls_back_to_the_id_and_then_to_a_dash(self) -> None:
        self.assertIn("· 5", host(_item_number="")._final_preview_layer_name())
        self.assertTrue(host(_item_number="", _item_id="")._final_preview_layer_name().endswith("· -"))

    def test_rounding_switches_the_buffer_styles(self) -> None:
        self.assertEqual((self.dialog._buffer_end_cap_style(), self.dialog._buffer_join_style()), (1, 1))
        rounded = host(_round_ends_checkbox=Mock(isChecked=Mock(return_value=True)),
                       _rounded_corners_checkbox=Mock(isChecked=Mock(return_value=True)))
        self.assertEqual((rounded._buffer_end_cap_style(), rounded._buffer_join_style()), (0, 0))

    def test_a_preview_layer_is_found_by_name_and_a_blank_or_unknown_name_is_not(self) -> None:
        layer = self.add_named("Eelvaade")

        self.assertIs(self.dialog._resolve_preview_layer_by_name("Eelvaade"), layer)
        self.assertIsNone(self.dialog._resolve_preview_layer_by_name(""))
        self.assertIsNone(self.dialog._resolve_preview_layer_by_name("Puudub"))

    def test_the_final_layer_is_found_by_the_remembered_or_the_default_name(self) -> None:
        final = self.add_named(self.dialog._final_preview_layer_name())

        self.assertIs(self.dialog._resolve_final_preview_layer(), final)
        self.dialog._final_preview_name = "Muu"
        self.assertIsNone(self.dialog._resolve_final_preview_layer())

    def test_an_existing_final_layer_is_used_and_a_missing_one_is_made(self) -> None:
        final = self.add_named(self.dialog._final_preview_layer_name())
        self.assertEqual(self.dialog._ensure_final_cut_layer(), (final, ""))

        QgsProject.instance().removeMapLayer(final.id())
        with patch.object(D, "_create_final_cut_preview", return_value="loodi") as create:
            self.assertEqual(self.dialog._ensure_final_cut_layer(), (None, "loodi"))
        create.assert_called_once_with(remove_other_previews_on_success=False)


class CreatePreviewTest(EasementPreviewLayerCase):
    def source(self) -> QgsVectorLayer:
        layer = square(0, 0, 10, "Võrk")
        QgsProject.instance().addMapLayer(layer)
        return layer

    def run_create(self, source):
        with patch.object(D, "_resolve_source_layer", return_value=source):
            self.dialog._create_preview(KEY)

    def test_a_missing_source_layer_is_reported_on_its_row(self) -> None:
        self.run_create(None)

        self.dialog._set_row_status.assert_called_once()
        self.assertEqual(self.dialog._set_row_status.call_args.args[0], KEY)
        self.assertEqual(self.names(), [])

    def test_a_source_without_selected_features_is_skipped(self) -> None:
        self.run_create(self.source())

        self.assertEqual(self.names(), ["Võrk"])
        self.assertEqual(self.dialog._preview_layer_names, set())

    def test_selected_features_are_buffered_into_a_preview_in_the_temporary_group(self) -> None:
        source = self.source()
        source.selectAll()

        self.run_create(source)

        name = self.dialog._preview_name_for(KEY)
        layer = QgsProject.instance().mapLayersByName(name)[0]
        self.assertEqual(self.dialog._preview_layer_names, {name})
        self.assertEqual(layer.customProperty("kavitro/easement_layer_key"), KEY)
        self.assertGreater(layer.getFeature(1).geometry().area(), 100.0)  # 10 x 10 widened by the 3 m buffer
        root = QgsProject.instance().layerTreeRoot()
        self.assertEqual(root.findLayer(layer.id()).parent().name(), MailablGroupFolders.SANDBOXING)
        self.dialog._status_label.setText.assert_called_once()

    def test_a_failed_buffer_is_reported_and_nothing_is_remembered(self) -> None:
        source = self.source()
        source.selectAll()
        with patch.object(mixin_module.LayerProcessingService, "buffer_selected_features", return_value=None):
            self.run_create(source)

        self.assertEqual(self.dialog._preview_layer_names, set())
        self.assertEqual(self.dialog._set_row_status.call_args.args[0], KEY)

    def test_removing_a_preview_forgets_its_name_and_refreshes_the_labels(self) -> None:
        name = self.dialog._preview_name_for(KEY)
        self.add_named(name)
        self.dialog._preview_layer_names.add(name)

        self.assertEqual(self.dialog._remove_preview(KEY), 1)

        self.assertEqual(self.names(), [])
        self.assertEqual(self.dialog._preview_layer_names, set())
        self.dialog._refresh_layer_labels.assert_called_once_with()
        self.assertEqual(self.dialog._remove_preview(KEY), 0)


class ClearingTest(EasementPreviewLayerCase):
    def populate(self) -> None:
        for name in (self.dialog._preview_name_for(KEY), self.dialog._preview_name_for(OTHER_KEY)):
            self.add_named(name)
            self.dialog._preview_layer_names.add(name)
        self.dialog._property_preview_name = "Omandid"
        self.dialog._final_preview_name = "Lõplik"
        self.add_named("Omandid")
        self.add_named("Lõplik")
        self.add_named("Võõras")

    def test_clearing_removes_every_preview_and_forgets_their_names(self) -> None:
        self.populate()

        self.dialog._clear_previews()

        self.assertEqual(self.names(), ["Võõras"])
        self.assertEqual((self.dialog._property_preview_name, self.dialog._final_preview_name), ("", ""))
        self.assertEqual(self.dialog._preview_layer_names, set())
        self.dialog._clear_auto_selections.assert_called_once_with()
        self.dialog._reset_area_calculations.assert_called_once_with()

    def test_everything_but_the_final_layer_can_be_removed(self) -> None:
        self.populate()

        self.assertEqual(self.dialog._remove_non_final_preview_layers(), 3)

        self.assertEqual(self.names(), ["Lõplik", "Võõras"])
        self.assertEqual(self.dialog._property_preview_name, "")

    def test_a_rerun_clears_and_starts_the_property_flow_again_but_never_twice_at_once(self) -> None:
        self.populate()

        self.dialog._rerun_automation()

        self.assertEqual(self.names(), ["Võõras"])
        self.dialog._initialize_connected_property_flow.assert_called_once_with(refresh_from_backend=False)
        self.assertFalse(self.dialog._automation_running)

        self.dialog._automation_running = True
        self.dialog._rerun_automation()
        self.dialog._initialize_connected_property_flow.assert_called_once()

    def test_a_clean_up_that_fails_for_one_name_goes_on_with_the_rest_and_logs(self) -> None:
        self.add_named("a")
        self.add_named("c")
        real = MemoryLayerResultService.remove_existing

        def fail_for_b(name, **kwargs):
            if name == "b":
                raise RuntimeError("gone")
            return real(name, **kwargs)

        with patch.object(mixin_module.MemoryLayerResultService, "remove_existing", side_effect=fail_for_b), \
                patch.object(mixin_module, "PythonFailLogger") as logger:
            self.dialog._cleanup_named_layers(["a", "", "b", "c"])

        self.assertEqual(self.names(), [])
        self.assertEqual(logger.log_exception.call_args.kwargs["event"], "easement_named_layers_cleanup_failed")


class FinalCutTest(EasementPreviewLayerCase):
    def setUp(self) -> None:
        super().setUp()
        self.property_layer = square(0, 0, 10, "Kinnistud")
        QgsProject.instance().addMapLayer(self.property_layer)
        self.dialog = host(_property_layer=self.property_layer)
        self.dialog._apply_final_cut_area_calculations = Mock()

    def preview_overlapping_the_property(self) -> None:
        preview = square(5, 0, 10, self.dialog._preview_name_for(KEY))  # covers 5 x 10 of the property
        QgsProject.instance().addMapLayer(preview)

    def test_without_a_property_layer_the_final_layer_goes_and_nothing_is_made(self) -> None:
        self.dialog._property_layer = None
        self.dialog._final_preview_name = "Lõplik"
        self.add_named("Lõplik")

        self.assertEqual(self.dialog._create_final_cut_preview(), "")

        self.assertEqual(self.names(), ["Kinnistud"])
        self.assertEqual(self.dialog._final_preview_name, "")
        self.dialog._reset_area_calculations.assert_called_once_with()

    def test_without_any_preview_the_cut_is_skipped_and_says_so(self) -> None:
        message = self.dialog._create_final_cut_preview()

        self.assertEqual(message, LanguageManager().translate(TranslationKeys.EASEMENT_PREVIEW_FINAL_SKIPPED))
        self.assertEqual(self.names(), ["Kinnistud"])
        self.assertEqual(self.dialog._final_preview_name, "")

    def test_the_final_cut_is_the_part_of_the_buffers_that_lies_on_the_properties(self) -> None:
        self.preview_overlapping_the_property()

        message = self.dialog._create_final_cut_preview()

        final_name = self.dialog._final_preview_layer_name()
        final = QgsProject.instance().mapLayersByName(final_name)[0]
        self.assertAlmostEqual(sum(f.geometry().area() for f in final.getFeatures()), 50.0, delta=0.5)
        self.assertEqual(self.dialog._final_preview_name, final_name)
        self.assertIn(final_name, message)
        self.dialog._apply_final_cut_area_calculations.assert_called_once()

    def test_the_helper_layers_of_the_cut_do_not_stay_in_the_project(self) -> None:
        self.preview_overlapping_the_property()

        self.dialog._create_final_cut_preview()

        self.assertEqual(self.names(), sorted([
            "Kinnistud", self.dialog._preview_name_for(KEY), self.dialog._final_preview_layer_name()]))

    def test_the_button_can_drop_the_other_previews_once_the_final_layer_exists(self) -> None:
        self.preview_overlapping_the_property()
        self.dialog._preview_layer_names.add(self.dialog._preview_name_for(KEY))

        self.dialog._create_final_cut_from_button()

        self.assertEqual(self.names(), sorted(["Kinnistud", self.dialog._final_preview_layer_name()]))
        self.dialog._status_label.setText.assert_called_once()
        self.assertIn("1", self.dialog._status_label.setText.call_args.args[0])

    def test_a_failing_merge_removes_the_helper_layers_and_says_so(self) -> None:
        self.preview_overlapping_the_property()
        with patch.object(mixin_module.LayerProcessingService, "merge_layers", return_value=None):
            message = self.dialog._create_final_cut_preview()

        self.assertEqual(message, LanguageManager().translate(TranslationKeys.EASEMENT_PREVIEW_FINAL_FAILED))
        self.assertEqual(self.names(), sorted(["Kinnistud", self.dialog._preview_name_for(KEY)]))

    def test_a_failing_dissolve_leaves_no_final_name(self) -> None:
        self.preview_overlapping_the_property()
        with patch.object(mixin_module.LayerProcessingService, "dissolve_layer", return_value=None):
            message = self.dialog._create_final_cut_preview()

        self.assertEqual(message, LanguageManager().translate(TranslationKeys.EASEMENT_PREVIEW_FINAL_FAILED))
        self.assertEqual(self.dialog._final_preview_name, "")
        self.assertEqual(self.names(), sorted(["Kinnistud", self.dialog._preview_name_for(KEY)]))


class FinalCutAreaTest(EasementPreviewLayerCase):
    def test_without_a_final_or_property_layer_the_areas_are_reset(self) -> None:
        self.dialog._apply_final_cut_area_calculations(None)
        self.dialog._reset_area_calculations.assert_called_once_with()

        final = square(0, 0, 1, "f")
        self.dialog._apply_final_cut_area_calculations(final)
        self.assertEqual(self.dialog._reset_area_calculations.call_count, 2)

    def test_the_areas_come_from_the_final_layer_and_the_property_layer(self) -> None:
        final, properties = square(0, 0, 5, "f"), square(0, 0, 10, "p")
        self.dialog._property_layer = properties
        self.dialog._property_row_widgets = {"1": object()}
        self.dialog._refresh_property_area_label = Mock()
        with patch.object(mixin_module, "property_cut_areas", return_value=({"1": 25.0}, 25.0)) as areas:
            self.dialog._apply_final_cut_area_calculations(final)

        areas.assert_called_once_with(final, properties)
        self.assertEqual((self.dialog._calculated_property_area_sqm, self.dialog._final_area_sqm), ({"1": 25.0}, 25.0))
        self.dialog._refresh_property_area_label.assert_called_once_with("1")


if __name__ == "__main__":
    unittest.main()
