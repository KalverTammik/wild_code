"""The panel on the map canvas: its parts, collapsing, the identify button, the pending badge and
the count of GIS features that wait for a work."""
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

from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer
from qgis.PyQt.QtCore import QCoreApplication, QElapsedTimer, QEvent, Qt
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QWidget

from Kavitro_dev.modules.works.works_layer_service import WorksLayerService
from Kavitro_dev.ui import map_canvas_actions
from Kavitro_dev.ui.map_canvas_panel import MapCanvasPanel
from Kavitro_dev.ui.map_pending_works_counter import PendingWorksCounter
from Kavitro_dev.ui.map_tools.module_identify_tool import ModuleIdentifyToolController
from Kavitro_dev.widgets.SearchResultsWidget import SearchResultsWidget

_APP = QgsApplication.instance() or QgsApplication([], False)


def delete_now(widget) -> None:
    widget.hide()
    widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def works_layer(rows) -> QgsVectorLayer:
    """`rows`: (ext_job_id, ext_system, has a point)"""
    layer = QgsVectorLayer("Point?crs=EPSG:3301&field=ext_job_id:string&field=ext_system:string", "w", "memory")
    features = []
    for task_id, system, has_point in rows:
        feature = QgsFeature(layer.fields())
        feature.setAttributes([task_id, system])
        if has_point:
            feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(1, 2)))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


class PanelTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stored = {"search": True, "actions": True, "collapsed": False}
        service = Mock(
            map_canvas_search_bar_enabled=lambda: self.stored["search"],
            map_canvas_glass_action_bar_enabled=lambda: self.stored["actions"],
            map_canvas_panel_collapsed=self._collapsed,
        )
        for patcher in (patch("Kavitro_dev.ui.map_canvas_panel.SettingsService", return_value=service),
                        patch.object(PendingWorksCounter, "schedule")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.host = QWidget()
        self.host.resize(900, 500)
        self.host.show()
        self.addCleanup(delete_now, self.host)

    def _collapsed(self, value=None):
        if value is not None:
            self.stored["collapsed"] = value
        return self.stored["collapsed"]

    def panel(self) -> MapCanvasPanel:
        panel = MapCanvasPanel(parent=self.host)
        panel.show()
        QCoreApplication.processEvents()
        return panel

    def shown(self, panel) -> tuple:
        return tuple(widget.isVisibleTo(panel) for widget in (
            panel.field, panel.new_work_button, panel.identify_button, panel.pending_button))

    def test_the_settings_choose_the_parts_and_the_panel_fits_them(self) -> None:
        panel = self.panel()
        both = panel.width()
        self.assertEqual(self.shown(panel), (True, True, True, True))
        panel.set_parts(search=True, actions_on=False)
        search_only = panel.width()
        self.assertEqual(self.shown(panel), (True, False, False, False))
        panel.set_parts(search=False, actions_on=True)
        self.assertEqual(self.shown(panel), (False, True, True, True))
        self.assertLess(search_only, both)
        self.assertLess(panel.width(), search_only)
        self.assertFalse(panel.shortcut.isEnabled())

    def test_collapsing_leaves_one_button_and_is_remembered(self) -> None:
        panel = self.panel()
        wide = panel.width()
        panel.collapse_button.click()
        self.assertEqual((self.stored["collapsed"], panel.surface.isVisibleTo(panel)), (True, False))
        self.assertLess(panel.width(), 80)
        again = self.panel()
        self.assertFalse(again.surface.isVisibleTo(again))
        again.focus_search()  # the shortcut opens it
        self.assertEqual((again.surface.isVisibleTo(again), again.width()), (True, wide))
        self.assertFalse(self.stored["collapsed"])

    def test_the_cross_shows_with_text_and_empties_the_field_as_escape_does(self) -> None:
        panel = self.panel()
        self.assertFalse(panel.clear_button.isVisibleTo(panel))
        with patch.object(panel.search_controller, "search"):
            panel.search_edit.setText("ta")
            self.assertTrue(panel.clear_button.isVisibleTo(panel))
            panel.clear_button.click()
            self.assertEqual(panel.search_edit.text(), "")
            panel.search_edit.setText("ta")
            QTest.keyClick(panel.search_edit, Qt.Key.Key_Escape)
            self.assertEqual(panel.search_edit.text(), "")

    def test_the_identify_button_stays_down_only_while_its_tool_runs(self) -> None:
        panel = self.panel()
        with patch.object(map_canvas_actions, "start_identify", return_value=False):
            panel.identify_button.click()
        self.assertFalse(panel.identify_button.isChecked())
        with patch.object(map_canvas_actions, "start_identify", return_value=True):
            panel.identify_button.click()
        self.assertTrue(panel.identify_button.isChecked())
        with patch.object(ModuleIdentifyToolController, "cancel_active") as cancel:
            panel.identify_button.click()
        cancel.assert_called_once()
        panel.identify_button.setChecked(True)
        panel._sync_identify()  # another map tool took over
        self.assertFalse(panel.identify_button.isChecked())

    def test_the_badge_shows_a_count_and_hides_at_zero(self) -> None:
        panel = self.panel()
        panel.show_pending_count(3)
        self.assertEqual((panel.pending_badge.text(), panel.pending_badge.isVisibleTo(panel)), ("3", True))
        self.assertIn("(3)", panel.pending_button.toolTip())
        panel.show_pending_count(250)
        self.assertEqual(panel.pending_badge.text(), "99+")
        self.assertLessEqual(panel.pending_badge.geometry().right(), panel.pending_button.width())
        panel.show_pending_count(0)
        self.assertFalse(panel.pending_badge.isVisibleTo(panel))
        self.assertNotIn("(", panel.pending_button.toolTip())

    def test_its_results_have_no_second_cross_and_no_blurring_shadow(self) -> None:
        results = self.panel().search_results_widget
        header = SearchResultsWidget()
        self.addCleanup(delete_now, header)
        self.assertTrue(results.close_button.isHidden())
        self.assertIsNone(results.resultsList.graphicsEffect())
        self.assertFalse(header.close_button.isHidden())  # the plugin window's search keeps both
        self.assertIsNotNone(header.resultsList.graphicsEffect())

    def test_both_themes_style_it(self) -> None:
        for theme in ("light", "dark"):
            with patch("Kavitro_dev.ui.theme_manager.ThemeManager.effective_theme", return_value=theme):
                panel = self.panel()
                self.assertIn("MapCanvasPanelSurface", panel.styleSheet())
                panel.retheme()
                panel.grab()


class PendingCountTest(unittest.TestCase):
    ROWS = (("", "", True), (None, None, True), ("17", "", True), ("", "KAVITRO", True), ("", "", False))

    def test_only_drawn_features_without_a_task_or_a_system_count(self) -> None:
        layer = works_layer(self.ROWS)
        self.assertEqual(WorksLayerService.pending_gis_counter(layer)(), 2)
        self.assertEqual(len(WorksLayerService.pending_gis_work_features(layer)), 2)

    def test_the_counter_reports_the_count_from_its_thread(self) -> None:
        layer = works_layer(self.ROWS)
        counter = PendingWorksCounter()
        counts: list[int] = []
        counter.counted.connect(counts.append)
        with patch.object(WorksLayerService, "resolve_main_layer", return_value=layer):
            counter._count()
            clock = QElapsedTimer()
            clock.start()
            while not counts and clock.elapsed() < 5000:
                QCoreApplication.processEvents()
        self.assertEqual(counts, [2])
        counter._timer.stop()

    def test_no_works_layer_counts_as_zero(self) -> None:
        counter = PendingWorksCounter()
        counts: list[int] = []
        counter.counted.connect(counts.append)
        with patch.object(WorksLayerService, "resolve_main_layer", return_value=None):
            counter._count()
        self.assertEqual(counts, [0])


if __name__ == "__main__":
    unittest.main()
