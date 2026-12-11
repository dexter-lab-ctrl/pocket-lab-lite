"""Source-authored qualification contract tests; no production operations."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_qualification_preflight as preflight
import dev_storage_qualification_authority as qualification


def test_qualification_catalog_is_not_evidence():
    catalog = p.load_json(p.CONTRACT / preflight.CATALOG)
    assert catalog["qualification_granted"] is False
    assert [row["id"] for row in catalog["scenarios"]] == ["Q" + str(i) for i in range(13)]
    assert all(row["execution_status"] == "NOT_EXECUTED" for row in catalog["scenarios"])
    assert any(row["source_coverage"] == "missing" for row in catalog["scenarios"])


def test_p4_source_schema_definitions_and_registry():
    result = preflight.contracts()
    assert "p4-qualification-evidence.schema.json" in result["schema_digests"]
    assert "p4-activation-event.schema.json" in result["schema_digests"]
    assert "p4-summary-reference-closure.schema.json" in result["schema_digests"]
    assert "p4-coordinated-run.schema.json" in result["schema_digests"]
    assert "p4-developer-package.schema.json" in result["schema_digests"]


def test_q0_requires_independently_reviewed_tree_workspace_and_contracts(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "ROOT", tmp_path)
    from dev_storage_fs import absolute_dir
    with absolute_dir(tmp_path) as fd:
        workspace = preflight.workspace_identity(tmp_path, fd)
    values = {
        ("rev-parse", "--show-toplevel"): str(tmp_path),
        ("rev-parse", "HEAD"): "a" * 40,
        ("rev-parse", "HEAD^{tree}"): "b" * 40,
        ("symbolic-ref", "--short", "HEAD"): "reviewed",
        ("remote", "get-url", "origin"): "https://github.com/dexter-lab-ctrl/pocket-lab-lite.git",
        ("status", "--porcelain", "--untracked-files=normal"): "",
    }
    monkeypatch.setattr(preflight, "git", lambda root, *args: values[args])
    contracts = {"catalog_digest": "c" * 64}
    monkeypatch.setattr(preflight, "contracts", lambda: contracts)
    expected = {"expected_tree": "b" * 40, "expected_workspace": workspace,
                "expected_contracts": p.digest(contracts)}
    result = preflight.preflight(tmp_path, "a" * 40, "reviewed", **expected)
    assert result["qualification_granted"] is False
    assert result["source_tree"] == "b" * 40
    for field, value, error in [
        ("expected_tree", "c" * 40, "P4_PREFLIGHT_IDENTITY_OR_CLEANLINESS_MISMATCH"),
        ("expected_workspace", "0" * 64, "P4_PREFLIGHT_WORKSPACE_MISMATCH"),
        ("expected_contracts", "0" * 64, "P4_PREFLIGHT_CONTRACT_FINGERPRINT_MISMATCH"),
        ("expected_tree", "", "P4_PREFLIGHT_EXACT_IDENTITY_REQUIRED"),
    ]:
        with pytest.raises(p.PolicyError, match=error):
            preflight.preflight(tmp_path, "a" * 40, "reviewed", **{**expected, field: value})


def test_canonical_case_catalog_never_claims_incomplete_scope_complete():
    import dev_storage_case_evidence as receipts
    catalog = receipts.load_catalog()
    assert catalog["status"] == "AUTHORED — NOT EXECUTED"
    assert all(row["execution_status"] == "AUTHORED — NOT EXECUTED" for row in catalog["cases"])
    for scope in catalog["scopes"]:
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE"):
            receipts.required_cases(scope, catalog)


def test_group_manifest_cannot_label_absent_or_failed_receipts_passed():
    import dev_storage_case_evidence as receipts
    import pytest

    with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CASES_MISSING_OR_DUPLICATE"):
        receipts.group_rows([])
    with pytest.raises(p.PolicyError, match="P4_CASE_QUALIFICATION_NOT_PASSED"):
        receipts.group_rows([{"body": {"scenario_id": "Q0", "case_id": "Q0-001", "result": "failed"}}])


def test_copy_only_qualification_allows_exact_restore_action(monkeypatch):
    monkeypatch.setattr(qualification, "current_body", lambda: {"action": "restore"})
    decision = {
        "record_type": "exact",
        "ownership": "verified",
        "sensitivity": "routine",
        "missing_evidence": [],
        "reference_ids": [],
        "reason_codes": [],
        "protection": "retain",
        "advisory_action": "no_action",
        "retention": {"review_due": False},
        "artifact_type": "regenerable_scratch",
        "execution_authorization": False,
    }
    assert qualification.permits_copy_only(decision, "restore") is True
    assert qualification.permits_copy_only(decision, "archive") is False
    assert qualification.permits_copy_only(decision, "quarantine") is False


def test_stage2c_selection_preserves_standard_enhanced_boundary():
    import dev_storage_p4_qualification as stage2c

    catalog = p.load_json(p.CONTRACT / "p4-qualification-cases.json")
    plans = {
        workstream: stage2c.build_plan(
            catalog, workstream, source_head="a" * 40,
            source_tree="b" * 40, contract_digest="c" * 64)
        for workstream in ("c4", "c5", "c6", "c4-c6")
    }
    assert plans["c4"]["case_count"] == 17
    assert plans["c5"]["case_count"] == 35
    assert plans["c6"]["case_count"] == 21
    assert plans["c4-c6"]["case_count"] == 39
    assert all(not case_id.startswith(("Q4-005", "Q4-006", "Q4-007", "Q4-008"))
               for case_id in plans["c4-c6"]["case_ids"])
    assert plans["c4-c6"]["catalog_counts"] == {
        "total": 59, "standard": 39, "enhanced": 20}
    assert plans["c4-c6"]["authority"]["execution_authorization"] is False
    assert plans["c4-c6"]["formal_qualification"] == "NOT_EXECUTED"


def test_stage2c_selection_rejects_catalog_count_drift():
    import dev_storage_p4_qualification as stage2c

    catalog = p.load_json(p.CONTRACT / "p4-qualification-cases.json")
    catalog["cases"] = catalog["cases"][:-1]
    with pytest.raises(p.PolicyError, match="P4_ASSURANCE_CATALOG_INCOMPLETE"):
        stage2c.build_plan(catalog, "c5", source_head="a" * 40,
                           source_tree="b" * 40, contract_digest="c" * 64)
