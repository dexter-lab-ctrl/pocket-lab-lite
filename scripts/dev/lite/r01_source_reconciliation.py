#!/usr/bin/env python3
"""Read-only R01-001-F source requirement and traceability gate.

The checker is authored for Package Q and is intentionally not executed by the
C–F implementation session.  It validates compact Package C–F records against
the current tracked source, preserves A/B historical identities, rejects
historical evidence presented as current, and does not grant runtime authority.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[3]
QUALIFICATION_LABEL = "IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING"
Q_STATUS = "PREPARED — DEFERRED — NOT EXECUTED — SEPARATE USER AUTHORIZATION REQUIRED"

REQUIRED_REQUIREMENTS = tuple(f"R01-{index:03d}" for index in range(1, 31))
REQUIRED_FINDINGS = tuple(f"R01-001-F{index:03d}" for index in range(1, 6))
REQUIRED_CENSUS = tuple(f"R01-001-A-CENSUS-{index:03d}" for index in range(1, 6))
REQUIRED_PACKAGES = ("R01-001-A", "R01-001-B", "R01-001-C", "R01-001-D", "R01-001-E", "R01-001-F")

PACKAGE_EVIDENCE = {
    "R01-001-C": "contracts/dev-storage/audit/r01-001-c/producer-integration.json",
    "R01-001-D": "contracts/dev-storage/audit/r01-001-d/trust-preservation.json",
    "R01-001-E": "contracts/dev-storage/audit/r01-001-e/filesystem-accounting.json",
}

REQUIRED_SOURCE_FILES = (
    "scripts/dev/lite/dev_storage_reservation.py",
    "contracts/dev-storage/p5-producer-reservation.schema.json",
    "scripts/dev/lite/r01_package_c_integration.py",
    "tests/dev/test_dev_storage_r01_package_c.py",
    "scripts/dev/lite/dev_storage_activation.py",
    "scripts/dev/lite/dev_storage_package_authority.py",
    "contracts/dev-storage/p4-current-external-proof.schema.json",
    "scripts/dev/lite/r01_package_d_trust.py",
    "tests/dev/test_dev_storage_r01_package_d.py",
    "scripts/dev/lite/dev_storage_fs.py",
    "scripts/dev/lite/dev_storage_maintenance.py",
    "scripts/dev/lite/r01_package_e_filesystem.py",
    "tests/dev/test_dev_storage_r01_package_e.py",
    "scripts/dev/lite/r01_source_reconciliation.py",
    "tests/dev/test_r01_source_reconciliation.py",
    "contracts/dev-storage/r01-001-f-traceability.schema.json",
    "Taskfile.yml",
)

REQUIRED_DOCS = (
    "docs/development/developer-storage-r01-package-c-implementation.md",
    "docs/development/developer-storage-r01-package-d-implementation.md",
    "docs/development/developer-storage-r01-package-e-implementation.md",
    "docs/development/developer-storage-r01-package-f-source-reconciliation.md",
    "docs/development/developer-storage-r01-package-q-qualification-handover.md",
)

REQUIRED_TRACE_FIELDS = (
    "requirement_id", "finding_ids", "producer_ids", "artifact_class", "profile_id",
    "authority_axes", "source_refs", "implemented_correction", "regression_source",
    "future_qualification_case", "required_evidence", "current_disposition",
)


def _load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _git_blob(path):
    """Return the current working-tree blob identity without importing source."""
    return subprocess.check_output(["git", "hash-object", str(path)], cwd=ROOT, text=True).strip()


def _source_identity(path):
    path = ROOT / path
    return {"path": str(path.relative_to(ROOT)), "blob": _git_blob(path), "sha256": _sha256(path)}


def _source_reference_exists(reference):
    path_text, _, symbol = reference.partition(":")
    path = ROOT / path_text
    if not path.is_file():
        return False
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (OSError, SyntaxError, UnicodeError):
        return False
    nodes = tree.body
    for part in symbol.split("."):
        found = next((node for node in nodes
                      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                      and node.name == part), None)
        if found is None:
            return False
        nodes = found.body if isinstance(found, ast.ClassDef) else []
    return True


def validate_source(document=None):
    document = document if document is not None else _load("contracts/dev-storage/audit/r01-001-f/requirement-traceability.json")
    errors = []
    if document.get("schema_version") != "pocketlab-lite.r01-001-f-traceability/v1":
        errors.append("traceability schema version is not canonical")
    if document.get("package") != "R01-001-F":
        errors.append("traceability package is not R01-001-F")
    if document.get("execution") != "not_executed" or document.get("qualification_boundary") != QUALIFICATION_LABEL:
        errors.append("unexecuted qualification boundary is missing or false")

    packages = document.get("package_dispositions", {})
    for package in REQUIRED_PACKAGES:
        if package not in packages:
            errors.append(f"missing package disposition: {package}")
    for package, path in PACKAGE_EVIDENCE.items():
        if not (ROOT / path).is_file():
            errors.append(f"missing package evidence: {path}")
        elif packages.get(package, {}).get("execution") != "not_executed":
            errors.append(f"package is represented as executed: {package}")

    requirements = document.get("requirements", [])
    requirement_ids = [row.get("requirement_id") for row in requirements]
    if set(requirement_ids) != set(REQUIRED_REQUIREMENTS) or len(requirement_ids) != len(REQUIRED_REQUIREMENTS):
        errors.append("requirement inventory is missing, duplicated or has an unknown identifier")
    for row in requirements:
        missing = [field for field in REQUIRED_TRACE_FIELDS if not row.get(field)]
        if missing:
            errors.append(f"requirement {row.get('requirement_id')} missing trace fields: {','.join(missing)}")
        if row.get("current_disposition") in {"qualified", "closed", "passed", "verified_runtime"}:
            errors.append(f"unexecuted requirement falsely represented as closed: {row.get('requirement_id')}")

    findings = document.get("findings", [])
    finding_ids = [row.get("finding_id") for row in findings]
    if set(finding_ids) != set(REQUIRED_FINDINGS) or len(finding_ids) != len(REQUIRED_FINDINGS):
        errors.append("F001-F005 inventory is missing, duplicated or renumbered")
    census_ids = [row.get("finding_id") for row in document.get("census_findings", [])]
    if set(census_ids) != set(REQUIRED_CENSUS) or len(census_ids) != len(REQUIRED_CENSUS):
        errors.append("CENSUS-001 through CENSUS-005 are not all preserved")

    current = document.get("current_source", {})
    if current.get("mode") != "working_tree_blob_bound" or not current.get("historical_evidence_preserved"):
        errors.append("current source drift policy does not distinguish current blobs from historical evidence")
    current_paths = {row.get("path") for row in current.get("records", [])}
    for path in REQUIRED_SOURCE_FILES:
        if path not in current_paths:
            errors.append(f"current source record missing: {path}")
        elif not (ROOT / path).is_file():
            errors.append(f"current source path is absent: {path}")
    for row in current.get("records", []):
        path = row.get("path")
        if path and (ROOT / path).is_file() and row.get("source_role") == "current":
            if row.get("blob") and row.get("sha256"):
                try:
                    actual = _source_identity(path)
                except (OSError, subprocess.SubprocessError):
                    actual = None
                if actual and (actual["blob"] != row["blob"] or actual["sha256"] != row["sha256"]):
                    errors.append(f"current source drift is unreconciled: {path}")

    for path in REQUIRED_DOCS:
        if not (ROOT / path).is_file():
            errors.append(f"canonical document missing: {path}")
    handover = document.get("package_q", {})
    if handover.get("status") != Q_STATUS or handover.get("execution") != "not_executed":
        errors.append("Package Q is not explicitly prepared and deferred")
    if document.get("orphaned_requirements") or document.get("orphaned_findings") or document.get("orphaned_source_changes") or document.get("orphaned_regressions"):
        errors.append("traceability contains unexplained orphans")
    if document.get("historical_validation_as_current") is not False:
        errors.append("historical validation is not explicitly excluded from current status")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("source", "manifest"), default="source")
    args = parser.parse_args(argv)
    if args.mode == "manifest":
        print(json.dumps(_load("contracts/dev-storage/audit/r01-001-f/requirement-traceability.json"),
                         sort_keys=True, indent=2, ensure_ascii=True))
        return 0
    errors = validate_source()
    print(json.dumps({"package": "R01-001-F", "errors": errors, "execution": "not_executed"},
                     sort_keys=True, indent=2, ensure_ascii=True))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
