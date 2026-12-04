"""Building the Settings module cards after the user data arrives.

- Only the allowed cards that are not built yet are created; they go after the existing cards and before the
  trailing stretch, in the allowed order, and each is activated once.
- A card that fails to activate is logged and the others still activate; the screen never stays frozen.
- A removed card is detached from the view and deleted.
- The factory builds the card with the module's registered supports and labels and wires its pending state.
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

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QCoreApplication, QEvent, pyqtSignal
from qgis.PyQt.QtWidgets import QLabel, QVBoxLayout, QWidget

from Kavitro_dev.modules.Settings import settings_card_factory as factory_module
from Kavitro_dev.modules.Settings.settings_card_build_service import SettingsCardBuildService
from Kavitro_dev.modules.Settings.settings_card_factory import SettingsCardFactory
from Kavitro_dev.utils.qt_objects import is_usable


class _FakeCard(QWidget):
    """A module card as the build service uses it."""

    pendingChanged = pyqtSignal(bool)

    def __init__(self, module_key: str) -> None:
        super().__init__()
        self.module_key = module_key
        self.on_settings_deactivate = Mock()


def _flush_deletes() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


class _QtCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)


class _ContainerCase(_QtCase):
    """The view's card column: the user card on top, a stretch at the bottom (as SettingsModule.setup_ui)."""

    def setUp(self) -> None:
        self.container = QWidget()
        self.layout = QVBoxLayout(self.container)
        self.user_card = QLabel("user")
        self.layout.addWidget(self.user_card)
        self.layout.addStretch(1)
        self.module_cards: dict = {}
        self.activated: list[str] = []
        self.profile = Mock()
        self.log_error = Mock()
        self.addCleanup(self._dispose)

    def _dispose(self) -> None:
        self.container.hide()
        self.container.deleteLater()
        _flush_deletes()

    def create_card(self, module_name: str) -> _FakeCard:
        return _FakeCard(module_name.lower())

    def activate(self, card) -> None:
        self.activated.append(card.module_key)

    def build(self, allowed, **overrides):
        kwargs = dict(
            allowed_modules=allowed,
            module_cards=self.module_cards,
            cards_container=self.container,
            cards_layout=self.layout,
            create_card=self.create_card,
            activate_card=self.activate,
            profile_log=self.profile,
            log_error=self.log_error,
        )
        kwargs.update(overrides)
        return SettingsCardBuildService.build_missing_cards(**kwargs)

    def layout_order(self) -> list:
        """The widgets in the column top to bottom; the stretch shows as 'stretch'."""
        order = []
        for index in range(self.layout.count()):
            item = self.layout.itemAt(index)
            widget = item.widget()
            if widget is self.user_card:
                order.append("user")
            elif widget is not None:
                order.append(widget.module_key)
            else:
                order.append("stretch")
        return order

    def profile_events(self) -> list[str]:
        return [entry.args[0] for entry in self.profile.call_args_list]


class BuildMissingCardsTest(_ContainerCase):
    def test_allowed_cards_go_between_the_existing_cards_and_the_stretch_in_order(self) -> None:
        created = self.build(["Works", "Project", "Property"])

        self.assertEqual([card.module_key for card in created], ["works", "project", "property"])
        self.assertEqual(self.layout_order(), ["user", "works", "project", "property", "stretch"])
        self.assertEqual(list(self.module_cards), ["Works", "Project", "Property"])
        self.assertEqual(self.activated, ["works", "project", "property"])
        self.assertTrue(self.container.updatesEnabled())

    def test_only_missing_cards_are_built_and_activated(self) -> None:
        self.build(["Works"])
        works = self.module_cards["Works"]
        self.activated.clear()

        created = self.build(["Works", "", None, "Project"])

        self.assertEqual([card.module_key for card in created], ["project"])
        self.assertIs(self.module_cards["Works"], works)
        self.assertEqual(self.activated, ["project"])
        self.assertEqual(self.layout_order(), ["user", "works", "project", "stretch"])

    def test_nothing_to_build_creates_activates_and_logs_nothing(self) -> None:
        self.build(["Works"])
        self.profile.reset_mock()
        self.activated.clear()
        create = Mock()

        for allowed in (["Works"], [], None):
            with self.subTest(allowed=allowed):
                self.assertEqual(self.build(allowed, create_card=create), [])

        create.assert_not_called()
        self.assertEqual(self.activated, [])
        self.profile.assert_not_called()

    def test_each_activation_and_the_batch_are_profiled(self) -> None:
        self.build(["Works", "Project"])

        self.assertEqual(
            self.profile_events(),
            [
                "settings_card_activate_profile",
                "settings_card_activate_profile",
                "settings_card_batch_activate_profile",
            ],
        )
        self.assertEqual([entry.args[1]["card"] for entry in self.profile.call_args_list[:2]], ["works", "project"])
        batch = self.profile.call_args_list[2].args[1]
        self.assertEqual(batch["count"], 2)
        self.assertGreaterEqual(batch["elapsed_ms"], 0)

    def test_a_card_that_fails_to_activate_is_logged_and_the_rest_still_activate(self) -> None:
        error = RuntimeError("broken card")

        def activate(card) -> None:
            if card.module_key == "works":
                raise error
            self.activated.append(card.module_key)

        created = self.build(["Works", "Project"], activate_card=activate)

        self.assertEqual(len(created), 2)
        self.assertEqual(self.activated, ["project"])
        self.log_error.assert_called_once_with(error, "settings_card_activate_failed")
        # The failed card is still profiled, so a slow failure stays visible in the log.
        self.assertEqual(self.profile_events().count("settings_card_activate_profile"), 2)

    def test_a_failing_activation_without_a_logger_does_not_stop_the_others(self) -> None:
        def activate(card) -> None:
            if card.module_key == "works":
                raise ValueError("broken card")
            self.activated.append(card.module_key)

        self.build(["Works", "Project"], activate_card=activate, log_error=None)

        self.assertEqual(self.activated, ["project"])


class ActivateCardsWithProfileTest(_QtCase):
    def test_existing_cards_are_activated_in_order_and_profiled(self) -> None:
        cards = [Mock(module_key="works"), Mock(module_key="project")]
        activated = []
        profile = Mock()

        SettingsCardBuildService.activate_cards_with_profile(
            created_cards=cards,
            activate_card=activated.append,
            profile_log=profile,
        )

        self.assertEqual(activated, cards)
        self.assertEqual(profile.call_args_list[-1].args[0], "settings_card_batch_activate_profile")
        self.assertEqual(profile.call_args_list[-1].args[1]["count"], 2)

    def test_no_cards_logs_no_batch(self) -> None:
        profile = Mock()

        SettingsCardBuildService.activate_cards_with_profile(
            created_cards=[], activate_card=Mock(), profile_log=profile
        )

        profile.assert_not_called()


class InsertCardsBatchTest(_ContainerCase):
    def test_a_card_that_fails_to_build_is_skipped_logged_and_the_others_are_built(self) -> None:
        error = ValueError("cannot build")

        def create(module_name: str):
            if module_name == "Project":
                raise error
            return _FakeCard(module_name.lower())

        created = SettingsCardBuildService.insert_cards_batch(
            pending_names=["Works", "Project", "Easement"],
            cards_container=self.container,
            cards_layout=self.layout,
            module_cards=self.module_cards,
            create_card=create,
            log_error=self.log_error,
        )

        self.assertTrue(self.container.updatesEnabled())
        self.assertEqual([card.module_key for card in created], ["works", "easement"])
        # The failed module is not tracked, so the next user data answer tries to build it again.
        self.assertEqual(list(self.module_cards), ["Works", "Easement"])
        self.assertEqual(self.layout_order(), ["user", "works", "easement", "stretch"])
        self.log_error.assert_called_once_with(error, "settings_card_create_failed")

    def test_the_cards_built_beside_a_failing_one_are_activated(self) -> None:
        def create(module_name: str):
            if module_name == "Project":
                raise RuntimeError("cannot build")
            return _FakeCard(module_name.lower())

        SettingsCardBuildService.build_missing_cards(
            allowed_modules=["Works", "Project", "Easement"],
            module_cards=self.module_cards,
            cards_container=self.container,
            cards_layout=self.layout,
            create_card=create,
            activate_card=lambda card: self.activated.append(card.module_key),
            profile_log=lambda *_args: None,
            log_error=self.log_error,
        )

        self.assertEqual(self.activated, ["works", "easement"])

    def test_a_container_that_cannot_toggle_updates_is_logged_and_cards_are_still_added(self) -> None:
        container = Mock()
        container.setUpdatesEnabled.side_effect = RuntimeError("deleted")

        created = SettingsCardBuildService.insert_cards_batch(
            pending_names=["Works"],
            cards_container=container,
            cards_layout=self.layout,
            module_cards=self.module_cards,
            create_card=self.create_card,
            log_error=self.log_error,
        )

        self.assertEqual([card.module_key for card in created], ["works"])
        self.assertEqual(
            [entry.args[1] for entry in self.log_error.call_args_list],
            ["settings_cards_disable_updates_failed", "settings_cards_enable_updates_failed"],
        )


class DisposeCardTest(_ContainerCase):
    def setUp(self) -> None:
        super().setUp()
        self.build(["Works", "Project"])
        self.card = self.module_cards["Works"]
        self.on_pending = Mock()
        self.card.pendingChanged.connect(self.on_pending)

    def dispose(self, card=None) -> None:
        SettingsCardBuildService.dispose_card(
            card=self.card if card is None else card,
            cards_layout=self.layout,
            on_pending_changed=self.on_pending,
            log_error=self.log_error,
        )

    def test_a_removed_card_is_deactivated_disconnected_taken_out_and_deleted(self) -> None:
        card = self.card

        self.dispose()

        card.on_settings_deactivate.assert_called_once_with()
        card.pendingChanged.emit(True)
        self.on_pending.assert_not_called()
        self.assertIsNone(card.parent())
        self.assertEqual(self.layout_order(), ["user", "project", "stretch"])
        self.log_error.assert_not_called()

        _flush_deletes()
        self.assertFalse(is_usable(card))

    def test_a_failing_deactivation_is_logged_and_the_card_is_still_removed(self) -> None:
        error = RuntimeError("deactivate failed")
        self.card.on_settings_deactivate.side_effect = error

        self.dispose()

        self.log_error.assert_called_once_with(error, "settings_card_deactivate_failed")
        self.assertEqual(self.layout_order(), ["user", "project", "stretch"])

    def test_a_card_that_was_never_connected_is_logged_and_still_removed(self) -> None:
        self.card.pendingChanged.disconnect(self.on_pending)

        self.dispose()

        self.assertEqual(self.log_error.call_args.args[1], "settings_card_disconnect_failed")
        self.assertEqual(self.layout_order(), ["user", "project", "stretch"])

    def test_no_card_is_a_no_op(self) -> None:
        SettingsCardBuildService.dispose_card(
            card=None, cards_layout=self.layout, on_pending_changed=self.on_pending, log_error=self.log_error
        )

        self.log_error.assert_not_called()
        self.assertEqual(self.layout_order(), ["user", "works", "project", "stretch"])


class _RecordingCard(_FakeCard):
    """Stands in for SettingsModuleCard: records what the factory passes in."""

    def __init__(self, lang_manager, module_name, translated_name, supports_types=False, supports_statuses=False,
                 supports_tags=False, supports_archive_layer=False, module_labels=None, logic=None) -> None:
        super().__init__(module_name.lower())
        self.args = dict(
            lang_manager=lang_manager,
            module_name=module_name,
            translated_name=translated_name,
            supports_types=supports_types,
            supports_statuses=supports_statuses,
            supports_tags=supports_tags,
            supports_archive_layer=supports_archive_layer,
            module_labels=module_labels,
            logic=logic,
        )


class CardFactoryTest(_QtCase):
    def setUp(self) -> None:
        self.manager = Mock()
        self.lang = Mock()
        self.lang.translate_module_name.side_effect = lambda name: f"<{name}>"
        self.logic = Mock()
        self.switch_log = Mock()
        for patcher in (
            patch.object(factory_module, "ModuleManager", lambda: self.manager),
            patch.object(factory_module, "SettingsModuleCard", _RecordingCard),
            patch.object(factory_module.SwitchLogger, "log", self.switch_log),
            patch.object(factory_module.ThemeManager, "effective_theme", return_value="light"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.cards: list = []
        self.addCleanup(self._dispose)

    def _dispose(self) -> None:
        for card in self.cards:
            card.hide()
            card.deleteLater()
        _flush_deletes()

    def create(self, module_name: str, on_pending=None):
        card = SettingsCardFactory.create_module_card(
            lang_manager=self.lang,
            module_name=module_name,
            logic=self.logic,
            on_pending_changed=on_pending or Mock(),
        )
        self.cards.append(card)
        return card

    def test_the_card_gets_the_registered_supports_labels_and_translated_name(self) -> None:
        labels = [{"key": "contact"}]
        self.manager.getModuleSupports.return_value = (True, False, True, True)
        self.manager.getModuleLabels.return_value = labels

        card = self.create("Works")

        self.manager.getModuleSupports.assert_called_once_with("Works")
        self.assertEqual(
            card.args,
            dict(
                lang_manager=self.lang,
                module_name="Works",
                translated_name="<Works>",
                supports_types=True,
                supports_statuses=False,
                supports_tags=True,
                supports_archive_layer=True,
                module_labels=labels,
                logic=self.logic,
            ),
        )
        # The card gets its own list, so editing it cannot change the registration.
        self.assertIsNot(card.args["module_labels"], labels)

    def test_an_unregistered_module_gets_a_plain_card(self) -> None:
        self.manager.getModuleSupports.return_value = None
        self.manager.getModuleLabels.return_value = None

        card = self.create("Unknown")

        self.assertEqual(
            [card.args[name] for name in ("supports_types", "supports_statuses", "supports_tags",
                                          "supports_archive_layer")],
            [False, False, False, False],
        )
        self.assertEqual(card.args["module_labels"], [])

    def test_the_card_is_styled_as_a_setup_card_of_its_module(self) -> None:
        self.manager.getModuleSupports.return_value = (False, False, False, False)
        self.manager.getModuleLabels.return_value = []

        card = self.create("Works")

        self.assertEqual(card.objectName(), "SetupCard")
        self.assertEqual(card.property("cardTone"), "works")
        self.assertEqual(self.switch_log.call_args.args[0], "settings_card_theme_ready")
        self.assertEqual(self.switch_log.call_args.kwargs["module"], "works")

    def test_the_card_reports_its_pending_state_to_the_view(self) -> None:
        self.manager.getModuleSupports.return_value = (False, False, False, False)
        self.manager.getModuleLabels.return_value = []
        on_pending = Mock()

        card = self.create("Works", on_pending)
        card.pendingChanged.emit(True)

        on_pending.assert_called_once_with(True)


if __name__ == "__main__":
    unittest.main()
