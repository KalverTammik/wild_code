from __future__ import annotations
from typing import Any, Protocol

from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QScrollArea, QWidget
from ...Logs.python_fail_logger import PythonFailLogger
from ...constants.module_names import Module


class _ScrollView(Protocol):
    """What the scroll needs from the Settings view (SettingsModule)."""

    def is_token_active(self, token: Any) -> bool: ...
    def module_card(self, module_key: str) -> QWidget | None: ...


class SettingsScrollHelper:
    @staticmethod
    def scroll_to_module(
        view: _ScrollView,
        module_key: str,
        *,
        scroll_area: QScrollArea,
        attempt: int = 0,
        max_attempts: int = 6,
    ) -> None:
        """Center scroll_area on the module's card in view. Retries while data loads."""

        if not module_key or view is None:
            return

        if not view.is_token_active(None):
            return

        # Only look the card up: building and activating cards belongs to the user-data flow
        # (SettingsModule._on_user_payload_ready), which resolves a pending focus itself.
        target_card = view.module_card(module_key)

        def _retry() -> None:
            SettingsScrollHelper.scroll_to_module(
                view,
                module_key,
                scroll_area=scroll_area,
                attempt=attempt + 1,
                max_attempts=max_attempts,
            )

        # Retry while cards load (e.g., async user fetch)
        if not target_card:
            if attempt >= max_attempts:
                return
            QTimer.singleShot(150, _retry)
            return

        def _scroll():
            try:
                if not view.is_token_active(None):
                    return
                cards_container = scroll_area.widget()
                viewport_h = scroll_area.viewport().height()
                container_h = cards_container.height()
                if viewport_h == 0 or container_h == 0:
                    if attempt < max_attempts:
                        QTimer.singleShot(150, _retry)
                    return

                center_y = target_card.mapTo(cards_container, target_card.rect().center()).y()
                offset = max(0, center_y - (viewport_h // 2))

                bar = scroll_area.verticalScrollBar()
                if bar:
                    bar.setValue(offset)
                target_card.setFocus()
            except RuntimeError as exc:
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.SETTINGS.value,
                    event="settings_scroll_aborted_deleted_widget",
                )
            except Exception as exc:  # QTimer callback: nothing may escape
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.SETTINGS.value,
                    event="settings_scroll_to_module_failed",
                )

        # Give the layout a brief moment on first attempt, immediate on retries
        initial_delay = 150 if attempt == 0 else 0
        QTimer.singleShot(initial_delay, _scroll)
