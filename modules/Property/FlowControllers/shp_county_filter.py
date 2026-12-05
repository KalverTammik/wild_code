"""County filter of the Shapefile import: which counties a file holds, the filter for the chosen
ones, and which counties an import layer was loaded with.

Loading only the counties a user works in is the biggest saving of the import: Harju maakond is
171 401 of the 779 571 Estonian parcels.
"""
from __future__ import annotations

from qgis.core import QgsExpression, QgsVectorLayer

from ....constants.cadastral_fields import Katastriyksus
from ....constants.layer_constants import IMPORT_COUNTIES_PROPERTY


def read_counties(source_path: str) -> list[str]:
    """The county names of a Shapefile, sorted; empty when it has no county field.

    Reads the whole attribute table once (about 6 s for all of Estonia), so it runs on a worker
    thread. Counting the parcels per county as well took 21 s and was left out.
    """
    layer = QgsVectorLayer(source_path, "counties", "ogr")
    if not layer.isValid():
        return []
    index = layer.fields().lookupField(Katastriyksus.mk_nimi)
    if index < 0:
        return []
    names = {str(value).strip() for value in layer.uniqueValues(index) if value is not None}
    return sorted(name for name in names if name)


def county_filter_expression(counties: list[str]) -> str:
    """A feature filter that keeps the parcels of these counties."""
    values = ", ".join(QgsExpression.quotedValue(county) for county in counties)
    return f"{QgsExpression.quotedColumnRef(Katastriyksus.mk_nimi)} IN ({values})"


def mark_import_counties(layer, counties: list[str]) -> None:
    """Record on the import layer that it holds only these counties."""
    layer.setCustomProperty(IMPORT_COUNTIES_PROPERTY, list(counties))


def import_counties(layer) -> tuple[str, ...]:
    """The counties an import layer was limited to; empty when it holds the whole file."""
    if layer is None:
        return ()
    try:
        value = layer.customProperty(IMPORT_COUNTIES_PROPERTY)
    except RuntimeError:  # the layer was deleted
        return ()
    if not value:
        return ()
    if isinstance(value, str):
        value = [value]
    return tuple(str(county) for county in value if str(county).strip())
