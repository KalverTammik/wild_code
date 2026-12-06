"""The record card of the module lists: its parts, the forms it takes at different widths, the status
change that starts on it, and the "more" button."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QCoreApplication, QEvent
from qgis.PyQt.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from Kavitro_dev.python.api_actions import APIModuleActions
from Kavitro_dev.ui.module_card_factory import ModuleCardFactory
from Kavitro_dev.ui.theme_manager import ThemeManager
from Kavitro_dev.widgets.DataDisplayWidgets.ModuleConnectionActions import FULL, ICONS, MENU
from Kavitro_dev.widgets.DataDisplayWidgets.module_action_buttons import MoreActionsButton
from Kavitro_dev.widgets.DataDisplayWidgets.status_change_controller import StatusChangeController
from Kavitro_dev.widgets.RecordCard.header_band import LINE_HEIGHT
from Kavitro_dev.widgets.RecordCard.rules import HYSTERESIS, MEDIUM, NARROW, TIGHT, WIDE, rules_for
from Kavitro_dev.widgets.RecordCard.tones import contrast, tones_for

_APP = QgsApplication.instance() or QgsApplication([], False)
OPEN = {"id": "s1", "name": "Töös", "color": "6fcf73", "type": "OPEN"}
CLOSED = {"id": "s2", "name": "Peatatud", "color": "b00020", "type": "CLOSED"}
NAME = "Väga pika nimega projekt: Elva linna Tartu maantee veetorustiku rekonstrueerimine"


def record(**changes) -> dict:
    data = {
        "id": "7", "name": NAME, "number": "2026-118", "status": OPEN, "type": {"name": "Veevarustus"},
        "client": {"displayName": "Elva Vallavalitsus", "type": "COMPANY"},
        "dueAt": "2020-01-31", "startAt": "2019-05-02",
        "tags": {"edges": [{"node": {"id": str(i), "name": f"tunnus {i}"}} for i in range(4)]},
        "contacts": {"pageInfo": {"total": 7}, "edges": [
            {"notes": "liituja", "node": {"displayName": f"Inimene Number {i}"}} for i in range(5)]},
        "properties": {"pageInfo": {"total": 3, "count": 3}, "edges": []},
    }
    data.update(changes)
    return data


class WidthRulesTest(unittest.TestCase):
    def test_the_borders_of_the_four_classes(self) -> None:
        widths = (900, 899, 640, 639, 460, 459, 300)
        self.assertEqual([rules_for(width).key for width in widths], ["L", "M", "M", "S", "S", "XS", "XS"])

    def test_a_card_widens_only_when_it_passes_a_border_clearly(self) -> None:
        self.assertEqual(rules_for(900, MEDIUM), MEDIUM)
        self.assertEqual(rules_for(900 + HYSTERESIS, MEDIUM), WIDE)
        self.assertEqual(rules_for(460, TIGHT), TIGHT)
        self.assertEqual(rules_for(460 + HYSTERESIS, TIGHT), NARROW)
        # Narrowing takes effect at the border itself.
        self.assertEqual(rules_for(899, WIDE), MEDIUM)


class TonesTest(unittest.TestCase):
    def test_texts_stay_legible_on_any_status_colour_in_both_themes(self) -> None:
        from qgis.PyQt.QtGui import QColor

        for theme in ("light", "dark"):
            for color in ("1d3557", "6fcf73", "ffe14d", "b00020", "111111", "8a5cd1", "e5e7eb", "", "pole"):
                with self.subTest(theme=theme, color=color), \
                        patch.object(ThemeManager, "effective_theme", return_value=theme):
                    tones = tones_for(color)
                    self.assertGreaterEqual(contrast(tones.ground, QColor(tones.ink)), 4.5)
                    self.assertGreaterEqual(contrast(QColor(tones.pill_fill), QColor(tones.pill_ink)), 4.5)
                    self.assertGreaterEqual(contrast(QColor(tones.date_label_fill), QColor(tones.date_label_ink)), 4.5)
                    self.assertGreaterEqual(contrast(QColor(tones.base), QColor("#ffffff")), 4.5)
                    self.assertGreaterEqual(contrast(tones.ground, QColor(tones.accent)), 4.5)


class RecordCardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.failures: list[str] = []
        patcher = patch.object(sys, "excepthook",
                               lambda kind, value, _tb: self.failures.append(f"{kind.__name__}: {value}"))
        patcher.start()
        self.addCleanup(patcher.stop)
        can = patch.object(APIModuleActions, "can_update_status", side_effect=lambda module: module != "property")
        can.start()
        self.addCleanup(can.stop)

    def card(self, data=None, module="contract", width=1000):
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        card = ModuleCardFactory.create_item_card(data or record(), module_name=module)
        layout.addWidget(card)

        def delete() -> None:
            host.hide()
            host.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(delete)
        host.resize(width, 400)
        host.show()
        self.resize(card, width)
        return card

    @staticmethod
    def resize(card, width: int) -> None:
        card.parentWidget().resize(width, 400)
        for _ in range(4):
            QCoreApplication.processEvents()

    def shown(self, card) -> set:
        parts = ("client", "members", "contact_tiles", "contact_initials", "contact_count", "type_chip",
                 "tags_view", "tag_count", "name_line", "name_lines", "date_block")
        return {name for name in parts if getattr(card, name) is not None and getattr(card, name).isVisibleTo(card)}

    def test_each_width_class_shows_its_own_forms(self) -> None:
        expected = {
            1000: ("L", FULL, {"client", "members", "contact_tiles", "type_chip", "tags_view", "name_line",
                               "date_block"}),
            700: ("M", ICONS, {"client", "members", "contact_tiles", "type_chip", "tags_view", "name_line",
                               "date_block"}),
            500: ("S", ICONS, {"client", "members", "contact_initials", "tags_view", "name_lines", "date_block"}),
            340: ("XS", MENU, {"contact_count", "tag_count", "name_lines", "date_block"}),
        }
        card = self.card()
        # Down and up again: parts that left a row must come back to it.
        for width in (1000, 700, 500, 340, 500, 700, 1000):
            key, form, parts = expected[width]
            with self.subTest(width=width):
                self.resize(card, width)
                self.assertEqual((card.rules.key, card.actions.form), (key, form))
                self.assertEqual(self.shown(card), parts)
        self.assertEqual(self.failures, [])

    def test_nothing_in_the_header_covers_the_line_under_it(self) -> None:
        card = self.card()
        for width in (1000, 700, 500, 340):
            with self.subTest(width=width):
                self.resize(card, width)
                lowest = card.band.height() - LINE_HEIGHT
                for part in (card.status_block, card.date_block):
                    if part.parentWidget() is card.band and part.isVisibleTo(card):
                        self.assertLessEqual(part.geometry().y() + part.height(), lowest)

    def test_the_card_fits_the_narrowest_width_of_every_class(self) -> None:
        for module in ("project", "contract", "works"):
            card = self.card(module=module)
            for width in (900, 640, 460, 300):
                with self.subTest(module=module, width=width):
                    self.resize(card, width)
                    self.assertLessEqual(card.minimumSizeHint().width(), width)
                    if width == 300:  # room to spare: other systems' fonts are wider (CI, 2026-11-29)
                        self.assertLessEqual(card.minimumSizeHint().width(), 270)

    def test_the_date_says_how_late_it_is_and_is_short_when_narrow(self) -> None:
        card = self.card()
        self.assertEqual(card.date_block.state(), "overdue")
        self.assertRegex(card.date_block.value.text(), r"^31\.01 · \d+ ")
        self.resize(card, 500)
        self.assertEqual(card.date_block.value.text(), "31.01")

    def test_a_record_without_dates_contacts_tags_or_client_still_has_a_card(self) -> None:
        card = self.card({"id": "1", "name": "Tühi", "status": OPEN})
        for width in (1000, 340):
            self.resize(card, width)
        self.assertEqual(self.shown(card), {"name_lines", "date_block"})
        self.assertTrue(card.date_block.label.isHidden())
        self.assertEqual(self.failures, [])

    def test_a_record_without_a_number_shows_the_status_pill_alone(self) -> None:
        card = self.card(record(number=None), module="works")
        block = card.status_block
        self.assertTrue(block.number_label.isHidden())
        self.assertFalse(block.status_widget.isHidden())
        self.assertIn(card.tones.pill_fill, block.styleSheet())

    def test_a_record_without_an_id_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            ModuleCardFactory.create_item_card({"name": "x"}, module_name="project")

    def test_the_status_line_opens_the_status_menu(self) -> None:
        card = self.card()
        line = card.status_block.status_widget
        self.assertIsInstance(line, QPushButton)
        self.assertIn("Töös", line.text())
        with patch.object(StatusChangeController, "show_status_menu") as menu:
            line.click()
        menu.assert_called_once_with(anchor_widget=line)

    def test_a_module_without_a_status_change_shows_the_status_only(self) -> None:
        card = self.card(module="property")
        self.assertIsInstance(card.status_block.status_widget, QLabel)
        self.assertEqual(card.status_block.status_widget.text(), "Töös")

    def test_the_status_line_shows_that_a_change_is_running(self) -> None:
        card = self.card()
        controller = card.status_block._changes
        controller.busy_changed.emit(True)
        self.assertEqual(card.status_block.status_widget.text(), "…")
        controller.busy_changed.emit(False)
        self.assertIn("Töös", card.status_block.status_widget.text())

    def test_a_status_from_the_card_menu_recolours_only_its_own_card(self) -> None:
        card, other = self.card(), self.card(record(id="8"))
        before = card.tones.status.name()
        more = card.findChild(MoreActionsButton)

        more.apply_item_status(CLOSED)

        self.assertIn("Peatatud", card.status_block.status_widget.text())
        self.assertNotEqual(card.tones.status.name(), before)
        self.assertIn("Töös", other.status_block.status_widget.text())

    def test_the_more_button_stands_on_the_card_only_where_there_is_a_detail(self) -> None:
        with_detail = self.card(module="contract")
        self.assertTrue(with_detail.extra_info.handle.isVisibleTo(with_detail))
        without = self.card(module="property")
        self.assertIsNone(without.extra_info.handle)

    def test_the_menu_form_offers_the_other_actions_as_rows(self) -> None:
        card = self.card(width=340)
        more = card.findChild(MoreActionsButton)
        rows = [action for action in more.menu().actions() if action.isVisible() and not action.isSeparator()]
        hidden = [button for button in card.actions.buttons if button is not more]

        self.assertTrue(all(button.isHidden() for button in hidden))
        self.assertGreaterEqual(len(rows), len(hidden))
        self.resize(card, 1000)
        visible = [action.text() for action in more.menu().actions() if action.isVisible()]
        self.assertNotIn(rows[0].text(), visible)

    def test_the_client_is_a_neutral_tile_whatever_the_status(self) -> None:
        card = self.card()
        before = card.client.styleSheet()
        card.apply_status(record(status=CLOSED))
        self.assertEqual(card.client.styleSheet(), before)
        self.assertEqual(card.client.styleSheet().count("QFrame#ContactTile"), 2)  # its own rule and the card's

    def test_the_buttons_stand_on_one_line_and_the_map_button_gives_no_count(self) -> None:
        card = self.card()
        for width in (1000, 700):
            with self.subTest(width=width):
                self.resize(card, width)
                boxes = {(button.y(), button.height()) for button in card.actions.buttons}
                self.assertEqual(len(boxes), 1, boxes)
                self.assertNotRegex(" ".join(button.text() for button in card.actions.buttons), "[0-9]")

    def test_the_theme_can_change_under_a_card(self) -> None:
        with patch.object(ThemeManager, "effective_theme", return_value="light"):
            card = self.card()
            card.retheme()
        light = card.tones
        with patch.object(ThemeManager, "effective_theme", return_value="dark"):
            card.retheme()
            card.grab()
        self.assertNotEqual(card.tones.ground, light.ground)
        self.assertEqual(self.failures, [])


if __name__ == "__main__":
    unittest.main()
