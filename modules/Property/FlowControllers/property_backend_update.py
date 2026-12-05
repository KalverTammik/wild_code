


from ....constants.module_names import Module
from ....python.GraphQLQueryLoader import GraphQLQueryLoader
from ....python.api_client import APIClient
from ....python.api_rate_limit import ApiRateLimitError, RequestCancelled
from ....languages.language_manager import LanguageManager
from ....languages.translation_keys import TranslationKeys

from ....utils.TagsEngines import TagsEngines
from ....Logs.python_fail_logger import PythonFailLogger

class UpdatePropertyData:

    @staticmethod
    def _unwrap_gql_data(response):
        if isinstance(response, dict) and "data" in response and isinstance(response.get("data"), dict):
            return response.get("data")
        return response if isinstance(response, dict) else {}

    @staticmethod
    def _update_property_street_name(property_id, new_name, module: str = None):

        mutation_file =  'UpdateStreetName.graphql'
        module = module or Module.PROPERTY.name
        mutation = GraphQLQueryLoader().load_query_by_module(module=module, query_filename=mutation_file)

        variables = {
            "input": {
                "id": property_id,
                "address": {
                    "street": new_name
                        }
            }
        }

        response = APIClient().send_query(mutation, variables)
        return UpdatePropertyData._unwrap_gql_data(response)

    @staticmethod
    def _update_property_tags(property_id: str, module: str, tag_id: str) -> bool:


        # Step 1: Load current tags
        query_file = 'Tags.graphql'
        query = GraphQLQueryLoader().load_query_by_module(module=module, query_filename=query_file)

        variables = {"id": property_id}

        response = APIClient().send_query(query, variables)
        data = UpdatePropertyData._unwrap_gql_data(response)
        current_tags = (((data or {}).get("property") or {}).get("tags") or {}).get("edges") or []
        current_tag_ids = [tag["node"]["id"] for tag in current_tags]

        if tag_id not in current_tag_ids:
            current_tag_ids.append(tag_id)

        update_guery_file = 'UpdateTags.graphql'
        update_mutation = GraphQLQueryLoader().load_query_by_module(module=module, query_filename=update_guery_file)
        variables = {
            "input": {
                "id": property_id,
                "tags": {
                    "associate": current_tag_ids
                }
            }
        }

        APIClient().send_query(update_mutation, variables)
        return True

    @staticmethod
    def _remove_property_tag(property_id: str, module: str, tag_id: str) -> bool:
        update_query_file = 'UpdateTags.graphql'
        update_mutation = GraphQLQueryLoader().load_query_by_module(module=module, query_filename=update_query_file)

        update_variables = {
            "input": {
                "id": property_id,
                "tags": {
                    "dissociate": [tag_id]
                }
            }
        }

        APIClient().send_query(update_mutation, update_variables)
        return True


    @staticmethod
    def _get_property_tags(property_id: str, module: str) -> list:
        query_file = 'Tags.graphql'
        query = GraphQLQueryLoader().load_query_by_module(module=module, query_filename=query_file)
        variables = {"id": property_id}

        response = APIClient().send_query(query, variables)
        data = UpdatePropertyData._unwrap_gql_data(response)
        edges = (((data or {}).get("property") or {}).get("tags") or {}).get("edges") or []
        tags = []
        for e in edges:
            n = (e or {}).get("node")
            if isinstance(n, dict) and n:
                tags.append(n)
        return tags


    @staticmethod
    def _set_backend_property_status(item_id: str, *, status_name: str) -> bool:
        """Set the property's own status field (PropertyStatus: ACTIVE or ARCHIVED)."""

        item_id = ("" if item_id is None else str(item_id)).strip()
        status_name = ("" if status_name is None else str(status_name)).strip().upper()
        if not item_id or not status_name:
            return False

        try:
            mutation = GraphQLQueryLoader().load_query_by_module(
                module=Module.PROPERTY.name, query_filename="UpdateProperty.graphql")
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_status_mutation_load_failed",
            )
            return False

        try:
            APIClient().send_query(mutation, {"input": {"id": item_id, "status": status_name}})
            return True
        except (ApiRateLimitError, RequestCancelled):
            raise
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_status_update_failed",
                extra={"item_id": item_id, "status": status_name},
            )
            return False



    @staticmethod
    def archive_property(item_id: str, archive_tag=None, recovery_name: str = None) -> bool:
        # Status is the backend's canonical active/archive state. Do not report a
        # successful archive when this mutation was rejected.
        try:
            if not UpdatePropertyData._set_backend_property_status(
                item_id,
                status_name="ARCHIVED",
            ):
                return False
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_backend_archive_status_failed",
            )
            return False

        module= Module.PROPERTY.name
        tag_id = UpdatePropertyData._archive_tag_id(archive_tag, module)
        if not tag_id:
            return False

        try:
            if not UpdatePropertyData._update_property_tags(
                property_id=item_id,
                module=module,
                tag_id=tag_id,
            ):
                return False

            UpdatePropertyData._mark_street_name_archived(item_id, recovery_name, module)
            return True
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_backend_archive_metadata_failed",
            )
            return False

    @staticmethod
    def _archive_tag_id(archive_tag, module: str) -> str | None:
        """The given archive tag, else the module's archive tag, created when it does not exist yet."""
        tag_name = TagsEngines.ARHIVEERITUD_TAG_NAME
        tag_id = archive_tag
        if not tag_id:
            tag_id = TagsEngines.get_modules_tag_id_by_name(tag_name=tag_name, module=module)
            if tag_id is None:
                res = TagsEngines.create_tag(tag_name=tag_name, module=module)
                if res is not False:
                    tag_id = res
        return str(tag_id) if tag_id is not None else None

    @staticmethod
    def _mark_street_name_archived(item_id: str, recovery_name: str | None, module: str) -> None:
        """Write the legacy archive marker into the street name (or the given recovery name)."""
        prefix = TagsEngines.ARHIVEERITUD_NAME_ADDITION + " - "
        current_name = str(
            UpdatePropertyData._archived_street_name(
                property_id=item_id
            )
            or ""
        )
        if recovery_name:
            new_name = recovery_name
        elif current_name.startswith(prefix):
            new_name = current_name
        else:
            new_name = prefix + current_name

        UpdatePropertyData._update_property_street_name(
            property_id=item_id,
            new_name=new_name,
            module=module,
        )

    @staticmethod
    def unarchive_property(item_id: str) -> bool:

        module= Module.PROPERTY.name
        tag_name = TagsEngines.ARHIVEERITUD_TAG_NAME

        # Determine current archived state before attempting any changes.
        prefix = (TagsEngines.ARHIVEERITUD_NAME_ADDITION or "") + " - "
        current_name = UpdatePropertyData._street_name_before_unarchive(item_id)
        had_prefix = bool(prefix and current_name.startswith(prefix))
        tag_present = UpdatePropertyData._has_property_tag(item_id, module, tag_name)

        # Status is canonical. This also supports older archived records that have
        # no legacy tag or name prefix.
        try:
            if not UpdatePropertyData._set_backend_property_status(
                item_id,
                status_name="ACTIVE",
            ):
                return False
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_backend_activate_status_failed",
            )
            return False

        # Remove archive tag (no need to create if missing!)
        tag_id = TagsEngines.get_modules_tag_id_by_name(tag_name=tag_name, module=module)
        try:
            if tag_id and tag_present:
                UpdatePropertyData._remove_property_tag(
                    property_id=item_id,
                    module=module,
                    tag_id=tag_id,
                )

            # Restore the legacy name marker when it exists.
            if had_prefix:
                new_name = current_name.replace(prefix, "", 1)
                UpdatePropertyData._update_property_street_name(
                    property_id=item_id,
                    new_name=new_name,
                    module=module,
                )
            return True
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_backend_unarchive_metadata_failed",
            )
            return False

    @staticmethod
    def _street_name_before_unarchive(item_id: str) -> str:
        """The current street name, or "" when it cannot be read (then no marker is removed)."""
        try:
            return str(UpdatePropertyData._archived_street_name(property_id=item_id) or "")
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_archive_name_fetch_failed",
            )
            return ""

    @staticmethod
    def _has_property_tag(item_id: str, module: str, tag_name: str) -> bool:
        try:
            tags = UpdatePropertyData._get_property_tags(property_id=item_id, module=module)
            wanted = (tag_name or "").strip().lower()
            for t in tags:
                name = (t.get("name") or "").strip().lower()
                if wanted and name == wanted:
                    return True
            return False
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_archive_tags_fetch_failed",
            )
            # If tags cannot be fetched, fall back to prefix-only behavior.
            return False




    @staticmethod
    def _archived_street_name(property_id) -> str | None:
        """The property's current street name in Kavitro, or None when it has none."""

        query = """
            query GetPropertyName($id: ID!) {
                property(id: $id) {
                    id
                    address {
                            street
                        }
                    }
                }
            """
        variables = {"id": property_id}

        client = APIClient()
        response = client.send_query(query, variables)
        data = UpdatePropertyData._unwrap_gql_data(response)
        return (((data or {}).get("property") or {}).get("address") or {}).get("street")



    @staticmethod
    def update_single_property_item(input_id, data, uses_input, *, raise_on_error=False):
        """Update an existing backend property with import data + intended uses.

        Similar pattern to add_additional_property_data:
        - runs UpdateProperty mutation
        - then updates intended uses

        Returns: bool
        """
        module = Module.PROPERTY.name

        file = "UpdateProperty.graphql"
        query = GraphQLQueryLoader().load_query_by_module(module, file)

        payload = {}
        if isinstance(data, dict):
            payload.update(data)
        payload["id"] = input_id

        variables = {"input": payload}
        stage = "updateProperty"
        try:
            client = APIClient()
            response = client.send_query(query, variables)
            if str((response.get("updateProperty") or {}).get("id") or '') != str(input_id):
                raise RuntimeError(LanguageManager().translate(TranslationKeys.PROPERTY_ADD_RESPONSE_INVALID))

            # Reuse the existing intended-uses update flow
            stage = "updatePropertyIntendedUses"
            UpdatePropertyData.add_additional_property_data(input_id, uses_input)
            return True
        except RequestCancelled as exc:
            stage_key = (TranslationKeys.PROPERTY_ADD_STAGE_UPDATE if stage == "updateProperty"
                         else TranslationKeys.PROPERTY_ADD_STAGE_USES)
            message = LanguageManager().translate(TranslationKeys.PROPERTY_ADD_STAGE_CANCELLED).format(
                stage=LanguageManager().translate(stage_key))
            raise RequestCancelled(message) from exc
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module=Module.PROPERTY.value,
                event="property_backend_update_failed",
                extra={"item_id": str(input_id or ""), "stage": stage,
                       "tunnus": (payload.get("cadastralUnit") or {}).get("number")},
            )
            if raise_on_error or isinstance(exc, ApiRateLimitError):
                stage_key = (TranslationKeys.PROPERTY_ADD_STAGE_UPDATE if stage == "updateProperty"
                             else TranslationKeys.PROPERTY_ADD_STAGE_USES)
                raise RuntimeError(f"{LanguageManager().translate(stage_key)}: {exc}") from exc
            return False

    @staticmethod
    def add_additional_property_data(input_id, uses_input):

        module = Module.PROPERTY.name

        file =  "Add_purpose.graphql"
        query = GraphQLQueryLoader().load_query_by_module(module, file)

    # Construct the list of PropertyIntendedUseInput
        variables = {
            "input": {
                "id": input_id,
                "uses": uses_input
            }
        }
        # Send the POST request to the GraphQL endpoint
        client = APIClient()
        response = client.send_query(query, variables)
        if str((response.get("updatePropertyIntendedUses") or {}).get("id") or '') != str(input_id):
            raise RuntimeError(LanguageManager().translate(TranslationKeys.PROPERTY_ADD_RESPONSE_INVALID))



