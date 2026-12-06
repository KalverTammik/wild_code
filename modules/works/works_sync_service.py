from __future__ import annotations

from datetime import datetime
from typing import Optional

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QObject, QTimer, pyqtSlot, pyqtSignal
from qgis.core import QgsFeatureRequest, QgsGeometry, QgsVectorLayer

from ...Logs.python_fail_logger import PythonFailLogger
from ...languages.language_manager import LanguageManager
from ...languages.translation_keys import TranslationKeys
from ...python.api_actions import APIModuleActions
from ...python.latest_request import LatestRequest
from ...utils.SessionManager import SessionManager
from ...utils.MapTools.MapHelpers import FeatureActions
from ...constants.module_names import Module
from .works_layer_service import WorksLayerService


class WorksSyncService(QObject):
    geometry_sync_failed = pyqtSignal(str)
    # Task ids on the works layer that Kavitro no longer returns (deleted, trashed or out of reach).
    missing_tasks_found = pyqtSignal(list)
    # Status colours a flow already knows for its next geometry change (task id -> colour): the sync then
    # sends the new location without reading the task first. Class-wide, since the flow and the sync that
    # listens to the layer are different objects.
    _known_status_colors: dict[str, str] = {}
    # Task ids whose latest location did not reach Kavitro, for the flow that moved them to ask about.
    _failed_geometry_tasks: set[str] = set()
    # Missing task ids the user has already been told about in this QGIS session: asked once, not on every sync.
    _reported_missing_tasks: set[str] = set()

    @classmethod
    def expect_geometry_change(cls, task_id: str, *, status_color: str) -> None:
        task_id_text, color = str(task_id or "").strip(), str(status_color or "").strip()
        cls._failed_geometry_tasks.discard(task_id_text)
        if task_id_text and color:
            cls._known_status_colors[task_id_text] = color

    @classmethod
    def forget_geometry_change(cls, task_id: str) -> None:
        cls._known_status_colors.pop(str(task_id or "").strip(), None)

    @classmethod
    def take_geometry_failure(cls, task_id: str) -> bool:
        """Whether the location of this task failed to reach Kavitro since it was last expected."""
        task_id_text = str(task_id or "").strip()
        failed = task_id_text in cls._failed_geometry_tasks
        cls._failed_geometry_tasks.discard(task_id_text)
        return failed

    def __init__(self, *, parent=None) -> None:
        super().__init__(parent)
        self._lang = LanguageManager()
        self._layer: Optional[QgsVectorLayer] = None
        self._syncing_from_backend = False
        self._syncing_geometry = False
        self._request = LatestRequest(self)
        self._request.finished.connect(self._on_backend_tasks)
        self._request.error.connect(self._on_backend_error)
        self._sync_snapshot = None

    def attach(self) -> Optional[QgsVectorLayer]:
        layer = WorksLayerService.resolve_main_layer(dialogs=None)
        if layer is self._layer:
            return layer

        self.detach()
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return None

        try:
            layer.committedGeometriesChanges.connect(self._on_committed_geometries_changes)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_sync_attach_failed",
            )
            return None

        self._layer = layer
        return layer

    def detach(self) -> None:
        self._request.invalidate()
        self._sync_snapshot = None
        layer = self._layer
        self._layer = None
        if not isinstance(layer, QgsVectorLayer):
            return
        try:
            layer.committedGeometriesChanges.disconnect(self._on_committed_geometries_changes)
        except (TypeError, RuntimeError):
            # TypeError: the signal was never connected; RuntimeError: the layer is already deleted.
            return

    def sync_from_backend(self) -> None:
        if self._syncing_from_backend:
            return

        layer = self.attach()
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return
        if self._is_layer_editable(layer, event="works_sync_skipped_layer_editable"):
            return

        task_id_field = WorksLayerService.resolve_task_id_field_name(layer)
        if not task_id_field:
            return

        try:
            features = list(layer.getFeatures())
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_sync_layer_read_failed",
            )
            return

        if not features:
            return

        feature_ids_by_task_id = self._feature_ids_by_task_id(features, task_id_field)
        if not feature_ids_by_task_id:
            return

        self._log_duplicate_task_ids(feature_ids_by_task_id)

        task_ids = list(feature_ids_by_task_id.keys())
        if not task_ids:
            return

        # Only plain IDs cross into the worker. All QGIS reads/writes stay here.
        self._sync_snapshot = (layer, task_id_field, features, task_ids, SessionManager.session_signature())
        self._request.submit(APIModuleActions.get_tasks_by_ids, task_ids)

    @pyqtSlot(str)
    def _on_backend_error(self, message):
        self._sync_snapshot = None
        PythonFailLogger.log_exception(
            RuntimeError(message), module=Module.WORKS.value, event="works_sync_backend_read_failed")

    @pyqtSlot(object)
    def _on_backend_tasks(self, tasks_by_id):
        snapshot = self._sync_snapshot
        self._sync_snapshot = None
        if snapshot is None:
            return
        layer, task_id_field, features, task_ids, session = snapshot
        if (session != SessionManager.session_signature() or layer is not self._layer
                or sip.isdeleted(layer) or not layer.isValid()
                or WorksLayerService.resolve_main_layer(dialogs=None) is not layer):
            return
        if self._is_layer_editable(layer, event="works_sync_apply_skipped_layer_editable"):
            return
        missing_ids = self._log_missing_backend_tasks(task_ids, tasks_by_id)
        if not tasks_by_id:
            # Nothing came back at all: a failed read, not deleted tasks. Never offer a clean-up then.
            return
        self._report_missing_tasks(missing_ids)

        pending_updates: list[tuple[int, dict[str, object], object]] = []
        skipped_geometries: list[str] = []

        for feature in features:
            # An edit committed while the request was running must not be overwritten.
            current = layer.getFeature(feature.id())
            if not current.isValid() or current != feature:
                continue
            task_id = str(feature.attribute(task_id_field) or "").strip()
            if not task_id:
                continue

            task = tasks_by_id.get(task_id)
            if not isinstance(task, dict):
                continue

            updates = self._build_layer_updates(task)
            geometry = WorksLayerService.geometry_for_layer(task.get("geometry"), layer)
            if isinstance(geometry, QgsGeometry):
                updates["__geometry"] = geometry
            elif task.get("geometry"):
                skipped_geometries.append(task_id)

            if updates:
                pending_updates.append((feature.id(), updates, feature))

        self._log_skipped_geometries(skipped_geometries)
        if not pending_updates:
            return

        self._apply_pending_updates(layer=layer, pending_updates=pending_updates)

    def sync_task_from_backend(self, task_id: str, *, task: Optional[dict] = None) -> None:
        if self._syncing_from_backend:
            return

        task_id_text = str(task_id or "").strip()
        if not task_id_text:
            return

        layer = self.attach()
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return
        if self._is_layer_editable(layer, event="works_sync_task_skipped_layer_editable", extra={"task_id": task_id_text}):
            return

        feature = WorksLayerService.find_feature_by_task_id(layer, task_id_text)
        if feature is None:
            return

        task_payload = task if isinstance(task, dict) else APIModuleActions.get_task_data(task_id_text)
        if not isinstance(task_payload, dict):
            return

        updates = self._build_layer_updates(task_payload)
        geometry = WorksLayerService.geometry_for_layer(task_payload.get("geometry"), layer)
        if isinstance(geometry, QgsGeometry):
            updates["__geometry"] = geometry
        elif task_payload.get("geometry"):
            self._log_skipped_geometries([task_id_text])

        if not updates:
            return

        self._apply_pending_updates(layer=layer, pending_updates=[(feature.id(), updates, feature)])

    def _apply_pending_updates(
        self,
        *,
        layer: QgsVectorLayer,
        pending_updates: list[tuple[int, dict[str, object], object]],
    ) -> None:
        if not pending_updates:
            return

        if self._is_layer_editable(layer, event="works_sync_apply_skipped_layer_editable"):
            return

        self._syncing_from_backend = True
        started_edit = False
        try:
            field_indices = {field.name().lower(): index for index, field in enumerate(layer.fields())}

            started_edit = bool(layer.startEditing())
            if not started_edit:
                return

            changed = False
            moved_locations: list[dict[str, object]] = []
            for feature_id, updates, feature in pending_updates:
                geometry_update = updates.pop("__geometry", None)
                if isinstance(geometry_update, QgsGeometry):
                    current_geometry = feature.geometry()
                    if not self._geometries_equal(current_geometry, geometry_update):
                        if layer.changeGeometry(feature_id, geometry_update):
                            changed = True
                            moved_locations.append(
                                {
                                    "feature_id": feature_id,
                                    "previous": current_geometry.asWkt() if current_geometry else "",
                                    "new": geometry_update.asWkt(),
                                }
                            )

                for canonical_name, new_value in updates.items():
                    field_index = field_indices.get(str(canonical_name).lower())
                    if field_index is None:
                        continue

                    field = layer.fields()[field_index]
                    coerced_value = WorksLayerService.coerce_value_for_field(field, new_value)
                    current_value = feature.attribute(field_index)
                    if self._values_equal(current_value, coerced_value):
                        continue

                    if layer.changeAttributeValue(feature_id, field_index, coerced_value):
                        changed = True

            if not started_edit:
                return

            if not changed:
                layer.rollBack()
                return

            if not layer.commitChanges():
                errors = "; ".join(layer.commitErrors() or [])
                layer.rollBack()
                raise RuntimeError(errors or "Could not commit Works sync changes")

            # Keeps the old location of every moved work, so a wrong backend value can be undone.
            for moved in moved_locations:
                PythonFailLogger.log("works_sync_location_moved", module=Module.WORKS.value, extra=moved)

            layer.triggerRepaint()
        except Exception as exc:
            if started_edit and layer.isEditable():
                try:
                    layer.rollBack()
                except Exception as rollback_exc:
                    PythonFailLogger.log_exception(
                        rollback_exc,
                        module=Module.WORKS.value,
                        event="works_sync_rollback_failed",
                    )
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_sync_from_backend_failed",
            )
        finally:
            self._syncing_from_backend = False

    def _on_committed_geometries_changes(self, _layer_id: str, changed_geometries: dict) -> None:
        if self._syncing_from_backend or self._syncing_geometry or not isinstance(changed_geometries, dict) or not changed_geometries:
            return

        layer = self._layer
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return

        task_id_field = WorksLayerService.resolve_task_id_field_name(layer)
        if not task_id_field:
            return

        self._syncing_geometry = True
        try:
            changed_feature_ids: list[int] = []
            for index, (feature_id, geometry) in enumerate(changed_geometries.items()):
                current_feature_id = int(feature_id)
                result = self._sync_feature_geometry_to_backend(
                    layer=layer,
                    feature_id=current_feature_id,
                    geometry=geometry,
                    task_id_field=task_id_field,
                )
                if result is False:
                    self.geometry_sync_failed.emit(self._lang.translate(
                        TranslationKeys.WORKS_GEOMETRY_SYNC_STOPPED).format(
                            feature_id=current_feature_id,
                            pending=len(changed_geometries) - index - 1))
                    break
                if result is True:
                    changed_feature_ids.append(current_feature_id)
            self._stamp_geometry_audit_fields(layer=layer, feature_ids=changed_feature_ids)
        finally:
            self._syncing_geometry = False

    def _sync_feature_geometry_to_backend(
        self,
        *,
        layer: QgsVectorLayer,
        feature_id: int,
        geometry: QgsGeometry,
        task_id_field: str,
    ) -> bool | None:
        feature = next(layer.getFeatures(QgsFeatureRequest(feature_id)), None)
        if feature is None:
            return

        task_id = str(feature.attribute(task_id_field) or "").strip()
        if not task_id:
            return

        try:
            status_color = self._known_status_colors.pop(task_id, None)
            if status_color is None:
                # Only the status colour is needed, for the icon Kavitro shows at the location.
                task = APIModuleActions.get_task_data(task_id)
                if not task:
                    raise RuntimeError(f"Task {task_id} could not be read before geometry sync")
                status_color = WorksLayerService.status_color_from_task(task)
            geometry_payload = WorksLayerService.backend_geometry_payload_from_geometry(geometry or feature.geometry(), layer)
            geometry_payload = WorksLayerService.styled_backend_geometry_payload(
                geometry_payload, color=status_color)
            if geometry_payload is None or not APIModuleActions.update_task_geometry(task_id, geometry_payload):
                raise RuntimeError(f"Task {task_id} geometry was not confirmed saved")
            return True
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc, module=Module.WORKS.value, event="works_sync_update_geometry_failed",
                extra={"task_id": task_id},
            )
            self._failed_geometry_tasks.add(task_id)
            return False

    @staticmethod
    def _build_layer_updates(task: dict) -> dict[str, object]:
        title = str(task.get("name") or task.get("title") or "").strip()
        created_at = WorksLayerService.created_date_from_task(task)
        updated_at = WorksLayerService.updated_date_from_task(task)

        updates = {
            WorksLayerService.FIELD_EXT_SYSTEM: WorksLayerService.EXT_SYSTEM_NAME,
            WorksLayerService.FIELD_EXT_JOB_NAME: title,
            WorksLayerService.FIELD_EXT_JOB_TYPE: WorksLayerService.type_id_from_task(task),
            WorksLayerService.FIELD_EXT_JOB_STATE: WorksLayerService.status_id_from_task(task),
            WorksLayerService.FIELD_ACTIVE: WorksLayerService.active_from_task(task),
            WorksLayerService.FIELD_DETAILED: WorksLayerService.detailed_from_task(task),
            WorksLayerService.FIELD_BEGIN_DATE: WorksLayerService.begin_date_from_task(task),
            WorksLayerService.FIELD_END_DATE: WorksLayerService.end_date_from_task(task),
        }

        if created_at is not None:
            updates[WorksLayerService.FIELD_ADDED_DATE] = created_at
        if updated_at is not None:
            updates[WorksLayerService.FIELD_UPDATE_DATE] = updated_at

        return updates

    @staticmethod
    def _feature_ids_by_task_id(features: list, task_id_field: str) -> dict[str, list[int]]:
        feature_ids_by_task_id: dict[str, list[int]] = {}
        for feature in features:
            try:
                task_id = str(feature.attribute(task_id_field) or "").strip()
            except KeyError:
                continue
            if not task_id:
                continue
            feature_ids_by_task_id.setdefault(task_id, []).append(int(feature.id()))
        return feature_ids_by_task_id

    @staticmethod
    def _layer_name(layer: QgsVectorLayer) -> str:
        try:
            return str(layer.name() or "").strip()
        except RuntimeError:
            return ""

    def _is_layer_editable(self, layer: QgsVectorLayer, *, event: str, extra: Optional[dict] = None) -> bool:
        try:
            editable = bool(layer.isEditable())
        except RuntimeError:
            return False
        if not editable:
            return False
        payload = {
            "layer": self._layer_name(layer),
        }
        if extra:
            payload.update(extra)
        PythonFailLogger.log(
            event,
            module=Module.WORKS.value,
            extra=payload,
        )
        return True

    def _log_duplicate_task_ids(self, feature_ids_by_task_id: dict[str, list[int]]) -> None:
        duplicates = {
            task_id: feature_ids
            for task_id, feature_ids in feature_ids_by_task_id.items()
            if len(feature_ids) > 1
        }
        if not duplicates:
            return
        for task_id, feature_ids in list(duplicates.items())[:20]:
            PythonFailLogger.log(
                "works_sync_duplicate_task_ids",
                module=Module.WORKS.value,
                extra={
                    "task_id": task_id,
                    "feature_ids": ",".join(str(feature_id) for feature_id in feature_ids[:20]),
                    "count": len(feature_ids),
                },
            )
        if len(duplicates) > 20:
            PythonFailLogger.log(
                "works_sync_duplicate_task_ids_truncated",
                module=Module.WORKS.value,
                extra={"count": len(duplicates)},
            )

    @staticmethod
    def _log_skipped_geometries(task_ids: list[str]) -> None:
        if not task_ids:
            return
        PythonFailLogger.log(
            "works_sync_geometry_skipped",
            module=Module.WORKS.value,
            extra={"count": len(task_ids), "sample": ",".join(task_ids[:20])},
        )

    @staticmethod
    def _log_missing_backend_tasks(task_ids: list[str], tasks_by_id: dict[str, dict]) -> list[str]:
        returned_ids = {str(task_id).strip() for task_id in (tasks_by_id or {}).keys() if str(task_id).strip()}
        missing_ids = [str(task_id) for task_id in task_ids if str(task_id) not in returned_ids]
        if not missing_ids:
            return []
        PythonFailLogger.log(
            "works_sync_missing_backend_tasks",
            module=Module.WORKS.value,
            extra={
                "count": len(missing_ids),
                "sample": ",".join(missing_ids[:20]),
                "requested": len(task_ids),
                "returned": len(returned_ids),
            },
        )
        return missing_ids

    def _report_missing_tasks(self, missing_ids: list[str]) -> None:
        """Tell the module once per QGIS session; after this sync has finished writing the layer."""
        new_ids = [task_id for task_id in missing_ids if task_id not in WorksSyncService._reported_missing_tasks]
        if not new_ids:
            return
        WorksSyncService._reported_missing_tasks.update(new_ids)
        QTimer.singleShot(0, lambda: self.missing_tasks_found.emit(new_ids))

    def remove_missing_task_features(self, task_ids: list[str]) -> tuple[bool, int, str]:
        """Delete the works layer features of these task ids (the user confirmed). (ok, count, error)."""
        layer = self.attach()
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            return False, 0, ""
        task_id_field = WorksLayerService.resolve_task_id_field_name(layer)
        if not task_id_field:
            return False, 0, ""
        ok, feature_ids, error = FeatureActions.delete_features_by_field_values(layer, task_id_field, list(task_ids))
        PythonFailLogger.log(
            "works_missing_tasks_removed" if ok else "works_missing_tasks_remove_failed",
            module=Module.WORKS.value,
            extra={"tasks": ",".join(task_ids[:20]), "features": len(feature_ids)},
        )
        return ok, len(feature_ids), error

    def _stamp_geometry_audit_fields(self, *, layer: QgsVectorLayer, feature_ids: list[int]) -> None:
        if not feature_ids:
            return

        try:
            field_indices = {field.name().lower(): index for index, field in enumerate(layer.fields())}
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_sync_geometry_audit_field_map_failed",
            )
            return

        updated_by_index = field_indices.get(WorksLayerService.FIELD_UPDATED_BY.lower())
        update_date_index = field_indices.get(WorksLayerService.FIELD_UPDATE_DATE.lower())
        if updated_by_index is None and update_date_index is None:
            return

        started_edit = False
        changed = False
        username = WorksLayerService.current_username()
        timestamp = datetime.now()

        try:
            if not layer.isEditable():
                started_edit = bool(layer.startEditing())
                if not started_edit:
                    return

            for feature_id in feature_ids:
                if updated_by_index is not None and layer.changeAttributeValue(int(feature_id), updated_by_index, username):
                    changed = True
                if update_date_index is not None:
                    coerced_timestamp = WorksLayerService.coerce_value_for_field(layer.fields()[update_date_index], timestamp)
                    if layer.changeAttributeValue(int(feature_id), update_date_index, coerced_timestamp):
                        changed = True

            if not started_edit:
                return

            if not changed:
                layer.rollBack()
                return

            if not layer.commitChanges():
                errors = "; ".join(layer.commitErrors() or [])
                layer.rollBack()
                raise RuntimeError(errors or "Could not commit works geometry audit changes")

            layer.triggerRepaint()
        except Exception as exc:
            if started_edit and layer.isEditable():
                try:
                    layer.rollBack()
                except Exception as rollback_exc:
                    PythonFailLogger.log_exception(
                        rollback_exc,
                        module=Module.WORKS.value,
                        event="works_sync_geometry_audit_rollback_failed",
                    )

            PythonFailLogger.log_exception(
                exc,
                module=Module.WORKS.value,
                event="works_sync_geometry_audit_failed",
            )

    @staticmethod
    def _values_equal(current_value, new_value) -> bool:
        current_dt = WorksSyncService._normalize_datetime_value(current_value)
        new_dt = WorksSyncService._normalize_datetime_value(new_value)
        if current_dt is not None or new_dt is not None:
            return current_dt == new_dt

        if isinstance(new_value, bool):
            if isinstance(current_value, bool):
                return current_value is new_value
            current_text = str(current_value or "").strip().lower()
            return (current_text in {"1", "true", "yes"}) is new_value

        if isinstance(new_value, int) and not isinstance(new_value, bool):
            return WorksLayerService.coerce_optional_int(current_value) == new_value

        current_text = "" if current_value is None else str(current_value).strip()
        new_text = "" if new_value is None else str(new_value).strip()
        return current_text == new_text

    @staticmethod
    def _normalize_datetime_value(value) -> Optional[datetime]:
        if value is None:
            return None

        if isinstance(value, datetime):
            return value.replace(microsecond=0, tzinfo=None)

        to_py_datetime = getattr(value, "toPyDateTime", None)
        if callable(to_py_datetime):
            try:
                parsed = to_py_datetime()
            except ValueError:
                # An invalid QDateTime has no Python equivalent.
                parsed = None
            if isinstance(parsed, datetime):
                return parsed.replace(microsecond=0, tzinfo=None)

        parsed = WorksLayerService.parse_backend_datetime(value)
        if isinstance(parsed, datetime):
            return parsed.replace(microsecond=0, tzinfo=None)
        return None

    @staticmethod
    def _geometries_equal(existing_geometry: Optional[QgsGeometry], new_geometry: QgsGeometry) -> bool:
        if not isinstance(existing_geometry, QgsGeometry) or existing_geometry.isEmpty():
            return False
        if not isinstance(new_geometry, QgsGeometry) or new_geometry.isEmpty():
            return False
        try:
            # The inner geometries allow GeoJSON rounding in every QGIS; QGIS 4 compares equals() exactly.
            return existing_geometry.constGet() == new_geometry.constGet()
        except Exception as exc:
            # Fallback kept: "not equal" makes the caller rewrite the geometry.
            PythonFailLogger.log_exception(exc, module=Module.WORKS.value, event="works_geometry_compare_failed")
            return False
