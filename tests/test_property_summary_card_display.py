"""The property summary card is filled from the feature picked on the map.

PropertyUITools.update_property_display writes the cadastral fields into the card,
hides a land-use row whose value is empty and then asks for the related records.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.PyQt.QtWidgets import QLabel, QWidget
from qgis.core import QgsApplication, QgsFeature, QgsVectorLayer

from Kavitro_dev.modules.Property.widgets import property_ui_tools as tools_module
from Kavitro_dev.modules.Property.widgets.property_ui_tools import PropertyUITools

_APP = QgsApplication.instance() or QgsApplication([], False)
if QgsApplication.instance() is _APP:
    QgsApplication.initQgis()

_FIELDS = ("tunnus", "l_aadress", "ay_nimi", "mk_nimi", "pindala", "siht1", "siht2", "siht3",
           "so_prts1", "so_prts2", "so_prts3", "registr", "muudet", "kinnistu")
_LABELS = ("lbl_katastritunnus_value", "lbl_address_value", "lbl_area_value",
           "lbl_siht1_label", "lbl_siht1_value", "lbl_siht2_label", "lbl_siht2_value",
           "lbl_siht3_label", "lbl_siht3_value", "lbl_registr_value", "lbl_muudet_value",
           "lbl_kinnistu_value")


class _FakeUi(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.property_summary_card = SimpleNamespace(**{name: QLabel(self) for name in _LABELS})


def _layer_with_selected(values: dict) -> QgsVectorLayer:
    uri = "Polygon?crs=EPSG:3301&" + "&".join(f"field={name}:string" for name in _FIELDS)
    layer = QgsVectorLayer(uri, "kataster", "memory")
    feature = QgsFeature(layer.fields())
    for name, value in values.items():
        feature.setAttribute(name, value)
    layer.dataProvider().addFeatures([feature])
    layer.selectAll()
    return layer


_FULL = {
    "tunnus": "12345:001:0001", "l_aadress": "Kase 1", "ay_nimi": "Kurna", "mk_nimi": "Harju maakond",
    "pindala": "1234.5", "siht1": "elamumaa", "siht2": "maatulundusmaa",
    "so_prts1": "60", "so_prts2": "40", "registr": "2001-02-03", "muudet": "2020-05-06",
    "kinnistu": "777",
}


class UpdatePropertyDisplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.ui = _FakeUi()
        self.addCleanup(self.ui.deleteLater)
        self.card = self.ui.property_summary_card
        self.tools = PropertyUITools(self.ui, data_service=Mock())
        p = patch.object(self.tools, "_load_property_connections")
        self.load = p.start()
        self.addCleanup(p.stop)

    def test_fills_the_card_and_loads_the_related_records(self) -> None:
        layer = _layer_with_selected(_FULL)
        self.card.lbl_siht3_label.show()
        self.card.lbl_siht3_value.show()

        self.tools.update_property_display(layer)

        card = self.card
        self.assertEqual(card.lbl_katastritunnus_value.text(), "12345:001:0001")
        self.assertEqual(card.lbl_address_value.text(), "Kase 1, Kurna, Harju maakond")
        self.assertEqual(card.lbl_area_value.text(), "1234.5")
        self.assertEqual(card.lbl_siht1_value.text(), "Elamumaa 60.0%")
        self.assertEqual(card.lbl_siht2_value.text(), "Maatulundusmaa 40.0%")
        self.assertFalse(card.lbl_siht1_label.isHidden())
        # An empty third land use hides its row instead of showing a placeholder.
        self.assertTrue(card.lbl_siht3_label.isHidden())
        self.assertTrue(card.lbl_siht3_value.isHidden())
        self.assertEqual(card.lbl_registr_value.text(), "2001-02-03")
        self.assertEqual(card.lbl_muudet_value.text(), "2020-05-06")
        self.assertEqual(card.lbl_kinnistu_value.text(), "777")
        self.load.assert_called_once_with("12345:001:0001")

    def test_without_address_parts_or_connections(self) -> None:
        layer = _layer_with_selected({"tunnus": "1:2:3"})

        self.tools.update_property_display(layer, trigger_connections=False)

        self.assertEqual(self.card.lbl_address_value.text(), "...")
        self.assertEqual(self.card.lbl_kinnistu_value.text(), "---")
        self.load.assert_not_called()

    def test_without_selection_nothing_changes(self) -> None:
        layer = _layer_with_selected(_FULL)
        layer.removeSelection()

        self.tools.update_property_display(layer)

        self.assertEqual(self.card.lbl_katastritunnus_value.text(), "")
        self.load.assert_not_called()

    def test_a_display_error_is_logged_and_stops_before_loading(self) -> None:
        layer = _layer_with_selected(_FULL)
        with patch.object(tools_module, "format_field", side_effect=RuntimeError("boom")), \
                patch.object(tools_module, "PythonFailLogger") as logger:
            self.tools.update_property_display(layer)

        logger.log_exception.assert_called_once()
        self.assertEqual(logger.log_exception.call_args.kwargs["event"], "property_display_error")
        self.load.assert_not_called()


if __name__ == "__main__":
    unittest.main()
