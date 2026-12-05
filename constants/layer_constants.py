# Layer-related constants for the Wild Code plugin

# Coordinate Reference Systems
DEFAULT_CRS = "EPSG:3301"  # Estonian coordinate system

# Property layer identification
PROPERTY_TAG = "property_layer"
IMPORT_PROPERTY_TAG = "to_be_imported_property_layer"
# Off-thread import trial: the import layer is drawn only at 1:150 000 or closer. Drawing all of
# Estonia (779 571 parcels, most under one pixel) took 18 s per map refresh, a 10 km view 0.6 s.
IMPORT_LAYER_MIN_SCALE = 150000
# Custom property of an import layer loaded with a county filter: the counties it holds. Missing
# when the whole file was loaded; the archive plan warns when only some counties are there.
IMPORT_COUNTIES_PROPERTY = "kavitro_import_counties"

# Layer group names
NEW_PROPERTIES_GROUP = "NEW_PROPERTIES"
MAILABL_MAIN_GROUP = "MAILABL_MAIN"

# Geospatial publishes the project layer with the Kavitro project id in this field; it never has ext_project_id
GEOSPATIAL_PROJECT_ID_FIELD = "kavitro_id"
GEOSPATIAL_PROJECT_LAYER_NAME = "Kavitro projektid"  # the layer the plugin looks for in Geospatial mode

# Layer naming patterns
MEMORY_LAYER_SUFFIX = "_memory"
SHP_LAYER_SUFFIX = "_shp"


