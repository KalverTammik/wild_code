from typing import Optional

from qgis.PyQt.QtCore import QThread
from ..property_service import PropertyDataService
from ....constants.cadastral_fields import Katastriyksus
from ....utils.settings_service import SettingsService
from ....utils.qt_objects import is_usable, is_usable_layer
from ....python.api_client import APIClient
from ....python.GraphQLQueryLoader import GraphQLQueryLoader
from ....languages.language_manager import LanguageManager
from ....languages.translation_keys import TranslationKeys
from ....utils.api_error_handling import user_message
from ....languages.MaaAmetFieldFormater import format_field
from ....ui.messages_helper import ModernMessageDialog
from ....utils.MapTools.MapHelpers import ActiveLayersHelper
from ....utils.MapTools.item_selector_tools import PropertiesSelectors
from ....utils.MapTools.MapSelectionOrchestrator import MapSelectionOrchestrator
from ....constants.module_names import Module
from ....python.workers import FunctionWorker, start_worker
from ....Logs.python_fail_logger import PythonFailLogger
from ....ui.window_state.DialogCoordinator import get_dialog_coordinator
from ....ui.window_state.dialog_helpers import DialogHelpers
from qgis.utils import iface


class PropertyUITools:

    def __init__(self, property_ui, data_service: Optional[PropertyDataService] = None):
        self.property_ui = property_ui
        self._settings = SettingsService()
        self._connection_thread: Optional[QThread] = None
        self._connection_worker: Optional[FunctionWorker] = None
        self._data_service = data_service or PropertyDataService()
        self.lang_manager = LanguageManager()
        self._selection_orchestrator = MapSelectionOrchestrator(parent=property_ui)
        self._lookup_thread: Optional[QThread] = None
        self._lookup_worker: Optional[FunctionWorker] = None
        # Every related-records request and every search lookup gets its own number. A
        # response is shown only while its number is the newest one, so a slow answer for
        # an earlier map pick can never fill the tree of the property picked after it.
        self._connection_request_id = 0
        self._connection_cadastral: Optional[str] = None
        self._lookup_request_id = 0

    def _t(self, key: str) -> str:
        return self.lang_manager.translate(key)

    def _get_active_ui(self):
        return self.property_ui if is_usable(self.property_ui) else None

    @staticmethod
    def _minimize_for_map_pick(ui) -> None:
        """The plugin window steps aside while the user picks a property on the map, as in the other modules."""
        DialogHelpers.enter_map_selection_mode(iface_obj=iface, parent_window=ui.window())

    @staticmethod
    def _restore_after_map_pick(ui) -> None:
        DialogHelpers.exit_map_selection_mode(iface_obj=iface, parent_window=ui.window(), bring_front=False)

    def _current_token(self) -> int | None:
        ui = self._get_active_ui()
        if ui is None:
            return None
        return ui._active_token

    def _is_token_active(self, token: int | None) -> bool:
        if token is None:
            return True
        ui = self._get_active_ui()
        if ui is None:
            return False
        try:
            return bool(ui.is_token_active(token))
        except RuntimeError:  # owner already deleted
            return False


    def select_property_from_map(self):
        """Activate map selection tool for property selection."""
        ui = self._get_active_ui()
        if not ui:
            return
        active_layer = ActiveLayersHelper.resolve_main_property_layer(dialogs=ModernMessageDialog)
        if not active_layer:
            PythonFailLogger.log(
                "property_layer_missing",
                module=Module.PROPERTY.value,
                message="Active property layer not found when selecting from map",
            )
            return

        started = self._selection_orchestrator.start_selection_for_layer(
            active_layer,
            on_selected=self._handle_property_layer_selection,
            min_selected=1,
            max_selected=None,
            on_abandoned=self._handle_property_selection_abandoned,
        )
        if started:
            self._minimize_for_map_pick(ui)


    def _handle_property_selection_abandoned(self) -> None:
        # The window was minimised for the pick; ending it without a property brings it back.
        ui = self._get_active_ui()
        if not ui:
            return
        self._restore_after_map_pick(ui)
        self.bring_dialog_to_front(ui)

    def _handle_property_layer_selection(self, active_layer, _features):
        ui = self._get_active_ui()
        if not ui:
            return
        # A map pick replaces any search lookup still on its way.
        self._lookup_request_id += 1
        try:
            self.update_property_display(active_layer)
        finally:
            self._restore_after_map_pick(ui)
            self.bring_dialog_to_front(ui)

    @staticmethod
    def bring_dialog_to_front(widget) -> None:
        """Best-effort attempt to bring the widget's top-level window to the foreground."""
        if widget is None:
            return
        try:
            main_dialog = widget.window()
            if not main_dialog:
                return
            coordinator = get_dialog_coordinator(iface)
            coordinator.bring_to_front(main_dialog)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_bring_dialog_to_front_failed",
            )

    def update_property_display(self, active_layer, *, trigger_connections: bool = True):
        """Update the UI labels with the selected property data."""
        ui = self._get_active_ui()
        if not ui:
            return
        card = ui.property_summary_card

        if not is_usable_layer(active_layer):
            PythonFailLogger.log(
                "property_layer_invalid",
                module=Module.PROPERTY.value,
                message="Active layer invalid or deleted",
            )
            return

        features = active_layer.selectedFeatures()
        if not features:
            return  # No selection
        feature = features[0]  # Use the first (and assumed only) selected feature
        try:
            cadastral_value = self._fill_summary_card(card, feature)
        except Exception as e:
            PythonFailLogger.log_exception(
                e,
                module=Module.PROPERTY.value,
                event="property_display_error",
            )
            return
        if trigger_connections:
            self._load_property_connections(cadastral_value)

    def _fill_summary_card(self, card, feature) -> Optional[str]:
        """Write the feature's cadastral data into the summary card; returns its tunnus, if any."""
        katastritunnus = feature.attribute(Katastriyksus.tunnus)
        cadastral_value = str(katastritunnus) if self._is_not_null(katastritunnus) else None
        card.lbl_katastritunnus_value.setText(format_field(Katastriyksus.tunnus, katastritunnus))

        card.lbl_address_value.setText(self._address_text(feature))

        card.lbl_area_value.setText(
            format_field(Katastriyksus.pindala, feature.attribute(Katastriyksus.pindala)))

        # Sihtotstarve: 3 separate labels, each hidden when its value is NULL.
        siht_fields = (Katastriyksus.siht1, Katastriyksus.siht2, Katastriyksus.siht3)
        share_fields = (Katastriyksus.so_prts1, Katastriyksus.so_prts2, Katastriyksus.so_prts3)
        siht_values = [feature.attribute(field) for field in siht_fields]
        share_values = [feature.attribute(field) for field in share_fields]
        siht_widgets = (
            (card.lbl_siht1_label, card.lbl_siht1_value),
            (card.lbl_siht2_label, card.lbl_siht2_value),
            (card.lbl_siht3_label, card.lbl_siht3_value),
        )
        for (label_widget, value_widget), siht_field, siht_value, share_field, share_value in zip(
                siht_widgets, siht_fields, siht_values, share_fields, share_values):
            self._update_siht_label(label_widget, value_widget, siht_field, siht_value, share_field, share_value)

        # Registration date, modification date and property registry number.
        for field, value_widget in (
                (Katastriyksus.registr, card.lbl_registr_value),
                (Katastriyksus.muudet, card.lbl_muudet_value),
                (Katastriyksus.kinnistu, card.lbl_kinnistu_value)):
            value_widget.setText(format_field(field, feature.attribute(field)))

        return cadastral_value

    def _address_text(self, feature) -> str:
        parts = [
            str(value)
            for value in (feature.attribute(Katastriyksus.l_aadress),
                          feature.attribute(Katastriyksus.ay_nimi),
                          feature.attribute(Katastriyksus.mk_nimi))
            if self._is_not_null(value)
        ]
        return ", ".join(parts) if parts else "..."

    @staticmethod
    def _is_not_null(value):
        return (
            value is not None
            and str(value).strip()
            and str(value).upper() != 'NULL'
        )

    @staticmethod
    def _update_siht_label(label_widget, value_widget, field_name, field_value, percentage_field, percentage_value):
        formatted_value = format_field(field_name, field_value)
        if formatted_value == '---':
            label_widget.hide()
            value_widget.hide()
            return

        percentage_text = format_field(percentage_field, percentage_value)
        suffix = f" {percentage_text}" if percentage_text != '---' else ""
        value_widget.setText(f"{formatted_value}{suffix}")
        label_widget.show()
        value_widget.show()

    def _load_property_connections(self, cadastral_number: Optional[str]):
        ui = self._get_active_ui()
        if not ui:
            return
        tree_widget = ui.tree_section
        if not tree_widget:
            return

        self._connection_request_id += 1
        request_id = self._connection_request_id
        self._connection_cadastral = cadastral_number or None

        if not cadastral_number:
            tree_widget.show_message(
                self._t(TranslationKeys.PROPERTY_NOT_SELECTED)
            )
            return

        tree_widget.show_loading()
        token = self._current_token()

        worker = FunctionWorker(self._data_service.build_connections_for_cadastral, cadastral_number)

        # eeldus: FunctionWorker.finished emiteerib payload (nt dict)
        worker.finished.connect(
            lambda payload, tok=token, req=request_id, num=cadastral_number: self.handle_success(
                payload, tok, request_id=req, cadastral_number=num)
        )

        # eeldus: FunctionWorker.error emiteerib error_message (str)
        worker.error.connect(
            lambda error_message, tok=token, req=request_id, num=cadastral_number: self.handle_error(
                error_message, tok, request_id=req, cadastral_number=num
            )
        )

        thread = start_worker(worker)
        self._connection_thread = thread
        self._connection_worker = worker

        # kui see konkreetne thread lõpetab, siis puhastame viited
        thread.finished.connect(lambda t=thread, w=worker: self.cleanup(t, w))

    def open_property_from_search(self, item_id: str):
        ui = self._get_active_ui()
        if ui and ui.tree_section:
            ui.tree_section.show_loading()

        token = self._current_token()
        self._lookup_request_id += 1
        request_id = self._lookup_request_id
        # Until the lookup answers, no older related-records answer may fill the tree.
        self._connection_request_id += 1

        worker = FunctionWorker(self._fetch_property_payload, item_id)
        worker.finished.connect(
            lambda payload, tok=token, req=request_id: self._handle_property_lookup_success(
                payload, tok, request_id=req)
        )
        worker.error.connect(
            lambda message, tok=token, req=request_id: self._handle_property_lookup_error(
                message, tok, request_id=req)
        )

        self._lookup_worker = worker
        self._lookup_thread = start_worker(worker, on_thread_finished=self._clear_lookup_worker_refs)

    def _fetch_property_payload(self, item_id: str):
        query = GraphQLQueryLoader().load_query_by_module(
            Module.PROPERTY.value,
            "cadastralNumber_by_id.graphql",
        )
        variables = {"id": item_id}
        response = APIClient().send_query(query, variables, return_raw=True) or {}
        property_data = (
            response.get("data", {}).get("property")
            or response.get("property")
            or {}
        )
        if not property_data:
            raise RuntimeError(self._t(TranslationKeys.PROPERTY_NOT_FOUND))
        return property_data

    def _is_lookup_current(self, request_id: Optional[int]) -> bool:
        return request_id is None or request_id == self._lookup_request_id

    def _is_connection_request_current(self, request_id: Optional[int], cadastral_number) -> bool:
        if request_id is None:
            return True
        if request_id != self._connection_request_id:
            return False
        return cadastral_number is None or cadastral_number == self._connection_cadastral

    def _handle_property_lookup_success(self, payload: dict, token: int | None, *,
                                        request_id: Optional[int] = None):
        if not self._is_token_active(token) or not self._is_lookup_current(request_id):
            return

        not_found_message = self._t(TranslationKeys.PROPERTY_NOT_FOUND)
        missing_on_layer_message = self._t(TranslationKeys.PROPERTY_MISSING_ON_LAYER)

        cadastral_number = payload.get("cadastralUnitNumber")
        if not cadastral_number:
            self._show_tree_message(not_found_message)
            self._show_property_not_found_in_header()
            return

        active_layer = PropertiesSelectors.show_connected_properties_on_map([cadastral_number], Module.PROPERTY.value)

        if active_layer:
            if is_usable_layer(active_layer):
                selected = []
                try:
                    selected = active_layer.selectedFeatures() or []
                except Exception as exc:
                    PythonFailLogger.log_exception(
                        exc,
                        module=Module.PROPERTY.value,
                        event="property_layer_selected_features_failed",
                    )
                    selected = []
                if selected:
                    self.update_property_display(active_layer, trigger_connections=False)
                else:
                    self._show_tree_message(missing_on_layer_message)
                    self._show_property_not_found_in_header()
            else:
                PythonFailLogger.log(
                    "property_layer_invalid",
                    module=Module.PROPERTY.value,
                    message="Layer invalid after search map lookup",
                    extra={"cadastral": cadastral_number},
                )
                self._show_tree_message(missing_on_layer_message)
                self._show_property_not_found_in_header()
        else:
            self._show_tree_message(missing_on_layer_message)
            self._show_property_not_found_in_header()

        self._load_property_connections(cadastral_number)

    def _handle_property_lookup_error(self, message: str, token: int | None, *,
                                      request_id: Optional[int] = None):
        if not self._is_token_active(token) or not self._is_lookup_current(request_id):
            return
        friendly = user_message(message) or self._t(TranslationKeys.PROPERTY_NOT_FOUND)
        self._show_tree_message(friendly)
        self._show_property_not_found_in_header()



    def _show_tree_message(self, message: str):
        ui = self._get_active_ui()
        tree_widget = ui.tree_section if ui else None
        if is_usable(tree_widget):
            tree_widget.show_message(message)

    def _show_property_not_found_in_header(self) -> None:
        ui = self._get_active_ui()
        if not ui:
            return
        card = ui.property_summary_card
        try:
            if not all(
                is_usable(widget)
                for widget in (
                    card.lbl_katastritunnus_value,
                    card.lbl_kinnistu_value,
                    card.lbl_address_value,
                    card.lbl_area_value,
                    card.lbl_siht1_value,
                    card.lbl_siht2_value,
                    card.lbl_siht3_value,
                    card.lbl_registr_value,
                    card.lbl_muudet_value,
                )
            ):
                return
            card.lbl_katastritunnus_value.setText(
                self._t(TranslationKeys.PROPERTY_NOT_FOUND_ON_LAYER)
            )
            card.lbl_kinnistu_value.setText("—")
            card.lbl_address_value.setText("—")
            card.lbl_area_value.setText("—")
            card.lbl_siht1_value.setText("—")
            card.lbl_siht2_value.setText("—")
            card.lbl_siht3_value.setText("—")
            card.lbl_registr_value.setText("—")
            card.lbl_muudet_value.setText("—")
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_header_not_found_update_failed",
            )

    def _clear_lookup_worker_refs(self):
        self._lookup_worker = None
        self._lookup_thread = None

    def handle_success(self, payload: dict, token: int | None, *,
                       request_id: Optional[int] = None, cadastral_number: Optional[str] = None):
        """Käsitle õnnestunud ühenduse laadimise tulemust."""
        if not self._is_token_active(token):
            return
        if not self._is_connection_request_current(request_id, cadastral_number):
            PythonFailLogger.log(
                "property_connections_stale_ignored",
                module=Module.PROPERTY.value,
                extra={"request_id": request_id, "cadastral": cadastral_number},
            )
            return

        ui = self._get_active_ui()
        tree_widget = ui.tree_section if ui else None
        if not is_usable(tree_widget):
            return
        entries = payload.get("entries", [])
        message = payload.get("message")

        if message:
            tree_widget.show_message(message)
        elif entries:
            tree_widget.load_connections(entries)
        else:
            tree_widget.show_message(
                self._t(TranslationKeys.PROPERTY_TREE_NO_CONNECTIONS)
            )

    def handle_error(self, error_message: str, token: int | None, *,
                     request_id: Optional[int] = None, cadastral_number: Optional[str] = None):
        """Käsitle veaolukorda ühenduse laadimisel."""
        if not self._is_token_active(token):
            return
        if not self._is_connection_request_current(request_id, cadastral_number):
            return

        PythonFailLogger.log(
            "property_connections_error",
            module=Module.PROPERTY.value,
            message=error_message,
            extra={"token": token},
        )

        ui = self._get_active_ui()
        tree_widget = ui.tree_section if ui else None
        if not is_usable(tree_widget):
            return

        error_text = user_message(error_message) or self._t(TranslationKeys.PROPERTY_CONNECTIONS_LOAD_FAILED_REASON)
        tree_widget.show_message(
            self._t(TranslationKeys.PROPERTY_CONNECTIONS_LOAD_ERROR).format(error=error_text)
        )

    def cleanup(self, thread, worker):
        """Puhasta viited aktiivsele workerile/threadile, kui just see eksemplar lõpetas."""
        if self._connection_worker is worker:
            self._connection_worker = None
        if self._connection_thread is thread:
            self._connection_thread = None
