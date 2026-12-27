"""Bounded managed browser child-session evidence; never grants mutation authority.

A dedicated Linux subreaper supervises the producer process tree, including
orphaned descendants that create new sessions. A missing drain proof never
grants authority. External readers and raw reports remain protected.
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

import dev_storage_policy as p
from dev_storage_fs import absolute_dir
from dev_storage_planning import now_utc
from dev_storage_receipts import atomic_record, record

LEGACY_VERSION = "pocketlab-lite.p4-child-session/v1"
VERSION = "pocketlab-lite.p4-child-session/v2"
_DRAIN_PROOF = b"p4-subreaper-drained-v1"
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


def _supervise(gate_fd, proof_fd, argv):
    """Private subprocess entry point; only its own descendants are reaped."""
    try:
        if not sys.platform.startswith("linux") or not argv:
            return 125
        libc = ctypes.CDLL(None, use_errno=True)
        # PR_SET_CHILD_SUBREAPER, inherited by neither unrelated processes nor
        # callers; orphaned descendants (even after setsid) reparent here.
        if libc.prctl(36, 1, 0, 0, 0) != 0:
            return 125
        if os.read(gate_fd, 1) != b"S":
            return 125
        os.close(gate_fd)
        gate_fd = -1
        child = subprocess.Popen(argv, close_fds=True)
        code = child.wait()
        # waitpid(-1) is scoped to this dedicated supervisor's children.
        # ECHILD proves the tree is drained; parent success alone does not.
        while True:
            try:
                os.waitpid(-1, 0)
            except InterruptedError:
                continue
            except ChildProcessError:
                break
        if os.write(proof_fd, _DRAIN_PROOF) != len(_DRAIN_PROOF):
            return 125
        return code if code >= 0 else 128 + -code
    finally:
        if gate_fd >= 0:
            os.close(gate_fd)
        os.close(proof_fd)


def run_child(owned, result, argv, *, cwd, env, on_start=None, native_to_stderr=False):
    """Immutable start/terminal evidence around an isolated subreaper."""
    with absolute_dir(owned) as fd:
        gate_read, gate_write = os.pipe()
        proof_read, proof_write = os.pipe()
        child = None
        start = None
        code = None
        state, remaining = "unresolved", None
        try:
            try:
                child = subprocess.Popen(
                    [sys.executable, str(Path(__file__).resolve()), "--supervise",
                     str(gate_read), str(proof_write), *argv],
                    cwd=cwd, env=env, start_new_session=True,
                    stdout=sys.stderr if native_to_stderr else None,
                    pass_fds=(gate_read, proof_write))
            finally:
                os.close(gate_read)
                os.close(proof_write)
            identity = process(child.pid)
            if identity is None or identity["group"] != child.pid or identity["session"] != child.pid:
                raise p.PolicyError("P4_CHILD_PROCESS_IDENTITY_UNCERTAIN")
            start = {"schema_version": VERSION, "record_type": "start", "run_id": owned.name,
                     "pid": child.pid, "start_ticks": identity["start_ticks"],
                     "boot": boot_identity(), "at": now_utc()}
            atomic_record(fd, START, start, schema="p4-child-session")
            if on_start is not None:
                on_start(child)
            os.write(gate_write, b"S")
            os.close(gate_write)
            gate_write = -1
            code = child.wait(timeout=MAX_WAIT)
            os.set_blocking(proof_read, False)
            proof = os.read(proof_read, len(_DRAIN_PROOF) + 1)
            if proof == _DRAIN_PROOF:
                remaining = observe_session(start)
                state = "contained_quiescent" if remaining == 0 else "session_active"
        finally:
            if gate_write >= 0:
                os.close(gate_write)
            os.close(proof_read)
            if child is not None and child.poll() is None and start is not None:
                try:
                    current = process(child.pid)
                    if current and current["start_ticks"] == start["start_ticks"] and current["group"] == child.pid:
                        os.killpg(child.pid, signal.SIGTERM)
                        child.wait(timeout=5)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    pass
            # A timeout or missing proof remains unresolved, even if the
            # supervisor later exits. Detached survivors are never guessed at.
            if start is not None:
                terminal = {"schema_version": VERSION, "record_type": "terminal",
                            "run_id": owned.name, "start_digest": p.digest(start),
                            "at": now_utc(), "exit_code": code, "state": state,
                            "remaining": remaining, "reference_complete": False}
                atomic_record(fd, END, terminal, schema="p4-child-session")
                result["child_terminal_digest"] = p.digest(terminal)
            result["exit_code"] = code
        return code


def verified_drain(fd, run, expected_digest):
    start = record(fd, START, "p4-child-session")
    end = record(fd, END, "p4-child-session")
    if (start["schema_version"] != VERSION or end["schema_version"] != VERSION
            or start["record_type"] != "start" or end["record_type"] != "terminal"
            or start["run_id"] != run or end["run_id"] != run
            or end["start_digest"] != p.digest(start) or p.digest(end) != expected_digest
            or p.instant(end["at"]) < p.instant(start["at"])
            or end["state"] != "contained_quiescent" or end["remaining"] != 0 or type(end["exit_code"]) is not int):
        raise p.PolicyError("P4_CHILD_SESSION_NOT_QUIESCENT")
    return end


def verified_terminal(fd, run, expected_digest):
    end = verified_drain(fd, run, expected_digest)
    if end["exit_code"] != 0:
        raise p.PolicyError("P4_CHILD_SESSION_NOT_QUIESCENT")
    return end


if __name__ == "__main__":
    if len(sys.argv) < 5 or sys.argv[1] != "--supervise":
        raise SystemExit(125)
    raise SystemExit(_supervise(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]))
