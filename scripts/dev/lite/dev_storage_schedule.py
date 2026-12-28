"""Explicit, optional user systemd one-shot scheduling; no daemon or activation."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess

from dev_storage_fs import absolute_dir, relative_dir, read_bounded
from dev_storage_policy import PolicyError
from dev_storage_receipts import atomic_bytes, exists, lock


_PATH_PATTERN = r"/[A-Za-z0-9_./ @+-]+"


def _path_arg(value):
    value = str(value)
    if not re.fullmatch(_PATH_PATTERN, value):
        raise PolicyError("P5_SCHEDULER_PATH_UNSUPPORTED")
    return value


def unit_arg(value):
    # Reject expansion, controls and unusual escapes, rather than shell quoting.
    return '"' + _path_arg(value) + '"'


def render(root, workspace):
    if not re.fullmatch(r"[a-f0-9]{64}", workspace):
        raise PolicyError("P5_SCHEDULER_IDENTITY_INVALID")
    root = Path(root)
    stem = "pocketlab-storage-" + workspace[:24]
    python = unit_arg(root / ".venv/bin/python")
    manager = unit_arg(root / "scripts/dev/lite/dev_storage_manager.py")
    service = (
        "[Unit]\nDescription=Pocket Lab Lite bounded Observe maintenance\n"
        "[Service]\nType=oneshot\nUMask=0077\nNice=10\n"
        # WorkingDirectory= consumes one path value directly.  Unlike
        # ExecStart=, quotes are not argument grouping here; systemd would
        # treat them as part of the path and reject the unit.
        "WorkingDirectory=" + _path_arg(root) + "\n"
        "ExecStart=" + python + " " + manager + " maintenance run --mode observe --trigger scheduled\n"
    )
    timer = (
        "[Unit]\nDescription=Pocket Lab Lite daily storage observation\n"
        "[Timer]\nOnCalendar=daily\nOnUnitActiveSec=24h\nPersistent=true\nAccuracySec=1min\n"
        "Unit=" + stem + ".service\n"
        "[Install]\nWantedBy=timers.target\n"
    )
    return stem, {stem + ".service": service.encode(), stem + ".timer": timer.encode()}


def systemctl(*args, timeout=15):
    try:
        result = subprocess.run(["/usr/bin/systemctl", "--user", *args],
                                capture_output=True, text=True, timeout=timeout, check=False)
        return result.returncode, result.stdout[:4096].strip()
    except (OSError, subprocess.TimeoutExpired):
        return 255, ""


def schedule(root, workspace, action, *, enabled, persist_enabled, command=systemctl):
    if action not in {"enable", "disable", "status"}:
        raise PolicyError("P5_SCHEDULER_ACTION_INVALID")
    stem, units = render(root, workspace)
    timer = stem + ".timer"
    available = command("show", "--property=Version", "--value")[0] == 0
    result = {"status": "deferred", "scheduler_available": available,
              "configured": enabled, "timer_enabled": None, "timer_active": None,
              "execution_authorization": False, "reason_codes": []}
    if action == "disable" and enabled:
        # Even without a running user manager, future invocations fail closed.
        persist_enabled(False)
        result["configured"] = False
    if not available:
        result["reason_codes"] = ["P5_SYSTEMD_UNAVAILABLE_USE_MANUAL_TASK"]
        return result
    if action == "status":
        code, state = command("is-enabled", timer)
        result["timer_enabled"] = code == 0 and state == "enabled"
        code, state = command("is-active", timer)
        result["timer_active"] = code == 0 and state == "active"
        result["status"] = "observed"
        return result
    if action == "enable":
        python = Path(root) / ".venv/bin/python"
        manager = Path(root) / "scripts/dev/lite/dev_storage_manager.py"
        if not python.is_file() or not os.access(python, os.X_OK) or not manager.is_file():
            raise PolicyError("P5_SCHEDULER_VENV_REQUIRED")
    home = Path.home()
    if os.environ.get("XDG_CONFIG_HOME", str(home / ".config")) != str(home / ".config"):
        raise PolicyError("P5_SCHEDULER_XDG_UNSUPPORTED")
    try:
        with absolute_dir(home) as home_fd, relative_dir(
                home_fd, ".config/systemd/user", create=action == "enable") as fd:
            info = os.fstat(fd)
            if info.st_uid != os.geteuid() or info.st_mode & 0o022:
                raise PolicyError("P5_SCHEDULER_DIRECTORY_UNSAFE")
            with lock(fd):
                for name, content in units.items():
                    if exists(fd, name):
                        if read_bounded(fd, name, 16384) != content:
                            raise PolicyError("P5_SCHEDULER_UNIT_CONFLICT")
                    elif action == "enable":
                        atomic_bytes(fd, name, content)
                    else:
                        result["reason_codes"] = ["P5_SCHEDULER_UNIT_ABSENT"]
                        return result
                if action == "enable":
                    persist_enabled(True)
                    if command("daemon-reload")[0] or command("enable", "--now", timer)[0]:
                        persist_enabled(False)
                        raise PolicyError("P5_SCHEDULER_ENABLE_FAILED")
                    result.update(configured=True, status="enabled")
                else:
                    # Stop the timer only; never stop an in-flight service.
                    if command("disable", "--now", timer)[0]:
                        raise PolicyError("P5_SCHEDULER_DISABLE_FAILED")
                    result.update(configured=False, status="disabled")
    except FileNotFoundError:
        if action != "disable":
            raise
        result["reason_codes"] = ["P5_SCHEDULER_UNIT_ABSENT"]
    return result
