"""Bounded managed browser child-session evidence; never grants mutation authority.

A Linux session observation is not a containment guarantee for processes that
escape the session. Raw reports and external readers therefore remain protected.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import signal
import subprocess
import time

import dev_storage_policy as p
from dev_storage_fs import absolute_dir
from dev_storage_planning import now_utc
from dev_storage_receipts import atomic_record, record

VERSION = "pocketlab-lite.p4-child-session/v1"
START = "child-session-start.json"
END = "child-session-terminal.json"
MAX_PROCESSES = 32768
MAX_WAIT = 1800


def process(pid):
    try:
        with open("/proc/" + str(pid) + "/stat", "rb") as stream:
            raw = stream.read(8193)
    except FileNotFoundError:
        return None
    if len(raw) > 8192:
        raise p.PolicyError("P4_CHILD_PROCESS_IDENTITY_LIMIT")
    try:
        fields = raw.rsplit(b")", 1)[1].split()
        state, group, session, ticks = fields[0], int(fields[2]), int(fields[3]), int(fields[19])
        return {"pid": pid, "group": group, "session": session, "start_ticks": ticks,
                "zombie": state == b"Z"}
    except (IndexError, ValueError) as exc:
        raise p.PolicyError("P4_CHILD_PROCESS_IDENTITY_UNCERTAIN") from exc


def boot_identity():
    with open("/proc/sys/kernel/random/boot_id", "r", encoding="ascii") as stream:
        value = stream.read(128).strip()
    if not re.fullmatch(r"[a-f0-9-]{36}", value):
        raise p.PolicyError("P4_CHILD_BOOT_IDENTITY_UNCERTAIN")
    return p.digest(value)


def observe_session(start):
    if boot_identity() != start["boot"]:
        raise p.PolicyError("P4_CHILD_BOOT_CHANGED")
    leader = process(start["pid"])
    if leader is not None and leader["start_ticks"] != start["start_ticks"]:
        raise p.PolicyError("P4_CHILD_PID_REUSED")
    count = 0
    scanned = 0
    deadline = time.monotonic() + 5
    with os.scandir("/proc") as entries:
        for entry in entries:
            if not entry.name.isdecimal():
                continue
            scanned += 1
            if scanned > MAX_PROCESSES or time.monotonic() > deadline:
                raise p.PolicyError("P4_CHILD_PROCESS_SCAN_LIMIT")
            row = process(int(entry.name))
            if row is not None and row["session"] == start["pid"] and not row["zombie"]:
                count += 1
    leader = process(start["pid"])
    if leader is not None and (leader["start_ticks"] != start["start_ticks"] or not leader["zombie"]):
        raise p.PolicyError("P4_CHILD_SESSION_UNCERTAIN")
    return count


def run_child(owned, result, argv, *, cwd, env):
    """Actual producer launcher: immutable start/terminal evidence around Popen."""
    with absolute_dir(owned) as fd:
        child = subprocess.Popen(argv, cwd=cwd, env=env, start_new_session=True)
        start = None
        code = None
        state, remaining = "unresolved", None
        try:
            identity = process(child.pid)
            if identity is None or identity["group"] != child.pid or identity["session"] != child.pid:
                raise p.PolicyError("P4_CHILD_PROCESS_IDENTITY_UNCERTAIN")
            start = {"schema_version": VERSION, "record_type": "start", "run_id": owned.name,
                     "pid": child.pid, "start_ticks": identity["start_ticks"],
                     "boot": boot_identity(), "at": now_utc()}
            atomic_record(fd, START, start, schema="p4-child-session")
            code = child.wait(timeout=MAX_WAIT)
            remaining = observe_session(start)
            state = "session_quiescent" if remaining == 0 else "session_active"
        finally:
            if child.poll() is None and start is not None:
                try:
                    current = process(child.pid)
                    if current and current["start_ticks"] == start["start_ticks"] and current["group"] == child.pid:
                        os.killpg(child.pid, signal.SIGTERM)
                        child.wait(timeout=5)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    pass
            # Even a successful wait is insufficient if process inspection failed.
            if start is not None:
                terminal = {"schema_version": VERSION, "record_type": "terminal",
                            "run_id": owned.name, "start_digest": p.digest(start),
                            "at": now_utc(), "exit_code": code, "state": state,
                            "remaining": remaining, "reference_complete": False}
                atomic_record(fd, END, terminal, schema="p4-child-session")
                result["child_terminal_digest"] = p.digest(terminal)
            result["exit_code"] = code
        return code


def verified_terminal(fd, run, expected_digest):
    start = record(fd, START, "p4-child-session")
    end = record(fd, END, "p4-child-session")
    if (start["record_type"] != "start" or end["record_type"] != "terminal"
            or start["run_id"] != run or end["run_id"] != run
            or end["start_digest"] != p.digest(start) or p.digest(end) != expected_digest
            or p.instant(end["at"]) < p.instant(start["at"])
            or end["state"] != "session_quiescent" or end["remaining"] != 0 or end["exit_code"] != 0):
        raise p.PolicyError("P4_CHILD_SESSION_NOT_QUIESCENT")
    return end
