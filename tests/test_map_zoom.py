"""One engine moves the map: it converts to the canvas CRS and also shows a single point."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsPointXY, QgsRectangle, QgsVectorLayer,
)

from Kavitro_dev.utils.MapTools import MapHelpers as maphelpers_module
from Kavitro_dev.utils.MapTools.MapHelpers import MapHelpers

TALLINN = QgsPointXY(542000, 6588000)  # EPSG:3301


def layer_with(geometry: QgsGeometry, kind: str) -> QgsVectorLayer:
    layer = QgsVectorLayer(f"{kind}?crs=EPSG:3301", "kiht", "memory")
    feature = QgsFeature(layer.fields())
    feature.setGeometry(geometry)
    layer.dataProvider().addFeatures([feature])
    return layer


class MapZoomTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QgsApplication.instance() or QgsApplication([], False)

    def canvas(self, crs: str, extent: QgsRectangle | None = None) -> Mock:
        interface = Mock()
        canvas = interface.mapCanvas.return_value
        canvas.mapSettings.return_value.destinationCrs.return_value = QgsCoordinateReferenceSystem(crs)
        canvas.extent.return_value = extent or QgsRectangle(0, 0, 1000, 1000)
        self.addCleanup(patch.stopall)
        patch.object(maphelpers_module, "iface", interface).start()
        return canvas

    def test_a_point_is_shown_and_not_only_selected(self) -> None:
        layer = layer_with(QgsGeometry.fromPointXY(TALLINN), "Point")
        canvas = self.canvas("EPSG:3301")

        MapHelpers.select_features_by_ids(layer, [1], zoom=True)

        self.assertEqual(layer.selectedFeatureIds(), [1])
        shown = canvas.setExtent.call_args.args[0]
        self.assertAlmostEqual(shown.center().x(), TALLINN.x(), places=3)
        self.assertAlmostEqual(shown.width(), 1000)  # the scale the user had stays

    def test_the_extent_follows_the_canvas_crs(self) -> None:
        layer = layer_with(QgsGeometry.fromRect(QgsRectangle(541000, 6587000, 543000, 6589000)), "Polygon")
        canvas = self.canvas("EPSG:4326")

        MapHelpers.select_features_by_ids(layer, [1], zoom=True)

        shown = canvas.setExtent.call_args.args[0]
        self.assertTrue(24 < shown.center().x() < 25 and 59 < shown.center().y() < 60, shown.toString())

    def test_the_same_crs_only_pads_the_extent_by_a_fifth(self) -> None:
        layer = layer_with(QgsGeometry.fromRect(QgsRectangle(0, 0, 10, 10)), "Polygon")
        canvas = self.canvas("EPSG:3301")

        MapHelpers.select_features_by_ids(layer, [1], zoom=True)

        self.assertAlmostEqual(canvas.setExtent.call_args.args[0].width(), 12.0)
        canvas.refresh.assert_called_once_with()

    def test_nothing_moves_without_a_canvas_or_a_shape(self) -> None:
        layer = layer_with(QgsGeometry(), "Polygon")
        with patch.object(maphelpers_module, "iface", None):
            self.assertFalse(MapHelpers.zoom_canvas_to_extent(layer, QgsRectangle(0, 0, 1, 1)))
        canvas = self.canvas("EPSG:3301")

        MapHelpers.select_features_by_ids(layer, [1], zoom=True)

        self.assertFalse(MapHelpers.zoom_canvas_to_extent(layer, None))
        canvas.setExtent.assert_not_called()

    def test_every_zoom_goes_through_the_same_engine(self) -> None:
        layer = layer_with(QgsGeometry.fromPointXY(TALLINN), "Point")
        canvas = self.canvas("EPSG:3301")
        feature = next(layer.getFeatures())

        MapHelpers._zoom_to_features_in_layer([feature], layer, select=True)
        MapHelpers.apply_scope_preview(layer, [feature.id()], QgsRectangle(TALLINN, TALLINN))

        self.assertEqual(canvas.setExtent.call_count, 2)


if __name__ == "__main__":
    unittest.main()
