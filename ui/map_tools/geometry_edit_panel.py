"""The small window that stays beside the map while a location is changed: what to do, Save and Cancel."""
from __future__ import annotations

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ...constants.button_props import ButtonSize, ButtonVariant
from ...constants.file_paths import QssPaths
from ..theme_manager import ThemeManager


class GeometryEditPanel(QDialog):
    save_requested = pyqtSignal()
    cancel_requested = pyqtSignal()

    def __init__(self, *, title: str, hint: str, save_text: str, cancel_text: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("GeometryEditPanel")
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(False)
        self._closing_from_code = False
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self._hint = QLabel(hint, self)
        self._hint.setWordWrap(True)
        layout.addWidget(self._hint)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self._cancel = self._button(cancel_text, ButtonVariant.GHOST, self.cancel_requested.emit)
        self._save = self._button(save_text, ButtonVariant.SUCCESS, self.save_requested.emit)
        buttons.addWidget(self._cancel)
        buttons.addWidget(self._save)
        layout.addLayout(buttons)

        self.setMinimumWidth(340)
        ThemeManager.apply_module_style(self, [QssPaths.MAIN, QssPaths.BUTTONS])

    def _button(self, text: str, variant: str, slot) -> QPushButton:
        button = QPushButton(text, self)
        button.setProperty("variant", variant)
        button.setProperty("btnSize", ButtonSize.SMALL)
        button.setAutoDefault(False)
        button.clicked.connect(slot)
        return button

    def set_busy(self, busy: bool) -> None:
        self._busy = bool(busy)
        self._save.setEnabled(not busy)
        self._cancel.setEnabled(not busy)

    def close_quietly(self) -> None:
        """Close without asking to cancel: the session has already ended."""
        self._closing_from_code = True
        self.close()

    def closeEvent(self, event) -> None:
        # The window's own close button means Cancel; a close from the session does not. While Kavitro is
        # being written the window stays, so the answer always finds its session.
        if self._busy and not self._closing_from_code:
            event.ignore()
            return
        if not self._closing_from_code:
            self.cancel_requested.emit()
        super().closeEvent(event)
