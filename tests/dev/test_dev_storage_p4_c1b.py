"""Increment 2 C1-B filesystem and durable reference recovery regressions."""
from pathlib import Path
import os
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_dependency_authority as dependencies
import dev_storage_execution as execution
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, open_member, relative_dir
from dev_storage_references import consumer_read_leases
from dev_storage_receipts import atomic_record


def owner():
    return {
        "producer_id": "source-packaging",
        "run_id": "a" * 32,
        "artifact_class": "developer-source-package",
        "profile": "p4-managed-compressed-package/v1",
        "workspace": "b" * 64,
        "root_identity": "c" * 64,
        "created_at": "2026-12-07T10:00:00Z",
    }


PARTICIPANTS = ["p4-real-case-preservation", "p4-real-case-readback"]


def test_coverage_cannot_be_self_attested_by_arbitrary_participants(tmp_path):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_COVERAGE_SCOPE_MISMATCH"):
        dependencies.record_reference_coverage(tmp_path, value, "scope-1", ["unregistered-reader"])
    assert dependencies.target_status(tmp_path, value)["reference_complete"] is False
    dependencies.record_reference_coverage(tmp_path, value, "scope-1", PARTICIPANTS)
    assert dependencies.target_status(tmp_path, value)["coverage_complete"] is True


def test_census_change_invalidates_existing_coverage(monkeypatch, tmp_path):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    dependencies.record_reference_coverage(tmp_path, value, "scope-1", PARTICIPANTS)
    import dev_storage_consumer_census as census

    monkeypatch.setattr(census, "entries", lambda: [])
    status = dependencies.target_status(tmp_path, value)
    assert status["coverage_complete"] is False
    assert status["reference_complete"] is False
    assert status["mutation_blocked"] is True


def test_consumer_transaction_phases_are_durable_and_exact(tmp_path):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    with dependencies.consumer_scope(tmp_path, [value], "p4-real-case-readback") as held:
        assert len(held) == 1
        phases = dependencies.list_transaction_records(tmp_path)
        assert {row["state"] for row in phases} == {"prepared", "active"}
        assert dependencies.target_status(tmp_path, value)["active_references"] == held
    phases = dependencies.list_transaction_records(tmp_path)
    assert {row["state"] for row in phases} == {"prepared", "active", "release-prepared", "released"}
    assert dependencies.target_status(tmp_path, value)["active_references"] == []
    assert dependencies.target_status(tmp_path, value)["unresolved_transactions"] == []


def test_interrupted_acquisition_survives_process_restart(tmp_path):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    script = r'''
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[2])
import dev_storage_dependency_authority as d
import dev_storage_policy as p
root = Path(sys.argv[1])
owner = {"producer_id": "source-packaging", "run_id": "a" * 32,
         "artifact_class": "developer-source-package",
         "profile": "p4-managed-compressed-package/v1", "workspace": "b" * 64,
         "root_identity": "c" * 64, "created_at": "2026-12-07T10:00:00Z"}
def interrupted(_root, _relations):
    raise p.PolicyError("P4_TEST_INTERRUPTED")
d._persist_relations = interrupted
try:
    with d.consumer_scope(root, [owner], "p4-real-case-readback"):
        raise AssertionError("interrupted acquisition unexpectedly entered consumption")
except p.PolicyError as exc:
    if str(exc) != "P4_TEST_INTERRUPTED":
        raise
'''
    env = {**os.environ, "PYTHONPATH": str(ROOT / "scripts/dev/lite")}
    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path), str(ROOT / "scripts/dev/lite")],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=20, check=False)
    assert result.returncode == 0, result.stderr
    records = dependencies.list_transaction_records(tmp_path)
    prepared = [row for row in records if row["state"] == "prepared"]
    assert len(prepared) == 1
    transaction_id = prepared[0]["transaction_id"]
    status = dependencies.target_status(tmp_path, value)
    assert status["reference_complete"] is False
    assert transaction_id in status["unresolved_transactions"]
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_SESSION_UNCERTAIN"):
        dependencies.reconcile_consumer_transaction(tmp_path, transaction_id)


def test_symlink_and_hardlink_aliases_fail_closed(tmp_path):
    scope = tmp_path / "scope"
    scope.mkdir()
    scope.chmod(0o700)
    (scope / "regular").write_bytes(b"safe")
    (scope / "regular").chmod(0o600)
    os.link(scope / "regular", scope / "alias")
    os.symlink(scope, tmp_path / "scope-alias")
    with absolute_dir(tmp_path) as root:
        with relative_dir(root, "scope", private=True) as scope_fd:
            with pytest.raises(p.PolicyError, match="P3_HARDLINK_AMBIGUITY"):
                with open_member(scope_fd, "regular", private=True):
                    pass
        with pytest.raises((OSError, p.PolicyError)):
            with relative_dir(root, "scope-alias", private=True):
                pass


def test_open_member_diagnostic_is_bounded_for_unsafe_types(tmp_path, monkeypatch, capsys):
    scope = tmp_path / "scope"
    scope.mkdir(mode=0o700)
    target = tmp_path / "target"
    target.write_bytes(b"target")
    target.chmod(0o600)
    (scope / "alias").symlink_to(target)
    monkeypatch.setenv("P4_CAPTURE_DIAGNOSTICS", "1")
    with absolute_dir(tmp_path) as root:
        with relative_dir(root, "scope", private=True) as scope_fd:
            with pytest.raises(p.PolicyError, match="P3_UNSAFE_MEMBER"):
                with open_member(scope_fd, "alias", private=True):
                    pass
    diagnostic = capsys.readouterr().err
    assert diagnostic.startswith("P4_OPEN_MEMBER_DIAGNOSTIC ")
    assert "alias" not in diagnostic


def test_consumer_lease_rejects_owner_root_substitution(tmp_path):
    run = "a" * 32
    value = {**owner(), "run_id": run, "root_identity": "0" * 64}
    with absolute_dir(tmp_path) as repo:
        with relative_dir(repo, "namespace", create=True, private=True) as namespace:
            with relative_dir(namespace, run, create=True, private=True) as artifact:
                atomic_record(artifact, "owner.json", value)
        with pytest.raises(p.PolicyError, match="P4_REFERENCE_ROOT_CHANGED"):
            with consumer_read_leases(repo, [("namespace", run)],
                                      consumer_id="p4-real-case-readback"):
                pass


def test_dependency_snapshot_changes_are_admission_material(monkeypatch, tmp_path):
    manager = object.__new__(execution.Manager)
    manager.root = tmp_path
    manager.authority = type("Authority", (), {"producer_id": "source-packaging"})()
    states = iter((
        {"snapshot_digest": "a" * 64, "reference_complete": True,
         "mutation_blocked": False},
        {"snapshot_digest": "b" * 64, "reference_complete": True,
         "mutation_blocked": False},
    ))
    monkeypatch.setattr(dependencies, "target_status", lambda _root, _owner: next(states))
    first = manager._dependency_snapshot(owner())
    second = manager._dependency_snapshot(owner())
    assert first["snapshot_digest"] != second["snapshot_digest"]
    assert execution.p.digest(["source", "generation", first]) != execution.p.digest(
        ["source", "generation", second])
