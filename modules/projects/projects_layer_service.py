from __future__ import annotations

from functools import partial
from datetime import datetime
from typing import Optional

from qgis.PyQt.QtCore import QMetaType
from qgis.core import (
    QgsFeature,
    QgsVectorLayer,
    QgsWkbTypes,
)

from ...languages.translation_keys import TranslationKeys
from ...utils.layers.module_layer_service_base import AttachableLayerServiceBase, FieldValueProblem, LayerEditTexts
from ...constants.layer_constants import GEOSPATIAL_PROJECT_LAYER_NAME
from ...constants.settings_keys import SETUP_MODE_GEOSPATIAL
from ...constants.module_names import Module
from ...Logs.python_fail_logger import PythonFailLogger


class ProjectsLayerService(AttachableLayerServiceBase):
    MODULE = Module.PROJECT
    LAYER_MISSING_KEY = TranslationKeys.PROJECT_LAYER_MISSING
    LAYER_AMBIGUOUS_KEY = TranslationKeys.PROJECT_LAYER_MISSING
    DRAW_START_FAILED_KEY = TranslationKeys.PROJECT_DRAW_NEW_START_FAILED
    REQUIRED_GEOMETRY = QgsWkbTypes.GeometryType.PolygonGeometry
    LAYER_INVALID_GEOMETRY_KEY = TranslationKeys.PROJECT_LAYER_INVALID_GEOMETRY
    INVALID_LAYER_TEXT = TranslationKeys.LAYER_EDIT_INVALID_LAYER
    FIELDS_TEXTS = LayerEditTexts(
        start_failed=TranslationKeys.LAYER_EDIT_FIELDS_START_FAILED,
        change_failed=TranslationKeys.LAYER_EDIT_FIELDS_ADD_FAILED,
        commit_failed=TranslationKeys.LAYER_EDIT_FIELDS_COMMIT_FAILED,
        failed_event="project_layer_ensure_fields_failed",
        rollback_event="project_layer_ensure_fields_rollback_failed",
    )
    MISSING_ITEM_ID_TEXT = TranslationKeys.LAYER_EDIT_ITEM_ID_MISSING
    FEATURE_NOT_FOUND_TEXT = TranslationKeys.LAYER_EDIT_FEATURE_NOT_FOUND
    ATTACH_TEXTS = LayerEditTexts(
        start_failed=TranslationKeys.LAYER_EDIT_START_FAILED,
        change_failed=TranslationKeys.LAYER_EDIT_UPDATE_FAILED,
        commit_failed=TranslationKeys.LAYER_EDIT_COMMIT_FAILED,
        failed_event="project_attach_existing_save_failed",
        rollback_event="project_attach_rollback_failed",
    )
    ATTACH_VERIFY_FAILED_TEXT = TranslationKeys.LAYER_EDIT_VERIFY_FAILED

    EXT_SYSTEM_NAME = "Kavitro"

    FIELD_EXTERNAL_ID = "ext_project_id"
    FIELD_EXTERNAL_SYSTEM = "ext_system"
    FIELD_EXTERNAL_NAME = "ext_project_name"
    FIELD_EXTERNAL_NUMBER = "ext_project_number"
    FIELD_DETAILED = "detailed"
    FIELD_ACTIVE = "active"
    FIELD_ADDED_BY = "added_by"
    FIELD_ADDED_DATE = "added_date"
    FIELD_UPDATED_BY = "updated_by"
    FIELD_UPDATE_DATE = "update_date"

    CUSTOM_FIELDS = (
        (FIELD_EXTERNAL_ID, QMetaType.Type.QString),
        (FIELD_EXTERNAL_SYSTEM, QMetaType.Type.QString),
        (FIELD_EXTERNAL_NAME, QMetaType.Type.QString),
        (FIELD_EXTERNAL_NUMBER, QMetaType.Type.QString),
        (FIELD_DETAILED, QMetaType.Type.QString),
        (FIELD_ACTIVE, QMetaType.Type.Bool),
        (FIELD_ADDED_BY, QMetaType.Type.QString),
        (FIELD_ADDED_DATE, QMetaType.Type.QDateTime),
        (FIELD_UPDATED_BY, QMetaType.Type.QString),
        (FIELD_UPDATE_DATE, QMetaType.Type.QDateTime),
    )
    ID_FIELD_CANDIDATES = (FIELD_EXTERNAL_ID,)

    @classmethod
    def _layer_ambiguous_text(cls, lang, settings) -> str:
        if settings.geospatial_setup_mode() == SETUP_MODE_GEOSPATIAL:
            return lang.translate(TranslationKeys.PROJECT_GEOSPATIAL_LAYER_AMBIGUOUS).format(
                layer=GEOSPATIAL_PROJECT_LAYER_NAME)
        return super()._layer_ambiguous_text(lang, settings)

    @classmethod
    def _layer_missing_text(cls, lang, settings) -> str:
        if settings.geospatial_setup_mode() == SETUP_MODE_GEOSPATIAL:
            return lang.translate(TranslationKeys.PROJECT_GEOSPATIAL_LAYER_MISSING).format(layer=GEOSPATIAL_PROJECT_LAYER_NAME)
        return super()._layer_missing_text(lang, settings)

    @staticmethod
    def active_from_project(project: Optional[dict]):
        if not isinstance(project, dict):
            return None

        raw_active = project.get("active")
        if isinstance(raw_active, bool):
            return raw_active
        if raw_active not in (None, ""):
            text = str(raw_active).strip().lower()
            if text in ("true", "1", "yes", "y"):
                return True
            if text in ("false", "0", "no", "n"):
                return False

        status_payload = project.get("status") or {}
        if isinstance(status_payload, dict):
            status_type = str(status_payload.get("type") or "").strip().upper()
            if status_type == "CLOSED":
                return False
            if status_type == "OPEN":
                return True
        return None

    @staticmethod
    def detailed_from_project(project: Optional[dict]):
        if not isinstance(project, dict):
            return None

        detailed = project.get("detailed")
        if detailed not in (None, ""):
            return detailed

        status_payload = project.get("status") or {}
        if not isinstance(status_payload, dict):
            status_payload = {}
        return {
            "status": {
                "id": status_payload.get("id"),
                "name": status_payload.get("name"),
                "type": status_payload.get("type"),
            },
            "updatedAt": project.get("updatedAt"),
        }

    @classmethod
    def sync_status_from_project(cls, item_id: str, project: Optional[dict]) -> bool:
        """Write the Kavitro status of a project onto its map feature (`detailed`, `active`); True when it matches."""
        if not isinstance(project, dict) or not isinstance(project.get("status"), dict):
            return False
        values = [((cls.FIELD_DETAILED,), cls.detailed_from_project(project))]
        active = cls.active_from_project(project)
        if active is not None:
            values.append(((cls.FIELD_ACTIVE,), active))
        return cls.sync_status_to_feature(item_id, values)

    @staticmethod
    def _item_name(item: dict) -> str:
        return str(item.get("name") or item.get("title") or "").strip()

    @staticmethod
    def _item_number(item: dict) -> str:
        return str(item.get("projectNumber") or item.get("number") or "").strip()

    @classmethod
    def find_feature(cls, layer: Optional[QgsVectorLayer], *, item_id: str, item_number: str = "", item_name: str = ""):
        keys = (
            (cls._resolve_first_field_name(layer, (cls.FIELD_EXTERNAL_ID,)), item_id),
            (cls._resolve_first_field_name(layer, (cls.FIELD_EXTERNAL_NUMBER,)), item_number),
            (cls._resolve_first_field_name(layer, (cls.FIELD_EXTERNAL_NAME,)), item_name),
        )
        log_extra = {"item_id": str(item_id or "").strip(), "item_number": str(item_number or "").strip()}
        return cls._find_first_feature(layer, keys, log_extra=log_extra)

    @classmethod
    def _write_project_attributes(
        cls,
        feature: QgsFeature,
        *,
        layer: QgsVectorLayer,
        item_id: str,
        item: dict,
        username: str,
        updated_date: datetime,
        value_problems: Optional[list[FieldValueProblem]],
    ) -> None:
        set_attr = partial(cls._set_attr_if_present, feature, layer=layer, value_problems=value_problems)
        set_attr(candidates=(cls.FIELD_EXTERNAL_ID,), value=item_id)
        set_attr(candidates=(cls.FIELD_EXTERNAL_SYSTEM,), value=cls.EXT_SYSTEM_NAME)
        set_attr(candidates=(cls.FIELD_EXTERNAL_NAME,), value=cls._item_name(item))
        set_attr(candidates=(cls.FIELD_EXTERNAL_NUMBER,), value=cls._item_number(item))
        set_attr(candidates=(cls.FIELD_DETAILED,), value=cls.detailed_from_project(item))
        set_attr(candidates=(cls.FIELD_ACTIVE,), value=cls.active_from_project(item))
        set_attr(candidates=(cls.FIELD_UPDATED_BY,), value=username)
        set_attr(candidates=(cls.FIELD_UPDATE_DATE,), value=updated_date)

    @classmethod
    def _write_item_attributes(
        cls,
        feature: QgsFeature,
        *,
        layer: QgsVectorLayer,
        item_id: str,
        item: dict,
        username: str,
        value_problems: Optional[list[FieldValueProblem]],
    ) -> None:
        created_date = cls.parse_backend_datetime(item.get("createdAt")) or datetime.now()
        updated_date = cls.parse_backend_datetime(item.get("updatedAt")) or created_date
        cls._write_project_attributes(
            feature,
            layer=layer,
            item_id=item_id,
            item=item,
            username=username,
            updated_date=updated_date,
            value_problems=value_problems,
        )
        cls._fill_added_fields_if_empty(
            feature,
            layer=layer,
            by_candidates=(cls.FIELD_ADDED_BY,),
            date_candidates=(cls.FIELD_ADDED_DATE,),
            username=username,
            created=created_date,
            item_id=item_id,
            value_problems=value_problems,
        )

    @classmethod
    def upsert_generated_area_feature(
        cls,
        *,
        layer: QgsVectorLayer,
        preview_layer: QgsVectorLayer,
        item_id: str,
        item_data: Optional[dict] = None,
        value_problems: Optional[list[FieldValueProblem]] = None,
    ) -> tuple[bool, str]:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False, cls.INVALID_LAYER_TEXT
        if not isinstance(preview_layer, QgsVectorLayer) or not preview_layer.isValid():
            return False, cls._layer_text(TranslationKeys.PROJECT_PREVIEW_LAYER_INVALID)

        ok_fields, field_error = cls._ensure_custom_fields(layer)
        if not ok_fields:
            return False, field_error

        item_payload = item_data if isinstance(item_data, dict) else {}
        item_id_text = str(item_id or "").strip()
        if not item_id_text:
            return False, cls.MISSING_ITEM_ID_TEXT

        item_name = cls._item_name(item_payload)
        item_number = cls._item_number(item_payload)
        created_date = cls.parse_backend_datetime(item_payload.get("createdAt")) or datetime.now()
        updated_date = cls.parse_backend_datetime(item_payload.get("updatedAt")) or created_date
        username = cls.current_username()

        try:
            preview_feature = next(preview_layer.getFeatures(), None)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROJECT.value,
                event="project_preview_feature_read_failed",
                extra={"item_id": item_id_text},
            )
            preview_feature = None

        if preview_feature is None:
            return False, cls._layer_text(TranslationKeys.PROJECT_PREVIEW_NO_GEOMETRY)

        geometry = preview_feature.geometry()
        if geometry is None or geometry.isEmpty():
            return False, cls._layer_text(TranslationKeys.PROJECT_PREVIEW_GEOMETRY_EMPTY)

        target_geometry = cls._geometry_in_layer_crs(
            geometry,
            source_layer=preview_layer,
            target_layer=layer,
        )

        existing_feature = cls.find_feature(
            layer,
            item_id=item_id_text,
            item_number=item_number,
            item_name=item_name,
        )
        feature = QgsFeature(existing_feature) if existing_feature is not None else QgsFeature(layer.fields())
        feature.setGeometry(target_geometry)

        cls._write_project_attributes(
            feature,
            layer=layer,
            item_id=item_id_text,
            item=item_payload,
            username=username,
            updated_date=updated_date,
            value_problems=value_problems,
        )
        if existing_feature is None:
            set_attr = partial(cls._set_attr_if_present, feature, layer=layer, value_problems=value_problems)
            set_attr(candidates=(cls.FIELD_ADDED_BY,), value=username)
            set_attr(candidates=(cls.FIELD_ADDED_DATE,), value=created_date)

        def check_saved(saved_id: Optional[int]) -> tuple[bool, str]:
            if not cls._verify_attached(layer, feature_id=saved_id, item_id=item_id_text, item=item_payload):
                return False, cls._layer_text(TranslationKeys.LAYER_EDIT_SAVED_VERIFY_FAILED)
            return True, cls._layer_target_label(layer)

        adding = existing_feature is None
        texts = LayerEditTexts(
            start_failed=TranslationKeys.LAYER_EDIT_START_FAILED,
            change_failed=TranslationKeys.LAYER_EDIT_ADD_FAILED if adding else TranslationKeys.LAYER_EDIT_UPDATE_FAILED,
            commit_failed=TranslationKeys.LAYER_EDIT_COMMIT_FAILED,
            failed_event="project_generated_area_save_failed",
            rollback_event="project_generated_area_rollback_failed",
        )
        return cls._write_feature(
            layer, feature, add=adding, texts=texts, log_extra={"item_id": item_id_text}, check_saved=check_saved
        )
