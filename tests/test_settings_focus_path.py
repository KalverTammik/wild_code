"""Focusing a module card in Settings once it is found (the part after the card lookup).

tests/test_settings_view_state.py covers the lookup and its retries; this file covers the scroll itself:
the card is centred and focused once the view has a size, a closed view stops it, and a card deleted while
the scroll waits is logged instead of raising.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.PyQt.QtCore import QPoint

from Kavitro_dev.modules.Settings import scroll_helper as scroll_module
from Kavitro_dev.modules.Settings.scroll_helper import SettingsScrollHelper


class _Timers:
    """Collects QTimer.singleShot calls so the test runs them one at a time."""

    def __init__(self) -> None:
        self.queue: list[tuple[int, object]] = []

    def singleShot(self, delay, callback) -> None:
        self.queue.append((delay, callback))

    def run_next(self) -> int:
        delay, callback = self.queue.pop(0)
        callback()
        return delay


class _FakeView:
    """The parts of SettingsModule the scroll uses, and its scroll area (passed to the scroll on its own)."""

    def __init__(self, *, viewport_height: int = 400, container_height: int = 2000) -> None:
        self.active = True
        self.cards: dict = {}
        self.viewport = Mock()
        self.viewport.height.return_value = viewport_height
        self.bar = Mock()
        self.cards_container = Mock()
        self.cards_container.height.return_value = container_height
        self.scroll_area = Mock()
        self.scroll_area.viewport.return_value = self.viewport
        self.scroll_area.verticalScrollBar.return_value = self.bar
        self.scroll_area.widget.return_value = self.cards_container

    def is_token_active(self, _token) -> bool:
        return self.active

    def module_card(self, module_key):
        # Matched case-insensitively, like SettingsModule.module_card.
        return {name.lower(): card for name, card in self.cards.items()}.get(module_key.lower())


def _card_centred_at(y: int) -> Mock:
    card = Mock()
    card.mapTo.return_value = QPoint(10, y)
    return card


class _ScrollCase(unittest.TestCase):
    def setUp(self) -> None:
        self.timers = _Timers()
        timer = patch.object(scroll_module, "QTimer", self.timers)
        timer.start()
        self.addCleanup(timer.stop)
        log = patch.object(scroll_module.PythonFailLogger, "log_exception")
        self.log = log.start()
        self.addCleanup(log.stop)
        self.view = _FakeView()


class ScrollCentresTheCardTest(_ScrollCase):
    def test_the_card_is_centred_in_the_view_and_focused(self) -> None:
        card = _card_centred_at(900)
        self.view.cards = {"Works": card}

        SettingsScrollHelper.scroll_to_module(self.view, "WORKS", scroll_area=self.view.scroll_area)

        # The first attempt gives the layout a moment before measuring.
        self.assertEqual(self.timers.run_next(), 150)
        card.mapTo.assert_called_once_with(self.view.cards_container, card.rect().center())
        self.view.bar.setValue.assert_called_once_with(900 - 400 // 2)
        card.setFocus.assert_called_once_with()
        self.assertEqual(self.timers.queue, [])
        self.log.assert_not_called()

    def test_a_card_near_the_top_does_not_scroll_above_the_start(self) -> None:
        card = _card_centred_at(50)
        self.view.cards = {"works": card}

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)
        self.timers.run_next()

        self.view.bar.setValue.assert_called_once_with(0)
        card.setFocus.assert_called_once_with()

    def test_the_card_is_focused_even_without_a_scroll_bar(self) -> None:
        card = _card_centred_at(900)
        self.view.cards = {"works": card}
        self.view.scroll_area.verticalScrollBar.return_value = None

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)
        self.timers.run_next()

        card.setFocus.assert_called_once_with()


class ScrollWaitsForASizedViewTest(_ScrollCase):
    def test_an_unsized_view_is_retried_and_the_card_is_focused_once_it_has_a_size(self) -> None:
        card = _card_centred_at(900)
        self.view.cards = {"works": card}
        self.view.viewport.height.return_value = 0

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)
        self.timers.run_next()  # measures: no size yet

        card.setFocus.assert_not_called()
        self.assertEqual(len(self.timers.queue), 1)
        self.assertEqual(self.timers.queue[0][0], 150)

        self.view.viewport.height.return_value = 400
        self.timers.run_next()  # the retry finds the card again
        self.assertEqual(self.timers.run_next(), 0)  # and measures at once

        self.view.bar.setValue.assert_called_once_with(700)
        card.setFocus.assert_called_once_with()

    def test_an_empty_container_counts_as_unsized(self) -> None:
        card = _card_centred_at(900)
        self.view.cards = {"works": card}
        self.view.cards_container.height.return_value = 0

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)
        self.timers.run_next()

        card.setFocus.assert_not_called()
        self.assertEqual(len(self.timers.queue), 1)

    def test_a_view_that_never_gets_a_size_stops_retrying(self) -> None:
        card = _card_centred_at(900)
        self.view.cards = {"works": card}
        self.view.viewport.height.return_value = 0

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area, max_attempts=2)
        runs = 0
        while self.timers.queue and runs < 20:
            self.timers.run_next()
            runs += 1

        self.assertEqual(self.timers.queue, [])
        # attempts 0, 1 and 2 each measure once; 0 and 1 schedule a retry.
        self.assertEqual(runs, 5)
        card.setFocus.assert_not_called()
        self.view.bar.setValue.assert_not_called()


class ScrollStopsWhenTheViewIsGoneTest(_ScrollCase):
    def test_no_module_or_no_view_does_nothing(self) -> None:
        SettingsScrollHelper.scroll_to_module(self.view, "", scroll_area=self.view.scroll_area)
        SettingsScrollHelper.scroll_to_module(None, "works", scroll_area=self.view.scroll_area)

        self.assertEqual(self.timers.queue, [])

    def test_an_inactive_view_neither_looks_nor_schedules(self) -> None:
        self.view.active = False
        self.view.cards = {"works": _card_centred_at(900)}

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)

        self.assertEqual(self.timers.queue, [])

    def test_leaving_settings_before_the_scroll_runs_leaves_the_card_alone(self) -> None:
        card = _card_centred_at(900)
        self.view.cards = {"works": card}

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)
        self.view.active = False
        self.timers.run_next()

        self.view.bar.setValue.assert_not_called()
        card.setFocus.assert_not_called()
        self.assertEqual(self.timers.queue, [])

    def test_a_card_deleted_while_the_scroll_waits_is_logged_not_raised(self) -> None:
        card = _card_centred_at(900)
        error = RuntimeError("wrapped C/C++ object of type SettingsModuleCard has been deleted")
        card.mapTo.side_effect = error
        self.view.cards = {"works": card}

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)
        self.timers.run_next()

        self.log.assert_called_once()
        self.assertIs(self.log.call_args.args[0], error)
        self.assertEqual(self.log.call_args.kwargs["event"], "settings_scroll_aborted_deleted_widget")
        self.assertEqual(self.log.call_args.kwargs["module"], "settings")
        card.setFocus.assert_not_called()

    def test_any_other_scroll_failure_is_logged_as_a_failed_scroll(self) -> None:
        card = _card_centred_at(900)
        self.view.cards = {"works": card}
        self.view.bar.setValue.side_effect = TypeError("bad value")

        SettingsScrollHelper.scroll_to_module(self.view, "works", scroll_area=self.view.scroll_area)
        self.timers.run_next()

        self.assertEqual(self.log.call_args.kwargs["event"], "settings_scroll_to_module_failed")


if __name__ == "__main__":
    unittest.main()
