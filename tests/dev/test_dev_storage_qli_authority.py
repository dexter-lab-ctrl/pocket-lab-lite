"""Deferred QL-I authority and signer regressions; no live services or grants."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_independent_authority as authority
from qualification_ql_i import RunState, RunStateError


def binding(**changes):
    value = {
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "branch": "feat/dev-storage-p5-automated-maintenance",
        "candidate_commit": "a" * 40,
        "candidate_tree": "b" * 40,
        "baseline_commit": "c" * 40,
        "workspace_identity": "d" * 64,
        "runtime_identity": "e" * 64,
        "qualification_run_id": "f" * 32,
        "target_identity": "1" * 64,
        "principal_identity": "qli-runtime-principal",
        "session_identity": "qli-session",
        "grant_identity": "a" * 32,
        "capability": "runtime-promotion",
        "purpose": "backend-runtime-promotion",
        "artifact_identity": "backend-runtime",
        "artifact_digest": "2" * 64,
        "policy_digest": "3" * 64,
        "policy_revision": "policy-r1",
        "authority_epoch": "epoch-r1",
        "delegation_revision": "delegation-r1",
        "resource_scope": {"cpu_seconds": 10},
        "trusted_key_pins": {"promotion": "4" * 64},
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        "operation_id": "5" * 32,
        "revocation_state": "active",
    }
    value.update(changes)
    return value


def promotion_claims():
    return {
        "candidate_sha": "a" * 40,
        "current_production_sha": "c" * 40,
        "target_device_id": "qualification-local",
        "target_schema": 1,
        "artifact_sha256": "2" * 64,
        "checkpoint_sha256": "9" * 64,
        "backup_receipt_sha256": "6" * 64,
        "restore_receipt_sha256": "7" * 64,
        "preflight_sha256": "8" * 64,
        "grant_id": "a" * 32,
        "target_identity": "1" * 64,
        "audit_identity": "qli-test-audit",
    }


def evidence_binding(**changes):
    return binding(purpose="qualification-evidence", capability="producer-review",
                   artifact_identity="Q4-005", **changes)


def evidence_claims():
    return {
        "case_id": "Q4-005", "receipt_digest": "6" * 64,
        "artifact_digest": "2" * 64, "source_commit": "a" * 40,
        "source_tree": "b" * 40, "run_id": "f" * 32,
        "grant_id": "a" * 32, "target_identity": "1" * 64,
        "reviewer_attestation": {"schema_version": "pocketlab-lite.qtc-producer-review-attestation/v1"},
        "audit_identity": "qli-test-evidence",
    }


def test_purpose_limited_request_binds_all_claims():
    document = authority.request_document(
        purpose="promotion", binding=binding(), claims=promotion_claims(), nonce="9" * 64)
    assert document["schema_version"] == authority.VERSION
    assert document["operation_id"] == "5" * 32
    assert document["binding"]["purpose"] == "backend-runtime-promotion"


def test_evidence_request_uses_its_own_exact_claim_contract():
    document = authority.request_document(
        purpose="evidence", binding=evidence_binding(), claims=evidence_claims(), nonce="9" * 64)
    assert document["binding"]["purpose"] == "qualification-evidence"
    assert document["claims"]["artifact_digest"] == "2" * 64


@pytest.mark.parametrize("changes,error", [
    ({"expires_at": (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat().replace("+00:00", "Z")},
     "QLI_AUTHORITY_EXPIRED"),
    ({"purpose": "production-signing"}, "QLI_AUTHORITY_PURPOSE_BINDING_INVALID"),
    ({"grant_identity": "b" * 32}, "QLI_AUTHORITY_GRANT_BINDING_INVALID"),
])
def test_authority_rejects_expiry_purpose_and_grant_substitution(changes, error):
    altered = binding(**changes)
    with pytest.raises(authority.AuthorityError, match=error):
        authority.request_document(purpose="promotion", binding=altered, claims=promotion_claims())


@pytest.mark.parametrize("field,value,error", [
    ("candidate_tree", "a" * 64, "QLI_AUTHORITY_SOURCE_BINDING_INVALID"),
    ("operation_id", "not-an-operation", "QLI_AUTHORITY_OPERATION_INVALID"),
    ("revocation_state", "revoked", "QLI_AUTHORITY_REVOKED"),
    ("purpose", "production-signing", "QLI_AUTHORITY_PURPOSE_BINDING_INVALID"),
])
def test_signer_rejects_changed_or_unsafe_binding(field, value, error):
    altered = binding(**{field: value})
    with pytest.raises(authority.AuthorityError, match=error):
        authority.request_document(purpose="promotion", binding=altered, claims=promotion_claims())


def test_run_state_rejects_uncertain_stage_replay(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    state.start("runtime_promotion", operation_id="a" * 32)
    with pytest.raises(RunStateError, match="QLI_STAGE_EFFECT_UNCERTAIN"):
        state.start("runtime_promotion", operation_id="b" * 32)


def test_run_state_terminal_readback_is_immutable(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    state.start("host", operation_id="a" * 32)
    state.terminal("host", {"status": "blocked", "reason": "fixture", "sanitized": True})
    with pytest.raises(RunStateError, match="QLI_STAGE_READBACK_CHANGED"):
        state.terminal("host", {"status": "blocked", "reason": "changed", "sanitized": True})


def test_run_state_rejects_production_authorization_in_observation(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    state.start("host", operation_id="a" * 32)
    with pytest.raises(RunStateError, match="QLI_PRODUCTION_BOUNDARY_VIOLATION"):
        state.terminal("host", {"status": "blocked", "production_access": True})


def test_authority_binding_cannot_be_replaced(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    state.bind_authority(binding())
    with pytest.raises(RunStateError, match="QLI_AUTHORITY_BINDING_CHANGED"):
        state.bind_authority(binding(principal_identity="other-principal"))


def test_independent_ledger_replays_only_the_exact_persisted_response(tmp_path):
    ledger = authority._Ledger(tmp_path / "signer.sqlite3")
    request_digest = "a" * 64
    response = {"status": "signed", "operation_id": "b" * 32,
                "request_nonce": "c" * 64}
    assert ledger.reserve("b" * 32, "c" * 64, "evidence", request_digest) is None
    assert ledger.complete("b" * 32, "c" * 64, "evidence", request_digest, response) == response
    assert ledger.reserve("b" * 32, "c" * 64, "evidence", request_digest) == response
    with pytest.raises(authority.AuthorityError, match="QLI_AUTHORITY_OPERATION_REPLAYED"):
        ledger.reserve("b" * 32, "d" * 64, "evidence", request_digest)
