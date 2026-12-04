"""Status, tag, type and not-started-status preferences of a settings module card:
loading, saving, reverting and the filter widgets that pick them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from ....constants.module_names import ModuleSupports
from ....constants.setting_placeholders import SettingDialogPlaceholders
from ....utils.FilterHelpers.FilterHelper import FilterHelper
from ....utils.project_board_status_rules import ProjectBoardStatusRules

# The statuses a project board shows as "not started". Stored as a module label, not as a preference list.
NOT_STARTED_STATUSES = "not_started_statuses"

# Every preference a card keeps, in the order it reads and writes them.
PREFERENCE_KINDS = (
    ModuleSupports.STATUSES.value,
    ModuleSupports.TAGS.value,
    ModuleSupports.TYPES.value,
    NOT_STARTED_STATUSES,
)


@dataclass
class PreferenceSelection:
    """The saved ids of one preference and the ids picked since."""

    original: set = field(default_factory=set)
    pending: set = field(default_factory=set)

    def is_changed(self) -> bool:
        return self.pending != self.original

    def load(self, ids: Iterable) -> None:
        self.original = set(ids)
        self.pending = set(self.original)

    def commit(self) -> None:
        self.original = set(self.pending)

    def revert(self) -> None:
        self.pending = set(self.original)


class SettingsModulePreferencesMixin:
    """Mixed into SettingsModuleCard, whose __init__ creates `_preferences` (a PreferenceSelection per
    PREFERENCE_KINDS entry) and the filter widget slots used here."""

    def _preference_enabled(self, kind: str) -> bool:
        return {
            # Statuses are read for every module, also one without the status list.
            ModuleSupports.STATUSES.value: True,
            ModuleSupports.TAGS.value: bool(self.supports_tags),
            ModuleSupports.TYPES.value: bool(self.supports_types),
            NOT_STARTED_STATUSES: bool(self.supports_statuses),
        }[kind]

    def _preference_widgets(self) -> dict:
        """The filter widget of each preference kind; None when the card has no such list."""
        return {
            ModuleSupports.STATUSES.value: self._status_filter_widget,
            ModuleSupports.TAGS.value: self._tags_filter_widget,
            ModuleSupports.TYPES.value: self._type_filter_widget,
            NOT_STARTED_STATUSES: self._not_started_status_filter_widget,
        }

    def _has_pending_preference_changes(self) -> bool:
        return any(
            self._preference_enabled(kind) and selection.is_changed()
            for kind, selection in self._preferences.items()
        )

    def _load_preference_states(self) -> None:
        for kind, selection in self._preferences.items():
            selection.load(self._read_preference_ids(kind) if self._preference_enabled(kind) else ())

    def _read_preference_ids(self, kind: str) -> set:
        if kind == NOT_STARTED_STATUSES:
            return set(ProjectBoardStatusRules.load_not_started_status_ids(self.module_key))
        return set(self.logic.load_module_preference_ids(self.module_key, support_key=kind))

    def _ensure_saved_preference_widgets_loaded(self) -> None:
        """Every list that is not loaded gets its data back on (re)activation.

        Leaving Settings clears and disables the lists. A list with saved choices, or one on screen, loads now;
        a hidden one waits for the user again. Without that, a user with nothing saved yet (sent here by the
        "set up first" warning) could not open the list after leaving Settings once.
        """
        for kind, widget in self._preference_widgets().items():
            if widget is None or widget.is_loaded():
                continue
            if self._preferences[kind].pending or widget.isVisible():
                widget.ensure_loaded()
            else:
                widget.load_on_first_use()

    def _write_preference_states(self) -> bool:
        """Write the changed preferences; True only when every write succeeded.

        The saved (`original`) sets are not touched here: the card commits them only after
        all its writes went through, so a failed Confirm leaves the card pending.
        """
        ok = True
        for kind, selection in self._preferences.items():
            if self._preference_enabled(kind) and selection.is_changed():
                ok = self._write_preference(kind, selection.pending) and ok
        return ok

    def _write_preference(self, kind: str, ids: set) -> bool:
        if kind == NOT_STARTED_STATUSES:
            return self._write_not_started_statuses(ids)
        result = self.logic.save_module_preference_ids(self.module_key, support_key=kind, ids=ids)
        return result is not False

    def _write_not_started_statuses(self, ids: set) -> bool:
        """Write the not-started statuses with their names, or clear them; False only when the write failed."""
        serialized = ""
        if ids:
            widget = self._not_started_status_filter_widget
            status_ids = list(widget.selected_ids()) if widget is not None else list(ids)
            status_names = list(widget.selected_texts()) if widget is not None else status_ids
            serialized = ProjectBoardStatusRules.serialize_not_started_status_rows(status_ids, status_names)

        if serialized:
            result = self.logic.save_module_label_value(
                self.module_key,
                SettingDialogPlaceholders.PROJECT_BOARD_NOT_STARTED_STATUSES,
                serialized,
            )
        else:
            result = self.logic.clear_module_label_value(
                self.module_key,
                SettingDialogPlaceholders.PROJECT_BOARD_NOT_STARTED_STATUSES,
            )
        return result is not False

    def _commit_preference_states(self) -> None:
        for kind, selection in self._preferences.items():
            if self._preference_enabled(kind):
                selection.commit()

    def _revert_preference_states(self) -> None:
        widgets = self._preference_widgets()
        for kind, selection in self._preferences.items():
            selection.revert()
            widget = widgets[kind]
            if widget is not None:
                widget.set_selected_ids(list(selection.original), emit=False)

    def _empty_pending_preferences(self) -> None:
        """The reset: every list empty as a pending change, written only on Confirm."""
        widgets = self._preference_widgets()
        for kind, selection in self._preferences.items():
            selection.pending = set()
            widget = widgets[kind]
            if widget is not None:
                widget.set_selected_ids([], emit=False)

    def _cancel_filter_workers(self):
        for widget in self._preference_widgets().values():
            FilterHelper.cancel_pending_load(widget, invalidate_request=True)

    @staticmethod
    def _preference_error_event(support_key: str) -> str:
        return {
            ModuleSupports.STATUSES.value: "settings_module_status_selection_failed",
            ModuleSupports.TAGS.value: "settings_module_tags_selection_failed",
            ModuleSupports.TYPES.value: "settings_module_type_selection_failed",
        }.get(support_key, "settings_module_preference_selection_failed")

    @staticmethod
    def _stringify_preference_ids(support_key: str) -> bool:
        return support_key in (ModuleSupports.STATUSES.value, ModuleSupports.TAGS.value)

    def _connect_preference_selection(self, widget, support_key: str) -> None:
        widget.selectionChanged.connect(
            lambda texts=None, ids=None: self._on_preference_selection_changed(
                support_key=support_key,
                widget=widget,
                ids=ids,
            )
        )

    def _on_preference_selection_changed(self, *, support_key: str, widget, ids=None) -> None:
        try:
            selected_ids = ids if ids is not None else (widget.selected_ids() if widget is not None else [])
            stringify = self._stringify_preference_ids(support_key)
            normalized = {str(v) for v in (selected_ids or [])} if stringify else set(selected_ids or [])
            self._preferences[support_key].pending = normalized
            self._emit_pending_changed(self.has_pending_changes())
        except Exception as exc:  # selectionChanged slot: nothing may escape
            self._log_error(self._preference_error_event(support_key), exc)

    def _on_not_started_status_selection_changed(self, *, widget=None, ids=None) -> None:
        try:
            selected_ids = ids if ids is not None else (widget.selected_ids() if widget is not None else [])
            self._preferences[NOT_STARTED_STATUSES].pending = {
                str(value).strip() for value in (selected_ids or []) if str(value).strip()
            }
            self._emit_pending_changed(self.has_pending_changes())
        except Exception as exc:  # selectionChanged slot: nothing may escape
            self._log_error("settings_module_not_started_status_selection_failed", exc)
