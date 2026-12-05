from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from qgis.PyQt.QtCore import QObject, QTimer, pyqtSignal

from ....constants.cadastral_fields import Katastriyksus
from ....languages.translation_keys import TranslationKeys
from ....utils.MapTools.MapHelpers import MapHelpers
from ....utils.date_helpers import DateHelpers
from ....Logs.python_fail_logger import PythonFailLogger
from ....constants.module_names import Module


class MainLayerCheckController(QObject):
    """Runs MAIN-layer checks on the UI thread, optionally in batches.

    QGIS layer/feature access must remain on the UI thread, so this controller uses a QTimer
    to process remaining rows in small chunks.
    """

    rowResult = pyqtSignal(int, list)  # (row, causes)
    finished = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setSingleShot(False)
        self._timer.timeout.connect(self._tick)
        self._pending_rows: List[int] = []
        self._batch_size: int = 25
        self._run_id: int = 0

        self._checked_rows: set[int] = set()
        self._rows_for_verify_by_row: Dict[int, Tuple[str, str]] = {}
        self._main_layer = None
        self._main_muudet_override_by_tunnus: Dict[str, str] = {}
        self._main_layer_lookup: Dict[str, Any] = {}
        self._lookup_is_complete: bool = False

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------
    def configure(
        self,
        *,
        rows_for_verify_by_row: Dict[int, Tuple[str, str]],
        main_layer,
        main_muudet_override_by_tunnus: Optional[Dict[str, str]] = None,
        checked_rows: Optional[set[int]] = None,
        main_layer_lookup: Optional[Dict[str, Any]] = None,
        lookup_is_complete: bool = False,
    ) -> None:
        self.stop()
        self._rows_for_verify_by_row = dict(rows_for_verify_by_row or {})
        self._main_layer = main_layer
        self._main_muudet_override_by_tunnus = dict(main_muudet_override_by_tunnus or {})
        self._checked_rows = set(checked_rows or set())
        self._main_layer_lookup = dict(main_layer_lookup or {})
        self._lookup_is_complete = bool(lookup_is_complete)

    def is_checked(self, row: int) -> bool:
        return int(row) in self._checked_rows

    # ------------------------------------------------------------------
    # Public control
    # ------------------------------------------------------------------
    def ensure_row(self, row: int) -> None:
        row_idx = int(row)
        if row_idx in self._checked_rows:
            return

        causes = self._compute_causes_for_row(row_idx)
        self._checked_rows.add(row_idx)
        self.rowResult.emit(row_idx, causes)

    def start_pending(
        self,
        rows: Sequence[int],
        *,
        batch_size: int = 25,
        interval_ms: int = 0,
    ) -> None:
        self.stop()
        self._run_id += 1

        self._batch_size = max(1, int(batch_size or 1))
        self._pending_rows = [int(r) for r in (rows or []) if int(r) not in self._checked_rows]

        if not self._pending_rows:
            self.finished.emit()
            return

        self._timer.start(max(0, int(interval_ms)))

    def stop(self) -> None:
        try:
            self._timer.stop()
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module="property",
                event="main_layer_check_timer_stop_failed",
            )
        self._pending_rows = []

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        run_id = self._run_id

        if not self._pending_rows:
            self.stop()
            self.finished.emit()
            return

        processed = 0
        while self._pending_rows and processed < self._batch_size:
            row_idx = int(self._pending_rows.pop(0))
            processed += 1

            if row_idx in self._checked_rows:
                continue

            causes = self._compute_causes_for_row(row_idx)
            self._checked_rows.add(row_idx)
            self.rowResult.emit(row_idx, causes)

            if run_id != self._run_id:
                # A row's own signal handler restarted the cycle from underneath us;
                # that newer run owns the timer now, so stop acting on its behalf.
                return

    def _compute_causes_for_row(self, row_idx: int) -> List[str]:
        tunnus, import_muudet = self._rows_for_verify_by_row.get(int(row_idx), ("", ""))
        if not tunnus:
            return []

        main_layer = self._main_layer
        if not main_layer:
            return []

        feature = None
        if self._main_layer_lookup:
            feature = self._main_layer_lookup.get(tunnus)

        if feature is None:
            feature, cause = self._read_main_feature(main_layer, tunnus)
            if cause is not None:
                return [cause]

        if self._main_layer_is_older(feature, tunnus, import_muudet):
            return [TranslationKeys.ATTENTION_CAUSE_MAIN_LAYER_OLDER]
        return []

    def _read_main_feature(self, main_layer, tunnus: str) -> Tuple[Any, Optional[str]]:
        """Read the MAIN feature the batched lookup did not hold: (feature, None) or (None, cause)."""
        if self._lookup_is_complete:
            # One batched read already asked the layer about every tunnus in this
            # run, so a miss is the answer. Scanning the whole layer again cannot
            # find what that read did not, and it is a full scan per missing row.
            return None, TranslationKeys.ATTENTION_CAUSE_MISSING_MAIN_LAYER

        try:
            matches = MapHelpers.find_features_by_fields_and_values(
                main_layer, Katastriyksus.tunnus, [tunnus], strict=True)
        except Exception as exc:
            # A failed read says nothing about the property, so it must not
            # become "missing in main layer": the user would look for the wrong fix.
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="main_layer_lookup_failed",
                extra={"tunnus": tunnus},
            )
            return None, TranslationKeys.ATTENTION_CAUSE_MAIN_LAYER_LOOKUP_FAILED

        if not matches:
            return None, TranslationKeys.ATTENTION_CAUSE_MISSING_MAIN_LAYER
        return matches[0], None

    def _main_layer_is_older(self, feature, tunnus: str, import_muudet) -> bool:
        """True when the import's change date is newer than the MAIN feature's."""
        try:
            main_muudet_raw = feature.attribute(Katastriyksus.muudet)
        except KeyError:  # the layer has no such field
            main_muudet_raw = None

        import_dt = DateHelpers.parse_iso(str(import_muudet) if import_muudet is not None else "")

        main_override = self._main_muudet_override_by_tunnus.get(tunnus)
        if main_override is not None:
            main_iso = str(main_override)
        else:
            try:
                main_iso = "" if main_muudet_raw is None else (
                    DateHelpers().date_to_iso_string(main_muudet_raw) or str(main_muudet_raw)
                )
            except (TypeError, ValueError):  # an odd attribute value
                main_iso = ""

        main_dt = DateHelpers.parse_iso(str(main_iso) if main_iso is not None else "")

        return bool(import_dt and main_dt and import_dt > main_dt)
