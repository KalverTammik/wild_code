"""The record name on a card: one line, cut with "…" when the card is too narrow for it."""
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtWidgets import QLabel, QSizePolicy
try:
    from qgis.PyQt import sip
except ImportError:  # pragma: no cover - runtime availability depends on QGIS/PyQt packaging
    sip = None


class ElidedLabel(QLabel):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._full = text or ""
        self._is_eliding = False
        self._pending_elide = False
        self._elide_timer = QTimer(self)
        self._elide_timer.setSingleShot(True)
        self._elide_timer.timeout.connect(self._safe_elide)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setWordWrap(False)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setObjectName("ElidedLabel")
        self.setMinimumHeight(12)

    def sizeHint(self):  # noqa: N802 - Qt override
        """The room the whole text asks for; a hint from the cut text would keep the label cut."""
        hint = super().sizeHint()
        self.ensurePolished()
        hint.setWidth(self.fontMetrics().horizontalAdvance(self._full) + 6)
        return hint

    def setText(self, text):
        self._full = text or ""
        self.setToolTip(self._full)
        super().setText(self._full)
        self._schedule_elide()

    def resizeEvent(self, e):
        if self._is_eliding:
            super().resizeEvent(e)
            return
        super().resizeEvent(e)
        self._schedule_elide()

    def _schedule_elide(self):
        if self._is_deleted():
            return
        if self._is_eliding:
            return
        if self.width() > 0:
            self._safe_elide()
            return
        if self._pending_elide:
            return
        self._pending_elide = True
        self._elide_timer.start(0)

    def _is_deleted(self) -> bool:
        try:
            return bool(sip and sip.isdeleted(self))
        except TypeError:  # not a sip wrapper
            return False

    def _safe_elide(self):
        if self._is_deleted():
            return
        try:
            self._elide()
        except RuntimeError:
            return

    def _elide(self):
        if self._pending_elide:
            self._pending_elide = False
        if self._is_eliding:
            return
        if self._is_deleted():
            return
        if self.width() <= 0:
            return
        fm = self.fontMetrics()
        elided = fm.elidedText(self._full, Qt.TextElideMode.ElideRight, max(0, self.width()))
        if elided == self.text():
            return
        self._is_eliding = True
        try:
            super().setText(elided)
        finally:
            self._is_eliding = False
