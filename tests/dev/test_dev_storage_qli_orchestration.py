"""Deferred QL-I workflow, recovery, CLI and storage-lifecycle regressions."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib.util
import json
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
from qualification_host_setup import prepare_unprivileged
from qualification_ql_i import RunState, RunStateError
import dev_storage_policy as policy_module
import dev_storage_archive as archive

spec = importlib.util.spec_from_file_location(
    "r01_live_qualification", ROOT / "scripts/dev/lite/run-r01-live-qualification.py")
driver = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(driver)


def binding():
    return {
        "repository": "dexter-lab-ctrl/pocket-lab-lite", "branch": "feature",
        "candidate_commit": "a" * 40, "candidate_tree": "b" * 40,
        "baseline_commit": "c" * 40, "workspace_identity": "d" * 64,
        "runtime_identity": "e" * 64, "qualification_run_id": "f" * 32,
        "target_identity": "1" * 64, "principal_identity": "pending-machine",
        "session_identity": "pending-session", "grant_identity": "a" * 32,
        "capability": "qualification-machine",
        "purpose": "backend-runtime-promotion", "artifact_identity": "backend-runtime",
        "artifact_digest": "2" * 64, "policy_digest": "3" * 64,
        "policy_revision": "r1", "authority_epoch": "e1", "delegation_revision": "d1",
        "resource_scope": {"cpu_seconds": 1}, "trusted_key_pins": {"promotion": "4" * 64},
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        "operation_id": "5" * 32, "revocation_state": "active",
    }


def test_orchestration_recovery_marks_started_stage_uncertain(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    state.start("runtime_recovery", operation_id="a" * 32)
    observed = state.reconcile()
    assert observed["recovery_required"] is True
    assert observed["uncertain_stages"] == ["runtime_recovery"]


def test_run_state_read_does_not_create_or_modify_lock_state(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    assert not state.lock_path.exists()
    state.read()
    assert not state.lock_path.exists()


def test_effect_records_success_and_does_not_replay_observed_stage(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    calls = []

    def action():
        calls.append("called")
        return {"status": "ready", "production_access": False, "sanitized": True}

    assert state.effect("host", action)["status"] == "ready"
    assert state.effect("host", lambda: pytest.fail("observed effect replayed"))["status"] == "ready"
    assert calls == ["called"]
    assert state.read()["stages"]["host"]["state"] == "observed"


def test_effect_failure_leaves_a_durable_uncertain_stage(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    with pytest.raises(RuntimeError, match="external effect failed"):
        state.effect("host", lambda: (_ for _ in ()).throw(RuntimeError("external effect failed")))
    assert state.read()["stages"]["host"]["state"] == "started"
    with pytest.raises(RunStateError, match="QLI_STAGE_EFFECT_UNCERTAIN"):
        state.effect("host", lambda: pytest.fail("uncertain effect replayed"))


def test_producer_evidence_cannot_skip_runtime_preparation_or_anchor_review(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    for stage in ("host", "authority", "github", "pypi", "anchor"):
        state.effect(stage, lambda: {"status": "ready", "production_access": False,
                                     "sanitized": True})
    with pytest.raises(RunStateError, match="QLI_STAGE_PREREQUISITE_INCOMPLETE"):
        state.effect("runtime_promotion", lambda: pytest.fail("promotion bypassed prerequisites"))
    assert state.read()["stages"]["runtime_promotion"]["state"] == "never_started"


def test_ql_v03_dispatch_is_source_limited_to_producers(monkeypatch, tmp_path):
    class FixtureState:
        binding = {"qualification_run_id": "a" * 32}

        def read(self):
            return {"stages": {name: {"state": "never_started"}
                                for name in driver.STAGES}}

    calls = []
    monkeypatch.setattr(driver, "_state_stage",
                        lambda _state, name, action, **_kwargs: (calls.append(name), action())[1])
    monkeypatch.setattr(driver, "_case",
                        lambda *_args, **_kwargs: {"status": "producer_fixture", "production_access": False,
                                                   "sanitized": True})
    policy = {"source_head": "b" * 40, "source_tree": "c" * 40,
              "workspace": "d" * 64, "repository": "fixture", "branch": "fixture",
              "contracts_digest": "e" * 64}
    result = driver._pipeline(FixtureState(), tmp_path, policy, "f" * 64,
                              selected_stages=driver.QL_V_STAGES["QL-V03"])
    assert calls == ["github", "pypi"]
    assert result["stages"]


def test_ql_v04_dispatch_is_source_limited_to_external_trust_readback(monkeypatch, tmp_path):
    class FixtureState:
        binding = {"qualification_run_id": "a" * 32}

        def read(self):
            return {"stages": {name: {"state": "never_started"}
                                for name in driver.STAGES}}

    calls = []
    observations = []
    monkeypatch.setattr(driver, "_state_stage",
                        lambda _state, name, action, **_kwargs: (
                            calls.append(name), observations.append(action()), observations[-1])[2])
    monkeypatch.setattr(driver, "_case",
                        lambda *_args, **_kwargs: pytest.fail("QL-V04 must not run a producer"))
    import qualification_anchor as anchor
    checkpoint = {"schema_version": "fixture-anchor/v1", "sequence": 1,
                  "state": {"workspace": "fixture", "scopes": {}}}
    checkpoint_digest = policy_module.digest(checkpoint)
    monkeypatch.setattr(anchor, "read_current",
                        lambda *_args, **_kwargs: {
                            "status": "fresh_current_proof", "pending": False,
                            "nonce_bound": True, "replay_rejected_by_service": True,
                            "wrong_peer_rejected_by_client": True,
                            "wrong_key_rejected_by_client": True,
                            "checkpoint": checkpoint,
                            "checkpoint_digest": checkpoint_digest,
                            "sequence": 1,
                            "view": {"current_digest": checkpoint_digest},
                            "production_access": False, "sanitized": True,
                        })
    import qualification_credentials as credentials
    monkeypatch.setattr(credentials, "discover",
                        lambda *_args, **_kwargs: {"status": "credentials-proof",
                                                   "execution_authorization": False,
                                                   "production_access": False, "sanitized": True})
    policy = {"source_head": "b" * 40, "source_tree": "c" * 40,
              "workspace": "d" * 64, "repository": "fixture", "branch": "fixture",
              "contracts_digest": "e" * 64}
    result = driver._pipeline(FixtureState(), tmp_path, policy, "f" * 64,
                              selected_stages=driver.QL_V_STAGES["QL-V04"])
    assert calls == ["anchor"]
    assert observations[0]["status"] == "external_trust_readback"
    assert observations[0]["schema_version"] == driver.EXTERNAL_TRUST_OBSERVATION_VERSION
    assert observations[0]["mutations"] is False
    assert observations[0]["qualification_complete"] is False
    assert result["stages"]


def test_external_trust_checkpoint_consumer_requires_exact_nested_proof():
    expected = binding()
    checkpoint = {"schema_version": "fixture-anchor/v1", "sequence": 7,
                  "state": {"workspace": "fixture", "scopes": {}}}
    digest = policy_module.digest(checkpoint)
    observation = {
        "schema_version": driver.EXTERNAL_TRUST_OBSERVATION_VERSION,
        "status": "external_trust_readback",
        "anchor": {"status": "fresh_current_proof", "pending": False,
                    "nonce_bound": True, "replay_rejected_by_service": True,
                    "wrong_peer_rejected_by_client": True,
                    "wrong_key_rejected_by_client": True,
                    "checkpoint": checkpoint, "checkpoint_digest": digest,
                    "sequence": 7, "view": {"current_digest": digest}},
        "credentials": {"execution_authorization": False,
                        "production_access": False, "sanitized": True},
        "mutations": False, "qualification_complete": False,
        "transition_owner": "QL-V05", "terminal_credential_owner": "QL-V06",
        "qualification_run_id": expected["qualification_run_id"],
        "source_commit": expected["candidate_commit"],
        "source_tree": expected["candidate_tree"],
        "production_access": False, "sanitized": True,
    }
    assert driver._checkpoint_from_external_trust_observation(
        observation, expected_binding=expected) == checkpoint

    wrong_digest = {**observation, "anchor": {
        **observation["anchor"], "checkpoint_digest": "0" * 64}}
    with pytest.raises(driver.Blocked, match="QLI_C3_CHECKPOINT_READBACK_INCOMPLETE"):
        driver._checkpoint_from_external_trust_observation(wrong_digest,
                                                            expected_binding=expected)

    missing_checkpoint = {**observation, "anchor": {
        key: value for key, value in observation["anchor"].items()
        if key != "checkpoint"}}
    with pytest.raises(driver.Blocked, match="QLI_C3_CHECKPOINT_READBACK_INCOMPLETE"):
        driver._checkpoint_from_external_trust_observation(
            missing_checkpoint, expected_binding=expected)


def test_stage_selection_is_rejected_for_read_only_status(monkeypatch):
    assert driver.main(["status", "--stage", "QL-V03", "--json"]) == 2


def test_recovery_reconciles_started_effect_under_exclusive_run_ownership(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    state.start("host", operation_id="a" * 32)
    calls = []

    def readback():
        calls.append("readback")
        assert state.read()["stages"]["host"]["state"] == "started"
        return {"status": "reconciled", "production_access": False, "sanitized": True}

    assert state.recover_effect("host", readback)["status"] == "reconciled"
    assert calls == ["readback"]
    assert state.read()["stages"]["host"]["state"] == "observed"
    assert state.recover_effect("host", lambda: pytest.fail("recovery replayed"))["status"] == "reconciled"


def test_terminal_disposition_does_not_equate_observed_blocked_with_success(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    state.start("host", operation_id="a" * 32)
    state.terminal("host", {"status": "blocked", "reason": "fixture", "sanitized": True})
    with pytest.raises(RunStateError, match="QLI_TERMINAL_STAGE_NOT_SUCCESSFUL"):
        state.terminal_disposition("complete", reason="fixture", cleanup={"state": "done"})


def test_resource_observation_is_durable_and_immutable(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    observation = {
        "schema_version": "pocketlab-lite.p4-case-resources/v3",
        "scope_identity": "1" * 64,
        "population_drained": True,
        "cpu_usec": 1,
        "peak_memory_bytes": 2,
        "peak_processes": 1,
    }
    reservation = {"case_id": "Q4-005", "scope_identity": observation["scope_identity"],
                   "observation_digest": policy_module.digest(observation), "observation": observation}
    state.record_resource_observation(reservation)
    saved = state.read()["resource_reservation"]
    assert saved["state"] == "observed"
    assert saved["observations"]["Q4-005"]["observation_digest"] == policy_module.digest(observation)
    changed = {**observation, "cpu_usec": 3}
    with pytest.raises(RunStateError, match="QLI_RESOURCE_OBSERVATION_DIGEST_INVALID"):
        state.record_resource_observation({**reservation, "observation": changed})


def test_run_state_rejects_changed_source_binding_on_read(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    altered = {**binding(), "candidate_commit": "d" * 40}
    with pytest.raises(RunStateError, match="QLI_RUN_STATE_BINDING_CHANGED"):
        RunState(tmp_path, altered).read()


def test_run_state_cannot_complete_before_all_stages_are_observed(tmp_path):
    state = RunState(tmp_path, binding(), create=True)
    with pytest.raises(RunStateError, match="QLI_TERMINAL_INCOMPLETE"):
        state.terminal_disposition("complete", reason="premature", cleanup={"state": "pending"})


def test_cli_status_does_not_execute_a_started_stage(monkeypatch):
    monkeypatch.setattr(driver, "orchestrate", lambda **kwargs: pytest.fail("status must be read-only"))
    assert driver.main(["status", "--json"]) in {0, 2}


def test_cli_human_and_json_views_share_authoritative_guidance(monkeypatch, capsys):
    report = {"status": "blocked", "reason_code": "QTC_ACTIVE_TRANSACTION",
              "execution_authorization": False, "production_access": False,
              "qualification_execution": "not_started", "sanitized": True}
    monkeypatch.setattr(driver, "status", lambda root: report)
    assert driver.main(["status", "--json"]) == 2
    json_output = capsys.readouterr().out
    json_view = json.loads(json_output)
    assert json_view["guidance"]["preserve_evidence"] is True
    assert "QTC_ACTIVE_TRANSACTION" in json_view["guidance"]["reason_codes"]
    assert "\033[" not in json_output

    assert driver.main(["status"]) == 2
    human_view = capsys.readouterr().out
    assert "NEXT STEPS" in human_view
    assert "QTC_ACTIVE_TRANSACTION" in human_view
    assert "Production access       denied" in human_view


def test_host_setup_never_performs_privileged_preparation():
    report = {"status": "blocked", "execution_authorization": False, "production_access": False,
              "required_admin_action": {"action": "qli-admin-preparation"}}
    result = prepare_unprivileged(ROOT, report)
    assert result["preparation"] == "blocked"
    assert result["host_changes_applied"] is False


def test_runtime_recovery_path_rejects_missing_effect_evidence():
    class Interrupted:
        def reconcile(self):
            return {"uncertain_stages": ["host", "runtime_promotion"]}

        def read(self):
            return {"uncertain_stages": ["host", "runtime_promotion"]}

    with pytest.raises(driver.Blocked, match="QLI_STAGE_EFFECT_UNCERTAIN"):
        driver._recover_started(Interrupted(), None)


def test_storage_observation_does_not_fallback_to_an_unverified_nas():
    observation = archive.nas_observation()
    assert observation["enabled"] is False
    assert observation["fallback_allowed"] is False
    assert observation["reason"] == "P3_NAS_DISABLED"
