"""Property dialogs that no flow test opens are built offscreen here.

The archive plan dialog is always patched out in the flow tests, and the add dialog's
map mode is otherwise only opened in its missing-layer view.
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

from qgis.PyQt.QtWidgets import QAbstractItemView, QCheckBox, QPushButton, QTableWidget
from qgis.core import QgsApplication, QgsVectorLayer

from Kavitro_dev.modules.Property.dialogs import AddUpdatePropertyDialog as add_dialog_module
from Kavitro_dev.modules.Property.dialogs.AddUpdatePropertyDialog import AddPropertyDialog
from Kavitro_dev.modules.Property.dialogs.PropertyArchivePlanDialog import PropertyArchivePlanDialog
from Kavitro_dev.modules.Property.FlowControllers.property_dialog_phase import PropertyDialogMode

_APP = QgsApplication.instance() or QgsApplication([], False)
if QgsApplication.instance() is _APP:
    QgsApplication.initQgis()


class PropertyArchivePlanDialogBuildTest(unittest.TestCase):
    def test_lists_candidates_and_confirm_waits_for_the_completeness_box(self) -> None:
        # The dialog reads only the place names of the scope.
        scope = SimpleNamespace(county="Harju", municipality="Saue", settlements=("A", "B"))
        candidates = [
            {"tunnus": "1:1", "settlement": "A", "backend_label": "arhiivi", "note": ""},
            {"tunnus": "1:2", "settlement": "B"},
        ]
        dialog = PropertyArchivePlanDialog(scope=scope, candidates=candidates)
        self.addCleanup(dialog.deleteLater)

        table = dialog.findChild(QTableWidget, "PropertyArchivePlanTable")
        self.assertEqual((table.rowCount(), table.columnCount()), (2, 5))
        self.assertEqual(table.item(1, 0).text(), "1:2")
        self.assertEqual(table.item(1, 3).text(), "")
        confirm = dialog.findChild(QPushButton, "ConfirmButton")
        self.assertFalse(confirm.isEnabled())
        dialog.findChild(QCheckBox).setChecked(True)
        self.assertTrue(confirm.isEnabled())


class AddPropertyDialogMapModeBuildTest(unittest.TestCase):
    def test_map_mode_builds_selection_helpers_and_footer(self) -> None:
        layer = QgsVectorLayer("Polygon?crs=EPSG:3301&field=tunnus:string", "import", "memory")
        loader = Mock(property_layer=layer)
        with patch.object(add_dialog_module, "PropertyDataLoader", return_value=loader), \
                patch.object(add_dialog_module.QTimer, "singleShot") as single_shot:
            dialog = AddPropertyDialog(None, mode=PropertyDialogMode.FROM_MAP)
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(dialog.reject)

        single_shot.assert_called_once_with(0, dialog._start_import_layer_map_selector)
        self.assertIsNone(dialog._location_filter_helper)
        self.assertEqual(dialog.select_all_btn.objectName(), "SelectAllButton")
        self.assertEqual(dialog.clear_selection_btn.objectName(), "ClearSelectionButton")
        self.assertEqual(dialog.reselect_from_map_btn.objectName(), "ConfirmButton")
        self.assertNotEqual(dialog.properties_table.selectionMode(),
                            QAbstractItemView.SelectionMode.NoSelection)
        for widget in (dialog.check_progress_bar, dialog.add_progress_label, dialog.add_progress_bar,
                       dialog.add_detail_label, dialog.review_additions_button):
            self.assertIs(widget.parent(), dialog)
            self.assertFalse(widget.isVisible())
        footer = [dialog.cancel_button, dialog.add_without_checks_button, dialog.run_checks_button,
                  dialog.add_button]
        self.assertEqual([button.x() < later.x() for button, later in zip(footer, footer[1:])],
                         [True, True, True])
        self.assertFalse(dialog.add_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
