"""The feature under a map click: one search for every module and map tool.

A polygon or line counts when the clicked point is on it; a point feature counts when it lies within
a few screen pixels of the click, the nearest one first. The search area alone is not enough: a
neighbouring property's bounding box often covers the click, and a new work was linked to it.

The callers keep their own canvas lookup and their own log event; these functions raise instead.
"""
from __future__ import annotations

from typing import Optional

from qgis.core import (
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureRequest,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
    QgsWkbTypes,
)

FALLBACK_RADIUS = 2.0  # map units, when the canvas cannot give a scale


def search_radius(canvas, radius_pixels, *, minimum: float = 0.0) -> float:
    """radius_pixels screen pixels in map units at the canvas scale; FALLBACK_RADIUS when unknown."""
    try:
        radius = canvas.mapUnitsPerPixel() * float(radius_pixels)
    except (AttributeError, RuntimeError, TypeError, ValueError, OverflowError):  # no canvas or no usable number
        radius = 0.0
    if radius <= 0:
        return FALLBACK_RADIUS
    return max(radius, minimum)


def canvas_point_in_layer_crs(canvas, point: QgsPointXY, layer: QgsVectorLayer) -> QgsPointXY:
    """The canvas point in the layer's coordinates (raises when the transform fails)."""
    source_crs = canvas.mapSettings().destinationCrs()
    target_crs = layer.crs()
    if not source_crs.isValid() or not target_crs.isValid() or source_crs == target_crs:
        return point
    transform = QgsCoordinateTransform(source_crs, target_crs, QgsProject.instance().transformContext())
    return transform.transform(point)


def feature_under_point(layer: QgsVectorLayer, layer_point: QgsPointXY, radius: float) -> Optional[QgsFeature]:
    """The feature at `layer_point` (layer coordinates): the polygon or line it is on, or the nearest point."""
    search_rect = QgsRectangle(
        layer_point.x() - radius, layer_point.y() - radius,
        layer_point.x() + radius, layer_point.y() + radius,
    )
    request = QgsFeatureRequest().setFilterRect(search_rect)
    point_geometry = QgsGeometry.fromPointXY(layer_point)
    is_point_layer = layer.geometryType() == QgsWkbTypes.GeometryType.PointGeometry
    closest_feature = None
    closest_distance = float("inf")
    for feature in layer.getFeatures(request):
        geometry = feature.geometry()
        if geometry is None or geometry.isEmpty():
            continue
        if is_point_layer:
            try:
                distance = geometry.distance(point_geometry)
            except TypeError:
                continue
            if distance <= radius and distance < closest_distance:
                closest_feature = feature
                closest_distance = distance
            continue
        try:
            if geometry.contains(point_geometry) or geometry.intersects(point_geometry):
                return feature
        except TypeError:
            continue
    return closest_feature
