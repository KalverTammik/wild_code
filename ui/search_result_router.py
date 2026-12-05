from typing import Optional

from .messages_helper import ModernMessageDialog
from ..constants.module_names import Module
from ..languages.language_manager import LanguageManager
from ..languages.translation_keys import TranslationKeys
from ..Logs.python_fail_logger import PythonFailLogger
from ..python.workers import FunctionWorker, start_worker
from ..utils.search.task_split import (
    AS_BUILT_GROUP, TASK_GROUP, WORKS_GROUP, as_built_type_ids, fetch_task_types, task_module_for_type,
)

# Search result group -> the module that opens one item of it. Groups not here have no module that can.
SEARCH_GROUP_MODULES = {
    "PROJECTS": Module.PROJECT,
    "CONTRACTS": Module.CONTRACT,
    "PROPERTIES": Module.PROPERTY,
    "COORDINATIONS": Module.COORDINATION,
    "EASEMENTS": Module.EASEMENT,
    WORKS_GROUP: Module.WORKS,  # the search splits the tasks into these two
    AS_BUILT_GROUP: Module.ASBUILT,
}


def fetch_task_type_id(item_id: str) -> Optional[str]:
    """Runs on a worker thread: the task's type id, None when the task has none."""
    from ..python.api_client import APIClient

    return fetch_task_types([item_id], APIClient()).get(item_id)


class SearchUIController:
    _task_lookup: Optional[FunctionWorker] = None  # kept alive until it answers

    @staticmethod
    def handle_search_result(dialog, module: str, item_id: str, title: str) -> None:
        """Open a clicked search result in its module of the plugin window."""
        if dialog is None:
            return

        group = module.upper()
        if group == TASK_GROUP:
            SearchUIController._open_task(dialog, module, item_id, title)
            return

        target_enum = SEARCH_GROUP_MODULES.get(group)
        if target_enum is None:
            lang = LanguageManager()
            ModernMessageDialog.show_info(
                lang.translate(TranslationKeys.SEARCH_OPEN_NOT_AVAILABLE_TITLE),
                lang.translate(TranslationKeys.SEARCH_OPEN_NOT_AVAILABLE_MESSAGE),
            )
            return
        SearchUIController._open_in(dialog, target_enum, module, item_id, title)

    @staticmethod
    def _open_in(dialog, target_enum: Module, module: str, item_id: str, title: str) -> None:
        from .module_switch_helper import ModuleSwitchHelper

        target_name = target_enum.name
        ModuleSwitchHelper.switch_module(target_name, dialog=dialog)

        instance = dialog.moduleManager.getActiveModuleInstance(target_name)
        if instance is None:
            return

        instance.open_item_from_search(module, item_id, title)

    @staticmethod
    def _open_task(dialog, module: str, item_id: str, title: str) -> None:
        """Tasks not split in the list (their types could not be read): read this one's type, then open it."""
        as_built_types = as_built_type_ids()
        worker = FunctionWorker(fetch_task_type_id, item_id)

        def open_in_module(type_id: Optional[str]) -> None:
            SearchUIController._task_lookup = None
            try:
                SearchUIController._open_in(
                    dialog, task_module_for_type(type_id, as_built_types), module, item_id, title)
            except Exception as exc:
                # Worker signal slot calling module code: a bug here must not abort QGIS.
                PythonFailLogger.log_exception(exc, module="ui", event="search_task_open_failed")

        def lookup_failed(message: str) -> None:
            # The works module still opens the task; a lost session has already asked for a login.
            PythonFailLogger.log("search_task_type_failed", module="ui", message=message)
            open_in_module(None)

        worker.finished.connect(open_in_module)
        worker.error.connect(lookup_failed)
        SearchUIController._task_lookup = worker
        start_worker(worker)
