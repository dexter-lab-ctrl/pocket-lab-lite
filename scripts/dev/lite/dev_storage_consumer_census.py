"""Source-derived census of the supported Increment 1 consumer boundary.

The census describes the entry points that exist today. It is not a promise
that arbitrary readers, installed environments, or production components are
covered. The lane/profile mapping is imported from ``dev_storage_real_case``
so a registry change cannot silently leave this coverage map stale.
"""
from __future__ import annotations

from pathlib import Path

VERSION = "pocketlab-lite.p4-consumer-census/v1"
CONTRACT = "contracts/dev-storage/p4-consumer-census.json"
READBACK_CONSUMER_ID = "p4-real-case-readback"
PRESERVATION_CONSUMER_ID = "p4-real-case-preservation"
ENTRYPOINTS = {
    "readback": "scripts/dev/lite/dev_storage_real_case.py:readback",
    "preservation": "scripts/dev/lite/dev_storage_real_case.py:preserved_artifacts",
    "lease": "scripts/dev/lite/dev_storage_references.py:consumer_read_leases",
    "dependency": "scripts/dev/lite/dev_storage_dependency_authority.py:consumer_scope",
    "assurance_read": "scripts/dev/lite/security_assurance_report.py:read_managed_validation_summary",
    "assurance_compare": "scripts/dev/lite/security_assurance_report.py:compare_managed_validation_summaries",
    "cache_generation": "scripts/dev/lite/dev_storage_cache_coordination.py:managed_generation",
    "cache_process": "scripts/dev/lite/dev_storage_cache_coordination.py:managed_process_scope",
}


def entries():
    """Return the eight current Q4 lane entries from executable definitions."""
    import dev_storage_real_case as real_case

    result = []
    for case_id, lane in (
        ("Q4-001", "docs"), ("Q4-002", "browser"),
        ("Q4-003", "validation"), ("Q4-004", "package"),
        ("Q4-005", "cache-github"), ("Q4-006", "cache-pypi"),
        ("Q4-007", "controller"), ("Q4-008", "runtime"),
    ):
        producer = real_case.LANES[lane]
        artifacts = [
            {"namespace": base, "artifact_class": artifact_class,
             "profile": profile}
            for base, _schema, artifact_class, profile in real_case.namespaces_for(lane)
        ]
        consumer_ids = [READBACK_CONSUMER_ID, PRESERVATION_CONSUMER_ID]
        entry_points = [ENTRYPOINTS["readback"], ENTRYPOINTS["preservation"]]
        if case_id == "Q4-003":
            consumer_ids += ["p4-assurance-report-reader", "p4-assurance-compare-reader"]
            entry_points += [ENTRYPOINTS["assurance_read"], ENTRYPOINTS["assurance_compare"]]
        if case_id in {"Q4-005", "Q4-006"}:
            consumer_ids += ["p4-cache-generation-reader", "p4-cache-process-reader"]
            entry_points += [ENTRYPOINTS["cache_generation"], ENTRYPOINTS["cache_process"]]
        result.append({
            "case_id": case_id,
            "lane": lane,
            "consumer_ids": consumer_ids,
            "producer_id": producer,
            "entry_points": entry_points,
            "artifacts": artifacts,
            "consumption_type": ["read", "retain"],
            "identity_binding": "exact workspace, producer, run, class, profile, root and payload identity",
            "coordination": "existing domain, namespace, artifact and durable dependency locks",
            "lease_boundary": "consumer_read_leases encloses descriptor-bound readback and preservation",
            "subprocess_lifetime": (
                "managed_process_scope rechecks the generation descriptor through producer and verification subprocesses"
                if case_id in {"Q4-005", "Q4-006"}
                else "no child process is spawned by the readback consumer"),
            "dependency_types": ["publication_dependency", "active_reference"],
            "external_boundary": "unknown or unmanaged readers remain protected and unproven",
            "regression_tests": [
                "tests/dev/test_dev_storage_p4_real_case.py",
                "tests/dev/test_dev_storage_p4_dependencies.py",
            ],
            "disposition": "integrated-bounded-readback",
        })
    return result


def validate_source_paths(root=None):
    """Verify every census entry points at a real current source symbol."""
    root = Path(root or Path(__file__).resolve().parents[3])
    for path_and_symbol in ENTRYPOINTS.values():
        path, symbol = path_and_symbol.split(":", 1)
        source = (root / path).read_text(encoding="utf-8")
        if f"def {symbol}(" not in source:
            raise ValueError("P4_CONSUMER_CENSUS_ENTRYPOINT_MISSING")
    return True
