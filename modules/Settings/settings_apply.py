"""Saving the Settings view: every card saves on its own, and one warning names the ones that failed."""
from __future__ import annotations

from ...constants.module_names import Module
from ...languages.translation_keys import TranslationKeys
from ...Logs.python_fail_logger import PythonFailLogger
from ...ui.messages_helper import ModernMessageDialog


class SettingsApplyFlow:
    """Saves the cards of one SettingsModule view (read from the view each time: cards come and go)."""

    def __init__(self, view) -> None:
        self._view = view

    def apply(self) -> bool:
        """Save every card and the user settings; True when all of them were saved.

        A card whose save fails stays pending (its saved values are not replaced), the others become
        clean, and one warning names the failed cards. Also the Confirm button slot: nothing may escape.
        """
        view = self._view
        failed: list[str] = []
        try:
            cards = []
            if view._project_base_layers_card is not None:
                cards.append(view._project_base_layers_card)
            cards.extend(view._module_cards.values())
            for card in cards:
                if not self._apply_card(card):
                    failed.append(self._card_label(card))
            if not self._apply_user_settings():
                failed.append(self._card_label(view._user_card))
            self._sync_map_overlay()
        except Exception as exc:  # Confirm button slot: nothing may escape
            view._log_settings_exception(exc, "settings_apply_failed")
            failed.append(view.lang_manager.translate(TranslationKeys.SETTINGS_BASE_CARD_TEXT))

        view._update_dirty_state()
        if failed:
            self._show_failed(failed)
            return False
        return True

    @staticmethod
    def _apply_card(card) -> bool:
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
            return self._view.logic.apply_pending_changes() is not False
        except Exception as exc:  # settings write boundary: the storage errors are not known in advance
            self._view._log_settings_exception(exc, "settings_user_apply_failed")
            return False

    def _sync_map_overlay(self) -> None:
        try:
            self._view._sync_map_overlay_from_settings()
        except Exception as exc:  # QGIS map canvas panel: its errors are not known in advance
            self._view._log_settings_exception(exc, "settings_map_overlay_sync_failed")

    @staticmethod
    def _card_label(card) -> str:
        return str(card.card_title() or type(card).__name__)

    def _show_failed(self, failed: list[str]) -> None:
        view = self._view
        try:
            cards_text = "\n".join(f"• {name}" for name in dict.fromkeys(failed))
            ModernMessageDialog.show_warning(
                view.lang_manager.translate(TranslationKeys.SETTINGS_APPLY_FAILED_TITLE),
                view.lang_manager.translate(TranslationKeys.SETTINGS_APPLY_FAILED_BODY).format(cards=cards_text),
                parent=view,
            )
        except Exception as exc:  # runs inside the Confirm slot: a failed warning must not abort QGIS
            view._log_settings_exception(exc, "settings_apply_failed_warning_failed")
