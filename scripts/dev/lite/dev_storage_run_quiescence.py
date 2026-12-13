"""Additional bounded, fail-closed process-reference guard for owned Dev-PC runs.

This does not establish global reader closure, kill processes, or grant
storage execution authority. It complements producer service shutdown.
"""
import os
from pathlib import Path
import re
import time

from dev_storage_child_session import boot_identity, process
from dev_storage_fs import absolute_dir, identity, require_private
import dev_storage_policy as p

MAX_PROCESSES = 32768
MAX_FDS = 65536
MAX_BYTES = 2 * 1024 * 1024
MAX_SECONDS = 8


def references(value, root):
    if isinstance(value, str):
        value = os.fsencode(value)
    base = os.fsencode(root)
    value = value.removesuffix(b" (deleted)")
    return value == base or value.startswith(base + b"/")


def bounded(path, limit=MAX_BYTES):
    with path.open("rb") as stream:
        value = stream.read(limit + 1)
    if len(value) > limit:
        raise p.PolicyError("P4_RUN_PROCESS_SCAN_LIMIT")
    return value


def scan(root, run, deadline):
    scanned = descriptors = 0
    marker = b"POCKETLAB_QUALIFICATION_RUN_ID=" + run.encode("ascii")
    uid = os.geteuid()
    with os.scandir("/proc") as entries:
        for entry in entries:
            if not entry.name.isdecimal() or int(entry.name) == os.getpid():
                continue
            scanned += 1
            if scanned > MAX_PROCESSES or time.monotonic() >= deadline:
                raise p.PolicyError("P4_RUN_PROCESS_SCAN_LIMIT")
            pid = int(entry.name)
            path = Path(entry.path)
            try:
                before = process(pid)
                if before is None or before["zombie"] or path.stat().st_uid != uid:
                    continue
                # Do not emit or persist process environment, command, maps,
                # descriptor paths or raw process identities.
                if marker in bounded(path / "environ").split(b"\0"):
                    raise p.PolicyError("P4_RUN_PROCESS_REFERENCE_PRESENT")
                for name in ("cwd", "root", "exe"):
                    if references(os.readlink(path / name), root):
                        raise p.PolicyError("P4_RUN_PROCESS_REFERENCE_PRESENT")
                with os.scandir(path / "fd") as handles:
                    for handle in handles:
                        descriptors += 1
                        if descriptors > MAX_FDS or time.monotonic() >= deadline:
                            raise p.PolicyError("P4_RUN_PROCESS_SCAN_LIMIT")
                        try:
                            if references(os.readlink(handle.path), root):
                                raise p.PolicyError("P4_RUN_PROCESS_REFERENCE_PRESENT")
                        except FileNotFoundError:
                            continue
                for line in bounded(path / "maps").splitlines():
                    fields = line.split(maxsplit=5)
                    if len(fields) == 6 and references(fields[5], root):
                        raise p.PolicyError("P4_RUN_PROCESS_REFERENCE_PRESENT")
                after = process(pid)
                if after is not None and after["start_ticks"] != before["start_ticks"]:
                    raise p.PolicyError("P4_RUN_PROCESS_IDENTITY_CHANGED")
            except FileNotFoundError:
                if process(pid) is not None:
                    raise p.PolicyError("P4_RUN_PROCESS_OBSERVATION_UNCERTAIN")
            except PermissionError:
                if process(pid) is not None:
                    raise p.PolicyError("P4_RUN_PROCESS_OBSERVATION_UNCERTAIN")
    return scanned, descriptors


def observe(root, run):
    root = Path(root)
    if not re.fullmatch(r"[a-f0-9]{24}", run) or root.resolve() != root:
        raise p.PolicyError("P4_RUN_PROCESS_SCOPE_INVALID")
    boot = boot_identity()
    deadline = time.monotonic() + MAX_SECONDS
    with absolute_dir(root) as fd:
        require_private(fd)
        exact = identity(fd)
        first = scan(root, run, deadline)
        second = scan(root, run, deadline)
        with absolute_dir(root) as current:
            if identity(current) != exact or boot_identity() != boot:
                raise p.PolicyError("P4_RUN_PROCESS_SCOPE_CHANGED")
    return {"schema_version": "pocketlab-lite.p4-run-quiescence/v1",
            "run_id": run, "root_identity": p.digest(exact), "boot_identity": boot,
            "same_uid_samples": 2, "process_entries_examined": sum((first[0], second[0])),
            "descriptor_entries_examined": sum((first[1], second[1])),
            "observed_root_references": False, "reference_complete": False,
            "execution_authorization": False}


def guarded(root, run):
    try:
        return observe(root, run)
    except (OSError, ValueError, TypeError, KeyError):
        return None
