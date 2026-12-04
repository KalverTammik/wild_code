"""With Geospatial active the map button finds a project on Geospatial's own layer, which has kavitro_id and no ext_project_id."""
from __future__ import annotations

import contextlib
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsProject, QgsRectangle, QgsVectorLayer

from Kavitro_dev.constants.layer_constants import GEOSPATIAL_PROJECT_LAYER_NAME
from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.languages.translation_keys import TranslationKeys
from Kavitro_dev.modules.projects import projects_card_actions as card_actions_module
from Kavitro_dev.utils.layers import geometry_edit_session as location_module
from Kavitro_dev.utils.layers import module_layer_service_base as base_module
from Kavitro_dev.modules.projects.projects_layer_service import ProjectsLayerService
from Kavitro_dev.utils.settings_service import SettingsService
from Kavitro_dev.widgets.DataDisplayWidgets import module_action_buttons as buttons_module
from Kavitro_dev.utils.MapTools import module_item_focus_service as focus_module
from Kavitro_dev.utils.MapTools.module_item_focus_service import ModuleItemFocusService

PROJECT = "project"


class _Settings:
    def __init__(self, mode: str, layer_id: str = "") -> None:
        self._mode = mode
        self._layer_id = layer_id

    def geospatial_setup_mode(self) -> str:
        return self._mode

    def module_main_layer_name(self, _module: str) -> str:
        return self._layer_id

    effective_main_layer_name = SettingsService.effective_main_layer_name


def _layer(id_field: str, project_id: str) -> QgsVectorLayer:
    layer = QgsVectorLayer(f"MultiPolygon?crs=EPSG:3301&field={id_field}:string", "projektid", "memory")
    feature = QgsFeature(layer.fields())
    feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(0, 0, 10, 10)))
    feature[id_field] = project_id
    layer.dataProvider().addFeatures([feature])
    return layer


class GeospatialProjectFocusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def focus(self, layer: QgsVectorLayer, mode: str, item_id: str = "42"):
        select = patch.object(focus_module.MapHelpers, "select_features_by_ids")
        visible = patch.object(focus_module.MapHelpers, "ensure_layer_visible")
        with patch.object(focus_module, "SettingsService", return_value=_Settings(mode, layer.id())), \
                patch.object(focus_module.MapHelpers, "resolve_unique_layer", return_value=layer), select as selected, visible:
            return ModuleItemFocusService.focus_item_on_map(PROJECT, item_id), selected

    def test_geospatial_mode_finds_the_project_by_kavitro_id(self) -> None:
        found, selected = self.focus(_layer("kavitro_id", "42"), "geospatial")

        self.assertTrue(found)
        self.assertEqual(selected.call_args.args[1], [1])
        self.assertTrue(selected.call_args.kwargs["zoom"])

    def test_an_unknown_project_is_not_found(self) -> None:
        found, selected = self.focus(_layer("kavitro_id", "42"), "geospatial", item_id="7")

        self.assertFalse(found)
        selected.assert_not_called()

    def test_manual_mode_keeps_the_ext_field(self) -> None:
        self.assertFalse(self.focus(_layer("kavitro_id", "42"), "manual")[0])
        self.assertTrue(self.focus(_layer("ext_project_id", "42"), "manual")[0])

    def test_the_plugin_layer_still_works_in_geospatial_mode(self) -> None:
        self.assertTrue(self.focus(_layer("ext_project_id", "42"), "geospatial")[0])

    def test_a_layer_without_any_id_field_a_blank_item_or_an_unsupported_module_focus_nothing(self) -> None:
        found, selected = self.focus(_layer("muu_valja", "42"), "geospatial")
        self.assertFalse(found)
        selected.assert_not_called()
        self.assertFalse(self.focus(_layer("kavitro_id", "42"), "geospatial", item_id="  ")[0])
        self.assertFalse(ModuleItemFocusService.focus_item_on_map("property", "42"))
        self.assertFalse(ModuleItemFocusService.focus_item_on_map(None, "42"))

    def test_other_modules_are_not_changed(self) -> None:
        with patch.object(focus_module, "SettingsService", return_value=_Settings("geospatial")):
            self.assertNotIn("kavitro_id", ModuleItemFocusService.layer_id_field_candidates("works"))
            self.assertEqual(ModuleItemFocusService.layer_id_field_candidates(PROJECT)[0], "kavitro_id")


class _Store:
    """A settings object with the real SettingsService logic over a dict."""

    def __init__(self, mode: str, main_layer: str = "") -> None:
        self.values = {"mode": mode, "main": main_layer}

    def geospatial_setup_mode(self) -> str:
        return self.values["mode"]

    def module_main_layer_name(self, _module: str, value=None, **_kwargs) -> str:
        if value is not None:
            self.values["main"] = value
        return self.values["main"]

    effective_main_layer_name = SettingsService.effective_main_layer_name


class LayerFoundByNameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)
        self.layer = _layer("kavitro_id", "42")
        self.layer.setName("Kavitro projektid")
        QgsProject.instance().addMapLayer(self.layer)

    def resolve(self, store: _Store):
        with patch.object(base_module, "SettingsService", return_value=store):
            return ProjectsLayerService.resolve_main_layer(dialogs=None)

    def test_geospatial_mode_finds_the_layer_by_its_name_without_a_setting(self) -> None:
        store = _Store("geospatial")

        self.assertIs(self.resolve(store), self.layer)
        self.assertEqual(store.values["main"], "")

    def test_manual_mode_still_needs_the_setting(self) -> None:
        self.assertIsNone(self.resolve(_Store("manual")))
        store = _Store("manual", self.layer.name())
        self.assertIs(self.resolve(store), self.layer)
        self.assertEqual(store.values["main"], self.layer.id())

    def test_other_modules_ignore_the_name(self) -> None:
        self.assertEqual(_Store("geospatial", "x").effective_main_layer_name("works"), "x")


class MapButtonZoomTest(unittest.TestCase):
    def run_button(self, project_found: bool):
        calls = []
        patches = (
            patch.object(buttons_module.APIModuleActions, "get_module_item_connected_properties", return_value=["1"]),
            patch.object(buttons_module.PropertiesSelectors, "show_connected_properties_on_map",
                         side_effect=lambda *args, **kwargs: calls.append("properties")),
            patch.object(buttons_module, "_selected_cadastral_numbers", return_value={"1"}),
            patch.object(buttons_module.ModuleItemFocusService, "focus_item_on_map",
                         side_effect=lambda *args: calls.append("project") or project_found),
        )
        with contextlib.ExitStack() as stack:
            for each in patches:
                stack.enter_context(each)
            buttons_module.show_items_on_map(PROJECT, "42")
        return calls

    def test_the_properties_are_zoomed_first_so_a_missing_project_leaves_that_view(self) -> None:
        self.assertEqual(self.run_button(project_found=False), ["properties", "project"])
        self.assertEqual(self.run_button(project_found=True), ["properties", "project"])


class MissingGeospatialLayerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def setUp(self) -> None:
        QgsProject.instance().clear()
        self.addCleanup(QgsProject.instance().clear)
        self.text = LanguageManager().translate(TranslationKeys.PROJECT_GEOSPATIAL_LAYER_MISSING).format(
            layer=GEOSPATIAL_PROJECT_LAYER_NAME)

    def test_the_lookup_sends_the_user_to_the_geospatial_administrator(self) -> None:
        dialogs = Mock()
        with patch.object(base_module, "SettingsService", return_value=_Store("geospatial")):
            self.assertIsNone(ProjectsLayerService.resolve_main_layer(dialogs=dialogs))

        self.assertEqual(dialogs.show_warning.call_args.args[1], self.text)
        self.assertIn("Geospatiali administraatori", self.text)

    def test_manual_mode_keeps_the_settings_text(self) -> None:
        dialogs = Mock()
        with patch.object(base_module, "SettingsService", return_value=_Store("manual")):
            ProjectsLayerService.resolve_main_layer(dialogs=dialogs)

        self.assertNotEqual(dialogs.show_warning.call_args.args[1], self.text)

    def two_layers_of_that_name(self) -> None:
        for _ in range(2):
            layer = _layer("kavitro_id", "42")
            layer.setName(GEOSPATIAL_PROJECT_LAYER_NAME)
            QgsProject.instance().addMapLayer(layer)

    def test_a_layer_name_that_fits_two_layers_is_not_guessed_and_is_not_called_missing(self) -> None:
        self.two_layers_of_that_name()
        with patch.object(focus_module, "SettingsService", return_value=_Store("geospatial")):
            self.assertEqual(ModuleItemFocusService.geospatial_layer_problem(PROJECT), ModuleItemFocusService.LAYER_AMBIGUOUS)
            self.assertFalse(ModuleItemFocusService.focus_item_on_map(PROJECT, "42"))

    def test_two_layers_of_that_name_are_explained_to_the_user(self) -> None:
        self.two_layers_of_that_name()
        text = LanguageManager().translate(TranslationKeys.PROJECT_GEOSPATIAL_LAYER_AMBIGUOUS).format(
            layer=GEOSPATIAL_PROJECT_LAYER_NAME)
        dialogs, warned = Mock(), []
        with patch.object(base_module, "SettingsService", return_value=_Store("geospatial")):
            self.assertIsNone(ProjectsLayerService.resolve_main_layer(dialogs=dialogs))
        self.assertEqual(dialogs.show_warning.call_args.args[1], text)
        with patch.object(focus_module, "SettingsService", return_value=_Store("geospatial")),                 patch.object(buttons_module.APIModuleActions, "get_module_item_connected_properties", return_value=[]),                 patch.object(buttons_module.ModernMessageDialog, "show_warning",
                             side_effect=lambda title, message, **kw: warned.append(message)):
            buttons_module.show_items_on_map(PROJECT, "42")
        self.assertIn(text, warned)

    def test_the_map_button_tells_when_neither_the_project_nor_its_layer_is_there(self) -> None:
        warned = []
        with patch.object(focus_module, "SettingsService", return_value=_Store("geospatial")):
            self.assertEqual(ModuleItemFocusService.geospatial_layer_problem(PROJECT), ModuleItemFocusService.LAYER_MISSING)
            self.assertIsNone(ModuleItemFocusService.geospatial_layer_problem("works"))
            with patch.object(buttons_module.APIModuleActions, "get_module_item_connected_properties", return_value=[]),                     patch.object(buttons_module.ModernMessageDialog, "show_warning",
                                 side_effect=lambda title, text, **kw: warned.append(text)):
                buttons_module.show_items_on_map(PROJECT, "42")

        self.assertIn(self.text, warned)

    def test_no_notice_while_the_layer_is_there(self) -> None:
        layer = _layer("kavitro_id", "42")
        layer.setName(GEOSPATIAL_PROJECT_LAYER_NAME)
        QgsProject.instance().addMapLayer(layer)
        with patch.object(focus_module, "SettingsService", return_value=_Store("geospatial")):
            self.assertIsNone(ModuleItemFocusService.geospatial_layer_problem(PROJECT))


class ProjectMenuTest(unittest.TestCase):
    def keys(self, mode: str) -> list:
        with patch.object(location_module, "SettingsService", return_value=_Store(mode)):
            return [key for key, _run in card_actions_module.ProjectCardActions(Mock()).menu_actions()]

    def test_geospatial_mode_leaves_the_area_to_geospatial(self) -> None:
        manual, geospatial = self.keys("manual"), self.keys("geospatial")

        self.assertEqual(len(manual), 3)
        self.assertEqual(geospatial, manual[:1])


if __name__ == "__main__":
    unittest.main()
