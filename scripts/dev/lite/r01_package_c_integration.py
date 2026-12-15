#!/usr/bin/env python3
"""Source-bound R01-001-C producer/coordinator integration manifest.

This module is deliberately a bounded source manifest and future qualification
input. It does not import producer modules, create reservations, start child
processes, contact external services, or execute a workload. The companion
pytest source calls the real admission, profile, component and readback seams;
the actual producer workloads remain Package Q activity.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "contracts/dev-storage/producer-registry.json"

REAL_ROUTES = (
    {
        "id": "C-L01-docs-summary",
        "producer_id": "pocketlab-lite.docs-playwright",
        "admission_alias": "docs",
        "artifact_class": "deterministic-completion-summary",
        "profile_id": "p4-small-completion-summary/v1",
        "entrypoint": "scripts/dev/lite/run-docs-tests.py:main",
        "interfaces": (
            "scripts/dev/lite/dev_storage_admission.py:require_if_selected",
            "scripts/dev/lite/dev_storage_summary_authority.py:publish_completion_summary",
        ),
        "future_case": "C-Q-DOCS-SUMMARY",
    },
    {
        "id": "C-L01-docs-report-tree",
        "producer_id": "pocketlab-lite.docs-playwright",
        "admission_alias": "docs",
        "artifact_class": "sanitized-test-report-tree",
        "profile_id": "p4-generated-tree/v1",
        "entrypoint": "scripts/dev/lite/run-docs-tests.py:main",
        "interfaces": (
            "scripts/dev/lite/dev_storage_admission.py:require_if_selected",
            "scripts/dev/lite/dev_storage_report_authority.py:publish_report_tree",
        ),
        "future_case": "C-Q-DOCS-REPORT",
    },
    {
        "id": "C-L02-browser-summary",
        "producer_id": "browser-tests",
        "admission_alias": "browser",
        "artifact_class": "deterministic-completion-summary",
        "profile_id": "p4-small-completion-summary/v1",
        "entrypoint": "scripts/dev/lite/dev_storage_browser.py:managed_run",
        "interfaces": (
            "scripts/dev/lite/dev_storage_admission.py:require_if_selected",
            "scripts/dev/lite/dev_storage_summary_authority.py:publish_completion_summary",
        ),
        "future_case": "C-Q-BROWSER-SUMMARY",
    },
    {
        "id": "C-L02-browser-report-tree",
        "producer_id": "browser-tests",
        "admission_alias": "browser",
        "artifact_class": "sanitized-test-report-tree",
        "profile_id": "p4-generated-tree/v1",
        "entrypoint": "scripts/dev/lite/dev_storage_browser.py:managed_run",
        "interfaces": (
            "scripts/dev/lite/dev_storage_admission.py:require_if_selected",
            "scripts/dev/lite/dev_storage_report_authority.py:publish_report_tree",
        ),
        "future_case": "C-Q-BROWSER-REPORT",
    },
    {
        "id": "C-L03-security-summary",
        "producer_id": "security-assurance",
        "admission_alias": None,
        "artifact_class": "sanitized-validation-summary",
        "profile_id": "p4-small-completion-summary/v1",
        "entrypoint": "scripts/dev/lite/security_assurance.py:main",
        "interfaces": (
            "scripts/dev/lite/dev_storage_component_authority.py:publish",
            "scripts/dev/lite/dev_storage_real_case.py:assurance_readback",
        ),
        "future_case": "C-Q-SECURITY-SUMMARY",
    },
    {
        "id": "C-L04-controller-summary",
        "producer_id": "qualification-controller",
        "admission_alias": "qualification-controller",
        "artifact_class": "controller-cleanup-summary",
        "profile_id": "p4-small-completion-summary/v1",
        "entrypoint": "scripts/dev/lite/qualification_controller.py:main",
        "interfaces": (
            "scripts/dev/lite/dev_storage_component_authority.py:publish_controller",
            "scripts/dev/lite/dev_storage_real_case.py:readback",
        ),
        "future_case": "C-Q-CONTROLLER-SUMMARY",
    },
    {
        "id": "C-L05-runtime-summary",
        "producer_id": "coordinated-runtime",
        "admission_alias": "coordinated-runtime",
        "artifact_class": "runtime-cleanup-summary",
        "profile_id": "p4-small-completion-summary/v1",
        "entrypoint": "scripts/dev/lite/run-coordinated-runtime-qualification.py:main",
        "interfaces": (
            "scripts/dev/lite/dev_storage_component_authority.py:publish",
            "scripts/dev/lite/dev_storage_runtime_provenance.py:publish_terminal",
        ),
        "future_case": "C-Q-RUNTIME-SUMMARY",
    },
    {
        "id": "C-L06-source-package",
        "producer_id": "source-packaging",
        "admission_alias": "source-package",
        "artifact_class": "developer-source-package",
        "profile_id": "p4-managed-compressed-package/v1",
        "entrypoint": "scripts/dev/lite/dev_storage_package_producer.py:create",
        "interfaces": (
            "scripts/dev/lite/dev_storage_admission.py:require_if_selected",
            "scripts/dev/lite/dev_storage_package_authority.py:observe_package",
        ),
        "future_case": "C-Q-SOURCE-PACKAGE",
    },
    {
        "id": "C-L07-cache-github",
        "producer_id": "developer-tool-cache",
        "admission_alias": "cache-generation",
        "artifact_class": "managed-cache-generation-payload",
        "profile_id": "p4-managed-cache-payload/v1",
        "entrypoint": "scripts/dev/lite/dev_storage_cache_generation.py:regenerate",
        "interfaces": (
            "scripts/dev/lite/dev_storage_cache_coordination.py:managed_generation",
            "scripts/dev/lite/dev_storage_cache_authority.py:bind_replacement",
        ),
        "future_case": "C-Q-CACHE-GITHUB",
    },
    {
        "id": "C-L08-cache-pypi",
        "producer_id": "developer-tool-cache",
        "admission_alias": "cache-generation",
        "artifact_class": "managed-cache-generation-payload",
        "profile_id": "p4-managed-cache-payload/v1",
        "entrypoint": "scripts/dev/lite/dev_storage_pypi_generation.py:regenerate",
        "interfaces": (
            "scripts/dev/lite/dev_storage_cache_generation.py:regenerate",
            "scripts/dev/lite/dev_storage_pypi_generation.py:verify_installed",
        ),
        "future_case": "C-Q-CACHE-PYPI",
    },
)

SYNTHETIC_ROUTES = (
    {"id": "C-L09-generated-tree", "kind": "profile-tree", "profile_id": "p4-generated-tree/v1"},
    {"id": "C-L09-large-compressed", "kind": "profile-compressed", "profile_id": "p4-large-compressed-file/v1"},
)

RECOGNITION_ONLY = (
    "production-release", "release-evidence", "historical-archive",
    "p3-lifecycle-evidence", "developer-storage-maintenance", "unknown",
)

COORDINATOR_TRANSITIONS = (
    "admission", "reservation", "owner-workspace-run-binding", "workload",
    "terminal-outcome", "derivative-publication", "authority-readback",
    "p2-protection", "p5-accounting-observation", "derived-projection",
    "reservation-settlement",
)

NEGATIVE_CASES = (
    "workload-failure", "cancelled", "timeout", "interrupted", "undrained-child",
    "incomplete-report", "missing-terminal-proof", "owner-mismatch", "run-mismatch",
    "admission-rejection", "derivative-publication-failure", "wrong-producer",
    "wrong-selector", "wrong-class-profile", "report-path-mismatch", "root-replacement",
    "workspace-mismatch", "contradictory-cleanup", "failed-cleanup", "missing-ownership",
    "invalid-tool-result", "receipt-mismatch", "stale-evidence", "unexpected-payload",
    "corrupt-metadata", "unknown-reader", "incomplete-settlement", "duplicate-settlement",
    "accounting-unavailable", "partial-accounting", "source-identity-change",
    "coordinator-interruption", "synthetic-real-substitution",
)

_NEGATIVE_SOURCE_GROUPS = (
    (("workload-failure", "cancelled", "timeout", "interrupted", "undrained-child",
      "incomplete-report", "missing-terminal-proof", "derivative-publication-failure",
      "contradictory-cleanup", "failed-cleanup", "invalid-tool-result", "receipt-mismatch",
      "stale-evidence",
      "unexpected-payload", "corrupt-metadata", "source-identity-change",
      "coordinator-interruption"),
     ("scripts/dev/lite/dev_storage_maintenance.py:run_observation",)),
    (("owner-mismatch", "run-mismatch", "incomplete-settlement", "duplicate-settlement"),
     ("scripts/dev/lite/dev_storage_reservation.py:exact",
      "scripts/dev/lite/dev_storage_reservation.py:complete")),
    (("admission-rejection", "accounting-unavailable", "partial-accounting"),
     ("scripts/dev/lite/dev_storage_admission.py:boundary_decision",
      "scripts/dev/lite/dev_storage_accounting.py:project")),
    (("wrong-producer", "wrong-selector", "wrong-class-profile"),
     ("scripts/dev/lite/dev_storage_profiles.py:profile_for_class",)),
    (("report-path-mismatch",),
     ("scripts/dev/lite/dev_storage_profiles.py:profile_for_class",
      "scripts/dev/lite/dev_storage_maintenance.py:accounting_class")),
    (("root-replacement", "workspace-mismatch", "missing-ownership"),
     ("scripts/dev/lite/dev_storage_maintenance.py:run_observation",)),
    (("unknown-reader",),
     ("scripts/dev/lite/dev_storage_accounting.py:project",)),
    (("synthetic-real-substitution",),
     ("scripts/dev/lite/dev_storage_profiles.py:classes_for",)),
)
NEGATIVE_SOURCE = {case: list(references)
                   for cases, references in _NEGATIVE_SOURCE_GROUPS
                   for case in cases}


def _symbol_exists(path: Path, symbol: str) -> bool:
    """Find a top-level symbol without importing or evaluating source."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
               and node.name == symbol for node in tree.body)


def _route_errors():
    errors = []
    for route in REAL_ROUTES:
        for reference in (route["entrypoint"], *route["interfaces"]):
            path_text, separator, symbol = reference.partition(":")
            path = ROOT / path_text
            if not separator or not path.is_file():
                errors.append(f"missing route source: {reference}")
            else:
                try:
                    if not _symbol_exists(path, symbol):
                        errors.append(f"missing route symbol: {reference}")
                except (OSError, SyntaxError, UnicodeError) as exc:
                    errors.append(f"unreadable route source {reference}: {type(exc).__name__}")
    return errors


def validate_source():
    """Validate the compact C manifest against tracked source declarations."""
    errors = _route_errors()
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    producers = {row["producer_id"] for row in registry["producers"]}
    route_producers = {row["producer_id"] for row in REAL_ROUTES}
    if route_producers != {
            "pocketlab-lite.docs-playwright", "browser-tests", "security-assurance",
            "qualification-controller", "coordinated-runtime", "source-packaging",
            "developer-tool-cache"}:
        errors.append("real route producer set is not the nine-route source universe")
    if not route_producers <= producers:
        errors.append("real route references an unregistered producer")
    if len({row["id"] for row in REAL_ROUTES}) != 10:
        errors.append("real route identifiers are not unique")
    if set(RECOGNITION_ONLY) - producers:
        errors.append("recognition-only producer is not registered")
    if len(NEGATIVE_CASES) != len(set(NEGATIVE_CASES)):
        errors.append("negative integration case identifiers are duplicated")
    if set(NEGATIVE_SOURCE) != set(NEGATIVE_CASES):
        errors.append("negative integration cases do not have exact source guards")
    return errors


def manifest():
    return {
        "schema_version": "pocketlab-lite.r01-001-c-producer-integration/v1",
        "package": "R01-001-C",
        "status": "source_reconciled",
        "execution": "not_executed",
        "qualification_boundary": "IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING",
        "real_routes": [dict(row, interfaces=list(row["interfaces"])) for row in REAL_ROUTES],
        "synthetic_routes": list(SYNTHETIC_ROUTES),
        "recognition_only_producers": list(RECOGNITION_ONLY),
        "coordinator_transitions": list(COORDINATOR_TRANSITIONS),
        "negative_cases": list(NEGATIVE_CASES),
        "negative_case_source": NEGATIVE_SOURCE,
        "source_correction": {
            "id": "R01-001-C-F003",
            "file": "scripts/dev/lite/dev_storage_reservation.py",
            "symbols": ["CANONICAL_PRODUCERS", "canonical_producer", "reserve", "exact"],
            "reason": "durable admission now binds the exact producer identity in addition to the compatibility alias",
            "authority_grant": "none",
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("source", "manifest"), default="source")
    args = parser.parse_args(argv)
    if args.mode == "source":
        result = {"errors": validate_source(), "package": "R01-001-C", "execution": "not_executed"}
    else:
        result = manifest()
    print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=True))
    return 1 if result.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
