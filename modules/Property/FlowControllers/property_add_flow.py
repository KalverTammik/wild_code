import os
from typing import Optional

from qgis.PyQt.QtCore import QCoreApplication, QEventLoop, QThread

from ....python.api_client import APIClient
from ....python.api_rate_limit import ApiRateLimitError, RequestCancelled
from ....languages.translation_keys import TranslationKeys
from ....utils.api_error_handling import user_message
from ....constants.layer_constants import IMPORT_PROPERTY_TAG
from ....utils.settings_service import SettingsService
from ....constants.cadastral_fields import Katastriyksus
from ....languages.language_manager import LanguageManager
from ....utils.MapTools.MapHelpers import MapHelpers, FeatureActions
from ....constants.module_names import Module
from ....python.GraphQLQueryLoader import GraphQLQueryLoader
from .property_backend_update import UpdatePropertyData
from ....utils.TagsEngines import TagsEngines
from ....ui.module_switch_helper import ModuleSwitchHelper
from ....Logs.python_fail_logger import PythonFailLogger
from ....utils.property.ArchiveLayerHandler import ArchiveLayerHandler
from ....utils.property.PropertyDataLoader import PropertyDataLoader
from ....ui.messages_helper import ModernMessageDialog


def _archive_error(key: str, *, tunnus: str = "", details: str = "") -> str:
    """One translated line for the archive summary the user sees; `details` follows after a space."""
    details = str(details or "").strip()
    return LanguageManager().translate(key).format(
        tunnus=tunnus, details=f" {details}" if details else "")



def _paint_if_gui_thread() -> None:
    """Let a window repaint between requests without taking the user's clicks; nothing on a worker."""
    app = QCoreApplication.instance()
    if app is not None and QThread.currentThread() is app.thread():
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

class MainAddPropertiesFlow:
    """
    Handles user interaction events and coordinates between data loading and UI updates.
    Separated for better maintainability.
    """

    @staticmethod
    def preflight_archive_layer_before_dialog() -> bool:
        """Ensure archive layer is configured/available BEFORE opening modal dialogs.

        Returns True when archive layer is ready; False when user chose to open Settings
        or cancel (caller should abort opening the dialog).
        """

        target_layer_name = SettingsService().module_main_layer_name(Module.PROPERTY.value)
        active_layer = MapHelpers.resolve_layer(target_layer_name)
        if not active_layer or not active_layer.isValid():
            lm = LanguageManager()
            ModernMessageDialog.show_warning(
                lm.translate(TranslationKeys.PROPERTY_MAIN_LAYER_MISSING_TITLE),
                lm.translate(TranslationKeys.PROPERTY_MAIN_LAYER_MISSING_BODY),
            )
            return False

        archive_layer = MainAddPropertiesFlow._ensure_archive_layer_ready(active_layer)
        if not archive_layer:
            return False

        # Keep both visible so user immediately sees what will be used.
        MapHelpers.ensure_layer_visible(active_layer, make_active=True)
        MapHelpers.ensure_layer_visible(archive_layer, make_active=False)
        return True

    @staticmethod
    def _ensure_archive_layer_ready(active_layer):
        """Return a valid archive layer, or None if user cancels."""

        settings = SettingsService()
        archive_layer_name = (settings.module_archive_layer_name(Module.PROPERTY.value) or "").strip()
        archive_layer = MapHelpers.resolve_layer(archive_layer_name) if archive_layer_name else None

        if not active_layer:
            return None

        if archive_layer_name and archive_layer and archive_layer.isValid():
            return archive_layer

        # User-driven resolution: either open Settings (layer configurer) or create/load an archive layer in the same GPKG.
        lm = LanguageManager()
        choice = MainAddPropertiesFlow._ask_archive_layer_choice(lm, archive_layer_name)

        if choice == (lm.translate(TranslationKeys.OPEN_SETTINGS)):
            MainAddPropertiesFlow._open_property_settings(lm)
            return None

        if choice in (None, (lm.translate(TranslationKeys.CANCEL_BUTTON))):
            return None

        if choice == (lm.translate(TranslationKeys.CREATE_LOAD_IN_GPKG)):
            return MainAddPropertiesFlow._create_archive_layer_in_gpkg(
                active_layer, archive_layer_name, settings, lm)

        return archive_layer

    @staticmethod
    def _ask_archive_layer_choice(lm, archive_layer_name: str):
        """Ask how to resolve the missing archive layer; returns the chosen button text or None."""
        title = lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_REQUIRED_TITLE)

        if not archive_layer_name:
            body = lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_REQUIRED_BODY_NO_NAME)
        else:
            body = lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_REQUIRED_BODY_NAME).format(
                name=archive_layer_name
            )

        return ModernMessageDialog.ask_choice_modern(
            title,
            body,
            buttons=[
                lm.translate(TranslationKeys.OPEN_SETTINGS),
                lm.translate(TranslationKeys.CREATE_LOAD_IN_GPKG),
                lm.translate(TranslationKeys.CANCEL_BUTTON),
            ],
            default=lm.translate(TranslationKeys.OPEN_SETTINGS),
            cancel=lm.translate(TranslationKeys.CANCEL_BUTTON),
        )

    @staticmethod
    def _open_property_settings(lm) -> None:
        try:
            ModuleSwitchHelper.switch_module(
                Module.SETTINGS.name,
                focus_module=Module.PROPERTY.name,
            )
        except Exception as e:  # module switch boundary: shown and logged
            PythonFailLogger.log_exception(e, module=Module.PROPERTY.value, event="property_open_settings_failed")
            ModernMessageDialog.show_warning(
                lm.translate(TranslationKeys.PROPERTY_OPEN_SETTINGS_FAILED_TITLE),
                lm.translate(TranslationKeys.PROPERTY_OPEN_SETTINGS_FAILED_BODY).format(error=e),
            )

    @staticmethod
    def _create_archive_layer_in_gpkg(active_layer, default_name: str, settings, lm):
        """Create or load the archive layer next to MAIN in its GeoPackage; None when it cannot."""
        # Only supported when MAIN layer is sourced from a GeoPackage.
        if not MainAddPropertiesFlow._is_gpkg_layer(active_layer):
            ModernMessageDialog.show_warning(
                lm.translate(TranslationKeys.PROPERTY_CANNOT_CREATE_ARCHIVE_TITLE),
                lm.translate(TranslationKeys.PROPERTY_CANNOT_CREATE_ARCHIVE_BODY),
            )
            return None

        layer_name = MainAddPropertiesFlow._prompt_archive_layer_name(lm, default_name)
        if not layer_name:
            return None

        created_layer = MainAddPropertiesFlow._resolve_or_create_archive_layer(active_layer, layer_name, lm)
        if created_layer is None:
            return None

        MainAddPropertiesFlow._remember_archive_layer_name(settings, layer_name)
        return created_layer

    @staticmethod
    def _is_gpkg_layer(layer) -> bool:
        try:
            provider = layer.dataProvider()
            uri = (provider.dataSourceUri() if provider is not None else "") or ""
        except RuntimeError:  # the layer was deleted
            uri = ""
        gpkg_path = (uri.split("|")[0] if uri else "").strip()
        return bool(gpkg_path) and os.path.splitext(gpkg_path)[1].lower() == ".gpkg"

    @staticmethod
    def _prompt_archive_layer_name(lm, default_name: str) -> str | None:
        """The archive layer name the user typed, or None when cancelled or left empty."""
        layer_name, ok = ModernMessageDialog.get_text_modern(
            lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_NAME_PROMPT_TITLE),
            lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_NAME_PROMPT_LABEL),
            text=default_name,
        )
        if not ok:
            return None

        layer_name = (layer_name or "").strip()
        if not layer_name:
            ModernMessageDialog.show_warning(lm.translate(TranslationKeys.PROPERTY_INVALID_ARCHIVE_NAME_TITLE), lm.translate(TranslationKeys.PROPERTY_INVALID_ARCHIVE_NAME_BODY))
            return None
        return layer_name

    @staticmethod
    def _resolve_or_create_archive_layer(active_layer, layer_name: str, lm):
        """A valid archive layer called `layer_name`, or None after telling the user why not."""
        try:
            created_layer = ArchiveLayerHandler.resolve_or_create_archive_layer(active_layer, layer_name)
        except Exception as e:  # GeoPackage layer creation boundary: shown and logged
            PythonFailLogger.log_exception(e, module=Module.PROPERTY.value, event="property_archive_layer_create_failed", extra={"name": layer_name})
            ModernMessageDialog.show_error(
                lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_CREATE_FAILED_TITLE),
                lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_CREATE_FAILED_BODY).format(
                    name=layer_name,
                    error=e,
                ),
            )
            return None

        if not created_layer or not created_layer.isValid():
            ModernMessageDialog.show_error(
                lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_CREATE_FAILED_TITLE),
                lm.translate(TranslationKeys.PROPERTY_ARCHIVE_LAYER_CREATE_FAILED_BODY_GENERIC).format(
                    name=layer_name
                ),
            )
            return None
        return created_layer

    @staticmethod
    def _remember_archive_layer_name(settings, layer_name: str) -> None:
        # Persist to settings so next run doesn't need prompts.
        try:
            settings.module_archive_layer_name(Module.PROPERTY.value, value=layer_name)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="archive_layer_name_save_failed",
                extra={"layer": layer_name},
            )

        # If Settings UI is open, immediately sync the archive dropdown.
        try:
            from ....dialog import PluginDialog

            dlg = PluginDialog.get_instance() if PluginDialog else None
            sm = dlg.settingsModule if dlg else None
            if sm is not None:
                sm.sync_module_layer_dropdown(
                    Module.PROPERTY.value,
                    layer_name,
                    kind="archive",
                    force=True,
                )
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="archive_layer_sync_failed",
                extra={"layer": layer_name},
            )

    @staticmethod
    def _prepare_layers(main_layer=None) -> tuple[object, object, object]:
        # 1) Resolve the import layer without changing its provider subset. The
        # selected feature payloads are passed directly to the add flow. Leaving
        # a village-specific subset behind would make the next village load look
        # incomplete and could invalidate archive decisions.
        import_layer = MapHelpers.get_layer_by_tag(IMPORT_PROPERTY_TAG)

        # 2) Activate main target layer. A caller that already resolved and pinned a
        # specific layer instance (e.g. the archive plan) passes it as `main_layer`, so
        # a second, independent name-based lookup here can never land on a different
        # layer than the one the plan was built against when two layers share that name.
        if main_layer is not None and main_layer.isValid():
            active_layer = main_layer
        else:
            target_layer_name = SettingsService().module_main_layer_name(Module.PROPERTY.value)
            active_layer = MapHelpers.resolve_layer(target_layer_name)

        # 3) Ensure archive layer exists/valid (may prompt user)
        archive_layer = MainAddPropertiesFlow._ensure_archive_layer_ready(active_layer) if active_layer else None
        if active_layer and not archive_layer:
            return import_layer, active_layer, None

        #4) Ensure archive layers are visible
        if active_layer:
            MapHelpers.ensure_layer_visible(active_layer, make_active=True)
        if archive_layer:
            MapHelpers.ensure_layer_visible(archive_layer, make_active=False)

        return import_layer, active_layer, archive_layer


    @staticmethod
    def archive_missing_from_import(tunnus_iterable, *, backend_allowed: Optional[set[str]] = None,
                                     main_layer=None) -> dict:
        """Archive properties that are absent from the current import.

        Moves matching MAIN-layer features to the archive layer and archives
        matching backend records. `backend_allowed` limits which tunnus values
        are eligible for backend archiving; when None, all provided tunnus are
        eligible (legacy behavior). `main_layer`, when given, is the exact layer
        instance the archive plan was computed against, and is used as-is instead
        of a fresh name-based lookup (see `_prepare_layers`).
        """

        unique_tunnus = sorted({str(t).strip() for t in (tunnus_iterable or []) if str(t).strip()})
        summary = {
            "total": len(unique_tunnus),
            "archived_backend": 0,
            "backend_failed": 0,
            "backend_skipped": 0,
            "backend_pending": [],
            "moved_map": 0,
            "errors": [],
        }

        if not unique_tunnus:
            return summary

        layers = MainAddPropertiesFlow._prepare_layers(main_layer)
        if not layers:
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_LAYERS_NOT_READY))
            return summary

        _import_layer, target_layer, archive_layer = layers
        if not target_layer or not archive_layer:
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_LAYERS_NOT_READY))
            return summary

        # Never commit or roll back edit buffers that may belong to the user.
        if target_layer.isEditable() or archive_layer.isEditable():
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_ALREADY_EDITING))
            return summary

        try:
            moved = MainAddPropertiesFlow._move_features_to_archive(
                target_layer, archive_layer, unique_tunnus, summary)
            if moved is None:
                return summary
            source_ids, moved_tunnused = moved
            summary["moved_map"] = len(source_ids)
            MainAddPropertiesFlow._archive_backend_records(moved_tunnused, backend_allowed, summary)
        except Exception as e:  # map edit boundary (provider edit/commit): roll back, report and log
            PythonFailLogger.log_exception(e, module=Module.PROPERTY.value, event="property_archive_move_failed")
            MainAddPropertiesFlow._roll_back_archive_edits(target_layer, archive_layer)
            summary["errors"].append(user_message(e))

        return summary

    @staticmethod
    def _move_features_to_archive(target_layer, archive_layer, unique_tunnus, summary: dict):
        """Copy the MAIN features of `unique_tunnus` to the archive layer, then delete the originals.

        Returns (deleted MAIN feature ids, moved tunnus set), or None after adding the
        reason to `summary["errors"]`.
        """
        if not archive_layer.startEditing():
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_ARCHIVE_EDIT))
            return None

        source_ids, moved_tunnused = MainAddPropertiesFlow._stage_archive_copies(
            target_layer, archive_layer, unique_tunnus, summary)

        if summary["errors"]:
            archive_layer.rollBack()
            return None

        if not archive_layer.commitChanges():
            msg = "; ".join(archive_layer.commitErrors() or [])
            archive_layer.rollBack()
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_ARCHIVE_COMMIT, details=msg))
            return None

        # Archive copies are durable. Only now begin deleting their originals.
        if not MainAddPropertiesFlow._delete_archived_originals(target_layer, source_ids, summary):
            return None
        return source_ids, moved_tunnused

    @staticmethod
    def _stage_archive_copies(target_layer, archive_layer, unique_tunnus, summary: dict):
        """Add an archive copy of every matching MAIN feature to the open archive edit buffer.

        Stops at the first tunnus that is missing or fails to copy and records it in
        `summary["errors"]`. Returns (source feature ids, tunnus set) of the staged copies.
        """
        source_ids = []
        moved_tunnused = set()
        try:
            matches_by_tunnus = PropertyDataLoader.read_features_by_field_values(
                target_layer, Katastriyksus.tunnus, unique_tunnus, include_geometry=True, group=True)
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="archive_find_matches_failed",
            )
            matches_by_tunnus = {}

        for tunnus in unique_tunnus:
            matches = matches_by_tunnus.get(tunnus, [])

            if not matches:
                summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_NOT_FOUND, tunnus=tunnus))
                return source_ids, moved_tunnused

            # Stage every archive copy first. No MAIN deletion starts until all
            # copies have been committed successfully.
            for feat in matches:
                ok, msg = FeatureActions.copy_feature_to_layer(
                    feat,
                    archive_layer,
                    attribute_overrides={
                        ArchiveLayerHandler.ARCHIVE_DATE_FIELD:
                            ArchiveLayerHandler.current_archive_timestamp(),
                    },
                )
                if not ok:
                    PythonFailLogger.log(
                        "archive_copy_feature_failed",
                        module=Module.PROPERTY.value,
                        message=msg,
                        extra={"tunnus": tunnus},
                    )
                    summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_COPY, tunnus=tunnus))
                    return source_ids, moved_tunnused
                source_ids.append(feat.id())
                moved_tunnused.add(tunnus)

        return source_ids, moved_tunnused

    @staticmethod
    def _delete_archived_originals(target_layer, source_ids, summary: dict) -> bool:
        if not target_layer.startEditing():
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_MAIN_EDIT))
            return False
        if not target_layer.deleteFeatures(source_ids):
            target_layer.rollBack()
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_MAIN_DELETE))
            return False
        if not target_layer.commitChanges():
            msg = "; ".join(target_layer.commitErrors() or [])
            target_layer.rollBack()
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_MAIN_COMMIT, details=msg))
            return False
        return True

    @staticmethod
    def _archive_backend_records(moved_tunnused, backend_allowed: Optional[set[str]], summary: dict) -> None:
        """Archive the backend record of each moved tunnus, stopping at the first failure.

        What was not attempted after a failure stays in `summary["backend_pending"]`.
        """
        # Apply backend actions only after the corresponding map move is durable.
        backend_tunnused = sorted(t for t in moved_tunnused
                                  if backend_allowed is None or t in backend_allowed)
        summary["backend_skipped"] = len(moved_tunnused) - len(backend_tunnused)
        for index, tunnus in enumerate(backend_tunnused):
            summary["backend_pending"] = backend_tunnused[index + 1:]
            if not MainAddPropertiesFlow._archive_backend_record(tunnus, summary):
                break
        if summary["backend_pending"]:
            summary["errors"].append(LanguageManager().translate(
                TranslationKeys.PROPERTY_ARCHIVE_PENDING).format(
                    tunnused=", ".join(summary["backend_pending"])))

    @staticmethod
    def _archive_backend_record(tunnus: str, summary: dict) -> bool:
        """Archive the one active backend record of `tunnus`; False means stop the run."""
        try:
            backend_info = BackendPropertyVerifier.verify_properties_by_cadastral_number(tunnus)
        except Exception as exc:  # API lookup boundary: reported in the summary and logged
            PythonFailLogger.log_exception(exc, module=Module.PROPERTY.value, event="property_archive_backend_lookup_failed", extra={"tunnus": tunnus})
            summary["backend_failed"] += 1
            summary["errors"].append(_archive_error(
                TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_LOOKUP, tunnus=tunnus, details=user_message(exc)))
            return False

        if not isinstance(backend_info, dict) or backend_info.get("exists") is None:
            summary["backend_failed"] += 1
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_LOOKUP, tunnus=tunnus))
            return False

        active_ids = [
            str(value).strip()
            for value in (backend_info.get("active_ids") or [])
            if str(value).strip()
        ]
        if len(active_ids) == 0:
            summary["backend_skipped"] += 1
            return True
        if len(active_ids) > 1:
            summary["backend_failed"] += 1
            summary["errors"].append(_archive_error(TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_MULTIPLE, tunnus=tunnus))
            return False

        details = ""
        try:
            archived = bool(UpdatePropertyData.archive_property(active_ids[0]))
        except Exception as exc:  # API archive boundary: reported in the summary and logged
            PythonFailLogger.log_exception(exc, module=Module.PROPERTY.value, event="property_archive_backend_archive_failed", extra={"tunnus": tunnus})
            archived = False
            details = user_message(exc)
        if archived:
            summary["archived_backend"] += 1
            return True
        summary["backend_failed"] += 1
        summary["errors"].append(_archive_error(
            TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_ARCHIVE, tunnus=tunnus, details=details))
        return False

    @staticmethod
    def _roll_back_archive_edits(target_layer, archive_layer) -> None:
        """Drop the edit buffers this run opened after an unexpected error."""
        try:
            if target_layer.isEditable():
                target_layer.rollBack()
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="archive_target_rollback_failed",
            )
        try:
            if archive_layer.isEditable():
                archive_layer.rollBack()
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="archive_layer_rollback_failed",
            )


    @staticmethod
    def add_single_property_item(item, siht_data, *, raise_on_error=False):

        module = Module.PROPERTY.name

        file_name =  'Add_property.graphql'
        query = GraphQLQueryLoader().load_query_by_module(module, file_name)

        variables = {
            "input": item
        }
        stage = "createProperty"
        property_id = None
        try:
            client = APIClient()
            # A lost response may still mean the create succeeded; never blindly create again.
            data = client.send_query(query, variables=variables, retry_network=False)

            created = data.get("createProperty") or {}
            property_id = created.get("id")
            if not property_id:
                raise RuntimeError(LanguageManager().translate(TranslationKeys.PROPERTY_ADD_RESPONSE_INVALID))
            stage = "updatePropertyIntendedUses"
            UpdatePropertyData.add_additional_property_data(property_id, siht_data)

            return property_id

        except RequestCancelled as exc:
            stage_key = (TranslationKeys.PROPERTY_ADD_STAGE_CREATE if stage == "createProperty"
                         else TranslationKeys.PROPERTY_ADD_STAGE_USES)
            message = LanguageManager().translate(TranslationKeys.PROPERTY_ADD_STAGE_CANCELLED).format(
                stage=LanguageManager().translate(stage_key))
            raise RequestCancelled(message) from exc
        except Exception as e:
            PythonFailLogger.log_exception(
                e,
                module=Module.PROPERTY.value,
                event="add_property_create_failed",
                extra={"tunnus": (item.get("cadastralUnit") or {}).get("number"),
                       "stage": stage, "item_id": property_id},
            )
            if raise_on_error or isinstance(e, ApiRateLimitError):
                stage_key = (TranslationKeys.PROPERTY_ADD_STAGE_CREATE if stage == "createProperty"
                             else TranslationKeys.PROPERTY_ADD_STAGE_USES)
                raise RuntimeError(f"{LanguageManager().translate(stage_key)}: {e}") from e
            return None


class BackendPropertyVerifier:
    """Reads the backend records of one cadastral number and splits them by state.

    The backend keeps the active/archived state in the property's own ``status`` field
    (PropertyStatus: ACTIVE or ARCHIVED), so one query per cadastral number is enough.
    A record saved before that field existed falls back to the archive tag rule.
    """

    @staticmethod
    def _is_archived(node: dict) -> bool:
        status = str((node or {}).get("status") or "").strip().upper()
        if status:
            return status == "ARCHIVED"
        return BackendPropertyVerifier._is_archived_by_tag(node)

    @staticmethod
    def _is_archived_by_tag(node: dict) -> bool:
        if not isinstance(node, dict):
            return False

        tag_name = (TagsEngines.ARHIVEERITUD_TAG_NAME or "").strip().lower()
        for edge in ((node.get("tags") or {}).get("edges") or []):
            tag_node = (edge or {}).get("node")
            if not isinstance(tag_node, dict):
                continue
            if tag_name and (tag_node.get("name") or "").strip().lower() == tag_name:
                return True

        prefix = (TagsEngines.ARHIVEERITUD_NAME_ADDITION or "").strip().lower()
        display = (node.get("displayAddress") or "").strip().lower()
        return bool(prefix and display.startswith(prefix))

    @staticmethod
    def _compact(node: dict) -> dict:
        return {
            "id": node.get("id"),
            "cadastralUnitNumber": node.get("cadastralUnitNumber"),
            "displayAddress": node.get("displayAddress"),
        }

    @staticmethod
    def _summary(active_nodes: list, archived_nodes: list) -> dict:
        if not active_nodes and not archived_nodes:
            return {
                "exists": False,
                "archived_only": False,
                "active_count": 0,
                "archived_count": 0,
                "property": None,
                "tags": [],
                "error": None,
            }

        chosen = active_nodes[0] if active_nodes else archived_nodes[0]
        tags = []
        for edge in ((chosen.get("tags") or {}).get("edges") or []):
            tag_node = (edge or {}).get("node")
            if isinstance(tag_node, dict) and tag_node:
                tags.append(tag_node)

        active_props = [BackendPropertyVerifier._compact(node) for node in active_nodes]
        archived_props = [BackendPropertyVerifier._compact(node) for node in archived_nodes]

        # `exists` stays backwards compatible: True only when an ACTIVE record exists.
        return {
            "exists": bool(active_nodes),
            "archived_only": not active_nodes and bool(archived_nodes),
            "active_count": len(active_nodes),
            "archived_count": len(archived_nodes),
            "active_ids": [prop.get("id") for prop in active_props if prop.get("id")],
            "archived_ids": [prop.get("id") for prop in archived_props if prop.get("id")],
            "active_properties": active_props,
            "archived_properties": archived_props,
            "property": BackendPropertyVerifier._compact(chosen),
            "FirstRegistration": chosen.get("cadastralUnitFirstRegistration"),
            "LastUpdated": chosen.get("cadastralUnitLastUpdated"),
            "tags": tags,
            "error": None,
        }

    @staticmethod
    def verify_properties_by_cadastral_number(item):

        item = ("" if item is None else str(item)).strip()
        if not item:
            return {"exists": False, "property": None, "tags": [], "error": None}

        query = GraphQLQueryLoader().load_query_by_module(Module.PROPERTY.name, "id_number.graphql")

        # The backend can hold both an active and an archived record for one cadastral
        # number, so read every match and split them by their status field.
        variables = {
            "first": 50,
            "after": None,
            "search": None,
            "where": {
                "AND": [
                    {
                        "column": "CADASTRAL_UNIT_NUMBER",
                        "operator": "EQ",
                        "value": item,
                    }
                ]
            },
        }

        try:
            client = APIClient()
            nodes: list[dict] = []
            while True:
                _paint_if_gui_thread()
                payload = client.send_query(query, variables=variables)
                props = (payload or {}).get("properties") or {}
                page_info = props.get("pageInfo") or {}
                for edge in (props.get("edges") or []):
                    node = (edge or {}).get("node")
                    if isinstance(node, dict) and node:
                        nodes.append(node)

                variables["after"] = page_info.get("endCursor")
                if not page_info.get("hasNextPage") or not variables["after"] or len(nodes) >= 200:
                    break

            archived_nodes = [node for node in nodes if BackendPropertyVerifier._is_archived(node)]
            active_nodes = [node for node in nodes if node not in archived_nodes]
            return BackendPropertyVerifier._summary(active_nodes, archived_nodes)


        except (ApiRateLimitError, RequestCancelled):
            raise
        except Exception as e:
            PythonFailLogger.log_exception(
                e,
                module=Module.PROPERTY.value,
                event="backend_verify_query_failed",
                extra={"tunnus": str(item or "")},
            )
            return {"exists": None, "property": None, "FirstRegistration": None, "LastUpdated": None, "tags": [], "error": str(e)}
