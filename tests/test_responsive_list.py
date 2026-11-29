"""The list toolbar at different widths and the tab headings of a grouped list."""
from __future__ import annotations

import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QCoreApplication, QEvent, Qt
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QVBoxLayout, QWidget

from Kavitro_dev.feed.list_view_service import ListChoices, group_loaded_items
from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.module_manager import ModuleManager
from Kavitro_dev.modules.contract.ContractUi import ContractsModule
from Kavitro_dev.modules.works.WorksUi import WorksModule
from Kavitro_dev.python.api_client import APIClient
from Kavitro_dev.ui.group_header import GroupHeader, group_info
from Kavitro_dev.ui.toolbar_layouts import layout_key
from Kavitro_dev.widgets.home.module_indicator import ModuleIndicator

_APP = QgsApplication.instance() or QgsApplication([], False)
TODAY = date(2026, 11, 29)


def record(key: int, *, status="Töös", due=None, status_type="OPEN", person="Mari Maasikas") -> dict:
    return {"id": str(key), "name": f"Kirje {key}", "dueAt": due,
            "status": {"id": status, "name": status, "color": "6fcf73", "type": status_type},
            "members": {"edges": [{"responsible": True, "node": {"id": person, "displayName": person}}]}}


def pump(times: int = 4) -> None:
    for _ in range(times):
        QCoreApplication.processEvents()


class GroupInfoTest(unittest.TestCase):
    def info(self, items, group: str):
        return group_info(group_loaded_items(items, ListChoices(group=group), LanguageManager("et"), today=TODAY)[0],
                          today=TODAY)

    def test_a_status_group_has_the_status_colour_and_counts_the_deadlines_of_open_records(self) -> None:
        items = [record(1, due="2026-11-01"), record(2, due="2026-11-29"), record(3, due="2026-12-02"),
                 record(4, due="2026-12-03"), record(5), record(6, due="2020-01-01", status_type="CLOSED")]
        info = self.info(items, "status")
        self.assertEqual((info.color, info.count, info.late, info.soon), ("6fcf73", 6, 1, 2))

    def test_an_overdue_group_is_red_and_a_responsible_group_neutral(self) -> None:
        self.assertEqual(self.info([record(1, due="2026-11-01")], "deadline").color, "c62828")
        self.assertEqual(self.info([record(1)], "responsible").color, "5f6b7a")


class GroupHeaderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.failures: list[str] = []
        patcher = patch.object(sys, "excepthook",
                               lambda kind, value, _tb: self.failures.append(f"{kind.__name__}: {value}"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def header(self, group: str, items) -> GroupHeader:
        header = GroupHeader()
        header.show_group(group_info(
            group_loaded_items(items, ListChoices(group=group), LanguageManager("et"), today=TODAY)[0], today=TODAY))
        header.resize(500, header.height())

        def delete() -> None:
            header.hide()
            header.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(delete)
        header.show()
        return header

    def test_every_kind_of_group_is_painted_wide_and_narrow(self) -> None:
        items = [{**record(1, due="2026-11-01"), "priority": "URGENT", "type": {"id": "t", "name": "Remont"}}]
        for group in ("status", "type", "priority", "responsible", "deadline"):
            with self.subTest(group=group):
                header = self.header(group, items)
                for width in (500, 90):
                    header.resize(width, header.height())
                    header.setChecked(width == 500)
                    header.grab()
        self.assertEqual(self.failures, [])

    def test_the_text_and_tooltip_say_the_count_and_the_deadlines(self) -> None:
        header = self.header("status", [record(1, due="2026-11-01"), record(2)])
        self.assertIn("2", header.text())
        self.assertIn("1 hilinenud", header.summary())
        self.assertIn(header.summary(), header.toolTip())

    def test_a_click_and_the_space_key_toggle_it(self) -> None:
        header = self.header("status", [record(1)])
        clicks = []
        header.clicked.connect(lambda _checked=False: clicks.append(header.isChecked()))
        header.click()
        QTest.keyClick(header, Qt.Key.Key_Space)
        self.assertEqual(clicks, [True, False])


class ToolbarWidthTest(unittest.TestCase):
    def setUp(self) -> None:
        for patcher in (patch.object(APIClient, "send_query", side_effect=AssertionError("Unexpected API call")),
                        patch.object(ModuleIndicator, "show_selection"),
                        patch("Kavitro_dev.modules.works.WorksUi.WorksSyncService"),
                        patch("Kavitro_dev.modules.works.WorksUi.WorksCreateController")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def module(self, cls, supports):
        with patch.object(ModuleManager, "getModuleSupports", return_value=supports):
            module = cls()
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(module)

        def delete() -> None:
            host.hide()
            host.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(delete)
        host.resize(1100, 500)
        host.show()
        pump()
        return host, module

    def resize(self, host, width: int) -> None:
        host.resize(width, 500)
        pump()

    def test_the_four_classes_and_the_room_needed_to_widen(self) -> None:
        self.assertEqual([layout_key(width) for width in (900, 899, 640, 460, 459)], ["L", "M", "M", "S", "XS"])
        self.assertEqual(layout_key(905, "M"), "M")
        self.assertEqual(layout_key(920, "M"), "L")

    def test_every_width_fits_and_shows_the_parts_of_its_class(self) -> None:
        host, module = self.module(ContractsModule, (True, True, True, False))
        bar, indicator = module.toolbar_area, module.module_indicator
        for width in (1100, 780, 560, 340, 560, 780, 1100):
            with self.subTest(width=width):
                self.resize(host, width)
                self.assertEqual(host.width(), width)
                self.assertLessEqual(bar.layout().minimumSize().width(), bar.width())
                narrow = bar.layout_key == "XS"
                self.assertEqual(bar._filter_button.isVisibleTo(bar), narrow)
                self.assertEqual(bar._view_button.isVisibleTo(bar), narrow)
                self.assertEqual(bar._left.isVisibleTo(bar), not narrow)
                self.assertEqual(module._list_controls.isVisibleTo(bar), not narrow)
                self.assertEqual(indicator.graphic.isVisibleTo(bar), not narrow)
                below = bar.layout_key in ("S", "XS")
                self.assertEqual(indicator.y() > 20, below)  # on a line of its own

    def test_the_filters_come_back_from_their_popup(self) -> None:
        host, module = self.module(ContractsModule, (True, True, True, False))
        bar = module.toolbar_area
        self.resize(host, 340)

        bar._filter_button.click()
        pump()
        self.assertTrue(module.status_filter.isVisible())
        bar._filter_popup.close()
        pump()

        self.assertIs(bar._left.parentWidget(), bar)
        self.assertIs(module.status_filter.parent(), bar._left)
        self.resize(host, 1100)
        self.assertTrue(module.status_filter.isVisible())

    def test_the_works_button_is_short_where_there_is_little_room(self) -> None:
        host, module = self.module(WorksModule, (True, True, False, False))
        button = module._create_on_map_button
        full = button.text()
        self.resize(host, 780)
        self.assertEqual((button.text(), button.toolTip()), ("+", full))
        self.resize(host, 1100)
        self.assertEqual(button.text(), full)


    def test_the_heading_of_a_scrolled_group_stays_and_closes_it(self) -> None:
        host, module = self.module(ContractsModule, (True, True, True, False))
        view = module._list_view
        module._list_choices = ListChoices(group="status")
        view.choices = module._list_choices
        for key in range(12):
            view.add_item(record(key, status="A" if key < 8 else "B"))
        view.render(preserve_anchor=False)
        pump()
        self.assertTrue(view.sticky is None or view.sticky.isHidden())

        module.scroll_area.verticalScrollBar().setValue(200)
        pump()

        self.assertTrue(view.sticky.isVisible())
        self.assertEqual(view.sticky.info.name, "A")
        view.sticky.click()
        pump()
        self.assertEqual(len(view.closed_groups), 1)
        module._list_view.clear()
        self.assertTrue(view.sticky.isHidden())


if __name__ == "__main__":
    unittest.main()
