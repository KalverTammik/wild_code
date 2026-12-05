#!/usr/bin/env python3
"""
Layer Creation Engine for Mailabl QGIS Plugin

This engine provides comprehensive layer management services including:
- Memory layer creation and management
- GeoPackage persistence
- Layer group organization
- Virtual layer copying for properties

"""

import os
import threading
from dataclasses import dataclass
from typing import Callable, Optional
from qgis.core import (
    QgsApplication,
    QgsFeatureRequest,
    QgsMapLayer,
    QgsProject,
    QgsVectorLayer,
    QgsLayerTreeGroup,
    QgsCoordinateReferenceSystem,
    QgsFields,
    Qgis,
)
from qgis.PyQt.QtXml import QDomDocument

# Local imports
from ..constants.file_paths import QmlPaths

from ..constants.layer_constants import DEFAULT_CRS, IMPORT_LAYER_MIN_SCALE
from ..Logs.python_fail_logger import PythonFailLogger
from ..constants.module_names import Module



class ShapefileImportCancelled(Exception):
    """Raised by an import's on_progress callback to stop the import; no layer is left behind."""


@dataclass(frozen=True)
class ShapefileImportProgress:
    """One progress report of import_shapefile_to_memory_layer.

    stage is COPYING while features are read, FINALIZING before the extent, index and
    style are built, and COMPLETE once the layer is ready. The caller decides how to show it.
    """

    COPYING = "copying"
    FINALIZING = "finalizing"
    COMPLETE = "complete"

    stage: str
    done: int
    total: int
    copied: int


# Features per addFeatures call when an import copies a Shapefile into a memory layer.
COPY_BATCH_SIZE = 5000


class ShapefileCopyState:
    """Progress and cancel request shared between copy_shapefile_off_thread and the GUI thread.

    The worker writes the counters and the GUI thread only reads them, so plain ints are enough.
    total is the number of features in the file; done is how far the read has got in it (with a
    filter, the file position, so the bar moves also over rows the filter skips); copied is how
    many features the new layer holds.
    """

    def __init__(self) -> None:
        self.stage = ShapefileImportProgress.COPYING
        self.total = 0
        self.done = 0
        self.copied = 0
        self.cancel_requested = threading.Event()

    def report(self) -> ShapefileImportProgress:
        return ShapefileImportProgress(self.stage, self.done, self.total, self.copied)


# Global layer engine instance
_layer_engine_instance = None

class MailablGroupFolders:
    """Standard group folder names for Mailabl plugin."""

    MAILABL_MAIN = "Mailabl settings"
    NEW_PROPERTIES = "Uued kinnistud"
    SANDBOXING = "Ajutised kihid"
    ARCHIVE = "Arhiiv"
    IMPORT = "Imporditavad kinnistud"  # Updated to Estonian name
    EXPORT = "Eksport"
    SYNC = "Sünkroonimine"

    # The groups inside MAILABL_MAIN, in the order they are created.
    SUBGROUPS = (NEW_PROPERTIES, SANDBOXING, IMPORT, SYNC, ARCHIVE)




class LayerCreationEngine:
    """
    Main engine for layer creation and management operations.

    Provides services for:
    - Creating memory layers from templates
    - Managing layer groups
    - Persisting layers to GeoPackage
    - Creating import layers shaped like a template
    - Importing Shapefile data to memory layers with batch processing
    """

    def __init__(self):
        self.project = QgsProject.instance()
        self.layer_tree_root = self.project.layerTreeRoot()

    def get_or_create_group(self, group_name: str) -> QgsLayerTreeGroup:
        """Get existing group or create new one."""
        # Try to find existing group
        existing_group = self.layer_tree_root.findGroup(group_name)
        if existing_group:
            return existing_group

        # Create new group
        new_group = self.layer_tree_root.addGroup(group_name)

        # If this is the MailablMain group, initialize its structure
        if group_name == MailablGroupFolders.MAILABL_MAIN:
            self.initialize_mailabl_main_structure()

        return new_group

    def group_for(self, group_name: str) -> QgsLayerTreeGroup:
        """The group a layer of this name goes to: a Mailabl subgroup inside the main group, any other at the top.

        The one place that decides it, so no layer lands in a loose top-level group beside a missing main group.
        """
        if group_name not in MailablGroupFolders.SUBGROUPS:
            return self.get_or_create_group(group_name)
        self.ensure_mailabl_structure_exists()
        main_group = self.layer_tree_root.findGroup(MailablGroupFolders.MAILABL_MAIN)
        return self.get_or_create_subgroup(main_group, group_name)

    def remove_layers(self, matches: Callable[[QgsMapLayer], bool]) -> list[str]:
        """The one way a layer leaves the project: remove every layer `matches` accepts, return their names.

        A layer that was deleted while it was looked at is skipped and logged, not raised.
        """
        removed: list[str] = []
        for layer in list(self.project.mapLayers().values()):
            try:
                if not matches(layer):
                    continue
                name = layer.name()
                self.project.removeMapLayer(layer.id())
                removed.append(name)
            except RuntimeError as exc:  # the layer was already deleted
                PythonFailLogger.log_exception(exc, module=Module.PROPERTY.value, event="layer_remove_skipped")
        return removed

    def get_or_create_subgroup(self, parent_group: QgsLayerTreeGroup, subgroup_name: str) -> QgsLayerTreeGroup:
        """Get existing subgroup or create new one within a parent group."""
        # Try to find existing subgroup
        existing_subgroup = parent_group.findGroup(subgroup_name)
        if existing_subgroup:
            return existing_subgroup

        # Create new subgroup
        new_subgroup = parent_group.addGroup(subgroup_name)
        return new_subgroup

    def initialize_mailabl_main_structure(self) -> bool:
        """Initialize the complete MailablMain group structure with all required subgroups."""
        # Get or create main group
        main_group = self.get_or_create_group(MailablGroupFolders.MAILABL_MAIN)

        # Define all required subgroups
        subgroups = MailablGroupFolders.SUBGROUPS

        # Create all subgroups
        for subgroup_name in subgroups:
            self.get_or_create_subgroup(main_group, subgroup_name)

        return True

    def ensure_mailabl_structure_exists(self) -> bool:
        """Ensure the complete Mailabl structure exists, creating it if necessary."""
        main_group = self.layer_tree_root.findGroup(MailablGroupFolders.MAILABL_MAIN)
        if not main_group:
            return self.initialize_mailabl_main_structure()

        # Check if all required subgroups exist
        required_subgroups = MailablGroupFolders.SUBGROUPS

        missing_subgroups = []
        for subgroup_name in required_subgroups:
            if not main_group.findGroup(subgroup_name):
                missing_subgroups.append(subgroup_name)

        # Create any missing subgroups
        for subgroup_name in missing_subgroups:
            self.get_or_create_subgroup(main_group, subgroup_name)

        return True

    def create_memory_layer_from_template(
        self,
        layer_name: str,
        template_layer: Optional[QgsVectorLayer] = None,
        fields: Optional[QgsFields] = None,
        crs: Optional[QgsCoordinateReferenceSystem] = None,
        geometry_type: str = "Point"
    ) -> Optional[QgsVectorLayer]:
        """Create a memory layer from template or specifications."""
        # Remove existing layer with same name if it exists
        self.remove_layers(lambda layer: layer.name() == layer_name and layer.providerType() == "memory")

        # Create URI for memory layer
        if template_layer:
            new_layer = self.empty_memory_copy(template_layer, layer_name)
        else:
            # Create from specifications
            uri = f"{geometry_type}?crs={crs.authid() if crs else DEFAULT_CRS}"
            new_layer = QgsVectorLayer(uri, layer_name, 'memory')

            if fields:
                new_layer.dataProvider().addAttributes(fields)
                new_layer.updateFields()

        if not new_layer.isValid():
            return None

        # Add to project
        self.project.addMapLayer(new_layer, False)  # Don't add to legend yet
        return new_layer

    @classmethod
    def empty_memory_copy(cls, template_layer: QgsVectorLayer, layer_name: str) -> QgsVectorLayer:
        """A memory layer with the template's geometry type, CRS and fields, outside the project.

        Touches no project, so it also runs on a worker thread.
        """
        geometry_type = cls._get_geometry_type_string(template_layer.geometryType())
        new_layer = QgsVectorLayer(f"{geometry_type}?crs={template_layer.crs().authid()}", layer_name, "memory")
        if template_layer.fields():
            new_layer.dataProvider().addAttributes(template_layer.fields())
            new_layer.updateFields()
        if template_layer.crs():
            new_layer.setCrs(template_layer.crs())
        return new_layer

    @staticmethod
    def _get_geometry_type_string(geometry_type: Qgis.GeometryType) -> str:
        """Convert QGIS geometry type to string for memory layer URI."""
        type_map = {
            Qgis.GeometryType.Point: "Point",
            Qgis.GeometryType.Line: "LineString",
            Qgis.GeometryType.Polygon: "Polygon",
            Qgis.GeometryType.Null: "Point",  # Default fallback
        }
        return type_map.get(geometry_type, "Point")

    def create_import_layer(
        self,
        new_layer_name: str,
        group_name: str,
        template_layer: Optional[QgsVectorLayer] = None
    ) -> Optional[QgsVectorLayer]:
        """Create an empty memory layer shaped like `template_layer`, in its group and with the import style."""
        group = self.group_for(group_name)

        # Create memory layer
        memory_layer = self.create_memory_layer_from_template(
            new_layer_name, template_layer
        )
        if not memory_layer:
            return None

        # Add to group
        group.addLayer(memory_layer)

        # Apply default QML style for property layers
        self.apply_qml_style(memory_layer, QmlPaths.MAAMET_IMPORT)

        return memory_layer

    def apply_qml_style(self, layer: QgsVectorLayer, style_name) -> bool:
        """Apply QML style to a layer using the plugin's standard approach."""
        # Get the QML style file path
        qml_path = style_name

        if not os.path.exists(qml_path):
            return False

        # Ensure layer is not in editing mode
        if layer.isEditable():
            layer.commitChanges()

        # Apply the QML style
        result = layer.loadNamedStyle(qml_path)

        if not result:
            # If loadNamedStyle failed, try importNamedStyle with QDomDocument
            try:
                with open(qml_path, 'r', encoding='utf-8') as f:
                    qml_content = f.read()
                doc = QDomDocument()
                if doc.setContent(qml_content):
                    result = layer.importNamedStyle(doc)
                else:
                    result = False
            except (IOError, OSError):
                result = False

        if result:
            # Refresh the layer and map canvas
            layer.triggerRepaint()

            # Inline import used because iface is only available when QGIS GUI is running
            from qgis.utils import iface
            if iface and iface.mapCanvas():
                iface.mapCanvas().refresh()

            return True
        else:
            return False

    def import_shapefile_to_memory_layer(
        self,
        shp_layer: QgsVectorLayer,
        layer_name: str,
        group_name: str,
        on_progress: Optional[Callable[[ShapefileImportProgress], None]] = None,
        batch_size: Optional[int] = None,
        progress_update_interval: Optional[int] = None,
    ) -> Optional[QgsVectorLayer]:
        """
        Import Shapefile data to a new memory layer with optimized batch processing.

        Args:
            shp_layer: Source Shapefile layer
            layer_name: Name for the new memory layer
            group_name: Target group name
            on_progress: Optional callback for progress reports. It is not called when the
                source has no features. An exception from it fails the import (returns None);
                ShapefileImportCancelled is the way to cancel. A failed or cancelled import
                removes the half-copied layer from the project.

        Returns:
            Optional[QgsVectorLayer]: Created memory layer or None if failed
        """
        memory_layer_name = f"{layer_name}_memory"

        memory_layer = self.create_import_layer(memory_layer_name, group_name, shp_layer)
        if memory_layer is None:
            return None

        # Validate it's a memory layer
        if memory_layer.providerType() != "memory":
            return None

        # Get total feature count
        total_features = shp_layer.featureCount()

        if total_features == 0:
            # No features to import, just finalize
            memory_layer.updateExtents()
            return memory_layer

        def report(stage: str, done: int, copied: int) -> None:
            if on_progress is not None:
                on_progress(ShapefileImportProgress(stage, done, total_features, copied))

        # Get data provider for batch operations
        provider = memory_layer.dataProvider()
        if not provider:
            PythonFailLogger.log("layer_import_no_provider", module=Module.PROPERTY.value)
            self._discard_partial_layer(memory_layer)
            return None

        # Disable undo stack for bulk operations (still useful for memory management)
        original_undo_stack = memory_layer.undoStack()
        if original_undo_stack:
            memory_layer.setUndoStack(None)

        # For memory layers, we don't need edit mode since we use provider.addFeatures() directly

        # Batch processing setup - configurable for different environments
        batch_size = batch_size if batch_size and batch_size > 0 else COPY_BATCH_SIZE
        features_added = 0
        progress_update_interval = progress_update_interval if progress_update_interval and progress_update_interval > 0 else 2000

        # Disable signals during bulk operations for maximum performance
        memory_layer.blockSignals(True)
        imported = False
        try:
            features_batch = []

            for i, feature in enumerate(shp_layer.getFeatures()):
                features_batch.append(feature)

                # Process batch when it reaches the limit
                if len(features_batch) >= batch_size:
                    if not provider.addFeatures(features_batch):
                        PythonFailLogger.log(
                            "layer_import_batch_failed",
                            module=Module.PROPERTY.value,
                            extra={"size": len(features_batch)},
                        )
                        return None
                    features_added += len(features_batch)
                    features_batch.clear()  # More efficient than reassigning []

                # Update progress very infrequently to minimize overhead
                if i % progress_update_interval == 0 or i == total_features - 1:
                    report(ShapefileImportProgress.COPYING, i + 1, features_added)

            # Flush remaining features
            if features_batch:
                if not provider.addFeatures(features_batch):
                    PythonFailLogger.log(
                        "layer_import_batch_failed",
                        module=Module.PROPERTY.value,
                        extra={"size": len(features_batch), "final": True},
                    )
                    return None
                features_added += len(features_batch)

            report(ShapefileImportProgress.FINALIZING, total_features, features_added)

            memory_layer.updateExtents()

            provider.createSpatialIndex()

            style_path = QmlPaths.MAAMET_IMPORT
            memory_layer.loadNamedStyle(style_path)

            report(ShapefileImportProgress.COMPLETE, total_features, features_added)
            imported = True
            return memory_layer

        except ShapefileImportCancelled:
            PythonFailLogger.log(
                "layer_import_cancelled",
                module=Module.PROPERTY.value,
                extra={"copied": features_added, "total": total_features},
            )
            return None
        except Exception as e:
            PythonFailLogger.log_exception(e, module=Module.PROPERTY.value, event="layer_import_failed")
            return None
        finally:
            # Always restore signals and undo stack
            memory_layer.blockSignals(False)
            if original_undo_stack:
                memory_layer.setUndoStack(original_undo_stack)
            if not imported:
                # A half-copied layer must not pass for the import result.
                self._discard_partial_layer(memory_layer)

    def _discard_partial_layer(self, layer: QgsVectorLayer) -> None:
        try:
            layer_id = layer.id()
        except RuntimeError as exc:  # the layer was already deleted
            PythonFailLogger.log_exception(exc, module=Module.PROPERTY.value, event="layer_import_discard_failed")
            return
        self.remove_layers(lambda candidate: candidate.id() == layer_id)

    def remove_import_layer_named(self, layer_name: str) -> list[str]:
        """Remove the memory layer an import of `layer_name` would replace, before the copy starts.

        As in create_import_layer: holding the old and the new copy of all of Estonia at once
        took the peak memory from 2.3 GB to 4.2 GB.
        """
        memory_name = f"{layer_name}_memory"
        return self.remove_layers(lambda other: other.name() == memory_name and other.providerType() == "memory")

    def adopt_import_layer(self, layer: QgsVectorLayer, group_name: str) -> QgsVectorLayer:
        """Put a finished layer from copy_shapefile_off_thread into the project, styled and in its group.

        The caller has removed the old layer of the same name with remove_import_layer_named first.
        """
        group = self.group_for(group_name)
        self.apply_qml_style(layer, QmlPaths.MAAMET_IMPORT)
        # After the style: loading a QML clears the scale-based visibility.
        layer.setScaleBasedVisibility(True)
        layer.setMinimumScale(IMPORT_LAYER_MIN_SCALE)
        self.project.addMapLayer(layer, False)
        group.addLayer(layer)
        return layer


def copy_shapefile_off_thread(
    source_path: str,
    layer_name: str,
    state: ShapefileCopyState,
    filter_expression: str = "",
) -> Optional[QgsVectorLayer]:
    """Copy a Shapefile into a new memory layer with a spatial index, on a worker thread.

    filter_expression keeps only the matching features. It goes in the request, not in a subset
    string: OGR then filters while reading, and a subset string would first count the whole file
    again (9-16 s for all of Estonia).

    Never touches the project: the GUI thread adds the result with adopt_import_layer. Returns None
    when the source cannot be read, a batch fails or state.cancel_requested is set. The layer it
    returns already belongs to the GUI thread.
    """
    source = QgsVectorLayer(source_path, layer_name, "ogr")
    if not source.isValid():
        PythonFailLogger.log("layer_import_invalid_source", module=Module.PROPERTY.value)
        return None
    layer = LayerCreationEngine.empty_memory_copy(source, f"{layer_name}_memory")
    provider = layer.dataProvider()
    state.total = source.featureCount()
    request = QgsFeatureRequest()
    if filter_expression:
        request.setFilterExpression(filter_expression)

    batch = []
    for feature in source.getFeatures(request):
        batch.append(feature)
        if len(batch) < COPY_BATCH_SIZE:
            continue
        if state.cancel_requested.is_set():
            PythonFailLogger.log("layer_import_cancelled", module=Module.PROPERTY.value,
                                 extra={"copied": state.copied, "total": state.total})
            return None
        if not provider.addFeatures(batch):
            PythonFailLogger.log("layer_import_batch_failed", module=Module.PROPERTY.value, extra={"size": len(batch)})
            return None
        state.copied += len(batch)
        state.done = max(state.copied, batch[-1].id() + 1) if filter_expression else state.copied
        batch.clear()
    if batch:
        if not provider.addFeatures(batch):
            PythonFailLogger.log("layer_import_batch_failed", module=Module.PROPERTY.value,
                                 extra={"size": len(batch), "final": True})
            return None
        state.copied += len(batch)
    state.done = state.total

    state.stage = ShapefileImportProgress.FINALIZING
    layer.updateExtents()
    provider.createSpatialIndex()
    layer.moveToThread(QgsApplication.instance().thread())
    return layer


def get_layer_engine() -> LayerCreationEngine:
    """Get the global singleton instance of LayerCreationEngine."""
    global _layer_engine_instance
    if _layer_engine_instance is None:
        _layer_engine_instance = LayerCreationEngine()
    return _layer_engine_instance
