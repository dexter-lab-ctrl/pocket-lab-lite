"""C2-B actual-accounting boundary and fail-closed evidence regressions."""

from pathlib import Path
import sys

import pytest
from jsonschema import Draft202012Validator, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_actual_accounting as accounting
import dev_storage_accounting_authority as accounting_authority
import dev_storage_case_evidence as cases
import dev_storage_policy as p


def _scope(tmp_path, *, observation_output=None):
    root = tmp_path / "pocketlab-p4-qualification-c2b"
    output = tmp_path / "p4-c2b-output"
    archive = tmp_path / "p4-c2b-archive"
    context_parent = tmp_path / "p4-c2b-context"
    observation_output = observation_output or output
    paths = (root, output, archive, context_parent)
    for path in paths + (() if observation_output == output else (observation_output,)):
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
        operation="archive", output=observation_output, archive_root=archive,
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
        "action": "archive",
        "artifact_id": "1" * 64,
        "source_state": "verified_present",
        "destination_state": "verified_present",
        "source_before": "2" * 64,
        "source_after": "2" * 64,
        "member_digest": "3" * 64,
        "destination_identity": "4" * 64,
        "producer_id": binding["producer_id"],
        "producer_run_id": "d" * 32,
        "artifact_generation": "d" * 32,
        "artifact_class": binding["artifact_class"],
        "profile_id": binding["profile_id"],
    }
    value = scope.finish(resource_scope_identity="1" * 64,
                         lifecycle_observation=effect)
    expected = {
        "case_id": "Q8-004", "qualification_run_id": "a" * 32,
        "executor_id": "e" * 64,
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
        value, root=root, archive_root=archive, output=tmp_path / "p4-c2b-output",
        context_parent=context_parent)
    (root / ".pocketlab-dev/tmp/producer.bin").write_bytes(b"changed")
    with pytest.raises(p.PolicyError, match="P4_ACTUAL_ACCOUNTING_TERMINAL_CHANGED"):
        accounting.verify_terminal_readback(
            value, root=root, archive_root=archive, output=tmp_path / "p4-c2b-output",
            context_parent=context_parent)


def test_receipt_envelope_is_outside_terminal_observation_root(tmp_path):
    observation_output = tmp_path / "p4-c2b-observations"
    scope, value, _, effect, root, archive, context_parent = _scope(
        tmp_path, observation_output=observation_output)
    receipt_output = tmp_path / "p4-c2b-output"
    (receipt_output / "Q8-004.draft.json").write_text("receipt envelope")
    assert accounting.verify_terminal_readback(
        value, root=root, archive_root=archive, output=observation_output,
        context_parent=context_parent)


def test_actual_accounting_receipt_contract_accepts_only_finalized_shape(tmp_path):
    _, value, _, _, _, _, _ = _scope(tmp_path)
    schema = p.load_json(p.CONTRACT / "p4-qualification-case-receipt.schema.json")
    Draft202012Validator({"$defs": schema["$defs"],
                           "$ref": "#/$defs/p4_actual_accounting"}).validate(value)
    with pytest.raises(ValidationError):
        Draft202012Validator({"$defs": schema["$defs"],
                              "$ref": "#/$defs/p4_actual_accounting"}).validate(
            {**value, "status": "open"})


def test_actual_accounting_expected_returns_bound_context(tmp_path):
    _, value, expected, effect, _, _, _ = _scope(tmp_path)
    case = {
        "case_id": "Q8-004",
        "profile": "p4-small-completion-summary/v1",
        "command": ["python", "scripts/dev/lite/dev_storage_real_lifecycle_case.py",
                    "security-assurance", "archive"],
        "resource_budget": {"seconds": 10},
    }
    row = {
        "case_id": "Q8-004",
        "qualification_run_id": "a" * 32,
        "executor_id": "e" * 64,
        "source_head": "b" * 40,
        "source_tree": "c" * 40,
        "lifecycle_observation": effect,
    }
    measured = {"scope_identity": "1" * 64, "accounting": value}
    result = cases._actual_accounting_expected(
        row, case, {**expected, "workspace": "1" * 64}, measured)
    assert result["case_id"] == "Q8-004"
    assert result["qualification_run_id"] == "a" * 32
    assert result["resource_scope_identity"] == measured["scope_identity"]
    assert result["scope_identity"] == value["scope_identity"]
    assert result["boundary_identity"] == value["boundary_identity"]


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


def test_actual_accounting_rejects_action_substitution(tmp_path):
    _, value, expected, effect, _, _, _ = _scope(tmp_path)
    changed_effect = {**effect, "action": "restore"}
    changed = {**value, "effect_binding": {
        **value["effect_binding"], "action": "restore",
        "effect_observation_digest": accounting.effect_digest(changed_effect)}}
    with pytest.raises(p.PolicyError, match="P4_ACTUAL_ACCOUNTING_OPERATION_CHANGED"):
        accounting.verify_observation(changed, expected,
                                      lifecycle_observation=changed_effect)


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
    assert budget["assurance_profile"] == "standard"
    assert budget["whole_case_resource_required"] is False
    with pytest.raises(p.PolicyError, match="P4_ACTUAL_ACCOUNTING_EVIDENCE_REQUIRED"):
        cases.verify_resources({
            "schema_version": "pocketlab-lite.p4-case-resources/v1",
        }, budget)


def test_child_only_resource_scope_cannot_satisfy_whole_case_lifecycle(tmp_path):
    scope, accounting_value, expected, effect, _, _, _ = _scope(tmp_path)
    budget = cases.resource_limits({
        "case_id": "Q8-004",
        "profile": "p4-small-completion-summary/v1",
        "command": ["python", "scripts/dev/lite/dev_storage_real_lifecycle_case.py",
                     "security-assurance", "archive"],
        "resource_budget": {"seconds": 10},
    })
    capacity_sample = {
        "filesystem_identity": "a" * 64,
        "free_bytes": budget["free_bytes_reserve"],
        "free_inodes": budget["free_inode_reserve"],
    }
    measured = {
        "schema_version": "pocketlab-lite.p4-case-resources/v3",
        "scope_identity": "1" * 64,
        "coverage_status": "delegated_child_processes_only",
        "filesystem_peak_status": "bounded_local_filesystem_blocks_sampled",
        "memory_limit_bytes": budget["memory_bytes"],
        "process_limit": budget["processes"],
        "population_drained": True,
        "oom_kills": 0,
        "process_limit_events": 0,
        "capacity_samples": 2,
        "cpu_usec": 0,
        "peak_memory_bytes": 1,
        "peak_processes": 1,
        "capacity_before": [capacity_sample, capacity_sample.copy()],
        "capacity_minimum_sampled": [capacity_sample.copy(), capacity_sample.copy()],
        "accounting": accounting_value,
        "temporary_peak_bytes": accounting_value["peaks"]["temporary_bytes"],
        "staging_peak_bytes": accounting_value["peaks"]["staging_bytes"],
        "archive_restore_peak_bytes": accounting_value["peaks"]["archive_restore_bytes"],
        "aggregate_peak_bytes": accounting_value["peaks"]["aggregate_incremental_bytes"],
    }
    with pytest.raises(p.PolicyError, match="P4_STANDARD_RESOURCE_EVIDENCE_INCOMPLETE"):
        cases.verify_resources(measured, budget, accounting_context=expected,
                               lifecycle_observation=effect)


def test_virtual_q8_003_remains_separate_from_actual_accounting():
    case = {"resource_budget": {"seconds": 1, "exact_storage_required": True}}
    budget = cases.resource_limits(case)
    assert budget["exact_storage_required"] is True
    assert budget.get("actual_accounting_required") is False


def _physical_proof():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    public_key = Ed25519PrivateKey.generate()
    public = public_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    expected = {
        "case_id": "Q8-004", "qualification_run_id": "a" * 32,
        "source_head": "b" * 40, "source_tree": "c" * 40,
        "producer_id": "security-assurance",
        "artifact_class": "sanitized-validation-summary",
        "profile_id": "p4-small-completion-summary/v1", "operation": "archive",
        "producer_run_id": "d" * 32, "artifact_generation": "d" * 32,
        "workspace": "1" * 64, "resource_scope_identity": "2" * 64,
        "boundary_identity": "3" * 64, "lifecycle_operation_id": "4" * 64,
        "lifecycle_receipt_digest": "5" * 64,
        "effect_observation_digest": "6" * 64, "executor_id": "e" * 64,
    }
    body = {
        "schema_version": accounting_authority.VERSION,
        "proof_id": "0" * 64,
        "authority_id": "dedicated-dev-physical-authority",
        "authority_type": "physical_backing",
        "authority_public_key": public,
        "case_binding": {key: expected[key] for key in (
            "case_id", "qualification_run_id", "executor_id", "source_head", "source_tree",
            "producer_id", "artifact_class", "profile_id", "operation",
            "producer_run_id", "artifact_generation", "workspace",
            "resource_scope_identity", "boundary_identity",
            "lifecycle_operation_id", "lifecycle_receipt_digest",
            "effect_observation_digest")},
        "boundary": {
            "boundary_identity": expected["boundary_identity"],
            "boundary_kind": "dedicated_physical_backing",
            "filesystem_identity": "7" * 64, "mount_identity": "8" * 64,
            "filesystem_type": "ext4", "semantics_digest": "9" * 64,
        },
        "interval": {
            "started_at": "2026-12-08T00:00:00Z",
            "finished_at": "2026-12-08T00:00:01Z",
            "initial_state_digest": "a" * 64,
            "terminal_state_digest": "b" * 64,
            "peak_state_digest": "c" * 64,
        },
        "measurement": {
            "initial_allocated_bytes": 4096, "final_allocated_bytes": 8192,
            "peak_allocated_bytes": 12288, "metadata_allocated_bytes": 512,
            "journal_allocated_bytes": 256, "minimum_free_bytes": 4096,
            "minimum_free_inodes": 128, "service_cpu_usec": None,
            "service_memory_peak_bytes": None, "service_process_peak": None,
            "service_storage_allocated_bytes": None,
        },
        "completeness": True, "unsupported_conditions": [],
        "nonce": "d" * 64, "sequence": 1,
    }
    body["proof_id"] = p.digest({key: value for key, value in body.items()
                                 if key != "proof_id"})
    proof = {"body": body, "signature": public_key.sign(p.canonical(body)).hex()}
    trust = {
        "authority_id": body["authority_id"], "authority_type": body["authority_type"],
        "key_id": __import__("hashlib").sha256(bytes.fromhex(public)).hexdigest(),
        "public_key": public, "boundary_identity": expected["boundary_identity"],
    }
    return proof, expected, trust


def test_independent_accounting_proof_requires_exact_trusted_binding():
    proof, expected, trust = _physical_proof()
    value = accounting_authority.verify(proof, expected, trust)
    assert value["authority_type"] == "physical_backing"
    changed = {**expected, "operation": "restore"}
    with pytest.raises(p.PolicyError, match="P4_ACCOUNTING_PROOF_BINDING_CHANGED"):
        accounting_authority.verify(proof, changed, trust)


def test_independent_accounting_proof_rejects_executor_key_and_replay():
    proof, expected, trust = _physical_proof()
    expected = {**expected, "executor_id": trust["key_id"]}
    with pytest.raises(p.PolicyError, match="P4_ACCOUNTING_AUTHORITY_NOT_INDEPENDENT"):
        accounting_authority.verify(proof, expected, trust)
    seen = set()
    accounting_authority.verify(proof, {**expected, "executor_id": "e" * 64}, trust,
                                seen=seen)
    with pytest.raises(p.PolicyError, match="P4_ACCOUNTING_PROOF_REPLAYED"):
        accounting_authority.verify(proof, {**expected, "executor_id": "e" * 64}, trust,
                                    seen=seen)


def test_independent_accounting_trust_requires_key_identity():
    _, expected, trust = _physical_proof()
    with pytest.raises(p.PolicyError, match="P4_ACCOUNTING_AUTHORITY_KEY_INVALID"):
        accounting_authority.verify(
            _physical_proof()[0], expected,
            {**trust, "key_id": "f" * 64})
