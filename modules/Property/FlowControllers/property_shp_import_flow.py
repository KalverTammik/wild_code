#!/usr/bin/env python3

import os
from dataclasses import dataclass
from enum import Enum
from time import monotonic
from typing import Optional

from qgis.PyQt.QtWidgets import QFileDialog
from qgis.core import QgsVectorLayer
from qgis.PyQt.QtCore import QCoreApplication, QEventLoop, QTimer

from ....constants.layer_constants import IMPORT_PROPERTY_TAG
from ....engines.LayerCreationEngine import (
    MailablGroupFolders,
    ShapefileCopyState,
    ShapefileImportCancelled,
    ShapefileImportProgress,
    copy_shapefile_off_thread,
    get_layer_engine,
)
from ....python.workers import FunctionWorker, start_worker
from ..dialogs.shp_county_picker_dialog import ShpCountyPickerDialog
from .shp_county_filter import county_filter_expression, mark_import_counties, read_counties
from ....languages.language_manager import LanguageManager
from ....languages.translation_keys import TranslationKeys
from ....Logs.python_fail_logger import PythonFailLogger
from ....utils.MapTools.MapHelpers import ActiveLayersHelper
from ....utils.property.property_layer_bootstrap_service import (
    PropertyLayerBootstrapResult,
    PropertyLayerBootstrapService,
)
from ....ui.messages_helper import ModernMessageDialog
from ....ui.window_state.input_lock import input_locked
from ....widgets.ProgressDialogModern import ProgressDialogModern


class SHPLoadStatus(Enum):
    SUCCESS = "success"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True)
class SHPLoadResult:
    status: SHPLoadStatus
    layer: Optional[QgsVectorLayer] = None
    bootstrap_created: bool = False
    error_title: str = ""
    error_message: str = ""

    @property
    def success(self) -> bool:
        return self.status == SHPLoadStatus.SUCCESS


class _ImportProgressWindow:
    """Show the engine's ShapefileImportProgress reports in a progress window.

    The window opens on the first report (the engine sends none for an empty source)
    and stays open until close().
    """

    def __init__(self, parent, lang_manager) -> None:
        self._parent = parent
        self._lang = lang_manager
        self._dialog = None
        self.cancelled = False

    def __call__(self, report: ShapefileImportProgress) -> None:
        if self._dialog is None:
            self._dialog = ProgressDialogModern(
                title=self._lang.translate(TranslationKeys.LAYER_IMPORT_TITLE),
                maximum=report.total,
                parent=self._parent,
            )
            self._dialog.show()

        copied_text = self._lang.translate(TranslationKeys.LAYER_IMPORT_COPIED).format(count=report.copied)
        if report.stage == ShapefileImportProgress.COPYING:
            percent = int(report.done / report.total * 100) if report.total else 0
            text1 = self._lang.translate(TranslationKeys.LAYER_IMPORT_PROGRESS).format(
                done=report.done, total=report.total, percent=percent
            )
            text2 = copied_text
        elif report.stage == ShapefileImportProgress.FINALIZING:
            text1 = self._lang.translate(TranslationKeys.LAYER_IMPORT_FINAL_TOUCHES)
            text2 = copied_text
        else:
            text1 = self._lang.translate(TranslationKeys.LAYER_IMPORT_COMPLETE)
            text2 = self._lang.translate(TranslationKeys.LAYER_IMPORT_IMPORTED).format(count=report.copied)
        self._dialog.update(value=report.done, text1=text1, text2=text2)
        if report.stage != ShapefileImportProgress.COMPLETE:
            # The window's Cancel only sets a flag; the events have to run for the click to land.
            QCoreApplication.processEvents()
            if self._dialog.is_cancelled is True:
                self.cancelled = True
                raise ShapefileImportCancelled()

    def close(self) -> None:
        if self._dialog is not None:
            self._dialog.close()
            self._dialog = None


def _run_on_worker(on_tick, func, *args):
    """Run func(*args) on a worker thread and wait for it while the GUI keeps running.

    on_tick, when given, is called every 200 ms on the GUI thread (progress, cancel). Returns
    func's result, or None when it raised (the worker has logged it).
    """
    outcome: dict = {}
    loop = QEventLoop()

    def finished(result) -> None:
        outcome["result"] = result
        loop.quit()

    worker = FunctionWorker(func, *args)
    worker.finished.connect(finished)
    worker.error.connect(lambda _message: loop.quit())
    timer = QTimer()
    timer.setInterval(200)
    if on_tick is not None:
        timer.timeout.connect(on_tick)
        timer.start()
    start_worker(worker)
    try:
        loop.exec()
    finally:
        timer.stop()
    return outcome.get("result")


class SHPLayerLoader:
    """Load a Shapefile into the canonical property import memory layer."""

    # Trial: copy on a worker thread and add the finished layer to the project in one step.
    off_thread = False
    _started = 0.0  # monotonic() when the copy started; the success message shows the duration

    def __init__(self, parent_widget=None, target_group=None, off_thread: bool = False):
        self.parent = parent_widget
        self.target_group = target_group or MailablGroupFolders.NEW_PROPERTIES
        self.lang_manager = LanguageManager()
        self.engine = get_layer_engine()
        self.off_thread = off_thread

    def load_shp_layer(self) -> SHPLoadResult:
        PythonFailLogger.log("shp_loader_start", module="property")

        file_path = self._get_shp_file_path()
        if not file_path:
            PythonFailLogger.log("shp_loader_cancelled", module="property")
            return SHPLoadResult(SHPLoadStatus.CANCELLED)

        layer_name = os.path.splitext(os.path.basename(file_path))[0]
        shp_layer = QgsVectorLayer(file_path, layer_name, "ogr")
        if not shp_layer.isValid():
            PythonFailLogger.log(
                "shp_loader_invalid_source_layer",
                module="property",
                extra={"file": file_path},
            )
            return SHPLoadResult(
                SHPLoadStatus.FAILED,
                error_title=self.lang_manager.translate(TranslationKeys.INVALID_SHAPEFILE),
                error_message=self.lang_manager.translate(TranslationKeys.INVALID_SHAPEFILE_MESSAGE),
            )

        counties: list[str] = []
        if self.off_thread:
            counties_cancelled, counties = self._choose_counties(file_path)
            if counties_cancelled:
                return SHPLoadResult(SHPLoadStatus.CANCELLED)

        bootstrap_cancelled, bootstrap_path = self._choose_bootstrap_path(file_path)
        if bootstrap_cancelled:
            return SHPLoadResult(SHPLoadStatus.CANCELLED)

        self._started = monotonic()
        if self.off_thread:
            memory_layer, cancelled = self._import_off_thread(file_path, layer_name, counties)
        else:
            memory_layer, cancelled = self._import_to_memory_layer(shp_layer, layer_name)
        if cancelled:
            return SHPLoadResult(SHPLoadStatus.CANCELLED)
        PythonFailLogger.log(
            "shp_loader_import_result",
            module="property",
            extra={"result_type": type(memory_layer).__name__},
        )

        # Only the engine's own answer counts: a layer found by name after a failure would be a half-copied one.
        if memory_layer is None or not memory_layer.isValid():
            PythonFailLogger.log(
                "shp_loader_memory_layer_missing",
                module="property",
                extra={"expected_name": f"{layer_name}_memory"},
            )
            return SHPLoadResult(
                SHPLoadStatus.FAILED,
                error_title=self.lang_manager.translate(TranslationKeys.SHAPEFILE_LOAD_FAILED),
                error_message=self.lang_manager.translate(TranslationKeys.SHAPEFILE_LOAD_FAILED_MESSAGE),
            )

        return self._finish_import(memory_layer, layer_name, bootstrap_path)

    def _finish_import(self, memory_layer: QgsVectorLayer, layer_name: str, bootstrap_path: str) -> SHPLoadResult:
        """Tag the new import layer, create the GeoPackage layers when asked, then replace the old import.

        The engine has styled the layer already. Loading the QML again here would also clear the
        off-thread layer's scale limit: loadNamedStyle resets the scale-based visibility.
        """
        memory_layer.setCustomProperty(IMPORT_PROPERTY_TAG, "true")
        if memory_layer.isEditable():
            memory_layer.commitChanges()

        bootstrap_result = None
        if bootstrap_path:
            bootstrap_result = PropertyLayerBootstrapService.create_layers(
                memory_layer,
                bootstrap_path,
            )
            if not bootstrap_result.ok:
                return self._discard_after_bootstrap_failure(memory_layer, bootstrap_result)

        # Only now that the new import is complete does it replace the old one: a cancelled
        # or failed import leaves the previous import layer in use.
        replaced_names = self._remove_previous_import_layers(memory_layer)

        feature_count = memory_layer.featureCount()
        seconds = round(monotonic() - self._started, 1)
        PythonFailLogger.log(
            "shp_loader_success",
            module="property",
            extra={
                "layer": memory_layer.name(),
                "feature_count": feature_count,
                "seconds": seconds,
                "method": "off_thread" if self.off_thread else "gui_thread",
            },
        )

        message = self._success_message(layer_name, feature_count, replaced_names, bootstrap_result, bootstrap_path)
        duration = self.lang_manager.translate(TranslationKeys.SHAPEFILE_IMPORT_DURATION).format(seconds=seconds)
        ModernMessageDialog.show_info(
            self.lang_manager.translate(TranslationKeys.SHAPEFILE_LOADED_SUCCESSFULLY),
            f"{message}\n\n{duration}",
        )
        return SHPLoadResult(
            SHPLoadStatus.SUCCESS,
            layer=memory_layer,
            bootstrap_created=bootstrap_result is not None,
        )

    def _import_to_memory_layer(self, shp_layer, layer_name: str) -> tuple[Optional[QgsVectorLayer], bool]:
        """Copy the Shapefile into a memory layer behind a progress window; returns (layer, cancelled)."""
        progress_window = _ImportProgressWindow(self.parent, self.lang_manager)
        try:
            # The window behind takes no input meanwhile; the progress window's Cancel still works.
            with input_locked(self.parent):
                memory_layer = self.engine.import_shapefile_to_memory_layer(
                    shp_layer=shp_layer,
                    layer_name=layer_name,
                    group_name=self.target_group,
                    on_progress=progress_window,
                )
        finally:
            progress_window.close()
        return memory_layer, progress_window.cancelled

    def _import_off_thread(
        self, file_path: str, layer_name: str, counties: list[str]
    ) -> tuple[Optional[QgsVectorLayer], bool]:
        """Copy on a worker thread behind the same progress window, then add the finished layer.

        counties limits the copy to them; empty loads the whole file. The project and the map
        never see a half-built layer, so the canvas does not redraw a growing layer during the
        copy. Returns (layer, cancelled) like _import_to_memory_layer.
        """
        self.engine.remove_import_layer_named(layer_name)
        state = ShapefileCopyState()
        progress_window = _ImportProgressWindow(self.parent, self.lang_manager)

        def show_progress() -> None:
            if not state.total or state.cancel_requested.is_set():
                return
            try:
                progress_window(state.report())
            except ShapefileImportCancelled:  # a timer slot must not raise
                state.cancel_requested.set()

        expression = county_filter_expression(counties) if counties else ""
        try:
            with input_locked(self.parent):  # as above: only the progress window takes input
                layer = _run_on_worker(show_progress, copy_shapefile_off_thread, file_path, layer_name, state, expression)
        finally:
            progress_window.close()

        cancelled = state.cancel_requested.is_set()
        if cancelled or layer is None:
            return None, cancelled
        if counties:
            mark_import_counties(layer, counties)
        return self.engine.adopt_import_layer(layer, self.target_group), False

    def _choose_counties(self, file_path: str) -> tuple[bool, list[str]]:
        """Ask which counties to load; returns (cancelled, counties), empty counties for the whole file.

        No question when the file has one county or none (a county download, or no county field).
        """
        window = ProgressDialogModern(
            title=self.lang_manager.translate(TranslationKeys.LAYER_IMPORT_TITLE),
            maximum=0,
            parent=self.parent,
        )
        window.cancel_button.hide()  # the read cannot stop halfway; it takes a few seconds
        window.update(value=0, text1=self.lang_manager.translate(TranslationKeys.SHP_COUNTY_READING))
        window.show()
        started = monotonic()
        try:
            available = _run_on_worker(None, read_counties, file_path) or []
        finally:
            window.close()
        PythonFailLogger.log(
            "shp_loader_counties_read",
            module="property",
            extra={"count": len(available), "seconds": round(monotonic() - started, 1)},
        )
        if len(available) < 2:
            return False, []
        chosen = ShpCountyPickerDialog.choose(available, self.parent)
        if chosen is None:
            return True, []
        if len(chosen) == len(available):
            return False, []
        return False, chosen

    def _discard_after_bootstrap_failure(self, memory_layer, bootstrap_result) -> SHPLoadResult:
        doomed = memory_layer.id()
        self.engine.remove_layers(lambda layer: layer.id() == doomed)
        return SHPLoadResult(
            SHPLoadStatus.FAILED,
            error_title=self.lang_manager.translate(
                TranslationKeys.PROPERTY_BOOTSTRAP_FAILED_TITLE
            ),
            error_message=self._bootstrap_error_message(bootstrap_result),
        )

    def _success_message(self, layer_name, feature_count, replaced_names, bootstrap_result, bootstrap_path) -> str:
        if feature_count > 0:
            message = self.lang_manager.translate(
                TranslationKeys.SHAPEFILE_LOADED_WITH_DATA_MESSAGE
            ).format(name=layer_name, count=feature_count)
        else:
            message = self.lang_manager.translate(
                TranslationKeys.SHAPEFILE_LOADED_MESSAGE
            ).format(name=layer_name)

        if replaced_names:
            message = "{}\n\n{}".format(
                message,
                self.lang_manager.translate(TranslationKeys.PROPERTY_IMPORT_LAYERS_REPLACED).format(
                    names=", ".join(replaced_names),
                ),
            )

        if bootstrap_result is not None:
            message = "{}\n\n{}".format(
                message,
                self.lang_manager.translate(
                    TranslationKeys.PROPERTY_BOOTSTRAP_READY_BODY
                ).format(
                    main=bootstrap_result.main_layer.name(),
                    archive=bootstrap_result.archive_layer.name(),
                    path=bootstrap_path,
                ),
            )
        return message

    def _choose_bootstrap_path(self, shp_path: str) -> tuple[bool, str]:
        if ActiveLayersHelper.resolve_main_property_layer(dialogs=None) is not None:
            return False, ""

        create_label = self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_CREATE)
        continue_label = self.lang_manager.translate(
            TranslationKeys.PROPERTY_BOOTSTRAP_CONTINUE_SHP
        )
        cancel_label = self.lang_manager.translate(TranslationKeys.CANCEL_BUTTON)
        choice = ModernMessageDialog.ask_choice_modern(
            self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_REQUIRED_TITLE),
            self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_REQUIRED_BODY),
            buttons=[create_label, continue_label, cancel_label],
            parent=self.parent,
            default=create_label,
            cancel=cancel_label,
        )
        if choice in (None, cancel_label):
            return True, ""
        if choice == continue_label:
            return False, ""

        selected_path = self._get_bootstrap_gpkg_path(shp_path)
        if not selected_path:
            return True, ""
        if not os.path.exists(selected_path):
            return False, selected_path

        use_existing = ModernMessageDialog.ask_yes_no(
            self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_EXISTING_GPKG_TITLE),
            self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_EXISTING_GPKG_BODY).format(
                path=selected_path,
            ),
            yes_label=self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_ADD_TO_GPKG),
            no_label=cancel_label,
            default=self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_ADD_TO_GPKG),
        )
        return (False, selected_path) if use_existing else (True, "")

    def _remove_previous_import_layers(self, keep_layer) -> list[str]:
        """Remove every other tagged import layer, so the project holds one canonical import.

        The add flow reads the import layer by its tag and takes the first match; with two
        tagged layers it could list the features of an older file. Returns the removed names.
        """
        try:
            keep_id = keep_layer.id()
        except RuntimeError:
            return []
        removed = self.engine.remove_layers(
            lambda layer: layer.id() != keep_id and bool(layer.customProperty(IMPORT_PROPERTY_TAG)))
        if removed:
            PythonFailLogger.log(
                "shp_loader_previous_import_removed",
                module="property",
                extra={"layers": removed},
            )
        return removed

    def _bootstrap_error_message(self, result: PropertyLayerBootstrapResult) -> str:
        if result.error_code == PropertyLayerBootstrapService.ERROR_MISSING_FIELDS:
            return self.lang_manager.translate(
                TranslationKeys.PROPERTY_BOOTSTRAP_MISSING_FIELDS_BODY
            ).format(fields=result.details)
        if result.error_code == PropertyLayerBootstrapService.ERROR_INVALID_GEOMETRY:
            return self.lang_manager.translate(
                TranslationKeys.PROPERTY_BOOTSTRAP_INVALID_GEOMETRY_BODY
            )
        if result.error_code == PropertyLayerBootstrapService.ERROR_INVALID_CRS:
            return self.lang_manager.translate(
                TranslationKeys.PROPERTY_BOOTSTRAP_INVALID_CRS_BODY
            )
        if result.error_code in (
            PropertyLayerBootstrapService.ERROR_LAYER_NAME_IN_USE,
            PropertyLayerBootstrapService.ERROR_GPKG_LAYER_EXISTS,
        ):
            return self.lang_manager.translate(
                TranslationKeys.PROPERTY_BOOTSTRAP_LAYER_EXISTS_BODY
            ).format(name=result.details)
        if result.error_code == PropertyLayerBootstrapService.ERROR_INVALID_SOURCE:
            return self.lang_manager.translate(
                TranslationKeys.PROPERTY_BOOTSTRAP_INVALID_SOURCE_BODY
            )
        stage_key = {
            PropertyLayerBootstrapService.ERROR_CREATE_MAIN:
                TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_CREATE_MAIN,
            PropertyLayerBootstrapService.ERROR_LOAD_MAIN:
                TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_LOAD_MAIN,
            PropertyLayerBootstrapService.ERROR_CREATE_ARCHIVE:
                TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_CREATE_ARCHIVE,
            PropertyLayerBootstrapService.ERROR_SAVE_SETTINGS:
                TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_SAVE_SETTINGS,
        }.get(
            result.error_code,
            TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_CREATE_MAIN,
        )
        return self.lang_manager.translate(
            TranslationKeys.PROPERTY_BOOTSTRAP_CREATE_FAILED_BODY
        ).format(stage=self.lang_manager.translate(stage_key))

    def _get_shp_file_path(self) -> Optional[str]:
        file_path, _selected_filter = QFileDialog.getOpenFileName(
            self.parent,
            self.lang_manager.translate(TranslationKeys.SELECT_SHAPEFILE),
            "",
            self.lang_manager.translate(TranslationKeys.SHP_FILE_FILTER),
        )
        return file_path or None

    def _get_bootstrap_gpkg_path(self, shp_path: str) -> Optional[str]:
        default_path = os.path.join(
            os.path.dirname(os.path.abspath(shp_path)),
            PropertyLayerBootstrapService.DEFAULT_FILE_NAME,
        )
        file_path, _selected_filter = QFileDialog.getSaveFileName(
            self.parent,
            self.lang_manager.translate(TranslationKeys.PROPERTY_BOOTSTRAP_SAVE_DIALOG_TITLE),
            default_path,
            "GeoPackage (*.gpkg)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not file_path:
            return None
        if os.path.splitext(file_path)[1].lower() != ".gpkg":
            file_path = f"{file_path}.gpkg"
        return os.path.normcase(os.path.abspath(file_path))
