from typing import Any, Dict, List, Optional, Set
from qgis.PyQt.QtCore import QObject, pyqtSignal

from ...python.api_client import APIClient
from ...python.GraphQLQueryLoader import GraphQLQueryLoader
from ...python.workers import FunctionWorker, start_worker
from ...Logs.switch_logger import SwitchLogger
from ...Logs.python_fail_logger import PythonFailLogger
from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ..api_error_handling import user_message
from .task_split import module_task_types, replace_task_group


class UnifiedSearchController(QObject):
    """Executes unified search requests and guards against stale responses.

    The parent (HeaderWidget or MapCanvasPanel) owns the lifecycle token through
    ``_active_token`` and ``is_token_active()``.
    """

    searchSucceeded = pyqtSignal(object)
    searchFailed = pyqtSignal(str)
    searchStatus = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._worker = None
        self._thread = None
        self._request_token = 0

    def search(self, term: str) -> None:
        cleaned = term.strip()
        if len(cleaned) < 3:
            self.invalidate()
            return

        lifecycle_token = self._current_token()
        request_token = self._next_request_token()
        self.searchStatus.emit(LanguageManager().translate(TranslationKeys.SEARCH_STATUS_SEARCHING).format(term=cleaned))
        PythonFailLogger.log(
            "search_start",
            message=cleaned,
            extra={"token": lifecycle_token, "request_token": request_token},
        )

        worker = FunctionWorker(self._run_search, cleaned, *module_task_types())
        worker.finished.connect(
            lambda payload, tok=lifecycle_token, req=request_token: self._handle_success(payload, tok, req)
        )
        worker.error.connect(
            lambda message, tok=lifecycle_token, req=request_token: self._handle_error(message, tok, req)
        )

        self._worker = worker
        self._thread = start_worker(worker, on_thread_finished=self._clear_worker_refs)

    def invalidate(self) -> None:
        self._request_token += 1
        SwitchLogger.log(
            "search_invalidated",
            extra={"request_token": self._request_token, "lifecycle_token": self._current_token()},
        )

    def _run_search(self, term: str, works_types: Optional[Set[str]] = None,
                    as_built_types: Optional[Set[str]] = None) -> Dict[str, Any]:
        """Runs on the worker thread: the search, then the found tasks as works and as-built drawings."""
        loader = GraphQLQueryLoader()
        gql = loader.load_query_by_module("user", "search.graphql")
        if not gql:
            raise RuntimeError("Unified search query missing")

        api_client = APIClient()
        variables: Dict[str, Any] = {
            "input": {
                "term": term,
                # Only what a plugin module opens; the tasks are shown as works and as-built drawings.
                "types": [
                    "PROPERTIES",
                    "PROJECTS",
                    "TASKS",
                    "EASEMENTS",
                    "COORDINATIONS",
                    "CONTRACTS",
                ],
                "limit": 10,  # the most Kavitro returns per group
            }
        }
        payload = api_client.send_query(gql, variables=variables)
        if not isinstance(payload, dict):
            return payload
        groups = self._normalize_payload(payload)
        return {"search": replace_task_group(groups, term, works_types or set(), as_built_types or set(), api_client)}

    def _normalize_payload(self, payload: dict) -> List[Dict[str, Any]]:
        data_section = payload.get("data", payload)
        search_block = data_section.get("search")
        if isinstance(search_block, dict):
            return [search_block]
        if isinstance(search_block, list):
            return search_block
        return []

    def _handle_success(self, payload: Any, token: int | None, request_token: int) -> None:
        if not self._is_token_active(token):
            SwitchLogger.log(
                "search_ignored_inactive_token",
                extra={"token": token, "current": self._current_token(), "request_token": request_token},
            )
            return
        if not self._is_request_token_active(request_token):
            SwitchLogger.log(
                "search_ignored_stale_request",
                extra={"request_token": request_token, "current_request_token": self._request_token},
            )
            return
        SwitchLogger.log(
            "search_token_ok",
            extra={"token": token, "current": self._current_token(), "request_token": request_token},
        )
        normalized = self._normalize_payload(payload)
        PythonFailLogger.log(
            "search_success",
            extra={"token": token, "request_token": request_token, "results": len(normalized)},
        )
        self.searchSucceeded.emit(normalized)

    def _handle_error(self, message: str, token: int | None, request_token: int) -> None:
        if not self._is_token_active(token):
            SwitchLogger.log(
                "search_ignored_inactive_token",
                extra={"token": token, "current": self._current_token(), "request_token": request_token},
            )
            return
        if not self._is_request_token_active(request_token):
            SwitchLogger.log(
                "search_error_ignored_stale_request",
                extra={"request_token": request_token, "current_request_token": self._request_token},
            )
            return
        SwitchLogger.log(
            "search_token_ok",
            extra={"token": token, "current": self._current_token(), "request_token": request_token},
        )
        PythonFailLogger.log(
            "search_error",
            message=message,
            extra={"token": token, "request_token": request_token},
        )
        friendly = user_message(message) or LanguageManager().translate(TranslationKeys.SEARCH_FAILED)
        self.searchFailed.emit(friendly)

    def _clear_worker_refs(self) -> None:
        self._worker = None
        self._thread = None

    def _current_token(self) -> int | None:
        parent = self.parent()
        if parent is None:
            return None
        return parent._active_token

    def _next_request_token(self) -> int:
        self._request_token += 1
        return self._request_token

    def _is_request_token_active(self, token: int | None) -> bool:
        if token is None:
            return True
        return token == self._request_token

    def _is_token_active(self, token: int | None) -> bool:
        if token is None:
            return True
        parent = self.parent()
        if parent is None:
            return True
        try:
            return bool(parent.is_token_active(token))
        except RuntimeError:  # owner already deleted
            return False
