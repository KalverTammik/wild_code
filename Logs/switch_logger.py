import os
import shutil
import sys
import time
from contextlib import contextmanager
from datetime import datetime

from .secure_log_io import (
    ensure_private_directory,
    harden_private_file,
    open_private_log,
)


class SwitchLogger:
    """Lightweight session logger for module switching diagnostics."""

    _log_path: str | None = None
    _session_id: int | None = None
    # One handle per log file: opening the file for every line cost about 5 ms on Windows (virus scan),
    # and the feed logs on every scroll step.
    _handle = None
    _handle_path: str | None = None

    @staticmethod
    def _base_dir() -> str:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    @staticmethod
    def _logs_dir() -> str:
        return os.path.join(SwitchLogger._base_dir(), "Logs", "SwitchLogs")

    @staticmethod
    def _crash_dir() -> str:
        return os.path.join(SwitchLogger._base_dir(), "Logs", "CrashLogs")

    @staticmethod
    def _migrate_legacy_logs() -> None:
        base_dir = SwitchLogger._base_dir()
        legacy_dir = os.path.join(base_dir, "CrashLogs")
        if not os.path.isdir(legacy_dir):
            return
        try:
            ensure_private_directory(SwitchLogger._crash_dir())
        except Exception:
            print("[SwitchLogger] Failed to create crash logs dir", file=sys.stderr)
            return
        try:
            for name in os.listdir(legacy_dir):
                src = os.path.join(legacy_dir, name)
                if not os.path.isfile(src):
                    continue
                if name.startswith("switch_log_") and name.endswith(".log"):
                    dst_dir = SwitchLogger._logs_dir()
                else:
                    dst_dir = SwitchLogger._crash_dir()
                try:
                    ensure_private_directory(dst_dir)
                    dst = os.path.join(dst_dir, name)
                    if not os.path.exists(dst):
                        shutil.move(src, dst)
                    harden_private_file(dst)
                except Exception:
                    print(f"[SwitchLogger] Failed to migrate legacy log {name}", file=sys.stderr)
                    continue
            try:
                if not os.listdir(legacy_dir):
                    os.rmdir(legacy_dir)
            except Exception:
                print("[SwitchLogger] Failed to remove legacy dir", file=sys.stderr)
        except Exception:
            print("[SwitchLogger] Legacy migration failed", file=sys.stderr)

    @staticmethod
    def start_session() -> str | None:
        """Create a new log file for this plugin activation."""
        SwitchLogger.close()  # Windows cannot remove an old log while it is still open
        try:
            SwitchLogger._migrate_legacy_logs()
            logs_dir = SwitchLogger._logs_dir()
            ensure_private_directory(logs_dir)
            existing = [name for name in os.listdir(logs_dir) if name.startswith("switch_log_") and name.endswith(".log")]
            for name in existing:
                harden_private_file(os.path.join(logs_dir, name))
            if len(existing) >= 2:
                existing.sort(key=lambda name: os.path.getmtime(os.path.join(logs_dir, name)))
                while len(existing) >= 2:
                    oldest_name = existing.pop(0)
                    try:
                        os.remove(os.path.join(logs_dir, oldest_name))
                    except OSError:
                        print(f"[SwitchLogger] Failed to remove old log {oldest_name}", file=sys.stderr)
                        break

            stamp = datetime.now().strftime("%m_%d_%H%M%S")
            filename = f"switch_log_{stamp}.log"
            path = os.path.join(logs_dir, filename)
            if os.path.exists(path):
                suffix = 1
                while True:
                    candidate = os.path.join(logs_dir, f"switch_log_{stamp}_{suffix}.log")
                    if not os.path.exists(candidate):
                        path = candidate
                        filename = os.path.basename(candidate)
                        break
                    suffix += 1
            SwitchLogger._log_path = path
            SwitchLogger.log("session_start", extra={"file": filename})
            return path
        except Exception:
            print("[SwitchLogger] Failed to start session", file=sys.stderr)
            return None

    @staticmethod
    def _format_line(event: str, *, module: str | None = None, extra: dict | None = None) -> str:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        parts = [f"[{ts}]", event]
        if module:
            parts.append(f"module={module}")
        if extra:
            for k, v in extra.items():
                parts.append(f"{k}={v}")
        return " ".join(parts)

    @staticmethod
    def log(event: str, *, module: str | None = None, extra: dict | None = None) -> None:
        path = SwitchLogger._log_path
        if not path:
            return
        try:
            line = SwitchLogger._format_line(event, module=module, extra=extra)
            handle = SwitchLogger._writer(path)
            handle.write(line + "\n")
            handle.flush()  # a crash right after still leaves the line in the file
        except Exception:
            print("[SwitchLogger] write failed", file=sys.stderr)

    @staticmethod
    def _writer(path: str):
        """The open handle of `path`; a new path (a new session, or a test's file) gets a new handle."""
        if SwitchLogger._handle is None or SwitchLogger._handle_path != path:
            SwitchLogger.close()
            SwitchLogger._handle = open_private_log(path)
            SwitchLogger._handle_path = path
        return SwitchLogger._handle

    @staticmethod
    def close() -> None:
        """Close the log file; the next line opens it again."""
        handle, SwitchLogger._handle, SwitchLogger._handle_path = SwitchLogger._handle, None, None
        if handle is not None:
            try:
                handle.close()
            except OSError:
                print("[SwitchLogger] close failed", file=sys.stderr)


@contextmanager
def timed_step(step: str):
    """Logs how long one step took as plugin_run_step (finds slow spots in opening the plugin)."""
    started = time.monotonic()
    try:
        yield
    finally:
        SwitchLogger.log("plugin_run_step", extra={"step": step, "ms": round((time.monotonic() - started) * 1000)})
