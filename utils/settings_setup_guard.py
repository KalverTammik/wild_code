from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..languages.translation_keys import TranslationKeys
from ..constants.module_names import Module, ModuleSupports
from ..constants.setting_placeholders import SettingDialogPlaceholders
from .settings_logic import SettingsLogic
from .project_board_status_rules import ProjectBoardStatusRules


class SettingsSetupGuard:
    """Which settings a module still needs before it can be opened.

    The caller hands in the module's registration (ModuleManager().modules entry), so this
    headless check does not import the UI-side module manager.
    """

    _PROJECT_FOLDER_LABEL_KEYS = {
        SettingDialogPlaceholders.PROJECTS_SOURCE_FOLDER,
        SettingDialogPlaceholders.PROJECTS_TARGET_FOLDER,
        SettingDialogPlaceholders.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE_RULE,
    }

    # A module that supports a preference list needs at least one saved choice in it.
    _PREFERENCE_REQUIREMENTS = (
        ("supports_statuses", ModuleSupports.STATUSES, "preferred-statuses"),
        ("supports_types", ModuleSupports.TYPES, "preferred-types"),
        ("supports_tags", ModuleSupports.TAGS, "preferred-tags"),
    )

    @staticmethod
    def missing_requirements(
        module_key: str,
        registration: Mapping[str, Any] | None,
        *,
        include_project_folder_labels: bool = True,
    ) -> list[str]:
        key = str(module_key or "").strip().lower()
        if key in {"", Module.HOME.value, Module.SETTINGS.value}:
            return []

        if not registration:
            return []

        logic = SettingsLogic()
        missing: list[str] = []

        supports_archive = bool(registration.get("supports_archive_layer"))
        layer_ids = logic.get_module_layer_ids(key, include_archive=supports_archive)
        if not str(layer_ids.get("element") or "").strip():
            missing.append("main-layer")
        if supports_archive and not str(layer_ids.get("archive") or "").strip():
            missing.append("archive-layer")

        for flag, support, requirement in SettingsSetupGuard._PREFERENCE_REQUIREMENTS:
            if not registration.get(flag):
                continue
            if not list(logic.load_module_preference_ids(key, support_key=support.value)):
                missing.append(requirement)
            # A status module's project board also needs its not-started statuses.
            if support is ModuleSupports.STATUSES and not list(ProjectBoardStatusRules.load_not_started_status_ids(key)):
                missing.append("not-started-statuses")

        missing.extend(
            SettingsSetupGuard._missing_labels(logic, key, registration, include_project_folder_labels)
        )
        return missing

    @staticmethod
    def _missing_labels(
        logic: SettingsLogic, key: str, registration: Mapping[str, Any], include_project_folder_labels: bool
    ) -> list[str]:
        """The module's label settings that are empty, as "label:<key>"."""
        missing = []
        for label_def in registration.get("module_labels") or []:
            if not isinstance(label_def, dict):
                continue
            label_key = label_def.get("key")
            if not label_key:
                continue
            if not include_project_folder_labels and label_key in SettingsSetupGuard._PROJECT_FOLDER_LABEL_KEYS:
                continue
            if not str(logic.load_module_label_value(key, label_key) or "").strip():
                missing.append(f"label:{label_key}")
        return missing

    @staticmethod
    def missing_project_folder_settings(module_key: str) -> list[str]:
        """The folder settings a project folder needs (source, target, naming rule) that are empty.

        The folder action only copies files, so layers, statuses and tags are not asked for.
        """
        logic = SettingsLogic()
        key = str(module_key or "").strip().lower()
        return [
            f"label:{label_key}"
            for label_key in sorted(SettingsSetupGuard._PROJECT_FOLDER_LABEL_KEYS)
            if not str(logic.load_module_label_value(key, label_key) or "").strip()
        ]

    @staticmethod
    def is_ready(
        module_key: str,
        registration: Mapping[str, Any] | None,
        *,
        include_project_folder_labels: bool = True,
    ) -> bool:
        return not SettingsSetupGuard.missing_requirements(
            module_key,
            registration,
            include_project_folder_labels=include_project_folder_labels,
        )

    @staticmethod
    def redirect_warning_text(lang_manager, module_key: str) -> tuple[str, str]:
        translated_module = lang_manager.translate_module_name(str(module_key or "").strip().lower())
        title = lang_manager.translate(TranslationKeys.SETTINGS_SETUP_MISSING_TITLE)
        body = lang_manager.translate(TranslationKeys.SETTINGS_SETUP_MISSING_MESSAGE).format(module=translated_module)
        note = lang_manager.translate(TranslationKeys.SETTINGS_SETUP_MISSING_NOTE)
        return title, f"{body}\n\n{note}"
