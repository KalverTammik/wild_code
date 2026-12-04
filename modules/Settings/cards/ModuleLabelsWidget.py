from typing import Callable, Optional

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox

from ....ui.theme_manager import ThemeManager
from ....constants.module_icons import IconNames
from ....constants.file_paths import QssPaths
from ....languages.translation_keys import SettingDialogPlaceholders, TranslationKeys
from ....Logs.python_fail_logger import PythonFailLogger
from ....constants.module_names import Module
from ....utils.text_helpers import to_bool

class ModuleLabelsWidget(QFrame):

    labelChanged = pyqtSignal(str, object)


    def __init__(self, module_key: str, module_labels, lang_manager):
        super().__init__()
        self.module_key = module_key
        self.lang_manager = lang_manager
        self._module_labels = module_labels or []
        self._label_widgets = {}
        self._label_defs_by_key = {}
        self._build()


    def _not_defined_jet(self) -> str:
        return self.lang_manager.translate(SettingDialogPlaceholders.UNSET)

    def _checkbox_value(self, label_def: dict) -> bool:
        if not label_def:
            return False
        raw_value = label_def.get("value")
        if callable(raw_value):
            try:
                raw_value = raw_value()
            except Exception as exc:  # value callback supplied by a module's label definition: errors unknown
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.SETTINGS.value,
                    event="settings_checkbox_value_failed",
                )
                raw_value = False
        return to_bool(raw_value)

    def _display_value(self, label_def: dict, raw_value) -> str:
        if not label_def:
            return self._not_defined_jet()

        formatter = label_def.get("display_formatter")
        if callable(formatter):
            try:
                formatted = formatter(raw_value)
            except Exception as exc:  # formatter supplied by a module's label definition: errors unknown
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.SETTINGS.value,
                    event="settings_label_display_formatter_failed",
                )
                formatted = raw_value
        else:
            formatted = raw_value

        if formatted is None or formatted == "":
            return self._not_defined_jet()
        return str(formatted)

    def _build(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 6, 6)
        layout.setSpacing(4)

        for label_def in self._module_labels:
            layout.addLayout(self._build_label_row(label_def))

        root.addLayout(layout)
        self.retheme()

    def _build_label_row(self, label_def: dict) -> QHBoxLayout:
        """Title plus the value widget its tool asks for; the value widget is registered under its key."""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        key = label_def.get("key")
        value_widget = None
        if key:
            self._label_defs_by_key[key] = label_def

        title = QLabel(label_def.get("title_value") +":")
        title.setObjectName("modulelabeltitle")
        title.setProperty("modulelabeltitle", "true")
        title.setMinimumWidth(300)
        row.addWidget(title, 0, Qt.AlignmentFlag.AlignLeft)

        tool = label_def.get("tool")
        if tool == "button":
            value_widget = self._add_button_value(row, key, label_def)
        if tool == "checkBox":
            value_widget = self._add_checkbox_value(row, key, label_def)
        row.addStretch(1)

        if key and value_widget:
            self._label_widgets[key] = value_widget
        return row

    def _add_button_value(self, row: QHBoxLayout, key, label_def: dict) -> Optional[QLabel]:
        """Value label with edit and clear buttons; None when the definition has no click handler."""
        custom_handler: Optional[Callable[[str, str, str], Optional[str]]] = label_def.get("on_click")
        if not callable(custom_handler):
            return None

        button = QPushButton()
        button.setObjectName(f"{key}_button")
        icon = ThemeManager().get_qicon(IconNames.ICON_SETTINGS)
        button.setIcon(icon)
        button.setToolTip(self.lang_manager.translate(TranslationKeys.MODULE_LABEL_EDIT_TOOLTIP).format(
            title=label_def.get("title_value") or ""))

        clear_button = QPushButton()
        clear_button.setObjectName(f"{key}_clear")
        icon = ThemeManager().get_qicon(IconNames.CRITICAL)
        clear_button.setIcon(icon)
        clear_button.setToolTip(self.lang_manager.translate(TranslationKeys.CLEAR_VALUE))
        clear_button.clicked.connect(lambda _, k=key: self._clear_label_value(k))

        value_label = QLabel(self._display_value(label_def, label_def.get("value")))
        value_label.setObjectName("modulelabelvalue")
        value_label.setProperty("modulelabelvalue", "true")
        value_label.setProperty("rawValue", label_def.get("value") or "")
        value_label.setWordWrap(True)

        button.clicked.connect(
            lambda _, k=key, lbl=value_label, fn=custom_handler: self._handle_custom_click(fn, k, lbl)
        )
        value_label.setMinimumWidth(200)
        row.addWidget(value_label, 0, Qt.AlignmentFlag.AlignLeft)
        row.addWidget(button, 0, Qt.AlignmentFlag.AlignRight)
        row.addWidget(clear_button, 0, Qt.AlignmentFlag.AlignRight)
        return value_label

    def _add_checkbox_value(self, row: QHBoxLayout, key, label_def: dict) -> QCheckBox:
        checkbox = QCheckBox()
        checkbox.setObjectName(f"{key}_checkbox")
        checkbox.setChecked(self._checkbox_value(label_def))
        checkbox.stateChanged.connect(
            lambda _, k=key, cb=checkbox: self._on_checkbox_changed(k, cb)
        )
        row.addWidget(checkbox, 0, Qt.AlignmentFlag.AlignRight)
        return checkbox

    def _clear_label_value(self, key: str) -> None:
        widget = self._label_widgets.get(key)
        if not widget:
            return
        if isinstance(widget, QLabel):
            widget.setText(self._not_defined_jet())
            widget.setProperty("modulelabelvalue", "false")
            widget.setProperty("rawValue", "")
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        elif isinstance(widget, QCheckBox):
            widget.blockSignals(True)
            widget.setChecked(False)
            widget.blockSignals(False)
        self.labelChanged.emit(key, "" if isinstance(widget, QLabel) else False)

    def _handle_custom_click(self, handler: Callable[[str, str, str], Optional[str]], key: str, value_label: QLabel) -> None:
        """Run a custom handler; if it returns a value, update label and emit signal."""
        try:
            current = value_label.property("rawValue") or ""
            new_value = handler(self.module_key, key, current)
            if new_value not in (None, ""):
                self._update_label_value(key, str(new_value), value_label)
        except Exception as exc:  # button callback running a module's handler: nothing may escape
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_label_custom_click_failed",
            )

    def _on_checkbox_changed(self, key: str, checkbox: QCheckBox) -> None:
        if not key:
            return
        value = bool(checkbox.isChecked())
        self._label_widgets[key] = checkbox
        self.labelChanged.emit(key, value)

    def _update_label_value(self, key: str, value: str, widget: QLabel) -> None:
        label_def = self._label_defs_by_key.get(key, {})
        widget.setText(self._display_value(label_def, value))
        widget.setProperty("rawValue", value)
        self._label_widgets[key] = widget
        self.labelChanged.emit(key, value)

    def set_label_value(self, key: str, value):
        if not key:
            return
        target = self._label_widgets.get(key)
        if target:
            if isinstance(target, QCheckBox):
                target.blockSignals(True)
                target.setChecked(bool(value))
                target.blockSignals(False)
            else:
                is_defined = value not in (None, "")
                label_def = self._label_defs_by_key.get(key, {})
                target.setText(self._display_value(label_def, value) if is_defined else self._not_defined_jet())
                target.setProperty("modulelabelvalue", "true" if is_defined else "false")
                target.setProperty("rawValue", value if is_defined else "")
                target.style().unpolish(target)
                target.style().polish(target)

    def retheme(self) -> None:
        ThemeManager.apply_module_style(self, [QssPaths.SETTING_MODULE_LABELS])

    def clear_data(self) -> None:
        """Clear displayed label values without dropping widget registrations."""
        try:
            for widget in list(self._label_widgets.values()):
                if isinstance(widget, QCheckBox):
                    widget.blockSignals(True)
                    widget.setChecked(False)
                    widget.blockSignals(False)
                elif isinstance(widget, QLabel):
                    widget.setText(self._not_defined_jet())
                    widget.setProperty("modulelabelvalue", "false")
                    widget.setProperty("rawValue", "")
                    widget.style().unpolish(widget)
                    widget.style().polish(widget)
        except RuntimeError as exc:  # a label widget was already deleted
            PythonFailLogger.log_exception(
                exc,
                module=Module.SETTINGS.value,
                event="settings_module_labels_clear_failed",
            )



