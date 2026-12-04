from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts/dev/lite/docs_scratch_lifecycle.py"
spec = importlib.util.spec_from_file_location("docs_scratch_lifecycle_test", MODULE_PATH)
lifecycle = importlib.util.module_from_spec(spec)
assert spec and spec.loader
sys.modules[spec.name] = lifecycle
spec.loader.exec_module(lifecycle)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def fixture_repo(tmp_path: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "docs@example.invalid")
    git(repo, "config", "user.name", "Docs Fixture")
    (repo / "src").mkdir()
    (repo / "src/tracked.txt").write_text("tracked\n", encoding="utf-8")
    git(repo, "add", "src/tracked.txt")
    git(repo, "commit", "-q", "-m", "fixture")
    return repo


def start_run(tmp_path: Path):
    repo = fixture_repo(tmp_path)
    scratch = tmp_path / "scratch"
    evidence = tmp_path / "evidence"
    manifest = lifecycle.create_run(repo, scratch_root=scratch, evidence_root=evidence)
    return repo, scratch, evidence, manifest, Path(manifest["manifest_path"])


def test_unique_per_run_allocation_isolated_without_shared_cleanup(tmp_path: Path):
    repo = fixture_repo(tmp_path)
    scratch = tmp_path / "scratch"
    evidence = tmp_path / "evidence"
    first = lifecycle.create_run(repo, scratch_root=scratch, evidence_root=evidence)
    second = lifecycle.create_run(repo, scratch_root=scratch, evidence_root=evidence)
    first_root = Path(first["owned_scratch_path"])
    second_root = Path(second["owned_scratch_path"])
    (first_root / "first.txt").write_text("first", encoding="utf-8")
    (second_root / "second.txt").write_text("second", encoding="utf-8")

    assert first["run_id"] != second["run_id"]
    first_receipt = lifecycle.finalize_run(
        Path(first["manifest_path"]), outcome="success", exit_code=0
    )
    assert first_receipt["cleanup"]["status"] == "removed-owned-disposable-scratch"
    assert not first_root.exists()
    assert second_root.exists()
    assert (second_root / "second.txt").read_text(encoding="utf-8") == "second"


def test_success_cleanup_is_idempotent_and_receipt_is_persistent(tmp_path: Path):
    _repo, _scratch, evidence, manifest, manifest_path = start_run(tmp_path)
    run_root = Path(manifest["owned_scratch_path"])
    (run_root / "tmp" / "generated-site.txt").write_text("disposable", encoding="utf-8")

    first = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    second = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)

    assert first == second
    assert not run_root.exists()
    receipt = evidence / "receipts" / f"{manifest['run_id']}.json"
    assert receipt.is_file()
    assert "TMPDIR" not in receipt.read_text(encoding="utf-8")
    assert json.loads(receipt.read_text(encoding="utf-8"))["cleanup"]["removed_owned_scratch"] is True


@pytest.mark.parametrize(
    ("outcome", "exit_code", "state"),
    [
        ("failed", 1, "failed"),
        ("startup-failure", 2, "failed"),
        ("interrupted", 130, "interrupted"),
    ],
)
def test_failure_startup_failure_and_interruption_preserve_diagnostics(
    tmp_path: Path, outcome: str, exit_code: int, state: str,
):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    run_root = Path(manifest["owned_scratch_path"])
    diagnostics = run_root / "diagnostics/failure.log"
    diagnostics.write_text("preserve this diagnostic", encoding="utf-8")

    receipt = lifecycle.finalize_run(
        manifest_path,
        outcome=outcome,
        exit_code=exit_code,
        signal_number=signal.SIGINT if outcome == "interrupted" else None,
    )

    assert receipt["lifecycle_state"] == state
    assert receipt["cleanup"]["status"] == "preserved-diagnostics"
    assert run_root.exists()
    assert diagnostics.read_text(encoding="utf-8") == "preserve this diagnostic"


def test_active_owned_process_blocks_cleanup_and_does_not_stop_external_reuse(tmp_path: Path):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    child = subprocess.Popen(["sleep", "60"])
    try:
        lifecycle.register_process(manifest_path, role="playwright", pid=child.pid)
        receipt = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
        assert receipt["cleanup"]["status"] == "protected-active-owned-process"
        assert Path(manifest["owned_scratch_path"]).exists()
    finally:
        child.send_signal(signal.SIGTERM)
        child.wait(timeout=5)


def test_active_lease_blocks_cleanup(tmp_path: Path):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["active_leases"] = [{"lease_id": "fixture-lease"}]
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    receipt = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert receipt["cleanup"]["status"] == "protected-active-lease"
    assert Path(manifest["owned_scratch_path"]).exists()


@pytest.mark.parametrize("ownership", ["external", "managed-or-reused"])
def test_external_and_reused_servers_are_never_owned_by_cleanup(tmp_path: Path, ownership: str):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    lifecycle.update_server_ownership(manifest_path, ownership)
    receipt = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert receipt["server_ownership"] == ownership
    assert receipt["cleanup"]["removed_owned_scratch"] is True


def test_pid_reuse_start_identity_is_treated_as_stale(tmp_path: Path):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    child = subprocess.Popen(["sleep", "60"])
    try:
        lifecycle.register_process(manifest_path, role="playwright", pid=child.pid)
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        payload["owned_subprocesses"][0]["start_identity"] = "proc-start:not-the-same-process"
        manifest_path.write_text(json.dumps(payload), encoding="utf-8")
        receipt = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
        assert receipt["cleanup"]["removed_owned_scratch"] is True
    finally:
        child.send_signal(signal.SIGTERM)
        child.wait(timeout=5)


def test_missing_and_corrupt_manifest_leave_run_root_untouched(tmp_path: Path):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    run_root = Path(manifest["owned_scratch_path"])
    manifest_path.unlink()
    with pytest.raises(lifecycle.LifecycleSafetyError):
        lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert run_root.exists()

    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path / "corrupt")
    run_root = Path(manifest["owned_scratch_path"])
    manifest_path.write_text("not-json", encoding="utf-8")
    with pytest.raises(lifecycle.LifecycleSafetyError):
        lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert run_root.exists()


def test_path_traversal_and_symlink_escape_are_protected(tmp_path: Path):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    outside = tmp_path / "outside"
    outside.mkdir()
    payload["owned_scratch_path"] = str(outside / "../outside")
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(lifecycle.LifecycleSafetyError):
        lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert outside.exists()

    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path / "symlink")
    run_root = Path(manifest["owned_scratch_path"])
    outside = tmp_path / "symlink-outside"
    outside.mkdir()
    try:
        (run_root / "escape").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symbolic links are unavailable on this test filesystem")
    with pytest.raises(lifecycle.LifecycleSafetyError):
        lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert run_root.exists()
    assert outside.exists()


def test_nested_mount_and_cleanup_permission_errors_are_protected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    run_root = Path(manifest["owned_scratch_path"])
    original_metadata = lifecycle._entry_metadata

    def foreign_device(entry):
        metadata = original_metadata(entry)
        values = list(metadata)
        values[2] = metadata.st_dev + 1
        return os.stat_result(values)

    monkeypatch.setattr(lifecycle, "_entry_metadata", foreign_device)
    with pytest.raises(lifecycle.LifecycleSafetyError):
        lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert run_root.exists()

    monkeypatch.setattr(lifecycle, "_entry_metadata", original_metadata)
    _repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path / "permission")
    run_root = Path(manifest["owned_scratch_path"])
    monkeypatch.setattr(lifecycle.shutil, "rmtree", lambda _path: (_ for _ in ()).throw(PermissionError("blocked")))
    receipt = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert receipt["lifecycle_state"] == "completed-cleanup-blocked"
    assert receipt["cleanup"]["status"] == "cleanup-permission-or-filesystem-error"
    assert run_root.exists()


def test_tracked_source_and_unknown_scratch_are_not_removed(tmp_path: Path):
    repo, _scratch, _evidence, manifest, manifest_path = start_run(tmp_path)
    tracked = repo / "src/tracked.txt"
    unknown = repo / ".pocketlab-dev/tmp/playwright/unknown-root"
    unknown.mkdir(parents=True)
    (unknown / "keep.txt").write_text("keep", encoding="utf-8")
    receipt = lifecycle.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert receipt["cleanup"]["removed_owned_scratch"] is True
    assert tracked.read_text(encoding="utf-8") == "tracked\n"
    assert (unknown / "keep.txt").exists()


def test_scratch_override_precedence_and_no_nas_dependency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    repo = fixture_repo(tmp_path)
    explicit = tmp_path / "explicit"
    monkeypatch.setenv("POCKETLAB_DEV_TMPDIR", str(explicit))
    monkeypatch.setenv("TMPDIR", str(tmp_path / "ignored-tmp"))
    assert lifecycle.configured_scratch_root(repo) == explicit.resolve()
    monkeypatch.delenv("POCKETLAB_DEV_TMPDIR")
    assert lifecycle.configured_scratch_root(repo) == (tmp_path / "ignored-tmp").resolve()
    assert "nas" not in str(lifecycle.configured_scratch_root(repo)).lower()


def test_documentation_runner_and_config_keep_reports_separate_from_owned_scratch():
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    runner = (ROOT / "scripts/dev/lite/run-docs-tests.py").read_text(encoding="utf-8")
    server = (ROOT / "scripts/dev/lite/docs_mkdocs_server.py").read_text(encoding="utf-8")
    config = (ROOT / "playwright.docs.config.ts").read_text(encoding="utf-8")
    tasks = (ROOT / "tasks/Taskfile.docs.yml").read_text(encoding="utf-8")

    assert "run-docs-tests.py" in package["scripts"]["test:docs"]
    assert "create_run" in runner
    assert "finalize_run" in runner
    assert "POCKETLAB_DOCS_RUN_MANIFEST" in runner
    assert "register_process" in server
    assert "site_dir:" in server
    assert "POCKETLAB_DOCS_RUN_SCRATCH" in config
    assert "reuseExistingServer: !process.env.CI" in config
    assert "lite:test:docs:" in tasks
    assert "playwright-mcp" not in runner
    assert "rm -rf" not in runner
