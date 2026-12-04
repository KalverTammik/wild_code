"""After a Shapefile import creates the property layers, the Settings view shows them in its pickers.

The property management card only announces the new layers (propertyLayersCreated); the Settings view
connects to it when it syncs the property card, so the card no longer reaches into the plugin dialog.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QCoreApplication, QEvent
from qgis.PyQt.QtWidgets import QFrame

from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.Logs.python_fail_logger import PythonFailLogger
from Kavitro_dev.Logs.switch_logger import SwitchLogger
from Kavitro_dev.modules.Settings.SettingsUI import SettingsModule
from Kavitro_dev.modules.Settings.cards import SettingsPropertyManagement as card_module
from Kavitro_dev.modules.Settings.cards.SettingsPropertyManagement import PropertyManagementUI

_APP = QgsApplication.instance() or QgsApplication([], False)


class _Settings:
    def __init__(self, main: str = "", archive: str = "") -> None:
        self.main = main
        self.archive = archive

    def geospatial_setup_mode(self):
        return "manual"

    def module_main_layer_name(self, _module):
        return self.main

    def module_archive_layer_name(self, _module):
        return self.archive


class _QuietCase(unittest.TestCase):
    def setUp(self) -> None:
        # Nothing here may write the developer's QGIS settings or the log files, or read their layers.
        self.settings = _Settings()
        for target, attribute, kwargs in (
            (PythonFailLogger, "log", {}),
            (PythonFailLogger, "log_exception", {}),
            (SwitchLogger, "log", {}),
            (card_module, "SettingsService", {"side_effect": lambda: self.settings}),
            (card_module.MapHelpers, "get_layer_by_tag", {"return_value": None}),
            (card_module.ActiveLayersHelper, "resolve_main_property_layer", {"return_value": None}),
        ):
            patcher = patch.object(target, attribute, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        writes = patch("qgis.core.QgsSettings.setValue")
        writes.start()
        self.addCleanup(writes.stop)
        self.addCleanup(QCoreApplication.sendPostedEvents, None, QEvent.Type.DeferredDelete)

    def management_card(self) -> PropertyManagementUI:
        card = PropertyManagementUI(LanguageManager())
        self.addCleanup(card.deleteLater)
        return card


class CardAnnouncesTheNewLayersTest(_QuietCase):
    def import_with(self, card: PropertyManagementUI, *, bootstrap_created: bool) -> list:
        received = []
        card.propertyLayersCreated.connect(lambda main, archive: received.append((main, archive)))
        result = SimpleNamespace(success=True, bootstrap_created=bootstrap_created)
        with patch.object(card_module, "load_property_layer_from_shp", return_value=result):
            card._handle_file_import()
        return received

    def test_created_layers_are_announced_by_their_saved_names(self) -> None:
        self.settings.main = "Kinnistud"
        self.settings.archive = "Kinnistud arhiiv"

        received = self.import_with(self.management_card(), bootstrap_created=True)

        self.assertEqual(received, [("Kinnistud", "Kinnistud arhiiv")])

    def test_an_import_into_existing_layers_announces_nothing(self) -> None:
        self.settings.main = "Kinnistud"
        self.settings.archive = "Kinnistud arhiiv"

        self.assertEqual(self.import_with(self.management_card(), bootstrap_created=False), [])

    def test_nothing_is_announced_while_a_layer_name_is_missing(self) -> None:
        self.settings.main = "Kinnistud"

        self.assertEqual(self.import_with(self.management_card(), bootstrap_created=True), [])


class _FakePropertyCard(QFrame):
    """The property module card as the view uses it: it builds its management widget when allowed."""

    module_key = "property"

    def __init__(self, build_widget) -> None:
        super().__init__()
        self._build_widget = build_widget
        self.widget: PropertyManagementUI | None = None

    def set_property_management_available(self, available: bool) -> None:
        if available and self.widget is None:
            self.widget = self._build_widget()
            self.widget.setParent(self)
        elif not available and self.widget is not None:
            self.widget.setParent(None)
            self.widget = None

    def property_management_widget(self) -> PropertyManagementUI | None:
        return self.widget


class ViewShowsTheNewLayersTest(_QuietCase):
    def setUp(self) -> None:
        super().setUp()
        self.view = SettingsModule()
        self.addCleanup(self.view.deleteLater)
        self.view.sync_module_layer_dropdown = Mock(return_value=True)
        self.card = _FakePropertyCard(self.management_card)
        self.addCleanup(self.card.deleteLater)
        self.view._module_cards = {"Property": self.card}

    def test_the_announced_layers_go_to_the_property_pickers_once(self) -> None:
        self.view._can_create_property = True
        self.view._sync_property_management_card()
        self.view._sync_property_management_card()  # a later sync must not connect it again

        self.card.widget.propertyLayersCreated.emit("Kinnistud", "Kinnistud arhiiv")

        self.assertEqual(self.view.sync_module_layer_dropdown.call_args_list, [
            call("property", "Kinnistud", kind="main", force=True),
            call("property", "Kinnistud arhiiv", kind="archive", force=True),
        ])

    def test_a_rebuilt_management_widget_is_connected_too(self) -> None:
        self.view._can_create_property = True
        self.view._sync_property_management_card()
        self.view._can_create_property = False
        self.view._sync_property_management_card()
        self.view._can_create_property = True
        self.view._sync_property_management_card()

        self.card.widget.propertyLayersCreated.emit("Kinnistud", "Kinnistud arhiiv")

        self.assertEqual(self.view.sync_module_layer_dropdown.call_count, 2)

    def test_without_the_right_no_widget_is_built_or_connected(self) -> None:
        self.view._sync_property_management_card()

        self.assertIsNone(self.card.widget)
        self.assertIsNone(self.view._property_management_widget)


class ModuleCardLookupTest(_QuietCase):
    def test_a_card_is_found_by_its_module_key_in_any_case(self) -> None:
        view = SettingsModule()
        self.addCleanup(view.deleteLater)
        works = Mock()
        view._module_cards = {"Works": works}

        self.assertIs(view.module_card("works"), works)
        self.assertIs(view.module_card(" WORKS "), works)
        self.assertIsNone(view.module_card("project"))
        self.assertIsNone(view.module_card(""))
        self.assertIsNone(view.module_card(None))


if __name__ == "__main__":
    unittest.main()
