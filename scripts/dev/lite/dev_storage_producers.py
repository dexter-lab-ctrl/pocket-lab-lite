"""P4 bounded producer recognition; never an execution authority.

Registry namespace ownership is classification, not proof of artifact ownership.
No producer paths, historical payloads, process state or NAS are opened here.
"""
from __future__ import annotations

import dev_storage_policy as p
import dev_storage_tree as tree
from dev_storage_planning import MUTATIONS

SYNTHETIC = "p3-qualification-fixture"
PROTECTED = frozenset({
    "production-release", "release-evidence", "historical-archive",
    "p3-lifecycle-evidence", "developer-storage-maintenance", "unknown",
})
BLOCKERS = {
    "pocketlab-lite.docs-playwright": "P4_RAW_RETAINED_REPORT_AUTHORITY_INCOMPLETE",
    "qualification-controller": "P4_CONTROLLER_COORDINATION_UNPROVEN",
    "coordinated-runtime": "P4_RUNTIME_ROOT_PROVENANCE_INCOMPLETE",
    "browser-tests": "P4_BROWSER_REFERENCE_AND_QUIESCENCE_UNPROVEN",
    "source-packaging": "P4_PACKAGE_REFERENCE_COMPLETENESS_UNPROVEN",
    "security-assurance": "P4_EVIDENCE_CLASSIFICATION_UNPROVEN",
    "developer-tool-cache": "P4_CACHE_EXACT_SCOPE_QUALIFICATION_REQUIRED",
    "production-release": "P4_PRODUCTION_RELEASE_PROTECTED",
    "release-evidence": "P4_PROMOTED_EVIDENCE_PROTECTED",
    "historical-archive": "P4_HISTORICAL_ARCHIVE_PROTECTED",
    "p3-lifecycle-evidence": "P4_LIFECYCLE_EVIDENCE_PROTECTED",
    "developer-storage-maintenance": "P5_MAINTENANCE_STATE_PROTECTED",
    "unknown": "P4_UNKNOWN_PRODUCER_PROTECTED",
    SYNTHETIC: "P4_SYNTHETIC_WORKSPACE_REQUIRED",
}


def _registry():
    registry = p.load_json(p.CONTRACT / "producer-registry.json")
    producers, namespaces = p.validate_registry(registry)
    return registry, producers, namespaces


def classify_path(relative, namespaces):
    """Pure lexical recognition; never resolves a path or claims existence."""
    if not p.safe_path(relative):
        raise p.PolicyError("P4_PATH_INVALID")
    # Case variants are not authority on WSL/Windows or any other filesystem.
    matches = [(len(ns), canonical, owner)
               for ns, (canonical, owner) in namespaces.items()
               if p.within(relative.casefold(), ns)]
    if not matches:
        return "unknown"
    _, canonical, owner = max(matches)
    if not p.within(relative, canonical):
        return "unknown"
    return owner


def _capability(producer):
    pid = producer["producer_id"]
    from dev_storage_profiles import COMPONENTS
    synthetic = pid == SYNTHETIC
    protected = pid in PROTECTED or pid not in BLOCKERS
    return {
        "producer_id": pid,
        "registry_capability": producer["capability"],
        "sensitivity": producer["sensitivity"],
        "namespaces": producer["namespaces"],
        "source_contract": producer["source_contract"],
        "disposition": ("isolated_synthetic_only" if synthetic else
                        "protected" if protected else "observation_only"),
        "supported_observation": True,
        "real_execution_enabled": False,
        "execution_authorization": False,
        "real_operation_capabilities": [],
        "implemented_summary_capabilities": ["archive", "recover", "restore"] if pid in {"pocketlab-lite.docs-playwright", "browser-tests"} else [],
        "implemented_cache_payload_capabilities": sorted(MUTATIONS) if pid == "developer-tool-cache" else [],
        "implemented_package_capabilities": ["archive", "recover", "restore"] if pid == "source-packaging" else [],
        "implemented_component_class": COMPONENTS[pid][0] if pid in COMPONENTS else None,
        "implemented_component_capabilities": ["archive", "recover", "restore"] if pid in COMPONENTS else [],
        "implemented_report_tree_capabilities": ["archive", "recover", "restore"] if pid in {"pocketlab-lite.docs-playwright", "browser-tests"} else [],
        "synthetic_operation_capabilities": sorted(MUTATIONS) if synthetic else [],
        "reference_complete": None,
        "ownership_verified": False,
        "reason_codes": [BLOCKERS.get(pid, "P4_UNREGISTERED_AUTHORITY"),
                         "P4_NAMESPACE_NOT_OWNERSHIP"],
    }


def _profile_contracts():
    from dev_storage_profiles import PROFILES, binding
    return [{**binding(key), **value} for key, value in sorted(PROFILES.items())]


def producer_catalog():
    registry, producers, _ = _registry()
    # Only existing qualified P3 bounds are reported; they are not P4
    # operational profiles and are not configurable by callers.
    return {
        "schema_version": "pocketlab-lite.dev-storage-producer-catalog/v1",
        "registry_digest": p.digest(registry),
        "execution_authorization": False,
        "producers": [_capability(producers[pid]) for pid in sorted(producers)],
        "synthetic_profile": {
            "max_members": tree.MAX_MEMBERS,
            "max_depth": tree.MAX_DEPTH,
            "max_path": tree.MAX_PATH,
            "max_file_bytes": tree.MAX_FILE,
            "max_total_bytes": tree.MAX_TOTAL,
            "max_inventory_bytes": tree.MAX_INVENTORY,
            "max_archive_bytes": tree.MAX_ARCHIVE,
            "work_seconds": tree.WORK_SECONDS,
        },
        "real_operational_profiles": [],
        "profile_contracts": _profile_contracts(),
    }


def explain_path(relative):
    registry, producers, namespaces = _registry()
    pid = classify_path(relative, namespaces)
    # Fixtures/quarantine/restores in a real checkout are lifecycle evidence,
    # not proof of a private synthetic workspace.
    recognized = pid
    if pid == SYNTHETIC:
        pid = "p3-lifecycle-evidence"
    row = _capability(producers[pid])
    return {
        "schema_version": "pocketlab-lite.dev-storage-producer-path/v1",
        "registry_digest": p.digest(registry),
        "selection_digest": p.digest(relative),
        "namespace_producer_id": recognized,
        "producer": row,
        "existence": "unknown",
        "execution_authorization": False,
        "operation_supported": False,
        "admission_reasons": row["reason_codes"] + ["P4_REAL_EXECUTION_DISABLED"],
    }
