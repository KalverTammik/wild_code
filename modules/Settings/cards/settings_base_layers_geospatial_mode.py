"""Setup mode of the project base layers card: the Geospatial status row and the
switch between Geospatial and manual setup (pending until Confirm).
"""
from __future__ import annotations

from qgis.PyQt.QtWidgets import QDialog

from ....Logs.python_fail_logger import PythonFailLogger
from ....constants.button_props import ButtonVariant
from ....constants.module_names import Module
from ....languages.translation_keys import TranslationKeys
from ....ui.messages_helper import ModernMessageDialog
from .GeospatialSetupDialog import GeospatialSetupDialog


class SettingsBaseLayersGeospatialModeMixin:
    """Mixed into SettingsProjectBaseLayersCard, whose __init__ creates _pend_setup_mode and
    whose _build_ui creates the Geospatial status label and button used here."""

    def _update_geospatial_mode_ui(self) -> None:
        geospatial_active = self._pend_setup_mode == self.SETUP_MODE_GEOSPATIAL
        mode_label = self.lang_manager.translate(
            TranslationKeys.SETTINGS_GEOSPATIAL_MODE_ACTIVE
            if geospatial_active
            else TranslationKeys.SETTINGS_GEOSPATIAL_MODE_MANUAL
        )
        self._geospatial_status_label.setText(
            self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_MODE_VALUE).format(mode=mode_label)
        )
        self._geospatial_status_label.setToolTip(
            self.lang_manager.translate(
                TranslationKeys.SETTINGS_GEOSPATIAL_STATUS_ACTIVE
                if geospatial_active
                else TranslationKeys.SETTINGS_GEOSPATIAL_STATUS_MANUAL
            )
        )
        self._geospatial_button.setText(
            self.lang_manager.translate(
                TranslationKeys.SETTINGS_GEOSPATIAL_SWITCH_MANUAL_BUTTON
                if geospatial_active
                else TranslationKeys.SETTINGS_GEOSPATIAL_CONNECT_BUTTON
            )
        )
        self._geospatial_button.setProperty(
            "variant",
            ButtonVariant.SUCCESS if geospatial_active else ButtonVariant.PRIMARY,
        )
        self._geospatial_button.style().unpolish(self._geospatial_button)
        self._geospatial_button.style().polish(self._geospatial_button)
        self._geospatial_button.update()

    def _normalize_setup_mode(self, value: str) -> str:
        normalized = str(value or "").strip().lower()
        return self.SETUP_MODE_GEOSPATIAL if normalized == self.SETUP_MODE_GEOSPATIAL else self.SETUP_MODE_MANUAL

    def _on_geospatial_button_clicked(self) -> None:
        try:
            if self._pend_setup_mode == self.SETUP_MODE_GEOSPATIAL:
                self._ask_switch_to_manual_setup()
            else:
                self._ask_geospatial_setup()
        except Exception as exc:  # button callback: nothing may escape
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_geospatial_button_failed",
            )

    def _ask_switch_to_manual_setup(self) -> None:
        """Only the setup mode changes (pending until Confirm); layers and mapper data stay."""
        switch_to_manual = ModernMessageDialog.ask_yes_no(
            self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_SWITCH_MANUAL_TITLE),
            self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_SWITCH_MANUAL_BODY),
            yes_label=self.lang_manager.translate(TranslationKeys.SETTINGS_GEOSPATIAL_SWITCH_MANUAL_BUTTON),
            no_label=self.lang_manager.translate(TranslationKeys.CANCEL_BUTTON),
            default=self.lang_manager.translate(TranslationKeys.CANCEL_BUTTON),
        )
        if not switch_to_manual:
            return
        self._pend_setup_mode = self.SETUP_MODE_MANUAL
        self._update_geospatial_mode_ui()
        self._update_controls_enabled()
        self._update_status()
        self.geospatialModeChanged.emit(False)
        self.pendingChanged.emit(self.has_pending_changes())

    def _ask_geospatial_setup(self) -> None:
        dialog = GeospatialSetupDialog(lang_manager=self.lang_manager, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._pend_setup_mode = self.SETUP_MODE_GEOSPATIAL
        self._update_geospatial_mode_ui()
        self._update_controls_enabled()
        self._update_status()
        self.geospatialModeChanged.emit(True)
        self.pendingChanged.emit(self.has_pending_changes())
