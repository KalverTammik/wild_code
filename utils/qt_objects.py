"""Whether a Qt or QGIS object is still there: its C++ part is deleted together with its owner."""
from __future__ import annotations

from qgis.PyQt import sip


def is_deleted(obj) -> bool:
    """True for None and for a wrapper whose C++ object is gone; an object that is no wrapper is not judged."""
    if obj is None:
        return True
    try:
        return bool(sip.isdeleted(obj))
    except TypeError:
        return False


def is_usable(obj) -> bool:
    """True only for a live Qt wrapper: a plain object, None and a deleted wrapper are not usable."""
    return isinstance(obj, sip.simplewrapper) and not sip.isdeleted(obj)


def is_usable_layer(layer) -> bool:
    """A live layer that QGIS can read."""
    return is_usable(layer) and layer.isValid()
