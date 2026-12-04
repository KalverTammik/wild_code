"""Feature transfer of the Geospatial layer mapper: writing the source layer's features into
the target layer in one transaction, with geometry transform and field value conversion.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field as dataclass_field

from qgis.core import (
    Qgis,
    QgsCoordinateTransform,
    QgsCsException,
    QgsFeature,
    QgsGeometry,
    QgsProject,
    QgsVectorLayer,
)

from ...Logs.python_fail_logger import PythonFailLogger
from ...constants.module_names import Module
from ...languages.translation_keys import TranslationKeys
from ...utils.layers.field_value_problems import problem_line
from ...utils.layers.module_layer_service_base import FieldValueProblem, ModuleLayerServiceBase


@dataclass
class _TransferRun:
    """Lookups and running totals of one transfer."""

    target_layer: QgsVectorLayer
    target_field_map: dict[str, str]
    mapping_rows: list[dict[str, object]]
    source_identity: str
    existing_by_identity: dict[str, int]
    transform: object
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    add_failed: int = 0
    transform_failed: int = 0
    errors: list[str] = dataclass_field(default_factory=list)
    value_problems: list[FieldValueProblem] = dataclass_field(default_factory=list)


class GeospatialLayerTransferMixin:
    """Mixed into GeospatialLayerMapperDialog, whose __init__ sets _lang, _module_name,
    _target_layer and _last_transfer_written, and which provides _geometry_transform_problem."""

    # The result dialog lists only five errors; the value note is one of them and stays a short block.
    _LISTED_VALUE_PROBLEMS = 5
    _IDENTITY_CANDIDATES = {
        Module.WORKS.value: ("ext_job_id",),
        Module.ASBUILT.value: ("ext_job_id",),
        Module.PROJECT.value: ("ext_project_id",),
        Module.EASEMENT.value: ("ext_easement_id", "ext_job_id"),
    }

    def _transfer_features(self, source_layer: QgsVectorLayer, mapping_rows: list[dict[str, object]]) -> tuple[int, int, int, list[str]]:
        """One transaction: a feature that cannot be written or transformed rolls the whole transfer back.

        `_last_transfer_written` tells whether anything reached the layer. Values left empty because they
        did not fit their field are reported but do not stop the transfer.
        """
        self._last_transfer_written = False
        target_layer = self._target_layer
        refusal = self._transfer_refusal(source_layer, target_layer)
        if refusal:
            return 0, 0, 0, [refusal]
        run = self._prepare_transfer_run(source_layer, target_layer, mapping_rows)

        started_edit = False
        try:
            started_edit = bool(target_layer.startEditing())
            if not started_edit:
                return 0, 0, 0, [self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_EDIT_START_FAILED)]
            for source_feature in source_layer.getFeatures():
                self._transfer_one_feature(run, source_feature)
            return self._finish_transfer(run)
        except Exception as exc:  # QGIS provider edit/commit boundary: errors are not known in advance
            self._abort_transfer(target_layer, started_edit, exc)
            return 0, 0, 0, [self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TRANSFER_FAILED)]

    def _transfer_refusal(self, source_layer: QgsVectorLayer, target_layer: QgsVectorLayer) -> str:
        """Why the transfer must not start, or "" when it may."""
        transform_problem = self._geometry_transform_problem(source_layer, target_layer)
        if transform_problem:
            return transform_problem
        if target_layer.isEditable():
            return self._lang.translate(TranslationKeys.LAYER_ALREADY_EDITING).format(layer=target_layer.name())
        return ""

    def _prepare_transfer_run(
        self, source_layer: QgsVectorLayer, target_layer: QgsVectorLayer, mapping_rows: list[dict[str, object]]
    ) -> _TransferRun:
        """Field lookups, the identity index of the target's features and the geometry transform."""
        target_field_map = {field.name().lower(): field.name() for field in target_layer.fields()}
        source_field_map = {field.name().lower(): field.name() for field in source_layer.fields()}

        candidates = self._IDENTITY_CANDIDATES.get(self._module_name, tuple())
        target_identity = self._resolve_first_field(target_field_map, candidates)
        source_identity = self._resolve_first_field(source_field_map, candidates)
        existing_by_identity: dict[str, int] = {}
        if target_identity and source_identity:
            existing_by_identity = self._target_ids_by_identity(target_layer, target_identity)

        return _TransferRun(
            target_layer=target_layer,
            target_field_map=target_field_map,
            mapping_rows=mapping_rows,
            source_identity=source_identity,
            existing_by_identity=existing_by_identity,
            transform=self._build_geometry_transform(source_layer, target_layer),
        )

    def _target_ids_by_identity(self, target_layer: QgsVectorLayer, target_identity: str) -> dict[str, int]:
        existing_by_identity: dict[str, int] = {}
        for feature in target_layer.getFeatures():
            key = self._identity_key(feature.attribute(target_identity))
            if key:
                existing_by_identity[key] = int(feature.id())
        return existing_by_identity

    def _transfer_one_feature(self, run: _TransferRun, source_feature) -> None:
        """Update the target feature with the same identity, or add a new one."""
        identity_value = self._identity_key(source_feature.attribute(run.source_identity)) if run.source_identity else ""
        target_feature_id = run.existing_by_identity.get(identity_value) if identity_value else None
        source_geometry = source_feature.geometry()
        geometry = self._transformed_geometry(source_geometry, run.transform)
        if geometry is None and source_geometry is not None and not source_geometry.isEmpty():
            # Writing untransformed or inf coordinates would corrupt the target layer.
            run.transform_failed += 1
            return
        if target_feature_id is not None:
            self._update_existing_feature(run, target_feature_id, source_feature, geometry)
            return
        self._add_new_feature(run, source_feature, geometry)

    def _mapped_target_values(self, run: _TransferRun, source_feature):
        """Yield (target field name, target field index, value) for each mapping row that gives a value."""
        target_layer = run.target_layer
        for row in run.mapping_rows:
            actual_target = run.target_field_map.get(str(row.get("target") or "").lower())
            if not actual_target:
                continue
            target_index = target_layer.fields().indexFromName(actual_target)
            if target_index < 0:
                continue
            has_value, value = self._mapped_value_for_feature(source_feature, row)
            if not has_value:
                continue
            yield actual_target, target_index, value

    def _update_existing_feature(self, run: _TransferRun, target_feature_id: int, source_feature, geometry) -> None:
        target_layer = run.target_layer
        changed = False
        if geometry is not None and not geometry.isEmpty():
            if target_layer.changeGeometry(target_feature_id, geometry):
                changed = True

        for _actual_target, target_index, value in self._mapped_target_values(run, source_feature):
            problems_before = len(run.value_problems)
            coerced = self._coerce_value_for_field(target_layer.fields()[target_index], value, run.value_problems)
            if len(run.value_problems) > problems_before:
                # A value that does not fit must not wipe the value the feature already has.
                continue
            if target_layer.changeAttributeValue(target_feature_id, target_index, coerced):
                changed = True

        if changed:
            run.updated += 1
        else:
            run.skipped += 1

    def _add_new_feature(self, run: _TransferRun, source_feature, geometry) -> None:
        target_layer = run.target_layer
        new_feature = QgsFeature(target_layer.fields())
        if geometry is not None and not geometry.isEmpty():
            new_feature.setGeometry(geometry)

        assigned_any = False
        for actual_target, target_index, value in self._mapped_target_values(run, source_feature):
            coerced = self._coerce_value_for_field(target_layer.fields()[target_index], value, run.value_problems)
            new_feature.setAttribute(actual_target, coerced)
            assigned_any = True

        if not assigned_any and (geometry is None or geometry.isEmpty()):
            run.skipped += 1
            return

        if target_layer.addFeature(new_feature):
            run.inserted += 1
            return
        run.add_failed += 1
        run.errors.append(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_ADD_FEATURE_FAILED))

    def _finish_transfer(self, run: _TransferRun) -> tuple[int, int, int, list[str]]:
        """Report the problems, then commit, or roll back when any feature failed."""
        target_layer = run.target_layer
        errors = run.errors
        if run.value_problems:
            # One entry, so the result dialog's five-error limit cannot drop the features' own errors.
            errors.insert(0, self._value_problems_note(run.value_problems))
            self._log_value_problems(run.value_problems)

        if run.transform_failed:
            # First in the list: the result dialog shows only the first five errors.
            errors.insert(
                0,
                self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_GEOMETRY_TRANSFORM_FAILED).format(
                    count=run.transform_failed
                ),
            )

        if run.transform_failed or run.add_failed:
            # Part of the features would be on the layer: none is, so the transfer can be run again.
            target_layer.rollBack()
            return 0, 0, 0, errors

        if not target_layer.commitChanges():
            commit_errors = "; ".join(target_layer.commitErrors() or [])
            target_layer.rollBack()
            return 0, 0, 0, [commit_errors or self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_COMMIT_FAILED)]

        self._last_transfer_written = True
        target_layer.updateFields()
        target_layer.triggerRepaint()
        return run.inserted, run.updated, run.skipped, errors

    def _abort_transfer(self, target_layer: QgsVectorLayer, started_edit: bool, exc: Exception) -> None:
        """Roll back an edit session this transfer started and log the failure."""
        try:
            if started_edit and target_layer.isEditable():
                target_layer.rollBack()
        except Exception as rollback_exc:  # provider rollback inside the handler: nothing may escape
            PythonFailLogger.log_exception(
                rollback_exc,
                module=Module.SETTINGS.value,
                event="geospatial_layer_mapper_rollback_failed",
                extra={"module_name": self._module_name},
            )
        PythonFailLogger.log_exception(
            exc,
            module=Module.SETTINGS.value,
            event="geospatial_layer_mapper_transfer_failed",
            extra={"module_name": self._module_name},
        )

    @staticmethod
    def _resolve_first_field(field_map: dict[str, str], candidates: tuple[str, ...]) -> str:
        for candidate in candidates:
            actual = field_map.get(str(candidate).lower())
            if actual:
                return actual
        return ""

    @staticmethod
    def _identity_key(value) -> str:
        return str(value or "").strip()

    def _mapped_value_for_feature(self, source_feature, row: dict[str, object]) -> tuple[bool, object]:
        source_name = str(row.get("source") or "").strip()
        if source_name:
            value = source_feature.attribute(source_name)
            if not self._is_empty(value):
                return True, value

        if row.get("has_default"):
            return True, row.get("default")

        return False, None

    @staticmethod
    def _is_empty(value) -> bool:
        if value is None:
            return True
        if isinstance(value, str):
            return not value.strip()
        return False

    @staticmethod
    def _build_geometry_transform(source_layer: QgsVectorLayer, target_layer: QgsVectorLayer):
        try:
            source_crs = source_layer.crs()
            target_crs = target_layer.crs()
            if not source_crs.isValid() or not target_crs.isValid() or source_crs == target_crs:
                return None
            return QgsCoordinateTransform(source_crs, target_crs, QgsProject.instance().transformContext())
        except (AttributeError, RuntimeError) as exc:
            # Fallback kept: no transform means the features are copied with their source coordinates.
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="geospatial_mapper_transform_build_failed",
            )
            return None

    @staticmethod
    def _transformed_geometry(geometry, transform):
        """Return a transformed copy, or None when the transform failed and the feature must not be written."""
        if geometry is None or geometry.isEmpty() or transform is None:
            return geometry
        # transform() works in place; a copy keeps the source feature's geometry untouched.
        copied = QgsGeometry(geometry)
        try:
            result = copied.transform(transform)
        except QgsCsException as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="geospatial_mapper_geometry_transform_failed",
            )
            return None
        if result != Qgis.GeometryOperationResult.Success or not GeospatialLayerTransferMixin._has_finite_extent(copied):
            PythonFailLogger.log_exception(
                ValueError(f"geometry transform gave result {result!r} or non-finite coordinates"),
                module=Module.SETTINGS.value,
                event="geospatial_mapper_geometry_transform_failed",
            )
            return None
        return copied

    @staticmethod
    def _has_finite_extent(geometry) -> bool:
        # A partial transform leaves inf/nan vertices; they show up in the bounding box.
        if geometry is None or geometry.isNull() or geometry.isEmpty():
            return False
        box = geometry.boundingBox()
        values = (box.xMinimum(), box.yMinimum(), box.xMaximum(), box.yMaximum())
        return all(math.isfinite(value) for value in values)

    @staticmethod
    def _coerce_value_for_field(field, value, problems: list[FieldValueProblem]):
        """The layer services' conversion; a value that does not fit is left empty and added to `problems`.

        Before, such a value either failed the whole commit (number, date) or was stored wrong ("ei" as yes).
        Logging is done once per transfer, not per value, so the pure function is used here.
        """
        coerced, problem = ModuleLayerServiceBase.coerce_field_value(field, value)
        if problem is not None:
            problems.append(problem)
        return coerced

    def _value_problems_note(self, problems: list[FieldValueProblem]) -> str:
        """How many values were left empty, the first few distinct ones, and where to correct them."""
        distinct: list[FieldValueProblem] = []
        seen: set[tuple[str, str]] = set()
        for problem in problems:
            key = (problem.field_name, problem.raw_value)
            if key not in seen:
                seen.add(key)
                distinct.append(problem)
        lines = [self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_VALUES_LEFT_EMPTY).format(count=len(problems))]
        lines.extend(problem_line(problem, self._lang) for problem in distinct[: self._LISTED_VALUE_PROBLEMS])
        hidden = len(distinct) - self._LISTED_VALUE_PROBLEMS
        if hidden > 0:
            lines[-1] += self._lang.translate(TranslationKeys.MORE_COUNT_SUFFIX).format(count=hidden)
        lines.append(self._lang.translate(TranslationKeys.GEOSPATIAL_LAYER_MAPPER_VALUES_LEFT_EMPTY_HINT))
        return "\n".join(lines)

    def _log_value_problems(self, problems: list[FieldValueProblem]) -> None:
        PythonFailLogger.log(
            "geospatial_layer_mapper_values_left_empty",
            module=Module.SETTINGS.value,
            extra={
                "module_name": self._module_name,
                "count": len(problems),
                "fields": sorted({problem.field_name for problem in problems}),
                "first_value": problems[0].raw_value,
                "first_expected": problems[0].expected,
            },
        )
