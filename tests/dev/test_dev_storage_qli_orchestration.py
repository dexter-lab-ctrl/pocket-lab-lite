"""Deferred QL-I workflow, recovery, CLI and storage-lifecycle regressions."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib.util
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
from qualification_host_setup import prepare_unprivileged
from qualification_ql_i import RunState, RunStateError
import dev_storage_policy as policy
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
                   "observation_digest": policy.digest(observation), "observation": observation}
    state.record_resource_observation(reservation)
    saved = state.read()["resource_reservation"]
    assert saved["state"] == "observed"
    assert saved["observations"]["Q4-005"]["observation_digest"] == policy.digest(observation)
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
