from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from Kavitro_dev.modules.Property.FlowControllers import property_add_flow as flow_module
from Kavitro_dev.modules.Property.FlowControllers.property_add_flow import MainAddPropertiesFlow
from Kavitro_dev.modules.Property.FlowControllers.property_backend_update import UpdatePropertyData
from Kavitro_dev.languages.language_manager import LanguageManager
from Kavitro_dev.languages.translation_keys import TranslationKeys
from Kavitro_dev.modules.Property.FlowControllers import property_action_service as action_service_module
from Kavitro_dev.modules.Property.FlowControllers.property_action_service import PropertyActionService


class _Feature:
    def __init__(self, feature_id: int):
        self._feature_id = feature_id

    def id(self) -> int:
        return self._feature_id


class _Layer:
    def __init__(self, *, commit_ok: bool = True, editable: bool = False):
        self._editable = editable
        self._commit_ok = commit_ok
        self.start_calls = 0
        self.commit_calls = 0
        self.rollback_calls = 0
        self.delete_calls: list[list[int]] = []

    def isValid(self) -> bool:
        return True

    def isEditable(self) -> bool:
        return self._editable

    def startEditing(self) -> bool:
        self.start_calls += 1
        self._editable = True
        return True

    def commitChanges(self) -> bool:
        self.commit_calls += 1
        if self._commit_ok:
            self._editable = False
        return self._commit_ok

    def commitErrors(self) -> list[str]:
        return ["test commit failure"] if not self._commit_ok else []

    def rollBack(self) -> bool:
        self.rollback_calls += 1
        self._editable = False
        return True

    def deleteFeatures(self, feature_ids) -> bool:
        self.delete_calls.append(list(feature_ids))
        return True


class PropertyArchiveExecutionTest(unittest.TestCase):
    def test_backend_failure_stops_remaining_archives_with_explicit_pending_list(self):
        target, archive = _Layer(), _Layer()
        with patch.object(MainAddPropertiesFlow, '_prepare_layers', return_value=(object(), target, archive)), \
                patch.object(flow_module.PropertyDataLoader, 'read_features_by_field_values',
                             return_value={'T1': [_Feature(41)], 'T2': [_Feature(41)], 'T3': [_Feature(41)]}), \
                patch.object(flow_module.FeatureActions, 'copy_feature_to_layer', return_value=(True, '')), \
                patch.object(flow_module.BackendPropertyVerifier, 'verify_properties_by_cadastral_number',
                             return_value={'exists': True, 'active_ids': ['backend-1']}) as verify, \
                patch.object(UpdatePropertyData, 'archive_property', side_effect=[True, False, True]) as save:
            result = MainAddPropertiesFlow.archive_missing_from_import(['T1', 'T2', 'T3'])
        self.assertEqual(save.call_count, 2)
        self.assertEqual(verify.call_count, 2)
        self.assertEqual(result['archived_backend'], 1)
        self.assertEqual(result['backend_failed'], 1)
        self.assertEqual(result['backend_pending'], ['T3'])
        self.assertTrue(any('T3' in message for message in result['errors']))
        self.assertEqual(archive.commit_calls, 1)
        self.assertEqual(archive.rollback_calls, 0)

    def _run(self, target, archive, *, backend_allowed=None, backend_result=None):
        backend_info = backend_result or {
            "exists": True,
            "active_ids": ["backend-1"],
        }
        with (
            patch.object(
                MainAddPropertiesFlow,
                "_prepare_layers",
                return_value=(object(), target, archive),
            ),
            patch.object(
                flow_module.PropertyDataLoader,
                "read_features_by_field_values",
                return_value={"T1": [_Feature(41)]},
            ),
            patch.object(
                flow_module.FeatureActions,
                "copy_feature_to_layer",
                return_value=(True, ""),
            ),
            patch.object(
                flow_module.BackendPropertyVerifier,
                "verify_properties_by_cadastral_number",
                return_value=backend_info,
            ) as verify,
            patch.object(
                flow_module.UpdatePropertyData,
                "archive_property",
                return_value=True,
            ) as archive_backend,
        ):
            result = MainAddPropertiesFlow.archive_missing_from_import(
                ["T1"],
                backend_allowed=backend_allowed,
            )
        return result, verify, archive_backend

    def test_archive_commit_failure_never_deletes_from_main(self) -> None:
        target = _Layer()
        archive = _Layer(commit_ok=False)

        result, verify, archive_backend = self._run(
            target,
            archive,
            backend_allowed={"T1"},
        )

        self.assertEqual(target.start_calls, 0)
        self.assertEqual(target.delete_calls, [])
        self.assertEqual(result["moved_map"], 0)
        self.assertTrue(result["errors"])
        verify.assert_not_called()
        archive_backend.assert_not_called()

    def test_backend_failure_is_not_counted_as_success(self) -> None:
        target = _Layer()
        archive = _Layer()

        with patch.object(
            flow_module.UpdatePropertyData,
            "archive_property",
            return_value=False,
        ):
            with (
                patch.object(
                    MainAddPropertiesFlow,
                    "_prepare_layers",
                    return_value=(object(), target, archive),
                ),
                patch.object(
                    flow_module.PropertyDataLoader,
                    "read_features_by_field_values",
                    return_value={"T1": [_Feature(41)]},
                ),
                patch.object(
                    flow_module.FeatureActions,
                    "copy_feature_to_layer",
                    return_value=(True, ""),
                ),
                patch.object(
                    flow_module.BackendPropertyVerifier,
                    "verify_properties_by_cadastral_number",
                    return_value={"exists": True, "active_ids": ["backend-1"]},
                ),
            ):
                result = MainAddPropertiesFlow.archive_missing_from_import(
                    ["T1"],
                    backend_allowed={"T1"},
                )

        self.assertEqual(result["moved_map"], 1)
        self.assertEqual(result["archived_backend"], 0)
        self.assertEqual(result["backend_failed"], 1)
        self.assertTrue(result["errors"])

    def test_backend_action_not_in_confirmed_plan_is_skipped(self) -> None:
        target = _Layer()
        archive = _Layer()

        result, verify, archive_backend = self._run(
            target,
            archive,
            backend_allowed=set(),
        )

        self.assertEqual(result["moved_map"], 1)
        self.assertEqual(result["backend_skipped"], 1)
        verify.assert_not_called()
        archive_backend.assert_not_called()

    def test_existing_edit_buffer_blocks_the_archive_plan(self) -> None:
        target = _Layer(editable=True)
        archive = _Layer()

        result, verify, archive_backend = self._run(
            target,
            archive,
            backend_allowed={"T1"},
        )

        self.assertEqual(target.delete_calls, [])
        self.assertEqual(archive.start_calls, 0)
        self.assertTrue(result["errors"])
        verify.assert_not_called()
        archive_backend.assert_not_called()

    def test_archive_uses_the_exact_main_layer_the_plan_was_built_on(self) -> None:
        """Regression for b5: the plan and the archive must agree on which layer is "main".

        `_compute_scoped_archive_plan` pins one specific layer instance (cached by the
        dialog once resolved) to decide which tunnus values are missing. Before this fix,
        `archive_missing_from_import` re-resolved the main layer from settings by name on
        every call, through `MapHelpers.resolve_layer`; with two layers sharing that
        configured name, that fresh lookup can return a different layer instance than the
        one the plan was built against. Passing `main_layer` explicitly, as the dialog now
        does, removes the second, independent lookup entirely.
        """
        pinned_layer = _Layer()  # the layer instance the plan was computed against
        layer_by_name = _Layer()  # a different layer that merely shares the configured name
        archive_layer = _Layer()
        seen_layers = []

        def fake_lookup(layer, field_name, values, **kwargs):
            seen_layers.append(layer)
            return {"T1": [_Feature(41)]}

        with (
            patch.object(flow_module.MapHelpers, "resolve_layer", return_value=layer_by_name),
            patch.object(flow_module.MapHelpers, "get_layer_by_tag", return_value=None),
            patch.object(flow_module.MapHelpers, "ensure_layer_visible"),
            patch.object(MainAddPropertiesFlow, "_ensure_archive_layer_ready", return_value=archive_layer),
            patch.object(flow_module.PropertyDataLoader, "read_features_by_field_values", side_effect=fake_lookup),
            patch.object(flow_module.FeatureActions, "copy_feature_to_layer", return_value=(True, "")),
            patch.object(flow_module.BackendPropertyVerifier, "verify_properties_by_cadastral_number",
                         return_value={"exists": True, "active_ids": ["backend-1"]}),
            patch.object(flow_module.UpdatePropertyData, "archive_property", return_value=True),
        ):
            MainAddPropertiesFlow.archive_missing_from_import(["T1"], main_layer=pinned_layer)

        self.assertEqual(seen_layers, [pinned_layer])
        self.assertNotIn(layer_by_name, seen_layers)

    def _verify(self, nodes: list[dict]):
        client = Mock()
        client.send_query.return_value = {
            "properties": {"pageInfo": {}, "edges": [{"node": node} for node in nodes]}}
        with (
            patch.object(flow_module, "APIClient", return_value=client),
            patch.object(flow_module, "QCoreApplication", Mock()),
            patch.object(flow_module.GraphQLQueryLoader, "load_query_by_module", return_value="query"),
        ):
            return flow_module.BackendPropertyVerifier.verify_properties_by_cadastral_number("T1"), client

    def test_verify_splits_records_by_status_with_one_query(self) -> None:
        info, client = self._verify([
            {"id": "1", "status": "ARCHIVED", "cadastralUnitNumber": "T1", "displayAddress": "Vana"},
            {"id": "2", "status": "ACTIVE", "cadastralUnitNumber": "T1", "displayAddress": "Uus"},
        ])

        self.assertEqual((info["exists"], info["active_count"], info["archived_count"]), (True, 1, 1))
        self.assertEqual((info["active_ids"], info["archived_ids"]), (["2"], ["1"]))
        self.assertEqual(info["property"]["id"], "2")
        self.assertFalse(info["archived_only"])
        # One read per cadastral number; the separate status lookups are gone.
        self.assertEqual(client.send_query.call_count, 1)

    def test_verify_reports_an_archived_only_record(self) -> None:
        info, _client = self._verify([
            {"id": "1", "status": "ARCHIVED", "cadastralUnitNumber": "T1", "displayAddress": "Vana"}])

        self.assertEqual((info["exists"], info["archived_only"], info["archived_count"]), (False, True, 1))

    def test_verify_falls_back_to_the_archive_tag_without_a_status(self) -> None:
        from Kavitro_dev.utils.TagsEngines import TagsEngines

        info, _client = self._verify([
            {"id": "1", "status": None, "cadastralUnitNumber": "T1", "displayAddress": "Vana",
             "tags": {"edges": [{"node": {"name": TagsEngines.ARHIVEERITUD_TAG_NAME}}]}}])

        self.assertEqual((info["exists"], info["archived_only"]), (False, True))

    def test_archive_status_uses_the_documented_status_field(self) -> None:
        from Kavitro_dev.modules.Property.FlowControllers import property_backend_update as update_module

        client = Mock()
        with (
            patch.object(update_module, "APIClient", return_value=client),
            patch.object(update_module.GraphQLQueryLoader, "load_query_by_module", return_value="mutation"),
            patch.object(update_module.PythonFailLogger, "log_exception"),
        ):
            self.assertTrue(UpdatePropertyData._set_backend_property_status("861", status_name="archived"))
            client.send_query.assert_called_once_with("mutation", {"input": {"id": "861", "status": "ARCHIVED"}})

            # A rejected mutation is a failure, not a reason to guess another input shape.
            client.send_query.reset_mock()
            client.send_query.side_effect = RuntimeError("rejected")
            self.assertFalse(UpdatePropertyData._set_backend_property_status("861", status_name="ACTIVE"))
            self.assertEqual(client.send_query.call_count, 1)

    def test_backend_status_failure_makes_archive_fail_before_metadata_changes(self) -> None:
        with (
            patch.object(
                UpdatePropertyData,
                "_set_backend_property_status",
                return_value=False,
            ),
            patch.object(UpdatePropertyData, "_update_property_tags") as update_tags,
        ):
            result = UpdatePropertyData.archive_property("backend-1", archive_tag="tag-1")

        self.assertFalse(result)
        update_tags.assert_not_called()

    def test_property_action_service_reports_backend_failures(self) -> None:
        with patch.object(
            action_service_module.BackendPropertyActions,
            "archive_properties_by_tunnused",
            return_value={"total": 2, "succeeded": 1, "skipped": 0, "failed": 1},
        ):
            result = PropertyActionService.run_action("archive", ["T1", "T2"])

        self.assertFalse(result.ok)
        summary = LanguageManager().translate(TranslationKeys.PROPERTY_ACTION_ARCHIVE_SUMMARY)
        self.assertIn(summary.format(succeeded=1, skipped=0, failed=1), result.message)
        self.assertIsNotNone(result.error)


class EnsureArchiveLayerReadyTest(unittest.TestCase):
    """The archive layer prompt: use the configured layer, open Settings, or create one in MAIN's GeoPackage."""

    def setUp(self) -> None:
        self.lm = LanguageManager()
        self.settings = Mock()
        self.settings.module_archive_layer_name.return_value = "Arhiiv"
        self.main = Mock()
        self.main.dataProvider.return_value.dataSourceUri.return_value = "C:/data/main.gpkg|layername=main"
        fake_dialog_module = type(sys)("Kavitro_dev.dialog")
        fake_dialog_module.PluginDialog = Mock(**{"get_instance.return_value": None})
        dialogs = flow_module.ModernMessageDialog
        self.patches = {
            "settings": patch.object(flow_module, "SettingsService", return_value=self.settings),
            "resolve": patch.object(flow_module.MapHelpers, "resolve_layer", return_value=None),
            "choice": patch.object(dialogs, "ask_choice_modern"),
            "text": patch.object(dialogs, "get_text_modern", return_value=("Uus arhiiv", True)),
            "warning": patch.object(dialogs, "show_warning"),
            "error": patch.object(dialogs, "show_error"),
            "create": patch.object(flow_module.ArchiveLayerHandler, "resolve_or_create_archive_layer"),
            "switch": patch.object(flow_module.ModuleSwitchHelper, "switch_module"),
            "dialog": patch.dict(sys.modules, {"Kavitro_dev.dialog": fake_dialog_module}),
        }
        self.mocks = {name: item.start() for name, item in self.patches.items()}
        for item in self.patches.values():
            self.addCleanup(item.stop)

    def choose(self, key) -> None:
        self.mocks["choice"].return_value = self.lm.translate(key)

    def test_a_configured_valid_layer_is_used_without_asking(self) -> None:
        archive = _Layer()
        self.mocks["resolve"].return_value = archive

        self.assertIs(MainAddPropertiesFlow._ensure_archive_layer_ready(self.main), archive)
        self.mocks["choice"].assert_not_called()

    def test_create_in_gpkg_makes_the_layer_and_remembers_its_name(self) -> None:
        created = _Layer()
        self.mocks["create"].return_value = created
        self.choose(TranslationKeys.CREATE_LOAD_IN_GPKG)

        self.assertIs(MainAddPropertiesFlow._ensure_archive_layer_ready(self.main), created)
        self.mocks["create"].assert_called_once_with(self.main, "Uus arhiiv")
        self.settings.module_archive_layer_name.assert_called_with(flow_module.Module.PROPERTY.value, value="Uus arhiiv")

    def test_create_is_refused_when_main_is_not_a_geopackage(self) -> None:
        self.main.dataProvider.return_value.dataSourceUri.return_value = "C:/data/main.shp"
        self.choose(TranslationKeys.CREATE_LOAD_IN_GPKG)

        self.assertIsNone(MainAddPropertiesFlow._ensure_archive_layer_ready(self.main))
        self.mocks["warning"].assert_called_once()
        self.mocks["create"].assert_not_called()

    def test_an_empty_name_is_refused(self) -> None:
        self.mocks["text"].return_value = ("  ", True)
        self.choose(TranslationKeys.CREATE_LOAD_IN_GPKG)

        self.assertIsNone(MainAddPropertiesFlow._ensure_archive_layer_ready(self.main))
        self.mocks["warning"].assert_called_once()
        self.mocks["create"].assert_not_called()

    def test_an_invalid_created_layer_is_an_error(self) -> None:
        self.mocks["create"].return_value = None
        self.choose(TranslationKeys.CREATE_LOAD_IN_GPKG)

        self.assertIsNone(MainAddPropertiesFlow._ensure_archive_layer_ready(self.main))
        self.mocks["error"].assert_called_once()
        self.settings.module_archive_layer_name.assert_called_once_with(flow_module.Module.PROPERTY.value)

    def test_open_settings_switches_module_and_returns_nothing(self) -> None:
        self.choose(TranslationKeys.OPEN_SETTINGS)

        self.assertIsNone(MainAddPropertiesFlow._ensure_archive_layer_ready(self.main))
        self.mocks["switch"].assert_called_once()
        self.mocks["create"].assert_not_called()


class BackendArchiveMetadataTest(unittest.TestCase):
    """archive_property / unarchive_property: status first, then the legacy tag and name marker."""

    def setUp(self) -> None:
        from Kavitro_dev.utils.TagsEngines import TagsEngines

        self.prefix = TagsEngines.ARHIVEERITUD_NAME_ADDITION + " - "
        self.tag_name = TagsEngines.ARHIVEERITUD_TAG_NAME
        names = {
            "_set_backend_property_status": {"return_value": True},
            "_update_property_tags": {"return_value": True},
            "_update_property_street_name": {},
            "_remove_property_tag": {},
            "_get_property_tags": {"return_value": [{"name": self.tag_name}]},
            "_archived_street_name": {"return_value": "Tee 1"},
        }
        self.mocks = {}
        for name, kwargs in names.items():
            item = patch.object(UpdatePropertyData, name, **kwargs)
            self.mocks[name] = item.start()
            self.addCleanup(item.stop)
        tag_lookup = patch.object(TagsEngines, "get_modules_tag_id_by_name", return_value="tag-9")
        self.tag_lookup = tag_lookup.start()
        self.addCleanup(tag_lookup.stop)

    def test_archive_adds_the_tag_and_the_name_marker(self) -> None:
        self.assertTrue(UpdatePropertyData.archive_property("p1"))

        self.assertEqual(self.mocks["_update_property_tags"].call_args.kwargs["tag_id"], "tag-9")
        self.assertEqual(self.mocks["_update_property_street_name"].call_args.kwargs["new_name"],
                         self.prefix + "Tee 1")

    def test_archive_uses_the_recovery_name_when_given(self) -> None:
        self.assertTrue(UpdatePropertyData.archive_property("p1", archive_tag=5, recovery_name="Vana nimi"))

        self.tag_lookup.assert_not_called()
        self.assertEqual(self.mocks["_update_property_tags"].call_args.kwargs["tag_id"], "5")
        self.assertEqual(self.mocks["_update_property_street_name"].call_args.kwargs["new_name"], "Vana nimi")

    def test_unarchive_removes_the_tag_and_the_name_marker(self) -> None:
        self.mocks["_archived_street_name"].return_value = self.prefix + "Tee 1"

        self.assertTrue(UpdatePropertyData.unarchive_property("p1"))

        self.mocks["_set_backend_property_status"].assert_called_once_with("p1", status_name="ACTIVE")
        self.assertEqual(self.mocks["_remove_property_tag"].call_args.kwargs["tag_id"], "tag-9")
        self.assertEqual(self.mocks["_update_property_street_name"].call_args.kwargs["new_name"], "Tee 1")

    def test_unarchive_without_marker_or_tag_only_changes_the_status(self) -> None:
        self.mocks["_get_property_tags"].side_effect = RuntimeError("tags unavailable")

        with patch.object(flow_module.PythonFailLogger, "log_exception") as logged:
            self.assertTrue(UpdatePropertyData.unarchive_property("p1"))

        self.mocks["_remove_property_tag"].assert_not_called()
        self.mocks["_update_property_street_name"].assert_not_called()
        self.assertEqual(logged.call_args.kwargs["event"], "property_archive_tags_fetch_failed")

    def test_unarchive_fails_when_the_status_is_refused(self) -> None:
        self.mocks["_set_backend_property_status"].return_value = False

        self.assertFalse(UpdatePropertyData.unarchive_property("p1"))
        self.mocks["_remove_property_tag"].assert_not_called()


class ArchiveSummaryTextTest(unittest.TestCase):
    """The archive warning dialog lists summary["errors"] as is, so every line is translated text."""

    @staticmethod
    def text(key, **values) -> str:
        return LanguageManager().translate(key).format(**{"tunnus": "", "details": "", **values})

    def run_archive(self, target=None, archive=None, *, matches=None, copy=(True, ""),
                    backend=None, archive_backend=None):
        target = target or _Layer()
        archive = archive or _Layer()
        with (
            patch.object(MainAddPropertiesFlow, "_prepare_layers", return_value=(object(), target, archive)),
            patch.object(flow_module.PropertyDataLoader, "read_features_by_field_values",
                         return_value={"T1": [_Feature(41)]} if matches is None else matches),
            patch.object(flow_module.FeatureActions, "copy_feature_to_layer", return_value=copy),
            patch.object(flow_module.BackendPropertyVerifier, "verify_properties_by_cadastral_number",
                         return_value=backend or {"exists": True, "active_ids": ["backend-1"]}),
            patch.object(flow_module.UpdatePropertyData, "archive_property",
                         **(archive_backend or {"return_value": True})),
            patch.object(flow_module.PythonFailLogger, "log") as log,
        ):
            result = MainAddPropertiesFlow.archive_missing_from_import(["T1"])
        return result["errors"], log

    def test_map_side_failures_read_as_translated_sentences(self) -> None:
        cases = {
            "already editing": (
                dict(target=_Layer(editable=True)),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_ALREADY_EDITING)),
            "not found": (
                dict(matches={}),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_NOT_FOUND, tunnus="T1")),
            "copy failed": (
                dict(copy=(False, "Layer.addFeature returned False.")),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_COPY, tunnus="T1")),
            "archive commit": (
                dict(archive=_Layer(commit_ok=False)),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_ARCHIVE_COMMIT, details=" test commit failure")),
            "main commit": (
                dict(target=_Layer(commit_ok=False)),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_MAIN_COMMIT, details=" test commit failure")),
        }
        for name, (kwargs, expected) in cases.items():
            with self.subTest(case=name):
                errors, _log = self.run_archive(**kwargs)
                self.assertEqual(errors, [expected])

    def test_copy_failure_detail_goes_to_the_log(self) -> None:
        errors, log = self.run_archive(copy=(False, "Layer.addFeature returned False."))

        self.assertNotIn("addFeature", errors[0])
        log.assert_called_once()
        self.assertEqual(log.call_args.kwargs["message"], "Layer.addFeature returned False.")
        self.assertEqual(log.call_args.kwargs["extra"], {"tunnus": "T1"})

    def test_backend_failures_read_as_translated_sentences(self) -> None:
        cases = {
            "lookup without answer": (
                dict(backend={"exists": None}),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_LOOKUP, tunnus="T1")),
            "several active records": (
                dict(backend={"exists": True, "active_ids": ["1", "2"]}),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_MULTIPLE, tunnus="T1")),
            "archive refused": (
                dict(archive_backend={"return_value": False}),
                self.text(TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_ARCHIVE, tunnus="T1")),
        }
        for name, (kwargs, expected) in cases.items():
            with self.subTest(case=name):
                errors, _log = self.run_archive(**kwargs)
                self.assertEqual(errors, [expected])

    def test_backend_archive_exception_gives_one_line_not_two(self) -> None:
        errors, _log = self.run_archive(archive_backend={"side_effect": RuntimeError("server said no")})

        self.assertEqual(errors, [self.text(
            TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_ARCHIVE, tunnus="T1", details=" server said no")])

    def test_summary_lines_are_never_literal_text(self) -> None:
        import re

        source = Path(flow_module.__file__).read_text(encoding="utf-8")
        literal = re.findall(r'summary\["errors"\]\.append\(\s*f?["\']', source)
        self.assertEqual(literal, [])


if __name__ == "__main__":
    unittest.main()
