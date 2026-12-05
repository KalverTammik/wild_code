from ....python.api_client import APIClient
from ....constants.module_names import Module
from ....python.GraphQLQueryLoader import GraphQLQueryLoader
from ....languages.language_manager import LanguageManager
from ....languages.translation_keys import TranslationKeys
from ....utils.api_error_handling import user_message
from ....Logs.python_fail_logger import PythonFailLogger


class PropertyDeletion:
    """Deletes a property record in Kavitro (the map-selection delete flow uses it)."""

    @staticmethod
    def delete_single_item(item: str) -> tuple[bool, str]:
        """Delete the Kavitro property with ID `item`; (True, "") only when the server confirms that ID."""
        query = GraphQLQueryLoader().load_query_by_module(Module.PROPERTY.name, "deleteProperty.graphql")
        try:
            result = APIClient().send_query(query, variables={"id": item}, return_raw=True, with_success=True)
        except Exception as exc:  # API boundary: the delete reports the failure
            PythonFailLogger.log_exception(exc, module=Module.PROPERTY.value, event="property_delete_failed", extra={"id": item})
            return False, user_message(exc)

        deleted = (((result.get("raw") or {}).get("data") or {}).get("deleteProperty") or {})
        if result.get("success") is True and str(deleted.get("id") or "") == str(item):
            return True, ""

        err = result.get("error")
        lang = LanguageManager()
        if err:
            return False, lang.translate(TranslationKeys.PROPERTY_DELETE_FAILED_WITH_ERROR).format(id=item, error=err)
        return False, lang.translate(TranslationKeys.PROPERTY_DELETE_FAILED_DETAIL).format(id=item)
