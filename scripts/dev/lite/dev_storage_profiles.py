"""Code-owned P4 profile contracts and conservative shape preflight.

Only the small completion-summary profile is wired to real authority. The larger
profiles are preflight contracts; they do not relax the P3 executor's limits.
"""
from __future__ import annotations

import dev_storage_policy as p

MIB = 1024**2
GIB = 1024**3
SMALL = "p4-small-completion-summary/v1"
TREE = "p4-generated-tree/v1"
COMPRESSED = "p4-large-compressed-file/v1"
PROFILES = {
    SMALL: {"max_members": 1, "max_depth": 0, "max_path": 200,
            "max_file_bytes": 4096, "max_total_bytes": 4096,
            "max_inventory_bytes": 1024, "max_archive_bytes": 2 * MIB,
            "work_seconds": 120, "hash_seconds": 30, "execution_integrated": True},
    TREE: {"max_members": 1024, "max_depth": 16, "max_path": 200,
           "max_file_bytes": 256 * MIB, "max_total_bytes": 2 * GIB,
           "max_inventory_bytes": 192 * 1024, "max_archive_bytes": 2 * GIB + 16 * MIB,
           "work_seconds": 600, "hash_seconds": 120, "execution_integrated": False},
    COMPRESSED: {"max_members": 1, "max_depth": 0, "max_path": 200,
                 "max_file_bytes": 16 * GIB, "max_total_bytes": 16 * GIB,
                 "max_inventory_bytes": 1024, "max_archive_bytes": 16 * GIB + 16 * MIB,
                 "work_seconds": 1800, "hash_seconds": 600, "execution_integrated": False},
}
SUMMARY_PRODUCERS = frozenset({"pocketlab-lite.docs-playwright", "browser-tests"})


def binding(profile_id):
    if profile_id not in PROFILES:
        raise p.PolicyError("P4_PROFILE_UNSUPPORTED")
    return {"profile_id": profile_id, "profile_digest": p.digest([profile_id, PROFILES[profile_id]])}


def select(producer, members):
    # No caller-controlled profile or limit. Existing synthetic plans omit this
    # binding and retain their qualified P3 limits.
    if producer not in SUMMARY_PRODUCERS:
        raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
    if (not isinstance(members, list) or len(members) != 1
            or members[0]["name"] != "summary.json" or members[0]["type"] != "file"
            or type(members[0]["size"]) is not int
            or not 0 < members[0]["size"] <= PROFILES[SMALL]["max_file_bytes"]
            or len(p.canonical(members)) > PROFILES[SMALL]["max_inventory_bytes"]):
        raise p.PolicyError("P4_PROFILE_SHAPE_UNSUPPORTED")
    return binding(SMALL)


def admit(producer, members, value):
    if select(producer, members) != value:
        raise p.PolicyError("P4_PROFILE_CHANGED")


def preflight(profile_id, *, member_count, largest_file, total_bytes, inventory_bytes, depth, path_length):
    """Pure arithmetic, no payload reads and no qualification claim."""
    profile = PROFILES.get(profile_id)
    if profile is None:
        raise p.PolicyError("P4_PROFILE_UNSUPPORTED")
    fields = ((member_count, "max_members"), (largest_file, "max_file_bytes"),
              (total_bytes, "max_total_bytes"), (inventory_bytes, "max_inventory_bytes"),
              (depth, "max_depth"), (path_length, "max_path"))
    if any(type(value) is not int or value < 0 for value, _ in fields) or member_count < 1 or path_length < 1 or largest_file > total_bytes:
        raise p.PolicyError("P4_PROFILE_SHAPE_INVALID")
    reasons = ["P4_PROFILE_" + name.upper() for value, name in fields if value > profile[name]]
    # Conservative allocation estimate; no assumed compression benefit.
    peak = total_bytes + member_count * 4096 + MIB
    if peak > profile["max_archive_bytes"]:
        reasons.append("P4_PROFILE_ARCHIVE_LIMIT")
    if not profile["execution_integrated"]:
        reasons.append("P4_PROFILE_EXECUTOR_INTEGRATION_REQUIRED")
    return {**binding(profile_id), "estimated_peak_bytes": peak,
            "reasons": sorted(reasons), "execution_authorization": False}
