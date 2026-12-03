from typing import List, Optional, Sequence
from ...languages.translation_keys import TranslationKeys
from qgis.core import (
    QgsCoordinateTransform, QgsCsException, QgsFeature, QgsFeatureRequest, QgsMapLayer, QgsProject, QgsRectangle, QgsVariantUtils,
    QgsVectorLayer,
)
from qgis.utils import iface
from ...constants.module_names import Module
from ...engines.LayerCreationEngine import get_layer_engine
from ..settings_service import SettingsService
from ...languages.language_manager import LanguageManager
from ...utils.user_dialogs import UserDialogs
from ...Logs.switch_logger import SwitchLogger
from ...Logs.python_fail_logger import PythonFailLogger
from ...constants.cadastral_fields import Katastriyksus


class LayerLookupError(RuntimeError):
    """A strict feature lookup could not read the layer, so its result says nothing."""


class MapHelpers:

    @staticmethod
    def apply_scope_preview(layer, feature_ids, extent, *, select=False):
        """Apply precomputed scope results without scanning the layer again."""
        if not feature_ids or layer is None or not layer.isValid():
            return
        MapHelpers.ensure_layer_visible(layer, make_active=True)
        if select:
            layer.selectByIds(feature_ids)
        else:
            layer.removeSelection()
        MapHelpers.zoom_canvas_to_extent(layer, extent)

    @staticmethod
    def _sql_quote(value: object) -> str:
        """Best-effort SQL literal quoting for subset strings."""
        if value is None:
            return "NULL"
        if isinstance(value, bool):
            return "1" if value else "0"
        if isinstance(value, (int, float)):
            return str(value)
        text = str(value)
        text = text.replace("'", "''")
        return f"'{text}'"

    @staticmethod
    def _quote_field(field_name: str) -> str:
        """Quote a field name for provider SQL (OGR/SQLite/Postgres, etc)."""
        name = (field_name or "").strip().replace('"', '""')
        return f'"{name}"'

    @staticmethod
    def build_subset_in_clause(field_name: str, values: Sequence[object], *, chunk_size: int = 500) -> str:
        """Build a provider subset string like: "field" IN ('a','b',...) with chunking."""
        field = MapHelpers._quote_field(field_name)
        cleaned: List[object] = []
        seen = set()
        for v in values or []:
            if v is None:
                continue
            key = str(v)
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(v)

        if not cleaned:
            return ""

        chunk = max(1, int(chunk_size))
        parts: List[str] = []
        for i in range(0, len(cleaned), chunk):
            segment = cleaned[i : i + chunk]
            literals = ",".join(MapHelpers._sql_quote(v) for v in segment)
            parts.append(f"{field} IN ({literals})")
        return " OR ".join(parts)

    @staticmethod
    def find_layer_by_id(layer_id: Optional[str]) -> Optional[QgsMapLayer]:
        """Return the live layer for a given ID if it exists in the project."""
        if not layer_id:
            return None
        project = QgsProject.instance()
        if not project:
            return None
        try:
            return project.mapLayer(layer_id)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="maphelpers_find_layer_by_id_failed",
            )
            return None



    @staticmethod
    def get_layer_by_tag(tag):
        """Return first layer that has the given custom property tag."""
        # uing traceback to find where its trigered from max of three levels
        #import traceback
        #show who is calling this function for debugging
        #traceback.print_stack(limit=10)


        project = QgsProject.instance()
        if not project:
            return None
        for layer in project.mapLayers().values():
            if layer.customProperty(tag):
                return layer
        return None

    @staticmethod
    def cleanup_empty_import_layers(tag: str) -> int:
        """Remove empty memory layers tagged with the provided custom property.

        Returns the number of layers removed.
        """
        def is_empty_import(layer) -> bool:
            return (
                bool(layer) and layer.isValid() and bool(layer.customProperty(tag))
                and layer.providerType() == "memory" and not int(layer.featureCount() or 0)
            )

        removed = get_layer_engine().remove_layers(is_empty_import)
        for name in removed:
            SwitchLogger.log("import_layer_removed_empty", extra={"layer": name})
        return len(removed)

    @staticmethod
    def find_layer_by_name(layer_name: Optional[str], *, case_sensitive: bool = False) -> Optional[QgsMapLayer]:
        """Resolve the first layer that matches the provided name."""
        if not layer_name:
            return None
        project = QgsProject.instance()
        if not project:
            return None
        target = layer_name if case_sensitive else layer_name.lower()
        for layer in project.mapLayers().values():
            try:
                candidate = layer.name()
            except Exception as exc:
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.PROPERTY.value,
                    event="maphelpers_layer_name_failed",
                )
                continue
            if not candidate:
                continue
            compare_value = candidate if case_sensitive else candidate.lower()
            if compare_value == target:
                return layer
        return None

    @staticmethod
    def layers_by_identifier(identifier: Optional[str]) -> list[QgsMapLayer]:
        """The one lookup of a stored layer identifier: the layer with that id, else every layer of that name.

        Surrounding spaces and letter case do not matter; a blank identifier finds nothing.
        """
        cleaned = str(identifier or "").strip()
        if not cleaned:
            return []
        direct = MapHelpers.find_layer_by_id(cleaned)
        if direct is not None:
            return [direct]
        project = QgsProject.instance()
        if project is None:
            return []
        target = cleaned.lower()
        matches: list[QgsMapLayer] = []
        for layer in project.mapLayers().values():
            try:
                candidate = str(layer.name() or "").strip()
            except RuntimeError:  # layer deleted since the project list was read
                continue
            if candidate and candidate.lower() == target:
                matches.append(layer)
        return matches

    @staticmethod
    def resolve_unique_layer(identifier: Optional[str]) -> Optional[QgsMapLayer]:
        """The layer an identifier means, or None when there is none or the name fits several layers."""
        matches = MapHelpers.layers_by_identifier(identifier)
        if len(matches) > 1:
            PythonFailLogger.log(
                "layer_identifier_ambiguous",
                module=Module.PROPERTY.value,
                extra={"identifier": str(identifier), "count": len(matches)},
            )
            return None
        return matches[0] if matches else None

    @staticmethod
    def resolve_layer_id(identifier: Optional[str]) -> Optional[str]:
        """Map a stored identifier (legacy ID or layer name) to a live layer ID."""
        layer = MapHelpers.resolve_layer(identifier)
        return layer.id() if layer else None

    @staticmethod
    def resolve_layer(identifier: Optional[str]) -> Optional[QgsMapLayer]:
        """The layer a stored identifier means; the first one when a name fits several."""
        matches = MapHelpers.layers_by_identifier(identifier)
        return matches[0] if matches else None

    @staticmethod
    def layer_name_from_id(layer_id: Optional[str]) -> str:
        """Safely return the name for a given layer id."""
        layer = MapHelpers.find_layer_by_id(layer_id)
        return layer.name() if layer else ""

    @staticmethod
    def zoom_canvas_to_extent(layer: QgsVectorLayer, extent: Optional[QgsRectangle]) -> bool:
        """The one place that moves the map: show an extent given in the layer's CRS on the canvas.

        The extent is converted to the canvas CRS and padded by a fifth. A point has an empty extent; it is
        centred at the current scale, as QGIS itself does.
        """
        canvas = iface.mapCanvas() if iface is not None else None
        if canvas is None or extent is None or extent.isNull():
            return False
        try:
            transform = QgsCoordinateTransform(layer.crs(), canvas.mapSettings().destinationCrs(), QgsProject.instance())
            target = transform.transformBoundingBox(extent)
        except QgsCsException as exc:
            PythonFailLogger.log_exception(exc, module=Module.PROPERTY.value, event="maphelpers_zoom_transform_failed")
            return False
        if target.isEmpty():
            centre = target.center()
            target = QgsRectangle(canvas.extent())
            target.scale(1.0, centre)
        else:
            target.scale(1.2)
        canvas.setExtent(target)
        canvas.refresh()
        return True

    @staticmethod
    def _extent_of(geometries) -> Optional[QgsRectangle]:
        """The box around the given geometries; None when none of them has a shape."""
        extent: Optional[QgsRectangle] = None
        for geometry in geometries:
            if geometry is None or geometry.isEmpty():
                continue
            box = geometry.boundingBox()
            if extent is None:
                extent = QgsRectangle(box)
            else:
                extent.combineExtentWith(box)
        return extent

    @staticmethod
    def _zoom_to_features_in_layer(
        features: List[QgsFeature],
        layer: QgsVectorLayer,
        select: bool = True,
        clear_existing: bool = True,
    ) -> None:
        if not features:
            return
        # From the geometries, so the zoom works even when nothing is selected.
        extent = MapHelpers._extent_of(feature.geometry() for feature in features)
        if extent is None:
            return
        if clear_existing:
            layer.removeSelection()
        if select:
            layer.selectByIds([feature.id() for feature in features])
        MapHelpers.zoom_canvas_to_extent(layer, extent)

    @staticmethod
    def clear_layer_filter(layer: QgsVectorLayer) -> None:
        """Clear any filter applied to a layer."""
        if layer and layer.isValid():
            layer.setSubsetString("")

    @staticmethod
    def select_features_by_ids(layer: QgsVectorLayer, feature_ids: List[int], zoom: bool = False) -> None:
        """Select features by their IDs and optionally zoom to them."""
        if not (layer and layer.isValid() and feature_ids):
            return
        layer.selectByIds(feature_ids)
        if not zoom:
            return
        try:
            request = QgsFeatureRequest().setFilterFids([int(fid) for fid in feature_ids])
            extent = MapHelpers._extent_of(feature.geometry() for feature in layer.getFeatures(request))
        except Exception as exc:  # a provider read: the selection stays, the map just does not move
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="maphelpers_select_by_ids_extent_failed",
            )
            return
        MapHelpers.zoom_canvas_to_extent(layer, extent)

    @staticmethod
    def ensure_layer_visible(layer: QgsVectorLayer, make_active: bool = False) -> None:
        if not layer or not layer.isValid():
            return
        root = QgsProject.instance().layerTreeRoot()
        node = root.findLayer(layer.id()) if root else None
        if node:
            node.setItemVisibilityChecked(True)

        if make_active and iface is not None:
            iface.setActiveLayer(layer)

    @staticmethod
    def find_features_by_fields_and_values(
        layer: QgsVectorLayer,
        field_name: str,
        values: List[str],
        *,
        strict: bool = False,
    ) -> List[QgsFeature]:
        """Look up features by attribute value, pushing the filter to the provider.

        Geometry is kept (not NoGeometry) because callers such as
        `item_selector_tools.show_connected_properties_on_map` zoom to the returned
        features' geometry.

        By default a failed read is logged and gives [], like a miss. With
        ``strict=True`` it raises `LayerLookupError` instead, for callers that must
        not tell the user a feature is missing when the layer could not be read.
        """
        if not values:
            return []
        if not layer or not layer.isValid():
            if strict:
                raise LayerLookupError("layer is missing or invalid")
            return []
        try:
            fields = layer.fields()
            if fields.indexOf(field_name) == -1:
                PythonFailLogger.log(
                    "property_layer_field_missing",
                    module=Module.PROPERTY.value,
                    extra={
                        "field": field_name,
                        "layer_name": layer.name(),
                        "layer_id": layer.id(),
                    },
                )
                if strict:
                    raise LayerLookupError(f"layer has no field {field_name!r}")
                return []
        except LayerLookupError:
            raise
        except Exception as exc:
            if strict:
                raise LayerLookupError("layer fields could not be read") from exc
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_layer_field_check_error",
            )
            return []

        clause = MapHelpers.build_subset_in_clause(field_name, values)
        if not clause:
            return []

        matches: List[QgsFeature] = []
        try:
            request = QgsFeatureRequest()
            request.setFilterExpression(clause)
            for feature in layer.getFeatures(request):
                matches.append(feature)
        except Exception as exc:
            if strict:
                raise LayerLookupError("layer features could not be read") from exc
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_layer_feature_iter_error",
            )
            return []
        return matches

class FeatureActions:

    @staticmethod
    def copy_feature_to_layer(
        source_feature: QgsFeature,
        target_layer: QgsVectorLayer,
        *,
        attribute_overrides: Optional[dict[str, object]] = None,
    ):
        if not target_layer.isEditable():
            return False, LanguageManager().translate(TranslationKeys.LAYER_NOT_IN_EDIT_MODE)

        new_feat = QgsFeature(target_layer.fields())
        new_feat.setGeometry(source_feature.geometry())

        try:
            pk_indexes = list(target_layer.dataProvider().pkAttributeIndexes() or [])
        except (AttributeError, RuntimeError):  # no data provider, or the layer was deleted
            pk_indexes = []

        source_names = set(source_feature.fields().names())

        for fld in target_layer.fields():
            name = fld.name()

            if name in source_names:
                new_feat.setAttribute(name, source_feature.attribute(name))

        # Internal feature id: let provider assign
        new_feat.setId(-1)

        # A provider primary key (GeoPackage `fid`) must not be set by hand: it fails with UNIQUE constraint errors.
        # A `fid` that is no provider key (legacy layers) gets a free value, as some workflows use it as an identifier.
        fid_idx = target_layer.fields().indexOf(Katastriyksus.fid)
        if fid_idx >= 0 and fid_idx in pk_indexes:
            new_feat.setAttribute(fid_idx, None)
        elif fid_idx >= 0:
            new_feat.setAttribute(fid_idx, FeatureActions.next_free_fid_int_value(target_layer))

        search_idx = target_layer.fields().lookupField(Katastriyksus.search_field)
        if search_idx >= 0 and not new_feat.attribute(search_idx):
            from ..property.property_search_field_service import PropertySearchFieldService

            new_feat.setAttribute(
                search_idx,
                PropertySearchFieldService.build_search_value_from_feature(source_feature),
            )

        for field_name, value in (attribute_overrides or {}).items():
            field_idx = target_layer.fields().lookupField(field_name)
            if field_idx >= 0:
                new_feat.setAttribute(field_idx, value)

        ok = target_layer.addFeature(new_feat)

        if not ok:
            return False, LanguageManager().translate(TranslationKeys.LAYER_ADD_FEATURE_FAILED)

        return True, ""

    @staticmethod
    def next_free_fid_int_value(layer):
        used = set()
        for f in layer.getFeatures():
            v = f.attribute(Katastriyksus.fid)
            if not QgsVariantUtils.isNull(v):
                used.add(int(v))
        n = 1
        while n in used:
            n += 1
        return n

    @staticmethod
    def delete_features_by_field_values(layer: QgsVectorLayer, field_name: str, values: Sequence[object]):
        """Delete all matching features and commit.

        Returns: (ok_commit: bool, feature_ids: list[int], error: str)
        """

        if not layer or not layer.isValid() or not values:
            return False, [], ""

        matches = MapHelpers.find_features_by_fields_and_values(layer, field_name, list(values))

        feature_ids = [f.id() for f in (matches or [])]
        if not feature_ids:
            return True, [], ""

        if layer.isEditable():
            # commitChanges would save the user's own pending edits as well.
            return False, feature_ids, LanguageManager().translate(TranslationKeys.LAYER_ALREADY_EDITING).format(
                layer=layer.name())

        try:
            if not layer.startEditing():
                return False, feature_ids, LanguageManager().translate(TranslationKeys.PROPERTY_SEARCH_FIELD_EDIT_FAILED)

            ok_delete = bool(layer.deleteFeatures(feature_ids))
            ok_commit = bool(layer.commitChanges()) if ok_delete else False
            if not ok_commit:
                err = "; ".join(layer.commitErrors() or [])
                try:
                    layer.rollBack()
                except Exception as exc:
                    PythonFailLogger.log_exception(
                        exc,
                        module=Module.PROPERTY.value,
                        event="featureactions_rollback_failed",
                    )
                return False, feature_ids, err

            return True, feature_ids, ""
        except Exception as e:
            try:
                layer.rollBack()
            except Exception as exc:
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.PROPERTY.value,
                    event="featureactions_rollback_failed",
                )
            return False, feature_ids, str(e)


class ActiveLayersHelper:

    @staticmethod
    def resolve_main_property_layer(*, dialogs: Optional[UserDialogs]):
        layer_id = SettingsService().module_main_layer_name(Module.PROPERTY.value) or ""
        layer = MapHelpers.resolve_layer(layer_id)
        if not layer:
            if dialogs is not None:
                lang = LanguageManager()
                dialogs.show_warning(
                    lang.translate(TranslationKeys.ERROR),
                    lang.translate(TranslationKeys.PROPERTY_MAIN_LAYER_MISSING),
                )
            return None
        return layer
