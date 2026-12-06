"""Linking properties from the map: the parts the record card, the project preview and the easement
preview now share (widgets/property_link_flow.py). Each had its own copy; the project preview even
labelled with a different dash."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.core import QgsApplication, QgsFeature, QgsVectorLayer

from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.modules.easements.easement_property_edges import format_property_label
from Kavitro_dev.modules.projects.project_preview_dialog import ProjectPreviewDialog
from Kavitro_dev.widgets import property_link_flow as flow

_APP = QgsApplication.instance() or QgsApplication([], False)
LANG = LanguageManager("et")


def feature(number, address=None) -> QgsFeature:
    layer = QgsVectorLayer("Polygon?crs=EPSG:3301&field=tunnus:string&field=l_aadress:string", "k", "memory")
    item = QgsFeature(layer.fields())
    item.setAttribute("tunnus", number)
    item.setAttribute("l_aadress", address)
    return item


class LabelsTest(unittest.TestCase):
    def test_every_place_labels_a_property_the_same_way(self) -> None:
        item = feature("1:2:3", "Kase 1")
        labels = {flow.property_label("1:2:3", item), format_property_label("1:2:3", item),
                  ProjectPreviewDialog._format_property_label(None, "1:2:3", item)}
        self.assertEqual(labels, {"Kase 1 — 1:2:3"})

    def test_numbers_skip_features_without_one(self) -> None:
        self.assertEqual(flow.cadastral_numbers([feature(" 1:1 "), feature(None), feature("2:2")]), ["1:1", "2:2"])

    def test_selected_labels_keep_numbers_without_a_feature(self) -> None:
        labels = flow.labels_for_features(["1:1", "9:9"], [feature("1:1", "Tee 2")])
        self.assertEqual(labels, {"1:1": "Tee 2 — 1:1", "9:9": "9:9"})

    def test_linked_labels_without_a_layer_are_the_numbers(self) -> None:
        self.assertEqual(flow.labels_from_layer(["1:1"], None), {"1:1": "1:1"})
        self.assertEqual(flow.labels_from_layer([], None), {})


class ResultTextTest(unittest.TestCase):
    def test_the_result_counts_new_kept_removed_and_unknown(self) -> None:
        text = flow.link_success_text(
            LANG, item_id="7", refreshed=["1", "2", "3"], linked_before=["1"], selected=["1", "2", "3"],
            removed=1, missing=["9"])
        self.assertIn(LANG.translate(flow.TranslationKeys.LINK_PROPERTIES_ADDED_NOTE).format(added=2, already=1), text)
        self.assertIn(LANG.translate(flow.TranslationKeys.LINK_REMOVED_NOTE).format(removed=1), text)
        self.assertIn("9", text)

    def test_a_long_list_is_cut_with_a_count(self) -> None:
        text = flow.preview([str(n) for n in range(8)], LANG)
        self.assertTrue(text.startswith("0, 1, 2, 3, 4"))
        self.assertIn("3", text[len("0, 1, 2, 3, 4"):])


class SelectionTest(unittest.TestCase):
    def run_selection(self, features, *, started=True):
        orchestrator = Mock()
        orchestrator.start_selection_for_layer.return_value = started
        on_numbers, on_done, on_empty, on_not_started = Mock(), Mock(), Mock(), Mock()
        with patch.object(flow.ModernMessageDialog, "show_warning") as warning:
            flow.start_property_selection(
                orchestrator, Mock(), LANG, on_numbers=on_numbers, keep_existing=True,
                on_done=on_done, on_empty=on_empty, on_not_started=on_not_started)
            if started:
                orchestrator.start_selection_for_layer.call_args.kwargs["on_selected"](None, iter(features))
        return on_numbers, on_done, on_empty, on_not_started, warning, orchestrator

    def test_a_selection_brings_the_window_back_and_hands_over_the_numbers(self) -> None:
        on_numbers, on_done, on_empty, _ns, warning, orchestrator = self.run_selection([feature("1:1")])
        on_done.assert_called_once()
        self.assertEqual(on_numbers.call_args.args[0], ["1:1"])
        on_empty.assert_not_called()
        warning.assert_not_called()
        self.assertTrue(orchestrator.start_selection_for_layer.call_args.kwargs["keep_existing_selection"])

    def test_nothing_with_a_number_warns_and_ends(self) -> None:
        on_numbers, _done, on_empty, _ns, warning, _o = self.run_selection([feature(None)])
        on_numbers.assert_not_called()
        on_empty.assert_called_once()
        warning.assert_called_once()

    def test_a_selection_that_cannot_start_warns(self) -> None:
        *_rest, on_not_started, warning, _o = self.run_selection([], started=False)
        on_not_started.assert_called_once()
        warning.assert_called_once()


if __name__ == "__main__":
    unittest.main()
