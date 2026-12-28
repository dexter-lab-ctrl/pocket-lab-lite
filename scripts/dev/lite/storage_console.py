"""Short-lived, fixed-route navigation for the development storage CLI."""
from __future__ import annotations

import argparse
import json
import os
import sys

from storage_terminal import View, flags, task_args, terminal
from storage_views import answer

MENU = (
    "Storage overview (cached)", "Maintenance preview", "Run Observe (writes observation evidence only)",
    "Artifact inventory", "Producer measurements", "Recovery status", "Workspace coordination",
    "Scheduler status", "Operation history", "Help and task reference (search)", "Seven-day insights",
    "Storage Doctor", "Producer preflight (advisory)", "Storage Watch alerts", "Notification status",
)


def schedule_details(view, root, *, command=None):
    """Optional human-only systemd observations, after the maintenance lock."""
    try:
        from dev_storage_schedule import render, systemctl
        stem, _ = render(root, view.context["workspace"])
        details = {}
        for suffix, keys in ((".timer", ("LastTriggerUSec", "NextElapseUSecRealtime")),
                             (".service", ("ActiveState", "ExecMainStartTimestamp", "Result"))):
            code, raw = (command or systemctl)("show", stem + suffix, "--property=" + ",".join(keys + ("LoadState",)))
            if code:
                continue
            pairs = dict(line.split("=", 1) for line in raw.splitlines() if "=" in line)
            if pairs.get("LoadState") != "loaded":
                continue
            for key in keys:
                value = pairs.get(key)
                if key == "LastTriggerUSec" and value == "0":
                    details[key] = "Never triggered (loaded timer)"
                elif value and value not in ("n/a", "0", "infinity"):
                    details[key] = value
        view.context["timing"] = details
    except Exception:
        pass


def choose(view, choices=MENU):
    for index, name in enumerate(choices, 1):
        view.line(f"  {index:02}  {name}")
    if not view.interactive:
        return "q"
    if os.name != "posix" or not view.rich:
        return answer("Number or Q to quit > ").lower()
    try:
        import select
        import termios
        import tty
        fd = sys.stdin.fileno()
        original = termios.tcgetattr(fd)
    except (ImportError, OSError, ValueError):
        return answer("Number or Q to quit > ").lower()
    index = 0
    digits = ""
    view.line("  Up/down or number, Enter selects, Q exits. Selected 01", "info")
    try:
        tty.setcbreak(fd)
        while True:
            key = os.read(fd, 1)
            if key in (b"", b"q", b"Q", b"b", b"B", b"\x04"):
                return "q"
            if key in (b"\r", b"\n"):
                return digits or str(index+1)
            if key == b"\x1b":
                seq = b""
                for _ in range(2):
                    if select.select([fd], [], [], 0.12)[0]:
                        seq += os.read(fd, 1)
                if seq not in (b"[A", b"[B"):
                    continue
                digits = ""
                index = (index + (1 if seq == b"[B" else -1)) % len(choices)
            elif key.isdigit():
                digits = (digits + key.decode())[-2:]
                if 1 <= int(digits) <= len(choices):
                    index = int(digits)-1
            elif key in (b"\x7f", b"\x08"):
                digits = ""
            else:
                continue
            view.line(f"  > {digits or index+1}  {choices[index]}", "info")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, original)


def route(key, fmt, view):
    # No shell and no free-form command line. Only Observe can refresh evidence.
    from dev_storage_manager import main as manager
    display = ["--format", fmt]
    if key in (14, 15):
        from storage_watch_cli import main
        return main(["alerts", *display, "--interactive"] if key == 14 else ["status", *display])
    if key in (10, 11, 12, 13):
        from storage_productivity import main, producers
        if key == 10:
            query = answer("Task, producer, category or code (Enter for all, Q back) > ")
            if query.lower() == "q":
                return 0
            if len(query) > 80 or not query.isprintable():
                view.line("Use up to 80 printable characters.", "warn")
                return 2
            return main(["help", *display, "--search=" + query])
        if key == 13:
            names = sorted(producers())
            for number, name in enumerate(names, 1):
                view.line(f"  {number}  {name}")
            selected = answer("Producer number or Enter to return > ")
            if selected not in {str(n) for n in range(1, len(names) + 1)}:
                return 0
            return main(["preflight", "--producer", names[int(selected) - 1], *display])
        return main(["insights" if key == 11 else "doctor", *display])
    if key == 3:
        view.line("Refresh observation evidence now. No lifecycle effects.")
        if answer("Type observe to run once, or Enter to go back > ") != "observe":
            return 0
        return manager(["maintenance", "run", "--mode", "observe", *display])
    if key in (5, 6, 7):
        if key == 5:
            from dev_storage_r02_measurement import main
        elif key == 6:
            from dev_storage_p5_recovery import main
        else:
            from dev_storage_r04_coordination import main
        return main(["status", *display])
    routes = {1: ["maintenance", "status"], 2: ["maintenance", "preview"],
              4: ["inventory"], 8: ["maintenance", "schedule-status"], 9: ["history"]}
    if key in routes:
        return manager([*routes[key], *display, "--interactive"])
    return 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    flags(parser)
    selected, _ = task_args(argv)
    args = parser.parse_args(selected)
    if args.format == "json":
        print(json.dumps({"commands": MENU, "execution_authorization": False}, sort_keys=True))
        return 0
    fmt = args.format or "rich"
    view = View(fmt, interactive=True)
    last = 0
    try:
        while True:
            view.heading("Pocket Lab Lite | Storage console")
            view.line("  Local Dev/Test | Browse results only. Observe requires explicit selection.")
            key = choose(view)
            if key in {"q", "b"}:
                return last
            if not key.isascii() or not key.isdigit() or not 1 <= int(key) <= len(MENU):
                view.line(f"  Choose 01 through {len(MENU)}.", "warn")
                continue
            try:
                last = route(int(key), fmt, view)
            except SystemExit as exc:
                last = exc.code if isinstance(exc.code, int) else 2
            if last:
                view.field("Command exit", last, "warn")
    except (KeyboardInterrupt, EOFError):
        return 130
