"""Changing a record's location on a temporary layer: one controller per open record, the same for every module.

Kavitro is written first (in the background); the module's map layer is then read again, Geospatial having
brought the new location there.
"""
from __future__ import annotations

from typing import Optional

from qgis.PyQt.QtCore import QObject
from qgis.core import Qgis, QgsProject
from qgis.utils import iface

from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...Logs.python_fail_logger import PythonFailLogger
from ...python.workers import FunctionWorker, start_worker
from ...utils.layers.geometry_edit_session import (
    GeometryEditError, GeometryEditSession, GeometryKind, GeometrySpecs, refresh_module_layer,
)
from ...utils.MapTools.MapHelpers import MapHelpers
from ..messages_helper import ModernMessageDialog
from .geometry_edit_panel import GeometryEditPanel
from .module_feature_controllers import ModuleFeatureDrawController, ModuleFeatureEditController

_HINTS = {
    GeometryKind.POINT: TranslationKeys.GEOMETRY_EDIT_HINT_POINT,
    GeometryKind.LINE: TranslationKeys.GEOMETRY_EDIT_HINT_LINE,
    GeometryKind.POLYGON: TranslationKeys.GEOMETRY_EDIT_HINT_POLYGON,
}


class GeometryEditController(QObject):
    _active: dict[tuple[str, str], "GeometryEditController"] = {}
    _watching_project = False

    @classmethod
    def start(cls, module_name: str, item: Optional[dict], *, title: str, parent_window=None) -> bool:
        """Open the record's location for changing; a record already open is brought forward."""
        spec = GeometrySpecs.get(module_name)
        item_id = str((item or {}).get("id") or "").strip()
        if spec is None or not item_id:
            return False
        key = (str(module_name).strip().lower(), item_id)
        running = cls._active.get(key)
        if running is not None:
            running._show()
            return True

        lang = LanguageManager()
        name = str(title or item_id).strip()
        try:
            session = GeometryEditSession(
                module_name=key[0], item=item, spec=spec,
                layer_name=lang.translate(TranslationKeys.GEOMETRY_EDIT_LAYER_NAME).format(name=name),
            )
        except Exception as exc:  # menu action: QGIS layer creation may fail in ways not known ahead
            PythonFailLogger.log_exception(exc, module=key[0], event="geometry_edit_start_failed",
                                           extra={"item_id": item_id})
            session = None
        if session is None or session.layer is None:
            ModernMessageDialog.show_warning(lang.translate(TranslationKeys.ERROR),
                                             lang.translate(TranslationKeys.GEOMETRY_EDIT_START_FAILED))
            return False

        if not cls._watching_project:
            # A new or closed QGIS project takes the temporary layers with it; the sessions go too.
            QgsProject.instance().cleared.connect(cls.close_all)
            cls._watching_project = True
        controller = cls(key, session, name, lang, parent_window)
        cls._active[key] = controller
        controller._begin()
        return True

    @classmethod
    def close_all(cls) -> None:
        """Plugin unload or a new QGIS project: every open temporary location layer goes."""
        for controller in list(cls._active.values()):
            controller._finish()

    def __init__(self, key, session: GeometryEditSession, name: str, lang: LanguageManager, parent_window) -> None:
        super().__init__()
        self._key = key
        self._session = session
        self._lang = lang
        self._worker: Optional[FunctionWorker] = None
        self._thread = None
        self._panel = GeometryEditPanel(
            title=lang.translate(TranslationKeys.GEOMETRY_EDIT_TITLE).format(name=name),
            hint=lang.translate(_HINTS[session.kind]),
            save_text=lang.translate(TranslationKeys.GEOMETRY_EDIT_SAVE),
            cancel_text=lang.translate(TranslationKeys.GEOMETRY_EDIT_CANCEL),
            parent=iface.mainWindow() if iface is not None else parent_window,
        )
        self._panel.save_requested.connect(self._save)
        self._panel.cancel_requested.connect(self._finish)
        session.layer.willBeDeleted.connect(self._on_layer_deleted)

    def _begin(self) -> None:
        layer = self._session.layer
        config = layer.editFormConfig()
        config.setSuppress(Qgis.AttributeFormSuppression.On)  # the layer has no fields to ask about
        layer.setEditFormConfig(config)
        layer.startEditing()
        if self._session.has_shape:
            MapHelpers.zoom_canvas_to_extent(layer, layer.extent())
            ModuleFeatureEditController._trigger_edit_action(layer)
        else:
            ModuleFeatureDrawController._trigger_iface_action("actionAddFeature")
        self._show()

    def _show(self) -> None:
        self._panel.show()
        self._panel.raise_()
        if iface is not None and self._session.layer is not None:
            iface.setActiveLayer(self._session.layer)

    def _save(self) -> None:
        try:
            payload = self._session.payload()
        except GeometryEditError as problem:
            self._warn(getattr(TranslationKeys, problem.args[0]))
            return
        self._panel.set_busy(True)
        worker = FunctionWorker(self._session.spec.save, self._session.item_id, payload)
        worker.finished.connect(self._on_saved)
        worker.error.connect(self._on_save_failed)
        self._worker = worker
        self._thread = start_worker(worker)

    def _on_saved(self, saved) -> None:
        if not saved:
            self._on_save_failed("")
            return
        item_id = self._session.item_id
        self._finish()
        try:
            refresh_module_layer(self._key[0])
        except Exception as exc:  # a QGIS provider reload; Kavitro already has the location
            PythonFailLogger.log_exception(exc, module=self._key[0], event="geometry_edit_layer_refresh_failed",
                                           extra={"item_id": item_id})
        ModernMessageDialog.show_info(self._lang.translate(TranslationKeys.SUCCESS),
                                      self._lang.translate(TranslationKeys.GEOMETRY_EDIT_SAVED))

    def _on_save_failed(self, _message: str) -> None:
        self._worker = None
        self._panel.set_busy(False)
        self._warn(TranslationKeys.GEOMETRY_EDIT_SAVE_FAILED)

    def _warn(self, key: str) -> None:
        ModernMessageDialog.show_warning(self._lang.translate(TranslationKeys.ERROR), self._lang.translate(key))

    def _on_layer_deleted(self) -> None:
        # The user removed the temporary layer: the session ends without touching it again.
        self._session.layer = None
        self._finish()

    def _finish(self) -> None:
        if self._active.get(self._key) is not self:
            return
        self._active.pop(self._key, None)
        self._session.close()
        self._panel.close_quietly()
        self._panel.deleteLater()
        if iface is not None:
            iface.actionPan().trigger()
