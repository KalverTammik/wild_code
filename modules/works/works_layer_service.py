"""Works layer services.
Note:
Strict required-field validation for the Works layer field set should be enabled next.
This is planned for the Geospatial partnership workflow so the Geospatial-partnered
GIS application can be activated with automated schema validation.
"""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import html
import json
import re
from typing import Callable, Optional

from qgis.PyQt.QtCore import QMetaType
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsFeature,
    QgsFeatureRequest,
    QgsField,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
    QgsVectorLayerFeatureSource,
    QgsWkbTypes,
)
from qgis.utils import iface

from ...constants.cadastral_fields import Katastriyksus
from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...utils.MapTools.MapHelpers import ActiveLayersHelper, MapHelpers
from ...utils.layers.module_layer_service_base import FieldValueProblem, LayerEditTexts, ModuleLayerServiceBase
from ...utils.geometry_payload import GeometryPayloadService
from ...constants.module_names import Module
from ...utils.user_dialogs import UserDialogs
from ...Logs.python_fail_logger import PythonFailLogger


class WorksLayerService(ModuleLayerServiceBase):
    MODULE = Module.WORKS
    LAYER_MISSING_KEY = TranslationKeys.WORKS_LAYER_MISSING
    LAYER_AMBIGUOUS_KEY = TranslationKeys.WORKS_MAIN_LAYER_AMBIGUOUS
    REQUIRED_GEOMETRY = QgsWkbTypes.GeometryType.PointGeometry
    LAYER_INVALID_GEOMETRY_KEY = TranslationKeys.WORKS_LAYER_INVALID_GEOMETRY

    EXT_SYSTEM_NAME = "Kavitro"

    BACKEND_GEOMETRY_ICON = "fa6-solid:person-digging"
    BACKEND_GEOMETRY_DEFAULT_COLOR = "#D2042D"
    BACKEND_GEOMETRY_BACKGROUND_COLOR = "transparent"

    FIELD_EXT_JOB_ID = "ext_job_id"
    FIELD_EXT_SYSTEM = "ext_system"
    FIELD_EXT_JOB_NAME = "ext_job_name"
    FIELD_EXT_JOB_TYPE = "ext_job_type"
    FIELD_EXT_JOB_STATE = "ext_job_state"
    FIELD_ACTIVE = "active"
    FIELD_DETAILED = "detailed"
    FIELD_BEGIN_DATE = "begin_date"
    FIELD_END_DATE = "end_date"
    FIELD_ADDED_BY = "added_by"
    FIELD_ADDED_DATE = "added_date"
    FIELD_UPDATED_BY = "updated_by"
    FIELD_UPDATE_DATE = "update_date"

    REQUIRED_FIELDS_TEXTS = LayerEditTexts(
        start_failed=TranslationKeys.LAYER_EDIT_FIELDS_START_FAILED,
        change_failed=TranslationKeys.LAYER_EDIT_FIELDS_ADD_FAILED,
        commit_failed=TranslationKeys.LAYER_EDIT_FIELDS_COMMIT_FAILED,
        failed_event="works_layer_prepare_required_fields_failed",
        rollback_event="works_layer_prepare_required_fields_rollback_failed",
    )

    @classmethod
    def CUSTOM_FIELDS(cls) -> tuple[tuple[str, object], ...]:
        integer_type = QMetaType.Type.LongLong
        return (
            (cls.FIELD_EXT_JOB_ID, integer_type),
            (cls.FIELD_EXT_JOB_NAME, QMetaType.Type.QString),
            (cls.FIELD_EXT_JOB_TYPE, integer_type),
            (cls.FIELD_EXT_JOB_STATE, integer_type),
            (cls.FIELD_DETAILED, QMetaType.Type.QString),
            (cls.FIELD_ACTIVE, QMetaType.Type.Bool),
            (cls.FIELD_BEGIN_DATE, QMetaType.Type.QDateTime),
            (cls.FIELD_END_DATE, QMetaType.Type.QDateTime),
            (cls.FIELD_ADDED_BY, QMetaType.Type.QString),
            (cls.FIELD_ADDED_DATE, QMetaType.Type.QDateTime),
            (cls.FIELD_UPDATED_BY, QMetaType.Type.QString),
            (cls.FIELD_UPDATE_DATE, QMetaType.Type.QDateTime),
        )

    @staticmethod
    def build_canonical_feature_values(
        *,
        title: str,
        type_id: object = None,
        status_id: object = None,
        active: Optional[bool] = None,
        detailed: object = None,
        begin_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        added_by: Optional[str] = None,
        added_date: Optional[datetime] = None,
        updated_by: Optional[str] = None,
        update_date: Optional[datetime] = None,
    ) -> dict[str, object]:
        created_at = added_date or datetime.now()
        updated_at = update_date or created_at
        creator_name = str(added_by or WorksLayerService.current_username() or "").strip()
        updater_name = str(updated_by or creator_name).strip()
        return {
            WorksLayerService.FIELD_EXT_SYSTEM: WorksLayerService.EXT_SYSTEM_NAME,
            WorksLayerService.FIELD_EXT_JOB_NAME: str(title or "").strip(),
            WorksLayerService.FIELD_EXT_JOB_TYPE: WorksLayerService.coerce_optional_int(type_id),
            WorksLayerService.FIELD_EXT_JOB_STATE: WorksLayerService.coerce_optional_int(status_id),
            WorksLayerService.FIELD_BEGIN_DATE: begin_date,
            WorksLayerService.FIELD_END_DATE: end_date,
            WorksLayerService.FIELD_ADDED_BY: creator_name,
            WorksLayerService.FIELD_ADDED_DATE: created_at,
            WorksLayerService.FIELD_UPDATED_BY: updater_name,
            WorksLayerService.FIELD_UPDATE_DATE: updated_at,
            WorksLayerService.FIELD_ACTIVE: active,
            WorksLayerService.FIELD_DETAILED: detailed,
        }

    @classmethod
    def _main_layer_is_ready(cls, layer: QgsVectorLayer, *, lang, dialogs: Optional[UserDialogs]) -> bool:
        if cls.resolve_task_id_field_name(layer) is None:
            if dialogs is not None:
                dialogs.show_warning(
                    lang.translate(TranslationKeys.ERROR),
                    lang.translate(TranslationKeys.WORKS_LAYER_ID_FIELD_MISSING),
                )
            return False

        ok, message = cls._prepare_required_fields(layer)
        if not ok:
            if dialogs is not None:
                dialogs.show_warning(
                    lang.translate(TranslationKeys.ERROR),
                    str(message or lang.translate(TranslationKeys.WORKS_LAYER_SCHEMA_MISMATCH)),
                )
            return False

        return True

    @classmethod
    def _prepare_required_fields(cls, layer: Optional[QgsVectorLayer]) -> tuple[bool, str]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False, cls._layer_text(TranslationKeys.LAYER_EDIT_INVALID_LAYER)

        existing = cls._field_map(layer)
        missing_fields = [QgsField(name, field_type) for name, field_type in cls.CUSTOM_FIELDS() if name.lower() not in existing]
        incompatible_fields = cls._incompatible_required_fields(layer)

        if incompatible_fields:
            lang = LanguageManager()
            message = lang.translate(TranslationKeys.WORKS_LAYER_SCHEMA_MISMATCH_DETAIL) + "\n\n"
            message += "\n".join(f"- {entry}" for entry in incompatible_fields)
            message += "\n\n" + lang.translate(TranslationKeys.WORKS_LAYER_SCHEMA_RESELECT)
            return False, message

        return cls._add_missing_fields(layer, missing_fields, texts=cls.REQUIRED_FIELDS_TEXTS)

    @classmethod
    def _incompatible_required_fields(cls, layer: Optional[QgsVectorLayer]) -> list[str]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return []

        field_map = cls._field_map(layer)
        mismatches: list[str] = []
        for name, expected_type in cls.CUSTOM_FIELDS():
            actual_name = field_map.get(name.lower())
            if not actual_name:
                continue
            field_index = layer.fields().indexFromName(actual_name)
            if field_index < 0:
                continue
            field = layer.fields()[field_index]
            if cls._field_type_matches(field.type(), expected_type):
                continue
            mismatches.append(
                f"Field '{actual_name}' has type {cls._variant_type_label(field.type())}, expected {cls._variant_type_label(expected_type)}"
            )
        return mismatches

    @staticmethod
    def _field_type_matches(actual_type, expected_type) -> bool:
        integer_types = {
            QMetaType.Type.Int,
            QMetaType.Type.LongLong,
            QMetaType.Type.UInt,
            QMetaType.Type.ULongLong,
        }
        if expected_type in integer_types:
            # Accept string fields for integer-backed properties in legacy or generic layers.
            return actual_type in integer_types or actual_type == QMetaType.Type.QString
        return actual_type == expected_type

    @staticmethod
    def _variant_type_label(field_type) -> str:
        integer_types = {
            QMetaType.Type.Int,
            QMetaType.Type.LongLong,
            QMetaType.Type.UInt,
            QMetaType.Type.ULongLong,
        }
        if field_type in integer_types:
            return "Integer"
        if field_type == QMetaType.Type.QString:
            return "Text"
        if field_type == QMetaType.Type.Bool:
            return "Boolean"
        if field_type == QMetaType.Type.QDateTime:
            return "DateTime"
        if field_type == QMetaType.Type.QDate:
            return "Date"
        return str(field_type)

    @staticmethod
    def resolve_task_id_field_name(layer: Optional[QgsVectorLayer]) -> Optional[str]:
        return WorksLayerService._field_map(layer).get(WorksLayerService.FIELD_EXT_JOB_ID.lower())

    @staticmethod
    def created_date_from_task(task: Optional[dict]) -> Optional[datetime]:
        if not isinstance(task, dict):
            return None
        return WorksLayerService.parse_backend_datetime(task.get("createdAt"))

    @staticmethod
    def updated_date_from_task(task: Optional[dict]) -> Optional[datetime]:
        if not isinstance(task, dict):
            return None
        return WorksLayerService.parse_backend_datetime(task.get("updatedAt"))

    @staticmethod
    def status_id_from_task(task: Optional[dict]) -> Optional[int]:
        if not isinstance(task, dict):
            return None
        status_payload = task.get("status") or {}
        if not isinstance(status_payload, dict):
            return None
        return WorksLayerService.coerce_optional_int(status_payload.get("id"))

    @staticmethod
    def normalize_backend_color(value: object, *, fallback: str = "") -> str:
        text = str(value or "").strip()
        if not text:
            text = str(fallback or "").strip()
        if not text:
            text = WorksLayerService.BACKEND_GEOMETRY_DEFAULT_COLOR

        if not text.startswith("#"):
            text = f"#{text}"
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", text):
            return text.upper()
        return WorksLayerService.BACKEND_GEOMETRY_DEFAULT_COLOR

    @staticmethod
    def status_color_from_task(task: Optional[dict], *, fallback: str = "") -> str:
        if not isinstance(task, dict):
            return WorksLayerService.normalize_backend_color(fallback)
        status_payload = task.get("status") or {}
        if not isinstance(status_payload, dict):
            return WorksLayerService.normalize_backend_color(fallback)
        return WorksLayerService.normalize_backend_color(
            status_payload.get("color"),
            fallback=fallback,
        )

    @staticmethod
    def type_id_from_task(task: Optional[dict]) -> Optional[int]:
        if not isinstance(task, dict):
            return None
        type_payload = task.get("type") or {}
        if not isinstance(type_payload, dict):
            return None
        return WorksLayerService.coerce_optional_int(type_payload.get("id"))

    @staticmethod
    def status_type_from_task(task: Optional[dict]) -> str:
        if not isinstance(task, dict):
            return ""
        status_payload = task.get("status") or {}
        if not isinstance(status_payload, dict):
            return ""
        return str(status_payload.get("type") or "").strip().upper()

    @staticmethod
    def active_from_task(task: Optional[dict]) -> Optional[bool]:
        status_type = WorksLayerService.status_type_from_task(task)
        if not status_type:
            return None
        if status_type == "CLOSED":
            return False
        if status_type == "OPEN":
            return True
        return True

    @staticmethod
    def detailed_from_task(task: Optional[dict]):
        if not isinstance(task, dict):
            return None
        status_payload = task.get("status") or {}
        if not isinstance(status_payload, dict):
            status_payload = {}
        return {
            "status": {
                "id": status_payload.get("id"),
                "name": status_payload.get("name"),
                "type": status_payload.get("type"),
            },
            "updatedAt": task.get("updatedAt"),
        }

    @staticmethod
    def begin_date_from_task(task: Optional[dict]) -> Optional[datetime]:
        if not isinstance(task, dict):
            return None
        return (
            WorksLayerService.parse_backend_datetime(task.get("startAt"))
            or WorksLayerService.created_date_from_task(task)
        )

    @staticmethod
    def end_date_from_task(task: Optional[dict]) -> Optional[datetime]:
        if not isinstance(task, dict):
            return None

        status_type = WorksLayerService.status_type_from_task(task)
        if status_type != "CLOSED":
            return None

        return (
            WorksLayerService.parse_backend_datetime(task.get("updatedAt"))
            or WorksLayerService.parse_backend_datetime(task.get("dueAt"))
        )

    @staticmethod
    def find_property_feature_at_point(point: QgsPointXY, *, radius_multiplier: float = 3.0):
        property_layer = ActiveLayersHelper.resolve_main_property_layer(dialogs=None)
        if not isinstance(property_layer, QgsVectorLayer) or not property_layer.isValid():
            return None

        canvas = iface.mapCanvas() if iface is not None else None
        if canvas is None:
            return None

        try:
            search_radius = canvas.mapUnitsPerPixel() * float(radius_multiplier)
        except (RuntimeError, TypeError, ValueError, OverflowError):  # canvas deleted, or the radius is not a number
            search_radius = 0.0

        if search_radius <= 0:
            search_radius = 2.0

        layer_point = WorksLayerService._point_in_layer_crs(point, property_layer)

        search_rect = QgsRectangle(
            layer_point.x() - search_radius,
            layer_point.y() - search_radius,
            layer_point.x() + search_radius,
            layer_point.y() + search_radius,
        )
        request = QgsFeatureRequest().setFilterRect(search_rect)

        try:
            return next(property_layer.getFeatures(request), None)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_property_lookup_failed",
            )
            return None

    @staticmethod
    def property_cadastral_number(feature) -> str:
        if feature is None:
            return ""
        try:
            value = feature.attribute(Katastriyksus.tunnus)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_property_tunnus_failed",
            )
            return ""
        return str(value or "").strip()

    @staticmethod
    def property_address(feature) -> str:
        if feature is None:
            return ""
        try:
            value = feature.attribute(Katastriyksus.l_aadress)
        except KeyError:  # the layer has no such field
            return ""
        return str(value or "").strip()

    @staticmethod
    def property_display_text(feature) -> str:
        lang = LanguageManager()
        if feature is None:
            return lang.translate(TranslationKeys.WORKS_CREATE_PROPERTY_NONE)

        parts: list[str] = []
        cadastral = WorksLayerService.property_cadastral_number(feature)
        if cadastral:
            parts.append(cadastral)

        for field_name in (
            Katastriyksus.l_aadress,
            Katastriyksus.ay_nimi,
            Katastriyksus.ov_nimi,
            Katastriyksus.mk_nimi,
        ):
            try:
                value = feature.attribute(field_name)
            except KeyError:
                value = None
            text = str(value or "").strip()
            if text:
                parts.append(text)

        return " · ".join(parts) if parts else lang.translate(TranslationKeys.WORKS_CREATE_PROPERTY_NONE)

    @staticmethod
    def find_feature_by_task_id(layer: Optional[QgsVectorLayer], task_id: str):
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return None

        task_id_text = str(task_id or "").strip()
        if not task_id_text:
            return None

        return WorksLayerService._find_first_feature(
            layer,
            ((WorksLayerService.resolve_task_id_field_name(layer), task_id_text),),
            log_extra={"task_id": task_id_text},
        )

    @staticmethod
    def focus_feature_by_task_id(layer: Optional[QgsVectorLayer], task_id: str) -> bool:
        feature = WorksLayerService.find_feature_by_task_id(layer, task_id)
        if feature is None:
            return False

        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False

        try:
            MapHelpers.ensure_layer_visible(layer, make_active=True)
            MapHelpers.select_features_by_ids(layer, [int(feature.id())], zoom=True)
            return True
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_layer_focus_feature_failed",
                extra={"task_id": str(task_id or "").strip()},
            )
            return False

    @staticmethod
    def feature_by_id(layer: Optional[QgsVectorLayer], feature_id: object):
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return None

        try:
            fid = int(feature_id)
        except (TypeError, ValueError, OverflowError):  # int(inf) raises OverflowError
            return None

        try:
            request = QgsFeatureRequest().setFilterFids([fid])
            return next(layer.getFeatures(request), None)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_layer_feature_by_id_failed",
                extra={"feature_id": str(feature_id or "")},
            )
            return None

    @staticmethod
    def focus_feature_by_id(layer: Optional[QgsVectorLayer], feature_id: object) -> bool:
        feature = WorksLayerService.feature_by_id(layer, feature_id)
        if feature is None:
            return False

        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False

        try:
            MapHelpers.ensure_layer_visible(layer, make_active=True)
            MapHelpers.select_features_by_ids(layer, [int(feature.id())], zoom=True)
            return True
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_layer_focus_feature_by_id_failed",
                extra={"feature_id": str(feature_id or "")},
            )
            return False

    @classmethod
    def pending_gis_work_features(cls, layer: Optional[QgsVectorLayer]) -> list[dict[str, object]]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return []

        pending: list[dict[str, object]] = []
        try:
            for feature in layer.getFeatures():
                payload = cls.pending_gis_payload_from_feature(layer, feature)
                if payload:
                    pending.append(payload)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_pending_gis_scan_failed",
            )
        return pending

    @classmethod
    def pending_gis_counter(cls, layer: QgsVectorLayer) -> Callable[[], int]:
        """A count of the pending features that may run off the GUI thread: it reads a snapshot of the
        layer taken here, on the GUI thread."""
        source = QgsVectorLayerFeatureSource(layer)
        fields = layer.fields()
        field_map = cls._field_map(layer)
        wanted = [field_map[name] for name in (cls.FIELD_EXT_JOB_ID, cls.FIELD_EXT_SYSTEM) if name in field_map]
        request = QgsFeatureRequest().setSubsetOfAttributes(wanted, fields)

        def count() -> int:
            return sum(1 for feature in source.getFeatures(request)
                       if cls._is_pending_gis_feature(feature, field_map))

        return count

    @classmethod
    def _is_pending_gis_feature(cls, feature, field_map: dict[str, str]) -> bool:
        """Drawn on the map, with neither a task id nor an external system."""
        if cls._feature_attr_text(feature, field_map, cls.FIELD_EXT_JOB_ID):
            return False
        if cls._feature_attr_text(feature, field_map, cls.FIELD_EXT_SYSTEM):
            return False
        try:
            geometry = feature.geometry()
            return geometry is not None and not geometry.isEmpty()
        except (AttributeError, RuntimeError):  # not a usable feature
            return False

    @classmethod
    def pending_gis_payload_from_feature(cls, layer: Optional[QgsVectorLayer], feature) -> dict[str, object]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid() or feature is None:
            return {}

        field_map = cls._field_map(layer)
        if not cls._is_pending_gis_feature(feature, field_map):
            return {}

        detailed = cls._feature_detailed_payload(feature, field_map)
        status_payload = detailed.get("status") if isinstance(detailed, dict) else {}
        if not isinstance(status_payload, dict):
            status_payload = {}

        title = cls._feature_attr_text(feature, field_map, cls.FIELD_EXT_JOB_NAME)
        if not title:
            title = f"GIS feature {feature.id()}"

        type_id = cls._feature_attr_text(feature, field_map, cls.FIELD_EXT_JOB_TYPE)
        status_id = (
            cls._feature_attr_text(feature, field_map, cls.FIELD_EXT_JOB_STATE)
            or str(status_payload.get("id") or "").strip()
        )
        updated_at = (
            cls._feature_attr_text(feature, field_map, cls.FIELD_UPDATE_DATE)
            or str(detailed.get("updatedAt") or "").strip()
            if isinstance(detailed, dict)
            else ""
        )

        return {
            "feature_id": int(feature.id()),
            "title": title,
            "type_id": type_id,
            "status_id": status_id,
            "updated_at": updated_at,
            "ext_system": "",
            "detailed": detailed,
        }

    @staticmethod
    def feature_point_in_canvas_crs(layer: Optional[QgsVectorLayer], feature) -> Optional[QgsPointXY]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid() or feature is None:
            return None

        try:
            geometry = feature.geometry()
            if geometry is None or geometry.isEmpty():
                return None
            point = geometry.asPoint() if geometry.type() == QgsWkbTypes.GeometryType.PointGeometry else geometry.centroid().asPoint()
            point_xy = QgsPointXY(point)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_pending_feature_point_failed",
            )
            return None

        canvas = iface.mapCanvas() if iface is not None else None
        if canvas is None:
            return point_xy

        try:
            source_crs = layer.crs()
            target_crs = canvas.mapSettings().destinationCrs()
            if not source_crs.isValid() or not target_crs.isValid() or source_crs == target_crs:
                return point_xy

            transform = QgsCoordinateTransform(
                source_crs,
                target_crs,
                QgsProject.instance().transformContext(),
            )
            return transform.transform(point_xy)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_pending_feature_point_transform_failed",
            )
            return point_xy

    @staticmethod
    def update_existing_work_feature(
        *,
        layer: QgsVectorLayer,
        feature_id: object,
        task_id: str,
        title: str,
        type_id: object = None,
        status_id: object = None,
        active: Optional[bool] = None,
        detailed: object = None,
        begin_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        added_by: Optional[str] = None,
        added_date: Optional[datetime] = None,
        updated_by: Optional[str] = None,
        update_date: Optional[datetime] = None,
        value_problems: Optional[list[FieldValueProblem]] = None,
    ) -> tuple[bool, str]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False, WorksLayerService._layer_text(TranslationKeys.LAYER_EDIT_INVALID_LAYER)

        task_id_field = WorksLayerService.resolve_task_id_field_name(layer)
        if not task_id_field:
            return False, WorksLayerService._layer_text(TranslationKeys.WORKS_LAYER_TASK_ID_FIELD_MISSING)

        feature = WorksLayerService.feature_by_id(layer, feature_id)
        if feature is None:
            return False, WorksLayerService._layer_text(TranslationKeys.LAYER_EDIT_FEATURE_NOT_FOUND)

        WorksLayerService._set_work_attributes(
            feature,
            layer=layer,
            task_id_field=task_id_field,
            task_id=task_id,
            value_problems=value_problems,
            title=title,
            type_id=type_id,
            status_id=status_id,
            active=active,
            detailed=detailed,
            begin_date=begin_date,
            end_date=end_date,
            added_by=added_by,
            added_date=added_date,
            updated_by=updated_by,
            update_date=update_date,
        )
        return WorksLayerService._write_feature(
            layer,
            feature,
            add=False,
            texts=LayerEditTexts(
                start_failed=TranslationKeys.LAYER_EDIT_START_FAILED,
                change_failed=TranslationKeys.LAYER_EDIT_UPDATE_FAILED,
                commit_failed=TranslationKeys.LAYER_EDIT_COMMIT_FAILED,
                failed_event="works_layer_update_existing_failed",
                rollback_event="works_layer_update_rollback_failed",
            ),
            log_extra={"feature_id": str(feature_id or ""), "task_id": str(task_id or "")},
        )

    @staticmethod
    def insert_work_feature(
        *,
        layer: QgsVectorLayer,
        point: QgsPointXY,
        task_id: str,
        title: str,
        type_id: object = None,
        status_id: object = None,
        active: Optional[bool] = None,
        detailed: object = None,
        begin_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        added_by: Optional[str] = None,
        added_date: Optional[datetime] = None,
        updated_by: Optional[str] = None,
        update_date: Optional[datetime] = None,
        value_problems: Optional[list[FieldValueProblem]] = None,
    ) -> tuple[bool, str]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False, WorksLayerService._layer_text(TranslationKeys.LAYER_EDIT_INVALID_LAYER)

        task_id_field = WorksLayerService.resolve_task_id_field_name(layer)
        if not task_id_field:
            return False, WorksLayerService._layer_text(TranslationKeys.WORKS_LAYER_TASK_ID_FIELD_MISSING)

        feature = QgsFeature(layer.fields())
        layer_point = WorksLayerService._point_in_layer_crs(point, layer)
        feature.setGeometry(QgsGeometry.fromPointXY(layer_point))

        WorksLayerService._set_work_attributes(
            feature,
            layer=layer,
            task_id_field=task_id_field,
            task_id=task_id,
            value_problems=value_problems,
            title=title,
            type_id=type_id,
            status_id=status_id,
            active=active,
            detailed=detailed,
            begin_date=begin_date,
            end_date=end_date,
            added_by=added_by,
            added_date=added_date,
            updated_by=updated_by,
            update_date=update_date,
        )
        return WorksLayerService._write_feature(
            layer,
            feature,
            add=True,
            texts=LayerEditTexts(
                start_failed=TranslationKeys.LAYER_EDIT_START_FAILED,
                change_failed=TranslationKeys.LAYER_EDIT_ADD_FAILED,
                commit_failed=TranslationKeys.LAYER_EDIT_COMMIT_FAILED,
                failed_event="works_layer_insert_failed",
                rollback_event="works_layer_rollback_failed",
            ),
        )

    @staticmethod
    def _set_work_attributes(
        feature: QgsFeature,
        *,
        layer: QgsVectorLayer,
        task_id_field: str,
        task_id: str,
        value_problems: Optional[list[FieldValueProblem]],
        **values,
    ) -> None:
        task_id_value = WorksLayerService.coerce_optional_int(task_id)
        feature.setAttribute(task_id_field, task_id_value if task_id_value is not None else str(task_id or "").strip())
        field_map = WorksLayerService._field_map(layer)
        for canonical_name, value in WorksLayerService.build_canonical_feature_values(**values).items():
            WorksLayerService._set_attr_via_field_map(
                feature,
                layer=layer,
                field_map=field_map,
                field_name=canonical_name,
                value=value,
                value_problems=value_problems,
            )

    @classmethod
    def _refresh_after_save(cls, layer: QgsVectorLayer) -> None:
        # Needs a user decision: projects and easements also reload the layer and refresh the canvas.
        layer.triggerRepaint()

    @staticmethod
    def _feature_attr_text(feature, field_map: dict[str, str], field_name: str) -> str:
        actual = field_map.get(str(field_name or "").lower())
        if not actual:
            return ""
        try:
            value = feature.attribute(actual)
        except KeyError:  # the feature does not carry that field
            return ""
        if value is None:
            return ""

        is_null = getattr(value, "isNull", None)
        if callable(is_null):
            try:
                if is_null():
                    return ""
            except (TypeError, RuntimeError):  # isNull needs arguments, or its owner is gone
                pass

        text = str(value).strip()
        return "" if text.upper() in ("NULL", "NONE", "NAN") else text

    @staticmethod
    def _feature_detailed_payload(feature, field_map: dict[str, str]) -> dict[str, object]:
        raw_value = WorksLayerService._feature_attr_text(feature, field_map, WorksLayerService.FIELD_DETAILED)
        if not raw_value:
            return {}
        try:
            payload = json.loads(raw_value)
        except (ValueError, RecursionError):  # another client may have written anything here
            return {}
        return payload if isinstance(payload, dict) else {}

    @staticmethod
    def _set_attr_via_field_map(
        feature: QgsFeature,
        *,
        layer: Optional[QgsVectorLayer],
        field_map: dict[str, str],
        field_name: str,
        value,
        value_problems: Optional[list[FieldValueProblem]] = None,
    ) -> None:
        actual = field_map.get(str(field_name).lower())
        if not actual:
            return

        field = None
        if isinstance(layer, QgsVectorLayer) and layer.isValid():
            field_index = layer.fields().indexFromName(actual)
            if field_index >= 0:
                field = layer.fields()[field_index]

        feature.setAttribute(actual, WorksLayerService.coerce_value_for_field(field, value, value_problems))

    @staticmethod
    def styled_backend_geometry_payload(
        geometry_payload: Optional[dict[str, object]],
        *,
        color: object = None,
    ) -> Optional[dict[str, object]]:
        return GeometryPayloadService.with_style(
            geometry_payload,
            icon=WorksLayerService.BACKEND_GEOMETRY_ICON,
            color=WorksLayerService.BACKEND_GEOMETRY_BACKGROUND_COLOR,
            icon_color=WorksLayerService.normalize_backend_color(color),
        )

    @staticmethod
    def geometry_from_payload(geometry_payload) -> Optional[QgsGeometry]:
        return GeometryPayloadService.to_qgs_geometry(
            geometry_payload,
            module=Module.WORKS.value,
            error_event="works_geometry_from_payload_failed",
        )

    @staticmethod
    def geometry_for_layer(geometry_payload, layer: QgsVectorLayer) -> Optional[QgsGeometry]:
        """Backend location in the layer's system and type, or None if it cannot be a location on this layer."""
        geometry = WorksLayerService.geometry_from_payload(geometry_payload)
        if geometry is None or geometry.type() != layer.geometryType():
            return None

        # The backend field is free-form JSON: another client may have written other coordinates there.
        extent = WorksLayerService._crs_extent(GeometryPayloadService.KAVITRO_CRS)
        if not extent.isNull() and not extent.contains(geometry.boundingBox()):
            return None

        try:
            geometry = GeometryPayloadService.transformed(geometry, GeometryPayloadService.kavitro_crs(), layer.crs())
        except QgsCsException:
            return None
        if geometry is None:
            return None

        converted = layer.dataProvider().convertToProviderType(geometry)
        return geometry if converted.isNull() else converted

    @staticmethod
    @lru_cache(maxsize=8)
    def _crs_extent(authid: str) -> QgsRectangle:
        crs = QgsCoordinateReferenceSystem(authid)
        if not crs.isValid() or crs.bounds().isNull():
            return QgsRectangle()
        try:
            transform = QgsCoordinateTransform(
                QgsCoordinateReferenceSystem("EPSG:4326"),
                crs,
                QgsProject.instance().transformContext(),
            )
            return transform.transformBoundingBox(crs.bounds())
        except QgsCsException:
            return QgsRectangle()


class WorksDescriptionService:
    @classmethod
    def build_task_description(cls, description_text: str) -> str:
        normalized = str(description_text or "").strip()
        if not normalized:
            return ""
        # Kavitro edits descriptions in TipTap, which drops inline styles on its first save.
        return f"<p>{cls._plain_text_to_html(normalized)}</p>"

    @staticmethod
    def _plain_text_to_html(value: str) -> str:
        # As TipTap writes text: only the markup characters escaped, a line break as <br>.
        return html.escape(value or "", quote=False).replace("\n", "<br>")
