#!/usr/bin/env python3
"""Compact source manifest for R01-001-E filesystem and convergence coverage.

This module performs only bounded AST/source inspection and manifest creation.
It never walks a filesystem, opens a ledger, starts a service or executes a
qualification fixture.  Native execution is reserved for Package Q.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]

CASES = (
    "native-identity", "path-replacement", "directory-replacement", "root-replacement",
    "descriptor-recheck", "symlink", "dangling-symlink", "symlink-loop",
    "mount-boundary", "fifo", "socket", "device-file", "permission-denied", "missing-entry",
    "concurrent-rename", "logical-versus-allocated", "sparse-file", "hardlink-shared",
    "protected-hardlink", "unknown-hardlink-coverage", "nested-overlap", "duplicate-selector",
    "unknown-overlap", "partial-enumeration", "complete-coverage", "unsupported-coverage",
    "unavailable-coverage", "stale-coverage", "conflicting-coverage", "capacity-dimensions",
    "low-boundary", "high-boundary", "partial-high-lower-bound", "partial-low-withheld",
    "hysteresis-high", "hysteresis-low", "pagination-continuation", "changed-source-invalidation",
    "sqlite-derived-projection", "sqlite-interrupted-write", "admission-unknown-capacity",
    "reservation-conflict", "concurrent-observation", "restart-recovery", "bounded-memory",
)

SOURCE_REFERENCES = {
    "native_identity": [
        "scripts/dev/lite/dev_storage_fs.py:measure",
        "scripts/dev/lite/dev_storage_fs.py:identity",
        "scripts/dev/lite/dev_storage_fs.py:same_mount",
        "scripts/dev/lite/dev_storage_fs.py:open_member",
    ],
    "tree_identity": ["scripts/dev/lite/dev_storage_tree.py:observe"],
    "allocation_overlap": [
        "scripts/dev/lite/dev_storage_pressure.py:disjoint_allocations",
        "scripts/dev/lite/dev_storage_pressure.py:reduce_allocations",
        "scripts/dev/lite/dev_storage_accounting.py:conflicts",
    ],
    "coverage_projection": [
        "scripts/dev/lite/dev_storage_accounting.py:project",
        "scripts/dev/lite/dev_storage_accounting.py:current_scopes",
        "scripts/dev/lite/dev_storage_accounting_sqlite.py:Ledger.project",
    ],
    "capacity_dimensions": [
        "scripts/dev/lite/dev_storage_capacity.py:observe",
        "scripts/dev/lite/dev_storage_maintenance.py:safe_capacity",
    ],
    "pressure": [
        "scripts/dev/lite/dev_storage_maintenance.py:hysteresis",
        "scripts/dev/lite/dev_storage_maintenance.py:bounded_pressure",
        "scripts/dev/lite/dev_storage_maintenance.py:pressure_memory",
    ],
    "continuation": [
        "scripts/dev/lite/dev_storage_pagination.py:batch",
        "scripts/dev/lite/dev_storage_accounting_sqlite.py:Ledger.project",
        "scripts/dev/lite/dev_storage_maintenance.py:run_observation",
    ],
    "admission_reservation": [
        "scripts/dev/lite/dev_storage_admission.py:preflight",
        "scripts/dev/lite/dev_storage_reservation.py:reserve",
        "scripts/dev/lite/dev_storage_reservation.py:complete",
    ],
}

_CASE_SOURCE_GROUPS = (
    (("native-identity", "path-replacement", "directory-replacement", "root-replacement",
      "descriptor-recheck", "concurrent-rename"),
     ("scripts/dev/lite/dev_storage_fs.py:identity",
      "scripts/dev/lite/dev_storage_fs.py:same_mount",
      "scripts/dev/lite/dev_storage_fs.py:open_member",
      "scripts/dev/lite/dev_storage_fs.py:measure",
      "scripts/dev/lite/dev_storage_tree.py:observe")),
    (("symlink", "dangling-symlink", "symlink-loop", "mount-boundary", "fifo", "socket",
      "device-file", "permission-denied", "missing-entry"),
     ("scripts/dev/lite/dev_storage_fs.py:open_member",
      "scripts/dev/lite/dev_storage_fs.py:measure",
      "scripts/dev/lite/dev_storage_tree.py:observe")),
    (("logical-versus-allocated", "sparse-file"),
     ("scripts/dev/lite/dev_storage_fs.py:measure",)),
    (("hardlink-shared", "protected-hardlink", "unknown-hardlink-coverage"),
     ("scripts/dev/lite/dev_storage_fs.py:measure",
      "scripts/dev/lite/dev_storage_pressure.py:reduce_allocations",
      "scripts/dev/lite/dev_storage_accounting.py:conflicts")),
    (("nested-overlap", "duplicate-selector", "unknown-overlap", "partial-enumeration"),
     ("scripts/dev/lite/dev_storage_pressure.py:disjoint_allocations",
      "scripts/dev/lite/dev_storage_pressure.py:reduce_allocations",
      "scripts/dev/lite/dev_storage_accounting.py:conflicts")),
    (("complete-coverage", "unsupported-coverage", "unavailable-coverage", "stale-coverage",
      "conflicting-coverage"),
     ("scripts/dev/lite/dev_storage_accounting.py:project",
      "scripts/dev/lite/dev_storage_accounting.py:current_scopes",
      "scripts/dev/lite/dev_storage_accounting_sqlite.py:Ledger.project")),
    (("capacity-dimensions",),
     ("scripts/dev/lite/dev_storage_capacity.py:observe",
      "scripts/dev/lite/dev_storage_maintenance.py:safe_capacity")),
    (("low-boundary", "high-boundary", "partial-high-lower-bound", "partial-low-withheld",
      "hysteresis-high", "hysteresis-low"),
     ("scripts/dev/lite/dev_storage_maintenance.py:hysteresis",
      "scripts/dev/lite/dev_storage_maintenance.py:bounded_pressure",
      "scripts/dev/lite/dev_storage_maintenance.py:pressure_memory")),
    (("pagination-continuation", "changed-source-invalidation", "restart-recovery", "bounded-memory"),
     ("scripts/dev/lite/dev_storage_pagination.py:batch",
      "scripts/dev/lite/dev_storage_accounting_sqlite.py:Ledger.project",
      "scripts/dev/lite/dev_storage_maintenance.py:run_observation")),
    (("sqlite-derived-projection", "sqlite-interrupted-write"),
     ("scripts/dev/lite/dev_storage_accounting_sqlite.py:Ledger.project",
      "scripts/dev/lite/dev_storage_accounting.py:project")),
    (("admission-unknown-capacity", "reservation-conflict", "concurrent-observation"),
     ("scripts/dev/lite/dev_storage_admission.py:preflight",
      "scripts/dev/lite/dev_storage_reservation.py:reserve",
      "scripts/dev/lite/dev_storage_reservation.py:complete",
      "scripts/dev/lite/dev_storage_accounting.py:project")),
)
CASE_SOURCE = {case: list(references)
               for cases, references in _CASE_SOURCE_GROUPS
               for case in cases}


def symbol_exists(reference):
    path_text, _, symbol = reference.partition(":")
    path = ROOT / path_text
    if not path.is_file():
        return False
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    nodes = tree.body
    for part in symbol.split("."):
        found = next((node for node in nodes
                      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                      and node.name == part), None)
        if found is None:
            return False
        nodes = found.body if isinstance(found, ast.ClassDef) else []
    return True


def validate_source():
    errors = []
    for group, references in SOURCE_REFERENCES.items():
        for reference in references:
            try:
                present = symbol_exists(reference)
            except (OSError, SyntaxError, UnicodeError):
                present = False
            if not present:
                errors.append(f"missing filesystem/convergence source for {group}: {reference}")
    if len(CASES) != len(set(CASES)):
        errors.append("filesystem/convergence case identifiers are duplicated")
    if set(CASE_SOURCE) != set(CASES):
        errors.append("filesystem/convergence cases do not have exact source guards")
    return errors


def manifest():
    return {
        "schema_version": "pocketlab-lite.r01-001-e-filesystem-accounting/v1",
        "package": "R01-001-E",
        "status": "source_reconciled",
        "execution": "not_executed",
        "qualification_boundary": "IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING",
        "fixed_policy": {
            "managed_budget_bytes": 34359738368,
            "managed_budget_label": "32 GiB",
            "high_percent": 90,
            "low_percent": 70,
            "arithmetic": "integer cross multiplication",
        },
        "cases": list(CASES),
        "case_source": CASE_SOURCE,
        "source_references": SOURCE_REFERENCES,
        "coverage_vocabulary": {
            "accounting": ["unknown", "partial", "complete", "invalidated", "stale"],
            "namespace": ["not_observed", "invalidated", "stale", "partial", "enumerated", "unavailable", "deferred"],
            "interpretation": {
                "unsupported": "native measurement remains incomplete with its existing reason code",
                "unavailable": "namespace or ledger availability remains explicit; it is not zero",
                "conflicting": "existing partial projection with excluded_records and no complete total",
            },
        },
        "source_corrections": [
            {
                "id": "R01-001-E-NATIVE-MOUNT-KEY",
                "path": "scripts/dev/lite/dev_storage_fs.py",
                "symbol": "measure",
                "disposition": "implemented",
                "reason": "Descriptor-bound allocation de-duplication now keys native device, inode and mount identity together while preserving the existing incomplete hardlink result.",
            },
            {
                "id": "R01-001-E-PRESSURE-COVERAGE",
                "path": "scripts/dev/lite/dev_storage_maintenance.py",
                "symbol": "bounded_pressure",
                "disposition": "implemented",
                "reason": "Partial verified lower bounds can establish high pressure at the integer high watermark but cannot establish low pressure; stale and unknown projections remain unresolved.",
            },
        ],
        "non_grants": ["lifecycle", "deletion", "archive", "trust", "activation", "qualification", "filesystem_mutation"],
        "finding_disposition": {
            "R01-001-F001": "nested overlap remains conservative through descriptor and conflict exclusion",
            "R01-001-F003": "allocation observation remains bound to exact owner/run and derived projection",
            "R01-001-F005": "synthetic fixture isolation remains a C regression and is not a native authority route",
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("source", "manifest"), default="source")
    args = parser.parse_args(argv)
    result = ({"errors": validate_source(), "package": "R01-001-E", "execution": "not_executed"}
              if args.mode == "source" else manifest())
    print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=True))
    return 1 if result.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
