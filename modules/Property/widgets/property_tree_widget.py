from typing import Any, Dict, List, Optional
try:
    from qgis.PyQt import sip
except ImportError:  # pragma: no cover - runtime availability depends on QGIS/PyQt packaging
    sip = None

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QFont, QPixmap
from qgis.PyQt.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QLabel,
    QWidget,
    QScrollArea,
    QHBoxLayout,
    QToolButton,
)

from ....constants.module_icons import ModuleIconPaths
from ....ui.module_card_factory import ModuleCardFactory
from ....widgets.RecordCard.record_card import RecordCard
from ....module_manager import ModuleManager
from ....languages.translation_keys import TranslationKeys
from ....widgets.DelayHelpers.LoadingSpinner import GradientSpinner
from ....languages.language_manager import LanguageManager
from ....Logs.python_fail_logger import PythonFailLogger
from ....constants.module_names import Module


class PropertyTreeWidget(QFrame):
    """Card-based replacement for the legacy property tree."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("PropertyTree")
        self.setFrameStyle(QFrame.Shape.NoFrame)
        self._current_entries: List[Dict[str, Any]] = []
        self.lang_manager = LanguageManager()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(10)

        title_text = self.lang_manager.translate(TranslationKeys.PROPERTY_TREE_HEADER)
        title = QLabel(title_text)
        title_font = QFont()
        title_font.setBold(True)
        title_font.setPointSize(12)
        title.setFont(title_font)
        layout.addWidget(title)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameStyle(QFrame.Shape.NoFrame)
        layout.addWidget(self.scroll_area, 1)

        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(10)
        self.scroll_area.setWidget(self.cards_container)

        default_message = self.lang_manager.translate(TranslationKeys.PROPERTY_TREE_DEFAULT_MESSAGE)

        self.show_message(default_message)

    # --- Public API ------------------------------------------------------

    def show_message(self, message: str):
        self._current_entries = []
        self._replace_cards([MessageCard(message)])

    def show_loading(self):
        self._current_entries = []
        message = self.lang_manager.translate(TranslationKeys.CONNECTIONS)
        self._replace_cards([MessageCard(message, is_loading=True)])

    def load_connections(self, entries: List[Dict[str, Any]]):
        self._current_entries = entries or []

        if not entries:
            no_connections = self.lang_manager.translate(TranslationKeys.PROPERTY_TREE_NO_CONNECTIONS)
            self._replace_cards([MessageCard(no_connections)])
            return

        widgets: List[QWidget] = []
        for entry in entries:
            try:
                widgets.append(PropertyConnectionCard(entry, self))
            except Exception as exc:
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.PROPERTY.value,
                    event="property_tree_build_card_failed",
                )

        self._replace_cards(widgets)

    def retheme(self) -> None:
        for card in self.findChildren(RecordCard):
            card.retheme()

    # --- Internal helpers -------------------------------------------------

    def _reset_cards(self):
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget:
                try:
                    widget.hide()
                    widget.setParent(None)
                except RuntimeError:  # widget already deleted
                    pass
                widget.deleteLater()

    @staticmethod
    def _is_deleted(widget) -> bool:
        try:
            return bool(widget is None or (sip and sip.isdeleted(widget)))
        except TypeError:  # not a sip wrapper
            return widget is None

    def _replace_cards(self, widgets: List[QWidget]) -> None:
        if self._is_deleted(self) or self._is_deleted(self.cards_container):
            return
        self.cards_container.setUpdatesEnabled(False)
        try:
            self._reset_cards()
            for widget in widgets:
                if self._is_deleted(widget):
                    continue
                self.cards_layout.addWidget(widget)
            self.cards_layout.addStretch(1)
        finally:
            if not self._is_deleted(self.cards_container):
                self.cards_container.setUpdatesEnabled(True)


def connection_payload(summary: Dict[str, Any]) -> Dict[str, Any]:
    """A connected record as a record card reads it: the property queries name some fields otherwise."""
    summary = summary or {}
    raw = summary.get("raw")
    payload = dict(raw) if isinstance(raw, dict) else {}
    if not payload.get("id"):
        payload["id"] = summary.get("id")

    # Tasks have a title, coordinations a job name; a card without either shows the id.
    name = payload.get("name") or payload.get("jobName") or summary.get("title") or payload.get("title")
    payload["name"] = str(name or payload.get("id") or "-").strip()
    if summary.get("number") and not payload.get("number"):
        payload["number"] = summary.get("number")

    status = payload.get("status")
    if not isinstance(status, dict):
        status = payload.get("currentStatus") if isinstance(payload.get("currentStatus"), dict) else {}
    payload["status"] = {
        "id": str(status.get("id") or "").strip(),
        "name": str(status.get("name") or summary.get("status") or "").strip(),
        "color": str(status.get("color") or "cccccc").strip() or "cccccc",
        "type": str(status.get("type") or "").strip(),
    }
    if not payload.get("updatedAt"):
        payload["updatedAt"] = summary.get("updatedAt") or payload.get("modifiedAt") or payload.get("createdAt")
    return payload


class MessageCard(QFrame):
    """Simple card that shows contextual messages inside the scroll area."""

    def __init__(self, message: str, is_loading: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("PropertyModuleSection")
        self.setFrameStyle(QFrame.Shape.NoFrame)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        content_frame = QFrame(self)
        content_frame.setObjectName("CardContent")
        layout = QVBoxLayout(content_frame)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        if is_loading:
            spinner = GradientSpinner(
                content_frame,
                diameter=80,
                text=LanguageManager().translate(TranslationKeys.LOADING),
                sub_text= message,
                border_thickness=8,
                dots_interval_ms=320,
            )
            spinner.setFixedSize(120, 120)
            spinner.start()
            layout.addWidget(spinner, alignment=Qt.AlignmentFlag.AlignCenter)

        outer.addWidget(content_frame)


class PropertyConnectionCard(QFrame):
    """Visualises a single property and all connected modules."""

    def __init__(
        self,
        entry: Dict[str, Any],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.entry = entry or {}
        self.lang_manager = LanguageManager()
        self.setObjectName("PropertyGroupCard")
        self.setFrameStyle(QFrame.Shape.NoFrame)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        content_frame = QFrame(self)
        content_frame.setObjectName("CardContent")
        content_layout = QVBoxLayout(content_frame)
        content_layout.setContentsMargins(4, 3, 4, 3)
        content_layout.setSpacing(4)

        modules = self.entry.get("moduleConnections") or {}
        if not modules:
            empty_text = LanguageManager().translate(TranslationKeys.PROPERTY_TREE_NO_CONNECTIONS)
            empty = QLabel(empty_text)
            empty.setStyleSheet("color: rgb(130, 130, 130);")
            content_layout.addWidget(empty)
            outer.addWidget(content_frame)
            return

        for module_key, module_info in self._ordered_modules(modules):
            section = ModuleConnectionSection(
                module_key,
                module_info,
            )
            content_layout.addWidget(section)

        outer.addWidget(content_frame)

    @staticmethod
    def _ordered_modules(modules: Dict[str, Any]) -> List[tuple[str, Any]]:
        module_manager = ModuleManager()
        registered_order = {
            module_key: index
            for index, module_key in enumerate(module_manager.modules.keys())
        }
        fallback_index = len(registered_order)

        return sorted(
            (modules or {}).items(),
            key=lambda item: (
                registered_order.get(str(item[0] or "").strip().lower(), fallback_index),
                str(item[0] or "").strip().lower(),
            ),
        )


class ModuleConnectionSection(QFrame):
    """Collapsible section hosting all connections for a module."""

    _pixmap_cache: Dict[tuple, QPixmap] = {}

    def __init__(
        self,
        module_key: str,
        module_info: Dict[str, Any],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("PropertyModuleSection")
        self.setFrameStyle(QFrame.Shape.NoFrame)

        translator = LanguageManager()
        self._translator = translator
        self._module_key = str(module_key or "").strip()
        module_name = translator.translate_module_name(module_key)
        count = module_info.get("count", 0)
        self._items = list(module_info.get("items") or [])

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        content_frame = QFrame(self)
        content_frame.setObjectName("CardContent")
        root = QVBoxLayout(content_frame)
        root.setContentsMargins(8, 4, 8, 8)
        root.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(4)

        icon_label = QLabel()
        icon_label.setFixedSize(24, 24)

        icon = ModuleIconPaths.get_module_icon(module_key.upper())
        if icon:
            pix = self._get_icon_pixmap(icon, 24)
            if not pix.isNull():
                icon_label.setPixmap(pix)
        header_row.addWidget(icon_label)

        title = QLabel(f"{module_name} ({count})")
        title_font = QFont()
        title_font.setBold(True)
        title.setFont(title_font)
        header_row.addWidget(title)
        header_row.addStretch(1)

        self.toggle_button = QToolButton(self)
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(len(self._items) <= 5)
        self.toggle_button.setArrowType(Qt.ArrowType.DownArrow if self.toggle_button.isChecked() else Qt.ArrowType.RightArrow)
        toggle_text = self._translator.translate(TranslationKeys.PROPERTY_TREE_TOGGLE_TOOLTIP)
        self.toggle_button.setToolTip(toggle_text)
        self.toggle_button.setAccessibleName(toggle_text)
        self.toggle_button.toggled.connect(self._toggle_body)
        header_row.addWidget(self.toggle_button)

        root.addLayout(header_row)

        self.body = QWidget(self)
        self._body_layout = QVBoxLayout(self.body)
        self._body_layout.setContentsMargins(0, 0, 0, 0)
        self._body_layout.setSpacing(8)  # room for the glow around each record card
        self._body_built = False

        root.addWidget(self.body)
        outer.addWidget(content_frame)
        self._toggle_body(self.toggle_button.isChecked())

    def _toggle_body(self, checked: bool):
        if checked:
            self._ensure_body_loaded()
        self.body.setVisible(checked)
        self.toggle_button.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)

    def _ensure_body_loaded(self) -> None:
        if self._body_built:
            return
        self._body_built = True

        if not self._items:
            empty_text = self._translator.translate(TranslationKeys.PROPERTY_TREE_MODULE_EMPTY)
            empty = QLabel(empty_text)
            empty.setStyleSheet("color: rgb(120, 120, 120);")
            self._body_layout.addWidget(empty)
            return

        for summary in self._items:
            try:
                self._body_layout.addWidget(ModuleCardFactory.create_item_card(
                    connection_payload(summary), module_name=self._module_key))
            except Exception as exc:
                PythonFailLogger.log_exception(
                    exc,
                    module=Module.PROPERTY.value,
                    event="property_tree_build_row_failed",
                    extra={"target_module": self._module_key},
                )

    @classmethod
    def _get_icon_pixmap(cls, icon_path: str, size: int) -> QPixmap:
        key = (icon_path, size)
        cached = cls._pixmap_cache.get(key)
        if cached is not None:
            return cached
        pix = QPixmap(icon_path).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        cls._pixmap_cache[key] = pix
        return pix
