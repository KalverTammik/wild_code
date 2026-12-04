
from qgis.PyQt.QtWidgets import QWidget, QVBoxLayout, QScrollArea, QFrame, QHBoxLayout, QPushButton
from qgis.PyQt.QtCore import QTimer
from ...utils.auth.user_utils import UserUtils
from ...ui.theme_manager import ThemeManager
from ...utils.settings_logic import SettingsLogic
from ...constants.file_paths import QssPaths
from ...constants.module_icons import IconNames
from ...constants.button_props import ButtonVariant
from .settings_user_fetch_service import SettingsUserFetchService
from .settings_card_factory import SettingsCardFactory
from .settings_card_build_service import SettingsCardBuildService
from .cards.SettingsUserCard import UserSettingsCard
from .cards.SettingsProjectBaseLayersCard import SettingsProjectBaseLayersCard
from .cards.SettingsBaseCard import SettingsBaseCard
from .cards.SettingsPropertyManagement import PropertyManagementUI
from ...constants.module_names import Module
from ...languages.translation_keys import TranslationKeys
from ...ui.theme_manager import styleExtras, ThemeShadowColors
from ...ui.messages_helper import ModernMessageDialog
from ...ui.map_canvas_panel import MapCanvasPanel
from ...utils.SessionManager import SessionManager
from ...utils.api_error_handling import ApiErrorKind, parse_tagged_message
from ...Logs.switch_logger import SwitchLogger
from ...Logs.python_fail_logger import PythonFailLogger
from ...ui.mixins.token_mixin import TokenMixin
from ...module_manager import ModuleManager
from .scroll_helper import SettingsScrollHelper



from ...languages.language_manager import LanguageManager


class SettingsModule(TokenMixin, QWidget):
    """
    This module supports dynamic theme switching via ThemeManager.apply_module_style.
    Call retheme_settings() to re-apply QSS after a theme change.
    """

    def __init__(
            self,
        ):
        QWidget.__init__(self)
        TokenMixin.__init__(self)

        self.name = Module.SETTINGS.name

        self.lang_manager = LanguageManager()
        # Logic layer
        self.logic = SettingsLogic()
        self._cards = []
        self._pending_changes = False
        # Global footer controls
        self._footer_frame = None
        self._footer_confirm = None
        # Modules available for module-specific cards
        self._module_cards = {}
        self._project_base_layers_card = None
        self._allowed_modules = []
        self._can_create_property = False
        # The property management widget whose propertyLayersCreated is connected to this view.
        self._property_management_widget: PropertyManagementUI | None = None
        self._user_fetch_thread = None
        self._user_fetch_worker = None
        self._user_fetch_token = None
        self._pending_focus_module = None
        self.user_payload = None
        self.setup_ui()
        # Centralized theming
        self.retheme_settings()

    def _log_settings_exception(self, exc, event: str) -> None:
        PythonFailLogger.log_exception(
            exc,
            module=Module.SETTINGS.value,
            event=event,
        )

    def setup_ui(self):
        root = QVBoxLayout(self)
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.cards_container = QWidget(self)
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(6, 6, 6, 6)
        self.cards_layout.setSpacing(6)
        self.cards_layout.addStretch(1)
        self.scroll_area.setWidget(self.cards_container)
        root.addWidget(self.scroll_area)

        # Add one User card first
        user_card = self._build_user_setup_card(payload=self.user_payload)
        self._cards.append(user_card)
        self.cards_layout.insertWidget(0, user_card)

        self._project_base_layers_card = SettingsProjectBaseLayersCard(self.lang_manager)
        self._project_base_layers_card.pendingChanged.connect(self._update_dirty_state)
        self._project_base_layers_card.geospatialModeChanged.connect(self._on_geospatial_mode_changed)
        self._cards.append(self._project_base_layers_card)
        self.cards_layout.insertWidget(1, self._project_base_layers_card)

        # Footer with shared confirm button
        self._footer_frame = QFrame(self)
        self._footer_frame.setObjectName("SetupCard")
        footer_layout = QHBoxLayout(self._footer_frame)
        footer_layout.setContentsMargins(2, 4, 2, 4)
        footer_layout.setSpacing(10)


        styleExtras.apply_chip_shadow(
            self._footer_frame,
            blur_radius=5,
            x_offset=1,
            y_offset=1,
            color=ThemeShadowColors.RED,
            alpha_level='medium'
        )
        footer_layout.addStretch(1)

        self._footer_confirm = QPushButton(
            self.lang_manager.translate(TranslationKeys.CONFIRM),
            self._footer_frame
        )
        self._footer_confirm.setObjectName("ConfirmButton")
        self._footer_confirm.setProperty("variant", ButtonVariant.PRIMARY)
        self._footer_confirm.setVisible(False)
        self._footer_confirm.setEnabled(False)
        self._footer_confirm.clicked.connect(self.apply_pending_changes)
        footer_layout.addWidget(self._footer_confirm, 0)

        root.addWidget(self._footer_frame)
        self._footer_frame.setVisible(False)

    def _build_user_setup_card(self, payload=None) -> QWidget:
        card = UserSettingsCard(self.lang_manager, payload)
        card.setObjectName("SetupCard")
        card.setProperty("cardTone", "user")
        card.preferredModuleChanged.connect(self._user_preferred_module_changed)
        card.mapOverlayChanged.connect(self._user_map_overlay_changed)
        card.mapSearchChanged.connect(self._user_map_search_changed)

        self._user_card = card
        return card

    def _generate_module_card(self, module_name: str) -> QWidget:
        return SettingsCardFactory.create_module_card(
            lang_manager=self.lang_manager,
            module_name=module_name,
            logic=self.logic,
            on_pending_changed=self._update_dirty_state,
        )

    def sync_module_layer_dropdown(
        self,
        module_key: str,
        layer_name: str,
        *,
        kind: str,
        force: bool = True,
    ) -> bool:
        """Update a module card's main/archive picker to match persisted settings."""

        key = (module_key or "").strip().lower()
        if not key or kind not in ("main", "archive"):
            return False

        for card in (self._module_cards or {}).values():
            if card.module_key != key:
                continue
            try:
                if kind == "archive":
                    return bool(card.sync_archive_layer_selection(layer_name, force=force))
                return bool(card.sync_main_layer_selection(layer_name, force=force))
            except Exception as exc:  # entry for other modules' flows; the card resolves QGIS layers
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.SETTINGS.value,
                    event="settings_module_layer_dropdown_sync_failed",
                    extra={"module_key": key, "kind": kind, "layer": layer_name},
                )
                return False

        return False

    def module_card(self, module_key: str) -> QWidget | None:
        """The settings card of a module (key matched case-insensitively), or None while it is not built."""
        key = str(module_key or "").strip().lower()
        if not key:
            return None
        for name, card in self._module_cards.items():
            if str(name).strip().lower() == key:
                return card
        return None

    def activate(self):
        """Activates the Settings UI with fresh user data."""
        if not SessionManager.is_session_valid():
            SessionManager.request_login(
                parent=self.window(), reason="settings_activate", user_initiated=True
            )
            return
        self.mark_activated(self._active_token)
        if self._project_base_layers_card is not None:
            self._project_base_layers_card.on_settings_activate()
        # A card may have changed while Settings was hidden (e.g. a flow syncing a layer); show its real state.
        self._update_dirty_state()
        self._refresh_user_info()

    def _refresh_user_info(self):
        if self._user_fetch_thread is not None:
            self._cancel_user_fetch_worker()

        self._user_fetch_token = self._active_token
        self._user_fetch_worker, self._user_fetch_thread = SettingsUserFetchService.start_user_fetch(
            on_success=self._handle_user_worker_success,
            on_error=self._handle_user_worker_error,
            on_finished=self._clear_user_worker_refs,
        )

    def _handle_user_worker_success(self, payload):
        if not self.is_token_active(self._user_fetch_token):
            return
        self._on_user_payload_ready(payload or {})

    def _handle_user_worker_error(self, message):
        if not self.is_token_active(self._user_fetch_token):
            return
        message_text = str(message or "")
        PythonFailLogger.log_exception(
            Exception(message_text),
            module=Module.SETTINGS.value,
            event="settings_user_fetch_failed",
        )
        if not SessionManager.is_session_valid() or self._is_session_error_message(message_text):
            if SessionManager.is_session_valid():
                SessionManager.invalidate_session(reason="settings_user_fetch_failed")
            else:
                SessionManager.request_login(parent=self.window(), reason="settings_user_fetch_failed")
            return
        self._on_user_payload_ready({})

    @staticmethod
    def _is_session_error_message(message: str) -> bool:
        """Read the error's own kind; the visible text is translated and cannot be matched."""
        return parse_tagged_message(message)[0] == ApiErrorKind.AUTH


    def _on_user_payload_ready(self, payload: dict):
        user_data = payload or {}
        self.user_payload = user_data

        self._update_user_header(user_data)

        abilities = UserUtils.parse_abilities(user_data.get("abilities", []))

        _, can_create_property = UserUtils.has_property_rights(user_data)
        self._can_create_property = bool(can_create_property)

        subjects = UserUtils.abilities_to_subjects(abilities)

        access_map = self.logic.get_module_access_from_abilities(subjects)

        # Ensure task-backed frontend modules always have settings cards when registered.
        forced_setting_modules = [
            Module.WORKS.value.capitalize(),
            Module.ASBUILT.value.capitalize(),
        ]
        module_manager = ModuleManager()
        for module_name in forced_setting_modules:
            if module_name.lower() in module_manager.modules:
                access_map[module_name] = True

        self._user_card.build_and_set_access_controls(access_map)

        self.update_permissions = self.logic.get_module_update_permissions(subjects)
        allowed_modules = [name for name, allowed in access_map.items() if allowed]
        self._allowed_modules = list(allowed_modules)

        self._ensure_original_settings_loaded()
        preferred_module = self.logic.get_original_preferred()
        self._user_card.set_preferred(preferred_module)
        self._user_card.set_map_overlay_enabled(self.logic.get_original_map_overlay_enabled())
        self._user_card.set_map_search_enabled(self.logic.get_original_map_search_enabled())

        self._ensure_module_cards(allowed_modules=allowed_modules)
        self._sync_property_management_card()
        self._resolve_pending_focus()

    def request_focus_module(self, module_key: str | None) -> None:
        key = (module_key or "").strip().lower()
        if not key:
            return
        self._pending_focus_module = key
        self._resolve_pending_focus()

    def _resolve_pending_focus(self) -> None:
        target_key = (self._pending_focus_module or "").strip().lower()
        if not target_key or not self.is_token_active(None):
            return

        if self.module_card(target_key) is None:
            return

        self._pending_focus_module = None

        def _focus() -> None:
            if not self.is_token_active(None):
                return
            try:
                self.cards_container.updateGeometry()
                self.cards_container.adjustSize()
                self.scroll_area.widget().updateGeometry()
                self.scroll_area.widget().adjustSize()
            except RuntimeError:
                pass
            SettingsScrollHelper.scroll_to_module(self, target_key, scroll_area=self.scroll_area)

        QTimer.singleShot(0, _focus)

    def _update_user_header(self, user_data: dict):
        dash = self.lang_manager.translate(TranslationKeys.SETTINGS_UTILS_DASH)
        header = UserUtils.extract_user_header(user_data, dash)
        self._user_card.lbl_name.setText(header["full_name"])
        self._user_card.lbl_email.setText(header["email"])
        roles = UserUtils.get_roles_list(user_data.get("roles"))
        roles_text = ", ".join(roles) if roles else dash
        self._user_card.lbl_roles.setText(roles_text)

    def _ensure_original_settings_loaded(self):
        self.logic.load_original_settings()
        self._set_dirty(False)

    def _ensure_module_cards(self, *, allowed_modules):
        allowed = [name for name in (allowed_modules or []) if name]
        target = set(allowed)

        # Remove disallowed cards
        for name, card in list(self._module_cards.items()):
            if name not in target:
                SettingsCardBuildService.dispose_card(
                    card=card,
                    cards_layout=self.cards_layout,
                    on_pending_changed=self._update_dirty_state,
                    log_error=self._log_settings_exception,
                )
                del self._module_cards[name]

        created_cards = SettingsCardBuildService.build_missing_cards(
            allowed_modules=allowed,
            module_cards=self._module_cards,
            cards_container=self.cards_container,
            cards_layout=self.cards_layout,
            create_card=self._generate_module_card,
            activate_card=lambda card: card.on_settings_activate(),
            profile_log=lambda event_name, extra: SwitchLogger.log(
                event_name,
                module=Module.SETTINGS.value,
                extra=extra,
            ),
            log_error=self._log_settings_exception,
        )
        created_card_ids = {id(card) for card in (created_cards or [])}
        existing_allowed_cards = [
            self._module_cards[name]
            for name in allowed
            if name in self._module_cards and id(self._module_cards[name]) not in created_card_ids
        ]
        SettingsCardBuildService.activate_cards_with_profile(
            created_cards=existing_allowed_cards,
            activate_card=lambda card: card.on_settings_activate(),
            profile_log=lambda event_name, extra: SwitchLogger.log(
                event_name,
                module=Module.SETTINGS.value,
                extra={**extra, "refresh_existing": True},
            ),
            log_error=self._log_settings_exception,
        )

        # Rebuild cards list: user card first, then project card, then current module cards
        self._cards = [self._user_card]
        if self._project_base_layers_card is not None:
            self._cards.append(self._project_base_layers_card)
        self._cards.extend(self._module_cards.values())

        if self._project_base_layers_card is not None:
            self._on_geospatial_mode_changed(self._project_base_layers_card._pend_setup_mode == self._project_base_layers_card.SETUP_MODE_GEOSPATIAL)
        self._sync_property_management_card()
        # Activation may keep or reload card state and _on_user_payload_ready just cleared the footer:
        # recompute it from the cards now instead of waiting for their deferred pendingChanged.
        self._update_dirty_state()

    def _clear_user_worker_refs(self):
        self._user_fetch_thread = None
        self._user_fetch_worker = None


    def _cancel_user_fetch_worker(self, invalidate_request: bool = False):
        if invalidate_request:
            self.bump_token()
        SettingsUserFetchService.cancel_user_fetch(
            worker=self._user_fetch_worker,
            thread=self._user_fetch_thread,
            on_success=self._handle_user_worker_success,
            on_error=self._handle_user_worker_error,
            log_error=self._log_settings_exception,
        )
        self._user_fetch_worker = None
        self._user_fetch_thread = None

    def deactivate(self):
        self.mark_deactivated(bump_token=True)
        self._cancel_user_fetch_worker(invalidate_request=False)
        if self._project_base_layers_card is not None:
            try:
                self._project_base_layers_card.on_settings_deactivate()
            except Exception as exc:  # module lifecycle: one card must not stop the others
                self._log_settings_exception(exc, "settings_project_base_layers_deactivate_failed")

        # Deactivate module cards to free memory
        for card in self._module_cards.values():
            try:
                card.on_settings_deactivate()
            except Exception as exc:  # module lifecycle: one card must not stop the others
                self._log_settings_exception(exc, "settings_card_deactivate_failed")

    def get_widget(self):
        """Return self as the widget for module system compatibility."""
        return self

    def retheme(self) -> None:
        self.retheme_settings()

    def retheme_settings(self):
        SwitchLogger.log(
            "settings_retheme_start",
            module=Module.SETTINGS.value,
            extra={
                "theme": ThemeManager.effective_theme(),
                "cards": len(self._cards or []),
            },
        )
        ThemeManager.apply_module_style(self)

        # Re-theme all existing cards through their own hooks so child controls
        # like combo boxes, checkboxes, and nested settings widgets can refresh.
        for card in self._cards:
            card.retheme()
            SwitchLogger.log(
                "settings_retheme_card",
                module=Module.SETTINGS.value,
                extra={
                    "card": type(card).__name__,
                    "tone": str(card.property("cardTone") or ""),
                    "stylesheet_len": len(card.styleSheet() or ""),
                },
            )
        if self._footer_frame is not None:
            ThemeManager.apply_module_style(self._footer_frame, [QssPaths.SETUP_CARD])
        SwitchLogger.log(
            "settings_retheme_done",
            module=Module.SETTINGS.value,
            extra={"theme": ThemeManager.effective_theme()},
        )


    # --- Handling unsaved changes ---
    def apply_pending_changes(self) -> bool:
        """Save every card and the user settings; True when all of them were saved.

        Each card saves on its own. A card whose save fails stays pending (its saved
        values are not replaced), the others become clean, and one warning names the
        failed cards. Also the Confirm button slot: nothing may escape from here.
        """
        failed: list[str] = []
        try:
            cards = []
            if self._project_base_layers_card is not None:
                cards.append(self._project_base_layers_card)
            cards.extend(self._module_cards.values())
            for card in cards:
                if not self._apply_card(card):
                    failed.append(self._card_label(card))
            if not self._apply_user_settings():
                failed.append(self._card_label(self._user_card))
            self._sync_map_overlay_after_apply()
        except Exception as exc:  # Confirm button slot: nothing may escape
            self._log_settings_exception(exc, "settings_apply_failed")
            failed.append(self.lang_manager.translate(TranslationKeys.SETTINGS_BASE_CARD_TEXT))

        self._update_dirty_state()
        if failed:
            self._show_apply_failed(failed)
            return False
        return True

    def _apply_card(self, card) -> bool:
        try:
            return card.apply() is not False
        except Exception as exc:  # card save boundary (settings/project writes): one card must not stop the others
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_card_apply_failed",
                extra={"card": type(card).__name__},
            )
            return False

    def _apply_user_settings(self) -> bool:
        try:
            return self.logic.apply_pending_changes() is not False
        except Exception as exc:  # settings write boundary: the storage errors are not known in advance
            self._log_settings_exception(exc, "settings_user_apply_failed")
            return False

    def _sync_map_overlay_after_apply(self) -> None:
        try:
            self._sync_map_overlay_from_settings()
        except Exception as exc:  # QGIS map canvas panel: its errors are not known in advance
            self._log_settings_exception(exc, "settings_map_overlay_sync_failed")

    @staticmethod
    def _card_label(card: SettingsBaseCard) -> str:
        return str(card.card_title() or type(card).__name__)

    def _show_apply_failed(self, failed: list[str]) -> None:
        try:
            cards_text = "\n".join(f"• {name}" for name in dict.fromkeys(failed))
            ModernMessageDialog.show_warning(
                self.lang_manager.translate(TranslationKeys.SETTINGS_APPLY_FAILED_TITLE),
                self.lang_manager.translate(TranslationKeys.SETTINGS_APPLY_FAILED_BODY).format(cards=cards_text),
                parent=self,
            )
        except Exception as exc:  # runs inside the Confirm slot: a failed warning must not abort QGIS
            self._log_settings_exception(exc, "settings_apply_failed_warning_failed")

    def revert_pending_changes(self):
        self.logic.revert_pending_changes()
        self._user_card.revert(self.logic.get_original_preferred())
        self._user_card.revert_map_overlay(self.logic.get_original_map_overlay_enabled())
        self._user_card.revert_map_search(self.logic.get_original_map_search_enabled())
        if self._project_base_layers_card is not None:
            self._project_base_layers_card.revert()
        for card in self._module_cards.values():
            card.revert()
        self._set_dirty(False)

    def _user_preferred_module_changed(self, module_name):
        """Signal handler from SettingsUserCard when preferred module checkbox selection changes."""
        # module_name can be a string or None (cleared selection -> Welcome page)
        self.logic.set_user_preferred_module(module_name)
        self._update_dirty_state()

    def _user_map_overlay_changed(self, enabled: bool):
        self.logic.set_map_overlay_enabled(bool(enabled))
        self._update_dirty_state()

    def _user_map_search_changed(self, enabled: bool):
        self.logic.set_map_search_enabled(bool(enabled))
        self._update_dirty_state()

    def _sync_map_overlay_from_settings(self) -> None:
        MapCanvasPanel.sync(search=bool(self.logic.get_original_map_search_enabled()),
                            actions_on=bool(self.logic.get_original_map_overlay_enabled()))

    def _update_dirty_state(self):
        """Show the footer from the view's real unsaved state (one source: has_unsaved_changes)."""
        self._set_dirty(self.has_unsaved_changes())

    def _on_geospatial_mode_changed(self, active: bool) -> None:
        for card in self._module_cards.values():
            card.set_geospatial_mode_active(bool(active))

    def _sync_property_management_card(self) -> None:
        card = self.module_card(Module.PROPERTY.value)
        if card is None:
            return
        card.set_property_management_available(bool(self._can_create_property))
        # The property card builds its management widget only while the user may manage properties,
        # and rebuilds it after the right is taken away and given back: connect each new one once.
        widget = card.property_management_widget()
        if widget is None or widget is self._property_management_widget:
            return
        widget.propertyLayersCreated.connect(self._on_property_layers_created)
        self._property_management_widget = widget

    def _on_property_layers_created(self, main_name: str, archive_name: str) -> None:
        """Show the property layers a Shapefile import just created in the property card's pickers."""
        self.sync_module_layer_dropdown(Module.PROPERTY.value, main_name, kind="main", force=True)
        self.sync_module_layer_dropdown(Module.PROPERTY.value, archive_name, kind="archive", force=True)

    def _set_dirty(self, dirty: bool):
        self._pending_changes = bool(dirty)
        if self._footer_confirm is not None:
            self._footer_frame.setVisible(self._pending_changes)
            self._footer_confirm.setVisible(self._pending_changes)
            self._footer_confirm.setEnabled(self._pending_changes)

    def has_unsaved_changes(self) -> bool:
        """The view's unsaved state: user settings or any card pending. The only place it is computed."""
        try:
            logic_dirty = self.logic.has_unsaved_changes()
            module_dirty = self._any_module_dirty()
            return bool(logic_dirty or module_dirty)
        except Exception as exc:  # kept broad on purpose: assume dirty to avoid data loss
            PythonFailLogger.log_exception(exc, module=Module.SETTINGS.value, event="settings_unsaved_check_failed")
            return True

    def _any_module_dirty(self) -> bool:
        """Check if any module cards have pending changes."""
        if self._project_base_layers_card is not None and self._project_base_layers_card.has_pending_changes():
            return True
        for card in self._module_cards.values():
            if card.has_pending_changes():
                return True
        return False


    def confirm_navigation_away(self, parent=None) -> bool:
        """Handle unsaved changes prompt when navigating away from Settings.

        Args:
            parent: Parent dialog for the prompt (optional).

        Returns:
            True if navigation may proceed, False to cancel.
        """
        if not self.has_unsaved_changes():
            return True

        try:
            title = self.lang_manager.translate(TranslationKeys.SETTINGS_UNSAVED_TITLE)
            message = self.lang_manager.translate(TranslationKeys.SETTINGS_UNSAVED_MESSAGE)
            save_label = self.lang_manager.translate(TranslationKeys.SAVE)
            discard_label = self.lang_manager.translate(TranslationKeys.SETTINGS_DISCARD_BUTTON)
            cancel_label = self.lang_manager.translate(TranslationKeys.CANCEL_BUTTON)
            choice = ModernMessageDialog.ask_choice_modern(
                title,
                message,
                buttons=[save_label, discard_label, cancel_label],
                parent=parent,
                default=save_label,
                cancel=cancel_label,
                icon_name=IconNames.WARNING,
            )

            if choice == save_label:
                # A failed save already showed which cards failed; stay so they can be fixed.
                return bool(self.apply_pending_changes())
            if choice == discard_label:
                self.revert_pending_changes()
                return True
            return False
        except Exception as exc:  # navigation/close guard boundary: prompt and save errors must not escape
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_navigation_prompt_failed",
            )
            return False



