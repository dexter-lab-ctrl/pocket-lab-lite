from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import time
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "scripts/dev/lite/run-coordinated-runtime-qualification.py"
CONTROLLER = ROOT / "scripts/dev/lite/qualification_controller.py"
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


def _controller_module():
    spec = importlib.util.spec_from_file_location("pocketlab_qualification_controller_test", CONTROLLER)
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


def test_qualification_owner_session_policy_is_bounded_and_not_auth_bypass():
    runner = _runner_module()
    source = RUNNER.read_text(encoding="utf-8")
    assert runner.QUALIFICATION_OWNER_SESSION_IDLE_SECONDS == 7 * 24 * 60 * 60
    assert runner.QUALIFICATION_OWNER_SESSION_ABSOLUTE_SECONDS == 30 * 24 * 60 * 60
    assert '"POCKETLAB_TEST_AUTH_BYPASS": "0"' in source
    assert '"POCKETLAB_QUALIFICATION_OWNER_SESSION_POLICY": "bounded-long-lived"' in source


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


def test_baseline_pwa_identity_reconciles_verified_archive_without_database_mutation(tmp_path: Path):
    controller = _controller_module()
    baseline = "0123456789abcdef0123456789abcdef01234567"
    tag = "lite-2026.12.02.663"
    run_root = tmp_path / "run"
    run_root.mkdir()
    pwa = run_root / "pwa_dist"
    target = pwa / "releases" / "source-bootstrap-20261202151727"
    target.mkdir(parents=True)
    (pwa / "current").symlink_to(target, target_is_directory=True)
    archive = run_root / "baseline-assets" / "assets" / "dist.zip"
    manifest_path = archive.with_name("pocketlab-lite-release.json")
    checksums_path = archive.with_name("checksums.txt")
    archive.parent.mkdir(parents=True)
    embedded = {
        "product": "pocket-lab-lite",
        "schema_version": 1,
        "install_mode": "release",
        "release_tag": tag,
        "source_commit": baseline,
        "target": "web-pwa",
    }
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("index.html", "<html></html>")
        bundle.writestr("manifest.webmanifest", "{}")
        bundle.writestr("pocketlab-lite-build.json", json.dumps(embedded, sort_keys=True, separators=(",", ":")))
    artifact_sha = hashlib.sha256(archive.read_bytes()).hexdigest()
    manifest = {
        "product": "pocket-lab-lite",
        "schema_version": 1,
        "release_tag": tag,
        "artifact": "dist.zip",
        "artifact_sha256": artifact_sha,
        "source_commit": baseline,
        "source_repository": "dexter-lab-ctrl/pocket-lab-lite",
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    checksums_path.write_text(
        f"{artifact_sha}  dist.zip\n"
        f"{hashlib.sha256(manifest_path.read_bytes()).hexdigest()}  pocketlab-lite-release.json\n",
        encoding="ascii",
    )
    (target / "pocketlab-lite-build.json").write_text(
        json.dumps({**embedded, "install_mode": "source", "release_tag": "source-bootstrap-20261202151727"}),
        encoding="utf-8",
    )
    result = controller._reconcile_baseline_pwa_identity(
        {"run_root": str(run_root), "baseline_sha": baseline},
        {
            "POCKETLAB_LOCAL_DIST_ZIP": str(archive),
            "POCKETLAB_LOCAL_RELEASE_MANIFEST": str(manifest_path),
            "POCKETLAB_LOCAL_RELEASE_CHECKSUMS": str(checksums_path),
            "POCKETLAB_LOCAL_RELEASE_TAG": tag,
            "POCKET_LAB_PWA_DIR": str(pwa),
        },
    )
    assert result["status"] == "PASS"
    assert json.loads((target / "pocketlab-lite-build.json").read_text(encoding="utf-8")) == embedded
    marker = json.loads((pwa / "installed-release-identity.json").read_text(encoding="utf-8"))
    assert marker["verified"] is True
    assert marker["source_commit"] == baseline
    assert marker["artifact_sha256"] == artifact_sha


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


def test_live_cutover_keeps_a_run_owned_baseline_recovery_snapshot(tmp_path: Path):
    controller = _controller_module()
    run_root = tmp_path / "run"
    state = run_root / "state"
    run_root.mkdir()
    state.mkdir()
    database = state / "pocketlab-lite.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, name TEXT, applied_at TEXT, checksum TEXT)")
        connection.execute("INSERT INTO schema_migrations VALUES (63, 'baseline', 'now', 'checksum')")
        connection.commit()
    run = {
        "run_id": "run-test",
        "run_root": str(run_root),
        "baseline_sha": "a" * 40,
        "candidate_sha": "b" * 40,
        "expires_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600)),
        "paths": {
            "baseline": "baseline",
            "candidate": "candidate",
            "runtime": "runtime",
            "state": "state",
            "base_dir": "base",
            "evidence": "evidence",
            "manifest": "qualification-run.json",
        },
    }
    result = controller._prepare_baseline_recovery_snapshot(run)
    snapshot = run_root / result["database"]
    assert result["status"] == "PASS"
    assert result["schema"] == 63
    assert snapshot.is_file()
    with sqlite3.connect(snapshot) as connection:
        assert connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 63


def test_live_recovery_uses_baseline_checkpoint_and_finalizes_claim_before_restore():
    source = (ROOT / "scripts/dev/lite/coordinated_runtime_promotion.py").read_text(encoding="utf-8")
    native = (ROOT / "scripts/dev/lite/backend_runtime_promotion.py").read_text(encoding="utf-8")
    assert '"POCKETLAB_QUALIFICATION_RECOVERY_DATABASE"' in source
    assert '"control_checkpoint_sha256"' in source
    assert '"checkpoint_source": "run_owned_baseline_generation"' in source
    assert "finalize_recovery_claim" in source
    assert "finalize_recovery_claim = getattr(self.adapter, \"finalize_recovery_claim\", None)" in native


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
