from pathlib import Path
import json
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_c2_c3_handoff as handoff
import dev_storage_policy as p


def test_case_filenames_are_deterministic_and_descriptive():
    assert handoff.evidence_filename({
        "case_id": "Q8-008", "scenario_id": "Q8",
        "artifact_class": "deterministic-completion-summary",
        "command": ["python", "scripts/dev/lite/dev_storage_real_lifecycle_case.py", "browser", "archive"],
        "lifecycle": {"operation": "archive"},
    }, "signed") == "Q8-008__browser-completion-summary-archive.signed.json"
    assert handoff.evidence_filename({
        "case_id": "Q9-003", "scenario_id": "Q9",
        "artifact_class": "deterministic-completion-summary",
        "command": ["python", "scripts/dev/lite/dev_storage_real_lifecycle_case.py", "browser", "recover"],
        "lifecycle": {"operation": "recover"},
    }, "review") == "Q9-003__browser-completion-summary-interruption-recovery.review.json"


def test_current_case_inventory_is_exact():
    catalog = handoff.cases.load_catalog()
    current = handoff._current_cases(catalog)
    assert len(current) == 22
    assert set(current) == {
        "Q4-001", "Q4-002", "Q4-003", "Q4-004", "Q8-004", "Q8-005",
        "Q8-006", "Q8-007", "Q8-008", "Q8-009", "Q8-010", "Q8-011",
        "Q8-012", "Q8-013", "Q8-018", "Q8-019", "Q9-002", "Q9-003",
        "Q9-004", "Q9-005", "Q9-010", "Q9-011",
    }


def test_manifest_digest_excludes_only_self_digest():
    value = {"schema_version": "x", "files": [], "manifest_digest": "0" * 64}
    first = handoff._manifest_digest(value)
    value["manifest_digest"] = first
    assert handoff._manifest_digest(value) == first


def test_verify_package_rejects_mutated_manifest(tmp_path):
    root = tmp_path / "handoff"
    root.mkdir(mode=0o700)
    manifest = {"manifest_digest": "0" * 64}
    (root / handoff.MANIFEST_NAME).write_bytes(json.dumps(manifest).encode())
    with pytest.raises(Exception):
        handoff.verify_package(root)


def test_handoff_schema_is_valid():
    schema = p.load_json(ROOT / "contracts/dev-storage/p4-c2-c3-handoff.schema.json")
    from jsonschema import Draft202012Validator
    Draft202012Validator.check_schema(schema)


def test_recovery_reservation_lineage_is_explicit():
    catalog = handoff.cases.load_catalog()
    predecessor = next(item for item in catalog["cases"] if item["case_id"] == "Q8-008")
    recovery = next(item for item in catalog["cases"] if item["case_id"] == "Q9-003")
    receipt_binding = {
        "producer_id": recovery["producer"],
        "artifact_class": recovery["artifact_class"],
        "profile_id": recovery["profile"],
    }
    journal_binding = {
        "case_id": predecessor["case_id"],
        "operation": predecessor["lifecycle"]["operation"],
        "producer_id": predecessor["producer"],
        "artifact_class": predecessor["artifact_class"],
        "producer_profile": predecessor["profile"],
    }
    assert handoff._journal_binding_relation(
        catalog, recovery["case_id"], receipt_binding, journal_binding
    ) == ("Q8-008", "recovery_predecessor")
