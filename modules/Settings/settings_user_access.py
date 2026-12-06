"""What the signed-in user may set up: which module cards the Settings view shows and may change.

Read from the user's abilities; no widgets, so the rules can be tested on their own.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...constants.module_names import TASK_SECTION_VALUES
from ...utils.auth.user_utils import UserUtils


@dataclass(frozen=True)
class UserAccess:
    access_map: dict[str, bool]  # module name (capitalised) -> may the user see its settings card
    update_permissions: dict[str, bool]
    can_create_property: bool

    @property
    def allowed_modules(self) -> list[str]:
        return [name for name, allowed in self.access_map.items() if allowed]


def user_access(logic, user_data: dict, registered_modules) -> UserAccess:
    """The user's access from the user payload; registered_modules are the lower case registered module keys."""
    abilities = UserUtils.parse_abilities(user_data.get("abilities", []))
    _, can_create_property = UserUtils.has_property_rights(user_data)
    subjects = UserUtils.abilities_to_subjects(abilities)

    access_map = logic.get_module_access_from_abilities(subjects)
    # The task sections always have a settings card when the module is registered.
    for module_name in sorted(TASK_SECTION_VALUES):
        if module_name.lower() in registered_modules:
            access_map[module_name.capitalize()] = True

    return UserAccess(
        access_map=access_map,
        update_permissions=logic.get_module_update_permissions(subjects),
        can_create_property=bool(can_create_property),
    )
