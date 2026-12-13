"""Protected retained-report metadata, never a payload or reference-closure claim.

No raw content, filename, trace, screenshot or credentials are copied. The
bounded inventory observes file identity and classification, not content
integrity or all consumers. Legacy direct Playwright is not adopted.
"""
from __future__ import annotations

import os
from pathlib import Path
import stat
import time

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, identity, same_mount, stat_key, relative_dir
from dev_storage_receipts import atomic_record
from dev_storage_planning import now_utc

MAX_ENTRIES = 2048
MAX_DEPTH = 12
NAME = "p4-retained-report-observation.json"
VERSION = "pocketlab-lite.p4-retained-report-observation/v1"


def classify(parts):
    name = parts[-1].lower()
    if parts[0] == "diagnostics":
        return "failed_diagnostic"
    if name == "p4-projection.json":
        return "sanitized_projection_input"
    if name.endswith(".har"):
        return "har"
    if name.endswith((".webm", ".mp4")):
        return "video"
    if name.endswith((".png", ".jpeg", ".jpg", ".webp")):
        return "screenshot"
    if name.endswith(".zip"):
        return "potential_trace"
    if name.endswith(".xml"):
        return "junit_or_xml"
    if name.endswith(".json"):
        return "raw_json"
    if name.endswith(".html") or "html" in parts:
        return "raw_html_component"
    if name.endswith((".log", ".txt")):
        return "log_or_text"
    return "unknown_retained_component"


def observe(fd):
    deadline = time.monotonic() + 5
    rows, seen = [], set()
    count = 0

    def visit(parent, name, parts, depth):
        nonlocal count
        count += 1
        if count > MAX_ENTRIES or depth > MAX_DEPTH or time.monotonic() > deadline:
            raise p.PolicyError("P4_RETAINED_REPORT_OBSERVATION_LIMIT")
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        directory = stat.S_ISDIR(before.st_mode)
        if not directory and (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1):
            raise p.PolicyError("P4_RETAINED_REPORT_MEMBER_UNCERTAIN")
        flags = os.O_NOFOLLOW | os.O_CLOEXEC | (os.O_RDONLY | os.O_DIRECTORY if directory else os.O_PATH)
        member = os.open(name, flags, dir_fd=parent)
        try:
            same_mount(member, fd)
            info = os.fstat(member)
            if stat_key(info) != stat_key(before) or (info.st_dev, info.st_ino) in seen:
                raise p.PolicyError("P4_RETAINED_REPORT_MEMBER_CHANGED")
            seen.add((info.st_dev, info.st_ino))
            if directory:
                with os.scandir(member) as children:
                    for entry in children:
                        visit(member, entry.name, (*parts, entry.name), depth + 1)
            else:
                rows.append({"component_id": p.digest(parts), "classification": classify(parts),
                             "identity_digest": p.digest([identity(member), stat_key(info)]),
                             "apparent_bytes": info.st_size, "sensitivity": "protected"})
            if stat_key(info) != stat_key(os.fstat(member)) or stat_key(info) != stat_key(os.stat(name, dir_fd=parent, follow_symlinks=False)):
                raise p.PolicyError("P4_RETAINED_REPORT_MEMBER_CHANGED")
        finally:
            os.close(member)

    for name in ("reports", "diagnostics"):
        try:
            os.stat(name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            continue
        visit(fd, name, (name,), 0)
    return sorted(rows, key=lambda row: row["component_id"])


def publish(root, producer, run, terminal_digest, *, quiescence):
    from dev_storage_authority import run_id
    run_id(run)
    bases = {"browser-tests": ".pocketlab-dev/browser-runs",
             "pocketlab-lite.docs-playwright": ".pocketlab-dev/validation/docs-scratch/runs"}
    if producer not in bases or Path(root) != p.ROOT:
        raise p.PolicyError("P4_RETAINED_REPORT_PRODUCER_UNSUPPORTED")
    with absolute_dir(root) as repo, relative_dir(repo, bases[producer] + "/" + run) as fd:
        try:
            rows, state = observe(fd), "observed"
        except (OSError, ValueError):
            rows, state = [], "incomplete"
        value = {"schema_version": VERSION, "producer_id": producer, "run_id": run,
                 "root_identity": p.digest(identity(fd)), "terminal_digest": terminal_digest,
                 "observed_at": now_utc(), "state": state, "quiescence": quiescence,
                 "components": rows, "reference_complete": False, "execution_authorization": False}
        atomic_record(fd, NAME, value, schema="p4-retained-report-observation", limit=1024 * 1024)
        return p.digest(value)
