"""A page of records gets its cards a few per timer tick, so building them does not freeze the list.

- Each tick builds at most CARDS_PER_TICK new cards; the rest follow on later ticks, in the list's order.
- A direct render (a regrouping) still builds every card at once.
- While cards are still being built, the feed counts as full: no more records are handed over yet.
"""
from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QCoreApplication, QEvent
from qgis.PyQt.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.ui import list_presentation
from Kavitro_dev.ui.list_presentation import ListView
from Kavitro_dev.ui.mixins.filtered_feed_mixin import FilteredFeedMixin

_APP = QgsApplication.instance() or QgsApplication([], False)


class _Owner(QWidget):
    module_key = "project"

    def __init__(self) -> None:
        super().__init__()
        self.lang_manager = LanguageManager()
        self.scroll_area = QScrollArea(self)
        self.feed_content = QWidget()
        self.feed_layout = QVBoxLayout(self.feed_content)
        self.feed_layout.addWidget(QFrame())  # the empty-state slot at index 0
        self.feed_layout.addStretch(1)
        self.scroll_area.setWidget(self.feed_content)
        self.scroll_area.setWidgetResizable(True)
        self._ignore_scroll_event = False
        self._activated = True

    def _on_list_item_updated(self, _item) -> None:
        pass

    def _initial_autofill_tick(self) -> None:
        pass


class _Card(QFrame):
    def __init__(self, item) -> None:
        super().__init__()
        self.item_id = str(item["id"])


class RenderInStepsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.built: list[str] = []

        def build(item, module_name=None):
            self.built.append(str(item["id"]))
            return _Card(item)

        patcher = patch.object(list_presentation.ModuleCardFactory, "create_item_card", side_effect=build)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.owner = _Owner()
        self.addCleanup(self.owner.deleteLater)
        self.view = ListView(self.owner)
        self.addCleanup(QCoreApplication.sendPostedEvents, None, QEvent.Type.DeferredDelete)

    def cards_in_layout(self) -> list[str]:
        layout = self.owner.feed_layout
        return [layout.itemAt(i).widget().item_id for i in range(1, layout.count() - 1)]

    def wait_for_render(self) -> None:
        deadline = time.monotonic() + 5
        while self.view._render_timer.isActive() and time.monotonic() < deadline:
            _APP.processEvents()
            time.sleep(0.005)

    def test_a_tick_builds_a_few_cards_and_the_rest_follow_in_order(self) -> None:
        for i in range(7):
            self.view.add_item({"id": str(i)})

        self.view._render_step()
        self.assertEqual(self.built, ["0", "1"])
        self.assertTrue(self.view._render_timer.isActive())  # the rest is coming

        self.wait_for_render()
        self.assertEqual(self.built, [str(i) for i in range(7)])
        self.assertEqual(self.cards_in_layout(), [str(i) for i in range(7)])

    def test_a_direct_render_builds_every_card(self) -> None:
        for i in range(5):
            self.view.add_item({"id": str(i)})

        self.view.render(preserve_anchor=False)

        self.assertEqual(len(self.built), 5)
        self.assertFalse(self.view._render_timer.isActive())

    def test_the_feed_waits_while_cards_are_being_built(self) -> None:
        owner = type("Feed", (), {"_list_view": self.view})()
        self.view.add_item({"id": "1"})
        self.assertTrue(FilteredFeedMixin._is_filled_plus_one(owner))


if __name__ == "__main__":
    unittest.main()
