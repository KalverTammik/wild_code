"""Changing the location of a Kavitro record on a temporary layer, for every module the same way.

Used in Geospatial mode, where Geospatial owns the map layers and fills them from Kavitro (webhook): the plugin
writes only Kavitro. Without Geospatial the modules keep their own tools that write their layers directly.

A module only says what its location is (GeometrySpec: point, line or area, how it is saved and styled). A
session puts the record's current Kavitro geometry on a memory layer in "Mailabl settings" → "Ajutised kihid",
the user changes it there with the QGIS tools, and `payload()` turns the result back into the Kavitro form.
The module's own map layer is never written: Kavitro is the source, layers follow it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable, Optional

from qgis.core import QgsFeature, QgsGeometry, QgsVectorLayer, QgsWkbTypes

from ...constants.settings_keys import SETUP_MODE_GEOSPATIAL

from ...engines.LayerCreationEngine import MailablGroupFolders, get_layer_engine
from ...Logs.python_fail_logger import PythonFailLogger
from ..geometry_payload import GeometryPayloadService
from ..MapTools.MapHelpers import MapHelpers
from ..settings_service import SettingsService
from .memory_layer_result_service import MemoryLayerResultService

GEOMETRY_EDIT_PROPERTY = "kavitro/geometry_edit"


def edits_through_kavitro() -> bool:
    """The one rule: in Geospatial mode a location is changed in Kavitro only, never on a map layer."""
    return SettingsService().geospatial_setup_mode() == SETUP_MODE_GEOSPATIAL


def refresh_module_layer(module_name: str) -> None:
    """Read the module's map layer again: Geospatial brings the saved location there from Kavitro."""
    layer = MapHelpers.resolve_unique_layer(SettingsService().effective_main_layer_name(module_name))
    if isinstance(layer, QgsVectorLayer) and layer.isValid():
        layer.dataProvider().reloadData()
        layer.triggerRepaint()


class GeometryKind:
    POINT = "point"
    LINE = "line"
    POLYGON = "polygon"

    MEMORY_TYPES = {POINT: "Point", LINE: "MultiLineString", POLYGON: "MultiPolygon"}
    FROM_QGIS = {
        QgsWkbTypes.GeometryType.PointGeometry: POINT,
        QgsWkbTypes.GeometryType.LineGeometry: LINE,
        QgsWkbTypes.GeometryType.PolygonGeometry: POLYGON,
    }


@dataclass(frozen=True)
class GeometrySpec:
    """What a module's location is: the module's signal to the shared session."""

    kind: str
    # (item id, Kavitro geometry payload) -> saved?
    save: Callable[[str, dict], bool]
    # (payload, item data) -> payload with the module's map style; None keeps the style the record had
    style: Optional[Callable[[dict, dict], dict]] = None


class GeometrySpecs:
    """Modules register their GeometrySpec here (ui/modules_registry.py); shared widgets ask for it."""

    _specs: dict[str, GeometrySpec] = {}

    @classmethod
    def register(cls, module_name: str, spec: GeometrySpec) -> None:
        cls._specs[str(module_name).strip().lower()] = spec

    @classmethod
    def get(cls, module_name: Optional[str]) -> Optional[GeometrySpec]:
        return cls._specs.get(str(module_name or "").strip().lower())


class GeometryEditError(Exception):
    """Why the edited location cannot be sent; the text is a translation key."""


class GeometryEditSession:
    """One record's location on one temporary layer."""

    STYLE_KEYS = ("color", "iconColor", "icon")

    def __init__(self, *, module_name: str, item: dict, spec: GeometrySpec, layer_name: str) -> None:
        self.module_name = module_name
        self.item = dict(item or {})
        self.item_id = str(self.item.get("id") or "").strip()
        self.spec = spec
        self.layer_name = layer_name
        self.original = self.current_payload()
        geometry = GeometryPayloadService.to_qgs_geometry(
            self.original, module=module_name, error_event="geometry_edit_read_failed")
        # A record that already has another kind of location keeps it: the layer follows what is there.
        self.kind = GeometryKind.FROM_QGIS.get(geometry.type(), spec.kind) if geometry is not None else spec.kind
        self.layer = self._make_layer(geometry)

    def current_payload(self) -> Optional[dict]:
        payload = self.item.get("geometry")
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except ValueError:  # malformed text: the record is treated as having no location
                return None
        return payload if isinstance(payload, dict) and payload.get("type") else None

    @property
    def has_shape(self) -> bool:
        return self.layer is not None and self.layer.featureCount() > 0

    def _make_layer(self, geometry: Optional[QgsGeometry]) -> Optional[QgsVectorLayer]:
        uri = f"{GeometryKind.MEMORY_TYPES[self.kind]}?crs={GeometryPayloadService.KAVITRO_CRS}"
        layer = QgsVectorLayer(uri, self.layer_name, "memory")
        if geometry is not None:
            feature = QgsFeature(layer.fields())
            shape = QgsGeometry(geometry)
            if self.kind != GeometryKind.POINT:
                shape.convertToMultiType()
            feature.setGeometry(shape)
            layer.dataProvider().addFeatures([feature])
        return MemoryLayerResultService.prepare_result_layer(
            layer,
            layer_name=self.layer_name,
            group_name=MailablGroupFolders.SANDBOXING,
            custom_properties={GEOMETRY_EDIT_PROPERTY: f"{self.module_name}:{self.item_id}"},
            make_visible=True,
            make_active=True,
        )

    def edited_geometry(self) -> QgsGeometry:
        """The shape on the layer now, unsaved edits included; raises GeometryEditError when there is none."""
        geometries = [
            feature.geometry() for feature in self.layer.getFeatures()
            if feature.hasGeometry() and not feature.geometry().isEmpty()
        ]
        if not geometries:
            raise GeometryEditError("GEOMETRY_EDIT_EMPTY")
        if self.kind == GeometryKind.POINT:
            if len(geometries) > 1:
                raise GeometryEditError("GEOMETRY_EDIT_ONE_POINT")
            return geometries[0]
        if self.kind == GeometryKind.POLYGON:
            return QgsGeometry.unaryUnion(geometries)
        return QgsGeometry.collectGeometry(geometries)

    def payload(self) -> dict:
        """The Kavitro form of the edited shape, styled as the module wants or as the record was."""
        payload = GeometryPayloadService.from_qgs_geometry(
            self.edited_geometry(),
            source_crs=self.layer.crs(),
            module=self.module_name,
            error_event="geometry_edit_payload_failed",
        )
        if payload is None:
            raise GeometryEditError("GEOMETRY_EDIT_PAYLOAD_FAILED")
        if self.spec.style is not None:
            return self.spec.style(payload, self.item)
        kept = {key: self.original[key] for key in self.STYLE_KEYS if self.original and key in self.original}
        return {**payload, **kept}

    def close(self) -> None:
        """Drop the temporary layer and whatever was edited on it."""
        layer, self.layer = self.layer, None
        if layer is None:
            return
        try:
            layer_id = layer.id()
            if layer.isEditable():
                layer.rollBack()
        except RuntimeError as exc:  # the user removed the layer already
            PythonFailLogger.log_exception(exc, module=self.module_name, event="geometry_edit_layer_gone")
            return
        get_layer_engine().remove_layers(lambda candidate: candidate.id() == layer_id)
