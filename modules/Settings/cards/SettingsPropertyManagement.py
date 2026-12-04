# PropertyManagement.py

from ....constants.button_props import ButtonVariant
from ....utils.settings_service import SettingsService
from qgis.utils import iface
from qgis.PyQt.QtCore import QCoreApplication, QEventLoop
from qgis.PyQt.QtWidgets import QVBoxLayout, QHBoxLayout, QPushButton
from qgis.core import QgsProject

from .SettingsBaseCard import SettingsBaseCard
from ..settings_layer_helper import SettingsLayerHelper
from ....constants.layer_constants import IMPORT_PROPERTY_TAG
from ....utils.MapTools.MapHelpers import MapHelpers, ActiveLayersHelper
from ....modules.Property.property_entry import (
    PropertyDialogMode,
    SHPLoadStatus,
    load_property_layer_from_shp,
    open_add_property_dialog,
    open_remove_by_id_dialog,
    start_remove_selected_flow,
)
from ....widgets.ProgressDialogModern import ProgressDialogModern
from ....languages.translation_keys import TranslationKeys
from ....languages.language_manager import LanguageManager
from ....constants.module_names import Module
from ....constants.settings_keys import SETUP_MODE_GEOSPATIAL
from ....ui.messages_helper import ModernMessageDialog
from ....utils.property.property_search_field_service import PropertySearchFieldService
from ....Logs.python_fail_logger import PythonFailLogger
from ....ui.window_state.dialog_helpers import DialogHelpers
from time import monotonic




class PropertyManagementUI(SettingsBaseCard):
    def __init__(self, lang_manager: LanguageManager):
        super().__init__(
            lang_manager,
            lang_manager.translate(TranslationKeys.PROPERTY_MANAGEMENT),
            None,
        )

        self._import_selection_controller = None
        self._delete_selection_controller = None
        self._add_from_map_dialog = None

        self._map_action_parent_window = None
        self._restore_parent_after_map_action = False
        self._shp_feature_cache: dict[str, object] = {
            "layer_id": None,
            "count": 0,
            "ts": 0.0,
        }
        self._layer_signals_connected = False
        self._has_shown_once = False
        self._geospatial_mode_active = SettingsService().geospatial_setup_mode() == SETUP_MODE_GEOSPATIAL

        cw = self.content_widget()
        main_layout = QVBoxLayout(cw)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(6)

        # --- buttons row ---
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(6)

        self.btn_open_maa_amet = QPushButton(
            self.lang_manager.translate(TranslationKeys.OPEN_MAA_AMET_PAGE),
            cw,
        )

        self.btn_add_shp = QPushButton(
            self.lang_manager.translate(TranslationKeys.ADD_SHP_FILE),
            cw,
        )
        self.btn_add_property = QPushButton(
            self.lang_manager.translate(TranslationKeys.ADD_PROPERTY),
            cw,
        )
        # Primary delete UX: SignalTest-style dialog.
        self.btn_remove_property = QPushButton(
            self.lang_manager.translate(TranslationKeys.REMOVE_PROPERTY),
            cw,
        )

        # Emergency option: delete by backend ID.
        self.btn_remove_property_by_id = QPushButton(
            self.lang_manager.translate(TranslationKeys.DELETE_BY_ID),
            cw,
        )
        self.btn_generate_search_field = QPushButton(
            self.lang_manager.translate(TranslationKeys.PROPERTY_GENERATE_SEARCH_FIELD),
            cw,
        )

        self.btn_open_maa_amet.clicked.connect(self._handle_maa_amet_page)
        self.btn_add_shp.clicked.connect(self._handle_file_import)
        self.btn_add_property.clicked.connect(self._on_add_property_clicked)
        self.btn_remove_property.clicked.connect(self._on_remove_property_clicked)
        self.btn_remove_property_by_id.clicked.connect(self._on_remove_property_by_id_clicked)
        self.btn_generate_search_field.clicked.connect(self._on_generate_search_field_clicked)

        self.btn_open_maa_amet.setObjectName("ConfirmButton")
        self.btn_add_shp.setObjectName("ConfirmButton")
        self.btn_add_property.setObjectName("ConfirmButton")
        self.btn_remove_property.setObjectName("ConfirmButton")
        self.btn_remove_property_by_id.setObjectName("ConfirmButton")
        self.btn_generate_search_field.setObjectName("ConfirmButton")

        self.btn_open_maa_amet.setProperty("variant", ButtonVariant.WARNING)
        self.btn_add_shp.setProperty("variant", ButtonVariant.PRIMARY)
        self.btn_add_property.setProperty("variant", ButtonVariant.SUCCESS)
        self.btn_remove_property.setProperty("variant", ButtonVariant.DANGER)
        self.btn_remove_property_by_id.setProperty("variant", ButtonVariant.DANGER)
        self.btn_generate_search_field.setProperty("variant", ButtonVariant.WARNING)


        btn_row.addWidget(self.btn_open_maa_amet)
        btn_row.addWidget(self.btn_add_shp)
        btn_row.addWidget(self.btn_add_property)
        btn_row.addWidget(self.btn_remove_property)
        btn_row.addWidget(self.btn_remove_property_by_id)
        btn_row.addWidget(self.btn_generate_search_field)
        btn_row.addStretch(1)

        main_layout.addLayout(btn_row)

        # Initial state deferred until widget is shown
        self._apply_geospatial_mode()

    def set_geospatial_mode_active(self, active: bool) -> None:
        self._geospatial_mode_active = bool(active)
        self._apply_geospatial_mode()

    def _apply_geospatial_mode(self) -> None:
        if self._geospatial_mode_active:
            self.btn_open_maa_amet.setEnabled(False)
            tooltip = self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_STATUS_ACTIVE)
            self.btn_open_maa_amet.setToolTip(tooltip)
            self.btn_add_shp.setToolTip(tooltip)
        else:
            self.btn_open_maa_amet.setEnabled(True)
            self.btn_open_maa_amet.setToolTip("")
            self.btn_add_shp.setToolTip("")
        # The add and remove buttons follow the layers in both modes.
        self._update_button_states()

    def _minimize_plugin_window_if_safe(self) -> None:
        self._enter_map_selection_mode()

    def _restore_plugin_window(self) -> None:
        self._exit_map_selection_mode()

    def _get_safe_parent_window(self):
        try:
            w = self.window()
        except RuntimeError as exc:  # this widget was already deleted
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_property_window_failed",
            )
            w = None
        return DialogHelpers.resolve_safe_parent_window(
            w,
            iface_obj=iface,
            module=Module.SETTINGS.value,
            qgis_main_error_event="settings_property_qgis_main_failed",
        )

    def _enter_map_selection_mode(self) -> None:
        parent_window = self._get_safe_parent_window()
        DialogHelpers.enter_map_selection_mode(
            iface_obj=iface,
            parent_window=parent_window,
        )
        if parent_window is not None:
            self._map_action_parent_window = parent_window
            self._restore_parent_after_map_action = True

    def _exit_map_selection_mode(self) -> None:
        if not self._restore_parent_after_map_action:
            return
        parent_window = self._get_safe_parent_window() or self._map_action_parent_window
        DialogHelpers.exit_map_selection_mode(
            iface_obj=iface,
            parent_window=parent_window,
        )
        self._map_action_parent_window = None
        self._restore_parent_after_map_action = False

    def hideEvent(self, event):
        """Clean up when widget is hidden"""
        super().hideEvent(event)
        self._disconnect_layer_signals()

    def showEvent(self, event):
        """Update button states when widget becomes visible"""
        super().showEvent(event)
        self._connect_layer_signals()
        if not self._has_shown_once:
            self._has_shown_once = True
            self._update_button_states()
            self._warn_missing_search_field_if_needed()

    # ---------- Button Handlers ----------
    def _on_remove_property_clicked(self):
        """SignalTest-style delete/action flow.

        User selects features on the MAIN property layer, then chooses action in the same
        dialog used by SignalTest (Archive/Unarchive/Delete).
        """

        main_layer = ActiveLayersHelper.resolve_main_property_layer(dialogs=ModernMessageDialog)
        if not main_layer:
            return

        self._delete_selection_controller = start_remove_selected_flow(
            parent=self,
            main_layer=main_layer,
            translate=self.lang_manager.translate,
            prompt_title=self.lang_manager.translate(TranslationKeys.PROPERTY_BACKEND_ACTION_PROMPT_TITLE),
            on_restore_ui=self._restore_plugin_window,
            on_minimize_ui=self._minimize_plugin_window_if_safe,
            on_flow_finished=self._finish_remove_flow,
        )

    def _finish_remove_flow(self) -> None:
        self._delete_selection_controller = None
        self._invalidate_shp_feature_cache()
        self._restore_plugin_window()

    def _on_remove_property_by_id_clicked(self):
        """Emergency delete-by-id dialog (legacy)."""
        try:
            open_remove_by_id_dialog(self)
        except Exception as exc:  # button callback: nothing may escape
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_property_delete_by_id_failed",
            )

    def _on_add_property_clicked(self):
        """Handle Add property button click"""

        btn_from_map = self.lang_manager.translate(TranslationKeys.SELECT_FROM_MAP)
        btn_by_location = self.lang_manager.translate(TranslationKeys.SELECT_BY_LOCATION_LIST)
        btn_cancel = self.lang_manager.translate(TranslationKeys.CANCEL_BUTTON)

        choice = ModernMessageDialog.ask_choice_modern(
            self.lang_manager.translate(TranslationKeys.ADD_PROPERTY),
            self.lang_manager.translate(TranslationKeys.HOW_SELECT_PROPERTIES),
            buttons=[btn_from_map, btn_by_location, btn_cancel],
            default=btn_by_location,
            cancel=btn_cancel,
            button_variants=[ButtonVariant.PRIMARY, ButtonVariant.SUCCESS, ButtonVariant.WARNING],
        )

        if choice in (None, btn_cancel):
            return

        mode = None
        if choice == btn_by_location:
            mode = PropertyDialogMode.BY_LOCATION
        elif choice == btn_from_map:
            mode = PropertyDialogMode.FROM_MAP

        if mode is not None:
            open_add_property_dialog(self, mode)
            return

        # Unknown choice (future-proof)
        return

    @staticmethod
    def _handle_maa_amet_page():
        """Open the Maa-Amet page for cadastral data; a failed open is shown, not only logged."""
        from ....utils.url_manager import OpenLink, loadWebpage
        url = OpenLink().maa_amet
        if loadWebpage.open_webpage(url):
            return
        lang = LanguageManager()
        ModernMessageDialog.show_warning(
            lang.translate(TranslationKeys.WARNING),
            lang.translate(TranslationKeys.WEB_PAGE_OPEN_FAILED).format(url=url or "-"),
        )

    def _handle_file_import(self):
        """Load property data from a Shapefile through the Property module."""
        result = load_property_layer_from_shp(self)
        if result.success:
            self._invalidate_shp_feature_cache()
            if result.bootstrap_created:
                self._sync_bootstrapped_property_layers()
            self._update_button_states()
        elif result.status == SHPLoadStatus.FAILED:
            ModernMessageDialog.show_warning(
                result.error_title,
                result.error_message,
            )

    @staticmethod
    def _sync_bootstrapped_property_layers() -> None:
        main_name = SettingsService().module_main_layer_name(Module.PROPERTY.value) or ""
        archive_name = SettingsService().module_archive_layer_name(Module.PROPERTY.value) or ""
        if not main_name or not archive_name:
            return
        try:
            from ....dialog import PluginDialog

            dialog = PluginDialog.get_instance() if PluginDialog else None
            settings_module = dialog.settingsModule if dialog else None
            if settings_module is None:
                return
            settings_module.sync_module_layer_dropdown(
                Module.PROPERTY.value,
                main_name,
                kind="main",
                force=True,
            )
            settings_module.sync_module_layer_dropdown(
                Module.PROPERTY.value,
                archive_name,
                kind="archive",
                force=True,
            )
        except Exception as exc:  # cross-view call into the plugin dialog and Settings view, after an import: must not escape
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_property_bootstrap_sync_failed",
            )

    def _on_generate_search_field_clicked(self):
        main_layer = ActiveLayersHelper.resolve_main_property_layer(dialogs=ModernMessageDialog)
        if not main_layer:
            return

        progress = ProgressDialogModern(
            title=self.lang_manager.translate(TranslationKeys.PROPERTY_SEARCH_FIELD_PROGRESS_TITLE),
            maximum=int(main_layer.featureCount() or 0),
            parent=self,
        )
        # The field is written in one edit session and committed as a whole, so it cannot stop halfway.
        progress.cancel_button.hide()
        label = self.lang_manager.translate(TranslationKeys.PROPERTY_SEARCH_FIELD_PROGRESS_LABEL)
        progress.update(value=0, text1=label)
        progress.show()

        def show_progress(done: int, _total: int) -> None:
            progress.update(value=done, text1=label)
            # Repaints only: a click must not start another action while the layer is being edited.
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

        try:
            ok, error, changed_count = PropertySearchFieldService.ensure_search_field(
                main_layer,
                on_progress=show_progress,
            )
        finally:
            progress.close()
        if ok:
            self._update_search_field_button_state()
            ModernMessageDialog.show_info(
                self.lang_manager.translate(TranslationKeys.SUCCESS),
                self.lang_manager.translate(TranslationKeys.PROPERTY_SEARCH_FIELD_CREATED_BODY).format(
                    count=changed_count,
                ),
            )
            return

        ModernMessageDialog.show_warning(
            self.lang_manager.translate(TranslationKeys.ERROR),
            self.lang_manager.translate(TranslationKeys.PROPERTY_SEARCH_FIELD_FAILED_BODY).format(
                error=error or self.lang_manager.translate(TranslationKeys.ERROR),
            ),
        )




    def _update_button_states(self):
        """
        Internal logic that reads layers and applies the enabled/disabled states
        using the pure helper.
        """
        # 1) Discover layers
        main_layer = ActiveLayersHelper.resolve_main_property_layer(dialogs=None)
        shp_layer = MapHelpers.get_layer_by_tag(IMPORT_PROPERTY_TAG)

        main_exists = main_layer is not None
        shp_exists = shp_layer is not None

        # 2) Compute state using helper
        shp_feature_count = self._get_shp_feature_count_cached(shp_layer) if shp_exists else 0

        shp_en, add_en, rem_en = LayerChecker.compute_property_button_states(
            main_exists,
            shp_exists,
            shp_feature_count,
        )

        # 3) Apply to buttons. Geospatial setup has no SHP import of its own, but adding
        # still needs a loaded import layer: the add dialog lists only its features.
        self.btn_add_shp.setEnabled(shp_en and not self._geospatial_mode_active)
        self.btn_add_property.setEnabled(add_en)
        self.btn_add_property.setToolTip(
            "" if add_en else self.lang_manager.translate(TranslationKeys.PROPERTY_ADD_NO_IMPORT_LAYER_TOOLTIP)
        )
        # Primary delete depends on MAIN layer.
        self.btn_remove_property.setEnabled(rem_en)
        self._update_search_field_button_state(main_layer=main_layer)

        # Emergency delete-by-id should stay available.
        self._best_effort_ui_call(
            self.btn_remove_property_by_id.setEnabled,
            True,
            event="settings_property_set_emergency_button_failed",
        )

    @staticmethod
    def _best_effort_ui_call(func, *args, event: str, **kwargs) -> bool:
        """Best-effort Qt widget call: logs a deleted widget and returns explicit success/failure."""
        try:
            func(*args, **kwargs)
            return True
        except RuntimeError as exc:  # the widget was already deleted
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event=event,
            )
            return False

    def _get_shp_feature_count_cached(self, shp_layer) -> int:
        if shp_layer is None:
            self._invalidate_shp_feature_cache()
            return 0

        try:
            layer_id = shp_layer.id()
        except RuntimeError:
            layer_id = None

        now = monotonic()
        cached_id = self._shp_feature_cache.get("layer_id")
        cached_ts = float(self._shp_feature_cache.get("ts") or 0.0)
        cached_count = int(self._shp_feature_cache.get("count") or 0)

        if layer_id and cached_id == layer_id and (now - cached_ts) < 3.0:
            return cached_count

        try:
            count = 0
            for _idx, _feat in enumerate(shp_layer.getFeatures()):
                count += 1
                if count >= 3:
                    break
        except Exception as exc:  # QGIS data provider read: its errors are not known in advance
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_property_shp_feature_count_failed",
            )
            return 0

        self._shp_feature_cache.update({"layer_id": layer_id, "count": count, "ts": now})
        return count

    def _invalidate_shp_feature_cache(self) -> None:
        self._shp_feature_cache.update({"layer_id": None, "count": 0, "ts": 0.0})

    def _connect_layer_signals(self) -> None:
        if self._layer_signals_connected:
            return
        self._layer_signals_connected = SettingsLayerHelper.connect_project_layer_signals(
            project=QgsProject.instance() if QgsProject else None,
            handler=self._on_layers_changed,
            layer_will_be_removed_handler=self._on_layers_changed,
        )

    def _disconnect_layer_signals(self) -> None:
        if not self._layer_signals_connected:
            return
        SettingsLayerHelper.disconnect_project_layer_signals(
            project=QgsProject.instance() if QgsProject else None,
            handler=self._on_layers_changed,
            layer_will_be_removed_handler=self._on_layers_changed,
        )
        self._layer_signals_connected = False

    def _on_layers_changed(self, *args) -> None:
        self._invalidate_shp_feature_cache()
        self._update_button_states()

    def _update_search_field_button_state(self, *, main_layer=None) -> None:
        if main_layer is None:
            main_layer = ActiveLayersHelper.resolve_main_property_layer(dialogs=None)
        has_layer = main_layer is not None
        has_search_field = PropertySearchFieldService.has_search_field(main_layer) if has_layer else False
        self.btn_generate_search_field.setEnabled(has_layer)
        if not has_layer:
            self.btn_generate_search_field.setToolTip(
                self.lang_manager.translate(TranslationKeys.NO_PROPERTY_LAYER_SELECTED)
            )
            return
        if has_search_field:
            self.btn_generate_search_field.setToolTip(
                self.lang_manager.translate(TranslationKeys.PROPERTY_SEARCH_FIELD_EXISTS_TOOLTIP)
            )
        else:
            self.btn_generate_search_field.setToolTip(
                self.lang_manager.translate(TranslationKeys.PROPERTY_SEARCH_FIELD_MISSING_TOOLTIP)
            )

    def _warn_missing_search_field_if_needed(self) -> None:
        main_layer = ActiveLayersHelper.resolve_main_property_layer(dialogs=None)
        if main_layer is None:
            return
        if PropertySearchFieldService.has_search_field(main_layer):
            return
        ModernMessageDialog.show_warning(
            self.lang_manager.translate(TranslationKeys.WARNING),
            self.lang_manager.translate(TranslationKeys.PROPERTY_SEARCH_FIELD_MISSING_BODY),
        )


class LayerChecker:
    @staticmethod
    def compute_property_button_states(main_layer_exists: bool, shp_layer_exists: bool, shp_feature_count: int = 0):
        """
        Return a tuple (shp_enabled, add_prop_enabled, remove_prop_enabled)
        based purely on whether layers exist.
        """
        # Base rule:
        # - SHP import button: always enabled (user can always try to import)
        # - Add property: enabled once SHP import layer exists and has features
        # - Remove property: only if main layer exists
        shp_enabled = True
        add_prop_enabled = shp_layer_exists and (shp_feature_count > 0)
        remove_prop_enabled = main_layer_exists

        return shp_enabled, add_prop_enabled, remove_prop_enabled
