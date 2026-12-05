"""One search field wired to the unified search and its results list.

The plugin window's header and the map panel both search the same way: a pause in typing or Enter
starts the search, fewer than three letters close the list, and an answer that arrives after the user
closed the list is dropped instead of opening it again.
"""
from __future__ import annotations

from typing import Callable, Optional

from qgis.PyQt.QtCore import QObject, QTimer, pyqtSignal
from qgis.PyQt.QtWidgets import QLineEdit, QWidget

from ..utils.search.UnifiedSearchController import UnifiedSearchController
from .SearchResultsWidget import SearchResultsWidget

MINIMUM_QUERY = 3
TYPING_PAUSE_MS = 500


class SearchFieldBinding(QObject):
    resultClicked = pyqtSignal(str, str, str)  # module, id, title

    def __init__(
        self,
        owner: QWidget,
        field: QLineEdit,
        *,
        configure_results: Optional[Callable[[SearchResultsWidget], None]] = None,
        results_parent: Optional[QWidget] = None,
    ) -> None:
        """owner holds the session token (``_active_token``, ``is_token_active``).

        results_parent is the window the list belongs to, the owner by default. The list goes with
        the owner either way.
        """
        super().__init__(owner)
        self._owner = owner
        self._field = field
        self._configure_results = configure_results
        self._results_parent = results_parent
        self._results: Optional[SearchResultsWidget] = None

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.search_now)

        self.controller = UnifiedSearchController(owner)
        self.controller.searchSucceeded.connect(self._on_success)
        self.controller.searchFailed.connect(self._on_error)
        self.controller.searchStatus.connect(self._on_status)

        field.textChanged.connect(self._on_text_changed)
        field.returnPressed.connect(self.search_now)

    @property
    def results(self) -> SearchResultsWidget:
        """The results list, made on first use."""
        if self._results is None:
            results = SearchResultsWidget(self._results_parent or self._owner)
            if self._results_parent is not None:
                self._owner.destroyed.connect(results.deleteLater)
            results.setVisible(False)
            results.resultClicked.connect(self.resultClicked.emit)
            results.dismissed.connect(self.controller.invalidate)
            if self._configure_results is not None:
                self._configure_results(results)
            self._results = results
        return self._results

    @property
    def has_results(self) -> bool:
        return self._results is not None

    def hide_results(self) -> None:
        """Close the list and drop the search still on its way."""
        self._timer.stop()
        self.controller.invalidate()
        if self._results is not None:
            self._results.hide()

    def search_now(self) -> None:
        self._timer.stop()
        query = self._field.text().strip()
        if len(query) < MINIMUM_QUERY:
            self.hide_results()
            return
        self.controller.search(query)

    def _on_text_changed(self, text: str) -> None:
        if len(str(text or "").strip()) < MINIMUM_QUERY:
            self.hide_results()
            return
        self._timer.start(TYPING_PAUSE_MS)

    def _on_status(self, message: str) -> None:
        self.results.show_status_message(message, self._field)

    def _on_success(self, search_data) -> None:
        if search_data and any(group.get("total", 0) > 0 for group in search_data):
            self.results.show_results(search_data, self._field)
        else:
            self.results.show_no_results(self._field.text().strip(), self._field)

    def _on_error(self, message: str) -> None:
        self.results.show_status_message(message, self._field, is_error=True)
