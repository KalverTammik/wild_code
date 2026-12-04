"""One readable name per QGIS field type, shared by the Geospatial mapper and the Works layer check."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.PyQt.QtCore import QMetaType

from Kavitro_dev.modules.Settings.geospatial_field_matching import GeospatialFieldMatchingMixin
from Kavitro_dev.utils.layers.field_types import field_type_label


class FieldTypeLabelTest(unittest.TestCase):
    def test_each_known_type_has_its_name(self) -> None:
        for field_type, label in (
            (QMetaType.Type.Int, "Integer"),
            (QMetaType.Type.LongLong, "Integer"),
            (QMetaType.Type.UInt, "Integer"),
            (QMetaType.Type.ULongLong, "Integer"),
            (QMetaType.Type.QString, "Text"),
            (QMetaType.Type.Bool, "Boolean"),
            (QMetaType.Type.QDateTime, "DateTime"),
            (QMetaType.Type.QDate, "Date"),
        ):
            with self.subTest(field_type=field_type):
                self.assertEqual(field_type_label(field_type), label)

    def test_an_other_type_is_shown_as_it_is(self) -> None:
        self.assertEqual(field_type_label(QMetaType.Type.Double), str(QMetaType.Type.Double))

    def test_the_mapper_uses_the_shared_label(self) -> None:
        self.assertFalse(hasattr(GeospatialFieldMatchingMixin, "_field_type_label"))  # one shared label, no copy


if __name__ == "__main__":
    unittest.main()
