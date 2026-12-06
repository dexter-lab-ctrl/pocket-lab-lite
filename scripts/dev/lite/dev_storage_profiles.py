"""Code-owned P4 profile contracts and conservative shape preflight.

The larger profiles are implemented for isolated, code-generated fixtures only.
Real producer authority remains limited to completion summaries.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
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
    TREE: {"max_members": 768, "max_depth": 16, "max_path": 200,
           "max_file_bytes": 256 * MIB, "max_total_bytes": 2 * GIB,
           "max_inventory_bytes": 128 * 1024, "max_archive_bytes": 2 * GIB + 16 * MIB,
           "work_seconds": 600, "hash_seconds": 120, "execution_integrated": True},
    COMPRESSED: {"max_members": 1, "max_depth": 0, "max_path": 200,
                 "max_file_bytes": 4 * GIB, "max_total_bytes": 4 * GIB,
                 "max_inventory_bytes": 1024, "max_archive_bytes": 4 * GIB + 16 * MIB,
                 "work_seconds": 1800, "hash_seconds": 600, "execution_integrated": True},
}
SUMMARY_PRODUCERS = frozenset({"pocketlab-lite.docs-playwright", "browser-tests"})


def binding(profile_id):
    if profile_id not in PROFILES:
        raise p.PolicyError("P4_PROFILE_UNSUPPORTED")
    return {"profile_id": profile_id, "profile_digest": p.digest([profile_id, PROFILES[profile_id]])}


_ACTIVE = ContextVar("p4_operation_profile", default=None)
SYNTHETIC = "p3-qualification-fixture"


def limit(name, default):
    value = _ACTIVE.get()
    return PROFILES[value][name] if value is not None else default


def active():
    return _ACTIVE.get()


def owner_profile(producer, owner):
    if producer in SUMMARY_PRODUCERS:
        return SMALL
    if producer == SYNTHETIC:
        return {"profile-tree": TREE, "profile-compressed": COMPRESSED}.get(owner.get("kind"))
    raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")


@contextmanager
def scope(profile_id):
    if profile_id is not None and profile_id not in PROFILES:
        raise p.PolicyError("P4_PROFILE_UNSUPPORTED")
    token = _ACTIVE.set(profile_id)
    try:
        yield
    finally:
        _ACTIVE.reset(token)


def plan_profile(plan):
    value = plan.get("details", {}).get("profile")
    return value["profile_id"] if value else None


def select(producer, members, profile_id=None):
    # No caller-controlled profile or limit. Existing synthetic plans omit this
    # binding and retain their qualified P3 limits.
    if producer == SYNTHETIC:
        if profile_id is None:
            return None
        if profile_id == TREE and members[0]["type"] == "directory":
            return binding(TREE)
        if (profile_id == COMPRESSED and len(members) == 1
                and members[0]["type"] == "file" and members[0]["name"] == "payload.gz"):
            return binding(COMPRESSED)
        raise p.PolicyError("P4_PROFILE_SHAPE_UNSUPPORTED")
    if producer not in SUMMARY_PRODUCERS or profile_id not in {None, SMALL}:
        raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
    if (not isinstance(members, list) or len(members) != 1
            or members[0]["name"] != "summary.json" or members[0]["type"] != "file"
            or type(members[0]["size"]) is not int
            or not 0 < members[0]["size"] <= PROFILES[SMALL]["max_file_bytes"]
            or len(p.canonical(members)) > PROFILES[SMALL]["max_inventory_bytes"]):
        raise p.PolicyError("P4_PROFILE_SHAPE_UNSUPPORTED")
    return binding(SMALL)


def admit(producer, members, value):
    if select(producer, members, value.get("profile_id")) != value:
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
    if profile_id != SMALL:
        reasons.append("P4_PROFILE_SYNTHETIC_SCOPE_ONLY")
    return {**binding(profile_id), "estimated_peak_bytes": peak,
            "reasons": sorted(reasons), "execution_authorization": False}
