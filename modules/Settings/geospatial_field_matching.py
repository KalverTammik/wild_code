"""Field matching of the Geospatial layer mapper: which fields can be mapped, which source
field fits a target field, and the type label shown for a target field.
"""
from __future__ import annotations

import re
from typing import Optional

from qgis.PyQt.QtCore import QMetaType
from qgis.core import QgsVectorLayer


class GeospatialFieldMatchingMixin:
    """Mixed into GeospatialLayerMapperDialog; holds no state of its own."""

    _INTERNAL_FIELD_NAMES = {"fid", "id", "geom"}

    @classmethod
    def _list_mappable_fields(cls, layer: Optional[QgsVectorLayer]) -> list:
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return []
        return [field for field in layer.fields() if str(field.name() or "").strip().lower() not in cls._INTERNAL_FIELD_NAMES]

    @staticmethod
    def _normalize_name(value: str) -> str:
        return re.sub(r"[^a-z0-9]", "", str(value or "").lower())

    @classmethod
    def _guess_source_field(cls, target_field, source_fields_by_name: dict[str, object]) -> str:
        target_name = target_field.name() if target_field is not None else ""
        target_normalized = cls._normalize_name(target_name)
        if not target_normalized:
            return ""

        exact = {
            cls._normalize_name(name): name
            for name, field in source_fields_by_name.items()
            if cls._field_types_compatible(target_field, field)
        }
        if target_normalized in exact:
            return exact[target_normalized]

        candidates = [
            name
            for name, field in source_fields_by_name.items()
            if cls._field_types_compatible(target_field, field)
            and (target_normalized in cls._normalize_name(name) or cls._normalize_name(name) in target_normalized)
        ]
        if candidates:
            return sorted(candidates, key=lambda name: len(cls._normalize_name(name)))[0]
        return ""

    @staticmethod
    def _field_types_compatible(target_field, source_field) -> bool:
        if target_field is None or source_field is None:
            return False
        try:
            target_type = target_field.type()
            source_type = source_field.type()
        except (AttributeError, RuntimeError):
            return False

        integer_types = {
            QMetaType.Type.Int,
            QMetaType.Type.LongLong,
            QMetaType.Type.UInt,
            QMetaType.Type.ULongLong,
        }
        if target_type in integer_types:
            return source_type in integer_types
        if target_type == QMetaType.Type.Bool:
            return source_type == QMetaType.Type.Bool
        if target_type == QMetaType.Type.QDateTime:
            return source_type in {QMetaType.Type.QDateTime, QMetaType.Type.QDate, QMetaType.Type.QString}
        if target_type == QMetaType.Type.QDate:
            return source_type in {QMetaType.Type.QDate, QMetaType.Type.QDateTime, QMetaType.Type.QString}
        if target_type == QMetaType.Type.QString:
            return True
        return target_type == source_type

    @staticmethod
    def _field_type_label(field_type) -> str:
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
