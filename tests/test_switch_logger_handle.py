"""The switch log keeps one open handle per file (opening it per line cost ~5 ms on Windows).

- Lines land in the file at once (flushed), so a crash right after still leaves them.
- A new path gets a new handle; close() lets Windows remove or rotate the file.
- The session no longer starts tracemalloc, which roughly doubled the cost of building list cards.
"""
from __future__ import annotations

import os
import sys
import tracemalloc
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from Kavitro_dev.Logs import switch_logger as module
from Kavitro_dev.Logs.switch_logger import SwitchLogger


class SwitchLoggerHandleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.addCleanup(setattr, SwitchLogger, "_log_path", SwitchLogger._log_path)
        self.addCleanup(SwitchLogger.close)
        SwitchLogger.close()

    def test_lines_are_written_at_once_through_one_handle(self) -> None:
        with TemporaryDirectory() as folder:
            path = os.path.join(folder, "switch.log")
            SwitchLogger._log_path = path
            with patch.object(module, "open_private_log", wraps=module.open_private_log) as opened:
                SwitchLogger.log("first", extra={"n": 1})
                SwitchLogger.log("second")
                with open(path, encoding="utf-8") as fh:
                    lines = fh.read().splitlines()
            self.assertEqual(opened.call_count, 1)
            self.assertEqual([line.split(" ", 2)[2] for line in lines], ["first n=1", "second"])
            SwitchLogger.close()  # the folder can be removed only once the file is closed

    def test_a_new_path_opens_a_new_file_and_close_releases_it(self) -> None:
        with TemporaryDirectory() as folder:
            first, second = os.path.join(folder, "a.log"), os.path.join(folder, "b.log")
            SwitchLogger._log_path = first
            SwitchLogger.log("one")
            SwitchLogger._log_path = second
            SwitchLogger.log("two")
            SwitchLogger.close()
            os.remove(first)  # closed: Windows lets it go
            os.remove(second)
            self.assertIsNone(SwitchLogger._handle)

    def test_starting_a_session_does_not_trace_memory(self) -> None:
        if tracemalloc.is_tracing():
            self.skipTest("another tool traces memory in this process")
        with TemporaryDirectory() as folder, \
                patch.object(SwitchLogger, "_logs_dir", return_value=folder), \
                patch.object(SwitchLogger, "_migrate_legacy_logs"):
            self.assertIsNotNone(SwitchLogger.start_session())
            SwitchLogger.close()
        self.assertFalse(tracemalloc.is_tracing())


if __name__ == "__main__":
    unittest.main()
