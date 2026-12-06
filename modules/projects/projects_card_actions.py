"""What a project card's menu offers."""
from __future__ import annotations

import os
from typing import Optional

from qgis.PyQt.QtCore import Qt

from ...utils.settings_service import SettingsService
from ...languages.translation_keys import ToolbarTranslationKeys, TranslationKeys
from ...python.responses import DataDisplayExtractors
from ...utils.Folders.foldersHelpers import FolderEngines
from ...ui.messages_helper import ModernMessageDialog
from ...ui.module_switch_helper import ModuleSwitchHelper
from ...constants.module_names import Module
from ...constants.settings_keys import ModuleLabelKeys
from ...utils.layers.geometry_edit_session import edits_through_kavitro
from ...utils.settings_setup_guard import SettingsSetupGuard
from .project_preview_dialog import ProjectPreviewDialog
from .projects_feature_map_controller import ProjectsFeatureMapController


class ProjectCardActions:
    """One per card button, so that a running map tool or an open preview lives as long as its card."""

    def __init__(self, host) -> None:
        self._host = host
        self._map_controller: Optional[ProjectsFeatureMapController] = None
        self._preview_dialog: Optional[ProjectPreviewDialog] = None

    def menu_actions(self) -> list:
        actions = [(ToolbarTranslationKeys.GENERATE_PROJECT_FOLDER, self.generate_folder)]
        # These write the projects layer; in Geospatial mode the shared "Change location" writes Kavitro instead.
        if not edits_through_kavitro():
            actions += [
                (TranslationKeys.PROJECT_PREVIEW_ACTION, self.open_preview),
                (TranslationKeys.PROJECT_DRAW_NEW_ACTION, self.draw_new_area_on_map),
            ]
        return actions

    def generate_folder(self) -> None:
        host = self._host
        module = Module.PROJECT.value
        linked_folder = DataDisplayExtractors.extract_files_path(host.item_data).strip()
        if linked_folder and os.path.isdir(linked_folder):  # a stale link to a folder that is gone does not block
            ModernMessageDialog.show_warning(
                host.lang_manager.translate(TranslationKeys.WARNING),
                host.lang_manager.translate(TranslationKeys.PROJECT_FOLDER_ALREADY_LINKED).format(path=linked_folder),
                parent=host.safe_parent_window(),
            )
            return
        if SettingsSetupGuard.missing_project_folder_settings(module):
            title, message = SettingsSetupGuard.redirect_warning_text(host.lang_manager, module)
            ModernMessageDialog.show_warning(title, message, parent=host.safe_parent_window())
            ModuleSwitchHelper.switch_module(Module.SETTINGS.name, focus_module=module)
            return

        settings = SettingsService()
        item = host.item_data
        FolderEngines.generate_project_folder_from_template(
            DataDisplayExtractors.extract_item_id(item),
            DataDisplayExtractors.extract_item_name(item),
            DataDisplayExtractors.extract_project_number(item),
            source_folder=settings.module_label_value(module, ModuleLabelKeys.PROJECTS_SOURCE_FOLDER),
            target_folder=settings.module_label_value(module, ModuleLabelKeys.PROJECTS_TARGET_FOLDER),
            on_files_path_updated=host.update_files_path,
            dialogs=ModernMessageDialog,
        )

    def open_preview(self) -> None:
        if self._preview_dialog is not None:
            try:
                if self._preview_dialog.isVisible():
                    self._preview_dialog.showNormal()
                    self._preview_dialog.raise_()
                    self._preview_dialog.activateWindow()
                    return
            except RuntimeError:
                self._preview_dialog = None

        dialog = ProjectPreviewDialog(
            item_data=self._host.item_data,
            parent=self._host.safe_parent_window(),
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dialog.finished.connect(self._forget_preview)
        self._preview_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _forget_preview(self, *_args) -> None:
        self._preview_dialog = None

    def draw_new_area_on_map(self) -> None:
        item = self._host.item_data
        if not DataDisplayExtractors.extract_item_id(item):
            return

        if self._map_controller is None:
            self._map_controller = ProjectsFeatureMapController()

        self._map_controller.start_draw(item_data=item)
