# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import List, Optional

from qgis.PyQt.QtWidgets import QPushButton
from qgis.PyQt.QtWidgets import QWidget

from ..task_shared.task_module_base_ui import TaskModuleBaseUI
from ...constants.button_props import ButtonSize, ButtonVariant
from ...languages.translation_keys import TranslationKeys
from ...constants.module_names import Module
from .works_create_controller import WorksCreateController
from .works_sync_service import WorksSyncService
from ...ui.messages_helper import ModernMessageDialog
from ...Logs.python_fail_logger import PythonFailLogger


class WorksModule(TaskModuleBaseUI):
    def __init__(
        self,
        name: Optional[str] = None,
        parent: Optional[QWidget] = None,
        qss_files: Optional[List[str]] = None,
    ) -> None:
        super().__init__(
            module_enum=Module.WORKS,
            empty_state_key=TranslationKeys.NO_WORKS_FOUND,
            parent=parent,
            qss_files=qss_files,
        )

        self._create_controller = WorksCreateController()
        self._sync_service = WorksSyncService(parent=self)
        self._sync_service.geometry_sync_failed.connect(self._on_geometry_sync_failed)
        self._sync_service.missing_tasks_found.connect(self._on_missing_tasks_found)
        self._create_on_map_button = QPushButton(
            self.lang_manager.translate(TranslationKeys.WORKS_CREATE_ON_MAP_BUTTON)
        )
        self._create_on_map_button.setObjectName("WorksCreateOnMapButton")
        self._create_on_map_button.setProperty("variant", ButtonVariant.PRIMARY)
        self._create_on_map_button.setProperty("btnSize", ButtonSize.SMALL)
        self._create_on_map_button.setAutoDefault(False)
        self._create_on_map_button.setDefault(False)
        self._create_on_map_button.style().unpolish(self._create_on_map_button)
        self._create_on_map_button.style().polish(self._create_on_map_button)
        self._create_on_map_button.clicked.connect(self.start_create_on_map)
        self.toolbar_area.add_right(self._create_on_map_button, short_text="+")

    def _on_geometry_sync_failed(self, message: str) -> None:
        ModernMessageDialog.show_warning(self.lang_manager.translate(TranslationKeys.WARNING), message)

    def _on_missing_tasks_found(self, task_ids: list) -> None:
        """Works on the layer that Kavitro no longer returns: offer to remove them, never without a yes."""
        lang = self.lang_manager
        remove = lang.translate(TranslationKeys.WORKS_MISSING_TASKS_REMOVE)
        shown_ids = ", ".join(str(task_id) for task_id in task_ids[:10]) + (" …" if len(task_ids) > 10 else "")
        try:
            confirmed = ModernMessageDialog.ask_yes_no(
                lang.translate(TranslationKeys.WORKS_MISSING_TASKS_TITLE),
                lang.translate(TranslationKeys.WORKS_MISSING_TASKS_MESSAGE).format(count=len(task_ids), ids=shown_ids),
                yes_label=remove,
                no_label=lang.translate(TranslationKeys.WORKS_MISSING_TASKS_KEEP),
                default=lang.translate(TranslationKeys.WORKS_MISSING_TASKS_KEEP),
            )
            if not confirmed:
                return
            ok, count, error = self._sync_service.remove_missing_task_features([str(i) for i in task_ids])
            if ok:
                ModernMessageDialog.show_info(
                    lang.translate(TranslationKeys.WORKS_MISSING_TASKS_TITLE),
                    lang.translate(TranslationKeys.WORKS_MISSING_TASKS_REMOVED).format(count=count))
            else:
                ModernMessageDialog.show_warning(
                    lang.translate(TranslationKeys.WARNING),
                    lang.translate(TranslationKeys.WORKS_MISSING_TASKS_REMOVE_FAILED).format(error=error or ""))
        except Exception as exc:  # signal slot: a bug here must not abort QGIS
            PythonFailLogger.log_exception(exc, module=Module.WORKS.value, event="works_missing_tasks_dialog_failed")

    def start_create_on_map(self) -> None:
        self._start_create_on_map()

    def review_pending_gis_works(self, *, progress_anchor=None) -> None:
        self._create_controller.review_pending_gis_features(
            parent_window=self.window(),
            allowed_type_ids=self._module_scope_type_ids(),
            on_created=lambda _task_id: self._refresh_filters(),
            progress_anchor=progress_anchor,
        )

    def _start_create_on_map(self) -> None:
        self._create_controller.preload_dialog_data()
        self._create_controller.start_capture(
            parent_window=self.window(),
            allowed_type_ids=self._module_scope_type_ids(),
            on_created=lambda _task_id: self._refresh_filters(),
        )

    def on_first_visible(self) -> None:
        self._sync_service.attach()
        self._create_controller.preload_dialog_data()
        super().on_first_visible()

    def _on_status_filter_selection(self, _texts: List[str], ids: List[str]) -> None:
        TaskModuleBaseUI._refresh_filters(self, status_ids=ids)

    def _on_type_filter_selection(self, _texts: List[str], ids: List[str]) -> None:
        TaskModuleBaseUI._refresh_filters(self, type_ids=ids)

    def _refresh_filters(
        self,
        *,
        status_ids: Optional[List[str]] = None,
        type_ids: Optional[List[str]] = None,
        tags_ids: Optional[List[str]] = None,
    ) -> None:
        self._sync_service.attach()
        self._sync_service.sync_from_backend()
        TaskModuleBaseUI._refresh_filters(self, status_ids=status_ids, type_ids=type_ids)

    def deactivate(self) -> None:
        self._sync_service.detach()
        self._create_controller.cancel(bring_front=False)
        super().deactivate()
