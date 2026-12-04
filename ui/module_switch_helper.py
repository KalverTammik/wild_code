from __future__ import annotations

from typing import Any, Callable, Protocol, Optional
from ..constants.module_names import Module
from ..languages.translation_keys import TranslationKeys
from ..module_manager import ModuleManager
from ..Logs.switch_logger import SwitchLogger
from ..utils.settings_setup_guard import SettingsSetupGuard
from .messages_helper import ModernMessageDialog
from ..utils.SessionManager import SessionManager


class _HeaderWidgetProtocol(Protocol):
    def set_active_token(self, token: Any | None) -> None: ...
    def set_title(self, title: str) -> None: ...


class _ModuleStackProtocol(Protocol):
    def currentWidget(self) -> Any | None: ...
    def indexOf(self, widget: Any) -> int: ...
    def addWidget(self, widget: Any) -> None: ...
    def setCurrentWidget(self, widget: Any) -> None: ...
    def update(self) -> None: ...
    def repaint(self) -> None: ...


class _SidebarProtocol(Protocol):
    def setActiveModuleOnSidebarButton(self, module_name: str) -> None: ...


class _WindowManagerProtocol(Protocol):
    def _minimize_window(self) -> None: ...
    def _restore_window(self) -> None: ...


class ModuleSwitchDialogProtocol(Protocol):
    header_widget: _HeaderWidgetProtocol
    moduleStack: _ModuleStackProtocol
    sidebar: _SidebarProtocol
    window_manager: _WindowManagerProtocol
    lang_manager: Any
    settingsModule: Any


class _ModuleInstanceProtocol(Protocol):
    _active_token: int

    def get_widget(self) -> Any | None: ...


class _ModuleManagerProtocol(Protocol):
    modules: dict[str, dict[str, Any]]

    def getActiveModuleName(self) -> Optional[str]: ...
    def activateModule(self, module_name: str) -> None: ...
    def getActiveModuleInstance(self, module_name: str) -> _ModuleInstanceProtocol | None: ...


class ModuleSwitchHelper:
    _is_switching = False
    _dialog_resolver: Callable[[], ModuleSwitchDialogProtocol] | None = None
    _confirm_unsaved_handler: Callable[[str, ModuleSwitchDialogProtocol], bool] | None = None
    _settings_focus_handler: Callable[[Any, str | None, ModuleSwitchDialogProtocol], None] | None = None
    _pending_login_listener: Callable[[], None] | None = None

    @staticmethod
    def _canonical_key(name: str | None) -> str:
        normalized = (name or "").strip()
        if not normalized:
            raise TypeError("ModuleSwitchHelper.switch_module requires a module_name.")
        try:
            return Module[normalized.upper()].value
        except KeyError:  # not a Module name: the key is used as it is
            return normalized.lower()

    @staticmethod
    def set_dialog_resolver(resolver: Callable[[], ModuleSwitchDialogProtocol] | None) -> None:
        """Register a resolver that returns the active dialog instance (UI-owned)."""
        ModuleSwitchHelper._dialog_resolver = resolver

    @staticmethod
    def set_settings_confirm_handler(handler: Callable[[str, ModuleSwitchDialogProtocol], bool] | None) -> None:
        """Register UI handler to confirm leaving Settings with unsaved changes."""
        ModuleSwitchHelper._confirm_unsaved_handler = handler

    @staticmethod
    def set_settings_focus_handler(handler: Callable[[Any, str | None, ModuleSwitchDialogProtocol], None] | None) -> None:
        """Register UI handler to focus a Settings section after switch."""
        ModuleSwitchHelper._settings_focus_handler = handler

    @staticmethod
    def _widget_label(widget: Any | None, *, module_name: str) -> str:
        if widget is None:
            return "<None>"
        try:
            name = widget.objectName() or ""
        except Exception as exc:
            SwitchLogger.log(
                "switch_widget_label_error",
                module=(module_name or "").lower(),
                extra={"error": str(exc)},
            )
            name = ""
        return f"{widget.__class__.__name__}:{name}" if name else widget.__class__.__name__

    @staticmethod
    def _resolve_dialog(target_key: str, dialog: ModuleSwitchDialogProtocol | None) -> ModuleSwitchDialogProtocol:
        dlg = dialog
        if dlg is None and ModuleSwitchHelper._dialog_resolver is not None:
            try:
                dlg = ModuleSwitchHelper._dialog_resolver()
            except Exception as exc:
                SwitchLogger.log(
                    "switch_dialog_resolver_failed",
                    module=target_key,
                    extra={"error": str(exc)},
                )
                dlg = None
        if dlg is None:
            raise RuntimeError(
                "ModuleSwitchHelper.switch_module requires a dialog instance (pass one or register a resolver)."
            )
        return dlg

    @staticmethod
    def _collect_switch_context(
        module_manager: _ModuleManagerProtocol,
        dlg: ModuleSwitchDialogProtocol,
        *,
        target_key: str,
    ) -> tuple[str, Any | None, Any | None, str]:
        previous_module_name = module_manager.getActiveModuleName() or ""

        previous_instance = None
        try:
            if previous_module_name:
                previous_instance = module_manager.getActiveModuleInstance(previous_module_name)
        except Exception as exc:
            SwitchLogger.log(
                "switch_prev_instance_failed",
                module=target_key,
                extra={"error": str(exc)},
            )

        prev_widget = None
        try:
            prev_widget = dlg.moduleStack.currentWidget()
        except Exception as exc:
            SwitchLogger.log(
                "switch_prev_widget_failed",
                module=target_key,
                extra={"error": str(exc)},
            )
            prev_widget = None

        prev_key = ModuleSwitchHelper._canonical_key(previous_module_name) if previous_module_name else ""
        return previous_module_name, previous_instance, prev_widget, prev_key

    @staticmethod
    def _confirm_navigation(previous_module_name: str, dlg: ModuleSwitchDialogProtocol) -> bool:
        if not ModuleSwitchHelper._confirm_unsaved_handler:
            return True
        return bool(ModuleSwitchHelper._confirm_unsaved_handler(previous_module_name or "", dlg))

    @staticmethod
    def _ensure_session_for_switch(
        *,
        dlg: ModuleSwitchDialogProtocol,
        target_key: str,
        focus_module: str | None,
    ) -> bool:
        if SessionManager.is_session_valid():
            return True

        ModuleSwitchHelper._clear_pending_login_listener()

        def _retry_after_login() -> None:
            if not SessionManager.is_session_valid():
                return
            ModuleSwitchHelper._clear_pending_login_listener()
            ModuleSwitchHelper.switch_module(
                target_key,
                dialog=dlg,
                focus_module=focus_module,
            )

        ModuleSwitchHelper._pending_login_listener = _retry_after_login
        SessionManager.register_listener(_retry_after_login)
        SessionManager.request_login(
            parent=dlg, reason=f"module_switch:{target_key}", user_initiated=True
        )
        return False

    @staticmethod
    def _clear_pending_login_listener() -> None:
        listener = ModuleSwitchHelper._pending_login_listener
        if listener is None:
            return
        try:
            SessionManager.unregister_listener(listener)
        except Exception as exc:
            SwitchLogger.log(
                "switch_login_listener_unregister_failed",
                module=Module.SETTINGS.value,
                extra={"error": str(exc)},
            )
        ModuleSwitchHelper._pending_login_listener = None

    @staticmethod
    def _redirect_to_settings_for_incomplete_setup(
        *,
        dlg: ModuleSwitchDialogProtocol,
        module_manager: _ModuleManagerProtocol,
        previous_module_name: str,
        target_key: str,
    ) -> bool:
        if target_key in {Module.HOME.value, Module.SETTINGS.value}:
            return False
        registration = module_manager.modules.get(target_key)
        if SettingsSetupGuard.is_ready(target_key, registration, include_project_folder_labels=False):
            return False

        try:
            title, message = SettingsSetupGuard.redirect_warning_text(dlg.lang_manager, target_key)
            ModernMessageDialog.show_warning(title, message, parent=dlg)
        except Exception as exc:
            SwitchLogger.log(
                "settings_setup_warning_failed",
                module=target_key,
                extra={"error": str(exc)},
            )

        if (previous_module_name or "").strip().lower() == Module.SETTINGS.value:
            instance = module_manager.getActiveModuleInstance(Module.SETTINGS.value)
            if instance is not None and ModuleSwitchHelper._settings_focus_handler:
                dlg.settingsModule = instance
                ModuleSwitchHelper._settings_focus_handler(instance, target_key, dlg)
            try:
                dlg.sidebar.setActiveModuleOnSidebarButton(Module.SETTINGS.value)
            except Exception as exc:
                SwitchLogger.log(
                    "switch_settings_sidebar_failed",
                    module=target_key,
                    extra={"error": str(exc)},
                )
            return True

        ModuleSwitchHelper.switch_module(
            Module.SETTINGS.name,
            dialog=dlg,
            focus_module=target_key,
        )
        return True

    @staticmethod
    def _activate_target(
        module_manager: _ModuleManagerProtocol,
        *,
        target_key: str,
    ) -> _ModuleInstanceProtocol:
        module_manager.activateModule(target_key)
        instance = module_manager.getActiveModuleInstance(target_key)
        if instance is None:
            module_manager.activateModule(Module.HOME.value)
            raise ValueError(f"Failed to get instance of module '{target_key}' after activation.")
        return instance

    @staticmethod
    def _bind_switch_ui(
        dlg: ModuleSwitchDialogProtocol,
        module_manager: _ModuleManagerProtocol,
        *,
        target_key: str,
        instance: _ModuleInstanceProtocol,
        focus_module: str | None,
    ) -> None:
        normalized_name = target_key

        try:
            dlg.header_widget.set_active_token(instance._active_token)
        except Exception as exc:
            SwitchLogger.log(
                "switch_header_set_token_failed",
                module=normalized_name,
                extra={"error": str(exc)},
            )

        widget = instance.get_widget()
        if widget is None:
            raise ValueError(f"Module '{target_key}' returned no widget.")
        if dlg.moduleStack.indexOf(widget) == -1:
            dlg.moduleStack.addWidget(widget)
        dlg.moduleStack.setCurrentWidget(widget)
        dlg.header_widget.set_title(dlg.lang_manager.translate_module_name(normalized_name))

        dlg.sidebar.setActiveModuleOnSidebarButton(target_key)
        dlg.moduleStack.update()

        try:
            module_manager.getActiveModuleName()
        except Exception as exc:
            SwitchLogger.log(
                "switch_active_after_failed",
                module=normalized_name,
                extra={"error": str(exc)},
            )

        if normalized_name == Module.SETTINGS.value:
            dlg.settingsModule = instance
            if focus_module and ModuleSwitchHelper._settings_focus_handler:
                ModuleSwitchHelper._settings_focus_handler(instance, focus_module, dlg)

    @staticmethod
    def _rollback_switch(
        *,
        module_manager: _ModuleManagerProtocol,
        dlg: ModuleSwitchDialogProtocol,
        previous_module_name: str,
        prev_key: str,
        prev_widget: Any | None,
        normalized_name: str,
    ) -> tuple[str | None, Any | None]:
        if previous_module_name:
            key_to_use = prev_key if prev_key else previous_module_name
            try:
                module_manager.activateModule(key_to_use)
            except Exception as exc:
                SwitchLogger.log(
                    "switch_reactivate_prev_failed",
                    module=normalized_name,
                    extra={"error": str(exc)},
                )
            try:
                dlg.sidebar.setActiveModuleOnSidebarButton(key_to_use)
            except Exception as exc:
                SwitchLogger.log(
                    "switch_restore_sidebar_failed",
                    module=normalized_name,
                    extra={"error": str(exc)},
                )

        try:
            if prev_widget is not None:
                dlg.moduleStack.setCurrentWidget(prev_widget)
        except Exception as exc:
            SwitchLogger.log(
                "switch_restore_widget_failed",
                module=normalized_name,
                extra={"error": str(exc)},
            )

        try:
            active_after_fail = module_manager.getActiveModuleName()
        except Exception as exc:
            SwitchLogger.log(
                "switch_active_after_fail_failed",
                module=normalized_name,
                extra={"error": str(exc)},
            )
            active_after_fail = None

        try:
            current_widget = dlg.moduleStack.currentWidget()
        except Exception as exc:  # error path: it must not raise
            SwitchLogger.log(
                "switch_current_widget_after_fail_failed",
                module=normalized_name,
                extra={"error": str(exc)},
            )
            current_widget = None

        return active_after_fail, current_widget

    @staticmethod
    def _notify_switch_failed(dlg: ModuleSwitchDialogProtocol, target_key: str) -> None:
        # Without it the pane stays empty or unchanged and only the log says why.
        try:
            lang_manager = dlg.lang_manager
            module = lang_manager.translate_module_name(target_key)
            title = lang_manager.translate(TranslationKeys.MODULE_SWITCH_FAILED_TITLE)
            message = lang_manager.translate(TranslationKeys.MODULE_SWITCH_FAILED_MESSAGE).format(module=module)
            ModernMessageDialog.show_warning(title, message, parent=dlg)
        except Exception as exc:
            SwitchLogger.log(
                "switch_failed_notice_failed",
                module=target_key,
                extra={"error": str(exc)},
            )

    @staticmethod
    def switch_module(
        module_name: str,
        *,
        dialog: ModuleSwitchDialogProtocol | None = None,
        focus_module: str | None = None,
    ) -> None:
        """Switch the active module using an explicit module name and dialog."""
        import sys
        import traceback

        if ModuleSwitchHelper._is_switching:
            return

        target_key = ModuleSwitchHelper._canonical_key(module_name)
        normalized_name = target_key
        dlg = ModuleSwitchHelper._resolve_dialog(target_key, dialog)

        if not ModuleSwitchHelper._ensure_session_for_switch(
            dlg=dlg,
            target_key=target_key,
            focus_module=focus_module,
        ):
            return

        module_manager: _ModuleManagerProtocol = ModuleManager()
        previous_module_name, _previous_instance, prev_widget, prev_key = ModuleSwitchHelper._collect_switch_context(
            module_manager,
            dlg,
            target_key=target_key,
        )

        # Unsaved settings are asked about first: saving them may be exactly what makes the target module ready.
        # The other way round, a user who had just filled in Settings was sent back with "set up first".
        if not ModuleSwitchHelper._confirm_navigation(previous_module_name, dlg):
            return

        if ModuleSwitchHelper._redirect_to_settings_for_incomplete_setup(
            dlg=dlg,
            module_manager=module_manager,
            previous_module_name=previous_module_name,
            target_key=target_key,
        ):
            return

        ModuleSwitchHelper._is_switching = True
        failed = False
        try:
            instance = ModuleSwitchHelper._activate_target(module_manager, target_key=target_key)
            ModuleSwitchHelper._bind_switch_ui(
                dlg,
                module_manager,
                target_key=target_key,
                instance=instance,
                focus_module=focus_module,
            )


        except Exception:
            failed = True
            active_after_fail, current_widget = ModuleSwitchHelper._rollback_switch(
                module_manager=module_manager,
                dlg=dlg,
                previous_module_name=previous_module_name,
                prev_key=prev_key,
                prev_widget=prev_widget,
                normalized_name=normalized_name,
            )
            SwitchLogger.log(
                "switch_failed",
                module=normalized_name,
                extra={
                    "from": prev_key,
                    "active_module": active_after_fail,
                    "prev_widget": ModuleSwitchHelper._widget_label(prev_widget, module_name=module_name),
                    "current_widget": ModuleSwitchHelper._widget_label(current_widget, module_name=module_name),
                },
            )
            SwitchLogger.log(
                "switch_failed_exception",
                module=normalized_name,
                extra={"error": traceback.format_exc()},
            )
            traceback.print_exc(file=sys.stderr)
        finally:
            ModuleSwitchHelper._is_switching = False

        if failed:
            ModuleSwitchHelper._notify_switch_failed(dlg, target_key)
