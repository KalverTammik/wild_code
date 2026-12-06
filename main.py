import gc
import time
from contextlib import contextmanager
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QAction
from qgis.core import QgsProject

from .dialog import PluginDialog
from qgis.PyQt import sip
from .constants.module_icons import IconNames
from .utils.SessionManager import SessionManager  # Import the SessionManager
from .languages.language_manager import LanguageManager
from .languages.language_preference import restore_saved_language
from .languages.translation_keys import TranslationKeys
from .ui.theme_manager import ThemeManager
from .ui.messages_helper import ModernMessageDialog
from .Logs.switch_logger import SwitchLogger
from .Logs.python_fail_logger import PythonFailLogger
from .Logs.crash_logger import CrashLogger
from .utils.MapTools.MapHelpers import MapHelpers
from .constants.layer_constants import IMPORT_PROPERTY_TAG
from .ui.window_state.DialogCoordinator import get_dialog_coordinator
from .ui.map_tools.geometry_edit_controller import GeometryEditController
from .ui.map_canvas_panel import MapCanvasPanel
from .constants.file_paths import ConfigPaths
from .python.api_request_task import set_wait_window_style
from .python.workers import stop_all_workers
from .widgets.DataDisplayWidgets.task_file_external_open import cleanup_external_temp_files
from .ui.session_storage_warning import show_pending_storage_warning
from .ui.session_ui_controller import SessionUIController
from .ui.mfa_setup_notice import show_mfa_setup_notice
from .utils.api_error_handling import MfaSetupNotifier

@contextmanager
def _timed_step(step: str):
    """Logs how long one step of opening the plugin took (opening took 2.6 s before the window existed)."""
    started = time.monotonic()
    try:
        yield
    finally:
        SwitchLogger.log("plugin_run_step", extra={"step": step, "ms": round((time.monotonic() - started) * 1000)})

class WildCodePlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.pluginDialog = None  # Reference to PluginDialog
        self._pending_login_listener = None
        self._crash_logger = CrashLogger()
        # Initialize ModuleManager and register all modules (metadata only)


    def initGui(self):
        # Force final garbage collection
        gc.collect()
        restore_saved_language()
        icon_path = IconNames.KAVITRO_ICON

        plugin_title = ConfigPaths.PLUGIN_NAME or LanguageManager.translate_static(TranslationKeys.KAVITRO_PLUGIN_TITLE)

        self.action = QAction(ThemeManager.get_qicon(icon_path), plugin_title, self.iface.mainWindow())  # Set the icon for the action
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self._crash_logger.start()
        set_wait_window_style(ModernMessageDialog.style_as_message)
        SessionManager.set_login_prompt(SessionUIController.open_login_prompt)
        MfaSetupNotifier.set_presenter(show_mfa_setup_notice)

    def unload(self):
        # Every step runs even when an earlier one fails, and running it twice is safe.
        try:
            self._drop_pending_login_listener()
            # Background work must not answer into widgets that are about to be deleted.
            stop_all_workers()
            GeometryEditController.close_all()  # their temporary layers must not outlive the plugin
            # The map panel lives on the QGIS map, not in the window: left behind, its search runs the
            # unloaded code, which can no longer ask for a login, so an expired session went unnoticed.
            MapCanvasPanel.close_active()
            cleanup_external_temp_files()  # never raises; files still open elsewhere are kept
            SwitchLogger.close()  # a reloaded plugin starts a new log; this one must not stay open
        finally:
            try:
                if self.action is not None:
                    self.iface.removeToolBarIcon(self.action)
                self.action = None
                dlg = self.pluginDialog or PluginDialog.get_instance()
                if dlg is not None:
                    dlg._force_close = True
                    try:
                        dlg.close()
                    except Exception:  # unload must finish even when the dialog is half torn down
                        pass
                    try:
                        dlg.deleteLater()
                    except Exception:  # unload must finish even when the dialog is half torn down
                        pass
            finally:
                self.pluginDialog = None
                set_wait_window_style(None)
                SessionManager.set_login_prompt(None)
                MfaSetupNotifier.set_presenter(None)
                try:
                    self._crash_logger.stop()
                finally:
                    gc.collect()

    def _drop_pending_login_listener(self):
        """A login after unload must not open the window of this plugin instance."""
        listener = self._pending_login_listener
        self._pending_login_listener = None
        if listener is not None:
            SessionManager.unregister_listener(listener)

    def run(self):
        project = QgsProject.instance()
        if project.fileName() == '':
            heading = LanguageManager.translate_static(TranslationKeys.NO_PROJECT_LOADED_TITLE)
            text = LanguageManager.translate_static(TranslationKeys.NO_PROJECT_LOADED_MESSAGE)
            ModernMessageDialog.show_warning(heading, text)
            return

        SwitchLogger.start_session()
        PythonFailLogger.start_session()
        SwitchLogger.log("plugin_run")
        with _timed_step("cleanup_import_layers"):
            MapHelpers.cleanup_empty_import_layers(IMPORT_PROPERTY_TAG)
        with _timed_step("session_load"):
            session = SessionManager()
            session.load()
        with _timed_step("storage_warning"):
            show_pending_storage_warning(parent=self.iface.mainWindow())
        if not SessionManager.is_session_valid():
            self.pluginDialog = None
            old_listener = self._pending_login_listener
            if old_listener is not None:
                SessionManager.unregister_listener(old_listener)

            def _on_session_valid():
                if not SessionManager.is_session_valid():
                    SwitchLogger.log("startup_login_listener_ignored_invalid_session")
                    return
                SwitchLogger.log("startup_login_listener_session_valid")
                SessionManager.unregister_listener(_on_session_valid)
                if self._pending_login_listener is _on_session_valid:
                    self._pending_login_listener = None

                def _show_after_login():
                    if not SessionManager.is_session_valid():
                        SwitchLogger.log("startup_login_show_aborted_invalid_session")
                        return
                    SwitchLogger.log("startup_login_show_main_dialog")
                    self._show_main_dialog()
                    dlg = self.pluginDialog or PluginDialog.get_instance()
                    if dlg:
                        coordinator = get_dialog_coordinator(self.iface)
                        coordinator.bring_to_front(dlg, retries=2, delay_ms=200)
                        SwitchLogger.log("startup_login_dialog_raise_requested")
                    else:
                        SwitchLogger.log("startup_login_dialog_missing_after_show")

                QTimer.singleShot(0, _show_after_login)

            self._pending_login_listener = _on_session_valid
            SessionManager.register_listener(_on_session_valid)
            SessionManager.request_login(
                parent=self.iface.mainWindow(), reason="startup", user_initiated=True
            )
            return

        # Session looks valid; reuse dialog if alive, else create
        if self.pluginDialog is not None:
            if self._is_dialog_usable(self.pluginDialog):
                self._show_existing_dialog(self.pluginDialog)
                return
            SwitchLogger.log("plugin_dialog_cached_reference_discarded")
            self.pluginDialog = None

        self._show_main_dialog()

    @staticmethod
    def _is_dialog_deleted(dialog):
        if dialog is None:
            return True
        try:
            return bool(sip.isdeleted(dialog))
        except TypeError:
            return False

    def _is_dialog_usable(self, dialog):
        if dialog is None:
            return False
        if self._is_dialog_deleted(dialog):
            return False
        if dialog._force_close:
            return False
        return True

    def _show_existing_dialog(self, dialog):
        try:
            if dialog.isMinimized():
                dialog.showNormal()
            else:
                dialog.show()
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module="ui",
                event="plugin_dialog_show_failed",
            )
            return

        coordinator = get_dialog_coordinator(self.iface)
        coordinator.bring_to_front(dialog, retries=1, delay_ms=200)
        SwitchLogger.log(
            "plugin_dialog_show_requested",
            extra={
                "visible": str(dialog.isVisible()),
                "minimized": str(dialog.isMinimized()),
            },
        )

    def _show_main_dialog(self):
        """Unified method to show main dialog."""
        dlg = PluginDialog.get_instance()
        if not self._is_dialog_usable(dlg):
            if dlg is not None:
                SwitchLogger.log("plugin_dialog_singleton_discarded")
                if PluginDialog._instance is dlg:
                    PluginDialog._instance = None
            dlg = None

        if dlg is None and self.pluginDialog is not None:
            if self._is_dialog_usable(self.pluginDialog):
                dlg = self.pluginDialog
            else:
                SwitchLogger.log("plugin_dialog_cached_reference_discarded")
                self.pluginDialog = None

        if dlg is None:
            with _timed_step("dialog_create"):
                dlg = PluginDialog()
            self.pluginDialog = dlg
            dlg.finished.connect(self.reset_plugin_dialog)
            SwitchLogger.log("plugin_dialog_created")
            self._show_existing_dialog(dlg)
        else:
            self.pluginDialog = dlg
            self._show_existing_dialog(dlg)

    def reset_plugin_dialog(self):
        self.pluginDialog = None
