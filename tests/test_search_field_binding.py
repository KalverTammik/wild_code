"""The header and the map panel search through one binding: a closed list stays closed when a late
answer arrives, row colours follow the theme, and easement results open in the easements module."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.PyQt.QtCore import QEvent, QPoint, QPointF, Qt
from qgis.PyQt.QtGui import QMouseEvent
from qgis.PyQt.QtWidgets import QApplication, QLineEdit, QWidget

from Kavitro_dev.constants.module_names import Module
from Kavitro_dev.ui import search_result_router as router
from Kavitro_dev.utils.search import UnifiedSearchController as search_module
from Kavitro_dev.utils.search import task_split
from Kavitro_dev.widgets.HeaderWidget import HeaderWidget
from Kavitro_dev.widgets.search_field_binding import SearchFieldBinding

_APP = QApplication.instance() or QApplication([])
ANSWER = [{"type": "PROJECTS", "total": 1, "hits": [{"id": "1", "title": "Kase tee"}]}]


class _Owner(QWidget):
    _active_token = None

    def is_token_active(self, token) -> bool:
        return True


class BindingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.owner = _Owner()
        self.field = QLineEdit(self.owner)
        self.binding = SearchFieldBinding(self.owner, self.field)
        self.addCleanup(self.owner.deleteLater)

    def _search(self, text: str) -> int:
        """Search without a worker and return the request's token."""
        self.field.setText(text)
        with patch.object(search_module, "start_worker"):
            self.binding.search_now()
        return self.binding.controller._request_token

    def test_an_answer_shows_the_list(self) -> None:
        token = self._search("Kase")
        self.binding.controller._handle_success({"data": {"search": ANSWER}}, None, token)
        self.assertTrue(self.binding.results.isVisible())

    def test_a_list_the_user_closed_stays_closed_when_the_answer_arrives(self) -> None:
        token = self._search("Kase")
        self.assertTrue(self.binding.results.isVisible())  # the "searching" line

        self.binding.results.hide_results()  # cross, Esc or a click elsewhere
        self.binding.controller._handle_success({"data": {"search": ANSWER}}, None, token)

        self.assertFalse(self.binding.results.isVisible())

    def test_short_text_closes_the_list_and_drops_the_search(self) -> None:
        token = self._search("Kase")
        self.field.setText("Ka")
        self.binding.controller._handle_success({"data": {"search": ANSWER}}, None, token)
        self.assertFalse(self.binding.results.isVisible())

    def test_short_text_sends_nothing(self) -> None:
        self.field.setText("Ka")
        with patch.object(self.binding.controller, "search") as search:
            self.binding.search_now()
        search.assert_not_called()


class ScrollBarTest(unittest.TestCase):
    """The user could not drag the list's scroll bar: a click or focus there closed the list."""

    def setUp(self) -> None:
        self.owner = _Owner()
        self.field = QLineEdit(self.owner)
        self.binding = SearchFieldBinding(self.owner, self.field)
        self.addCleanup(self.owner.deleteLater)
        groups = [{"type": kind, "total": 10, "hits": [{"id": str(i), "title": f"{kind} {i}"} for i in range(10)]}
                  for kind in ("PROJECTS", "CONTRACTS", "PROPERTIES")]
        self.binding.results.show_results(groups, self.field)
        self.scroll_bar = self.binding.results.resultsList.verticalScrollBar()

    def test_the_scroll_bar_never_takes_the_focus(self) -> None:
        self.assertEqual(self.scroll_bar.focusPolicy(), Qt.FocusPolicy.NoFocus)

    def test_focus_moving_into_the_list_keeps_it_open(self) -> None:
        results = self.binding.results
        results._on_application_focus_changed(self.field, self.scroll_bar)
        results._on_application_focus_changed(self.scroll_bar, None)
        self.assertTrue(results.isVisible())

    def test_qgis_losing_the_focus_to_a_press_on_the_list_keeps_it_open(self) -> None:
        # On the map Windows takes the focus from QGIS before the press on the list arrives.
        results = self.binding.results
        inside = results.geometry().center()
        with patch("Kavitro_dev.widgets.SearchResultsWidget.QCursor.pos", return_value=inside):
            results._on_application_focus_changed(self.field, None)
        self.assertTrue(results.isVisible())

        outside = results.geometry().bottomRight() + QPoint(50, 50)
        with patch("Kavitro_dev.widgets.SearchResultsWidget.QCursor.pos", return_value=outside):
            results._on_application_focus_changed(self.field, None)
        self.assertFalse(results.isVisible())  # switching away from QGIS still closes it

    def test_the_list_never_takes_the_focus_from_qgis(self) -> None:
        flags = self.binding.results.windowFlags()
        self.assertTrue(flags & Qt.WindowType.WindowDoesNotAcceptFocus)

    def test_a_release_on_the_list_gives_qgis_its_focus_back(self) -> None:
        # Otherwise nothing has the focus and a switch to another program leaves the list open.
        results = self.binding.results
        release = QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(3, 3), QPointF(3, 3),
                              Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        with patch("Kavitro_dev.widgets.SearchResultsWidget.QApplication.activeWindow", return_value=None),                 patch.object(self.owner, "activateWindow") as activate:
            results.eventFilter(self.scroll_bar, release)
        activate.assert_called_once_with()

    def test_a_press_on_the_scroll_bar_keeps_it_open(self) -> None:
        results = self.binding.results
        press = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(3, 3), QPointF(-500, -500),
                            Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        self.assertFalse(results.eventFilter(self.scroll_bar, press))
        self.assertTrue(results.isVisible())


class RowColourTest(unittest.TestCase):
    def test_status_and_error_rows_are_lighter_in_the_dark_theme(self) -> None:
        binding = SearchFieldBinding(_Owner(), QLineEdit())
        colours = {}
        for theme in ("light", "dark"):
            with patch("Kavitro_dev.ui.theme_manager.ThemeManager.effective_theme", return_value=theme):
                binding.results.show_status_message("otsin", None)
                status = binding.results.resultsList.item(0).foreground().color().lightness()
                binding.results.show_status_message("viga", None, is_error=True)
                error = binding.results.resultsList.item(0).foreground().color().lightness()
            colours[theme] = (status, error)
        self.assertGreater(colours["dark"][0], colours["light"][0])
        self.assertGreater(colours["dark"][1], colours["light"][1])


class HeaderUsesBindingTest(unittest.TestCase):
    def test_a_result_click_reaches_the_header_signal(self) -> None:
        header = HeaderWidget("Kavitro", lambda: None, lambda: None)
        self.addCleanup(header.deleteLater)
        clicked = []
        header.searchResultClicked.connect(lambda *args: clicked.append(args))

        header.search.results.resultClicked.emit("PROJECTS", "1", "Kase tee")

        self.assertIsInstance(header.search, SearchFieldBinding)
        self.assertEqual(clicked, [("PROJECTS", "1", "Kase tee")])


class RouterTest(unittest.TestCase):
    def test_an_easement_result_opens_in_the_easements_module(self) -> None:
        instance = Mock()
        dialog = SimpleNamespace(moduleManager=Mock())
        dialog.moduleManager.getActiveModuleInstance.return_value = instance

        with patch("Kavitro_dev.ui.module_switch_helper.ModuleSwitchHelper.switch_module") as switch:
            router.SearchUIController.handle_search_result(dialog, "EASEMENTS", "7", "Servituut 7")

        switch.assert_called_once_with(Module.EASEMENT.name, dialog=dialog)
        instance.open_item_from_search.assert_called_once_with("EASEMENTS", "7", "Servituut 7")

    def test_a_split_group_opens_its_module_directly(self) -> None:
        for group, module in (("WORKS", Module.WORKS), ("ASBUILT", Module.ASBUILT)):
            instance = Mock()
            dialog = SimpleNamespace(moduleManager=Mock())
            dialog.moduleManager.getActiveModuleInstance.return_value = instance
            with patch("Kavitro_dev.ui.module_switch_helper.ModuleSwitchHelper.switch_module") as switch:
                router.SearchUIController.handle_search_result(dialog, group, "9", "x")
            self.assertEqual(switch.call_args.args[0], module.name)
            instance.open_item_from_search.assert_called_once_with(group, "9", "x")

    def _click_task(self, fetch):
        """Click an unsplit task result with the worker run at once."""
        instance = Mock()
        dialog = SimpleNamespace(moduleManager=Mock())
        dialog.moduleManager.getActiveModuleInstance.return_value = instance

        def run_now(worker):
            try:
                worker.finished.emit(fetch())
            except Exception as exc:  # noqa: BLE001 - what the real worker turns into its error signal
                worker.error.emit(str(exc))

        with patch.object(router, "start_worker", side_effect=run_now),                 patch.object(router, "as_built_type_ids", return_value={"22"}),                 patch("Kavitro_dev.ui.module_switch_helper.ModuleSwitchHelper.switch_module") as switch:
            router.SearchUIController.handle_search_result(dialog, "TASKS", "9", "Teostusjoonis 9")
        return switch, instance

    def test_an_unsplit_task_reads_its_type_on_click(self) -> None:
        switch, instance = self._click_task(lambda: "22")
        self.assertEqual(switch.call_args.args[0], Module.ASBUILT.name)
        instance.open_item_from_search.assert_called_once_with("TASKS", "9", "Teostusjoonis 9")
        self.assertIsNone(router.SearchUIController._task_lookup)

    def test_a_task_whose_type_cannot_be_read_opens_in_works(self) -> None:
        def offline():
            raise RuntimeError("offline")

        switch, instance = self._click_task(offline)
        self.assertEqual(switch.call_args.args[0], Module.WORKS.name)
        instance.open_item_from_search.assert_called_once()

    def test_a_group_without_a_module_tells_the_user(self) -> None:
        with patch.object(router.ModernMessageDialog, "show_info") as info, \
                patch("Kavitro_dev.ui.module_switch_helper.ModuleSwitchHelper.switch_module") as switch:
            router.SearchUIController.handle_search_result(Mock(), "SUBMISSIONS", "1", "x")
        info.assert_called_once()
        switch.assert_not_called()


def _tasks(*nodes):
    return {"tasks": {"pageInfo": {"total": len(nodes)},
                      "edges": [{"node": {"id": i, "title": f"Kirje {i}", "type": {"id": type_id}}}
                                for i, type_id in nodes]}}


class TaskGroupsTest(unittest.TestCase):
    """The as-built drawings fell outside the ten tasks the unified search returns."""

    GROUPS = [
        {"type": "PROJECTS", "total": 1, "hits": [{"id": "p", "title": "Projekt"}]},
        {"type": "TASKS", "total": 40, "hits": [{"id": "1", "title": "66601:008:0123 · Õpetajate tee 1"}]},
        {"type": "CONTRACTS", "total": 1, "hits": [{"id": "c", "title": "Leping"}]},
    ]

    def test_tasks_become_works_and_as_built_groups_in_place(self) -> None:
        api = Mock()
        api.send_query.return_value = _tasks(("1", "56"), ("2", "30"), ("3", "99"), ("4", "57"))

        groups = task_split.replace_task_group(self.GROUPS, "õpetajate", {"56", "57"}, {"30", "31"}, api)

        self.assertEqual([(g["type"], g["total"], [h["id"] for h in g["hits"]]) for g in groups],
                         [("PROJECTS", 1, ["p"]), ("WORKS", 2, ["1", "4"]), ("ASBUILT", 1, ["2"]),
                          ("CONTRACTS", 1, ["c"])])  # type 99 belongs to no module
        self.assertEqual(groups[1]["hits"][0]["title"], "66601:008:0123 · Õpetajate tee 1")  # the search's title
        self.assertEqual(groups[1]["hits"][1]["title"], "Kirje 4")

    def test_the_server_gets_no_where_filter_with_search(self) -> None:
        # search together with where made the server answer "Internal server error".
        api = Mock()
        api.send_query.return_value = _tasks()
        task_split.search_task_groups("õpetajate", {"56"}, {"30"}, api)
        query, variables = api.send_query.call_args.args[0], api.send_query.call_args.kwargs["variables"]
        self.assertNotIn("where", query)
        self.assertEqual(variables, {"first": task_split.SEARCHED_TASKS, "search": "õpetajate"})

    def test_works_without_types_are_all_tasks_but_the_as_built_ones(self) -> None:
        api = Mock()
        api.send_query.return_value = _tasks(("1", "56"), ("2", "30"), ("3", ""))
        groups = task_split.search_task_groups("x", set(), {"30"}, api)
        self.assertEqual([(g["type"], [h["id"] for h in g["hits"]]) for g in groups],
                         [("WORKS", ["1", "3"]), ("ASBUILT", ["2"])])

    def test_a_group_shows_at_most_ten(self) -> None:
        api = Mock()
        api.send_query.return_value = _tasks(*[(str(n), "56") for n in range(14)])
        (works,) = task_split.search_task_groups("x", set(), set(), api)
        self.assertEqual((works["total"], len(works["hits"])), (14, 10))

    def test_a_failed_task_search_keeps_the_tasks_group(self) -> None:
        api = Mock()
        api.send_query.side_effect = RuntimeError("offline")
        self.assertEqual(task_split.replace_task_group(self.GROUPS, "x", set(), {"30"}, api), self.GROUPS)

    def test_no_tasks_found_means_no_second_request(self) -> None:
        api = Mock()
        task_split.replace_task_group(self.GROUPS[:1], "x", set(), {"30"}, api)
        api.send_query.assert_not_called()

    def test_the_search_worker_returns_the_module_groups(self) -> None:
        with patch.object(search_module, "APIClient") as client,                 patch.object(search_module, "GraphQLQueryLoader"):
            client.return_value.send_query.side_effect = [
                {"search": self.GROUPS}, _tasks(("1", "56"), ("2", "30"))]
            payload = search_module.UnifiedSearchController()._run_search("term", {"56"}, {"30"})
        self.assertEqual([g["type"] for g in payload["search"]], ["PROJECTS", "WORKS", "ASBUILT", "CONTRACTS"])
        searched = client.return_value.send_query.call_args_list[0].kwargs["variables"]["input"]["types"]
        self.assertNotIn("SUBMISSIONS", searched)  # no plugin module opens these
        self.assertNotIn("SPECIFICATIONS", searched)

    def test_both_module_settings_are_read(self) -> None:
        settings = Mock()
        settings.load_module_preference_ids.side_effect = lambda module, support_key: {
            "works": ["56"], "asbuilt": ["30", "31"]}[module]
        self.assertEqual(task_split.module_task_types(settings), ({"56"}, {"30", "31"}))

    def test_group_names_are_translated(self) -> None:
        from Kavitro_dev.languages.language_manager import LanguageManager
        lang = LanguageManager("et")
        for group in ("WORKS", "ASBUILT"):
            self.assertNotEqual(lang.translate_module_name(group).lower(), group.lower())


if __name__ == "__main__":
    unittest.main()
