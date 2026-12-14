"""Bounded stat-only accounting of fixed producer derivatives; no authority."""
from __future__ import annotations

import os
from pathlib import PurePosixPath
import stat
import time

import dev_storage_policy as p
from dev_storage_fs import identity, measure, relative_dir, require_private, stat_key
from dev_storage_receipts import record, lock
import dev_storage_profiles as profiles

OWNER_SCHEMAS = {
    "docs-summaries": "p4-summary-owner",
    "browser-summaries": "p4-summary-owner",
    "docs-report-trees": "p4-report-owner",
    "browser-report-trees": "p4-report-owner",
    "validation-summaries": "p4-component-owner",
    "controller-summaries": "p4-component-owner",
    "runtime-summaries": "p4-component-owner",
}


def derivative_measure(repo, workspace, row, namespace, deadline):
    """Measure exact fixed derivative members, never raw/historical data."""
    schema = OWNER_SCHEMAS.get(namespace)
    if (not schema or row["record_type"] != "exact"
            or row["existence"] != "present"
            or row["artifact_type"] != "regenerable_scratch"
            or row["lifecycle_state"] != "completed"
            or row["sensitivity"] != "routine"
            or time.monotonic() >= deadline):
        return None
    path = PurePosixPath(row["logical_path"])
    if path.name != ("report" if schema == "p4-report-owner" else "summary.json"):
        return None
    try:
        with relative_dir(repo, str(path.parent), private=True) as fd, lock(fd, shared=True, timeout=0):
            require_private(fd)
            owner = record(fd, "owner.json", schema, limit=256 * 1024)
            if (owner["workspace"] != workspace or owner["root_identity"] != p.digest(identity(fd))
                    or owner["run_id"] != row["producer_run_id"]
                    or owner["producer_id"] != row["producer_id"]
                    or owner["source_digest"] != row["source_identity"]):
                return None
            profile = profiles.owner_profile(owner["producer_id"], owner)
            if profile != (profiles.TREE if path.name == "report" else profiles.SMALL):
                return None
            before = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            if (before.st_uid != os.geteuid() or stat.S_IMODE(before.st_mode) & 0o077
                    or (path.name == "report" and not stat.S_ISDIR(before.st_mode))
                    or (path.name == "summary.json" and
                        (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1))):
                return None
            result = measure(repo, str(path), deadline=deadline)
            after = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            if not result["complete"] or stat_key(before) != stat_key(after) or time.monotonic() > deadline:
                return None
            return {"artifact_id": p.artifact_id(row), "path": str(path),
                    "identity": p.digest({"device": before.st_dev, "inode": before.st_ino,
                                          "mount": identity(fd)["mount"]}),
                    "allocated_bytes": result["allocated_bytes"],
                    "apparent_bytes": result["apparent_bytes"],
                    "observed_at": row["observed_at"]}
    except (OSError, p.PolicyError, KeyError, TypeError, ValueError):
        return None


def disjoint_allocations(rows):
    """Exclude overlapping roots and inode aliases; lower bound only."""
    rows = list(rows)
    conflicts = set()
    for i, left in enumerate(rows):
        for j in range(i + 1, len(rows)):
            right = rows[j]
            a, b = left["path"].casefold(), right["path"].casefold()
            if (left["identity"] == right["identity"] or p.within(a, b) or p.within(b, a)):
                conflicts.update((i, j))
    selected = [row for i, row in enumerate(rows) if i not in conflicts]
    return selected, len(conflicts)


def reduce_allocations(rows):
    selected, excluded = disjoint_allocations(rows)
    return {"measured_records": len(selected), "excluded_records": excluded,
            "allocated_bytes": sum(row["allocated_bytes"] for row in selected) if selected else None,
            "complete": False, "execution_authorization": False}
