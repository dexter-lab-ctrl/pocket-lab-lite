#!/usr/bin/env python3
"""Compact source manifest for R01-001-D trust and preservation coverage.

No trust service, signing key, migration, repair, package or external boundary
is contacted by this module. It is used by the future source/qualification
handover and records the actual source symbols that own each protection.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]

BOUNDARIES = (
    "boundary:external-release-services", "boundary:filesystem-process-os",
    "boundary:git-immutable-object-read", "boundary:javascript-package-import",
    "boundary:javascript-toolchain", "boundary:javascript-under-test-boundary",
    "boundary:python-package-environment", "boundary:python-package-import",
    "boundary:runtime-application-boundary", "boundary:runtime-or-application-source",
)

TRUST_CASES = (
    "valid-current-proof", "missing-anchor", "unavailable-anchor", "invalid-signature",
    "wrong-signer", "wrong-anchor", "wrong-workspace", "wrong-package", "stale-proof",
    "future-proof", "contradictory-chronology", "replayed-historical-proof",
    "malformed-evidence", "changed-package-digest", "tampered-archive", "manifest-substitution",
    "review-substitution", "wrong-source-identity", "incomplete-review", "missing-current-proof",
    "migration-receipt-missing", "inconsistent-lineage", "interrupted-migration",
    "changed-trust-root", "read-only-repair-fence", "active-consumer", "retained-consumer",
    "unknown-reader", "incomplete-consumer-census", "contradictory-dependency",
    "concurrent-reference-removal", "dependency-unavailable", "audit-hold",
    "investigation-hold", "replacement-substitution", "active-reverse-hold",
    "incomplete-replacement", "failed-producer-original", "interrupted-original",
    "cancelled-original", "historical-evidence-retention",
)

_TRUST_SOURCE_GROUPS = (
    (("valid-current-proof", "missing-anchor", "unavailable-anchor", "invalid-signature",
      "wrong-signer", "wrong-anchor", "wrong-workspace", "wrong-package", "stale-proof",
      "future-proof", "contradictory-chronology", "replayed-historical-proof",
      "malformed-evidence", "changed-package-digest", "missing-current-proof"),
     ("scripts/dev/lite/dev_storage_activation.py:current_proof",)),
    (("tampered-archive", "manifest-substitution", "review-substitution", "wrong-source-identity",
      "incomplete-review"),
     ("scripts/dev/lite/dev_storage_package_authority.py:verify_classification",
      "scripts/dev/lite/dev_storage_package_authority.py:_classification_key")),
    (("migration-receipt-missing", "inconsistent-lineage", "interrupted-migration",
      "changed-trust-root", "read-only-repair-fence"),
     ("scripts/dev/lite/dev_storage_activation.py:_require_migration_receipt",)),
    (("active-consumer", "retained-consumer", "unknown-reader", "incomplete-consumer-census",
      "contradictory-dependency", "concurrent-reference-removal", "dependency-unavailable"),
     ("scripts/dev/lite/dev_storage_dependency_authority.py:target_status",
      "scripts/dev/lite/dev_storage_references.py:consumer_read_leases")),
    (("audit-hold", "investigation-hold", "replacement-substitution", "active-reverse-hold",
      "incomplete-replacement"),
     ("scripts/dev/lite/dev_storage_cache_authority.py:bind_replacement",
      "scripts/dev/lite/dev_storage_references.py:consumer_read_leases")),
    (("failed-producer-original", "interrupted-original", "cancelled-original",
      "historical-evidence-retention"),
     ("scripts/dev/lite/dev_storage_component_authority.py:protected_component_inventory",)),
)
TRUST_CASE_SOURCE = {case: list(references)
                     for cases, references in _TRUST_SOURCE_GROUPS
                     for case in cases}

SOURCE_REFERENCES = {
    "current_proof": "scripts/dev/lite/dev_storage_activation.py:current_proof",
    "migration_fence": "scripts/dev/lite/dev_storage_activation.py:_require_migration_receipt",
    "package_review": "scripts/dev/lite/dev_storage_package_authority.py:verify_classification",
    "package_accounting": "scripts/dev/lite/dev_storage_package_authority.py:PackageAuthority.accounting_owner",
    "dependency_closure": "scripts/dev/lite/dev_storage_dependency_authority.py:target_status",
    "consumer_leases": "scripts/dev/lite/dev_storage_references.py:consumer_read_leases",
    "cache_replacement": "scripts/dev/lite/dev_storage_cache_authority.py:bind_replacement",
    "protected_components": "scripts/dev/lite/dev_storage_component_authority.py:protected_component_inventory",
}


def symbol_exists(reference):
    path_text, _, symbol = reference.partition(":")
    path = ROOT / path_text
    if not path.is_file():
        return False
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    parts = symbol.split(".")
    nodes = tree.body
    for part in parts:
        found = next((node for node in nodes
                      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                      and node.name == part), None)
        if found is None:
            return False
        nodes = found.body if isinstance(found, ast.ClassDef) else []
    return True


def validate_source():
    errors = []
    for name, reference in SOURCE_REFERENCES.items():
        try:
            present = symbol_exists(reference)
        except (OSError, SyntaxError, UnicodeError):
            present = False
        if not present:
            errors.append(f"missing trust/preservation source for {name}: {reference}")
    if len(BOUNDARIES) != 10 or len(set(BOUNDARIES)) != 10:
        errors.append("external boundary inventory is not exact")
    if len(TRUST_CASES) != len(set(TRUST_CASES)):
        errors.append("trust/preservation case identifiers are duplicated")
    if set(TRUST_CASE_SOURCE) != set(TRUST_CASES):
        errors.append("trust/preservation cases do not have exact source guards")
    return errors


def manifest():
    return {
        "schema_version": "pocketlab-lite.r01-001-d-trust-preservation/v1",
        "package": "R01-001-D",
        "status": "source_reconciled",
        "execution": "not_executed",
        "qualification_boundary": "IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING",
        "external_boundaries": list(BOUNDARIES),
        "trust_preservation_cases": list(TRUST_CASES),
        "trust_case_source": TRUST_CASE_SOURCE,
        "source_references": dict(SOURCE_REFERENCES),
        "source_corrections": [
            {
                "id": "R01-001-D-F004",
                "path": "scripts/dev/lite/dev_storage_activation.py",
                "symbols": ["current_proof", "anchor_status", "trust_status", "admit", "historical_admission"],
                "disposition": "implemented",
                "reason": "Current external proof is fresh, invocation-bound and read-only; status/admission paths cannot repair migration lineage."
            },
            {
                "id": "R01-001-D-PACKAGE-REVIEW",
                "path": "scripts/dev/lite/dev_storage_package_authority.py",
                "symbols": ["_classification_key", "PackageAuthority.accounting_owner", "PackageAuthority.publish_classification"],
                "disposition": "implemented",
                "reason": "Non-Standard package review now requires the current proof and exposes the proof digest as evidence."
            }
        ],
        "non_grants": ["lifecycle", "deletion", "archive", "activation", "qualification", "trust", "filesystem_mutation"],
        "finding_disposition": {
            "R01-001-F004": "current external package trust and observation boundary source-reconciled; independent anchor qualification pending"
        }
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("source", "manifest"), default="source")
    args = parser.parse_args(argv)
    result = {"errors": validate_source(), "package": "R01-001-D", "execution": "not_executed"} if args.mode == "source" else manifest()
    print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=True))
    return 1 if result.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
