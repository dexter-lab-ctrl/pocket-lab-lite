"""Code-owned P4 profile contracts and conservative shape preflight.

The tree profile also admits the exact sanitized report derivative shape.
Managed compressed packages use a distinct copy-only profile.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import re
import dev_storage_policy as p

MIB = 1024**2
GIB = 1024**3
SMALL = "p4-small-completion-summary/v1"
TREE = "p4-generated-tree/v1"
COMPRESSED = "p4-large-compressed-file/v1"
PACKAGE = "p4-managed-compressed-package/v1"
PACKAGE_CLASS = "developer-source-package"
CACHE = "p4-managed-cache-payload/v1"
CACHE_CLASS = "managed-cache-generation-payload"
PROFILES = {
    CACHE: {"max_members": 513, "max_depth": 1, "max_path": 200,
            "max_file_bytes": 256 * MIB, "max_total_bytes": 2 * GIB,
            "max_inventory_bytes": 128 * 1024, "max_archive_bytes": 2 * GIB + 16 * MIB,
            "work_seconds": 900, "hash_seconds": 120, "execution_integrated": True},
    PACKAGE: {"max_members": 1, "max_depth": 0, "max_path": 200,
              "max_file_bytes": 4 * GIB, "max_total_bytes": 4 * GIB,
              "max_inventory_bytes": 1024, "max_archive_bytes": 4 * GIB + 16 * MIB,
              "work_seconds": 1800, "hash_seconds": 600, "execution_integrated": True},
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
COMPONENTS = {
    "security-assurance": ("sanitized-validation-summary", ".pocketlab-dev/validation/p4-validation-summaries", ".pocketlab-dev/validation/p4-receipts"),
    "qualification-controller": ("controller-cleanup-summary", ".pocketlab-dev/qualification-components/summaries", ".pocketlab-dev/qualification-components/sources"),
    "coordinated-runtime": ("runtime-cleanup-summary", ".pocketlab-dev/validation/coordinated-runtime/p4-summaries", ".pocketlab-dev/validation/coordinated-runtime/runs"),
}


REAL_PRODUCERS = SUMMARY_PRODUCERS | frozenset(COMPONENTS) | {"source-packaging", "developer-tool-cache"}


def classes_for(producer):
    if producer == "developer-tool-cache":
        return {CACHE_CLASS}
    if producer == "source-packaging":
        return {PACKAGE_CLASS}
    if producer in SUMMARY_PRODUCERS:
        return {"deterministic-completion-summary", "sanitized-test-report-tree"}
    if producer in COMPONENTS:
        return {COMPONENTS[producer][0]}
    return set()


def profile_for_class(producer, artifact_class):
    """The exact real-producer class/profile pair; never a capability grant."""
    if artifact_class not in classes_for(producer):
        raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
    if artifact_class == CACHE_CLASS:
        return CACHE
    if artifact_class == PACKAGE_CLASS:
        return PACKAGE
    if artifact_class == "sanitized-test-report-tree":
        return TREE
    return SMALL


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
    if producer == "developer-tool-cache":
        if owner.get("artifact_class") != CACHE_CLASS or owner.get("profile") != CACHE:
            raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
        return CACHE
    if producer == "source-packaging":
        if owner.get("artifact_class") != PACKAGE_CLASS or owner.get("profile") != PACKAGE:
            raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
        return PACKAGE
    if producer in SUMMARY_PRODUCERS:
        profile = owner.get("profile")
        expected_class = {SMALL: "deterministic-completion-summary",
                          TREE: "sanitized-test-report-tree"}.get(profile)
        if (expected_class is None
                or owner.get("artifact_class", expected_class) != expected_class):
            raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
        return profile
    if producer in COMPONENTS:
        if owner.get("profile") != SMALL or owner.get("artifact_class") != COMPONENTS[producer][0]:
            raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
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
    if producer == "developer-tool-cache":
        if (profile_id != CACHE or not isinstance(members, list) or not 2 <= len(members) <= 513
                or members[0] != {"name": "payload", "type": "directory", "size": 0, "sha256": None}
                or len({m["name"] for m in members}) != len(members)
                or any(not re.fullmatch(r"payload/[A-Za-z0-9_.-]{1,128}", m["name"])
                       or m["name"] in {"payload/.", "payload/.."}
                       or m["type"] != "file" or type(m["size"]) is not int
                       or not 0 < m["size"] <= PROFILES[CACHE]["max_file_bytes"]
                       or not re.fullmatch(r"[a-f0-9]{64}", str(m["sha256"])) for m in members[1:])
                or sum(m["size"] for m in members) > PROFILES[CACHE]["max_total_bytes"]
                or len(p.canonical(members)) > PROFILES[CACHE]["max_inventory_bytes"]):
            raise p.PolicyError("P4_PROFILE_SHAPE_UNSUPPORTED")
        return binding(CACHE)
    if producer == "source-packaging":
        if (profile_id != PACKAGE or not isinstance(members, list) or len(members) != 1
                or members[0]["name"] != "developer-source.tar.gz" or members[0]["type"] != "file"
                or type(members[0]["size"]) is not int
                or not 0 < members[0]["size"] <= PROFILES[PACKAGE]["max_file_bytes"]
                or not re.fullmatch(r"[a-f0-9]{64}", str(members[0]["sha256"]))):
            raise p.PolicyError("P4_PROFILE_SHAPE_UNSUPPORTED")
        return binding(PACKAGE)
    if producer not in REAL_PRODUCERS or profile_id not in {None, SMALL, TREE} or (producer in COMPONENTS and profile_id != SMALL):
        raise p.PolicyError("P4_PROFILE_AUTHORITY_UNSUPPORTED")
    if profile_id == TREE:
        root = {"name": "report", "type": "directory", "size": 0, "sha256": None}
        if (not isinstance(members, list) or not 3 <= len(members) <= 702
                or members[0] != root or members[1]["name"] != "report/summary.json"
                or len({m["name"] for m in members}) != len(members)
                or len(p.canonical(members)) > PROFILES[TREE]["max_inventory_bytes"]
                or any(m["type"] != "file" or type(m["size"]) is not int
                       or not 0 < m["size"] <= 4096
                       or not re.fullmatch(r"[a-f0-9]{64}", str(m["sha256"]))
                       for m in members[1:])
                or any(not re.fullmatch(r"report/test-[a-f0-9]{64}-(?:[0-9]|10)\.json", m["name"])
                       for m in members[2:])):
            raise p.PolicyError("P4_PROFILE_SHAPE_UNSUPPORTED")
        return binding(TREE)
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
    if profile_id == COMPRESSED:
        reasons.append("P4_PROFILE_SYNTHETIC_SCOPE_ONLY")
    elif profile_id in {TREE, PACKAGE, CACHE}:
        reasons.append("P4_PROFILE_EXACT_PRODUCER_AUTHORITY_REQUIRED")
    return {**binding(profile_id), "estimated_peak_bytes": peak,
            "reasons": sorted(reasons), "execution_authorization": False}
