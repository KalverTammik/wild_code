"""Keep a window still while long work on the GUI thread lets Qt paint (processEvents).

processEvents also delivers the user's clicks and keys: a second click on the same button, or
closing the window, started work again or tore the window down under the running loop. While the
lock is held, mouse and key input to the window (and its children) is dropped, not queued, and the
window cannot be closed. Other windows, such as a progress window with its own Cancel, still work.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Optional

from qgis.PyQt.QtCore import QEvent, QObject, Qt
from qgis.PyQt.QtWidgets import QApplication, QWidget

_BLOCKED = {
    QEvent.Type.MouseButtonPress,
    QEvent.Type.MouseButtonRelease,
    QEvent.Type.MouseButtonDblClick,
    QEvent.Type.KeyPress,
    QEvent.Type.KeyRelease,
    QEvent.Type.Wheel,
    QEvent.Type.Shortcut,
    QEvent.Type.ShortcutOverride,
}


class _InputLock(QObject):
    def __init__(self, window: QWidget) -> None:
        super().__init__()
        self._window = window

    def _is_inside(self, obj) -> bool:
        window = self._window
        try:
            return isinstance(obj, QWidget) and (obj is window or window.isAncestorOf(obj))
        except RuntimeError:  # the window is already deleted
            return False

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        kind = event.type()
        if kind == QEvent.Type.Close and obj is self._window:
            event.ignore()
            return True
        return kind in _BLOCKED and self._is_inside(obj)


@contextmanager
def input_locked(window: Optional[QWidget]) -> Iterator[None]:
    """Drop the user's input to `window` and refuse its closing for the duration; nests safely."""
    app = QApplication.instance()
    if app is None or not isinstance(window, QWidget):
        yield
        return
    lock = _InputLock(window.window())
    app.installEventFilter(lock)
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        yield
    finally:
        QApplication.restoreOverrideCursor()
        app.removeEventFilter(lock)
