"""Unprivileged C3 service-boundary fixtures for the QL-I transition review."""
import base64
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import dev_storage_policy as p
from dev_storage_anchor_service import Ledger
from dev_storage_trust_anchor import Client, VERSION


WORKSPACE = "a" * 64
SOURCE = "b" * 40
TREE = "c" * 40
BASELINE = "d" * 40
POLICY = "e" * 64
RUNTIME = "f" * 64
TARGET = "1" * 64
RUN = "2" * 32
GRANT = "3" * 32


def _public(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _b64(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _fixture():
    service_key = Ed25519PrivateKey.generate()
    reviewer_key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    def exchange(request):
        body = ledger.dispatch(request)
        return {"body": body, "signature": service_key.sign(p.canonical(body)).hex()}
    client = Client(_public(service_key), exchange)
    empty = {"workspace": WORKSPACE, "trust": None, "scopes": {}}
    first = {**empty, "trust": {"generation": 1, "head": "4" * 64}}
    # Build the independently retained predecessor through the ordinary P4
    # bootstrap path. The QL-I review is required only for the QL-I scope.
    pending = client.prepare(empty, first, scope="trust", generation=0,
                             transition="bootstrap", at="2026-12-01T00:00:00Z",
                             previous_record=None)
    client.commit(first, pending)
    current, _, _ = ledger.state()
    scope = "pocketlab-lite:ql-i"
    state = current["state"]
    next_state = {
        "workspace": WORKSPACE,
        "trust": dict(state["trust"]),
        "scopes": {**state["scopes"], scope: {
            "generation": 1, "head": "5" * 64, "revoked": False,
        }},
    }
    candidate = {
        "schema_version": VERSION,
        "workspace": WORKSPACE,
        "sequence": current["sequence"] + 1,
        "previous": p.digest(current),
        "state_digest": p.digest(next_state),
        "state": next_state,
        "previous_record": None,
        "trust_generation": next_state["trust"]["generation"],
        "scope": scope,
        "activation_generation": 1,
        "revoked": False,
        "transition": "activated",
        "at": "2026-12-02T00:00:00Z",
    }
    expires = (datetime.now(timezone.utc) + timedelta(minutes=20)).isoformat().replace("+00:00", "Z")
    context = {
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "branch": "feat/dev-storage-p5-automated-maintenance",
        "candidate_commit": SOURCE,
        "candidate_tree": TREE,
        "baseline_commit": BASELINE,
        "workspace_identity": WORKSPACE,
        "runtime_identity": RUNTIME,
        "target_identity": TARGET,
        "policy_digest": POLICY,
        "policy_revision": "policy-v1",
        "authority_epoch": "epoch-v1",
        "delegation_revision": "delegation-v1",
        "resource_scope": {"anchor": {"max_seconds": 10}},
        "trusted_key_pins": {"evidence": "6" * 64},
        "reviewer_public_key": _public(reviewer_key),
    }
    binding = {
        "repository": context["repository"], "branch": context["branch"],
        "candidate_commit": SOURCE, "candidate_tree": TREE, "baseline_commit": BASELINE,
        "workspace_identity": WORKSPACE, "runtime_identity": RUNTIME,
        "qualification_run_id": RUN, "target_identity": TARGET,
        "principal_identity": "qli-executor", "session_identity": "fixture-session",
        "grant_identity": GRANT, "capability": "external-anchor-review",
        "purpose": "qualification-evidence", "artifact_identity": "c3-checkpoint",
        "artifact_digest": candidate["previous"], "policy_digest": POLICY,
        "policy_revision": context["policy_revision"], "authority_epoch": context["authority_epoch"],
        "delegation_revision": context["delegation_revision"],
        "resource_scope": context["resource_scope"],
        "trusted_key_pins": context["trusted_key_pins"], "expires_at": expires,
        "operation_id": "7" * 32, "revocation_state": "active",
    }
    claims = {
        "case_id": "C3-QLI",
        "receipt_digest": p.digest({"qualification_run_id": RUN, "grant_identity": GRANT,
                                     "checkpoint_digest": candidate["previous"]}),
        "artifact_digest": candidate["previous"], "source_commit": SOURCE,
        "source_tree": TREE, "run_id": RUN, "grant_id": GRANT,
        "target_identity": TARGET, "reviewer_attestation": {"observed": True},
        "audit_identity": "qli-independent-c3-review",
    }
    request = {
        "schema_version": "pocketlab-lite.ql-i-independent-authority/v1",
        "nonce": "8" * 64, "operation_id": binding["operation_id"], "purpose": "evidence",
        "binding": binding, "claims": claims,
    }
    receipt = {
        "schema": "pocketlab.backend-promotion-authorization/v1",
        "authority": "qualification-evidence", "purpose": "qualification-evidence",
        "single_use": True, "issued_at": "2026-12-01T00:00:01Z", "expires_at": expires,
        "qualification_authority": "ql-i-independent-signer", "qualification_run_id": RUN,
        "operation_id": binding["operation_id"], "binding_digest": p.digest(binding),
        "policy_digest": POLICY, "policy_revision": context["policy_revision"],
        "authority_epoch": context["authority_epoch"],
        "delegation_revision": context["delegation_revision"], "key_role": "evidence_public_key",
        **claims,
    }
    response = {
        "status": "signed", "request_nonce": request["nonce"],
        "operation_id": request["operation_id"], "purpose": "evidence", "receipt": receipt,
        "signature": _b64(reviewer_key.sign(p.canonical(receipt))),
        "public_key": _b64(bytes.fromhex(_public(reviewer_key))),
        "key_role": "evidence_public_key", "policy_digest": POLICY,
        "audit_digest": p.digest({"operation_id": request["operation_id"],
                                   "purpose": "evidence", "binding": binding}),
    }
    reviewer_binding = {"reviewer": "qli-independent-c3-review",
                        "binding_digest": p.digest(binding),
                        "operation_id": request["operation_id"]}
    review = {
        "schema_version": "pocketlab-lite.qli-c3-transition-review/v1",
        "operation_id": request["operation_id"], "qualification_run_id": RUN,
        "grant_identity": GRANT, "candidate_commit": SOURCE, "candidate_tree": TREE,
        "policy_digest": POLICY, "policy_revision": context["policy_revision"],
        "authority_epoch": context["authority_epoch"],
        "delegation_revision": context["delegation_revision"],
        "transition": candidate["transition"], "scope": scope,
        "predecessor_digest": candidate["previous"], "checkpoint_digest": p.digest(candidate),
        "review_binding_digest": p.digest(binding),
        "reviewer_binding_digest": p.digest(reviewer_binding),
        "receipt_digest": p.digest(receipt), "request": request, "response": response,
    }
    ledger.configure_transition_review(context)
    return ledger, candidate, review


def test_c3_service_requires_signed_operation_review_and_replays_only_exact_commit():
    ledger, candidate, review = _fixture()
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_REVIEW_REQUIRED"):
        ledger.dispatch({"workspace": WORKSPACE, "nonce": "9" * 64,
                         "action": "prepare", "expected": p.digest(ledger.state()[0]),
                         "checkpoint": candidate})
    prepared = ledger.dispatch({"workspace": WORKSPACE, "nonce": "a" * 64,
                                "action": "prepare", "expected": p.digest(ledger.state()[0]),
                                "checkpoint": candidate, "transition_review": review})
    assert prepared["status"] == "ok" and prepared["pending"] == candidate
    committed = ledger.dispatch({"workspace": WORKSPACE, "nonce": "b" * 64,
                                 "action": "commit", "expected": p.digest(candidate),
                                 "checkpoint": candidate, "transition_review": review})
    assert committed["status"] == "ok" and committed["current"] == candidate
    replay = ledger.dispatch({"workspace": WORKSPACE, "nonce": "c" * 64,
                              "action": "commit", "expected": p.digest(candidate),
                              "checkpoint": candidate, "transition_review": review})
    assert replay["status"] == "ok" and replay["current"] == candidate


def test_c3_service_rejects_changed_checkpoint_or_signed_receipt():
    ledger, candidate, review = _fixture()
    changed = {**candidate, "at": "2026-12-03T00:00:00Z"}
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_REVIEW_BINDING_INVALID"):
        ledger.dispatch({"workspace": WORKSPACE, "nonce": "d" * 64,
                         "action": "prepare", "expected": p.digest(ledger.state()[0]),
                         "checkpoint": changed, "transition_review": review})
    bad_response = {**review["response"], "signature": "A" * len(review["response"]["signature"])}
    bad_review = {**review, "response": bad_response}
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_REVIEW_SIGNATURE_INVALID"):
        ledger.dispatch({"workspace": WORKSPACE, "nonce": "e" * 64,
                         "action": "prepare", "expected": p.digest(ledger.state()[0]),
                         "checkpoint": candidate, "transition_review": bad_review})
