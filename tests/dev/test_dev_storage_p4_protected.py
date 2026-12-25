"""Protected producer metadata regressions; no actual runtime, release or cache operations."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_adapters as a
import dev_storage_policy as p
import dev_storage_protected as protected

AT = "2026-12-06T00:00:00Z"


def test_controller_root_marker_is_no_clobber(tmp_path):
    root = tmp_path / "controller"
    root.mkdir(mode=0o700)
    digest = protected.publish_root_owner(root, "qualification-controller", "a" * 24, "b" * 40)
    marker = json.loads((root / protected.ROOT_OWNER).read_text())
    assert protected.digest(marker) == digest
    assert marker["execution_authorization"] is False
    assert marker["reference_complete"] is False
    with pytest.raises(FileExistsError):
        protected.publish_root_owner(root, "qualification-controller", "a" * 24, "b" * 40)


def test_validation_projection_excludes_raw_output(tmp_path, monkeypatch):
    payload = {"source_commit": "a" * 40, "exit_code": 1,
               "started_at": AT, "ended_at": AT, "stdout": "private sentinel",
               "command": ["private sentinel"], "artifact_paths": ["private sentinel"]}
    receipt = protected.validation_receipt(payload)
    assert "private sentinel" not in json.dumps(receipt)
    relative = ".pocketlab-dev/validation/p4-receipts/" + "a" * 32 + ".json"
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(receipt))
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    facts = a.observe_selected(tmp_path, [relative], AT)
    row = facts["artifacts"][0]
    assert row["producer_id"] == "security-assurance"
    assert row["signals"]["audit_hold"] is True
    assert row["signals"]["investigation_hold"] is True
    assert row["reference_complete"] is False
    report = p.evaluate(p.load_json(p.CONTRACT / "policy.json"),
                        p.load_json(p.CONTRACT / "producer-registry.json"), facts, AT)
    assert report["decisions"][0]["execution_authorization"] is False


def test_tool_install_receipt_is_not_regeneration_proof(tmp_path, monkeypatch):
    relative = ".pocketlab-dev/tools/documentation-security/receipts/tool.json"
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"tool": "tool", "version": "1", "sha256": "b" * 64}))
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    row = a.observe_selected(tmp_path, [relative], AT)["artifacts"][0]
    assert row["producer_id"] == "developer-tool-cache"
    assert row["regeneration_verified"] is False
    assert row["reference_complete"] is False


def test_coordinated_run_exact_provenance_and_protected_terminal(tmp_path, monkeypatch):
    import dev_storage_runtime_provenance as runtime
    repo = tmp_path / "repo"
    root = tmp_path / "runtime"
    repo.mkdir(mode=0o700)
    root.mkdir(mode=0o700)
    run, commit, tree = "a" * 24, "b" * 40, "c" * 40
    marker = protected.publish_root_owner(root, "coordinated-runtime", run, commit, keep_root=True)
    owner = runtime.publish_start(repo, root, run, commit, tree, marker, True)
    runtime.require_owned_root(repo, root, run, owner)
    with pytest.raises(FileExistsError):
        runtime.publish_start(repo, root, run, commit, tree, marker, True)
    report = {"run_id": run, "candidate_sha": commit, "p4_storage_owner_digest": marker,
              "p4_keep_root": True, "status": "BLOCKED",
              "cleanup": {"status": "PASS", "root_removed": False, "run_owned_services_stopped": True},
              "diagnostic": "private sentinel"}
    runtime.publish_terminal(repo, run, owner, report, root_removed=False)
    relative = runtime.NAMESPACE + "/" + run + "/owner.json"
    terminal = (repo / runtime.NAMESPACE / run / "terminal.json").read_text()
    assert "private sentinel" not in terminal and str(root) not in terminal
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    facts = a.observe_selected(repo, [relative], AT)
    assert len(facts["artifacts"]) == 3
    assert all(not item["reference_complete"] for item in facts["artifacts"])
    assert facts["artifacts"][0]["existence"] == "unknown"
    assert facts["artifacts"][0]["signals"]["operator_pin"] is True
    with pytest.raises(FileExistsError):
        runtime.publish_terminal(repo, run, owner, report, root_removed=False)
    with pytest.raises(p.PolicyError):
        runtime.publish_terminal(repo, run, owner, report, root_removed=True)


def test_managed_package_refuses_without_intent_or_clean_source(tmp_path, monkeypatch):
    import dev_storage_package_producer as producer
    monkeypatch.setattr(p, "ROOT", tmp_path)
    monkeypatch.setattr(producer.package, "_git_identity", lambda repo: ("a" * 40, "b" * 40))
    monkeypatch.setattr(producer.package, "_git_worktree_state", lambda repo: "dirty-tracked")
    with pytest.raises(p.PolicyError, match="P4_EXPLICIT_PACKAGE_CREATION_REQUIRED"):
        producer.create(tmp_path, intent="wrong")
    with pytest.raises(p.PolicyError, match="P4_PACKAGE_CLEAN_SOURCE_REQUIRED"):
        producer.create(tmp_path, intent=producer.INTENT)
    assert not (tmp_path / producer.NAMESPACE).exists()


def test_managed_package_owner_only_is_protected(tmp_path, monkeypatch):
    import dev_storage_package_producer as producer
    run = "a" * 32
    relative = producer.NAMESPACE + "/" + run + "/owner.json"
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    owner = {"schema_version": producer.VERSION, "record_type": "owner", "producer_id": "source-packaging",
             "run_id": run, "workspace": "b" * 64, "root_identity": "c" * 64,
             "source_commit": "d" * 40, "source_tree": "e" * 40, "created_at": AT,
             "artifact_class": "developer-source-package", "promotion_supported": False,
             "reference_complete": False, "execution_authorization": False}
    path.write_text(json.dumps(owner))
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    rows = a.observe_selected(tmp_path, [relative], AT)["artifacts"]
    assert len(rows) == 2
    assert all(row["reference_complete"] is False and row["signals"]["receipt_missing"] is True for row in rows)
    assert all(row["producer_id"] == "source-packaging" for row in rows)


def test_controller_cleanup_refuses_replaced_provenance(tmp_path):
    root = tmp_path / "run"
    root.mkdir(mode=0o700)
    run, commit = "a" * 24, "b" * 40
    marker = protected.publish_root_owner(root, "qualification-controller", run, commit)
    protected.require_root_owner(root, "qualification-controller", run, commit, marker)
    root.rename(tmp_path / "prior")
    root.mkdir(mode=0o700)
    protected.publish_root_owner(root, "qualification-controller", run, commit)
    with pytest.raises(ValueError, match="P4_PROTECTED_ROOT_PROVENANCE_CHANGED"):
        protected.require_root_owner(root, "qualification-controller", run, commit, marker)


def test_cache_reader_writer_lock_is_bounded_and_released(tmp_path):
    from dev_storage_cache_coordination import cache_scope
    root = tmp_path / "cache"
    with cache_scope(root, timeout=0.1):
        with pytest.raises(TimeoutError, match="P4_CACHE_BUSY"):
            with cache_scope(root, timeout=0):
                pass
    with cache_scope(root, timeout=0.1):
        assert root.is_dir()
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with pytest.raises(ValueError, match="P4_CACHE_ROOT_INVALID"):
        with cache_scope(alias):
            pass


def test_real_provider_rejects_bind_alias_coordinates(tmp_path, monkeypatch):
    import os
    import dev_storage_archive as archive
    from dev_storage_fs import absolute_dir
    source, dest = tmp_path / "workspace", tmp_path / "archive"
    source.mkdir(mode=0o700)
    dest.mkdir(mode=0o700)
    with absolute_dir(source) as src, absolute_dir(dest) as dst:
        mappings = {
            src: {"mount_root": Path("/home/dev/workspace"), "mountpoint": source, "device": "8:1"},
            dst: {"mount_root": Path("/home/dev/workspace/state"), "mountpoint": dest, "device": "8:1"},
        }
        monkeypatch.setattr(archive, "mount_details", lambda fd: mappings[fd])
        with pytest.raises(p.PolicyError, match="P4_ARCHIVE_WORKSPACE_ALIAS"):
            archive.assert_disjoint_local(dst, dest, src, source)
        mappings[dst]["mount_root"] = Path("/home/dev/independent")
        archive.assert_disjoint_local(dst, dest, src, source)


def test_managed_cache_generation_retains_protected_proof(tmp_path, monkeypatch):
    import hashlib
    import dev_storage_cache_generation as generation
    import dev_storage_reservation as reservation
    monkeypatch.setattr(p, "ROOT", tmp_path)
    monkeypatch.setattr(generation, "reject_tracked", lambda path: None)
    # Reservation identity is a real producer boundary; give this disposable
    # fixture its own clean Git source instead of bypassing the lookup.
    from test_dev_storage_p4_authority import _r01_real_git
    _r01_real_git(tmp_path, {"fixture.txt": "isolated source\n"})
    import dev_storage_cache_payload as payload
    source = payload.source_binding(tmp_path)
    monkeypatch.setattr(payload, "source_binding", lambda root: source)
    monkeypatch.setattr(payload, "reject_tracked", lambda path: None)
    monkeypatch.setattr(generation.tools, "is_termux", lambda: False)
    monkeypatch.setattr(generation.tools, "arch_id", lambda: "amd64")
    # This test exercises the managed-cache lifecycle.  Keep its disposable
    # fixture independent of the host's /tmp mount topology; physical WSL
    # mapping is covered by the dedicated P3 capacity tests.
    monkeypatch.setattr(
        reservation.capacity,
        "_physical_mapping",
        lambda _path, **_kwargs: ("wsl", None, "PocketLab-Test"),
    )
    monkeypatch.setattr(
        reservation.capacity,
        "observe_windows_physical",
        lambda _path=None, **kwargs: {
            "measurement_status": "current",
            "confidence": "verified",
            "observed_at": kwargs["at"],
            "free_bytes": 1 << 50,
        },
    )
    monkeypatch.setattr(
        reservation.capacity,
        "observation",
        lambda _fd, _at, _producer: {
            "free_bytes": 1 << 40,
            "inode_total": 10_000_000,
            "inode_free": 9_000_000,
        },
    )
    monkeypatch.setattr(generation.tools, "load_meta", lambda: {"tools": [
        {"id": "fixture", "version": "1", "install": {"method": "github-release", "asset_regex": {"amd64": "asset"}, "tag": "v1"}}]})
    data = b"isolated synthetic cache"
    expected = hashlib.sha256(data).hexdigest()
    calls = []
    def fetch(tool, root, arch, offline, *, managed=False):
        assert managed
        calls.append(offline)
        path = root / tool["id"] / tool["version"] / arch / "asset"
        if not offline:
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            (path.parent / "verified.json").write_text(json.dumps({"asset_name": "asset", "sha256": expected, "release_tag": "v1"}))
        assert path.read_bytes() == data
        return path, expected
    monkeypatch.setattr(generation.tools, "github_release", fetch)
    with pytest.raises(p.PolicyError, match="P4_EXPLICIT_CACHE_REGENERATION_REQUIRED"):
        generation.regenerate(tmp_path, "fixture", intent="wrong")
    result = generation.regenerate(tmp_path, "fixture", intent=generation.INTENT + "fixture")
    assert calls == [False, True]
    assert result["regeneration_verified_at_completion"] and not result["retirement_authorization"]
    relative = generation.NAMESPACE + "/" + result["run_id"] + "/owner.json"
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    rows = a.observe_selected(tmp_path, [relative], AT)["artifacts"]
    assert len(rows) == 3 and all(not row["reference_complete"] for row in rows)
    assert all(not row["regeneration_verified"] for row in rows)
