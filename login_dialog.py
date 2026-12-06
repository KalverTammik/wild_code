
from qgis.PyQt.QtCore import pyqtSignal, Qt
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (
    QButtonGroup, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout
)
from qgis.core import Qgis

from .ui.theme_manager import ThemeManager
from .constants.file_paths import ConfigPaths
from .constants.module_icons import IconNames
from .constants.button_props import ButtonVariant, ButtonSize
from .languages.language_manager import SUPPORTED_LANGUAGES, LanguageManager, get_current_language
from .languages.language_preference import adopt_account_language_in_background, choose_language
from .utils.SessionManager import SessionManager
from .languages.translation_keys import TranslationKeys, DialogLabels
from .python.api_client import APIClient
from .python.GraphQLQueryLoader import GraphQLQueryLoader
from .python.workers import FunctionWorker, start_worker
from .Logs.python_fail_logger import PythonFailLogger
from .utils.api_error_handling import ApiErrorKind, parse_tagged_message
from .constants.module_names import Module
from .ui.session_storage_warning import show_storage_warning

DIALOG_WIDTH = 360
LOGO_SIZE = 44


class LoginDialog(QDialog):
    loginSuccessful = pyqtSignal(str, dict)
    _PASSWORD_STEP = "password"
    _MFA_STEP = "mfa"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.api_token = None
        self.user = None
        self._authenticating = False
        self._login_request = 0  # the answer of an older attempt (or one the user closed) is dropped
        self._login_worker = None
        self._step = self._PASSWORD_STEP
        self.lang = LanguageManager()
        # Fixed width, height from the content: a wrapped error message grows the window instead of clipping.
        self.setFixedWidth(DIALOG_WIDTH)

        ThemeManager.set_initial_theme(
            self,
            None,  # No switch button
            qss_files=ThemeManager.login_bundle()
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 14)
        layout.setSpacing(0)
        layout.addLayout(self._build_heading())
        layout.addSpacing(20)

        self.username_label = QLabel()
        self.username_label.setObjectName(DialogLabels.USERNAME_LABEL)
        self.username_input = QLineEdit()
        self.username_input.setObjectName("usernameInput")
        self.username_input.textChanged.connect(self.clear_validation_state)
        self._add_field(layout, self.username_label, self.username_input)
        layout.addSpacing(12)

        self.password_label = QLabel()
        self.password_label.setObjectName(DialogLabels.PASSWORD_LABEL)
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setObjectName("passwordInput")
        self.password_input.returnPressed.connect(self.authenticate_user)
        self.password_input.textChanged.connect(self.clear_validation_state)
        # The eye sits inside the field, so both fields line up at the same width.
        self.toggle_password_action = self.password_input.addAction(
            ThemeManager.get_qicon(icon_name=IconNames.ICON_EYE),
            QLineEdit.ActionPosition.TrailingPosition,
        )
        self.toggle_password_action.setCheckable(True)
        self.toggle_password_action.toggled.connect(self.toggle_password_visibility)
        self._add_field(layout, self.password_label, self.password_input)

        self.mfa_code_label = QLabel()
        self.mfa_code_label.setWordWrap(True)
        self.mfa_code_label.setContentsMargins(0, 12, 0, 4)  # in the label, so it goes away with it
        self.mfa_code_label.setProperty("role", "fieldLabel")
        self.mfa_code_input = QLineEdit()
        self.mfa_code_input.setObjectName("mfaCodeInput")
        self.mfa_code_input.textChanged.connect(self._clear_mfa_validation_state)
        self.mfa_code_input.returnPressed.connect(self.verify_mfa_code)
        layout.addWidget(self.mfa_code_label)
        layout.addWidget(self.mfa_code_input)

        self.errorLabel = QLabel("")
        self.errorLabel.setObjectName("errorLabel")
        self.errorLabel.setWordWrap(True)
        self.errorLabel.setContentsMargins(0, 10, 0, 0)
        self.errorLabel.hide()
        layout.addWidget(self.errorLabel)
        layout.addSpacing(18)

        self.login_button = self._new_button(ButtonVariant.PRIMARY, self.authenticate_user, default=True)
        self.mfa_back_button = self._new_button(ButtonVariant.GHOST, self.show_password_step)
        self.mfa_verify_button = self._new_button(ButtonVariant.PRIMARY, self.verify_mfa_code)
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)
        button_layout.addWidget(self.mfa_back_button, 1)
        button_layout.addWidget(self.login_button, 1)
        button_layout.addWidget(self.mfa_verify_button, 1)
        layout.addLayout(button_layout)
        layout.addSpacing(14)

        self.version_label = QLabel(self._version_text())
        self.version_label.setObjectName("loginVersionLabel")
        self.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.version_label)

        self._retranslate()
        self._apply_step()

    def _build_heading(self) -> QHBoxLayout:
        """Logo, name and a line on what to do, with the language choice at the right."""
        heading = QHBoxLayout()
        heading.setSpacing(12)

        self.logo_label = QLabel()
        self.logo_label.setObjectName("loginLogo")
        self.logo_label.setFixedSize(LOGO_SIZE, LOGO_SIZE)
        ratio = self.devicePixelRatioF()
        logo = QPixmap(IconNames.get_icon(IconNames.KAVITRO_ICON_LARGE))
        if not logo.isNull():
            logo = logo.scaled(
                round(LOGO_SIZE * ratio), round(LOGO_SIZE * ratio),
                Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation,
            )
            logo.setDevicePixelRatio(ratio)
            self.logo_label.setPixmap(logo)
        heading.addWidget(self.logo_label, 0, Qt.AlignmentFlag.AlignVCenter)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.title_label = QLabel()  # the product name; the version line below says DEV
        self.title_label.setObjectName("loginTitle")
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("loginSubtitle")
        self.subtitle_label.setWordWrap(True)
        titles.addWidget(self.title_label)
        titles.addWidget(self.subtitle_label)
        heading.addLayout(titles, 1)

        languages = QHBoxLayout()
        languages.setSpacing(0)
        self.language_group = QButtonGroup(self)
        self.language_group.setExclusive(True)
        self.language_buttons = {}
        current = get_current_language()
        for index, code in enumerate(SUPPORTED_LANGUAGES):
            button = QPushButton(code.upper())
            button.setObjectName("loginLanguageButton")
            button.setProperty("segment", "first" if index == 0 else "last" if index == len(SUPPORTED_LANGUAGES) - 1 else "middle")
            button.setCheckable(True)
            button.setChecked(code == current)
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, c=code: self.change_language(c))
            self.language_group.addButton(button)
            self.language_buttons[code] = button
            languages.addWidget(button)
        heading.addLayout(languages)
        heading.setAlignment(languages, Qt.AlignmentFlag.AlignTop)
        return heading

    @staticmethod
    def _add_field(layout: QVBoxLayout, label: QLabel, field: QLineEdit) -> None:
        label.setProperty("role", "fieldLabel")
        layout.addWidget(label)
        layout.addSpacing(4)
        layout.addWidget(field)

    @staticmethod
    def _new_button(variant: str, on_click, *, default: bool = False) -> QPushButton:
        button = QPushButton()
        button.setProperty("variant", variant)
        button.setProperty("btnSize", ButtonSize.LARGE)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setAutoDefault(default)
        button.setDefault(default)
        button.clicked.connect(on_click)
        return button

    @staticmethod
    def _version_text() -> str:
        suffix = " DEV" if ConfigPaths.IS_DEV else ""
        return f"QGIS {Qgis.QGIS_VERSION} · Plugin v{ConfigPaths.PLUGIN_VERSION}{suffix}"

    def _fit_height(self) -> None:
        """Grow or shrink to the content after a message or a step appears; the width stays."""
        self.layout().activate()
        self.adjustSize()

    def _retranslate(self) -> None:
        self.setWindowTitle(self.lang.translate(TranslationKeys.LOGIN_BUTTON))
        self.title_label.setText(self.lang.translate(TranslationKeys.KAVITRO_PLUGIN_TITLE))
        self.subtitle_label.setText(self.lang.translate(TranslationKeys.LOGIN_SUBTITLE))
        language_tip = self.lang.translate(TranslationKeys.LOGIN_LANGUAGE_TOOLTIP)
        for button in self.language_buttons.values():
            button.setToolTip(language_tip)
        self.username_label.setText(self.lang.translate(DialogLabels.USERNAME_LABEL))
        self.password_label.setText(self.lang.translate(DialogLabels.PASSWORD_LABEL))
        self.login_button.setText(self.lang.translate(TranslationKeys.LOGIN_BUTTON))
        self.toggle_password_action.setToolTip(self.lang.translate(TranslationKeys.TOGGLE_PASSWORD))
        self.mfa_code_label.setText(self.lang.translate(TranslationKeys.MFA_CODE_PROMPT))
        self.mfa_verify_button.setText(self.lang.translate(TranslationKeys.MFA_VERIFY_BUTTON))
        self.mfa_back_button.setText(self.lang.translate(TranslationKeys.MFA_BACK_BUTTON))

    def change_language(self, language: str) -> None:
        """Show the window in the chosen language; the account language replaces it after sign-in."""
        if choose_language(language) is None:
            return
        self._retranslate()
        self._fit_height()

    def toggle_password_visibility(self, _checked=False):
        if self.toggle_password_action.isChecked():
            self.password_input.setEchoMode(QLineEdit.EchoMode.Normal)
        else:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Password)

    def clear_validation_state(self):
        self._set_field_error(self.username_input, False)
        self._set_field_error(self.password_input, False)
        self._hide_error()

    def _clear_mfa_validation_state(self):
        self._set_field_error(self.mfa_code_input, False)
        self._hide_error()

    def _hide_error(self) -> None:
        if self.errorLabel.isHidden():
            return
        self.errorLabel.hide()
        self._fit_height()

    def _set_field_error(self, field, is_error: bool) -> None:
        field.setProperty("validationState", "error" if is_error else "")
        field.style().unpolish(field)
        field.style().polish(field)
        field.update()

    def _show_login_error(self, message: str, *, username=False, password=False) -> None:
        self._set_field_error(self.username_input, username)
        self._set_field_error(self.password_input, password)
        self.errorLabel.setText(message)
        self.errorLabel.show()
        self._fit_height()

    def _show_mfa_error(self, message: str, *, code=False) -> None:
        self._set_field_error(self.mfa_code_input, code)
        self.errorLabel.setText(message)
        self.errorLabel.show()
        self._fit_height()

    def _apply_step(self) -> None:
        is_mfa = self._step == self._MFA_STEP
        self.username_input.setReadOnly(is_mfa)
        self.password_input.setReadOnly(is_mfa)
        self.toggle_password_action.setEnabled(not is_mfa and not self._authenticating)
        self.mfa_code_label.setVisible(is_mfa)
        self.mfa_code_input.setVisible(is_mfa)
        for button in self.language_buttons.values():
            button.setEnabled(not is_mfa)
        self.mfa_back_button.setVisible(is_mfa)
        self.mfa_verify_button.setVisible(is_mfa)
        self.login_button.setVisible(not is_mfa)
        self.login_button.setDefault(not is_mfa)
        self.mfa_verify_button.setDefault(is_mfa)
        self._set_authenticating(self._authenticating)
        self._fit_height()

    def _set_authenticating(self, authenticating: bool) -> None:
        self._authenticating = bool(authenticating)
        enabled = not self._authenticating
        self.toggle_password_action.setEnabled(enabled and self._step == self._PASSWORD_STEP)
        self.login_button.setEnabled(enabled)
        self.mfa_back_button.setEnabled(enabled)
        self.mfa_verify_button.setEnabled(enabled)

    def _show_mfa_step(self) -> None:
        self.clear_validation_state()
        self._set_field_error(self.mfa_code_input, False)
        self.toggle_password_action.setChecked(False)
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._step = self._MFA_STEP
        self._apply_step()
        self.mfa_code_input.setFocus()

    def show_password_step(self, _checked=False) -> None:
        self.mfa_code_input.clear()
        self.clear_validation_state()
        self._set_field_error(self.mfa_code_input, False)
        self._step = self._PASSWORD_STEP
        self._apply_step()
        self.password_input.setFocus()

    def reject(self) -> None:
        self._login_request += 1  # an answer still on its way must not sign in a closed window
        self._authenticating = False
        self.show_password_step()
        super().reject()

    def _finish_login(self, username: str, api_token: str) -> None:
        self.api_token = api_token
        self.user = {"name": username, "email": username}
        storage_status = SessionManager().setSession(
            self.api_token,
            self.user,
            username=username,
        )
        # The plugin speaks the language of the Kavitro account from here on; read in the background.
        adopt_account_language_in_background(_main_window_built)
        self.password_input.clear()
        self.mfa_code_input.clear()
        show_storage_warning(
            storage_status,
            parent=self,
        )
        self.loginSuccessful.emit(self.api_token, self.user)
        self.accept()

    def _classify_login_error(self, error: Exception) -> tuple[str, bool, bool]:
        """Trust the error's own kind first; only a server message is guessed at."""
        kind, text = parse_tagged_message(error)
        if kind in (ApiErrorKind.NETWORK, ApiErrorKind.SERVER):
            return self.lang.translate(TranslationKeys.LOGIN_SERVER_UNAVAILABLE), False, False
        # The client tags a rejected login as AUTH, and its text never says "invalid password".
        if kind == ApiErrorKind.AUTH:
            return self.lang.translate(TranslationKeys.LOGIN_CREDENTIALS_INVALID), True, True

        lowered = text.lower()
        if lowered.startswith("too many login attempts"):
            return self.lang.translate(TranslationKeys.LOGIN_TOO_MANY_ATTEMPTS), False, False
        username_markers = (
            "username",
            "user name",
            "email",
            "e-mail",
            "account",
            "user not found",
            "not found",
            "unknown user",
        )
        password_markers = (
            "password",
            "parool",
        )
        credential_markers = (
            "credential",
            "credentials",
            "email or password",
            "username or password",
            "user name or password",
            "invalid login",
            "invalid_grant",
            "authentication",
            "unauthenticated",
            "unauthorized",
        )

        if any(marker in lowered for marker in credential_markers):
            return self.lang.translate(TranslationKeys.LOGIN_CREDENTIALS_INVALID), True, True
        if any(marker in lowered for marker in username_markers):
            return self.lang.translate(TranslationKeys.LOGIN_USERNAME_INVALID), True, False
        if any(marker in lowered for marker in password_markers):
            return self.lang.translate(TranslationKeys.LOGIN_PASSWORD_INVALID), False, True
        return self.lang.translate(TranslationKeys.LOGIN_SERVER_UNAVAILABLE), False, False

    def authenticate_user(self):
        """Authenticate the user using the shared APIClient and show a concise server message on failure."""
        if self._authenticating:
            return
        self.clear_validation_state()

        username = self.username_input.text().strip()
        password = self.password_input.text()
        if not username:
            self._show_login_error(
                self.lang.translate(TranslationKeys.LOGIN_USERNAME_REQUIRED),
                username=True,
            )
            self.username_input.setFocus()
            return
        if not password:
            self._show_login_error(
                self.lang.translate(TranslationKeys.LOGIN_PASSWORD_REQUIRED),
                password=True,
            )
            self.password_input.setFocus()
            return

        # Only drop the old session once the attempt is actually going out.
        SessionManager.clear()
        self._set_authenticating(True)
        variables = {"input": {"username": username, "password": password}}
        self._send_login_request(
            "login.graphql", variables,
            on_answer=lambda data: self._on_password_answer(username, data),
            on_error=self._on_password_error,
        )

    def _on_password_answer(self, username: str, data) -> None:
        login_data = (data or {}).get("login") or {}
        api_token = login_data.get("accessToken")
        if api_token:
            self._finish_login(username, api_token)
        else:
            self._show_mfa_step()

    def _on_password_error(self, message: str) -> None:
        msg, username_error, password_error = self._classify_login_error(message)
        self._show_login_error(msg, username=username_error, password=password_error)

    def _send_login_request(self, query_file: str, variables: dict, *, on_answer, on_error) -> None:
        """Send a sign-in request on a worker thread; on the GUI thread it froze QGIS for about 2 s."""
        self._login_request += 1
        request = self._login_request
        worker = FunctionWorker(_send_login_query, query_file, variables)
        worker.finished.connect(lambda data, r=request: self._deliver(r, on_answer, data))
        worker.error.connect(lambda message, r=request: self._deliver(r, on_error, message))
        self._login_worker = worker
        start_worker(worker)

    def _deliver(self, request: int, handler, value) -> None:
        if request != self._login_request:
            return  # a newer attempt, or the window was closed meanwhile
        self._login_worker = None
        try:
            handler(value)
        except Exception as exc:  # worker signal slot: a bug here must not abort QGIS
            PythonFailLogger.log_exception(exc, module="auth", event="login_answer_failed")
        finally:
            try:
                self._set_authenticating(False)
            except RuntimeError:  # the window is gone
                pass

    @staticmethod
    def _normalize_mfa_code(value: str) -> str:
        return "".join((value or "").split()).upper()

    @staticmethod
    def _is_valid_mfa_code(value: str) -> bool:
        is_totp = len(value) == 6 and all(char in "0123456789" for char in value)
        is_recovery = len(value) == 8 and all(
            char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for char in value
        )
        return is_totp or is_recovery

    def verify_mfa_code(self):
        if self._authenticating or self._step != self._MFA_STEP:
            return
        self._clear_mfa_validation_state()

        code = self._normalize_mfa_code(self.mfa_code_input.text())
        if not code:
            self._show_mfa_error(
                self.lang.translate(TranslationKeys.MFA_CODE_REQUIRED),
                code=True,
            )
            self.mfa_code_input.setFocus()
            return
        if not self._is_valid_mfa_code(code):
            self._show_mfa_error(
                self.lang.translate(TranslationKeys.MFA_CODE_FORMAT),
                code=True,
            )
            self.mfa_code_input.setFocus()
            return

        username = self.username_input.text().strip()
        password = self.password_input.text()
        self._set_authenticating(True)
        variables = {"input": {"username": username, "password": password, "mfaCode": code}}
        self._send_login_request(
            "login_mfa.graphql", variables,
            on_answer=lambda data: self._on_mfa_answer(username, data),
            on_error=self._on_mfa_error,
        )

    def _on_mfa_answer(self, username: str, data) -> None:
        login_data = (data or {}).get("login") or {}
        api_token = login_data.get("accessToken")
        if api_token:
            self._finish_login(username, api_token)
            return
        if login_data.get("requiresMfa") is True:
            self.mfa_code_input.clear()
            self._show_mfa_error(self.lang.translate(TranslationKeys.MFA_CODE_INVALID), code=True)
            self.mfa_code_input.setFocus()
            return
        self._show_mfa_error(self.lang.translate(TranslationKeys.LOGIN_SERVER_UNAVAILABLE))

    def _on_mfa_error(self, message: str) -> None:
        msg, username_error, password_error = self._classify_login_error(message)
        if username_error or password_error:
            self.show_password_step()
            self._show_login_error(msg, username=username_error, password=password_error)
        else:
            self._show_mfa_error(msg)


def _send_login_query(query_file: str, variables: dict) -> dict:
    """Runs on the worker thread: one sign-in request, no session needed."""
    graphql = GraphQLQueryLoader().load_query_by_module(Module.USER.value, query_file)
    return APIClient().send_query(
        graphql,
        variables=variables,
        require_auth=False,
        timeout=10,
        retry_network=False,
        retry_rate_limits=False,
    )


def _main_window_built() -> bool:
    from .dialog import PluginDialog  # here: the main window imports the sign-in window

    return PluginDialog.get_instance() is not None
