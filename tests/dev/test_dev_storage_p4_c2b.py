"""C2-B actual-accounting boundary and fail-closed evidence regressions."""

from pathlib import Path
import sys

import pytest
from jsonschema import Draft202012Validator, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_actual_accounting as accounting
import dev_storage_case_evidence as cases
import dev_storage_policy as p


def _scope(tmp_path):
    root = tmp_path / "pocketlab-p4-qualification-c2b"
    output = tmp_path / "p4-c2b-output"
    archive = tmp_path / "p4-c2b-archive"
    context_parent = tmp_path / "p4-c2b-context"
    for path in (root, output, archive, context_parent):
        path.mkdir(mode=0o700)
    binding = {
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "workspace": "1" * 64,
        "producer_id": "security-assurance",
        "artifact_class": "sanitized-validation-summary",
        "capabilities": ["archive", "recover", "restore"],
        "profile_id": "p4-small-completion-summary/v1",
    }
    budget = {
        "aggregate_storage_bytes": 8 * 1024 * 1024,
        "temporary_storage_bytes": 4 * 1024 * 1024,
        "staging_storage_bytes": 4 * 1024 * 1024,
        "archive_restore_storage_bytes": 4 * 1024 * 1024,
    }
    context = {"body": {"case_id": "Q8-004", "context_id": "2" * 64}}
    scope = accounting.begin(
        root=root, case_id="Q8-004", qualification_run_id="a" * 32,
        source_head="b" * 40, source_tree="c" * 40, binding=binding,
        operation="archive", output=output, archive_root=archive,
        context_parent=context_parent, budget=budget,
        deadline=None)
    scope.bind_artifact("d" * 32, "d" * 32)
    scope.bind_context(context)
    (root / ".pocketlab-dev/tmp/producer.bin").write_bytes(b"producer" * 1024)
    (archive / "archive.bin").write_bytes(b"archive" * 1024)
    scope.sample()
    effect = {
        "operation_id": "e" * 64,
        "plan_id": "f" * 64,
        "receipt_digest": "0" * 64,
        "effect": "archive_published",
        "producer_id": binding["producer_id"],
        "producer_run_id": "d" * 32,
        "artifact_class": binding["artifact_class"],
        "profile_id": binding["profile_id"],
    }
    value = scope.finish(resource_scope_identity="1" * 64,
                         lifecycle_observation=effect)
    expected = {
        "case_id": "Q8-004", "qualification_run_id": "a" * 32,
        "source_head": "b" * 40, "source_tree": "c" * 40,
        "binding_digest": p.digest(binding),
        "producer_id": binding["producer_id"],
        "artifact_class": binding["artifact_class"],
        "profile_id": binding["profile_id"], "operation": "archive",
        "producer_run_id": "d" * 32, "artifact_generation": "d" * 32,
        "qualification_context_digest": p.digest(context),
        "resource_scope_identity": "1" * 64,
        "scope_identity": scope.scope_identity,
        "boundary_identity": scope.boundary_identity,
    }
    return scope, value, expected, effect, root, archive, context_parent


def test_actual_accounting_is_finalized_and_terminal_readback_is_independent(tmp_path):
    scope, value, expected, effect, root, archive, context_parent = _scope(tmp_path)
    assert value["status"] == "finalized"
    assert value["physical_backing_allocation_measured"] is False
    assert accounting.verify_observation(value, expected,
                                         lifecycle_observation=effect)
    assert accounting.verify_terminal_readback(
        value, root=root, archive_root=archive, context_parent=context_parent)
    (root / ".pocketlab-dev/tmp/producer.bin").write_bytes(b"changed")
    with pytest.raises(p.PolicyError, match="P4_ACTUAL_ACCOUNTING_TERMINAL_CHANGED"):
        accounting.verify_terminal_readback(
            value, root=root, archive_root=archive, context_parent=context_parent)


def test_actual_accounting_receipt_contract_accepts_only_finalized_shape(tmp_path):
    _, value, _, _, _, _, _ = _scope(tmp_path)
    schema = p.load_json(p.CONTRACT / "p4-qualification-case-receipt.schema.json")
    Draft202012Validator({"$defs": schema["$defs"],
                           "$ref": "#/$defs/p4_actual_accounting"}).validate(value)
    with pytest.raises(ValidationError):
        Draft202012Validator({"$defs": schema["$defs"],
                              "$ref": "#/$defs/p4_actual_accounting"}).validate(
            {**value, "status": "open"})


def test_actual_accounting_rejects_physical_claim_and_effect_substitution(tmp_path):
    _, value, expected, effect, _, _, _ = _scope(tmp_path)
    with pytest.raises(p.PolicyError, match="P4_ACTUAL_ACCOUNTING_PHYSICAL_CLAIM_UNSUPPORTED"):
        accounting.verify_observation(
            {**value, "physical_backing_allocation_measured": True}, expected,
            lifecycle_observation=effect)
    changed = {**effect, "operation_id": "1" * 64}
    with pytest.raises(p.PolicyError, match="P4_ACTUAL_ACCOUNTING_EFFECT_CHANGED"):
        accounting.verify_observation(value, expected,
                                      lifecycle_observation=changed)


def test_actual_lifecycle_budget_requires_v3_accounting_evidence():
    case = {
        "case_id": "Q8-004",
        "profile": "p4-small-completion-summary/v1",
        "command": ["python", "scripts/dev/lite/dev_storage_real_lifecycle_case.py",
                    "security-assurance", "archive"],
        "resource_budget": {"seconds": 10},
    }
    budget = cases.resource_limits(case)
    assert budget["actual_accounting_required"] is True
    with pytest.raises(p.PolicyError, match="P4_ACTUAL_ACCOUNTING_EVIDENCE_REQUIRED"):
        cases.verify_resources({
            "schema_version": "pocketlab-lite.p4-case-resources/v1",
        }, budget)


def test_virtual_q8_003_remains_separate_from_actual_accounting():
    case = {"resource_budget": {"seconds": 1, "exact_storage_required": True}}
    budget = cases.resource_limits(case)
    assert budget["exact_storage_required"] is True
    assert budget.get("actual_accounting_required") is False
