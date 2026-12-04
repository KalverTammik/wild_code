"""Readable names for QGIS field types."""
from __future__ import annotations

from qgis.PyQt.QtCore import QMetaType

_INTEGER_TYPES = {
    QMetaType.Type.Int,
    QMetaType.Type.LongLong,
    QMetaType.Type.UInt,
    QMetaType.Type.ULongLong,
}


def field_type_label(field_type) -> str:
    """The type of a QgsField (QgsField.type()) as a short English name, e.g. "Integer" or "Text"."""
    if field_type in _INTEGER_TYPES:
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
