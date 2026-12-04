"""The Settings view's unsaved state and module focus (audit 2026-12-04).

- Scrolling to a module card only looks the card up; it no longer builds or re-activates cards.
  A focus asked for before the user data arrives waits until the cards are built.
- The view's unsaved state is computed in one place (has_unsaved_changes); the footer uses it.
- The footer is recomputed when the view is activated and after the cards are (re)activated, and a
  card reports its pending state also while it is hidden, so the footer is never stale.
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

from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.Logs.python_fail_logger import PythonFailLogger
from Kavitro_dev.Logs.switch_logger import SwitchLogger
from Kavitro_dev.modules.Settings import SettingsUI as settings_ui_module
from Kavitro_dev.modules.Settings import scroll_helper as scroll_module
from Kavitro_dev.modules.Settings.SettingsUI import SettingsModule
from Kavitro_dev.modules.Settings.cards import SettingsModuleCard as card_module
from Kavitro_dev.modules.Settings.cards.SettingsModuleCard import SettingsModuleCard
from Kavitro_dev.modules.Settings.scroll_helper import SettingsScrollHelper

_APP = QgsApplication.instance() or QgsApplication([], False)


def _run_now(_delay, callback) -> None:
    callback()


class _FakeModuleCard:
    """A module card as the view uses it: pending state, activation, Geospatial mode."""

    module_key = "works"

    def __init__(self, pending: bool = False) -> None:
        self.pending = pending
        self.on_settings_activate = Mock()
        self.on_settings_deactivate = Mock()
        self.set_geospatial_mode_active = Mock()

    def has_pending_changes(self) -> bool:
        return self.pending


def _fake_base_layers_card() -> SimpleNamespace:
    return SimpleNamespace(
        _pend_setup_mode="manual",
        SETUP_MODE_GEOSPATIAL="geospatial",
        has_pending_changes=lambda: False,
        on_settings_activate=Mock(),
        on_settings_deactivate=Mock(),
    )


class _ViewCase(unittest.TestCase):
    def setUp(self) -> None:
        # Nothing here may write the developer's QGIS settings or the log files.
        for target, attribute in ((PythonFailLogger, "log"), (SwitchLogger, "log")):
            patcher = patch.object(target, attribute)
            patcher.start()
            self.addCleanup(patcher.stop)
        log = patch.object(PythonFailLogger, "log_exception")
        self.log = log.start()
        self.addCleanup(log.stop)
        writes = patch("qgis.core.QgsSettings.setValue")
        writes.start()
        self.addCleanup(writes.stop)

        self.view = SettingsModule()
        self.addCleanup(self._dispose)
        self.view.logic = Mock()
        self.view.logic.has_unsaved_changes.return_value = False
        self.view._project_base_layers_card = _fake_base_layers_card()
        self.view.mark_activated()

    def _dispose(self) -> None:
        self.view.hide()
        self.view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def footer_shown(self) -> bool:
        return self.view._pending_changes and not self.view._footer_frame.isHidden()


# --- Scrolling only finds the card ---


class ScrollOnlyFindsTheCardTest(unittest.TestCase):
    def setUp(self) -> None:
        timer = patch.object(scroll_module, "QTimer")
        self.timer = timer.start()
        self.addCleanup(timer.stop)
        self.cards: dict = {}
        self.view = Mock()
        self.view.is_token_active.return_value = True
        self.view.module_card.side_effect = lambda key: self.cards.get(key)
        self.scroll_area = Mock()

    def scroll(self, key: str, **kwargs) -> None:
        SettingsScrollHelper.scroll_to_module(self.view, key, scroll_area=self.scroll_area, **kwargs)

    def test_without_cards_it_builds_nothing_and_retries(self) -> None:
        self.scroll("works")

        self.view._ensure_module_cards.assert_not_called()
        self.timer.singleShot.assert_called_once()
        self.assertEqual(self.timer.singleShot.call_args.args[0], 150)

    def test_a_retry_finds_the_card_once_it_is_built(self) -> None:
        self.scroll("works")
        retry = self.timer.singleShot.call_args.args[1]
        self.cards["works"] = Mock()
        self.timer.singleShot.reset_mock()

        retry()

        # Found: the scroll itself is scheduled (no delay on a retry), no further lookup retry.
        self.timer.singleShot.assert_called_once()
        self.assertEqual(self.timer.singleShot.call_args.args[0], 0)
        self.view._ensure_module_cards.assert_not_called()

    def test_retries_stop_after_the_last_attempt(self) -> None:
        self.scroll("works", attempt=6, max_attempts=6)
        self.timer.singleShot.assert_not_called()


class FocusWaitsForTheCardsTest(_ViewCase):
    def setUp(self) -> None:
        super().setUp()
        timer = patch.object(settings_ui_module, "QTimer")
        timer.start().singleShot.side_effect = _run_now
        self.addCleanup(timer.stop)
        scroll = patch.object(settings_ui_module.SettingsScrollHelper, "scroll_to_module")
        self.scroll = scroll.start()
        self.addCleanup(scroll.stop)

    def test_focus_before_the_cards_exist_is_kept_until_they_do(self) -> None:
        self.view.request_focus_module("Works")

        self.scroll.assert_not_called()
        self.assertEqual(self.view._pending_focus_module, "works")

        self.view._module_cards = {"Works": _FakeModuleCard()}
        self.view._resolve_pending_focus()

        self.scroll.assert_called_once_with(self.view, "works", scroll_area=self.view.scroll_area)
        self.assertIsNone(self.view._pending_focus_module)

    def test_user_data_builds_the_cards_first_then_focuses(self) -> None:
        order = Mock()

        def build_cards(*, allowed_modules) -> None:
            order.build(list(allowed_modules))
            self.view._module_cards = {"Works": _FakeModuleCard()}

        self.view._ensure_module_cards = Mock(side_effect=build_cards)
        self.scroll.side_effect = lambda _view, key, **_kwargs: order.scroll(key)
        self.view._user_card = Mock()
        self.view._update_user_header = Mock()
        self.view.logic.get_module_access_from_abilities.return_value = {"Works": True}

        self.view.request_focus_module("works")
        self.scroll.assert_not_called()
        self.view._on_user_payload_ready({})

        name, args, _kwargs = order.mock_calls[0]
        self.assertEqual(name, "build")
        self.assertIn("Works", args[0])
        self.assertEqual(order.mock_calls[1:], [call.scroll("works")])
        self.assertIsNone(self.view._pending_focus_module)


# --- One source for the unsaved state ---


class OneUnsavedStateTest(_ViewCase):
    def test_footer_follows_has_unsaved_changes(self) -> None:
        self.view.has_unsaved_changes = Mock(return_value=True)
        self.view._update_dirty_state()
        self.assertTrue(self.footer_shown())

        self.view.has_unsaved_changes.return_value = False
        self.view._update_dirty_state()
        self.assertFalse(self.footer_shown())

    def test_a_pending_card_or_user_setting_makes_the_view_unsaved(self) -> None:
        card = _FakeModuleCard(pending=True)
        self.view._module_cards = {"Works": card}
        self.assertTrue(self.view.has_unsaved_changes())
        card.pending = False
        self.assertFalse(self.view.has_unsaved_changes())
        self.view.logic.has_unsaved_changes.return_value = True
        self.assertTrue(self.view.has_unsaved_changes())

    def test_a_failing_check_shows_the_footer_and_is_logged(self) -> None:
        self.view.logic.has_unsaved_changes.side_effect = AttributeError("gone")

        self.view._update_dirty_state()

        self.assertTrue(self.footer_shown())
        self.assertEqual(self.log.call_args.kwargs["event"], "settings_unsaved_check_failed")


# --- The footer is recomputed when the view is shown ---


class FooterRecomputedOnActivationTest(_ViewCase):
    def test_card_activation_recomputes_the_footer_after_it_was_cleared(self) -> None:
        card = _FakeModuleCard(pending=True)
        self.view._module_cards = {"Works": card}
        self.view._set_dirty(False)  # what _on_user_payload_ready does before the cards are activated

        self.view._ensure_module_cards(allowed_modules=["Works"])

        card.on_settings_activate.assert_called_once_with()
        self.assertTrue(self.footer_shown())

    def test_card_activation_hides_a_stale_footer(self) -> None:
        self.view._module_cards = {"Works": _FakeModuleCard(pending=False)}
        self.view._set_dirty(True)

        self.view._ensure_module_cards(allowed_modules=["Works"])

        self.assertFalse(self.footer_shown())

    def test_activating_the_view_shows_a_change_made_while_it_was_hidden(self) -> None:
        self.view._module_cards = {"Works": _FakeModuleCard(pending=True)}
        self.view._refresh_user_info = Mock()
        with patch.object(settings_ui_module.SessionManager, "is_session_valid", return_value=True):
            self.view.activate()

        self.assertTrue(self.footer_shown())
        self.view._project_base_layers_card.on_settings_activate.assert_called_once_with()
        self.view._refresh_user_info.assert_called_once_with()


class HiddenCardReportsItsStateTest(unittest.TestCase):
    def setUp(self) -> None:
        writes = patch("qgis.core.QgsSettings.setValue")
        writes.start()
        self.addCleanup(writes.stop)
        log = patch.object(PythonFailLogger, "log_exception")
        log.start()
        self.addCleanup(log.stop)
        timer = patch.object(card_module, "QTimer")
        timer.start().singleShot.side_effect = _run_now
        self.addCleanup(timer.stop)
        logic = Mock()
        logic.get_module_layer_ids.return_value = {}
        logic.load_module_label_values.return_value = {}
        logic.load_module_preference_ids.return_value = []
        self.card = SettingsModuleCard(LanguageManager(language="en"), "works", "Works", logic=logic)
        self.addCleanup(self._dispose)

    def _dispose(self) -> None:
        self.card.hide()
        self.card.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_a_card_that_is_not_shown_still_emits_its_pending_state(self) -> None:
        self.assertFalse(self.card.isVisible())
        received = []
        self.card.pendingChanged.connect(received.append)

        self.card._emit_pending_changed(True)
        self.card._emit_pending_changed(False)

        self.assertEqual(received, [True, False])


if __name__ == "__main__":
    unittest.main()
