from __future__ import annotations

import importlib.util
from pathlib import Path
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "scripts/dev/lite/run-coordinated-runtime-qualification.py"
TASKS = ROOT / "tasks/Taskfile.lite.yml"


def _runner_module():
    spec = importlib.util.spec_from_file_location("pocketlab_coordinated_runtime_test", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _coordinated_module():
    source = ROOT / "scripts/dev/lite/coordinated_runtime_promotion.py"
    spec = importlib.util.spec_from_file_location("pocketlab_coordinated_runtime_promotion_test", source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_coordinated_runtime_runner_is_exact_sha_and_fail_closed():
    source = RUNNER.read_text(encoding="utf-8")
    assert "candidate checkout is not clean" in source
    assert "candidate checkout does not match requested SHA" in source
    assert "human_owner_authorization_required" in source
    assert '"production_execution": False' in source
    assert "physical_android" in source
    assert "POCKETLAB_TEST_AUTH_BYPASS" in source
    assert "POCKETLAB_QUALIFICATION_PM2_ALLOW_SERVICES" in source


def test_coordinated_runtime_task_is_repository_owned():
    tasks = TASKS.read_text(encoding="utf-8")
    assert "lite:lifecycle:runtime:preflight:" in tasks
    assert "run-coordinated-runtime-qualification.py" in tasks
    assert "CANDIDATE_SHA" in tasks


def test_coordinated_runtime_binds_supervisor_nats_probe_to_isolated_port():
    source = RUNNER.read_text(encoding="utf-8")
    assert '"POCKETLAB_NATS_PORT": str(ports["nats"])' in source
    assert '"POCKETLAB_LITE_NATS_PORT": str(ports["nats"])' in source


def test_coordinated_runtime_binds_supervisor_lifecycle_lock_to_run_root():
    source = RUNNER.read_text(encoding="utf-8")
    assert '"POCKETLAB_START_DASHBOARD_LOCK": str(root / "locks" / "start-dashboard.sh.lock")' in source


def test_coordinated_runtime_reconcile_cadence_allows_stable_observations():
    source = RUNNER.read_text(encoding="utf-8")
    assert '"POCKETLAB_RUNTIME_RECONCILE_SECONDS": "20"' in source


def test_resumable_controller_binds_distinct_baseline_and_live_target_identities():
    source = (ROOT / "scripts/dev/lite/qualification_controller.py").read_text(encoding="utf-8")
    assert '"POCKETLAB_LITE_SOURCE_COMMIT": str(run["baseline_sha"])' in source
    assert '"POCKETLAB_LITE_SOURCE_COMMIT": str(validated["candidate_sha"])' in source
    assert '"POCKETLAB_COORDINATED_LIVE_QUALIFICATION": "1"' in source


def test_qualification_trust_refreshes_use_fresh_worker_operation_ids():
    source = (ROOT / "scripts/dev/lite/qualification_controller.py").read_text(encoding="utf-8")
    assert '"qualification-trust-" + str(validated["run_id"]) + "-" + secrets.token_hex(8)' in source
    assert '"qualification-candidate-trust-" + str(validated["run_id"]) + "-" + secrets.token_hex(8)' in source


def test_qualification_candidate_packages_exact_installable_source_profile(tmp_path: Path):
    runner = _runner_module()
    commit = runner._git(ROOT, "rev-parse", "HEAD")
    assets = tmp_path / "assets"
    assets.mkdir()
    declaration = runner._package_coordinated_source(
        repo=ROOT,
        source=ROOT,
        commit=commit,
        assets=assets,
    )
    assert declaration is not None
    assert declaration["profile"] == "runtime-install-v1"
    archive = assets / declaration["artifact"]
    assert declaration["sha256"] == runner._sha256(archive)
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
    assert "pocket-lab-final-structure/runtime/runtime-dependencies.json" in names
    assert all(not name.startswith((".git/", "docs/", ".pocketlab-dev/")) for name in names)


def test_resumable_cutover_owns_worker_handoff_and_database_quiescence():
    source = (ROOT / "scripts/dev/lite/qualification_controller.py").read_text(encoding="utf-8")
    assert "_ensure_prepared_handoff(validated, str(grant_id))" in source
    assert "candidate_trust_check(validated)" in source
    assert "_wait_for_candidate_database_quiescence(validated)" in source
    assert '"prepare-coordinated"' in source
    assert "POCKETLAB_RELEASE_PROMOTION_KEY_SHA256" in source
    assert "POCKETLAB_RELEASE_RECOVERY_KEY_SHA256" in source
    assert "BEGIN IMMEDIATE" in source
    assert "execution_handoff_unavailable" in source


def test_live_qualification_interrupt_is_durable_and_disabled_by_default(monkeypatch):
    runner = _coordinated_module()

    class QualificationInterruption(Exception):
        def __init__(self, reason_code, message):
            self.reason_code = reason_code
            super().__init__(message)

    class Native:
        PromotionError = QualificationInterruption

    monkeypatch.delenv("POCKETLAB_QUALIFICATION_INTERRUPT_AFTER", raising=False)
    monkeypatch.setenv("POCKETLAB_COORDINATED_LIVE_QUALIFICATION", "1")
    runner._qualification_interrupt_after(Native, "pointer_and_database_promoted")

    monkeypatch.setenv("POCKETLAB_QUALIFICATION_INTERRUPT_AFTER", "pointer_and_database_promoted")
    with pytest.raises(QualificationInterruption) as raised:
        runner._qualification_interrupt_after(Native, "pointer_and_database_promoted")
    assert raised.value.reason_code == "qualification_interrupted"

    monkeypatch.setenv("POCKETLAB_QUALIFICATION_INTERRUPT_AFTER", "not-a-phase")
    with pytest.raises(QualificationInterruption) as invalid:
        runner._qualification_interrupt_after(Native, "pointer_and_database_promoted")
    assert invalid.value.reason_code == "qualification_interrupt_phase_invalid"

    monkeypatch.delenv("POCKETLAB_COORDINATED_LIVE_QUALIFICATION", raising=False)
    monkeypatch.setenv("POCKETLAB_QUALIFICATION_INTERRUPT_AFTER", "pointer_and_database_promoted")
    with pytest.raises(QualificationInterruption) as unisolated:
        runner._qualification_interrupt_after(Native, "pointer_and_database_promoted")
    assert unisolated.value.reason_code == "qualification_interrupt_not_isolated"
