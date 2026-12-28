"""Optional Observe-only projection. Never read by admission or accounting."""
from datetime import timedelta
import os
import re

import dev_storage_policy as p
from dev_storage_fs import relative_dir, require_private
from dev_storage_inventory import NAMESPACES
from dev_storage_receipts import exists, record

DIRECTORY = ".pocketlab-dev/storage-insights"
SLOT = "observations.json"
VERSION = "storage-observations/v1"
MAX_ROWS = 84
LIMIT = 128 * 1024
DAYS = 7


def compact(summary, elapsed_ms=None, cpu_ms=None):
    accounting = summary.get("accounting") or {}
    capacity = summary.get("capacity") or {}
    complete = (accounting.get("complete") is True and accounting.get("coverage") == "complete"
                and accounting.get("ledger_backend") == "sqlite"
                and summary["managed_allocated_bytes"] == summary["managed_observed_bytes"])
    return {
        **{key: summary[key] for key in ("run_id", "workspace", "source", "observed_at",
                                        "policy_digest", "config_digest", "trigger", "status")},
        "platform": capacity.get("platform", "unsupported"),
        "source_bytes": (capacity.get("source") or {}).get("free_bytes"),
        "guest_bytes": (capacity.get("guest") or {}).get("free_bytes"),
        "physical_bytes": (capacity.get("physical_host") or {}).get("free_bytes"),
        "managed_bytes": summary["managed_allocated_bytes"] if complete else None,
        "coverage": accounting.get("coverage", "unknown"),
        "unresolved": sorted(name for name, state in accounting.get("namespace_states", {}).items()
                             if state != "enumerated"),
        "protected": summary["counts"].get("protected", 0),
        "protected_lower_bound": accounting.get("verified_protected_lower_bound"),
        "elapsed_ms": elapsed_ms, "cpu_ms": cpu_ms,
    }


def valid(row, workspace):
    fields = {"source", "trigger", "status", "platform", "observed_at", "unresolved", "coverage"}
    numbers = {"source_bytes", "guest_bytes", "physical_bytes", "managed_bytes",
               "protected_lower_bound", "elapsed_ms", "cpu_ms", "protected"}
    identities = {"run_id": 32, "workspace": 64, "policy_digest": 64, "config_digest": 64}
    if not isinstance(row, dict) or set(row) != fields | numbers | identities.keys():
        return False
    scopes = row["unresolved"]
    return (row["workspace"] == workspace and p.utc(row["observed_at"]) == row["observed_at"]
            and all(re.fullmatch("[a-f0-9]{%d}" % length, row[key]) for key, length in identities.items())
            and isinstance(row["source"], dict) and set(row["source"]) == {"tree", "head"}
            and all(re.fullmatch("[a-f0-9]{40,64}", x) for x in row["source"].values())
            and row["trigger"] in {"manual", "scheduled"}
            and row["platform"] in {"linux", "wsl2", "unsupported"}
            and row["status"] in {"no_work", "deferred", "pending_approval", "blocked", "recovery_required"}
            and row["coverage"] in {"unknown", "complete", "stale", "partial", "invalidated"}
            and isinstance(scopes, list) and scopes == sorted(set(scopes)) and set(scopes) <= NAMESPACES.keys()
            and (row["managed_bytes"] is None or (row["coverage"] == "complete" and not scopes))
            and all(row[key] is None or type(row[key]) is int and 0 <= row[key] < 2**63 for key in numbers)
            and row["protected"] is not None and row["protected"] <= 100)


def envelope(rows):
    return {"version": VERSION, "rows": rows, "digest": p.digest(rows)}


def read(fd, workspace):
    if not exists(fd, SLOT):
        return []
    value = record(fd, SLOT, limit=LIMIT)
    rows = value.get("rows")
    if (not isinstance(rows, list) or len(rows) > MAX_ROWS or value != envelope(rows)
            or not all(valid(row, workspace) for row in rows)
            or len({row["run_id"] for row in rows}) != len(rows)):
        raise ValueError("Invalid observation cache")
    return rows


def retain(rows, latest):
    if not valid(latest, latest["workspace"]):
        raise ValueError("Invalid sample")
    end = p.instant(latest["observed_at"])
    by_run = {row["run_id"]: row for row in rows
              if row["workspace"] == latest["workspace"]
              and end - timedelta(days=DAYS) <= p.instant(row["observed_at"]) <= end}
    by_run[latest["run_id"]] = latest
    rows = sorted(by_run.values(), key=lambda row: p.instant(row["observed_at"]))[-MAX_ROWS:]
    while rows and len(p.canonical(envelope(rows))) + 1 > LIMIT:
        rows.pop(0)
    if not rows:
        raise ValueError("Sample exceeds cache budget")
    return rows


def publish(root, repo, summary, elapsed_ms, cpu_ms):
    """Called after SQLite commit under P5's lease, in a separate sibling directory."""
    from dev_storage_authority import reject_tracked
    from dev_storage_maintenance import _derived_temp
    reject_tracked(root / DIRECTORY)
    with relative_dir(repo, DIRECTORY, create=True) as fd:
        require_private(fd)
        rows = retain(read(fd, summary["workspace"]), compact(summary, elapsed_ms, cpu_ms))
        raw = p.canonical(envelope(rows)) + b"\n"
        # One fixed staging name bounds interrupted writes. Never adopt or
        # delete an uncertain file. A failed publication cannot affect SQLite.
        temp = ".next-" + SLOT
        out = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        with os.fdopen(out, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        _derived_temp(fd, temp)
        os.replace(temp, SLOT, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    return rows
