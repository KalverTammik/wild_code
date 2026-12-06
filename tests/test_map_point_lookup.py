"""The feature under a map click, shared by every module (utils/layers/map_point_lookup.py).

A new work was linked to the wrong property: the works lookup took the first property whose bounding
box touched the click, and a neighbour's box often covers it.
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

from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer

from Kavitro_dev.modules.works import works_layer_service as works_module
from Kavitro_dev.modules.works.works_layer_service import WorksLayerService
from Kavitro_dev.utils.layers import map_point_lookup as lookup

_APP = QgsApplication.instance() or QgsApplication([], False)

# An L-shaped property whose bounding box covers the neighbour's corner, and the neighbour.
L_SHAPE = "POLYGON((0 0, 100 0, 100 20, 20 20, 20 100, 0 100, 0 0))"
NEIGHBOUR = "POLYGON((30 30, 90 30, 90 90, 30 90, 30 30))"


def property_layer() -> QgsVectorLayer:
    layer = QgsVectorLayer("Polygon?crs=EPSG:3301&field=tunnus:string", "kinnistud", "memory")
    for number, wkt in (("L", L_SHAPE), ("NAABER", NEIGHBOUR)):  # the L comes first, as the old lookup took it
        feature = QgsFeature(layer.fields())
        feature.setAttribute("tunnus", number)
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        layer.dataProvider().addFeature(feature)
    return layer


def canvas(units_per_pixel: float = 1.0) -> Mock:
    interface = Mock()
    interface.mapCanvas.return_value.mapUnitsPerPixel.return_value = units_per_pixel
    return interface


class FeatureUnderPointTest(unittest.TestCase):
    def test_the_property_the_point_is_on_not_the_first_box_that_covers_it(self) -> None:
        found = lookup.feature_under_point(property_layer(), QgsPointXY(60, 60), 3.0)
        self.assertEqual(found["tunnus"], "NAABER")

    def test_a_point_in_the_gap_finds_no_property(self) -> None:
        # Inside the L's box and outside both polygons.
        self.assertIsNone(lookup.feature_under_point(property_layer(), QgsPointXY(25, 25), 1.0))

    def test_the_works_lookup_links_the_property_under_the_point(self) -> None:
        layer = property_layer()
        with patch.object(works_module, "iface", canvas()), \
                patch.object(works_module.ActiveLayersHelper, "resolve_main_property_layer", return_value=layer), \
                patch.object(WorksLayerService, "_point_in_layer_crs", side_effect=lambda point, _layer: point):
            found = WorksLayerService.find_property_feature_at_point(QgsPointXY(60, 60))
        self.assertEqual(found["tunnus"], "NAABER")


class SearchRadiusTest(unittest.TestCase):
    def test_pixels_follow_the_scale_with_a_floor(self) -> None:
        self.assertEqual(lookup.search_radius(canvas(2.0).mapCanvas(), 3), 6.0)
        self.assertEqual(lookup.search_radius(canvas(0.1).mapCanvas(), 5, minimum=1.0), 1.0)

    def test_an_unusable_scale_or_canvas_falls_back(self) -> None:
        broken = Mock()
        broken.mapUnitsPerPixel.side_effect = RuntimeError("canvas deleted")
        for bad_canvas, pixels in ((broken, 3), (None, 3), (canvas(1.0).mapCanvas(), "far")):
            with self.subTest(pixels=pixels):
                self.assertEqual(lookup.search_radius(bad_canvas, pixels), lookup.FALLBACK_RADIUS)


if __name__ == "__main__":
    unittest.main()
