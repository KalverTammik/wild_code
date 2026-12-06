from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from ..module_manager import ModuleManager
    from ..languages.language_manager import LanguageManager
    from ..widgets.sidebar import Sidebar


class DialogProtocol(Protocol):
    lang_manager: "LanguageManager"
    sidebar: "Sidebar"


def _adapt_value_editor(value_editor):
    """Adapt a single-value editor to the module-label callback contract."""

    def handler(_module_key: str, _key: str, current_value: str):
        return value_editor(current_value)

    return handler


class ModulesRegistry:
    @staticmethod
    def register_all(module_manager: "ModuleManager", dialog: "DialogProtocol") -> None:
        """Wire module registrations onto the provided ModuleManager instance."""
        import time
        from ..Logs.switch_logger import SwitchLogger
        imports_started = time.monotonic()
        from functools import partial
        from qgis.PyQt.QtWidgets import QDialog

        from ..languages.translation_keys import DialogLabels
        from ..constants.setting_placeholders import SettingDialogPlaceholders
        from ..constants.module_names import Module
        from .window_state.dialog_helpers import DialogHelpers
        from ..utils.Folders.foldersHelpers import FolderHelpers
        from ..widgets.WelcomePage import WelcomePage
        from .theme_manager import ThemeManager
        from ..module_manager import LazyClass

        # Imported when first used, so opening the plugin does not load every module's code.
        def lazy(module_path: str, class_name: str) -> LazyClass:
            return LazyClass(module_path, class_name, __package__)

        SettingsModule = lazy("..modules.Settings.SettingsUI", "SettingsModule")
        PropertyModule = lazy("..modules.Property.widgets.property_ui", "PropertyModule")
        ProjectsModule = lazy("..modules.projects.ProjectsUi", "ProjectsModule")
        ProjectCardActions = lazy("..modules.projects.projects_card_actions", "ProjectCardActions")
        ContractsModule = lazy("..modules.contract.ContractUi", "ContractsModule")
        CoordinationModule = lazy("..modules.coordination.CoordinationModule", "CoordinationModule")
        EasementsModule = lazy("..modules.easements.EasementsUi", "EasementsModule")
        EasementCardActions = lazy("..modules.easements.easement_card_actions", "EasementCardActions")
        EasementLayerService = lazy("..modules.easements.easement_layer_service", "EasementLayerService")
        EasementStatusMappingDialog = lazy("..modules.easements.easement_status_mapping_dialog", "EasementStatusMappingDialog")
        FolderNamingRuleDialog = lazy("..modules.projects.FolderNamingRuleDialog", "FolderNamingRuleDialog")
        WorksModule = lazy("..modules.works.WorksUi", "WorksModule")
        WorksCardActions = lazy("..modules.works.works_card_actions", "WorksCardActions")
        AsBuiltModule = lazy("..modules.asbuilt.AsBuiltUi", "AsBuiltModule")
        AsBuiltCardActions = lazy("..modules.asbuilt.asbuilt_card_actions", "AsBuiltCardActions")
        WorksSyncService = lazy("..modules.works.works_sync_service", "WorksSyncService")
        ProjectsLayerService = lazy("..modules.projects.projects_layer_service", "ProjectsLayerService")

        qss_modular = list(ThemeManager.module_bundle())
        SwitchLogger.log(
            "plugin_run_step", extra={"step": "registry_imports", "ms": round((time.monotonic() - imports_started) * 1000)})
        registering_started = time.monotonic()

        # Module pieces that shared widgets show; the widgets never import modules/ themselves.
        from ..widgets.DataDisplayWidgets.ModuleConfig import ModuleConfigFactory
        from ..widgets.DataDisplayWidgets.status_change_controller import StatusChangeController
        from ..modules.projects.project_detail_config import create_project_config

        ModuleConfigFactory.register(Module.PROJECT.value, create_project_config)

        def sync_works_layer(item_id: str, task_payload) -> None:
            WorksSyncService().sync_task_from_backend(item_id, task=task_payload)

        StatusChangeController.register_status_change_hook(
            (Module.WORKS.value, Module.TASK.value),
            "works_layer_sync",
            sync_works_layer,
        )

        def sync_asbuilt_layer(item_id: str, task_payload) -> None:
            from ..modules.asbuilt.asbuilt_layer_service import AsBuiltLayerService

            AsBuiltLayerService.sync_status_from_task(item_id, task_payload)

        # An as-built is a task too, but its status belongs on the as-built layer, not the Works layer.
        StatusChangeController.register_status_change_hook((Module.ASBUILT.value,), "asbuilt_layer_sync", sync_asbuilt_layer)

        from ..modules.works.works_entry import works_geometry_spec
        from ..python.api_actions import APIModuleActions
        from ..utils.layers.geometry_edit_session import GeometryKind, GeometrySpec, GeometrySpecs

        # In Geospatial mode these records change their location on a temporary layer, written to Kavitro only.
        GeometrySpecs.register(Module.WORKS.value, works_geometry_spec())
        GeometrySpecs.register(Module.PROJECT.value, GeometrySpec(
            kind=GeometryKind.POLYGON, save=APIModuleActions.update_project_geometry))
        GeometrySpecs.register(Module.EASEMENT.value, GeometrySpec(
            kind=GeometryKind.POLYGON, save=APIModuleActions.update_easement_geometry))
        # Contracts are tied to properties: an area for now (the boundary survey comes later).
        GeometrySpecs.register(Module.CONTRACT.value, GeometrySpec(
            kind=GeometryKind.POLYGON, save=APIModuleActions.update_contract_geometry))
        GeometrySpecs.register(Module.COORDINATION.value, GeometrySpec(
            kind=GeometryKind.POLYGON, save=APIModuleActions.update_coordination_geometry))
        # An as-built may be a line or an area; a record that has one keeps its kind.
        GeometrySpecs.register(Module.ASBUILT.value, GeometrySpec(
            kind=GeometryKind.LINE, save=APIModuleActions.update_task_geometry))

        def sync_project_layer(item_id: str, project_payload) -> None:
            ProjectsLayerService.sync_status_from_project(item_id, project_payload)

        StatusChangeController.register_status_change_hook((Module.PROJECT.value,), "project_layer_sync", sync_project_layer)

        def sync_easement_layer(item_id: str, easement_payload) -> None:
            EasementLayerService.sync_status_from_easement(item_id, easement_payload)

        StatusChangeController.register_status_change_hook((Module.EASEMENT.value,), "easement_layer_sync", sync_easement_layer)

        def pick_folder(_module_key: str, _key: str, current_value: str):
            return FolderHelpers.select_folder_path(dialog, start_path=current_value)

        def open_easement_status_mapping(_module_key: str, _key: str, current_value: str):
            return EasementStatusMappingDialog.edit_mapping(
                lang_manager=dialog.lang_manager,
                stored_value=current_value,
                parent=dialog,
            )

        open_folder_rule = _adapt_value_editor(
            partial(
                DialogHelpers.open_folder_rule_dialog,
                dialog,
                FolderNamingRuleDialog,
                QDialog.DialogCode.Accepted,
            )
        )

        module_manager.registerModule(
            WelcomePage,
            Module.HOME.name,
        )
        module_manager.registerModule(
            SettingsModule,
            Module.SETTINGS.name,
            sidebar_main_item=False,
        )
        module_manager.registerModule(
            PropertyModule,
            Module.PROPERTY.name,
            qss_files=qss_modular,
            supports_archive_layer=True,
        )
        module_manager.registerModule(
            ProjectsModule,
            Module.PROJECT.name,
            card_actions=ProjectCardActions,
            qss_files=qss_modular,
            supports_statuses=True,
            supports_tags=True,
            module_labels=[
                {
                    "key": SettingDialogPlaceholders.PROJECTS_SOURCE_FOLDER,
                    "title_value": dialog.lang_manager.translate(DialogLabels.PROJECTS_SOURCE_FOLDER),
                    "tool": "button",
                    "on_click": pick_folder,
                },
                {
                    "key": SettingDialogPlaceholders.PROJECTS_TARGET_FOLDER,
                    "title_value": dialog.lang_manager.translate(DialogLabels.PROJECTS_TARGET_FOLDER),
                    "tool": "button",
                    "on_click": pick_folder,
                },
                {
                    "key": SettingDialogPlaceholders.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE_RULE,
                    "tool": "button",
                    "title_value": dialog.lang_manager.translate(
                        DialogLabels.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE_RULE
                    ),
                    "on_click": open_folder_rule,
                },
            ],
        )
        module_manager.registerModule(
            ContractsModule,
            Module.CONTRACT.name,
            qss_files=qss_modular,
            supports_types=True,
            supports_statuses=True,
            supports_tags=True,
        )
        module_manager.registerModule(
            CoordinationModule,
            Module.COORDINATION.name,
            qss_files=qss_modular,
            supports_types=True,
            supports_statuses=True,
            supports_tags=True,
            supports_archive_layer=True,
        )
        module_manager.registerModule(
            EasementsModule,
            Module.EASEMENT.name,
            card_actions=EasementCardActions,
            qss_files=qss_modular,
            supports_types=True,
            supports_statuses=True,
            supports_tags=False,
            module_labels=[
                {
                    "key": SettingDialogPlaceholders.EASEMENT_LAYER_STATUS_MAPPING,
                    "title_value": dialog.lang_manager.translate(DialogLabels.EASEMENT_LAYER_STATUS_MAPPING),
                    "tool": "button",
                    "on_click": open_easement_status_mapping,
                    "display_formatter": lambda value: EasementLayerService.format_status_mapping_summary(value),
                },
            ],
        )
        module_manager.registerModule(
            WorksModule,
            Module.WORKS.name,
            card_actions=WorksCardActions,
            qss_files=qss_modular,
            supports_types=True,
            supports_statuses=True,
            supports_tags=False,
        )
        module_manager.registerModule(
            AsBuiltModule,
            Module.ASBUILT.name,
            card_actions=AsBuiltCardActions,
            qss_files=qss_modular,
            supports_types=True,
            supports_statuses=True,
            supports_tags=False,
        )

        dialog.sidebar.populate_from_modules(module_manager)
        SwitchLogger.log(
            "plugin_run_step", extra={"step": "registry_register", "ms": round((time.monotonic() - registering_started) * 1000)})
