# user_card.py
from qgis.PyQt.QtCore import pyqtSignal, Qt, QEvent
from qgis.PyQt.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QCheckBox, QButtonGroup
)
from ....languages.translation_keys import TranslationKeys
from ....Logs.python_fail_logger import PythonFailLogger
from .SettingsBaseCard import SettingsBaseCard  # assumes BaseCard provides: content_widget(), retheme(), etc.
from ....constants.module_names import Module


class UserSettingsCard(SettingsBaseCard):
    """
    Product-level user card displaying user info, module access,
    """
    preferredModuleChanged = pyqtSignal(object)
    mapOverlayChanged = pyqtSignal(bool)
    mapSearchChanged = pyqtSignal(bool)

    def __init__(self, lang_manager, payload=None):
        super().__init__(lang_manager, lang_manager.translate(TranslationKeys.USER), None)

        cw = self.content_widget()
        cl = QVBoxLayout(cw)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(8)  # Slightly increased spacing for better visual separation

        cl.addWidget(self._build_user_info_section(cw))
        cl.addWidget(self._build_module_access_section(cw))
        cl.addWidget(self._build_map_overlay_section(cw))

        # Internal state
        self._check_by_module = {}
        self._pill_click_targets = {}
        self._update_permissions = {}

    # ---------- UI building ----------
    def _build_user_info_section(self, parent) -> QFrame:
        user_info_card = QFrame(parent)
        user_info_card.setObjectName("SettingsMainInfoCard")

        # Two-column layout for user info
        user_info_main_layout = QHBoxLayout(user_info_card)
        user_info_main_layout.setContentsMargins(6, 6, 6, 6)
        user_info_main_layout.setSpacing(10)  # Space between columns

        placeholder = self.lang_manager.translate(TranslationKeys.LOADING)
        user_info_main_layout.addLayout(self._build_identity_column(user_info_card, placeholder))
        user_info_main_layout.addLayout(self._build_roles_column(user_info_card, placeholder))
        return user_info_card

    def _build_identity_column(self, user_info_card, placeholder: str) -> QVBoxLayout:
        # Left column: Basic user info
        left_column = QVBoxLayout()
        left_column.setSpacing(4)

        # Name prominently displayed
        self.lbl_name = QLabel(self.lang_manager.translate(TranslationKeys.NAME) + ": —", user_info_card)
        self.lbl_name.setObjectName("UserName")
        self.lbl_name.setText(placeholder)
        left_column.addWidget(self.lbl_name)

        # Email below name
        self.lbl_email = QLabel(self.lang_manager.translate(TranslationKeys.EMAIL) + ": —", user_info_card)
        self.lbl_email.setObjectName("UserEmail")
        self.lbl_email.setText(placeholder)
        left_column.addWidget(self.lbl_email)

        left_column.addStretch(1)  # Push content to top
        return left_column

    def _build_roles_column(self, user_info_card, placeholder: str) -> QVBoxLayout:
        # Right column: Roles
        right_column = QVBoxLayout()
        right_column.setSpacing(4)

        # Roles label
        lbl_roles = QLabel(self.lang_manager.translate(TranslationKeys.ROLES), user_info_card)
        lbl_roles.setObjectName("UserRolesLabel")
        lbl_roles.setText(placeholder)
        right_column.addWidget(lbl_roles)

        # Roles value (separate line)
        self.lbl_roles = QLabel("—", user_info_card)
        self.lbl_roles.setObjectName("UserRoles")
        right_column.addWidget(self.lbl_roles)

        right_column.addStretch(1)  # Push content to top
        return right_column

    def _build_module_access_section(self, parent) -> QFrame:
        """Module access (pills with checkboxes); the pills are added by build_and_set_access_controls."""
        module_access_frame = QFrame(parent)
        module_access_frame.setObjectName("SetupCard")

        module_access_layout = QVBoxLayout(module_access_frame)
        module_access_layout.setContentsMargins(6, 6, 6, 6)
        module_access_layout.setSpacing(6)

        # --- Title row ---
        title_frame = QFrame(module_access_frame)
        title_layout = QHBoxLayout(title_frame)
        title_layout.setContentsMargins(1, 1, 1, 1)

        pills_title = QLabel(
            self.lang_manager.translate(TranslationKeys.MODULE_ACCESS),
            title_frame,
        )
        pills_title.setObjectName("SetupCardTitle")
        title_layout.addWidget(pills_title)
        title_layout.addStretch()

        module_access_layout.addWidget(title_frame)

        # --- Access pills container ---
        self.access_container = QFrame(module_access_frame)
        self.access_container.setObjectName("AccessPills")

        self.access_layout = QHBoxLayout(self.access_container)
        self.access_layout.setContentsMargins(0, 0, 0, 0)
        self.access_layout.setSpacing(8)  # Better visual separation between pills

        module_access_layout.addWidget(self.access_container)

        # QButtonGroup for preferred module
        self._preferred_group = QButtonGroup(self)
        self._preferred_group.setExclusive(True)
        return module_access_frame

    def _build_map_overlay_section(self, parent) -> QFrame:
        self.map_overlay_frame = QFrame(parent)
        self.map_overlay_frame.setObjectName("SetupCard")
        map_overlay_layout = QVBoxLayout(self.map_overlay_frame)
        map_overlay_layout.setContentsMargins(6, 6, 6, 6)
        map_overlay_layout.setSpacing(6)

        map_overlay_title = QLabel(
            self.lang_manager.translate(TranslationKeys.SETTINGS_MAP_OVERLAY_TITLE),
            self.map_overlay_frame,
        )
        map_overlay_title.setObjectName("SetupCardTitle")
        map_overlay_layout.addWidget(map_overlay_title)

        map_overlay_description = QLabel(
            self.lang_manager.translate(TranslationKeys.SETTINGS_MAP_OVERLAY_DESCRIPTION),
            self.map_overlay_frame,
        )
        map_overlay_description.setObjectName("SetupCardDescription")
        map_overlay_description.setWordWrap(True)
        map_overlay_layout.addWidget(map_overlay_description)

        self.map_overlay_checkbox = QCheckBox(
            self.lang_manager.translate(TranslationKeys.SETTINGS_MAP_OVERLAY_GLASS_BAR),
            self.map_overlay_frame,
        )
        self.map_overlay_checkbox.toggled.connect(self.mapOverlayChanged.emit)
        map_overlay_layout.addWidget(self.map_overlay_checkbox)

        self.map_search_checkbox = QCheckBox(
            self.lang_manager.translate(TranslationKeys.SETTINGS_MAP_OVERLAY_SEARCH_BAR),
            self.map_overlay_frame,
        )
        self.map_search_checkbox.toggled.connect(self.mapSearchChanged.emit)
        map_overlay_layout.addWidget(self.map_search_checkbox)
        return self.map_overlay_frame

    # ---------- Public API (SettingsUI uses these) ----------

    def build_and_set_access_controls(self, access_map: dict):
        self._clear_access_controls()
        for module_name, has_access in self._access_module_items(access_map):
            self.access_layout.addWidget(self._build_access_pill(module_name, has_access))
        self.access_layout.addStretch(1)

    def _clear_access_controls(self) -> None:
        # Clear previous pills and checks
        self._clear_layout(self.access_layout)
        for btn in list(self._preferred_group.buttons()):
            self._preferred_group.removeButton(btn)
        self._check_by_module.clear()
        self._reset_click_targets()

    @staticmethod
    def _access_module_items(access_map: dict) -> list[tuple[str, bool]]:
        """Home first, then each named module once, in the access map's order."""
        module_items = [(Module.HOME.value, True)]
        seen_modules = {Module.HOME.value}
        for module_name, has_access in (access_map or {}).items():
            module_key = str(module_name or "").strip().lower()
            if not module_key or module_key in seen_modules:
                continue
            seen_modules.add(module_key)
            module_items.append((module_key, bool(has_access)))
        return module_items

    def _build_access_pill(self, module_name: str, has_access: bool) -> QFrame:
        """One pill: the preferred-module checkbox and the module name, struck out without access."""
        pill = QFrame(self.access_container)
        pill.setObjectName("AccessPill")
        pill.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # allows focus ring via :focus-within
        hl = QHBoxLayout(pill)
        hl.setContentsMargins(2, 2, 2, 2)  # Consistent padding with roles pills
        hl.setSpacing(6)

        chk = QCheckBox(pill)
        # Keep old objectName so existing QSS (written for radios) continues to apply
        chk.setObjectName("PreferredModulecb")
        chk.setEnabled(bool(has_access))
        chk.setProperty("moduleName", module_name)
        chk.toggled.connect(lambda checked, btn=chk: self._on_pref_toggled(btn, checked))
        self._preferred_group.addButton(chk)

        label_text = self.lang_manager.translate_module_name(module_name)

        txt = QLabel(label_text, pill)

        # QSS properties for coloring
        pill.setProperty("active", bool(has_access))
        pill.setProperty("inactive", not has_access)
        pill.style().unpolish(pill)
        pill.style().polish(pill)

        # Strike text if no access
        f = txt.font()
        f.setStrikeOut(not has_access)
        txt.setFont(f)

        hl.addWidget(chk, 0)
        hl.addWidget(txt, 0)
        hl.addStretch(1)

        # Make pill and its label clickable to select
        if has_access:
            self._register_click_target(pill, chk)
            self._register_click_target(txt, chk)

        self._check_by_module[module_name] = chk
        return pill

    def set_preferred(self, module_name):
        # Programmatic single-selection with checkboxes
        preferred_key = str(module_name or "").strip().lower()
        for m, cb in self._check_by_module.items():

            cb.blockSignals(True)
            cb.setChecked(m == preferred_key)
            cb.blockSignals(False)

    def set_map_overlay_enabled(self, enabled: bool) -> None:
        self.map_overlay_checkbox.blockSignals(True)
        self.map_overlay_checkbox.setChecked(bool(enabled))
        self.map_overlay_checkbox.blockSignals(False)

    def set_map_search_enabled(self, enabled: bool) -> None:
        self.map_search_checkbox.blockSignals(True)
        self.map_search_checkbox.setChecked(bool(enabled))
        self.map_search_checkbox.blockSignals(False)

    def revert(self, preferred_module_name):
        """Reset UI selection to original preferred module."""
        self.set_preferred(preferred_module_name)

    def revert_map_overlay(self, enabled: bool) -> None:
        self.set_map_overlay_enabled(bool(enabled))

    def revert_map_search(self, enabled: bool) -> None:
        self.set_map_search_enabled(bool(enabled))

    def retheme(self):
        super().retheme()
        # Repolish dynamic widgets so [active]/[inactive] QSS is reapplied
        self._repolish_pills(self.access_layout)

    # ---------- Callbacks ----------
    def _on_pref_toggled(self, btn, checked):
        # Single-selection behavior with ability to select none
        if checked:
            module_name = btn.property("moduleName")
            for _module, cb in self._check_by_module.items():
                if cb is btn:
                    continue
                if cb.isChecked():
                    cb.blockSignals(True)
                    cb.setChecked(False)
                    cb.blockSignals(False)
            self.preferredModuleChanged.emit(module_name)
            return
        # Unchecked: if no other is checked, emit None to prefer welcome page
        any_other = any(cb.isChecked() for cb in self._check_by_module.values() if cb is not btn)
        if not any_other:
            self.preferredModuleChanged.emit(None)

    # Clickable pill helpers -----------------------------------------
    def _register_click_target(self, widget, checkbox):
        try:
            widget.installEventFilter(self)
        except RuntimeError as exc:  # the widget was already deleted
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_user_card_register_click_target_failed",
            )
        self._pill_click_targets[widget] = checkbox

    def _reset_click_targets(self):
        for w in list(self._pill_click_targets.keys()):
            w.removeEventFilter(self)
        self._pill_click_targets.clear()

    def eventFilter(self, obj, event):
        if obj in self._pill_click_targets and event.type() == QEvent.Type.MouseButtonRelease:
            cb = self._pill_click_targets.get(obj)
            if cb and cb.isEnabled():
                self._toggle_checkbox_from_target(cb)
            return True
        return super().eventFilter(obj, event)

    # ---------- Helpers ----------
    @staticmethod
    def _clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)

    @staticmethod
    def _repolish_pills(layout):
        for i in range(layout.count()):
            item = layout.itemAt(i)
            w = item.widget()
            if isinstance(w, QFrame) and w.objectName() == "AccessPill":
                w.style().unpolish(w)
                w.style().polish(w)
                w.update()

    def _toggle_checkbox_from_target(self, checkbox):
        if not checkbox:
            return
        if checkbox.isChecked():
            self._preferred_group.setExclusive(False)
            checkbox.setChecked(False)
            self._preferred_group.setExclusive(True)
        else:
            checkbox.click()
