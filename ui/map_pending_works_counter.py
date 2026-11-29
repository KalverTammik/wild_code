"""How many features of the works layer wait to be connected to a work, counted off the GUI thread."""
from __future__ import annotations

from typing import Optional

from qgis.core import QgsProject
from qgis.PyQt.QtCore import QObject, QTimer, pyqtSignal

from ..constants.module_names import Module
from ..Logs.python_fail_logger import PythonFailLogger
from ..python.workers import FunctionWorker, start_worker

_DELAY_MS = 1500  # layer changes come in bursts


class PendingWorksCounter(QObject):
    """Counts again after the project's layers or the works layer's data change; one count at a time.
    Zero also means that there is no works layer or it could not be read."""

    counted = pyqtSignal(int)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._worker: Optional[FunctionWorker] = None
        self._again = False
        self._watched: set[str] = set()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_DELAY_MS)
        self._timer.timeout.connect(self._count)
        QgsProject.instance().layersAdded.connect(self.schedule)
        QgsProject.instance().layersRemoved.connect(self.schedule)

    def schedule(self, *_args) -> None:
        self._timer.start()

    def _count(self) -> None:
        if self._worker is not None:
            self._again = True
            return
        try:
            # here, so that loading the plugin does not load the layer services and Processing
            from ..modules.works.works_layer_service import WorksLayerService

            layer = WorksLayerService.resolve_main_layer(dialogs=None)
            if layer is None:
                self.counted.emit(0)
                return
            self._watch(layer)
            count = WorksLayerService.pending_gis_counter(layer)
        except Exception as exc:  # timer slot calling project code: nothing may escape
            PythonFailLogger.log_exception(exc, module=Module.WORKS.value, event="map_pending_works_count_failed")
            self.counted.emit(0)
            return
        self._worker = FunctionWorker(count)
        self._worker.finished.connect(self._on_counted)
        self._worker.error.connect(self._on_failed)
        start_worker(self._worker)

    def _watch(self, layer) -> None:
        if layer.id() in self._watched:
            return
        self._watched.add(layer.id())
        for signal in (layer.committedFeaturesAdded, layer.committedFeaturesRemoved,
                       layer.committedAttributeValuesChanges, layer.dataChanged):
            signal.connect(self.schedule)

    def _on_counted(self, count) -> None:
        self._finish(int(count))

    def _on_failed(self, _message: str) -> None:
        self._finish(0)  # the worker has logged the reason

    def _finish(self, count: int) -> None:
        self._worker = None
        self.counted.emit(count)
        if self._again:
            self._again = False
            self.schedule()
