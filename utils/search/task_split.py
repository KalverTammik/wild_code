"""Tasks found by the unified search are works or as-built drawings, as the modules see them.

The unified search returns at most ten tasks and no task types, so the as-built drawings could fall
outside those ten. When it finds tasks, the tasks are searched once more with their types, and split
by the task types chosen in the module settings: the as-built drawings module's types, and the works
module's types or, when it has none, every other task. A task of a type neither module shows is left
out, as no module of the plugin would list it.

The server cannot combine ``search`` with a ``where`` filter (it answers "Internal server error"),
so the split is done here.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from ...constants.module_names import Module, ModuleSupports
from ...Logs.python_fail_logger import PythonFailLogger

TASK_GROUP = "TASKS"
WORKS_GROUP = "WORKS"
AS_BUILT_GROUP = "ASBUILT"
GROUP_SIZE = 10
SEARCHED_TASKS = 50  # the page size the maintenance app uses with search; checked in PROD

TASK_SEARCH_QUERY = (
    "query searchTasks($first: Int, $search: String) { tasks(first: $first, search: $search) "
    "{ pageInfo { total } edges { node { id title type { id } } } } }"
)


def module_task_types(settings_logic=None) -> Tuple[Set[str], Set[str]]:
    """(works types, as-built types) from the settings; read on the GUI thread."""
    try:
        if settings_logic is None:
            from ..settings_logic import SettingsLogic
            settings_logic = SettingsLogic()

        def types(module: Module) -> Set[str]:
            values = settings_logic.load_module_preference_ids(
                module.value, support_key=ModuleSupports.TYPES.value) or []
            return {str(value) for value in values if value}

        return types(Module.WORKS), types(Module.ASBUILT)
    except Exception as exc:  # unreadable settings: every task is then a work
        PythonFailLogger.log_exception(exc, module="ui", event="search_task_types_settings_failed")
        return set(), set()


def as_built_type_ids(settings_logic=None) -> Set[str]:
    return module_task_types(settings_logic)[1]


def task_module_for_type(type_id: Optional[str], as_built_types: Iterable[str]) -> Module:
    return Module.ASBUILT if type_id and str(type_id) in set(as_built_types) else Module.WORKS


def _searched_tasks(data: Any) -> Tuple[List[Dict[str, str]], int]:
    block = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(block, dict):
        return [], 0
    tasks = []
    for edge in block.get("edges") or []:
        node = edge.get("node") if isinstance(edge, dict) else None
        if isinstance(node, dict) and node.get("id"):
            task_type = node.get("type") if isinstance(node.get("type"), dict) else {}
            tasks.append({"id": str(node["id"]), "title": node.get("title") or "",
                          "type_id": str(task_type.get("id") or "")})
    total = (block.get("pageInfo") or {}).get("total")
    return tasks, int(total) if isinstance(total, int) else len(tasks)


def search_task_groups(term: str, works_types: Set[str], as_built_types: Set[str], api_client,
                       titles: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """Runs on the search worker thread: the works group and the as-built group, empty ones left out.

    titles: the unified search's own title per task id, longer than the task's title; used when given.
    """
    data = api_client.send_query(TASK_SEARCH_QUERY, variables={"first": SEARCHED_TASKS, "search": term}) or {}
    tasks, _total = _searched_tasks(data)
    titles = titles or {}
    split: Dict[str, List[Dict[str, str]]] = {WORKS_GROUP: [], AS_BUILT_GROUP: []}
    for task in tasks:
        type_id = task["type_id"]
        if type_id and type_id in as_built_types:
            group = AS_BUILT_GROUP
        elif (type_id in works_types) if works_types else True:
            group = WORKS_GROUP
        else:
            continue  # a type neither module shows
        split[group].append({"id": task["id"], "title": titles.get(task["id"]) or task["title"]})
    return [{"type": name, "total": len(hits), "hits": hits[:GROUP_SIZE]} for name, hits in split.items() if hits]


def replace_task_group(groups: Any, term: str, works_types: Set[str], as_built_types: Set[str],
                       api_client) -> Any:
    """The search groups with the tasks group replaced by the works and as-built groups.

    Unchanged when no task was found, or when the task search fails: a click on a task then reads
    that task's type.
    """
    if not isinstance(groups, list):
        return groups
    index = next((n for n, group in enumerate(groups)
                  if isinstance(group, dict) and group.get("type") == TASK_GROUP and group.get("total")), None)
    if index is None:
        return groups
    titles = {str(hit.get("id")): hit.get("title") or "" for hit in groups[index].get("hits") or [] if hit.get("id")}
    try:
        task_groups = search_task_groups(term, works_types, as_built_types, api_client, titles)
    except Exception as exc:
        PythonFailLogger.log("search_task_groups_failed", module="ui", message=str(exc))
        return groups
    return groups[:index] + task_groups + groups[index + 1:]


def fetch_task_types(ids: List[str], api_client) -> Dict[str, Optional[str]]:
    """Task id -> type id, for a task clicked in an unsplit tasks group."""
    if not ids:
        return {}
    params = ", ".join(f"$i{n}: ID!" for n in range(len(ids)))
    fields = " ".join(f"t{n}: task(id: $i{n}) {{ id type {{ id }} }}" for n in range(len(ids)))
    data = api_client.send_query(f"query taskTypes({params}) {{ {fields} }}",
                                 variables={f"i{n}": item_id for n, item_id in enumerate(ids)}) or {}
    types: Dict[str, Optional[str]] = {}
    for n, item_id in enumerate(ids):
        task = data.get(f"t{n}") if isinstance(data, dict) else None
        task_type = task.get("type") if isinstance(task, dict) else None
        types[item_id] = str(task_type["id"]) if isinstance(task_type, dict) and task_type.get("id") else None
    return types
