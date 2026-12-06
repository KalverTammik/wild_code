
import importlib

from qgis.PyQt.QtWidgets import QWidget

from .constants.module_names import Module

from .constants.module_icons import ModuleIconPaths
from .languages.language_manager import LanguageManager
from .ui.theme_manager import ThemeManager
from .Logs.switch_logger import SwitchLogger
from .Logs.python_fail_logger import PythonFailLogger
from .utils.module_registry import MODULES_LIST_BY_NAME


class LazyClass:
    """A class that is imported when first used: opening the plugin must not import every module's code."""

    def __init__(self, module_path: str, class_name: str, package: str):
        self._module_path = module_path
        self._class_name = class_name
        self._package = package
        self._resolved = None

    def resolve(self):
        if self._resolved is None:
            module = importlib.import_module(self._module_path, package=self._package)
            self._resolved = getattr(module, self._class_name)
        return self._resolved

    def __call__(self, *args, **kwargs):
        return self.resolve()(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self.resolve(), name)


def resolve_class(value):
    return value.resolve() if isinstance(value, LazyClass) else value


class ModuleManager:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, 'modules'):
            self.modules = {}  # Dictionary to store modules by name
            self.activeModule = None  # Reference to the currently active module
            self.lang_manager = LanguageManager()
            self._activation_counter = 0

    def registerModule(
        self,
        module_class,
        module_name,
        sidebar_main_item=True,
        supports_types=False,
        supports_statuses=False,
        supports_tags=False,
        supports_archive_layer=False,
        module_labels=None,
        card_actions=None,
        **init_params,
    ):
        """
        Register a module with its class and init parameters.
        The instance will be created lazily on first activation.
        """
        self.modules[module_name.lower()] = {
            "module_class": module_class,  # Factory: the class to instantiate
            "init_params": init_params,    # Params for __init__ (e.g., qss_files, lang_manager)
            "instance": None,              # Lazy: created on-demand
            "name": module_name.lower(),
            "icon": ModuleIconPaths.get_module_icon(module_name),
            "display_name": self.lang_manager.translate_module_name(module_name),
            "sidebar_main_item": sidebar_main_item,
            "supports_types": supports_types,
            "supports_statuses": supports_statuses,
            "supports_tags": supports_tags,
            "supports_archive_layer": supports_archive_layer,
            "module_labels": module_labels or [],
            "card_actions": card_actions,
        }

        if module_name.capitalize() == Module.SETTINGS.value.capitalize() or \
           module_name.capitalize() == Module.HOME.value.capitalize():
            return
        if module_name.capitalize() not in MODULES_LIST_BY_NAME:
            MODULES_LIST_BY_NAME.append(module_name.capitalize())

    def activateModule(self, moduleName):
        """Activate a module by its name, reusing instances when available."""
        key = moduleName.lower()
        if key not in self.modules:
            raise ValueError(f"Module '{moduleName}' not found.")

        module_data = self.modules[key]
        target_instance = module_data.get("instance")

        # Nothing to do if already active
        if self.activeModule is module_data and target_instance:
            try:
                target_instance.activate()
            except Exception as exc:
                SwitchLogger.log("module_activate_error", module=key, extra={"error": str(exc)})
                raise
            return

        # Deactivate whatever is currently active
        if self.activeModule and self.activeModule is not module_data:
            self._deactivate_active_module()

        # Lazily instantiate the target module (only once)
        if target_instance is None:
            cls = resolve_class(module_data["module_class"])
            params = module_data["init_params"]
            SwitchLogger.log("module_init_start", module=key)
            target_instance = cls(**params)
            module_data["instance"] = target_instance
            SwitchLogger.log("module_init_done", module=key)

            # Register module root with centralized retheme engine
            engine = ThemeManager.get_retheme_engine()
            qss_files = params.get("qss_files") if params else None
            widget = self._get_widget_safe(target_instance)
            if widget is not None:
                after_apply = self._get_explicit_retheme_hook(target_instance)
                engine.register(widget, qss_files=qss_files or ThemeManager.module_bundle(), after_apply=after_apply)

        # Activate and mark as current
        self.activeModule = module_data
        try:
            self._activation_counter += 1
            target_instance.prepare_activation(self._activation_counter)
            SwitchLogger.log("module_activate_start", module=key)
            target_instance.activate()
            target_instance.mark_activated(self._activation_counter)
            SwitchLogger.log("module_activate_done", module=key)
        except Exception as exc:
            SwitchLogger.log("module_activate_error", module=key, extra={"error": str(exc)})
            raise

    def _deactivate_active_module(self):
        current_instance = self.activeModule.get("instance")
        if not current_instance:
            return
        try:
            SwitchLogger.log("module_deactivate_start", module=self.activeModule.get("name"))
            current_instance.mark_deactivated(bump_token=True)
            current_instance.deactivate()
            SwitchLogger.log("module_deactivate_done", module=self.activeModule.get("name"))
        except Exception as exc:
            SwitchLogger.log(
                "module_deactivate_error",
                module=self.activeModule.get("name"),
                extra={"error": str(exc)},
            )
            raise

    def shutdownModules(self):
        """End the module session of a closing dialog while its widgets are still alive."""
        try:
            if self.activeModule:
                self._deactivate_active_module()
        finally:
            # The instances die with their dialog; the next dialog registers its own.
            self.activeModule = None
            self.modules.clear()

    def getActiveModuleInstance(self, moduleName):
        """Return the instance of the specified active module, or None if not instantiated."""
        if self.activeModule and self.activeModule.get("name") == moduleName.lower():
            return self.activeModule.get("instance")
        return None

    def getActiveModule(self):
        """Return the currently active module."""
        return self.activeModule

    def getActiveModuleName(self):
        """Return the name of the currently active module."""
        if self.activeModule:
            return self.activeModule.get("name")
        return None

    def getModuleSupports(self, moduleName):
        """Return support flags for the specified module."""
        module_data = self.modules.get(moduleName.lower())
        if not module_data:
            return None

        types = bool(module_data.get("supports_types", False))
        statuses = bool(module_data.get("supports_statuses", False))
        tags = bool(module_data.get("supports_tags", False))
        archive_layer = bool(module_data.get("supports_archive_layer", False))

        return types, statuses, tags, archive_layer

    def getModuleLabels(self, moduleName):
        module_data = self.modules.get(moduleName.lower())
        if not module_data:
            return []
        return module_data.get("module_labels", [])

    def getModuleCardActions(self, moduleName):
        """Return the class that builds the module's card menu actions, or None."""
        module_data = self.modules.get(moduleName.lower())
        if not module_data:
            return None
        return resolve_class(module_data.get("card_actions"))

    @staticmethod
    def _get_widget_safe(instance):
        """Return the module's QWidget, or None so the retheme engine skips the module.

        Registering anything else breaks the next theme switch: sip.isdeleted() raises
        TypeError on a non-Qt object.
        """
        try:
            widget = instance.get_widget()
            if not isinstance(widget, QWidget):
                raise TypeError(f"get_widget() returned {type(widget).__name__}, not a QWidget")
        except Exception as exc:
            PythonFailLogger.log_exception(
                exc,
                module="general",
                event="module_widget_build_failed",
                extra={"module_class": type(instance).__name__},
            )
            return None
        return widget

    @staticmethod
    def _get_explicit_retheme_hook(instance):
        method = getattr(instance, "retheme", None)
        if callable(method):
            return lambda _widget, _theme, m=method: m()
        return None
