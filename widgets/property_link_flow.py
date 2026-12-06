"""Linking properties to a record by selecting them on the map: the parts every caller shares.

Three places do this: the record card's map button, the project preview and the easement preview.
Each kept its own copy of selecting on the map, reading the cadastral numbers, labelling the
properties for the review dialog and wording the result; a fix in one did not reach the others
(the project preview even labelled with a different dash). What happens after the review differs
and stays with the caller: the card and the project save the links, the easement fills its editor.
"""
from __future__ import annotations

from typing import Callable, Iterable, Optional

from ..constants.cadastral_fields import Katastriyksus
from ..languages.translation_keys import TranslationKeys
from ..ui.messages_helper import ModernMessageDialog
from ..utils.MapTools.MapHelpers import MapHelpers

_ADDRESS_FIELDS = (Katastriyksus.l_aadress, Katastriyksus.ay_nimi, Katastriyksus.ov_nimi, Katastriyksus.mk_nimi)
PREVIEW_COUNT = 5


def cadastral_number(feature) -> str:
    try:
        value = feature[Katastriyksus.tunnus]
    except KeyError:  # the layer has no such field
        return ""
    return str(value or "").strip() if value else ""


def cadastral_numbers(features: Iterable) -> list[str]:
    """The cadastral numbers of the selected features, in order, without the ones that have none."""
    return [number for number in (cadastral_number(feature) for feature in features or []) if number]


def property_label(number: str, feature=None) -> str:
    """'<address or place> — <number>' from the first filled address field, else the number."""
    if feature is not None:
        for field_name in _ADDRESS_FIELDS:
            try:
                value = feature[field_name]
            except KeyError:
                continue
            if value:
                return f"{value} — {number}"
    return str(number or "").strip()


def labels_for_features(numbers: Iterable[str], features: Iterable) -> dict[str, str]:
    """Labels of the selected numbers, with the address where the feature has one."""
    labels: dict[str, str] = {}
    for feature in features or []:
        number = cadastral_number(feature)
        if number:
            labels[number] = property_label(number, feature)
    for number in numbers or []:
        labels.setdefault(number, property_label(number))
    return labels


def labels_from_layer(numbers: Iterable[str], layer) -> dict[str, str]:
    """Labels of already linked numbers, read from the property layer when there is one."""
    numbers = [str(number) for number in numbers or [] if number]
    if not numbers:
        return {}
    features = []
    if layer is not None:
        features = [feature for feature in MapHelpers.find_features_by_fields_and_values(
            layer, Katastriyksus.tunnus, list(numbers)) or [] if cadastral_number(feature) in set(numbers)]
    return labels_for_features(numbers, features)


def preview(numbers: list[str], lang) -> str:
    """The first few numbers and '+N more'."""
    text = ", ".join(numbers[:PREVIEW_COUNT])
    if len(numbers) > PREVIEW_COUNT:
        text += lang.translate(TranslationKeys.MORE_COUNT_SUFFIX).format(count=len(numbers) - PREVIEW_COUNT)
    return text


def missing_note(missing: list[str], lang) -> str:
    return lang.translate(TranslationKeys.LINK_PROPERTIES_MISSING_NOTE).format(missing=preview(missing, lang))


def link_success_text(
    lang,
    *,
    item_id,
    refreshed: list[str],
    linked_before: Iterable[str],
    selected: Iterable[str],
    removed: int = 0,
    missing: Optional[list[str]] = None,
) -> str:
    """The result of saving links: how many are linked now, how many were new, removed or unknown."""
    linked_before = set(linked_before or [])
    added = len([number for number in refreshed if number not in linked_before])
    already = len([number for number in set(selected or []) if number in linked_before])
    extra = "\n\n" + lang.translate(TranslationKeys.LINK_PROPERTIES_ADDED_NOTE).format(added=added, already=already)
    if removed:
        extra += "\n\n" + lang.translate(TranslationKeys.LINK_REMOVED_NOTE).format(removed=removed)
    if missing:
        extra += "\n\n" + missing_note(missing, lang)
    return lang.translate(TranslationKeys.LINK_PROPERTIES_SUCCESS).format(
        pid=item_id, count=len(refreshed), preview=preview(list(refreshed), lang), extra=extra)


def start_property_selection(
    orchestrator,
    layer,
    lang,
    *,
    on_numbers: Callable[[list[str], list], None],
    keep_existing: bool,
    before_start: Optional[Callable[[], None]] = None,
    on_abandoned: Optional[Callable[[], None]] = None,
    on_done: Optional[Callable[[], None]] = None,
    on_empty: Optional[Callable[[], None]] = None,
    on_not_started: Optional[Callable[[], None]] = None,
) -> bool:
    """Start a rectangle selection on the property layer; on_numbers(numbers, features) gets the result.

    on_done runs first when a selection is made (bring the window back), on_empty after the
    warning that nothing with a cadastral number was selected, on_not_started before the warning
    that the selection could not start.
    """
    def _on_selected(_layer, features: Iterable) -> None:
        if on_done is not None:
            on_done()
        selected = list(features or [])
        numbers = cadastral_numbers(selected)
        if not numbers:
            ModernMessageDialog.show_warning(
                lang.translate(TranslationKeys.ERROR), lang.translate(TranslationKeys.MAP_SELECTION_NONE))
            if on_empty is not None:
                on_empty()
            return
        on_numbers(numbers, selected)

    started = orchestrator.start_selection_for_layer(
        layer,
        on_selected=_on_selected,
        selection_tool="rectangle",
        restore_pan=True,
        min_selected=1,
        max_selected=None,
        clear_filter=False,
        keep_existing_selection=keep_existing,
        before_start=before_start,
        on_abandoned=on_abandoned,
    )
    if not started:
        if on_not_started is not None:
            on_not_started()
        ModernMessageDialog.show_warning(
            lang.translate(TranslationKeys.ERROR), lang.translate(TranslationKeys.MAP_SELECTION_START_FAILED))
    return bool(started)
