"""R01-001-D trust, current-proof and preservation regression source.

IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING.
No live trust service, operational signing key, migration, repair or external
scanner is used by this source. External responses are controlled future-fixture
inputs while the Pocket Lab Lite authority path remains under test.
"""
from __future__ import annotations

import ast
from datetime import timedelta
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_activation as activation
import dev_storage_package_authority as package_authority
import dev_storage_policy as policy
import dev_storage_references as references
import r01_package_d_trust as coverage


def _checkpoint(at="2026-12-15T10:00:00Z"):
    return {
        "schema_version": "pocketlab-lite.p4-trust-anchor-checkpoint/v1",
        "workspace": "a" * 64, "sequence": 3, "previous": "b" * 64,
        "state_digest": "c" * 64, "trust_generation": 1, "scope": "trust",
        "activation_generation": 0, "revoked": False, "transition": "bootstrap",
        "at": at, "previous_record": "d" * 64,
        "state": {"workspace": "a" * 64, "trust": {"generation": 1, "head": "e" * 64}, "scopes": {}},
    }


def test_current_proof_binds_fresh_anchor_to_invocation(monkeypatch):
    checkpoint = _checkpoint()
    calls = []
    monkeypatch.setattr(activation, "_current_anchor",
                        lambda store, root, at, *, read_only=False: calls.append(read_only) or checkpoint)
    monkeypatch.setattr(activation.p, "load_json", lambda path: {"evidence_max_age_seconds": 86400})
    proof = activation.current_proof(None, None, "2026-12-15T10:01:00Z")
    assert calls == [True]
    assert proof["workspace"] == checkpoint["workspace"]
    assert proof["anchor_digest"] == policy.digest(checkpoint)
    assert proof["freshness_seconds"] == 60
    assert proof["execution_authorization"] is False
    assert proof["invocation_digest"] != policy.digest(checkpoint)


def test_current_proof_rejects_stale_or_future_anchor(monkeypatch):
    monkeypatch.setattr(activation, "_current_anchor", lambda *args, **kwargs: _checkpoint("2026-12-01T10:00:00Z"))
    monkeypatch.setattr(activation.p, "load_json", lambda path: {"evidence_max_age_seconds": 86400})
    with pytest.raises(policy.PolicyError, match="P4_CURRENT_PROOF_STALE"):
        activation.current_proof(None, None, "2026-12-15T10:00:00Z")
    monkeypatch.setattr(activation, "_current_anchor", lambda *args, **kwargs: _checkpoint("2026-12-15T11:00:00Z"))
    with pytest.raises(policy.PolicyError, match="P4_CURRENT_PROOF_FUTURE_DATED"):
        activation.current_proof(None, None, "2026-12-15T10:00:00Z")


def test_package_classification_calls_current_proof_for_nonstandard_review(monkeypatch):
    calls = []
    monkeypatch.setattr(package_authority.qualification, "current_body", lambda: None)
    monkeypatch.setattr(package_authority.activation, "current_proof",
                        lambda store, root, at, *, read_only=True: calls.append(read_only) or {
                            "execution_authorization": False})
    monkeypatch.setattr(package_authority.activation, "_trust",
                        lambda store, root, at: {"key": "f" * 128, "key_id": "1" * 64})
    body = {"public_key": "f" * 128, "key_id": "1" * 64}
    assert package_authority._classification_key(None, None, {}, body, "2026-12-15T10:00:00Z")["key_id"] == "1" * 64
    assert calls == [True]


def test_read_only_activation_paths_pass_read_only_fence_in_source():
    source = (ROOT / "scripts/dev/lite/dev_storage_activation.py").read_text()
    tree = ast.parse(source)
    for function_name in ("trust_status", "admit", "historical_admission"):
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == function_name)
        calls = [node for node in ast.walk(function)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                 and node.func.id == "_current_anchor"]
        assert calls and all(any(keyword.arg == "read_only" and isinstance(keyword.value, ast.Constant)
                                  and keyword.value.value is True for keyword in call.keywords) for call in calls)
    anchor_status = next(node for node in tree.body
                         if isinstance(node, ast.FunctionDef) and node.name == "anchor_status")
    receipt_calls = [node for node in ast.walk(anchor_status)
                     if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                     and node.func.id == "_require_migration_receipt"]
    assert receipt_calls and all(any(keyword.arg == "read_only" and isinstance(keyword.value, ast.Constant)
                                     and keyword.value.value is True for keyword in call.keywords)
                                for call in receipt_calls)


@pytest.mark.parametrize("case", coverage.TRUST_CASES)
def test_trust_case_binds_an_actual_conservative_source_guard(case):
    assert case in coverage.TRUST_CASE_SOURCE
    for reference in coverage.TRUST_CASE_SOURCE[case]:
        path_text, separator, symbol = reference.partition(":")
        path = ROOT / path_text
        assert separator and path.is_file()
        assert coverage.symbol_exists(reference)


def test_unknown_external_readers_are_not_closed_by_shared_view():
    owner = {"producer_id": "browser-tests", "artifact_class": "deterministic-completion-summary",
             "profile": "p4-small-completion-summary/v1", "run_id": "a" * 32,
             "workspace": "b" * 64, "root_identity": "c" * 64}
    view = references.shared_view(owner, owner["artifact_class"], profile_reference_digest="d" * 64, holds={})
    assert view["body"]["external_reader_closure"] == "unproven"
    assert view["body"]["source_mutation_admitted"] is False
