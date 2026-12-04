from .translation_keys import (
    TranslationKeys,
    ToolbarTranslationKeys,
    DialogLabels,
    FolderNamingTranslationKeys,
    SettingDialogPlaceholders,
)

TRANSLATIONS = {
        TranslationKeys.LIST_SORT: "Sort",
        TranslationKeys.LIST_GROUP: "Group",
        TranslationKeys.LIST_SORT_DEFAULT: "Default order",
        TranslationKeys.LIST_GROUP_NONE: "No grouping",
        TranslationKeys.LIST_SORT_GLOBAL: "All filtered results",
        TranslationKeys.LIST_SORT_LOCAL: "Loaded items only",
        TranslationKeys.LIST_SORT_TITLE: "Title",
        TranslationKeys.LIST_SORT_NUMBER: "Number",
        TranslationKeys.LIST_FILTERS: "Filters",
        TranslationKeys.LIST_VIEW: "View",
        TranslationKeys.LIST_GROUP_LATE: "{count} overdue",
        TranslationKeys.LIST_GROUP_SOON: "{count} due soon",
        TranslationKeys.LIST_SORT_DUE: "Due date",
        TranslationKeys.LIST_SORT_START: "Start date",
        TranslationKeys.LIST_SORT_CREATED: "Created",
        TranslationKeys.LIST_SORT_UPDATED: "Updated",
        TranslationKeys.LIST_SORT_STATUS: "Status",
        TranslationKeys.LIST_SORT_TYPE: "Type",
        TranslationKeys.LIST_SORT_PRIORITY: "Priority",
        TranslationKeys.LIST_SORT_RESPONSIBLE: "Responsible person",
        TranslationKeys.LIST_SORT_ASC_TEXT: "A–Z",
        TranslationKeys.LIST_SORT_DESC_TEXT: "Z–A",
        TranslationKeys.LIST_SORT_ASC_DATE: "Earliest first",
        TranslationKeys.LIST_SORT_DESC_DATE: "Latest first",
        TranslationKeys.LIST_SORT_ASC_PRIORITY: "Highest first",
        TranslationKeys.LIST_SORT_DESC_PRIORITY: "Lowest first",
        TranslationKeys.LIST_GROUP_DEADLINE: "Due date status",
        TranslationKeys.LIST_GROUP_SCOPE: "Groups contain loaded items. Counts update as more items load.",
        TranslationKeys.LIST_GROUP_COUNT: "{name} · {count} loaded",
        TranslationKeys.LIST_VALUE_MISSING: "Unspecified",
        TranslationKeys.LIST_DEADLINE_OVERDUE: "Overdue",
        TranslationKeys.LIST_DEADLINE_TODAY: "Today",
        TranslationKeys.LIST_DEADLINE_TOMORROW: "Tomorrow",
        TranslationKeys.LIST_DEADLINE_WEEK: "This week",
        TranslationKeys.LIST_DEADLINE_NEXT_WEEK: "Next week",
        TranslationKeys.LIST_DEADLINE_LATER: "Later",
        TranslationKeys.LIST_DEADLINE_CLOSED: "Closed",
        TranslationKeys.LIST_DEADLINE_NONE: "No due date",
        TranslationKeys.LIST_GROUP_EXPAND_ALL: "Expand all groups",
        TranslationKeys.LIST_GROUP_COLLAPSE_ALL: "Collapse all groups",
        TranslationKeys.LIST_LOCAL_NOTICE: "Sorting: loaded items only",
        TranslationKeys.LIST_GROUP_NOTICE: "Groups: loaded items",
        TranslationKeys.LIST_UNIQUE_COUNT: "{count} unique items loaded",
        TranslationKeys.CARD_LOAD_RETRY: "Try again",
        TranslationKeys.CARD_DETAIL_LOAD_FAILED: "Could not load the details.",
        TranslationKeys.CARD_DETAIL_OPEN: "Show details",
        TranslationKeys.CARD_DETAIL_CLOSE: "Hide details",
        TranslationKeys.CARD_DETAIL_MORE: "More",
        TranslationKeys.CARD_DETAIL_LESS: "Less",
        TranslationKeys.CARD_STATUS_CHANGE: "Change status",
        TranslationKeys.CARD_TODAY: "today",
        TranslationKeys.CARD_DAYS_OVERDUE: "{days} d overdue",
        TranslationKeys.CARD_DAYS_LEFT: "{days} d left",
        TranslationKeys.CARD_DAYS_AGO: "{days} d ago",
        TranslationKeys.CARD_DAYS_AHEAD: "in {days} d",
        TranslationKeys.CARD_CONTACT_COUNT: "Contacts {count}",
        TranslationKeys.CARD_TAG_COUNT: "Tags {count}",
        TranslationKeys.CARD_ACTION_FOLDER: "Folder",
        TranslationKeys.CARD_ACTION_WEB: "Kavitro",
        TranslationKeys.CARD_ACTION_ON_MAP: "On map",
        TranslationKeys.CARD_ACTION_LINK: "Link property",
        TranslationKeys.CARD_RESPONSIBLE_UNASSIGNED: "Responsible person not assigned",
        TranslationKeys.CARD_MEMBERS_OPEN: "View members",
        TranslationKeys.CARD_MEMBERS_EMPTY: "No members have been added.",
        TranslationKeys.CARD_FILES_VIEW_ALL: "View all files ({count})",
        TranslationKeys.MAP_IDENTIFY_BUTTON: "What is this",
        TranslationKeys.MAP_IDENTIFY_UNSUPPORTED_MODULE: "The active module {module} does not currently support map identification.",
        TranslationKeys.MAP_IDENTIFY_LAYER_MISSING: "The main layer for module {module} is not configured or is missing from the project.",
        TranslationKeys.MAP_IDENTIFY_ID_FIELD_MISSING: "Layer {layer} does not contain a field that can be used to open the Kavitro item.",
        TranslationKeys.MAP_IDENTIFY_FEATURE_MISSING: "No active-module object was found at this location.",
        TranslationKeys.LAYER_FEATURE_ID_NOT_NUMBER: "The map feature id \"{feature_id}\" is not a number.",
        TranslationKeys.MAP_IDENTIFY_OPEN_FAILED: "Could not open the object in the Kavitro module.",
        # Added from translation audit (UI literals)
        TranslationKeys.FOLDER_NAMING_RULE_DIALOG_TITLE: "Folder Naming Rule",
        TranslationKeys.SETTINGS_BASE_CARD_TEXT: "Settings",
        TranslationKeys.SETTINGS_PROJECT_BASE_LAYERS_TITLE: "QGIS project base layers",
        TranslationKeys.SETTINGS_PROJECT_BASE_LAYERS_DESCRIPTION: "Store EVEL-compatible base layer references in the current QGIS project. Legacy names are detected when possible, while the new setup keeps separate options for future layer structures.",
        TranslationKeys.SETTINGS_EVEL_LAYER_SETUP_ENABLED: "I have EVEL layer setup",
        TranslationKeys.SETTINGS_PROJECT_BASE_LAYERS_EMPTY: "No EVEL base layers configured yet.",
        TranslationKeys.SETTINGS_GEOSPATIAL_MODE_VALUE: "Setup mode: {mode}",
        TranslationKeys.SETTINGS_GEOSPATIAL_MODE_MANUAL: "Manual setup",
        TranslationKeys.SETTINGS_GEOSPATIAL_MODE_ACTIVE: "Geospatial-assisted setup",
        TranslationKeys.SETTINGS_GEOSPATIAL_STATUS_MANUAL: "Manual project base layer setup is active.",
        TranslationKeys.SETTINGS_GEOSPATIAL_STATUS_ACTIVE: "Geospatial-assisted setup is active. Manual project base layer controls are hidden until you return to manual setup.",
        TranslationKeys.SETTINGS_GEOSPATIAL_CONNECT_BUTTON: "Connect via Geospatial",
        TranslationKeys.SETTINGS_GEOSPATIAL_DIALOG_TITLE: "Geospatial-assisted setup",
        TranslationKeys.SETTINGS_GEOSPATIAL_DIALOG_BODY: "This flow will later configure project base layers and related defaults automatically for customers using Geospatial services. For now, enabling this mode hides the manual project base layer controls and reserves this area for the guided integration flow.",
        TranslationKeys.SETTINGS_GEOSPATIAL_DIALOG_SCOPE: "The current placeholder step does not write automatic layer assignments yet. You can return to manual setup at any time.",
        TranslationKeys.SETTINGS_MAP_OVERLAY_TITLE: "Map toolbar",
        TranslationKeys.SETTINGS_MAP_OVERLAY_DESCRIPTION: "Show quick action buttons at the edge of the map canvas during the Kavitro session.",
        TranslationKeys.SETTINGS_MAP_OVERLAY_GLASS_BAR: "Show map glass toolbar",
        TranslationKeys.SETTINGS_MAP_OVERLAY_SEARCH_BAR: "Search panel",
        TranslationKeys.SETTINGS_BASE_LAYER_WATERPIPES: "Waterpipes",
        TranslationKeys.SETTINGS_BASE_LAYER_SEWERPIPES: "Sewerpipes",
        TranslationKeys.SETTINGS_BASE_LAYER_PRESSURE_SEWERPIPES: "Pressure sewerpipes",
        TranslationKeys.SETTINGS_BASE_LAYER_RAINWATERPIPES: "Rainwaterpipes",
        TranslationKeys.SETTINGS_BASE_LAYER_SEWAGE_PUMPING: "Sewage pumping station",
        TranslationKeys.SETTINGS_BASE_LAYER_SEWAGE_DUMP: "Sewage dump node",
        TranslationKeys.SETTINGS_BASE_LAYER_SEWAGE_PLANT: "Sewage plant",
        TranslationKeys.SETTINGS_BASE_LAYER_WATER_STATION: "Water station",
        TranslationKeys.SETTINGS_BASE_LAYER_RAIN_PUMP: "Rain pumping station",
        TranslationKeys.SETTINGS_SHARED_SEWER_MAPPING: "Use one sewer layer with mapped type IDs",
        TranslationKeys.SETTINGS_SHARED_SEWER_FIELD: "Type field",
        TranslationKeys.SETTINGS_SHARED_SEWER_IDS_HINT: "Enter one or more IDs separated by commas.",
        TranslationKeys.SETTINGS_SHARED_SEWER_ADD_ROW: "Add mapping",
        TranslationKeys.SETTINGS_SHARED_SEWER_OTHER_VALUES: "All other values",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_SEWER: "Sewer",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_SEWER_PRESSURE: "Sewer, pressure",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_COMBINED: "Combined",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_COMBINED_PRESSURE: "Combined, pressure",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_RAINWATER: "Rainwater",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_RAINWATER_PRESSURE: "Rainwater, pressure",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_DRAINAGE: "Drainage",
        TranslationKeys.SETTINGS_SHARED_SEWER_KIND_OTHER: "Other",
        TranslationKeys.SETTINGS_UTILS_DASH: "—",
        TranslationKeys.ADD_UPDATE_PROPERTY_DIALOG_CANCELLING: "Cancelling...",
        TranslationKeys.HEADER_WIDGET_ABI: "Abi",
        TranslationKeys.PROGRESS_DIALOG_MODERN_PERCENT: "0%",
        TranslationKeys.SEARCH_RESULTS_WIDGET_CLOSE_TOOLTIP: "Close search results",
        TranslationKeys.SIDEBAR_LEFT_ARROW: "«",
        TranslationKeys.SIDEBAR_RIGHT_ARROW: "»",
        TranslationKeys.DATA_DISPLAY_WIDGETS_INFOCARDHEADER_TOOLTIP: "Private",
        TranslationKeys.DATA_DISPLAY_WIDGETS_DATES_EMPTY: "No dates available",
        TranslationKeys.DATA_DISPLAY_WIDGETS_COLUMN_DONE: "Done",
        TranslationKeys.DATA_DISPLAY_WIDGETS_COLUMN_IN_PROGRESS: "In progress",
        TranslationKeys.PROJECT_BOARD_DETAILS_LOAD_HINT: "Open the eye view to load project-linked module progress details.",
        TranslationKeys.PROJECT_BOARD_DETAILS_EMPTY_DONE: "No linked module items look completed yet.",
        TranslationKeys.PROJECT_BOARD_DETAILS_EMPTY_IN_PROGRESS: "No linked module items are currently classified as in progress.",
        TranslationKeys.PROJECT_BOARD_DETAILS_EMPTY_TODO: "No linked module items are currently classified as not started.",
        TranslationKeys.PROJECT_BOARD_DETAILS_LOAD_FAILED_MODULES: "Some linked modules could not be loaded: {modules}. The board may be missing their items.",
        TranslationKeys.PROJECT_BOARD_DETAILS_EMPTY_INCOMPLETE: "None of the loaded modules has items in this column.",
        TranslationKeys.PROJECT_BOARD_COLUMN_NOT_STARTED: "Not started",
        TranslationKeys.DATA_DISPLAY_WIDGETS_TERMS_HEADING: "Terms",
        TranslationKeys.HEADER_HELP_BUTTON_TOOLTIP: "Help",
        TranslationKeys.NO_PROJECTS_FOUND: "No projects found",
        TranslationKeys.NO_CONTRACTS_FOUND: "No contracts found",
        TranslationKeys.NO_COORDINATIONS_FOUND: "No coordinations found",
        TranslationKeys.NO_EASEMENTS_FOUND: "No easements found",
        TranslationKeys.NO_WORKS_FOUND: "No works found",
        TranslationKeys.NO_ASBUILT_FOUND: "No as-built items found",
        TranslationKeys.NO_VALUES_FOUND: "No values found!",
        TranslationKeys.LOADING: "Loading…",
        TranslationKeys.LOCATION_LOADING_CHOICES: "Loading the county's municipalities and settlements…",
        TranslationKeys.LOCATION_LOADING_PROPERTIES: "Loading properties and map view…",
        TranslationKeys.LOCATION_LOADING_MAP: "Updating map view…",
        TranslationKeys.LOCATION_PROPERTIES_READY: "Loaded {count} properties.",
        TranslationKeys.LOCATION_NO_CHOICES: "The import layer has no location choices.",
        TranslationKeys.LOCATION_LOAD_FAILED: "Could not load location data. Try again.",
        TranslationKeys.LOCATION_MAP_FAILED: "Could not update the map view. Try again.",
        TranslationKeys.LOCATION_REFRESH: "Refresh the table and map for the current location choices",
        TranslationKeys.PROPERTY_ADD_RESULT: "Processed {done}/{total}. Succeeded: {succeeded}. Failed: {failed}.",
        TranslationKeys.PROPERTY_IMPORT_CHANGED: "Data changed after review. Inspect the current values and decide again.",
        TranslationKeys.PROPERTY_IMPORT_REVIEW: "Review properties awaiting a decision ({count})",
        TranslationKeys.PROPERTY_IMPORT_REVIEW_TITLE: "Properties awaiting a decision",
        TranslationKeys.PROPERTY_IMPORT_REVIEW_INTRO: "These properties are awaiting a decision. Choose an action for each property; “Leave for later” keeps it in this list until the management window is closed.",
        TranslationKeys.PROPERTY_IMPORT_LATER: "Leave for later",
        TranslationKeys.PROPERTY_IMPORT_KEEP: "Keep existing",
        TranslationKeys.PROPERTY_IMPORT_APPLY: "Apply import data",
        TranslationKeys.PROPERTY_IMPORT_CONFIRM: "Apply selected decisions",
        TranslationKeys.PROPERTY_IMPORT_ACTION: "Action",
        TranslationKeys.PROPERTY_IMPORT_REASON: "Reason",
        TranslationKeys.PROPERTY_IMPORT_DETAILS: "Cadastral number: {tunnus}\n\nImport address: {import_address}\nImport modified: {import_date}\n\nBackend address: {backend_address}\nBackend cadastral data modified: {backend_date}\n\nMain layer address: {main_address}\nMain layer modified: {main_date}",
        TranslationKeys.PROPERTY_IMPORT_WRITE_SCOPE: "“Apply import data” updates the backend immovable number, cadastral data, address, area and intended uses. Existing main layer objects are retained; missing objects are copied from the import layer. “Keep existing” leaves this property unchanged in both the backend and map. Archived and ambiguous matches require separate review.",
        TranslationKeys.PROPERTY_IMPORT_UNKNOWN: "Missing or unknown",
        TranslationKeys.PROPERTY_IMPORT_SUMMARY: "Awaiting a decision: {deferred}. Kept existing: {kept}.",
        TranslationKeys.PROPERTY_IMPORT_MATCHES: "Backend matches: {matches}",
        TranslationKeys.PROPERTY_ADD_BACKEND_DIFFERS: "The backend address differs and the import cannot be confirmed as newer. A decision is needed; data will not be overwritten automatically.",
        TranslationKeys.PROPERTY_ADD_UNFINISHED: "Property processing is unfinished. Check the backend state before adding it again.",
        TranslationKeys.PROPERTY_ADD_STAGE_CANCELLED: "{stage} is unfinished. An earlier step may already be saved; check the property before continuing.",
        TranslationKeys.API_RATE_LIMIT_WAIT: "Server rate limit (HTTP 429). Wait before continuing.",
        TranslationKeys.API_REQUEST_TITLE: "Kavitro request",
        TranslationKeys.PROPERTY_BACKEND_PENDING: "Properties not processed in the backend: {tunnused}",
        TranslationKeys.PROPERTY_DELETE_STOPPED: "Deletion stopped at property {tunnus}: {error}\nFurther properties not processed: {pending}\nThe map layer was not deleted. Earlier backend deletions may be complete; check results before continuing.",
        TranslationKeys.PROPERTY_DELETE_FAILED: "Delete failed",
        TranslationKeys.PROPERTY_DELETED_TITLE: "Deleted",
        TranslationKeys.PROPERTY_DELETED_MESSAGE: "Property deleted successfully.",
        TranslationKeys.PROPERTY_MAIN_LAYER_MISSING: "The property main layer is not configured or is missing from the project.",
        TranslationKeys.GEOMETRY_FORM_CANCEL: "Cancel",
        TranslationKeys.ERROR_DETAILS: "Error: {error}",
        TranslationKeys.SEARCH_FAILED: "Search failed",
        TranslationKeys.SEARCH_STATUS_SEARCHING: "Searching for \"{term}\"…",
        TranslationKeys.SEARCH_OPEN_NOT_AVAILABLE_TITLE: "Not available",
        TranslationKeys.SEARCH_OPEN_NOT_AVAILABLE_MESSAGE: "This module cannot be opened from search yet.",
        TranslationKeys.SEARCH_SHOW_MORE: "  -- Show {count} more --",
        TranslationKeys.SEARCH_RESULT_OPEN_FAILED: "Could not open the result",
        TranslationKeys.FEED_COUNTER_LOADED: "Loaded {loaded}",
        TranslationKeys.FEED_COUNTER_LOADED_OF: "Loaded {loaded} of {total}",
        TranslationKeys.TASK_FILE_LOCAL_FILE: "Local file",
        TranslationKeys.LAYER_IMPORT_PROGRESS: "Processing features: {done}/{total} ({percent}%)",
        TranslationKeys.LAYER_IMPORT_COPIED: "Features copied: {count}",
        TranslationKeys.LAYER_IMPORT_IMPORTED: "{count} features imported",
        TranslationKeys.LAYER_IMPORT_TITLE: "Importing Shapefile",
        TranslationKeys.EASEMENT_MAIN_LAYER_AMBIGUOUS: "Configured easement main layer is ambiguous. Please re-select the main easement layer in Settings.",
        TranslationKeys.FOLDER_COPY_SUCCESS: "Folder '{source}'\n(including its subfolders and files) was copied successfully.\n\nA folder named \n'{folder}' was created at the destination.",
        TranslationKeys.PROPERTY_SUMMARY_TITLE: "Property details",
        TranslationKeys.PROPERTY_SUMMARY_CADASTRAL: "Cadastral number:",
        TranslationKeys.PROPERTY_SUMMARY_REGISTRY: "(reg. no:)",
        TranslationKeys.PROPERTY_SUMMARY_ADDRESS: "Address:",
        TranslationKeys.PROPERTY_SUMMARY_AREA: "Area (m²):",
        TranslationKeys.PROPERTY_SUMMARY_PURPOSE: "Purpose {index}:",
        TranslationKeys.PROPERTY_SUMMARY_REGISTERED: "Registered:",
        TranslationKeys.PROPERTY_SUMMARY_UPDATED: "Last changed:",
        TranslationKeys.PROPERTY_ACTION_UNKNOWN_TITLE: "Unknown action",
        TranslationKeys.PROPERTY_ACTION_MISSING_MESSAGE: "Action was not provided.",
        TranslationKeys.PROPERTY_ACTION_UNSUPPORTED_MESSAGE: "Action '{action}' is not supported.",
        TranslationKeys.PROPERTY_ACTION_MISSING_TUNNUS_TITLE: "Cadastral number missing",
        TranslationKeys.PROPERTY_ACTION_MISSING_TUNNUS_MESSAGE: "The selected features have no cadastral number.",
        TranslationKeys.PROPERTY_ACTION_ARCHIVE_TITLE: "Backend archive",
        TranslationKeys.PROPERTY_ACTION_ARCHIVE_PARTIAL_TITLE: "Backend archive (partial)",
        TranslationKeys.PROPERTY_ACTION_ARCHIVE_SUMMARY: "Backend archived: {succeeded}; skipped: {skipped}; failed: {failed}",
        TranslationKeys.PROPERTY_ACTION_UNARCHIVE_TITLE: "Backend unarchive",
        TranslationKeys.PROPERTY_ACTION_UNARCHIVE_PARTIAL_TITLE: "Backend unarchive (partial)",
        TranslationKeys.PROPERTY_ACTION_UNARCHIVE_SUMMARY: "Backend unarchived: {succeeded}; skipped: {skipped}; failed: {failed}",
        TranslationKeys.PROPERTY_ACTION_DELETE_TITLE: "Delete",
        TranslationKeys.PROPERTY_ACTION_DELETE_PARTIAL_TITLE: "Delete (partial)",
        TranslationKeys.PROPERTY_ACTION_DELETE_ATTEMPTED: "Backend delete attempted: {count}",
        TranslationKeys.PROPERTY_ACTION_DELETE_MATCHED: "Found on main layer: {count}",
        TranslationKeys.PROPERTY_ACTION_DELETE_DELETED: "Deleted from main layer: {count}",
        TranslationKeys.PROPERTY_ACTION_FAILED_TITLE: "Backend action failed",
        TranslationKeys.EASEMENT_FORM_TITLE: "Easement area details",
        TranslationKeys.EASEMENT_FORM_INTRO: "Fill in the easement area's layer data before saving the area. A changed status is also saved to Kavitro. The link, area and log fields are filled in automatically when they can be calculated.",
        TranslationKeys.EASEMENT_FORM_TAB_DATA: "Details",
        TranslationKeys.EASEMENT_FORM_TAB_LOCATION: "Location",
        TranslationKeys.EASEMENT_FORM_STATUS_TOOLTIP: "A changed status is saved to Kavitro and to the map layer.",
        TranslationKeys.EASEMENT_FORM_DATE_TOOLTIP: "The date is saved when the status maps to the layer value {status}.",
        TranslationKeys.EASEMENT_FORM_STATUS_MAP_UNCHANGED: "{label} (unchanged on map)",
        TranslationKeys.EASEMENT_FORM_STATUS_MAP_VALUE: "{label} (on map: {value})",
        TranslationKeys.EASEMENT_FORM_STATUS_REJECTED_TITLE: "Status not changed",
        TranslationKeys.EASEMENT_FORM_STATUS_REJECTED_MESSAGE: "Kavitro did not accept the new status, so nothing was saved to the map. Try again or choose the original status.",
        TranslationKeys.FIELD_VALUE_PROBLEMS_TITLE: "Saved, but some fields were left empty",
        TranslationKeys.FIELD_VALUE_PROBLEMS_INTRO: "These fields were left empty because the value did not fit the field type:",
        TranslationKeys.FIELD_VALUE_PROBLEM_LINE: "• {field}: \"{value}\" – must be {expected}",
        TranslationKeys.FIELD_VALUE_PROBLEMS_HINT: "Correct the value in the feature's attributes on the map layer or in the form, and save again.",
        TranslationKeys.FIELD_VALUE_EXPECTED_NUMBER: "a number",
        TranslationKeys.FIELD_VALUE_EXPECTED_INTEGER: "a whole number",
        TranslationKeys.FIELD_VALUE_EXPECTED_YES_NO: "yes/no",
        TranslationKeys.FIELD_VALUE_EXPECTED_DATE: "a date",
        TranslationKeys.FIELD_VALUE_EXPECTED_DATE_TIME: "a date and time",
        TranslationKeys.FORM_VALUE_INVALID_TITLE: "A value does not fit its field",
        TranslationKeys.FORM_VALUE_INVALID_MESSAGE: "These values do not fit the map layer fields:\n{fields}\nCorrect the fields marked in red and save again.",
        TranslationKeys.FORM_VALUE_INVALID_TOOLTIP: "Only {expected} fits here: the map layer field stores nothing else.",
        TranslationKeys.EASEMENT_FIELD_KIND: "Type",
        TranslationKeys.EASEMENT_FIELD_STATUS: "Status",
        TranslationKeys.EASEMENT_FIELD_NOTARY_NUMBER: "Notary reg. no.",
        TranslationKeys.EASEMENT_FIELD_LAND_OWNER: "Land owner",
        TranslationKeys.EASEMENT_FIELD_CADASTRAL: "Cadastral number",
        TranslationKeys.EASEMENT_FIELD_PHONE: "Phone",
        TranslationKeys.EASEMENT_FIELD_EMAIL: "E-mail",
        TranslationKeys.EASEMENT_FIELD_NOTE: "Note",
        TranslationKeys.EASEMENT_FIELD_ESTABLISHED_DATE: "Established on",
        TranslationKeys.EASEMENT_FIELD_SOURCE: "Source",
        TranslationKeys.EASEMENT_FIELD_NETWORK: "Network",
        TranslationKeys.EASEMENT_FIELD_PROTECTION_WIDTH: "Protection zone width",
        TranslationKeys.EASEMENT_FIELD_COMPENSATION: "Compensation",
        TranslationKeys.EASEMENT_FIELD_MUNICIPALITY: "Municipality",
        TranslationKeys.EASEMENT_FIELD_REGION: "Region",
        TranslationKeys.EASEMENT_FIELD_ADDRESS: "Address",
        TranslationKeys.EASEMENT_FIELD_HOUSE_NUMBER: "House no.",
        TranslationKeys.ASBUILT_FORM_TITLE: "As-built drawing details",
        TranslationKeys.ASBUILT_FORM_INTRO: "Fill in the main data of the as-built area drawn on the map. These values are saved to the QGIS layer before the backend geometry is updated.",
        TranslationKeys.ASBUILT_FIELD_WORK_NUMBER: "Work no.",
        TranslationKeys.ASBUILT_FIELD_OBJECT: "Object",
        TranslationKeys.ASBUILT_FIELD_SURVEY_DATE: "Survey date",
        TranslationKeys.ASBUILT_FIELD_SURVEYOR: "Surveyor",
        TranslationKeys.ASBUILT_FIELD_CONTACT: "Contact",
        TranslationKeys.ASBUILT_FIELD_DRAWING: "Drawing",
        TranslationKeys.ASBUILT_FIELD_SCALE: "Scale",
        TranslationKeys.ASBUILT_FIELD_COORDINATE_SYSTEM: "Coordinate system",
        TranslationKeys.ASBUILT_FIELD_HEIGHT_SYSTEM: "Height system",
        TranslationKeys.ASBUILT_FIELD_NETWORK: "Network",
        TranslationKeys.ASBUILT_FIELD_NOTES: "Notes",
        TranslationKeys.ASBUILT_FORM_NOTES_PLACEHOLDER: "Surveyor's notes",
        TranslationKeys.ASBUILT_DRAWING_ASBUILT: "As-built drawing",
        TranslationKeys.ASBUILT_DRAWING_BASE: "Topographic base",
        TranslationKeys.ASBUILT_COORDINATES_TARTU: "Tartu local",
        TranslationKeys.ASBUILT_NETWORK_WATER: "Water",
        TranslationKeys.ASBUILT_NETWORK_SEWER: "Sewer",
        TranslationKeys.ASBUILT_NETWORK_STORMWATER: "Stormwater",
        TranslationKeys.ASBUILT_NETWORK_ELECTRICITY: "Electricity and street lighting",
        TranslationKeys.ASBUILT_NETWORK_GAS: "Gas",
        TranslationKeys.ASBUILT_NETWORK_TELECOM: "Telecom",
        TranslationKeys.PROPERTY_ARCHIVE_PENDING: "Backend archiving stopped. Map archive copies are retained. Backend actions were not attempted for these properties: {tunnused}",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_LAYERS_NOT_READY: "The property layer or archive layer was not found or could not be prepared.",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_ALREADY_EDITING: "The property layer or archive layer is already in edit mode. Finish editing first; nothing was archived.",
        TranslationKeys.LAYER_ALREADY_EDITING: "Layer \"{layer}\" is already in edit mode. Save or discard your changes first; this action was not done.",
        TranslationKeys.SELECT_FOLDER: "Select folder",
        TranslationKeys.SHP_FILE_FILTER: "SHP files (*.shp);;All files (*.*)",
        TranslationKeys.PROPERTY_DELETE_FAILED_DETAIL: "Failed to delete property with ID {id}.",
        TranslationKeys.PROPERTY_DELETE_FAILED_WITH_ERROR: "Failed to delete property with ID {id}. Error: {error}",
        TranslationKeys.ASBUILT_FORM_CANCELLED: "Entering the as-built details was cancelled.",
        TranslationKeys.EASEMENT_FORM_CANCELLED: "Entering the easement area details was cancelled.",
        TranslationKeys.KAVITRO_GEOMETRY_NOT_FOUND: "No geometry was found on the layer to send to Kavitro.",
        TranslationKeys.KAVITRO_GEOMETRY_SYNC_FAILED: "Sending the geometry to Kavitro failed.",
        TranslationKeys.EASEMENT_PDF_NUMBER_LABEL: "Easement no: {number}",
        TranslationKeys.EASEMENT_PDF_AREA_LABEL: "Total area: {area} m²",
        TranslationKeys.EASEMENT_PDF_SCALE_LABEL: "Scale: 1:{scale}",
        TranslationKeys.MAP_SHOW_NONE_FOUND: "None of the linked properties ({total}) was found on the property layer. Check that the project has the right property layer. Missing: {missing}",
        TranslationKeys.MAP_SHOW_SOME_MISSING: "The map shows {found} of {total} linked properties. Missing from the property layer: {missing}",
        TranslationKeys.MAP_SHOW_LOAD_FAILED: "The linked properties could not be read from Kavitro, so nothing was shown on the map.",
        TranslationKeys.CARD_DETAIL_REFRESH: "Refresh",
        TranslationKeys.ASBUILT_FEATURE_EXISTS_QUESTION: "As-built {item_id} already has a feature on the map. Should the new drawing replace it or be added to the same feature as a new part?",
        TranslationKeys.ASBUILT_FEATURE_EXISTS_REPLACE_ONLY: "As-built {item_id} already has a feature on the map. Layer \"{layer}\" does not allow multi-part features, so the new drawing can only replace the old feature.",
        TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SAME_LAYER: "The source and target are the same layer. Choose another source layer; a layer cannot copy into itself.",
        TranslationKeys.SETTINGS_SHARED_SEWER_REMOVE_ROW: "Remove row",
        TranslationKeys.MODULE_LABEL_EDIT_TOOLTIP: "Change: {title}",
        TranslationKeys.LINK_REVIEW_ADD_SELECTED: "Add the selected links",
        TranslationKeys.LINK_PROPERTIES_ADDED_NOTE: "Added {added} new links; {already} were already linked.",
        TranslationKeys.REMOVE_PROPERTIES: "Remove linked properties",
        TranslationKeys.LINK_REVIEW_MARK_REMOVE: "Already linked – tick the ones to remove",
        TranslationKeys.LINK_REVIEW_SAVE_CHANGES: "Save changes",
        TranslationKeys.LINK_REMOVE_TITLE: "Remove linked properties",
        TranslationKeys.LINK_REMOVE_HINT: "Tick the properties whose link to this record to remove. Properties and map layers stay as they are.",
        TranslationKeys.LINK_REMOVE_SHOW_ON_MAP: "Show on map",
        TranslationKeys.LINK_REMOVE_SELECTED: "Remove selected",
        TranslationKeys.LINK_REMOVE_CONFIRM: "{count} property links will be removed from record {pid}:\n{list}\n\nProperties and map layers stay as they are. Continue?",
        TranslationKeys.LINK_REMOVE_EASEMENT_WARNING: "The easement also loses these properties' area, price and payment date in Kavitro; the final cut has to be made again.",
        TranslationKeys.LINK_REMOVE_DONE: "Removed {count} links. The record now has {total} linked properties.",
        TranslationKeys.LINK_REMOVED_NOTE: "Removed {removed} links.",
        TranslationKeys.LINK_REMOVE_FAILED: "The links could not be removed.\n\nDetails: {error}",
        TranslationKeys.LINK_REMOVE_LOAD_FAILED: "The record's linked properties could not be read from Kavitro, so no link can be removed.\n\nDetails: {error}",
        TranslationKeys.LINK_REMOVE_NONE: "The record has no linked properties.",
        TranslationKeys.SETTINGS_RESET_CONFIRM: "Empty all values of this card? Nothing is saved until you press Confirm at the bottom of Settings.",
        TranslationKeys.SETTINGS_RESET_PENDING: "The values are emptied but not saved. Press Confirm to save.",
        TranslationKeys.SETTINGS_UNSAVED_TITLE: "Unsaved changes",
        TranslationKeys.SETTINGS_UNSAVED_MESSAGE: "You have unsaved Settings changes.\n\nDo you want to save or discard them?",
        TranslationKeys.SETTINGS_DISCARD_BUTTON: "Discard",
        TranslationKeys.SETTINGS_APPLY_FAILED_TITLE: "Settings were not saved",
        TranslationKeys.SETTINGS_APPLY_FAILED_BODY: "Changes on these cards could not be saved:\n\n{cards}\n\nThese changes are still pending. Try again with Confirm. Changes on the other cards were saved.",
        TranslationKeys.SETTINGS_GEOSPATIAL_SWITCH_MANUAL_BUTTON: "Switch to manual setup",
        TranslationKeys.SETTINGS_GEOSPATIAL_SWITCH_MANUAL_TITLE: "Switch to manual setup?",
        TranslationKeys.SETTINGS_GEOSPATIAL_SWITCH_MANUAL_BODY: "Geospatial mode is turned off and setup continues manually. The Open mapper button disappears from the module cards, and you can choose the base layers yourself again.\n\nNothing is deleted: QGIS layers, the modules' layer choices and data copied with the mapper stay.\n\nThe change is saved when you press Confirm at the bottom of Settings.",
        TranslationKeys.PROPERTY_ADD_NO_IMPORT_LAYER_TOOLTIP: "The project has no property import layer, or it is empty. Add an SHP file first.",
        TranslationKeys.PROPERTY_IMPORT_LAYERS_REPLACED: "The previous import layer was removed from the project: {names}",
        TranslationKeys.PROPERTY_DELETE_BY_ID_CONFIRM_TITLE: "Confirm deletion",
        TranslationKeys.PROPERTY_DELETE_BY_ID_CONFIRM_BODY: "This property will be deleted from Kavitro:\n\nID: {id}\nCadastral number: {number}\nAddress: {address}\n\n{map_note}\n\nThe deletion cannot be undone. Delete it?",
        TranslationKeys.PROPERTY_DELETE_BY_ID_MAP_REMOVE: "Its features with this number ({count}) are also removed from the map layers: {layers}.",
        TranslationKeys.PROPERTY_DELETE_BY_ID_MAP_NONE: "The map layers have no feature with this number.",
        TranslationKeys.PROPERTY_DELETE_BY_ID_MAP_SHARED: "Map layers are not changed: Kavitro has other records with this number, or it could not be checked.",
        TranslationKeys.PROPERTY_DELETE_BY_ID_MAP_READ_FAILED: "The property layer could not be read, so it is not clear what would be removed from the map. Nothing was deleted.",
        TranslationKeys.PROPERTY_DELETE_BY_ID_MAP_REMOVED: "{count} features were removed from the map layers.",
        TranslationKeys.PROPERTY_DELETE_BY_ID_MAP_FAILED: "The property was deleted from Kavitro, but its feature could not be removed from the map layer: {error}",
        TranslationKeys.PROPERTY_DELETE_BY_ID_DELETE_BUTTON: "Delete",
        TranslationKeys.PROPERTY_DELETE_BY_ID_NOT_FOUND: "No property with ID {id} was found. Nothing was deleted.",
        TranslationKeys.PROPERTY_DELETE_BY_ID_PREVIEW_FAILED: "The property could not be loaded, so nothing was deleted.\n\n{error}",
        TranslationKeys.PROPERTY_TREE_TOGGLE_TOOLTIP: "Show/hide related records",
        TranslationKeys.TASK_FILES_PDF_PREVIEW_UNAVAILABLE: "This QGIS version cannot show the PDF here (Qt {qt_version}). Use “Open externally” to open the file.",
        TranslationKeys.TASK_FILES_EXTERNAL_DOWNLOADING: "Downloading file: {done} / {total}",
        TranslationKeys.TASK_FILES_EXTERNAL_DOWNLOADING_NO_SIZE: "Downloading file: {done}",
        TranslationKeys.TASK_FILES_EXTERNAL_DOWNLOAD_CANCEL: "Cancel",
        TranslationKeys.TASK_FILES_EXTERNAL_DOWNLOAD_CANCELLED: "Download cancelled.",
        TranslationKeys.EASEMENT_PREVIEW_ROUND_ENDS: "Round ends",
        TranslationKeys.EASEMENT_PREVIEW_DRAWING_EXISTS_TITLE: "File already exists",
        TranslationKeys.EASEMENT_PREVIEW_DRAWING_EXISTS_MESSAGE: "This easement already has a file named {name} in Kavitro.\n\nReplace that file, or add a new version named {new_name}?",
        TranslationKeys.EASEMENT_PREVIEW_DRAWING_REPLACE: "Replace",
        TranslationKeys.EASEMENT_PREVIEW_DRAWING_NEW_VERSION: "New version",
        TranslationKeys.EASEMENT_PREVIEW_DRAWING_FILES_CHECK_FAILED: "The easement's files could not be read from Kavitro, so it is not known whether {name} already exists.\n\nPublish anyway?",
        TranslationKeys.EASEMENT_PREVIEW_DRAWING_FILE_NAME: "File name: {name}",
        TranslationKeys.EASEMENT_PREVIEW_DRAWING_OLD_NOT_REMOVED: "The new file was uploaded, but the old file {name} could not be removed. Check the easement's files in Kavitro.",
        TranslationKeys.TEMP_LAYER_OVERWRITE_CONFIRM: "The file already exists:\n{path}\n\nLayers in the file: {layers}\nLoaded layers removed from the project: {loaded}\n\nThe old file is renamed to the backup\n{backup}\nand a new GeoPackage is created in its place.",
        TranslationKeys.TEMP_LAYER_OVERWRITE_BUTTON: "Overwrite",
        TranslationKeys.TEMP_LAYER_BACKUP_NOTE: "The old file is kept as a backup:\n{backup}",
        TranslationKeys.TEMP_LAYER_BACKUP_FAILED: "The old file could not be renamed to a backup, so nothing was overwritten.\n\nDetails: {error}",
        TranslationKeys.NONE_DASH: "–",
        TranslationKeys.GEOSPATIAL_LAYER_MAPPER_CRS_MISSING: "The source or target layer has no coordinate system, so the features cannot be put in the right place. Nothing was transferred.",
        TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TRANSFORM_UNAVAILABLE: "No transform can be made between the coordinate systems of \"{source}\" and \"{target}\", so nothing was transferred. Check both layers' coordinate systems.",
        TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NOTHING_WRITTEN: "The transfer was stopped and nothing was written: the target layer is as it was. Fix the errors and try again.\n\nErrors:\n{errors}",
        TranslationKeys.WEB_PAGE_OPEN_FAILED: "The web page could not be opened.\n\nAddress: {url}",
        TranslationKeys.WEB_LINK_MISSING: "The record's web address cannot be built: the module's Kavitro address is missing.",
        TranslationKeys.KAVITRO_SYNC_RETRY: "Try again",
        TranslationKeys.KAVITRO_SYNC_KEEP: "Leave it for now",
        TranslationKeys.KAVITRO_SYNC_DIFFERS_NOTE: "The change is saved on the map, but Kavitro still has the old shape. Try again now or save again later.",
        TranslationKeys.PROJECT_PREVIEW_SAVE_SYNC_FAILED: "The area of project {item_id} was saved on the layer, but its geometry could not be sent to Kavitro. Details: {error}",
        TranslationKeys.EASEMENT_FINAL_GEOMETRY_SYNC_FAILED: "The final cut was saved on the Easement layer, but its geometry could not be sent to Kavitro.",
        TranslationKeys.PROJECT_AREA_EXISTS_QUESTION: "Project {item_id} already has an area on the map. Should the new drawing replace it or be added to the same area as a new part?",
        TranslationKeys.PROJECT_AREA_EXISTS_REPLACE_ONLY: "Project {item_id} already has an area on the map. Layer \"{layer}\" does not allow multi-part features, so the new drawing can only replace the old area.",
        TranslationKeys.PROJECT_AREA_REPLACE: "Replace",
        TranslationKeys.PROJECT_AREA_ADD_PART: "Add to it",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_ARCHIVE_EDIT: "The archive layer could not enter edit mode. Nothing was archived.",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_NOT_FOUND: "Property {tunnus} was not found on the property layer. Nothing was archived.",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_COPY: "Copying property {tunnus} to the archive layer failed. Nothing was archived.",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_ARCHIVE_COMMIT: "Saving the archive layer failed. Nothing was archived.{details}",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_MAIN_EDIT: "The property layer could not enter edit mode. The archive copies are saved, but the properties also remain on the property layer.",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_MAIN_DELETE: "Deleting from the property layer failed. The archive copies are saved, but the properties also remain on the property layer.",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_MAIN_COMMIT: "Saving the property layer failed. The archive copies are saved, but the properties also remain on the property layer.{details}",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_LOOKUP: "Checking property {tunnus} in the backend failed.{details}",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_MULTIPLE: "Property {tunnus} was not archived in the backend: it has several active matches.",
        TranslationKeys.PROPERTY_ARCHIVE_ERROR_BACKEND_ARCHIVE: "Archiving property {tunnus} in the backend failed.{details}",
        TranslationKeys.TASK_FILES_UPLOAD_STOPPED: "File upload stopped. Uploaded: {uploaded}. Saving “{failed}” was not confirmed; check the file list before retrying. Not sent: {pending}.\n{pending_names}",
        TranslationKeys.TASK_FILES_UPLOADING: "Uploading {index}/{total}: {name}",
        TranslationKeys.TASK_FILES_UPLOAD_CANCEL: "Cancel upload",
        TranslationKeys.TASK_FILES_UPLOAD_CANCELLING: "Stopping after “{name}” finishes…",
        TranslationKeys.TASK_FILES_UPLOAD_CANCELLED: "Upload cancelled. Uploaded: {uploaded}. Not sent: {pending}.\n{pending_names}",
        TranslationKeys.WORKS_GEOMETRY_SYNC_STOPPED: "Saving geometries to Kavitro stopped at map feature {feature_id}. Further features not processed: {pending}. Map edits are retained, but their backend state needs checking.",
        TranslationKeys.API_REQUEST_RUNNING: "Contacting Kavitro…",
        TranslationKeys.API_REQUEST_RATE_WAIT: "Server rate limit. The same request will retry automatically in {seconds} s.",
        TranslationKeys.API_REQUEST_PACING_WAIT: "Waiting {seconds} s between requests to avoid the server limit. Continuing automatically.",
        TranslationKeys.API_REQUEST_CANCELLED: "The request was cancelled before sending. Earlier operations may be saved; check the result before continuing.",
        TranslationKeys.API_REQUEST_CANCELLING: "Cancelling the wait. Waiting for the response if the request was already sent…",
        TranslationKeys.API_RATE_LIMIT_REQUEST_TOO_LARGE: "The request exceeds the mutation limit (HTTP 429). Split it into smaller requests; waiting will not resolve this error.",
        TranslationKeys.PROPERTY_ADD_RATE_WAIT: "Property {tunnus}: server rate limit. The same save will retry automatically in {seconds} s.",
        TranslationKeys.PROPERTY_ADD_PACING_WAIT: "Property {tunnus}: saving will continue in {seconds} s.",
        TranslationKeys.PROPERTY_CHECK_CANCELLED: "Check cancelled. {done}/{total} properties checked. Run the check again before adding the selected properties.",
        TranslationKeys.PROPERTY_ARCHIVE_LOOKUP_PROGRESS: "Checking backend status of properties missing from the import: {done}/{total}. The archive plan opens afterwards.",
        TranslationKeys.PROPERTY_ARCHIVE_LOOKUP_CANCELLED: "Archive plan preparation cancelled. No properties were archived or added.",
        TranslationKeys.PROPERTY_IMPORT_BULK_LABEL: "Set for all:",
        TranslationKeys.PROPERTY_IMPORT_BULK_SET: "Set",
        TranslationKeys.PROPERTY_IMPORT_BULK_SKIPPED: "{count} properties do not allow this action and kept their previous choice.",
        TranslationKeys.PROPERTY_TOOLTIP_PENDING: "No check result yet. Press \"Run check\".",
        TranslationKeys.PROPERTY_TOOLTIP_BACKEND_OK: "The property exists in Kavitro and its data matches the import.",
        TranslationKeys.PROPERTY_TOOLTIP_BACKEND_ISSUES: "Backend: {causes}",
        TranslationKeys.PROPERTY_TOOLTIP_MAIN_OK: "The property is on the main map layer and its date is not older than the import.",
        TranslationKeys.PROPERTY_TOOLTIP_MAIN_ISSUES: "On the map: {causes}",
        TranslationKeys.PROPERTY_TOOLTIP_ARCHIVE_NONE: "Archiving only concerns properties that are no longer in the import. There is no plan for this row.",
        TranslationKeys.PROPERTY_TOOLTIP_ARCHIVE_BACKEND_PLANNED: "Adding will archive the property in Kavitro.",
        TranslationKeys.PROPERTY_TOOLTIP_ARCHIVE_BACKEND_SKIP: "The property was not found in Kavitro, so nothing will be archived.",
        TranslationKeys.PROPERTY_TOOLTIP_ARCHIVE_MAP_PLANNED: "Adding will move the main layer feature to the archive layer.",
        TranslationKeys.PROPERTY_IMPORT_ADDRESS_MISSING: "The import has no address, but the backend record has one. Needs a decision; the backend address is not overwritten automatically.",
        TranslationKeys.PROPERTY_ADD_STOPPED_RESULT: "Stopped due to an error. Processed {done}/{total}. Succeeded: {succeeded}. Failed: {failed}. Not processed: {pending}.",
        TranslationKeys.PROPERTY_ADD_RESPONSE_INVALID: "The server response did not confirm that the property was saved.",
        TranslationKeys.PROPERTY_ADD_STAGE_CREATE: "Creating the property",
        TranslationKeys.PROPERTY_ADD_STAGE_UPDATE: "Updating property data",
        TranslationKeys.PROPERTY_ADD_STAGE_USES: "Saving intended uses",
        TranslationKeys.PROPERTY_ADD_CANCELLED_RESULT: "Cancelled. Processed {done}/{total}. Succeeded: {succeeded}. Failed: {failed}. Not processed: {pending}.",
        TranslationKeys.PROPERTY_ADD_LOOKUP_FAILED: "Backend existence check failed. The property was not added.",
        TranslationKeys.PROPERTY_ADD_WRITE_FAILED: "Backend save did not fully succeed. Check the property again before retrying.",
        TranslationKeys.PROPERTY_ADD_AMBIGUOUS: "An archived property or multiple active matches were found. Separate review is required; no automatic changes were made.",
        TranslationKeys.PROPERTY_ADD_MAP_FAILED: "The backend operation completed, but adding to the main layer failed or the layer is being edited.",
        TranslationKeys.PROPERTY_ADD_LAYER_CHANGED: "The import or main layer changed or is unavailable. Check the property again.",
        TranslationKeys.CLEAR_VALUE: "Clear value",
        TranslationKeys.PROPERTY_ID_PLACEHOLDER: "Property ID",
        TranslationKeys.MISSING_PROPERTY_ID_TITLE: "Missing ID",
        TranslationKeys.MISSING_PROPERTY_ID_BODY: "Please enter a property id.",
        TranslationKeys.PROPERTY_LAYER_FIELD_NOT_FOUND: "Field '{field_name}' not found on the property layer.",
        TranslationKeys.PROPERTY_GENERATE_SEARCH_FIELD: "Create/refresh search field",
        TranslationKeys.PROPERTY_SEARCH_FIELD_MISSING_BODY: "The selected main property layer does not contain the search_field field. Property search and automatic map zoom may not work without it.\n\nOpen Property management and run 'Create/refresh search field'.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_MISSING_TOOLTIP: "search_field is missing. Create it for property search and zoom.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_EXISTS_TOOLTIP: "search_field exists. You can refresh its values if needed.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_PROGRESS_TITLE: "Property search field",
        TranslationKeys.PROPERTY_SEARCH_FIELD_PROGRESS_LABEL: "Building property search field...",
        TranslationKeys.PROPERTY_SEARCH_FIELD_LAYER_INVALID: "The property layer is missing or invalid.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_NO_SOURCE_FIELDS: "The layer has none of the fields the search field is built from.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_EDIT_FAILED: "Could not start editing the layer.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_ADD_FAILED: "Could not add the search_field field.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_MISSING: "The search_field field was not found on the layer after adding it.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_SAVE_FAILED: "Could not save the search field changes.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_CREATED_BODY: "Property search field is ready. Updated features: {count}.",
        TranslationKeys.PROPERTY_SEARCH_FIELD_FAILED_BODY: "Could not create the property search field.\n\nDetails: {error}",
        TranslationKeys.ADD_UPDATE_PROGRESS_PREFIX: "Adding properties",
        TranslationKeys.ADD_UPDATE_PROGRESS_PREFIX_NO_CHECKS: "Adding (no checks)",
        TranslationKeys.ADD_UPDATE_PROGRESS_FINISHED: "Finished",
        TranslationKeys.ADD_UPDATE_PROGRESS_FINISHED_NO_CHECKS: "Finished (no checks)",
        TranslationKeys.ADD_UPDATE_PROGRESS_TEMPLATE: "{prefix} {done}/{total}",
        TranslationKeys.ADD_UPDATE_PROGRESS_COUNTS: "Processed {done}/{total} properties · Remaining {remaining}",
        TranslationKeys.ADD_UPDATE_PROGRESS_ELAPSED: "Elapsed {duration}",
        TranslationKeys.ADD_UPDATE_PROGRESS_ESTIMATING: "Calculating remaining time…",
        TranslationKeys.ADD_UPDATE_PROGRESS_ESTIMATE: "Approximately {duration} remaining",
        TranslationKeys.ADD_UPDATE_PROGRESS_CURRENT: "Property {tunnus}: save in progress.",
        TranslationKeys.ADD_UPDATE_PROGRESS_CANCELLED_TEMPLATE: "{prefix} - cancelled at {done}/{total}",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_TITLE: "Review archive plan",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_SCOPE: "Scope: {county} / {municipality} / {settlements}",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_INTRO: "{count} properties are missing from the complete import for the selected settlements. Review the planned map and backend actions before continuing.",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_TUNNUS: "Cadastral number",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_SETTLEMENT: "Settlement",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_MAP: "Map",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_BACKEND: "Backend",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_COLUMN_NOTE: "Note",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_MAP_MOVE: "Move to archive",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_BACKEND_ARCHIVE: "Archive",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_BACKEND_MISSING: "No active property — skip",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_BACKEND_FAILED: "Check failed — skip",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_BACKEND_MULTIPLE: "Multiple active matches — skip",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_CONFIRM: "Confirm and continue",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_CANCEL: "Cancel",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_COMPLETENESS_CONFIRM: "I confirm that the import contains the complete current data for the selected settlements.",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_STALE_TITLE: "Archive plan is no longer current",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_STALE_BODY: "The selected area or import layer changed after the checks. Run the checks again before applying changes.",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_PARTIAL_TITLE: "Archive completed with issues",
        TranslationKeys.PROPERTY_ARCHIVE_PLAN_PARTIAL_BODY: "Map archived: {moved}. Backend archived: {archived}. Failed or skipped operations: {failed}.",
        TranslationKeys.PROPERTY_ARCHIVE_SCOPE_SKIPPED: "Missing-property archiving is disabled for this run. Select at least one settlement and load its complete, non-empty import data.",
        TranslationKeys.PROPERTY_ARCHIVE_MOVED_EXCLUDED: "{count} missing cadastral numbers were found elsewhere in the import and excluded from automatic archiving.",
    TranslationKeys.SERVER_REQUEST_FAILED: "Server request failed (HTTP {status_code}).",
    TranslationKeys.SERVER_REQUEST_REFUSED: "The server refused the request ({reason}). You stay signed in; try again later.",
    TranslationKeys.NETWORK_ERROR: "Network error: {error}",
    TranslationKeys.SERVER_REQUEST_NOT_COMPLETED: "The server could not complete the request. Details are in the plugin log.",
    TranslationKeys.NETWORK_DNS_FAILED: "the server address was not found, check the internet connection",
    TranslationKeys.NETWORK_CONNECTION_REFUSED: "the server refused the connection",
    TranslationKeys.NETWORK_READ_TIMEOUT: "the server did not answer in time",
    TranslationKeys.NETWORK_CONNECT_TIMEOUT: "connecting to the server timed out",
    TranslationKeys.NETWORK_UNREACHABLE: "the network is unreachable",
    TranslationKeys.NETWORK_CONNECTION_FAILED: "could not connect to the server",
    TranslationKeys.KAVITRO_PLUGIN_TITLE: "Kavitro Plugin",
    TranslationKeys.USERNAME_LABEL: "Username:",
    TranslationKeys.PASSWORD_LABEL: "Password:",
    TranslationKeys.LOGIN_BUTTON: "Login",
    TranslationKeys.CANCEL_BUTTON: "Cancel",
    TranslationKeys.TOGGLE_PASSWORD: "Show Password",
    TranslationKeys.LOGIN_USERNAME_REQUIRED: "Please enter your username.",
    TranslationKeys.LOGIN_PASSWORD_REQUIRED: "Please enter your password.",
    TranslationKeys.LOGIN_USERNAME_INVALID: "Check your username.",
    TranslationKeys.LOGIN_PASSWORD_INVALID: "Check your password.",
    TranslationKeys.LOGIN_CREDENTIALS_INVALID: "Username or password does not match.",
    TranslationKeys.LOGIN_SERVER_UNAVAILABLE: "Login failed. Please try again.",
    TranslationKeys.LOGIN_TOO_MANY_ATTEMPTS: "Too many login attempts. Wait a minute and try again.",
    TranslationKeys.MFA_CODE_PROMPT: "Enter the 6-digit code from your authenticator app, or one of your recovery codes.",
    TranslationKeys.MFA_CODE_REQUIRED: "Enter the code.",
    TranslationKeys.MFA_CODE_FORMAT: "The code is 6 digits. A recovery code is 8 letters and digits.",
    TranslationKeys.MFA_CODE_INVALID: "The code is wrong or has expired. Try again.",
    TranslationKeys.MFA_VERIFY_BUTTON: "Verify",
    TranslationKeys.MFA_BACK_BUTTON: "Back",
    TranslationKeys.MFA_SETUP_REQUIRED: "Your organisation requires two-factor authentication. Turn it on in the Kavitro web app, then try again.",
    TranslationKeys.MFA_OPEN_WEB_APP: "Open Kavitro web app",
    TranslationKeys.SESSION_STORAGE_WARNING_TITLE: "Session was not fully saved",
    TranslationKeys.SESSION_STORAGE_MEMORY_ONLY: "QGIS secure session storage could not be opened. You can continue working during this QGIS run, but you must sign in again after closing QGIS. Neither the Kavitro password nor the access token was stored in plaintext.",
    TranslationKeys.SESSION_STORAGE_MIGRATION_PENDING: "The session was restored, but the legacy authentication entry could not be cleaned completely. You can continue working and cleanup will be retried on a later suitable startup or sign-in.",
    TranslationKeys.SESSION_STORAGE_CLEANUP_FAILED: "Removal of the legacy plaintext access token from QGIS settings could not be verified. Finish work securely and contact support; do not share the QGIS profile or its backup.",
    TranslationKeys.UNKNOWN_MODULE: "Unknown module: {module}",
    TranslationKeys.USER: "User",
    TranslationKeys.ROLES: "Roles",
    TranslationKeys.CONFIRM: "Confirm",
    TranslationKeys.NAME: "Name",
    TranslationKeys.EMAIL: "Email",
    TranslationKeys.PREFERRED_MODULE: "Preferred module",
    TranslationKeys.COUNTY: "County",
    TranslationKeys.MUNICIPALITY: "Municipality",
    TranslationKeys.DUE: "Due at",
    TranslationKeys.SELECT_SETTLEMENTS: "Select Settlements",
    # Added: Welcome page and layer picker texts
    TranslationKeys.NO_PROJECT_LOADED_TITLE: "No Project Loaded",
    TranslationKeys.NO_PROJECT_LOADED_MESSAGE: "Please load a QGIS project before using this plugin.",
    TranslationKeys.PROJECT_FOLDER_CREATE_CONFIRM: "Generating a project folder from the prepared template is intended primarily for new projects. Check that a folder with the same contents has not already been created.\n\nThe template folder will be copied to the following location.\n\nSource folder:\n{source}\n\nDestination folder:\n{destination}\n\nCheck the destination path. Continue?",
    TranslationKeys.PROJECT_FOLDER_SOURCE_INVALID: "The configured source folder is missing or is not a directory:\n{path}",
    TranslationKeys.PROJECT_FOLDER_TARGET_INVALID: "The configured target folder is missing or is not a directory:\n{path}",
    TranslationKeys.PROJECT_FOLDER_TARGET_INSIDE_SOURCE: "The target folder must not be the template folder or be located inside it.\n\nSource folder:\n{source}\n\nTarget folder:\n{target}",
    TranslationKeys.PROJECT_FOLDER_DESTINATION_INVALID: "A safe destination folder could not be created from the project name.",
    TranslationKeys.PROJECT_FOLDER_NUMBER_MISSING: "The selected folder naming rule includes the project number, but this project has no number. The folder was not created.",
    TranslationKeys.PROJECT_FOLDER_ALREADY_EXISTS: "The destination folder already exists:\n{path}",
    TranslationKeys.PROJECT_FOLDER_COPY_FAILED: "Could not create the project folder:\n{error}",
    TranslationKeys.PROJECT_FOLDER_LINK_CONFIRM: "Do you want to add the generated folder path to the Kavitro project?\n\nFolder:\n{path}",
    TranslationKeys.PROJECT_FOLDER_LINK_UPDATE_FAILED: "The folder exists in the file system, but its path could not be saved to the Kavitro project.\n\nFolder:\n{path}\n\nError:\n{error}",
    TranslationKeys.PROJECT_FOLDER_LINK_ACTION: "Add or update",
    TranslationKeys.PROJECT_FOLDER_EXISTING_LINK_CONFIRM: "The folder already exists at the destination. Kavitro will not copy or modify its contents.\n\nExisting folder:\n{path}\n\nDo you want to add or update this folder path on the Kavitro project?",
    TranslationKeys.PROJECT_FOLDER_EXISTING_LINK_SUCCESS: "The existing folder path was added or updated on the Kavitro project.\n\nFolder:\n{path}\n\nThe Open folder button on this project card is ready to use.",
    TranslationKeys.SETTINGS_SETUP_MISSING_TITLE: "Module setup missing",
    TranslationKeys.SETTINGS_SETUP_MISSING_MESSAGE: "Settings for module {module} are not configured yet. Next, you will be redirected to that module's settings.",
    TranslationKeys.SETTINGS_SETUP_MISSING_NOTE: "Nota bene:\nPlease also review the other module settings while you are in Settings.",
    TranslationKeys.MODULE_SWITCH_FAILED_TITLE: "Module could not be opened",
    TranslationKeys.MODULE_SWITCH_FAILED_MESSAGE: "Module {module} could not be opened. Try again. If the error repeats, restart QGIS.\n\nError details are in the plugin folder log Logs/SwitchLogs.",
    TranslationKeys.HOME_OVERDUE_RECORDS: "records overdue",
    TranslationKeys.HOME_ALSO_DUE_SOON: "and {count} due soon",
    TranslationKeys.HOME_PARTLY_UNREAD: "some numbers could not be read",
    TranslationKeys.HOME_DEADLINES: "Deadlines",
    TranslationKeys.HOME_COLUMN_TOTAL: "total",
    TranslationKeys.HOME_COLUMN_LATE: "overdue",
    TranslationKeys.HOME_COLUMN_SOON: "soon",
    TranslationKeys.HOME_IN_TIME: "in time",
    TranslationKeys.HOME_COUNT_OVERDUE: "{count} overdue",
    TranslationKeys.HOME_COUNT_TOTAL: "{count} in total",
    TranslationKeys.HOME_COUNT_LATE: "{count} overdue",
    TranslationKeys.HOME_DEADLINES_AHEAD: "{module} · deadlines ahead",
    TranslationKeys.HOME_WEEK_LATE: "late",
    TranslationKeys.HOME_WEEK_NUMBER: "{count} w",
    TranslationKeys.HOME_NEW_IN_3_MONTHS: "+{count} new in 3 months",
    TranslationKeys.HOME_YEAR_AGO: "12 months ago",
    TranslationKeys.HOME_THIS_MONTH: "this month",
    TranslationKeys.HOME_ROW_SHOWN: "Filtered",
    TranslationKeys.HOME_ROW_ALL: "All",
    TranslationKeys.INDICATOR_SETTINGS: "Indicator design and colours",
    TranslationKeys.INDICATOR_DESIGN: "Design",
    TranslationKeys.INDICATOR_PALETTE: "Colour set",
    TranslationKeys.INDICATOR_DESIGN_COLUMNS: "Three columns",
    TranslationKeys.INDICATOR_DESIGN_BANDS: "Table in bands",
    TranslationKeys.INDICATOR_DESIGN_FILLED: "Bar as background",
    TranslationKeys.INDICATOR_DESIGN_TABLE_CAPSULES: "Table with capsules",
    TranslationKeys.INDICATOR_DESIGN_BIG_TOTALS: "Large totals",
    TranslationKeys.INDICATOR_DESIGN_SHARE_BARS: "Share in one bar",
    TranslationKeys.INDICATOR_DESIGN_SHARE_LINES: "Share lines",
    TranslationKeys.INDICATOR_DESIGN_CAPSULES: "Measure capsules",
    TranslationKeys.INDICATOR_PALETTE_STANDARD: "Standard",
    TranslationKeys.INDICATOR_PALETTE_PASTEL: "Pastel",
    TranslationKeys.INDICATOR_PALETTE_STRONG: "Strong",
    TranslationKeys.INDICATOR_PALETTE_TEAL: "Kavitro teal",
    TranslationKeys.INDICATOR_PALETTE_COLORBLIND: "Colour-blind friendly",
    TranslationKeys.INDICATOR_PALETTE_GREY: "Grey, overdue stands out",
    TranslationKeys.HOME_SHOW_IN_LIST: "Click overdue or soon to list them; click again to return",
    TranslationKeys.HOW_SELECT_PROPERTIES: "How do you want to select properties?",
    TranslationKeys.PROPERTY_BACKEND_ACTION_PROMPT_TITLE: "Choose action",
    TranslationKeys.PROPERTY_MAIN_LAYER_MISSING_TITLE: "Main layer missing",
    TranslationKeys.PROPERTY_MAIN_LAYER_MISSING_BODY: "Main property layer is not found/invalid. Please configure it in Settings.",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_REQUIRED_TITLE: "Archive layer required",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_REQUIRED_BODY_NO_NAME: "Archive layer is not configured for Properties.\n\nChoose what to do:\n- Open Settings to pick an archive layer\n- Create/load an archive layer inside the same GPKG as MAIN",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_REQUIRED_BODY_NAME: "Archive layer '{name}' is not found/invalid in the project.\n\nChoose what to do:\n- Open Settings to pick an archive layer\n- Create/load an archive layer inside the same GPKG as MAIN",
    TranslationKeys.PROPERTY_OPEN_SETTINGS_FAILED_TITLE: "Open Settings failed",
    TranslationKeys.PROPERTY_OPEN_SETTINGS_FAILED_BODY: "Could not open Settings module automatically.\n\nError: {error}",
    TranslationKeys.PROPERTY_CANNOT_CREATE_ARCHIVE_TITLE: "Cannot create archive layer",
    TranslationKeys.PROPERTY_CANNOT_CREATE_ARCHIVE_BODY: "Auto-creating an archive layer is only supported when MAIN is a GeoPackage (.gpkg) layer.\n\nPlease configure the archive layer in Settings.",
    TranslationKeys.PROPERTY_INVALID_ARCHIVE_NAME_TITLE: "Invalid name",
    TranslationKeys.PROPERTY_INVALID_ARCHIVE_NAME_BODY: "Archive layer name cannot be empty.",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_CREATE_FAILED_TITLE: "Archive layer creation failed",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_CREATE_FAILED_BODY: "Failed to create/load archive layer '{name}'.\n\nError: {error}",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_CREATE_FAILED_BODY_GENERIC: "Failed to create/load archive layer '{name}'.",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_NAME_PROMPT_TITLE: "Create/Load archive layer",
    TranslationKeys.PROPERTY_ARCHIVE_LAYER_NAME_PROMPT_LABEL: "Archive layer name:",
    TranslationKeys.PROPERTY_BOOTSTRAP_REQUIRED_TITLE: "Property main layer is missing",
    TranslationKeys.PROPERTY_BOOTSTRAP_REQUIRED_BODY: "No property main layer is configured in the project. Create a new GeoPackage with empty main and archive layers based on the selected SHP structure?",
    TranslationKeys.PROPERTY_BOOTSTRAP_CREATE: "Create GeoPackage layers",
    TranslationKeys.PROPERTY_BOOTSTRAP_CONTINUE_SHP: "Continue with SHP only",
    TranslationKeys.PROPERTY_BOOTSTRAP_EXISTING_GPKG_TITLE: "GeoPackage already exists",
    TranslationKeys.PROPERTY_BOOTSTRAP_EXISTING_GPKG_BODY: "The file already exists:\n{path}\n\nAdd the property main and archive layers to this file? Existing layers will not be overwritten.",
    TranslationKeys.PROPERTY_BOOTSTRAP_ADD_TO_GPKG: "Add layers",
    TranslationKeys.PROPERTY_BOOTSTRAP_SAVE_DIALOG_TITLE: "Choose property GeoPackage location",
    TranslationKeys.PROPERTY_BOOTSTRAP_FAILED_TITLE: "Property layer creation failed",
    TranslationKeys.PROPERTY_BOOTSTRAP_MISSING_FIELDS_BODY: "The SHP structure is missing required property fields:\n{fields}\n\nNo GeoPackage layers were created.",
    TranslationKeys.PROPERTY_BOOTSTRAP_INVALID_GEOMETRY_BODY: "The SHP must be a polygon layer to create the property main layer. No GeoPackage layers were created.",
    TranslationKeys.PROPERTY_BOOTSTRAP_INVALID_CRS_BODY: "The SHP layer has no valid coordinate reference system. No GeoPackage layers were created.",
    TranslationKeys.PROPERTY_BOOTSTRAP_LAYER_EXISTS_BODY: "A layer named '{name}' already exists in the project or selected GeoPackage. No layer was overwritten; choose another GeoPackage.",
    TranslationKeys.PROPERTY_BOOTSTRAP_INVALID_SOURCE_BODY: "The selected SHP layer is invalid and cannot be used to create property layers.",
    TranslationKeys.PROPERTY_BOOTSTRAP_CREATE_FAILED_BODY: "Creating the property main and archive layers failed during: {stage}. Details were saved to the log.",
    TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_CREATE_MAIN: "main layer creation",
    TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_LOAD_MAIN: "main layer loading",
    TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_CREATE_ARCHIVE: "archive layer creation",
    TranslationKeys.PROPERTY_BOOTSTRAP_STAGE_SAVE_SETTINGS: "layer settings persistence",
    TranslationKeys.PROPERTY_BOOTSTRAP_READY_BODY: "Created and configured main layer '{main}' and archive layer '{archive}' in:\n{path}",
    TranslationKeys.RUN_ATTENTION_CHECKS: "Run checks",
    TranslationKeys.ADD_WITHOUT_CHECKS: "Add without checks",
    TranslationKeys.OPEN_SETTINGS: "Open Settings",
    # Added: ModuleCard/layer picker labels
    TranslationKeys.MAIN_PROPERTY_LAYER: "Properties main layer",
    TranslationKeys.ARCHIVE_LAYER: "Archive layer",
    TranslationKeys.SELECT_LAYER: "Select layer",
    TranslationKeys.PROPERTY_LAYER_OVERVIEW: "This is your properties primary layer. Choose the layer containing the core data you work with.",
    TranslationKeys.MODULE_MAIN_LAYER: "Module layer",
    TranslationKeys.MODULE_LAYER_OVERVIEW: "This is the primary layer used by this module for its own map workflows. The connected-properties 'Show on map' action uses the Properties module main layer.",
    TranslationKeys.ARCHIVE_LAYER_DESCRIPTION: "Use an optional archive layer to store historical or backup data versions.",
    TranslationKeys.PROPERTY_TREE_HEADER: "Property-related data",
    TranslationKeys.PROPERTY_TREE_DEFAULT_MESSAGE: "Select a property on the map",
    TranslationKeys.PROPERTY_TREE_NO_CONNECTIONS: "No connections found",
    TranslationKeys.PROPERTY_TREE_MODULE_EMPTY: "No items",
    TranslationKeys.PROPERTY_NOT_FOUND: "Property not found",
    TranslationKeys.PROPERTY_MISSING_ON_LAYER: "Property not found on layer",
    TranslationKeys.PROPERTY_NOT_FOUND_ON_LAYER: "Property was not found on map layer",
    TranslationKeys.PROPERTY_NOT_SELECTED: "No property selected",
    TranslationKeys.PROPERTY_CONNECTIONS_LOAD_ERROR: "Error: {error}",
    TranslationKeys.PROPERTY_CONNECTIONS_LOAD_FAILED_REASON: "Failed to load connections",
    TranslationKeys.LOGOUT_BUTTON_TOOLTIP: "Log out from your account",
    TranslationKeys.SEARCH_TOOLTIP: "Search Kavitro (at least 3 characters)",
    TranslationKeys.SEARCH_CLEAR: "Clear the search",
    TranslationKeys.MAP_PANEL_OPEN: "Open the Kavitro panel",
    TranslationKeys.MAP_PANEL_COLLAPSE: "Collapse the panel",
    TranslationKeys.SEARCH_PLACEHOLDER: "Search...",
    TranslationKeys.SEARCH_NO_RESULTS: "No results found for '{term}'",
    TranslationKeys.SIDEBAR_COLLAPSE_TOOLTIP: "Collapse Sidebar",
    TranslationKeys.SIDEBAR_EXPAND_TOOLTIP: "Expand Sidebar",
    TranslationKeys.THEME_SWITCH_TOOLTIP: "Switch between dark and light theme",
    TranslationKeys.SESSION_EXPIRED: "Your session has expired. Please sign in again."
    ,TranslationKeys.STATUS_FILTER: "Filter by Status"
    ,TranslationKeys.TAGS_FILTER: "Filter by Tags"
    ,TranslationKeys.TYPE_FILTER: "Filter by Type"
    ,TranslationKeys.TYPE_GROUP_FILTER: "Filter by Type Group"
    ,TranslationKeys.RESET: "Reset"
    ,TranslationKeys.FILTERS_REFRESH: "Refresh filters"
    ,TranslationKeys.FILTERS_CLEAR: "Clear filter selections"
    ,TranslationKeys.RESET_ALL_SETTINGS: "Reset all settings for this module to default values"
    ,TranslationKeys.SETTINGS_RESET_TO_DEFAULTS: "Settings reset to defaults"
    ,TranslationKeys.SETTINGS_RESET_FAILED: "Reset failed"
    ,TranslationKeys.MODULE_ACCESS: "Module Access"
    ,TranslationKeys.OPEN_MAA_AMET_PAGE: "Open Maa-amet page"
    ,TranslationKeys.PROPERTY_MANAGEMENT: "Property Management"
    ,TranslationKeys.ADD_SHP_FILE: "Add SHP file"
    ,TranslationKeys.ADD_PROPERTY: "Add property"
    ,TranslationKeys.REMOVE_PROPERTY: "Remove property"
    ,TranslationKeys.SELECT_SHAPEFILE: "Select Shapefile"
    ,TranslationKeys.SHAPEFILE_LOADED_SUCCESSFULLY: "Shapefile loaded successfully"
    ,TranslationKeys.SHAPEFILE_LOADED_MESSAGE: "Shapefile '{name}' has been successfully loaded in the 'New Properties' group"
    ,TranslationKeys.SHAPEFILE_LOADED_WITH_DATA_MESSAGE: "Shapefile '{name}' has been successfully loaded in the 'New Properties' group ({count} features imported)"
    ,TranslationKeys.INVALID_SHAPEFILE: "Invalid Shapefile"
    ,TranslationKeys.INVALID_SHAPEFILE_MESSAGE: "The selected Shapefile is not valid."
    ,TranslationKeys.SHAPEFILE_LOAD_FAILED: "Shapefile load failed"
    ,TranslationKeys.SHAPEFILE_LOAD_FAILED_MESSAGE: "Failed to load the Shapefile."
    ,TranslationKeys.IMPORTING_SHAPEFILE: "Importing Shapefile"
    ,TranslationKeys.INITIALIZING: "Initializing..."
    ,TranslationKeys.PROGRESS_WORKING: "Working..."
    ,TranslationKeys.LAYER_IMPORT_FINAL_TOUCHES: "Adding final touches..."
    ,TranslationKeys.LAYER_IMPORT_COMPLETE: "Import complete!"
    ,TranslationKeys.RESIDENTIAL: "Residential"
    ,TranslationKeys.OTHER: "Other"
    ,TranslationKeys.CADASTRAL_ID: "Cadastral ID"
    ,TranslationKeys.ADDRESS: "Address"
    ,TranslationKeys.AREA: "Area (m²)"
    ,TranslationKeys.SETTLEMENT: "Settlement"
    ,TranslationKeys.PROPERTY_COLUMN_BACKEND: "Backend"
    ,TranslationKeys.PROPERTY_COLUMN_MAIN_LAYER: "Main layer"
    ,TranslationKeys.PROPERTY_COLUMN_ARCHIVE_BACKEND: "Archive: backend"
    ,TranslationKeys.PROPERTY_COLUMN_ARCHIVE_MAP: "Archive: map"
    ,TranslationKeys.SAVE: "Save"
    ,TranslationKeys.DELETE: "Delete"
    ,TranslationKeys.SELECT: "Select"
    ,TranslationKeys.WARNING: "Warning"
    ,TranslationKeys.INFO: "Info"
    ,TranslationKeys.INVALID_VALUE: "Invalid value"
    ,TranslationKeys.YES: "Yes"
    ,TranslationKeys.NO: "No"
    ,TranslationKeys.OK: "OK"
    ,TranslationKeys.SUCCESS: "Success"
    ,TranslationKeys.ERROR: "Error"
    ,TranslationKeys.PROPERTIES: "Properties"
    ,TranslationKeys.CONTRACTS: "Contracts"
    ,TranslationKeys.PROJECTS: "Projects"
    ,TranslationKeys.LETTERS: "Letters"
    ,TranslationKeys.SPECIFICATIONS: "Specifications"
    ,TranslationKeys.EASEMENTS: "Easements"
    ,TranslationKeys.COORDINATIONS: "Coordinations"
    ,TranslationKeys.TASKS: "Tasks"
    ,TranslationKeys.SUBMISSIONS: "Submissions"
    ,TranslationKeys.MODULE_PROPERTY: "Properties"
    ,TranslationKeys.MODULE_CONTRACT: "Contracts"
    ,TranslationKeys.MODULE_PROJECT: "Projects"
    ,TranslationKeys.MODULE_HOME: "Home"
    ,TranslationKeys.MODULE_SETTINGS: "Settings"
    ,TranslationKeys.MODULE_COORDINATION: "Coordination"
    ,TranslationKeys.MODULE_LETTER: "Letters"
    ,TranslationKeys.MODULE_SPECIFICATION: "Specifications"
    ,TranslationKeys.MODULE_EASEMENT: "Easements"
    ,TranslationKeys.MODULE_SUBMISSION: "Submissions"
    ,TranslationKeys.MODULE_TASK: "Tasks"
    ,TranslationKeys.MODULE_ASBUILT: "As-built"
    ,TranslationKeys.MODULE_WORKS: "Works"
    ,TranslationKeys.MODULE_TAGS: "Tags"
    ,TranslationKeys.MODULE_STATUSES: "Statuses"
    ,TranslationKeys.SELECT_PROPERTIES: "Select Properties"
    ,TranslationKeys.CLOSE: "Close"
    ,TranslationKeys.SELECT_ALL: "Select All"
    ,TranslationKeys.CLEAR_SELECTION: "Clear Selection"
    ,TranslationKeys.TYPE_FILTER_ALL_GROUPS: "All groups"
    ,TranslationKeys.TYPE_FILTER_GROUP_COUNT: "{count} groups"
    ,TranslationKeys.CONTACTS_AND_MORE: "and {count} more"
    ,TranslationKeys.CONTACT_ROLE_CLIENT: "Client"
    ,TranslationKeys.TAG_PICKER_SEARCH: "Search tags..."
    ,TranslationKeys.TAG_PICKER_CLEAR: "Clear"
    ,TranslationKeys.TAG_PICKER_SELECTED: "Selected: {count}"
    ,TranslationKeys.TAG_PICKER_UNGROUPED: "No group"
    ,TranslationKeys.TAG_PICKER_NO_MATCH: "No matches"
    ,TranslationKeys.TAG_PICKER_NO_TAGS: "No tags"
    ,TranslationKeys.TAG_CHIPS_EMPTY: "No tags chosen"
    ,TranslationKeys.STATUS_GROUP_OPEN: "OPEN"
    ,TranslationKeys.STATUS_GROUP_CLOSED: "CLOSED"
    ,TranslationKeys.STATUS_GROUP_OTHER: "OTHER"
    ,TranslationKeys.ADD_SELECTED: "Add Selected"
    ,TranslationKeys.DELETE_BY_ID: "Delete by ID"
    ,TranslationKeys.SELECT_FROM_MAP: "Select from map"
    ,TranslationKeys.SELECT_BY_LOCATION_LIST: "Select by location (list)"
    ,TranslationKeys.RESELECT_FROM_MAP: "Reselect from map"
    ,TranslationKeys.ARCHIVE: "Archive"
    ,TranslationKeys.UNARCHIVE: "Unarchive"
    ,TranslationKeys.CREATE_LOAD_IN_GPKG: "Create/Load in GPKG…"
    ,TranslationKeys.SELECT_COUNTY: "Select County"
    ,TranslationKeys.SELECT_MUNICIPALITY: "Select Municipality"
    ,TranslationKeys.SHOW_ONLY_ATTENTION: "Show only attention"
    ,TranslationKeys.PROPERTY_MANAGEMENT_BY_LOCATION_TITLE: "Property management – filter by location"
    ,TranslationKeys.SELECTED_PROPERTIES_COUNT: "Selected: 0 properties"
    ,TranslationKeys.SELECTED_COUNT_TEMPLATE: "Selected: {count} properties"
    ,TranslationKeys.PROPERTY_TABLE_COUNT_TEMPLATE: "In table: {count} properties"
    ,TranslationKeys.SELECT_PROPERTIES_MAP_INSTRUCTION: "Select one or more properties on the map from the MAIN property layer.\n\nThen choose an action (Archive/Unarchive/Delete)."
    ,TranslationKeys.NO_SELECTION: "No Selection"
    ,TranslationKeys.MISSING_TUNNUS_TITLE: "Missing tunnus"
    ,TranslationKeys.MISSING_TUNNUS_MESSAGE: "Selected features do not contain cadastral tunnus."
    ,TranslationKeys.SELECTION_FAILED_TITLE: "Selection failed"
    ,TranslationKeys.NO_PROPERTY_LAYER_SELECTED: "No property layer selected. Please select a property layer first."
    ,TranslationKeys.CONNECT_PROPERTIES: "connect Prperties"
    ,TranslationKeys.CHOSE_FROM_MAP: "Chose from map"
    ,TranslationKeys.ATTENTION_CAUSE_BACKEND_LOOKUP_FAILED: "backend lookup failed"
    ,TranslationKeys.ATTENTION_CAUSE_MISSING_BACKEND: "missing in backend"
    ,TranslationKeys.ATTENTION_CAUSE_ARCHIVED_ONLY: "archived only"
    ,TranslationKeys.ATTENTION_CAUSE_IMPORT_NEWER: "import newer"
    ,TranslationKeys.ATTENTION_CAUSE_MISSING_MAIN_LAYER: "missing in main layer"
    ,TranslationKeys.ATTENTION_CAUSE_MAIN_LAYER_OLDER: "main layer older"
    ,TranslationKeys.ATTENTION_CAUSE_MAIN_LAYER_LOOKUP_FAILED: "main layer lookup failed"
    ,TranslationKeys.ARCHIVE_MISSING_PROGRESS_START: "Archiving missing ({count}) before add..."
    ,TranslationKeys.ARCHIVE_MISSING_PROGRESS_RESULT: "Archived missing: backend {archived}/{total}, moved {moved}{errors_suffix}"
    ,TranslationKeys.ARCHIVE_MISSING_PROGRESS_ERROR: "Archiving missing ({count}) encountered an error"
    ,TranslationKeys.ARCHIVE_MISSING_PROGRESS_ERRORS_SUFFIX: " (errors)"
        ,TranslationKeys.MAP_SELECTION_NONE: "No properties were selected from the map."
        ,TranslationKeys.MAP_SELECTION_START_FAILED: "Could not start map selection for properties."
        ,TranslationKeys.LINK_PROPERTIES_SUCCESS: "Linked properties saved.\nTotal linked: {count}. {preview}{extra}"
        ,TranslationKeys.LINK_PROPERTIES_MISSING_NOTE: "Missing/not found: {missing}"
        ,TranslationKeys.LINK_PROPERTIES_ERROR: "Could not link properties.\nPending selection ({count}): {preview}\n\nDetails: {err}"
        ,TranslationKeys.ASBUILT_UPDATE_NOTES_ACTION: "Add/Update notes"
        ,TranslationKeys.ASBUILT_UPDATE_NOTES_TITLE: "As-built notes"
        ,TranslationKeys.ASBUILT_UPDATE_NOTES_SUCCESS: "Notes updated for {name}."
        ,TranslationKeys.ASBUILT_UPDATE_NOTES_FAILED: "Failed to update notes for {name}."
        ,TranslationKeys.ASBUILT_NOTES_ADD_NOTE: "Add note"
        ,TranslationKeys.ASBUILT_NOTES_COLUMN_NOTE: "Note"
        ,TranslationKeys.ASBUILT_NOTES_COLUMN_RESOLVED: "Resolved"
        ,TranslationKeys.ASBUILT_NOTES_NO_DATE: "No date"
        ,TranslationKeys.ASBUILT_NOTES_DELETE_ROW: "Delete note"
        ,TranslationKeys.ASBUILT_NOTES_PLACEHOLDER: "Enter note details"
        ,TranslationKeys.ASBUILT_NOTES_OPEN_COUNT: "Open: {count}"
        ,TranslationKeys.ASBUILT_NOTES_ALL_RESOLVED: "All resolved"
        ,TranslationKeys.ASBUILT_NOTES_LOAD_FAILED: "Could not load the description of {name}, so the notes were not opened. Please try again."
        ,TranslationKeys.PROJECT_DRAW_NEW_ACTION: "Draw linked area on map"
        ,TranslationKeys.PROJECT_DRAW_NEW_START_FAILED: "Could not start drawing a new project area on the map."
        ,TranslationKeys.PROJECT_DRAW_NEW_SAVE_FAILED: "The new map area was saved to the layer and linked to project {item_id}, but its geometry could not be sent to Kavitro."
        ,TranslationKeys.PROJECT_DRAW_NEW_LAYER_SAVE_FAILED: "The drawn map area could not be saved to the layer and was removed. Project {item_id} in Kavitro was not changed. Details: {error}"
        ,TranslationKeys.PROJECT_DRAW_NEW_SUCCESS: "A new map area was created and linked to project {item_id} in Kavitro."
        ,TranslationKeys.PROJECT_PREVIEW_ACTION: "Open project area preview"
        ,TranslationKeys.PROJECT_PREVIEW_DIALOG_TITLE: "Project area preview"
        ,TranslationKeys.PROJECT_PREVIEW_INTRO: "Generate a project area preview for {name} ({number}) from linked properties."
        ,TranslationKeys.PROJECT_PREVIEW_INSTRUCTIONS: "Linked properties are selected on the map, dissolved into a temporary preview area, and can then be saved to the configured Projects layer. You can also reassign linked properties from the map before saving."
        ,TranslationKeys.PROJECT_PREVIEW_LAYER_NAME: "Target layer"
        ,TranslationKeys.PROJECT_PREVIEW_CONNECTED_PROPERTIES: "Linked properties"
        ,TranslationKeys.PROJECT_PREVIEW_CONNECTED_PROPERTIES_VALUE: "{count} linked: {preview}"
        ,TranslationKeys.PROJECT_PREVIEW_PROPERTY_CARD_TITLE: "Linked property sample"
        ,TranslationKeys.PROJECT_PREVIEW_BUFFER_DISTANCE: "Buffer distance"
        ,TranslationKeys.PROJECT_PREVIEW_ROUNDED_CORNERS: "Rounded corners"
        ,TranslationKeys.PROJECT_PREVIEW_CORNER_RADIUS: "Corner radius"
        ,TranslationKeys.PROJECT_PREVIEW_CREATE_ACTION: "Refresh preview"
        ,TranslationKeys.PROJECT_PREVIEW_CLEAR_ACTION: "Clear preview"
        ,TranslationKeys.PROJECT_PREVIEW_SAVE_ACTION: "Save area to layer"
        ,TranslationKeys.PROJECT_PREVIEW_NO_CONNECTED_PROPERTIES: "This project has no linked properties yet. Link one or more properties to generate an area preview."
        ,TranslationKeys.PROJECT_PREVIEW_LAYER_SELECTION_FAILED: "Linked properties could not be resolved on the current property layer."
        ,TranslationKeys.PROJECT_PREVIEW_CREATE_FAILED: "Could not create a project area preview from the currently linked properties."
        ,TranslationKeys.PROJECT_PREVIEW_CREATED: "Preview layer {preview} created from {count} linked propertie(s). Buffer: {distance} m. Corner radius: {radius} m."
        ,TranslationKeys.PROJECT_PREVIEW_CLEARED: "Cleared {count} project preview layer(s)."
        ,TranslationKeys.PROJECT_PREVIEW_SAVE_NO_PREVIEW: "Create a project area preview before saving it to the Projects layer."
        ,TranslationKeys.PROJECT_PREVIEW_SAVE_SUCCESS: "Project area for {item_id} was saved to {layer}."
        ,TranslationKeys.PROJECT_PREVIEW_SAVE_FAILED: "Project area for {item_id} could not be saved. Details: {error}"
        ,TranslationKeys.PROJECT_LAYER_MISSING: "Projects layer is not configured or is missing from the project. Please configure the Projects main layer in Settings first."
        ,TranslationKeys.FILTER_LOAD_RETRY_HINT: "Loading failed. Click to try again."
        ,TranslationKeys.GEOMETRY_EDIT_ACTION: "Change location"
        ,TranslationKeys.GEOMETRY_EDIT_TITLE: "Changing the location · {name}"
        ,TranslationKeys.GEOMETRY_EDIT_LAYER_NAME: "Location · {name}"
        ,TranslationKeys.GEOMETRY_EDIT_HINT_POINT: "Move the point on the map or add a new one. When the location is right, press \"Save to Kavitro\"."
        ,TranslationKeys.GEOMETRY_EDIT_HINT_LINE: "Move the line's vertices or draw a new line. Several lines are saved together. When the shape is right, press \"Save to Kavitro\"."
        ,TranslationKeys.GEOMETRY_EDIT_HINT_POLYGON: "Move the area's vertices or draw a new area. Several areas are joined into one when saved. When the shape is right, press \"Save to Kavitro\"."
        ,TranslationKeys.GEOMETRY_EDIT_SAVE: "Save to Kavitro"
        ,TranslationKeys.GEOMETRY_EDIT_CANCEL: "Cancel"
        ,TranslationKeys.GEOMETRY_EDIT_EMPTY: "The temporary layer has no location to save. Draw it on the map."
        ,TranslationKeys.GEOMETRY_EDIT_ONE_POINT: "The temporary layer has several points. Keep one and try again."
        ,TranslationKeys.GEOMETRY_EDIT_PAYLOAD_FAILED: "The location could not be converted to the Kavitro form."
        ,TranslationKeys.GEOMETRY_EDIT_SAVED: "The location was saved to Kavitro. Geospatial brings it to the map layer itself; this may take a while."
        ,TranslationKeys.GEOMETRY_EDIT_SAVE_FAILED: "Saving the location to Kavitro failed. The temporary layer stays; try again."
        ,TranslationKeys.GEOMETRY_EDIT_START_FAILED: "Changing the location could not be started."
        ,TranslationKeys.PROJECT_GEOSPATIAL_LAYER_MISSING: "In Geospatial mode the projects layer is found by the name \"{layer}\", but there is no such layer in the QGIS project. You can order the projects layer setup from Geospatial: contact your Geospatial administrator."
        ,TranslationKeys.PROJECT_GEOSPATIAL_LAYER_AMBIGUOUS: "The QGIS project has several layers named \"{layer}\", so the project area cannot be found. Keep one of them or rename the others."
        ,TranslationKeys.PROJECT_GEOSPATIAL_NOTICE_TITLE: "The projects layer comes from Geospatial"
        ,TranslationKeys.PROJECT_GEOSPATIAL_NOTICE: "In Geospatial mode the plugin finds the projects layer by the name \"{layer}\" and recognises a project by the field \"{field}\". The plugin does not create or edit this layer. If the layer is not in the QGIS project, order its setup from Geospatial: contact your Geospatial administrator."
        ,TranslationKeys.PROJECT_LAYER_INVALID_GEOMETRY: "Projects layer must use polygon geometry for area drawing."
        ,TranslationKeys.ASBUILT_DRAW_NEW_ACTION: "Draw new linked feature on map"
        ,TranslationKeys.ASBUILT_DRAW_NEW_START_FAILED: "Could not start drawing a new As-built feature on the map."
        ,TranslationKeys.ASBUILT_DRAW_NEW_SAVE_FAILED: "The new map feature was saved to the layer and linked to As-built {item_id}, but its geometry could not be sent to Kavitro."
        ,TranslationKeys.ASBUILT_DRAW_NEW_LAYER_SAVE_FAILED: "The drawn map feature could not be saved to the layer and was removed. As-built {item_id} in Kavitro was not changed. Details: {error}"
        ,TranslationKeys.ASBUILT_DRAW_NEW_SUCCESS: "A new map feature was created and linked to As-built {item_id} in Kavitro."
        ,TranslationKeys.ASBUILT_LAYER_MISSING: "As-built layer is not configured or is missing from the project. Please configure the As-built main layer in Settings first."
        ,TranslationKeys.WORKS_CREATE_ON_MAP_BUTTON: "Create on map"
        ,TranslationKeys.WORKS_CREATE_DIALOG_TITLE: "Create work"
        ,TranslationKeys.WORKS_CREATE_PROPERTY_LINK_HINT: "A property found at this location is linked to the work automatically when possible."
        ,TranslationKeys.WORKS_CREATE_PROPERTY_LABEL: "Property"
        ,TranslationKeys.WORKS_CREATE_PROPERTY_NONE: "No property found at this location"
        ,TranslationKeys.WORKS_CREATE_COORDINATES_LABEL: "Coordinates"
        ,TranslationKeys.WORKS_CREATE_TYPE_LABEL: "Type"
        ,TranslationKeys.WORKS_CREATE_TITLE_LABEL: "Title"
        ,TranslationKeys.WORKS_CREATE_TITLE_PLACEHOLDER: "Enter work title"
        ,TranslationKeys.WORKS_CREATE_RESPONSIBLE_LABEL: "Responsible"
        ,TranslationKeys.WORKS_CREATE_STATUS_LABEL: "Status"
        ,TranslationKeys.WORKS_CREATE_DESCRIPTION_LABEL: "Description"
        ,TranslationKeys.WORKS_CREATE_PRIORITY_LABEL: "Priority"
        ,TranslationKeys.WORKS_CREATE_NO_TYPES: "No Works types are currently available for creation. Check module type settings if needed."
        ,TranslationKeys.WORKS_CREATE_TYPES_LOAD_FAILED: "Could not load the work types, so the work cannot be created right now. Check the connection, then close this window and open it again."
        ,TranslationKeys.WORKS_CREATE_OPTIONS_LOAD_FAILED: "Could not load these choices: {fields}. The work can be created without them. To try again, close this window and open it again."
        ,TranslationKeys.WORKS_CREATE_VALIDATE_TYPE: "Please select a work type."
        ,TranslationKeys.WORKS_CREATE_VALIDATE_TITLE: "Please enter a work title."
        ,TranslationKeys.WORKS_CREATE_START_FAILED: "Could not start map capture for a new work."
        ,TranslationKeys.WORKS_LAYER_MISSING: "Works layer is not configured or is missing from the project. Please configure the Works main layer in Settings first."
        ,TranslationKeys.WORKS_MAIN_LAYER_AMBIGUOUS: "Configured Works main layer is ambiguous. Please re-select the Works main layer in Settings."
        ,TranslationKeys.WORKS_LAYER_INVALID_GEOMETRY: "The configured Works layer must be a point layer to create map-based works."
        ,TranslationKeys.WORKS_LAYER_ID_FIELD_MISSING: "The configured Works layer is missing the task id field ext_job_id."
        ,TranslationKeys.WORKS_CREATE_SUCCESS: "Work {task_id} was created successfully."
        ,TranslationKeys.WORKS_CREATE_MAP_SAVE_FAILED: "Task {task_id} was created, but the map feature could not be saved to the Works layer. Details: {error}"
        ,TranslationKeys.WORKS_CREATE_PROPERTY_LINK_FAILED: "Task {task_id} was created and added to the map, but property linking failed for {cadastral}."
        ,TranslationKeys.WORKS_CREATE_FAILED: "Failed to create the new work item."
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_ACTION: "Add point on map"
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_START_FAILED: "Could not start map capture for adding this work to the map."
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_TASK_LOAD_FAILED: "Could not load task {task_id} before creating its map feature."
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_ALREADY_LINKED: "Work {task_id} already has a linked map feature."
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_SAVE_FAILED: "Task {task_id} exists in Kavitro, but its map feature could not be saved to the Works layer. Details: {error}"
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_PROPERTY_LINK_FAILED: "Task {task_id} was added to the map, but property linking failed for {cadastral}."
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_SUCCESS: "Task {task_id} was added to the Works layer."
        ,TranslationKeys.WORKS_ADD_EXISTING_ON_MAP_LOCATION_SYNC_FAILED: "Work {task_id} was added to the Works layer, but its location could not be sent to Kavitro: the map and Kavitro now show different locations."
        ,TranslationKeys.WORKS_PENDING_GIS_ACTION: "Check unlinked GIS works"
        ,TranslationKeys.WORKS_PENDING_GIS_START_FAILED: "Could not start the unlinked GIS works check."
        ,TranslationKeys.WORKS_PENDING_GIS_CHECKING: "Checking map data..."
        ,TranslationKeys.WORKS_PENDING_GIS_DIALOG_TITLE: "Unlinked GIS works"
        ,TranslationKeys.WORKS_PENDING_GIS_DIALOG_INTRO: "These Works layer points are not linked to a Kavitro work item yet. Double-click a row to zoom to it and review a prefilled work creation form."
        ,TranslationKeys.WORKS_PENDING_GIS_NONE: "No new unlinked GIS works were found on the Works layer."
        ,TranslationKeys.WORKS_PENDING_GIS_OPEN_SELECTED: "Open selected"
        ,TranslationKeys.WORKS_PENDING_GIS_COL_ID: "FID"
        ,TranslationKeys.WORKS_PENDING_GIS_COL_TITLE: "Title"
        ,TranslationKeys.WORKS_PENDING_GIS_COL_TYPE: "Type"
        ,TranslationKeys.WORKS_PENDING_GIS_COL_STATUS: "Status"
        ,TranslationKeys.WORKS_PENDING_GIS_COL_UPDATED: "Updated"
        ,TranslationKeys.WORKS_PENDING_GIS_FEATURE_MISSING: "The selected GIS work was not found on the layer anymore or is already linked to Kavitro."
        ,TranslationKeys.WORKS_REPOSITION_ACTION: "Reposition on map"
        ,TranslationKeys.EASEMENT_PREVIEW_ACTION: "Open easement preview"
        ,TranslationKeys.EASEMENT_DRAW_NEW_ACTION: "Draw new linked feature on map"
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_ACTION: "Link existing drawing on map"
        ,TranslationKeys.EASEMENT_EDIT_GEOMETRY_ACTION: "Edit drawing geometry on map"
        ,TranslationKeys.EASEMENT_PREVIEW_DIALOG_TITLE: "Easement preview"
        ,TranslationKeys.EASEMENT_PREVIEW_INTRO: "Preview easement areas for {name} ({number})."
        ,TranslationKeys.EASEMENT_PREVIEW_INSTRUCTIONS: "Connected properties are selected automatically, intersecting utility features are found on configured base layers, and preview buffers are created automatically. Preview layers stay in memory only and are cleared when the dialog closes."
        ,TranslationKeys.EASEMENT_PREVIEW_BUFFER_DISTANCE: "Buffer distance"
        ,TranslationKeys.EASEMENT_PREVIEW_LAYER_NAME: "Configured layer"
        ,TranslationKeys.EASEMENT_PREVIEW_STATUS: "Automation"
        ,TranslationKeys.EASEMENT_PREVIEW_CREATE_FINAL_CUT: "Create final cut"
        ,TranslationKeys.EASEMENT_PREVIEW_ROUNDED_CAPS: "Rounded corners"
        ,TranslationKeys.EASEMENT_PREVIEW_CLEAR_ACTION: "Clear previews"
        ,TranslationKeys.EASEMENT_PREVIEW_LAYER_MISSING: "Layer is not configured or could not be resolved from the current project."
        ,TranslationKeys.EASEMENT_PREVIEW_CREATED: "Preview layer {preview} created from {source}. Selected features: {count}."
        ,TranslationKeys.EASEMENT_PREVIEW_CLEARED: "Cleared {count} preview layer(s)."
        ,TranslationKeys.EASEMENT_PREVIEW_NO_CONNECTED_PROPERTIES: "This easement has no connected properties yet. Select features manually on the map if needed."
        ,TranslationKeys.EASEMENT_PREVIEW_AUTO_SELECTED: "Connected properties selected: {count}. Auto-selected utility features: {layers}."
        ,TranslationKeys.EASEMENT_PREVIEW_ROW_CREATED: "Created automatically: {count} feature(s), {distance} m"
        ,TranslationKeys.EASEMENT_PREVIEW_ROW_SKIPPED: "Skipped automatically: no intersecting features"
        ,TranslationKeys.EASEMENT_PREVIEW_ROW_MISSING: "Skipped automatically: layer not configured"
        ,TranslationKeys.EASEMENT_PREVIEW_ROW_FAILED: "Automatic preview could not be created"
        ,TranslationKeys.EASEMENT_PREVIEW_DEFINE_PROPERTIES: "Define properties from map"
        ,TranslationKeys.EASEMENT_PREVIEW_DEFINE_PROPERTIES_HINT: "This easement has no connected properties yet. Select one or more cadastral properties on the map and link them here."
        ,TranslationKeys.EASEMENT_PREVIEW_LINK_FAILED: "Could not link properties for easement {pid}. Pending selection ({count}): {preview}\n\nDetails: {err}"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_SECTION_HINT: "Review easement-specific property values here before saving. Area, price per area unit and payment data are sent with the easement-property link."
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_AREA: "Area"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_UNIT: "Unit"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_PRICE: "Price / unit"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_CURRENCY: "Currency"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_TOTAL: "Total"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_PAYABLE: "Payable"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_NEXT_PAYMENT: "Next payment"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_DATE_PLACEHOLDER: "YYYY-MM-DD"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_SAVE: "Save easement property data"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_SAVE_SUCCESS: "Easement property data saved. Total linked: {count}. {preview}{extra}"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_SAVE_FAILED: "Could not save easement property data. Pending selection ({count}): {preview}\n\nDetails: {err}"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_NONE_RESOLVED: "None of the selected properties were found in Kavitro."
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_INVALID_DATE: "Next payment date for {property} must be in ISO format YYYY-MM-DD."
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTIES_LOAD_FAILED: "Could not read the easement's properties from Kavitro. Close the preview and open it again.\n\nDetails: {err}"
        ,TranslationKeys.EASEMENT_PREVIEW_PROPERTY_REFRESH_FAILED: "The property data of easement {pid} was saved to Kavitro but could not be read back, so the area was not written to the map layer. Close the preview and open it again.\n\nDetails: {err}"
        ,TranslationKeys.EASEMENT_PREVIEW_FINAL_CREATED: "Final easement area preview {preview} created from {count} intersecting layer(s)."
        ,TranslationKeys.EASEMENT_PREVIEW_FINAL_SKIPPED: "Final easement area was not created because no buffered utility areas intersect the selected properties."
        ,TranslationKeys.EASEMENT_PREVIEW_FINAL_FAILED: "Final easement area preview could not be created."
        ,TranslationKeys.EASEMENT_PREVIEW_DRAWING_PREVIEW: "Preview PDF drawing"
        ,TranslationKeys.EASEMENT_PREVIEW_DRAWING_PUBLISH: "Publish PDF drawing"
        ,TranslationKeys.EASEMENT_PREVIEW_DRAWING_EXPORT_FAILED: "The easement PDF drawing could not be generated. Details: {error}"
        ,TranslationKeys.EASEMENT_PREVIEW_DRAWING_PREVIEW_FAILED: "The generated PDF drawing could not be previewed."
        ,TranslationKeys.EASEMENT_PREVIEW_DRAWING_PUBLISH_SUCCESS: "The easement PDF drawing was uploaded successfully."
        ,TranslationKeys.EASEMENT_PREVIEW_DRAWING_PUBLISH_FAILED: "The easement PDF drawing could not be uploaded."
        ,TranslationKeys.EASEMENT_LAYER_MISSING: "Easement layer is not configured or is missing from the project. Please configure the Easement main layer in Settings first."
        ,TranslationKeys.EASEMENT_LAYER_INVALID_GEOMETRY: "The configured Easement layer must be a polygon layer to store final cut geometry."
        ,TranslationKeys.EASEMENT_LAYER_SAVE_SUCCESS: "Final cut was stored on main easement layer {layer}."
        ,TranslationKeys.EASEMENT_LAYER_SAVE_FAILED: "Final cut could not be stored on the main easement layer. Details: {error}"
        ,TranslationKeys.WORKS_REPOSITION_START_FAILED: "Could not start map capture for repositioning the work."
        ,TranslationKeys.WORKS_REPOSITION_FEATURE_NOT_FOUND: "Work {task_id} could not be found on the configured Works layer."
        ,TranslationKeys.WORKS_REPOSITION_SAVE_FAILED: "Could not save the new map location for work {task_id}. Details: {error}"
        ,TranslationKeys.WORKS_REPOSITION_SUCCESS: "Work {task_id} was repositioned successfully."
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_START_FAILED: "Could not start map capture for linking the existing easement drawing."
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_FEATURE_NOT_FOUND: "No easement feature was found at the clicked location. Please click directly on an easement polygon."
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_SAVE_FAILED: "Could not link backend easement {item_id} to the selected map feature. Details: {error}"
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_SUCCESS: "Backend easement {item_id} was linked to the selected map feature successfully."
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_CONFLICT_MESSAGE: "The clicked easement feature is already linked to backend easement {current_id}.\n\nLinking to {new_id} is blocked. Choose what to do with the existing feature first."
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_DELETE_OPTION: "Delete feature"
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_ARCHIVE_OPTION: "Archive feature"
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_CANCEL_OPTION: "Cancel"
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_DELETE_SUCCESS: "The existing linked feature for backend easement {item_id} was deleted."
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_DELETE_FAILED: "Could not delete the existing linked feature for backend easement {item_id}. Details: {error}"
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_ARCHIVE_SUCCESS: "The existing linked feature for backend easement {item_id} was archived by setting status to (puudub)."
        ,TranslationKeys.EASEMENT_ATTACH_EXISTING_ARCHIVE_FAILED: "Could not archive the existing linked feature for backend easement {item_id}. Details: {error}"
        ,TranslationKeys.EASEMENT_DRAW_NEW_START_FAILED: "Could not start drawing a new easement feature on the map."
        ,TranslationKeys.EASEMENT_DRAW_NEW_SAVE_FAILED: "The new map feature was saved to the layer and linked to easement {item_id}, but its geometry could not be sent to Kavitro."
        ,TranslationKeys.EASEMENT_DRAW_NEW_LAYER_SAVE_FAILED: "The drawn map feature could not be saved to the layer and was removed. Easement {item_id} in Kavitro was not changed. Details: {error}"
        ,TranslationKeys.EASEMENT_DRAW_NEW_SUCCESS: "A new map feature was created and linked to easement {item_id} in Kavitro."
        ,TranslationKeys.EASEMENT_EDIT_GEOMETRY_NOT_FOUND: "No linked map feature was found for backend easement {item_id}."
        ,TranslationKeys.EASEMENT_EDIT_GEOMETRY_START_FAILED: "Could not activate geometry editing for the linked easement feature."
        ,TranslationKeys.EASEMENT_EDIT_GEOMETRY_READY: "Linked easement feature {item_id} is now selected for editing. Use native QGIS move/vertex tools and save layer changes when finished."
        ,TranslationKeys.WORKS_PRIORITY_NONE: "No priority"
        ,TranslationKeys.WORKS_PRIORITY_LOW: "Low"
        ,TranslationKeys.WORKS_PRIORITY_MEDIUM: "Medium"
        ,TranslationKeys.WORKS_PRIORITY_HIGH: "High"
        ,TranslationKeys.WORKS_PRIORITY_URGENT: "Urgent"
        ,TranslationKeys.TASK_FILES_ACTION: "Files"
        ,TranslationKeys.TASK_FILES_DIALOG_TITLE: "Files — {name}"
        ,TranslationKeys.TASK_FILES_COUNT: "Attached files: {count}"
        ,TranslationKeys.TASK_FILES_EMPTY: "No files attached yet."
        ,TranslationKeys.TASK_FILES_COLUMN_NAME: "Name"
        ,TranslationKeys.TASK_FILES_COLUMN_SIZE: "Size"
        ,TranslationKeys.TASK_FILES_COLUMN_TYPE: "Type"
        ,TranslationKeys.TASK_FILES_COLUMN_UPLOADER: "Uploader"
        ,TranslationKeys.TASK_FILES_COLUMN_CREATED: "Created"
        ,TranslationKeys.TASK_FILES_REFRESH: "Refresh"
        ,TranslationKeys.TASK_FILES_PREVIEW: "Preview"
        ,TranslationKeys.TASK_FILES_UPLOAD: "Upload"
        ,TranslationKeys.TASK_FILES_OPEN: "Open externally"
        ,TranslationKeys.TASK_FILES_DELETE: "Delete"
        ,TranslationKeys.TASK_FILES_NO_SELECTION: "Select a file first."
        ,TranslationKeys.TASK_FILES_LOAD_FAILED: "Could not load files for {name}."
        ,TranslationKeys.TASK_FILES_PREVIEW_TITLE: "Preview — {name}"
        ,TranslationKeys.TASK_FILES_PREVIEW_UNSUPPORTED: "Preview is not available for this file type yet. Use external open if needed."
        ,TranslationKeys.TASK_FILES_PREVIEW_TOO_LARGE: "This file is too large to preview in the plugin. Use external open if needed."
        ,TranslationKeys.TASK_FILES_PREVIEW_FAILED: "Could not load preview for file {name}."
        ,TranslationKeys.TASK_FILES_PREVIEW_TRUNCATED: "Showing only the first {count} KB for preview."
        ,TranslationKeys.TASK_FILES_OPEN_FAILED: "Could not open file {name}."
        ,TranslationKeys.TASK_FILES_EXTERNAL_OPEN_CONFIRM: "The file will be opened in the computer's default application.\n\nFile: {name}\nType: .{extension}\n\nOnly open it if you trust the file and its uploader. Continue?"
        ,TranslationKeys.TASK_FILES_EXTERNAL_OPEN_BLOCKED: "File {name} cannot be opened in an external application for security reasons."
        ,TranslationKeys.DESCRIPTION_LINK_WEB_CONFIRM: "The web address will be opened in the computer's default browser.\n\nAddress: {url}{http_warning}\n\nContinue?"
        ,TranslationKeys.DESCRIPTION_LINK_HTTP_WARNING: "\n\nWarning: this address uses an unencrypted HTTP connection."
        ,TranslationKeys.DESCRIPTION_LINK_FOLDER_CONFIRM: "The folder will be opened in the computer's file manager.\n\nFolder: {path}\n\nContinue?"
        ,TranslationKeys.DESCRIPTION_LINK_NETWORK_CONFIRM: "This target is on a network. Continuing will make Windows connect to the displayed server or mapped drive.\n\nServer or mapped drive: {host}\nPath: {path}\n\nContinue only if you recognize and trust this target. Continue?"
        ,TranslationKeys.DESCRIPTION_LINK_FILE_CONFIRM: "The file will be opened in the computer's default application.\n\nFile: {path}\nType: .{extension}\n\nOnly open it if you trust the file. Continue?"
        ,TranslationKeys.DESCRIPTION_LINK_BLOCKED: "The link cannot be opened for security reasons. Supported targets are HTTP and HTTPS addresses and absolute local or confirmed network files and folders.\n\nTarget: {target}"
        ,TranslationKeys.DESCRIPTION_LINK_NOT_FOUND: "The link target was not found or cannot be accessed.\n\nTarget: {target}"
        ,TranslationKeys.DESCRIPTION_LINK_OPEN_FAILED: "The link target could not be opened.\n\nTarget: {target}"
        ,TranslationKeys.TASK_FILES_UPLOAD_DIALOG_TITLE: "Select files to upload"
        ,TranslationKeys.TASK_FILES_UPLOAD_DIALOG_FILTER: "All files (*.*)"
        ,TranslationKeys.TASK_FILES_UPLOAD_SUCCESS: "Uploaded {count} file(s)."
        ,TranslationKeys.TASK_FILES_DELETE_CONFIRM_TITLE: "Delete file"
        ,TranslationKeys.TASK_FILES_DELETE_CONFIRM_MESSAGE: "Delete file {name}?"
        ,TranslationKeys.TASK_FILES_DELETE_SUCCESS: "Deleted file {name}."
        ,TranslationKeys.TASK_FILES_DELETE_FAILED: "Could not delete file {name}."
        ,TranslationKeys.WORKS_TEMP_LAYER_HELPER_TITLE: "Temporary Works layer helper"
        ,TranslationKeys.WORKS_TEMP_LAYER_HELPER_DESCRIPTION: "Temporary development helper. Creates or loads a point-based Works layer either inside the GeoPackage of the selected Works reference layer or in a new standalone GeoPackage file. The created layer is immediately configured as the active Works main layer."
        ,TranslationKeys.WORKS_TEMP_LAYER_CREATE_BUTTON: "Create/load temp Works GPKG layer"
        ,TranslationKeys.WORKS_TEMP_LAYER_PROMPT_TITLE: "Create/load temporary Works layer"
        ,TranslationKeys.WORKS_TEMP_LAYER_PROMPT_LABEL: "Works layer name:"
        ,TranslationKeys.WORKS_TEMP_LAYER_REFERENCE_REQUIRED: "Select a reference layer for Works first, or configure the Property main layer. The helper needs an existing layer to determine the CRS for the new Works layer."
        ,TranslationKeys.WORKS_TEMP_LAYER_GPKG_REQUIRED: "The selected option uses the reference layer GeoPackage, but the reference layer is not GeoPackage-backed. Choose a GPKG layer in the Works layer picker or use standalone GeoPackage creation instead."
        ,TranslationKeys.WORKS_TEMP_LAYER_STORAGE_TITLE: "Where should the Works layer be stored?"
        ,TranslationKeys.WORKS_TEMP_LAYER_STORAGE_MESSAGE: "Choose whether to create/load the Works layer inside the reference layer GeoPackage or as a new standalone GeoPackage file."
        ,TranslationKeys.WORKS_TEMP_LAYER_STORAGE_EXISTING: "Use reference layer GeoPackage"
        ,TranslationKeys.WORKS_TEMP_LAYER_STORAGE_STANDALONE: "Create standalone GeoPackage file"
        ,TranslationKeys.WORKS_TEMP_LAYER_SAVE_DIALOG_TITLE: "Choose standalone Works GeoPackage location"
        ,TranslationKeys.WORKS_TEMP_LAYER_OVERWRITE_TITLE: "Overwrite existing GeoPackage?"
        ,TranslationKeys.WORKS_TEMP_LAYER_OVERWRITE_MESSAGE: "The file already exists:\n{path}\n\nOverwrite it and create a new standalone Works GeoPackage?"
        ,TranslationKeys.WORKS_TEMP_LAYER_NAME_REQUIRED: "Please enter a layer name."
        ,TranslationKeys.WORKS_TEMP_LAYER_CREATE_FAILED: "Failed to create/load temporary Works layer '{name}'.\n\nDetails: {error}"
        ,TranslationKeys.WORKS_TEMP_LAYER_READY: "Temporary Works layer '{name}' is ready and has been configured as the Works main layer."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_HELPER_TITLE: "Geospatial layer mapper"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_HELPER_DESCRIPTION: "Visible only in Geospatial mode. Opens a migration dialog that maps data from an older layer into the selected Geospatial main layer, including geometry transfer and missing-field defaults."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_OPEN_BUTTON: "Open mapper"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_DIALOG_TITLE: "Map legacy layer into Geospatial layer"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_DIALOG_DESCRIPTION: "Target module: {module}. Selected Geospatial layer: {target}. Choose an existing source layer, review field mappings, and then transfer attributes and geometry into the Geospatial layer."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SOURCE_LAYER: "Source layer"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TARGET_FIELD: "Geospatial field"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SOURCE_FIELD: "Source field"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_DEFAULT_VALUE: "Default value"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NONE_OPTION: "Do not map"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NO_DEFAULT: "No default"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_USE_DEFAULT: "Use default"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_OPTIONAL_DEFAULT: "Optional default value"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_RUN_BUTTON: "Transfer data"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TARGET_REQUIRED: "Select the Geospatial main layer for this module first."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_SOURCE_REQUIRED: "Select the existing source layer you want to migrate from."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_NO_TARGET_FIELDS: "The selected Geospatial layer has no mappable fields."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_CONFIRM_TITLE: "Transfer data into Geospatial layer?"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_CONFIRM_BODY: "Source layer: {source}\nTarget layer: {target}\nFeatures to process: {count}\n\nThe mapper will copy geometry and mapped values into the Geospatial layer. Existing target features with the same external id will be updated when possible."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_EDIT_START_FAILED: "Could not start editing the Geospatial target layer."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_ADD_FEATURE_FAILED: "Could not add a migrated feature to the Geospatial target layer."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_GEOMETRY_TRANSFORM_FAILED: "The coordinates of {count} features could not be transformed to the target layer's coordinate system. These features were not inserted or updated."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_VALUES_LEFT_EMPTY: "Values that did not fit the target field type: {count}. New features got an empty field; updated features kept their previous value:"
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_VALUES_LEFT_EMPTY_HINT: "Correct these values in the target layer's attribute table."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_COMMIT_FAILED: "Could not commit migrated features to the Geospatial target layer."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_RESULT_SUCCESS: "Migration finished. Inserted: {inserted}, updated: {updated}, unchanged: {skipped}."
        ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_RESULT_WITH_ERRORS: "Migration finished with errors. Inserted: {inserted}, updated: {updated}, unchanged: {skipped}.\n\nErrors:\n{errors}"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_HELPER_TITLE: "Temporary Projects layer helper"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_HELPER_DESCRIPTION: "Temporary development helper. Creates or loads a polygon-based Projects layer either inside the GeoPackage of the selected reference layer or in a new standalone GeoPackage file. The created layer is immediately configured as the active Projects main layer."
        ,TranslationKeys.PROJECTS_TEMP_LAYER_CREATE_BUTTON: "Create/load temp Projects GPKG layer"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_PROMPT_TITLE: "Create/load temporary Projects layer"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_PROMPT_LABEL: "Projects layer name:"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_REFERENCE_REQUIRED: "Select a reference layer for Projects first, or configure the Property main layer. The helper needs an existing layer to determine the CRS for the new Projects layer."
        ,TranslationKeys.PROJECTS_TEMP_LAYER_GPKG_REQUIRED: "The selected option uses the reference layer GeoPackage, but the reference layer is not GeoPackage-backed. Choose a GPKG layer in the Projects layer picker or use standalone GeoPackage creation instead."
        ,TranslationKeys.PROJECTS_TEMP_LAYER_STORAGE_TITLE: "Where should the Projects layer be stored?"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_STORAGE_MESSAGE: "Choose whether to create/load the Projects layer inside the reference layer GeoPackage or as a new standalone GeoPackage file."
        ,TranslationKeys.PROJECTS_TEMP_LAYER_STORAGE_EXISTING: "Use reference layer GeoPackage"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_STORAGE_STANDALONE: "Create standalone GeoPackage file"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_SAVE_DIALOG_TITLE: "Choose standalone Projects GeoPackage location"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_OVERWRITE_TITLE: "Overwrite existing GeoPackage?"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_OVERWRITE_MESSAGE: "The file already exists:\n{path}\n\nOverwrite it and create a new standalone Projects GeoPackage?"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_NAME_REQUIRED: "Please enter a layer name."
        ,TranslationKeys.PROJECTS_TEMP_LAYER_CREATE_FAILED: "Failed to create/load temporary Projects layer '{name}'.\n\nDetails: {error}"
        ,TranslationKeys.PROJECTS_TEMP_LAYER_READY: "Temporary Projects layer '{name}' is ready and has been configured as the Projects main layer."
        ,TranslationKeys.MORE_COUNT_SUFFIX: " … (+{count} more)"
        ,TranslationKeys.LINK_REVIEW_CONNECTIONS_TITLE: "Connections"
        ,TranslationKeys.LINK_REVIEW_ALREADY_LINKED: "Already linked"
        ,TranslationKeys.LINK_REVIEW_NEW_SELECTIONS: "New selections"
        ,TranslationKeys.LINK_REVIEW_RESELECT: "Reselect"
    ,ToolbarTranslationKeys.OPEN_FOLDER: "Open folder"
    ,ToolbarTranslationKeys.OPEN_ITEM_IN_BROWSER: "Open in browser"
    ,ToolbarTranslationKeys.SHOW_CONNECTED_PROPERTIES_ON_MAP: "Show connected properties on map"
    ,ToolbarTranslationKeys.CONNECT_MISSING_PROPERTIES: "No linked properties – connect properties"
    ,ToolbarTranslationKeys.GENERATE_PROJECT_FOLDER: "Generate project folder"
    ,TranslationKeys.START: "Start"
    ,TranslationKeys.CREATED: "Created"
    ,TranslationKeys.UPDATED: "Updated"
    ,TranslationKeys.STATUS_WIDGET_CHANGE_TOOLTIP: "Click to change status"
    ,TranslationKeys.STATUS_WIDGET_NO_OPTIONS: "No statuses are currently available for this module."
    ,TranslationKeys.STATUS_WIDGET_UPDATE_FAILED: "Could not update the status."
    ,TranslationKeys.CONNECTIONS: "Searching for connections"
    ,TranslationKeys.TAGS_PREFERENCES: "Tags preferences"
    ,TranslationKeys.STATUS_PREFERENCES: "Status preferences"
    ,TranslationKeys.TYPE_PREFERENCES: "Type preferences"
    ,TranslationKeys.SELECT_TYPE_DESCRIPTION: "Select types you want to focus on for this module. These will be highlighted in the interface."
    ,TranslationKeys.SELECT_STATUSES_DESCRIPTION: "Select statuses you want to prioritize for this module. These will be highlighted in the interface."
    ,TranslationKeys.SELECT_TAGS_DESCRIPTION: "Select tags you want to focus on for this module. These will be highlighted in the interface."
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_TITLE: "Map backend easement statuses"
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_DESCRIPTION: "Define how backend easement statuses should be written into the configured main easement layer. Layer: {layer}; field: {field}."
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_LAYER_FIELD: "Target layer status field: {field}"
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_BACKEND_HEADER: "Backend status"
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_LAYER_HEADER: "Layer value"
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_NONE_OPTION: "Do not write"
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_NO_MAIN_LAYER: "Set the easement main layer and save it with Confirm; the status mapping reads the saved layer."
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_NO_STATUS_FIELD: "The configured easement main layer does not contain a status field like 'Staatus'."
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_NO_LAYER_VALUES: "No selectable status values were found for layer field '{field}'. Configure a value map or add example values first."
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_NO_BACKEND_STATUSES: "No backend easement statuses could be loaded."
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_SUMMARY: "{count} mapped: {preview}"
    ,TranslationKeys.EASEMENT_STATUS_MAPPING_SUMMARY_EMPTY: "No status mapping defined"
    ,TranslationKeys.PROJECT_BOARD_NOT_STARTED_STATUS_TITLE: "Select not started statuses"
    ,TranslationKeys.PROJECT_BOARD_NOT_STARTED_STATUS_DESCRIPTION: "Select backend statuses that should place this module's items into the Not started column in the project overview board."
    ,DialogLabels.PROJECTS_SOURCE_FOLDER: "Projects source folder"
    ,DialogLabels.PROJECTS_TARGET_FOLDER: "Projects target folder"
    ,DialogLabels.PROJECTS_PHOTO_FOLDER: "Projects photo folder"
    ,DialogLabels.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE: "Prefered folder name structure"
    ,DialogLabels.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE_ENABLED: "Enable prefered folder name structure"
    ,DialogLabels.PROJECTS_PREFERED_FOLDER_NAME_STRUCTURE_RULE: "Prefered folder name structure rule"
    ,DialogLabels.EASEMENT_LAYER_STATUS_MAPPING: "Easement layer status mapping"
    ,DialogLabels.PROJECT_BOARD_NOT_STARTED_STATUSES: "Project board not started statuses"
    ,ToolbarTranslationKeys.MORE_ACTIONS: "More actions"
    ,SettingDialogPlaceholders.UNSET: "Unset"
    ,FolderNamingTranslationKeys.TR_EMPTY: "Empty"
    ,FolderNamingTranslationKeys.TR_PROJECT_NUMBER: "Project Number"
    ,FolderNamingTranslationKeys.TR_PROJECT_NAME: "Project Name"
    ,FolderNamingTranslationKeys.TR_SYMBOL: "Symbol"
    ,FolderNamingTranslationKeys.TR_SYMBOL_TEXT: "Symbol text"
    ,FolderNamingTranslationKeys.TR_PREVIEW_PREFIX: "Preview: "
    ,FolderNamingTranslationKeys.TR_PREVIEW_EMPTY: "(empty)"
    ,FolderNamingTranslationKeys.TR_SYMBOL_REQUIRED: "Symbol text is required."
    ,FolderNamingTranslationKeys.TR_SELECT_AT_LEAST_ONE: "Select at least one slot."
    ,FolderNamingTranslationKeys.TR_INVALID_RULE: "Invalid rule"
    ,TranslationKeys.LAYER_EDIT_INVALID_LAYER: "{module}: invalid layer"
    ,TranslationKeys.LAYER_EDIT_FIELDS_START_FAILED: "{module}: could not start editing the layer to add external fields"
    ,TranslationKeys.LAYER_EDIT_FIELDS_ADD_FAILED: "{module}: could not add external fields to the layer"
    ,TranslationKeys.LAYER_EDIT_FIELDS_COMMIT_FAILED: "{module}: could not save the new layer fields"
    ,TranslationKeys.LAYER_EDIT_ITEM_ID_MISSING: "{module}: the Kavitro id is missing"
    ,TranslationKeys.LAYER_EDIT_FEATURE_NOT_FOUND: "{module}: the selected feature was not found"
    ,TranslationKeys.LAYER_EDIT_START_FAILED: "{module}: could not start editing the layer"
    ,TranslationKeys.LAYER_EDIT_UPDATE_FAILED: "{module}: could not update the selected feature"
    ,TranslationKeys.LAYER_EDIT_ADD_FAILED: "{module}: could not add the feature"
    ,TranslationKeys.LAYER_EDIT_COMMIT_FAILED: "{module}: could not save the layer changes"
    ,TranslationKeys.LAYER_EDIT_VERIFY_FAILED: "{module}: the updated feature could not be verified on the configured main layer"
    ,TranslationKeys.LAYER_EDIT_SAVED_VERIFY_FAILED: "{module}: the saved feature could not be verified on the configured main layer"
    ,TranslationKeys.LAYER_EDIT_DELETE_FAILED: "{module}: could not delete the selected feature"
    ,TranslationKeys.LAYER_EDIT_DELETED_VERIFY_FAILED: "{module}: the deleted feature could not be verified"
    ,TranslationKeys.LAYER_EDIT_ARCHIVE_FAILED: "{module}: could not archive the selected feature"
    ,TranslationKeys.LAYER_EDIT_ARCHIVED_VERIFY_FAILED: "{module}: the archived feature could not be verified"
    ,TranslationKeys.LAYER_EDIT_STATUS_FIELD_NOT_FOUND: "{module}: the status field was not found"
    ,TranslationKeys.LAYER_EDIT_MULTIPART_NOT_ALLOWED: "The layer does not allow multi-part features"
    ,TranslationKeys.LAYER_EDIT_JOIN_PART_FAILED: "Could not join the drawn part to the existing feature"
    ,TranslationKeys.LAYER_EDIT_REMOVE_OLD_FAILED: "Could not remove the older feature"
    ,TranslationKeys.LAYER_FINAL_CUT_INVALID: "Invalid final cut layer"
    ,TranslationKeys.LAYER_FINAL_CUT_NO_GEOMETRY: "Final cut layer has no geometry"
    ,TranslationKeys.LAYER_FINAL_CUT_GEOMETRY_EMPTY: "Final cut geometry is empty"
    ,TranslationKeys.LAYER_FINAL_CUT_NO_FEATURES: "Final cut layer has no features"
    ,TranslationKeys.PROJECT_PREVIEW_LAYER_INVALID: "Invalid project preview layer"
    ,TranslationKeys.PROJECT_PREVIEW_NO_GEOMETRY: "Project preview layer has no geometry"
    ,TranslationKeys.PROJECT_PREVIEW_GEOMETRY_EMPTY: "Project preview geometry is empty"
    ,TranslationKeys.EASEMENT_PDF_TEMPLATE_NOT_FOUND: "Template not found:"
    ,TranslationKeys.EASEMENT_PDF_TEMPLATE_LOAD_FAILED: "Could not load easement PDF template"
    ,TranslationKeys.EASEMENT_PDF_MAP_ITEM_MISSING: "Template map item was not found"
    ,TranslationKeys.EASEMENT_PDF_EXPORT_FAILED: "PDF export failed with code"
    ,TranslationKeys.WORKS_LAYER_SCHEMA_MISMATCH: "Configured Works layer does not match the required schema."
    ,TranslationKeys.WORKS_LAYER_SCHEMA_MISMATCH_DETAIL: "Configured Works layer does not match the required Geospatial schema:"
    ,TranslationKeys.WORKS_LAYER_SCHEMA_RESELECT: "Please reselect or recreate the Works layer with the updated schema."
    ,TranslationKeys.WORKS_LAYER_TASK_ID_FIELD_MISSING: "Task id field missing"
    ,TranslationKeys.WORKS_GEOMETRY_UPDATE_FAILED: "Could not update work geometry"
    ,TranslationKeys.LAYER_TEMP_NAME_EMPTY: "Layer name is empty"
    ,TranslationKeys.LAYER_TEMP_REFERENCE_INVALID: "Reference layer is invalid"
    ,TranslationKeys.LAYER_GPKG_PATH_EMPTY: "GeoPackage path is empty"
    ,TranslationKeys.LAYER_GPKG_LOAD_FAILED: "Could not load the existing layer from the GeoPackage"
    ,TranslationKeys.LAYER_GPKG_CREATE_FAILED: "Could not create the layer inside the GeoPackage"
    ,TranslationKeys.LAYER_GPKG_NOT_LOADED: "Layer was created but could not be loaded into the project"
    ,TranslationKeys.LAYER_NOT_IN_EDIT_MODE: "Target layer is not in edit mode."
    ,TranslationKeys.LAYER_ADD_FEATURE_FAILED: "The feature could not be added to the layer."
    ,TranslationKeys.LAYER_COMMIT_AFTER_DRAW_FAILED: "Could not save the layer changes after drawing"
    ,TranslationKeys.LOCATION_IMPORT_LAYER_REMOVED: "The import layer was removed"
    ,TranslationKeys.LOCATION_IMPORT_LAYER_CHANGED: "The import layer changed during loading"
    ,TranslationKeys.SETTINGS_MAIN_LAYER_VALUE: "Main layer: {name}"
    ,TranslationKeys.SETTINGS_ARCHIVE_LAYER_VALUE: "Archive layer: {name}"
    ,TranslationKeys.SETTINGS_DETAILS_IN_LOG: "the details are in the plugin log"
    ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_OPEN_FAILED: "The mapper could not be opened; the details are in the plugin log."
    ,TranslationKeys.GEOSPATIAL_LAYER_MAPPER_TRANSFER_FAILED: "The transfer stopped and the changes were rolled back; the details are in the plugin log."
    ,TranslationKeys.SETTINGS_ACTIVE_LAYERS: "Active layers: {layers}"
    ,TranslationKeys.SETTINGS_NO_LAYERS_CONFIGURED: "No layers configured"
    ,TranslationKeys.SETTINGS_LOADED: "Settings loaded"
    ,TranslationKeys.BACKEND_ACTION_PROMPT_TITLE: "Choose backend action"
    ,TranslationKeys.PREVIEW_EASEMENT_AREA: "Easement area preview"
    ,TranslationKeys.PREVIEW_EASEMENT_CUT: "Easement cut preview"
    ,TranslationKeys.PREVIEW_EASEMENT_CUT_MERGE: "Easement cut merge"
    ,TranslationKeys.PREVIEW_EASEMENT_PROPERTIES: "Easement properties preview"
    ,TranslationKeys.PREVIEW_PROJECT_AREA: "Project area preview"
    ,TranslationKeys.PREVIEW_PROJECT_AREA_BASE: "Project area preview base"
    ,TranslationKeys.PREVIEW_PROJECT_AREA_ROUNDED: "Project area preview rounded"
    ,FolderNamingTranslationKeys.TR_SAMPLE_PROJECT_NAME: "My favourite project"
    ,TranslationKeys.PREVIEW_EASEMENT: "Easement preview"
}
