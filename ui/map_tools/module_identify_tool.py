from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import Qt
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
from qgis.utils import iface

from ...utils.settings_service import SettingsService
from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...Logs.python_fail_logger import PythonFailLogger
from ...module_manager import ModuleManager
from ..window_state.dialog_helpers import DialogHelpers
from ..messages_helper import ModernMessageDialog
from ..module_switch_helper import ModuleSwitchHelper
from ...constants.module_names import Module
from ...utils.MapTools.canvas_click_tool import SingleClickMapTool
from ...utils.MapTools.MapHelpers import MapHelpers
from ...utils.MapTools.module_item_focus_service import ModuleItemFocusService


class ModuleIdentifyToolController:
    """Identify a feature from the active module layer and open it in Kavitro."""

    _active_instance: Optional["ModuleIdentifyToolController"] = None

    SUPPORTED_MODULES = {
        Module.PROPERTY.value,
        Module.PROJECT.value,
        Module.WORKS.value,
        Module.ASBUILT.value,
        Module.EASEMENT.value,
    }

    def __init__(self, *, parent_window=None) -> None:
        self._parent_window = self._safe_parent_window(parent_window)
        self._lang = LanguageManager()
        self._module_key = ""
        self._layer: Optional[QgsVectorLayer] = None
        self._tool: Optional[SingleClickMapTool] = None

    @classmethod
    def start_for_active_module(cls, *, parent_window=None) -> bool:
        if cls._active_instance is not None:
            cls._active_instance.cancel(bring_front=False)

        controller = cls(parent_window=parent_window)
        if controller.start():
            cls._active_instance = controller
            return True
        return False

    @classmethod
    def owns_tool(cls, tool) -> bool:
        """Whether this map tool is the identify tool that is running."""
        return tool is not None and cls._active_instance is not None and cls._active_instance._tool is tool

    @classmethod
    def cancel_active(cls) -> None:
        if cls._active_instance is not None:
            cls._active_instance.cancel(bring_front=False)

    def start(self) -> bool:
        module_key = self._active_module_key()
        if module_key not in self.SUPPORTED_MODULES:
            self._show_warning(
                self._lang.translate(TranslationKeys.MAP_IDENTIFY_UNSUPPORTED_MODULE).format(
                    module=self._lang.translate_module_name(module_key or "-")
                )
            )
            return False

        layer = self._resolve_module_layer(module_key)
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            self._show_warning(
                self._lang.translate(TranslationKeys.MAP_IDENTIFY_LAYER_MISSING).format(
                    module=self._lang.translate_module_name(module_key)
                )
            )
            return False

        canvas = iface.mapCanvas() if iface is not None else None
        if canvas is None:
            self._show_warning(self._lang.translate(TranslationKeys.MAP_IDENTIFY_LAYER_MISSING).format(module=module_key))
            return False

        self._module_key = module_key
        self._layer = layer

        try:
            MapHelpers.ensure_layer_visible(layer, make_active=True)
            layer.removeSelection()
        except Exception as exc:
            PythonFailLogger.log_exception(exc, module=module_key, event="module_identify_prepare_layer_failed")

        DialogHelpers.enter_map_selection_mode(iface_obj=iface, parent_window=self._parent_window)

        self._tool = SingleClickMapTool(
            canvas,
            on_selected=self.handle_map_click,
            on_cancel=self.cancel,
            cursor=Qt.CursorShape.WhatsThisCursor,
        )
        canvas.setMapTool(self._tool)
        return True

    def handle_map_click(self, point: QgsPointXY) -> None:
        layer = self._layer
        module_key = self._module_key
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid() or not module_key:
            self.cancel()
            return

        feature = self._feature_at_point(layer, point)
        if feature is None:
            self._show_warning(self._lang.translate(TranslationKeys.MAP_IDENTIFY_FEATURE_MISSING))
            return

        identity_field = self._identity_field(layer, module_key)
        if not identity_field:
            self._show_warning(
                self._lang.translate(TranslationKeys.MAP_IDENTIFY_ID_FIELD_MISSING).format(layer=layer.name())
            )
            return

        item_id = str(feature.attribute(identity_field) or "").strip()
        if not item_id:
            self._show_warning(
                self._lang.translate(TranslationKeys.MAP_IDENTIFY_ID_FIELD_MISSING).format(layer=layer.name())
            )
            return

        try:
            MapHelpers.select_features_by_ids(layer, [int(feature.id())], zoom=False)
        except Exception as exc:  # canvas click callback: nothing may escape; opening the item goes on
            PythonFailLogger.log_exception(
                exc,
                module=module_key,
                event="module_identify_select_feature_failed",
                extra={"item_id": item_id},
            )

        self._open_item(module_key, item_id, self._feature_title(feature, identity_field))
        self.cancel(bring_front=True)

    def cancel(self, *, bring_front: bool = True) -> None:
        canvas = iface.mapCanvas() if iface is not None else None
        if canvas is not None and self._tool is not None:
            try:
                if canvas.mapTool() is self._tool:
                    canvas.unsetMapTool(self._tool)
            except Exception as exc:
                PythonFailLogger.log_exception(exc, module=self._module_key or "map", event="module_identify_unset_failed")
        try:
            if iface is not None:
                iface.actionPan().trigger()
        except (AttributeError, RuntimeError):  # no pan action, or it was deleted
            pass
        DialogHelpers.exit_map_selection_mode(
            iface_obj=iface,
            parent_window=self._parent_window,
            bring_front=bring_front,
        )
        self._tool = None
        self._layer = None
        self._module_key = ""
        if ModuleIdentifyToolController._active_instance is self:
            ModuleIdentifyToolController._active_instance = None

    @staticmethod
    def _active_module_key() -> str:
        try:
            return str(ModuleManager().getActiveModuleName() or "").strip().lower()
        except Exception as exc:  # ModuleManager is project code
            PythonFailLogger.log_exception(exc, module="map", event="module_identify_active_module_failed")
            return ""

    @staticmethod
    def _plugin_dialog_instance():
        from ...dialog import PluginDialog

        return PluginDialog.get_instance()

    @staticmethod
    def _safe_parent_window(parent_window):
        try:
            qgis_main = iface.mainWindow() if iface is not None else None
        except (AttributeError, RuntimeError):  # no QGIS main window, or it was deleted
            qgis_main = None

        if parent_window is not None and parent_window is not qgis_main:
            return parent_window

        try:
            dialog = ModuleIdentifyToolController._plugin_dialog_instance()
            if dialog is not qgis_main:
                return dialog
        except Exception as exc:  # imports the plugin dialog module: project code
            PythonFailLogger.log_exception(exc, module="map", event="module_identify_parent_window_failed")

        return None

    @staticmethod
    def _resolve_module_layer(module_key: str) -> Optional[QgsVectorLayer]:
        identifier = SettingsService().effective_main_layer_name(module_key)
        layer = MapHelpers.resolve_unique_layer(identifier)
        return layer if isinstance(layer, QgsVectorLayer) and layer.isValid() else None

    @classmethod
    def _identity_field_candidates(cls, module_key: str) -> tuple[str, ...]:
        normalized = str(module_key or "").strip().lower()
        if normalized == Module.PROPERTY.value:
            # The property layer identifies by cadastral/internal id, not the
            # ext_*_id fields ModuleItemFocusService uses for other modules.
            base = ["id", "ext_property_id", "property_id", "ext_id", "external_id", "tunnus"]
        else:
            base = list(ModuleItemFocusService.layer_id_field_candidates(normalized))
        deduped: list[str] = []
        seen: set[str] = set()
        for candidate in base:
            key = str(candidate or "").strip().lower()
            if key and key not in seen:
                seen.add(key)
                deduped.append(str(candidate))
        return tuple(deduped)

    @classmethod
    def _identity_field(cls, layer: QgsVectorLayer, module_key: str) -> Optional[str]:
        try:
            field_map = {field.name().lower(): field.name() for field in layer.fields()}
        except Exception as exc:
            PythonFailLogger.log_exception(exc, module=module_key, event="module_identify_field_map_failed")
            return None
        for candidate in cls._identity_field_candidates(module_key):
            actual = field_map.get(str(candidate).lower())
            if actual:
                return actual
        return None

    @staticmethod
    def _point_in_layer_crs(point: QgsPointXY, layer: QgsVectorLayer) -> QgsPointXY:
        try:
            canvas = iface.mapCanvas() if iface is not None else None
            if canvas is None:
                return point
            source_crs = canvas.mapSettings().destinationCrs()
            target_crs = layer.crs()
            if source_crs == target_crs:
                return point
            transformer = QgsCoordinateTransform(source_crs, target_crs, QgsProject.instance())
            return transformer.transform(point)
        except Exception as exc:
            # The click is then searched for in the wrong CRS, so a miss or a wrong feature has a trace.
            PythonFailLogger.log_exception(exc, module="map", event="module_identify_point_transform_failed")
            return point

    def _feature_at_point(self, layer: QgsVectorLayer, point: QgsPointXY) -> Optional[QgsFeature]:
        canvas = iface.mapCanvas() if iface is not None else None
        if canvas is None:
            return None

        try:
            search_radius = max(canvas.mapUnitsPerPixel() * 5.0, 1.0)
        except (RuntimeError, TypeError):  # canvas deleted, or no usable scale
            search_radius = 2.0

        layer_point = self._point_in_layer_crs(point, layer)
        search_rect = QgsRectangle(
            layer_point.x() - search_radius,
            layer_point.y() - search_radius,
            layer_point.x() + search_radius,
            layer_point.y() + search_radius,
        )

        try:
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
                    if distance <= search_radius and distance < closest_distance:
                        closest_feature = feature
                        closest_distance = distance
                    continue

                try:
                    if geometry.contains(point_geometry) or geometry.intersects(point_geometry):
                        return feature
                except TypeError:
                    continue
            return closest_feature
        except Exception as exc:
            PythonFailLogger.log_exception(exc, module=self._module_key or "map", event="module_identify_feature_at_point_failed")
            return None

    @staticmethod
    def _feature_title(feature: QgsFeature, identity_field: str) -> str:
        for candidate in ("number", "title", "name", "Objekt", "objekt", identity_field):
            try:
                value = feature.attribute(candidate)
            except KeyError:  # the layer has no such field
                continue
            text = str(value or "").strip()
            if text:
                return text
        return ""

    def _open_item(self, module_key: str, item_id: str, title: str) -> None:
        try:
            dialog = self._plugin_dialog_instance()
            ModuleSwitchHelper.switch_module(module_key, dialog=dialog)
            module = ModuleManager().getActiveModuleInstance(module_key)
            if module is None:
                self._show_warning(self._lang.translate(TranslationKeys.MAP_IDENTIFY_OPEN_FAILED))
                return
            module.open_item_from_search(module_key, item_id, title or item_id)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=module_key,
                event="module_identify_open_item_failed",
                extra={"item_id": item_id},
            )
            self._show_warning(self._lang.translate(TranslationKeys.MAP_IDENTIFY_OPEN_FAILED))

    def _show_warning(self, message: str) -> None:
        ModernMessageDialog.show_warning(
            self._lang.translate(TranslationKeys.ERROR),
            message,
            parent=self._parent_window,
        )
