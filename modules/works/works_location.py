"""A work's location for the shared location editing: one point with the Works icon and the status colour.

The same for every work type, emergency works included. Used in Geospatial mode only: Kavitro is written and
Geospatial brings the location to its Works layer; the plugin does not write that layer.
"""
from __future__ import annotations

from ...python.api_actions import APIModuleActions
from ...utils.layers.geometry_edit_session import GeometryKind, GeometrySpec
from .works_layer_service import WorksLayerService


def works_location_style(payload: dict, item: dict) -> dict:
    status = item.get("status") if isinstance(item.get("status"), dict) else {}
    return WorksLayerService.styled_backend_geometry_payload(payload, color=status.get("color"))


def works_geometry_spec() -> GeometrySpec:
    return GeometrySpec(
        kind=GeometryKind.POINT,
        save=APIModuleActions.update_task_geometry,
        style=works_location_style,
    )
