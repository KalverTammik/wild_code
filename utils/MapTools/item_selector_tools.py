

from time import perf_counter

from ..settings_service import SettingsService
from ..qt_objects import is_usable_layer
from ...constants.cadastral_fields import Katastriyksus
from ...constants.layer_constants import IMPORT_PROPERTY_TAG

from ...constants.module_names import Module
from .MapHelpers import MapHelpers
from ...Logs.python_fail_logger import PythonFailLogger
#Provides tools to select elements from map or from tables and show on map


class PropertiesSelectors:
    @staticmethod
    def _resolve_property_layer(*, module=None, use_shp: bool = False):
        if use_shp:
            return MapHelpers.get_layer_by_tag(IMPORT_PROPERTY_TAG)

        settings = SettingsService()
        property_layer_name = settings.module_main_layer_name(Module.PROPERTY.value)
        layer = MapHelpers.resolve_layer(property_layer_name)
        return layer

    @staticmethod
    def show_connected_properties_on_map(values, module=None, use_shp: bool = False):
        """Select and zoom the cadastral features with these numbers; returns the layer, or None when nothing was shown."""
        layer = PropertiesSelectors._resolve_property_layer(module=module or Module.PROPERTY.value, use_shp=use_shp)

        if not layer:
            PythonFailLogger.log(
                "property_layer_missing",
                module=Module.PROPERTY.value,
                message="Layer not found in show_connected_properties_on_map",
                extra={"module": module or Module.PROPERTY.value},
            )
            return None

        if not is_usable_layer(layer):
            PythonFailLogger.log(
                "property_layer_invalid",
                module=Module.PROPERTY.value,
                message="Layer invalid in show_connected_properties_on_map",
            )
            return None

        features = MapHelpers.find_features_by_fields_and_values(layer, Katastriyksus.tunnus, values)
        if not features:
            PythonFailLogger.log(
                "property_feature_not_found",
                module=Module.PROPERTY.value,
                extra={
                    "layer_name": layer.name(),
                    "layer_id": layer.id(),
                    "cadastral": ",".join(str(v) for v in (values or [])),
                },
            )
            return None

        MapHelpers.ensure_layer_visible(layer, make_active=True)
        MapHelpers._zoom_to_features_in_layer(features, layer, select=True)
        return layer

    @staticmethod
    def show_features_on_map(features, module=None, use_shp: bool = False):
        """Select and zoom to the given property features (the caller reads them from its table)."""
        layer = PropertiesSelectors._resolve_property_layer(module=module or Module.PROPERTY.value, use_shp=use_shp)
        if not layer:
            return None

        started = perf_counter()
        feature_ids = []
        for feature in features or []:
            try:
                fid = int(feature.id())
            except (AttributeError, TypeError, ValueError):  # feature-like payload without a numeric id()
                continue
            if fid not in feature_ids:
                feature_ids.append(fid)
        if not feature_ids:
            return layer

        MapHelpers.ensure_layer_visible(layer, make_active=True)
        MapHelpers.select_features_by_ids(layer, feature_ids, zoom=True)
        PythonFailLogger.log(
            "property_map_sync_from_table",
            module=Module.PROPERTY.value,
            extra={"selected": len(feature_ids), "ms": int((perf_counter() - started) * 1000)},
        )
        return layer
