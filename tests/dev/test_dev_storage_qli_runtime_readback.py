"""Deferred QL-I independent runtime-readback regressions; no live service."""
from __future__ import annotations

from pathlib import Path
import sqlite3
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_runtime_readback as readback
import dev_storage_policy as policy


def _binding():
    return {
        "candidate_commit": "a" * 40,
        "baseline_commit": "b" * 40,
        "qualification_run_id": "c" * 32,
        "grant_identity": "d" * 32,
        "target_identity": "1" * 64,
        "session_identity": "session",
        "principal_identity": "principal",
        "operation_id": "e" * 32,
        "purpose": "backend-runtime-promotion",
        "revocation_state": "active",
    }


def _claims():
    return {
        "candidate_sha": "a" * 40,
        "current_production_sha": "b" * 40,
        "grant_id": "d" * 32,
        "checkpoint_sha256": "f" * 64,
        "preflight_sha256": "1" * 64,
        "artifact_sha256": "2" * 64,
        "target_identity": "1" * 64,
    }


def _request(**changes):
    value = {
        "schema_version": readback.VERSION,
        "nonce": "3" * 64,
        "operation_id": "e" * 32,
        "purpose": "promotion",
        "binding": _binding(),
        "claims": _claims(),
    }
    value.update(changes)
    return value


def test_readback_request_binds_the_exact_grant_and_checkpoint():
    purpose, binding, claims = readback._validate_request(_request())
    assert purpose == "promotion"
    assert binding["grant_identity"] == claims["grant_id"]
    assert claims["checkpoint_sha256"] == "f" * 64


@pytest.mark.parametrize("change", [
    {"claims": {**_claims(), "grant_id": "4" * 32}},
    {"claims": {**_claims(), "candidate_sha": "5" * 40}},
    {"claims": {**_claims(), "checkpoint_sha256": "not-a-digest"}},
    {"purpose": "production"},
])
def test_readback_rejects_caller_substitution(change):
    with pytest.raises(readback.ReadbackError):
        readback._validate_request(_request(**change))


def test_readback_rejects_symlinked_runtime_state(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    (root / "state.json").symlink_to(target)
    with pytest.raises(readback.ReadbackError, match="QLI_READBACK_SYMLINK_REJECTED"):
        readback._safe_file(root, "state.json")


def test_readback_rejects_hardlinked_runtime_state(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    (root / "state.json").hardlink_to(target)
    with pytest.raises(readback.ReadbackError, match="QLI_READBACK_STATE_INVALID"):
        readback._safe_file(root, "state.json")


def _authoritative_binding():
    return {
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "branch": "feat/dev-storage-p5-automated-maintenance",
        "candidate_commit": "a" * 40,
        "candidate_tree": "b" * 40,
        "baseline_commit": "c" * 40,
        "workspace_identity": "1" * 64,
        "runtime_identity": "2" * 64,
        "qualification_run_id": "d" * 32,
        "target_identity": "3" * 64,
        "principal_identity": "qli-runtime-d" * 2,
        "session_identity": "session-d",
        "grant_identity": "e" * 32,
        "capability": "runtime-promotion",
        "purpose": "backend-runtime-promotion",
        "artifact_identity": "backend-runtime",
        "artifact_digest": "4" * 64,
        "policy_digest": "5" * 64,
        "policy_revision": "policy-v1",
        "authority_epoch": "authority-v1",
        "delegation_revision": "delegation-v1",
        "resource_scope": {"runtime": {"memory_bytes": 1}},
        "trusted_key_pins": {"runtime": "6" * 64},
        "expires_at": "2099-01-01T00:00:00Z",
        "operation_id": "f" * 32,
        "revocation_state": "active",
    }


def _create_authoritative_database(path, binding):
    backend_binding = {"authority_type": "qualification_machine",
                       "qli_binding": binding}
    binding_digest = policy.digest(backend_binding)
    connection = sqlite3.connect(path)
    connection.executescript("""
        CREATE TABLE qli_qualification_runs (
            run_id TEXT, candidate_commit TEXT, candidate_tree TEXT, baseline_commit TEXT,
            workspace_identity TEXT, runtime_identity TEXT, target_identity TEXT,
            policy_digest TEXT, policy_revision TEXT, authority_epoch TEXT,
            delegation_revision TEXT, principal_identity TEXT, session_identity TEXT,
            grant_identity TEXT, artifact_identity TEXT, artifact_digest TEXT,
            expires_at TEXT, operation_id TEXT, revocation_state TEXT,
            stage_identity TEXT, attempt_identity TEXT, state TEXT, terminal_status TEXT,
            terminal_reason TEXT, updated_at TEXT
        );
        CREATE TABLE lite_lifecycle_release_execution (
            grant_id TEXT, owner_id TEXT, metadata_sha256 TEXT, executor_principal TEXT,
            binding_json TEXT, binding_sha256 TEXT, decision_id TEXT, issued_at TEXT,
            expires_at TEXT, state TEXT, handoff_sha256 TEXT, revoked_at TEXT,
            reason_code TEXT, updated_at TEXT
        );
        CREATE TABLE policy_decisions (
            decision_id TEXT, actor_type TEXT, actor_id TEXT, action_id TEXT,
            target_type TEXT, target_id TEXT, target_revision TEXT, allow INTEGER,
            reason_code TEXT, policy_revision TEXT, occurred_at TEXT
        );
        CREATE TABLE synthetic_principals (
            principal_id TEXT, principal_type TEXT, principal_class TEXT, enabled INTEGER,
            environment_scope TEXT, target_scope TEXT, expires_at TEXT, revoked_at TEXT,
            revoke_reason TEXT
        );
        CREATE TABLE harness_sessions (
            harness_session_id TEXT, principal_id TEXT, purpose TEXT,
            capability_profile TEXT, target_scope TEXT, runtime_id TEXT,
            started_at TEXT, expires_at TEXT, destructive_allowed INTEGER,
            status TEXT, revoked_at TEXT, revoke_reason TEXT
        );
        CREATE TABLE qli_stage_attempts (
            run_id TEXT, stage_identity TEXT, attempt_identity TEXT,
            operation_identity TEXT, state TEXT, binding_digest TEXT,
            observation_digest TEXT, evidence_digest TEXT, recovery_reference TEXT,
            started_at TEXT, terminal_at TEXT, updated_at TEXT
        );
    """)
    values = [binding["qualification_run_id"], binding["candidate_commit"], binding["candidate_tree"],
              binding["baseline_commit"], binding["workspace_identity"], binding["runtime_identity"],
              binding["target_identity"], binding["policy_digest"], binding["policy_revision"],
              binding["authority_epoch"], binding["delegation_revision"], binding["principal_identity"],
              binding["session_identity"], binding["grant_identity"], binding["artifact_identity"],
              binding["artifact_digest"], binding["expires_at"], binding["operation_id"], "active",
              "authority", binding["operation_id"], "running", None, "", "2099-01-01T00:00:00Z"]
    connection.execute("INSERT INTO qli_qualification_runs VALUES (" + ",".join("?" for _ in values) + ")", values)
    connection.execute("INSERT INTO lite_lifecycle_release_execution VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        binding["grant_identity"], binding["principal_identity"], "7" * 64,
        "release-reconciler", policy.canonical(backend_binding).decode(), binding_digest, "decision-1",
        "2098-01-01T00:00:00Z", binding["expires_at"], "prepared", "8" * 64, None, "",
        "2098-01-01T00:00:00Z"))
    connection.execute("INSERT INTO policy_decisions VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
        "decision-1", "synthetic_machine", binding["principal_identity"],
        "lifecycle.release.prepare", "lifecycle_release_preparation", "local_workspace",
        binding_digest, 1, "lifecycle_release_machine_preparation_allowed",
        binding["policy_revision"], "2098-01-01T00:00:00Z"))
    connection.execute("INSERT INTO synthetic_principals VALUES (?,?,?,?,?,?,?,?,?)", (
        binding["principal_identity"], "synthetic_machine", "qualification", 1,
        "qualification", "local_server_host_only", binding["expires_at"], None, ""))
    connection.execute("INSERT INTO harness_sessions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
        binding["session_identity"], binding["principal_identity"],
        "lifecycle.release.prepare.qualification", "runtime-qualifier", "local_server_host_only",
        "qli-runtime-" + binding["qualification_run_id"], "2098-01-01T00:00:00Z",
        binding["expires_at"], 0, "active", None, ""))
    connection.execute("INSERT INTO qli_stage_attempts VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
        binding["qualification_run_id"], "authority", binding["operation_id"],
        binding["operation_id"], "observed", binding_digest, "9" * 64, None, None,
        "2098-01-01T00:00:00Z", "2098-01-01T00:00:01Z", "2098-01-01T00:00:01Z"))
    connection.commit()
    connection.close()


def test_authoritative_readback_reads_backend_grant_opa_session_and_chronology(tmp_path):
    root = tmp_path / "run"
    (root / "state").mkdir(parents=True)
    binding = _authoritative_binding()
    _create_authoritative_database(root / "state" / "pocketlab-lite.sqlite3", binding)
    authoritative = readback._read_authoritative_backend_state(
        root, binding, {"artifact_sha256": binding["artifact_digest"]},
        artifact=binding["artifact_digest"])
    assert authoritative["grant"]["state"] == "prepared"
    assert authoritative["opa_decision"]["allow"] is True
    assert authoritative["machine_session"]["status"] == "active"
    assert authoritative["stage_attempts"][0]["state"] == "observed"
    response = {
        "schema": readback.VERSION, "status": "observed", "request_nonce": "a" * 64,
        "operation_id": binding["operation_id"], "purpose": "promotion",
        "binding_digest": policy.digest(binding),
        "observation": {"schema_version": readback.VERSION,
                        "operation_id": binding["operation_id"], "purpose": "promotion",
                        "qualification_run_id": binding["qualification_run_id"],
                        "grant_id": binding["grant_identity"],
                        "candidate_sha": binding["candidate_commit"],
                        "current_production_sha": binding["baseline_commit"],
                        "artifact_sha256": binding["artifact_digest"],
                        "checkpoint_sha256": "a" * 64, "preflight_sha256": "b" * 64,
                        "journal_digest": "c" * 64, "journal_state": "not_started",
                        "authoritative_backend": authoritative,
                        "authoritative_backend_digest": policy.digest(authoritative),
                        "recovery_chronology": authoritative["stage_attempts"],
                        "newer_write_state": "not_applicable_before_recovery",
                        "convergence_state": "not_started", "state_digest": "d" * 64,
                        "observed_at": "2098-01-01T00:00:00Z", "sanitized": True},
        "issued_at": "2098-01-01T00:00:00Z", "expires_at": "2098-01-01T00:00:30Z",
        "signature": "0" * 128, "public_key": "0" * 64, "sanitized": True,
    }
    policy.validate_schema("qli-runtime-readback", response)
    connection = sqlite3.connect(root / "state" / "pocketlab-lite.sqlite3")
    connection.execute("UPDATE policy_decisions SET allow=0")
    connection.commit()
    connection.close()
    with pytest.raises(readback.ReadbackError, match="QLI_READBACK_BACKEND_POLICY_DECISION_CHANGED"):
        readback._read_authoritative_backend_state(
            root, binding, {"artifact_sha256": binding["artifact_digest"]},
            artifact=binding["artifact_digest"])
