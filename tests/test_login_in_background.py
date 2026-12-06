"""Signing in no longer freezes QGIS: the sign-in request and the account language read run on
worker threads (the user's log showed 1.8–2.3 s and 2.8–4.7 s on the GUI thread)."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from qgis.PyQt.QtWidgets import QApplication

from Kavitro_dev import login_dialog as login_module
from Kavitro_dev.languages import language_preference as preference
from Kavitro_dev.languages.language_manager import get_current_language, set_current_language

_APP = QApplication.instance() or QApplication([])


class SignInRequestTest(unittest.TestCase):
    def setUp(self) -> None:
        self.started = []
        p = patch.object(login_module, "start_worker", side_effect=self.started.append)
        p.start()
        self.addCleanup(p.stop)
        clear = patch.object(login_module.SessionManager, "clear")
        clear.start()
        self.addCleanup(clear.stop)
        self.dialog = login_module.LoginDialog()
        self.addCleanup(self.dialog.deleteLater)
        self.dialog.username_input.setText("mari")
        self.dialog.password_input.setText("salasona")

    def test_the_request_goes_to_a_worker_and_the_buttons_wait(self) -> None:
        self.dialog.authenticate_user()

        self.assertEqual(len(self.started), 1)
        self.assertFalse(self.dialog.login_button.isEnabled())
        self.dialog.authenticate_user()  # Enter again while waiting
        self.assertEqual(len(self.started), 1)

    def test_an_answer_for_a_closed_window_signs_nobody_in(self) -> None:
        self.dialog.authenticate_user()
        worker = self.started[0]
        self.dialog.reject()

        with patch.object(self.dialog, "_finish_login") as finish:
            worker.finished.emit({"login": {"accessToken": "token"}})
            QApplication.processEvents()

        finish.assert_not_called()

    def test_a_rejected_password_shows_the_error_and_frees_the_buttons(self) -> None:
        self.dialog.authenticate_user()
        self.started[0].error.emit("[WC-API][auth] These credentials do not match our records")
        QApplication.processEvents()

        self.assertFalse(self.dialog.errorLabel.isHidden())
        self.assertTrue(self.dialog.login_button.isEnabled())


class AccountLanguageTest(unittest.TestCase):
    def tearDown(self) -> None:
        set_current_language("et")

    def run_with(self, answer, *, window_built: bool) -> Mock:
        settings = Mock()
        with patch.object(preference, "fetch_account_language", return_value=answer), \
                patch("Kavitro_dev.utils.settings_service.SettingsService", return_value=settings), \
                patch("Kavitro_dev.python.workers.start_worker", side_effect=lambda worker: worker.run()):
            preference.adopt_account_language_in_background(lambda: window_built)
            QApplication.processEvents()
        return settings

    def test_before_the_window_is_built_the_language_applies_at_once(self) -> None:
        settings = self.run_with("en", window_built=False)
        self.assertEqual(get_current_language(), "en")
        settings.language.assert_called_once_with("en")

    def test_under_a_built_window_it_is_only_remembered(self) -> None:
        settings = self.run_with("en", window_built=True)
        self.assertEqual(get_current_language(), "et")  # no mixed languages in the open window
        settings.language.assert_called_once_with("en")

    def test_an_unreadable_language_changes_nothing(self) -> None:
        settings = self.run_with(None, window_built=True)
        self.assertEqual(get_current_language(), "et")
        settings.language.assert_not_called()


if __name__ == "__main__":
    unittest.main()
