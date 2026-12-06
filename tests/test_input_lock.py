"""Long GUI-thread work lets Qt paint with processEvents, which also delivered the user's clicks: a
second click restarted the work, or closing the window tore it down under the running loop."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QApplication, QDialog, QPushButton, QVBoxLayout

from Kavitro_dev.ui.window_state.input_lock import input_locked

_APP = QApplication.instance() or QApplication([])


def window_with_button() -> tuple[QDialog, QPushButton, Mock]:
    window = QDialog()
    button = QPushButton("Lisa", window)
    QVBoxLayout(window).addWidget(button)
    clicked = Mock()
    button.clicked.connect(clicked)
    window.show()
    return window, button, clicked


class InputLockTest(unittest.TestCase):
    def setUp(self) -> None:
        self.window, self.button, self.clicked = window_with_button()
        self.addCleanup(self.window.deleteLater)

    def test_clicks_and_keys_during_the_work_are_dropped_not_queued(self) -> None:
        with input_locked(self.window):
            QTest.mouseClick(self.button, Qt.MouseButton.LeftButton)
            QTest.keyClick(self.button, Qt.Key.Key_Space)
        QApplication.processEvents()
        self.clicked.assert_not_called()

    def test_the_window_cannot_be_closed_meanwhile(self) -> None:
        with input_locked(self.button):  # any widget locks its whole window
            self.window.close()
            self.assertTrue(self.window.isVisible())
        self.window.close()
        self.assertFalse(self.window.isVisible())

    def test_a_progress_window_of_its_own_still_takes_clicks(self) -> None:
        progress = QDialog(self.window)
        cancel = QPushButton("Katkesta", progress)
        cancelled = Mock()
        cancel.clicked.connect(cancelled)
        progress.show()
        with input_locked(self.window):
            QTest.mouseClick(cancel, Qt.MouseButton.LeftButton)
        cancelled.assert_called_once()

    def test_after_the_work_the_window_works_again(self) -> None:
        with input_locked(self.window):
            pass
        QTest.mouseClick(self.button, Qt.MouseButton.LeftButton)
        self.clicked.assert_called_once()
        self.assertIsNone(QApplication.overrideCursor())

    def test_no_window_is_a_no_op(self) -> None:
        with input_locked(None):
            pass


if __name__ == "__main__":
    unittest.main()
