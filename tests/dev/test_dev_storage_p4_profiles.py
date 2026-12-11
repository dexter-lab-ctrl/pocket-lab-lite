"""P4 operational profile regressions: generated private fixtures only."""
import copy

import pytest

from p3_storage_fixture import create_workspace, operation
import dev_storage_profiles as profiles
import dev_storage_policy as p
import dev_storage_tree as tree


def test_large_member_profile_archive_and_restore(tmp_path, monkeypatch):
    workspace = create_workspace(tmp_path, monkeypatch, "profile-tree")
    plan = workspace.manager.plan(workspace.run, "archive")
    assert plan["details"]["profile"] == profiles.binding(profiles.TREE)
    assert len(plan["details"]["members"]) == 601
    assert profiles.active() is None
    with pytest.raises(p.PolicyError):
        tree.validate_members(plan["details"]["members"])
    archive_plan, _ = operation(workspace, "archive")
    restore_plan, _ = operation(workspace, "restore", archive_plan["plan_id"])
    assert restore_plan["details"]["profile"] == profiles.binding(profiles.TREE)
    assert len(list(workspace.restore.iterdir())) == 600
    assert (workspace.restore / "item-0599.txt").read_bytes() == (workspace.source / "item-0599.txt").read_bytes()
    assert profiles.active() is None


def test_compressed_profile_preserves_exact_bytes(tmp_path, monkeypatch):
    workspace = create_workspace(tmp_path, monkeypatch, "profile-compressed")
    original = workspace.source.read_bytes()
    plan, _ = operation(workspace, "archive")
    assert plan["details"]["profile"] == profiles.binding(profiles.COMPRESSED)
    operation(workspace, "restore", plan["plan_id"])
    assert workspace.restore.read_bytes() == original
    assert workspace.source.read_bytes() == original


def test_profile_binding_rejects_changed_digest(tmp_path, monkeypatch):
    workspace = create_workspace(tmp_path, monkeypatch, "profile-compressed")
    plan = workspace.manager.plan(workspace.run, "archive")
    changed = copy.deepcopy(plan["details"]["profile"])
    changed["profile_digest"] = "0" * 64
    with pytest.raises(p.PolicyError, match="P4_PROFILE_CHANGED"):
        profiles.admit(plan["producer_id"], plan["details"]["members"], changed)
    assert profiles.active() is None


def test_profile_scope_restores_original_limits():
    assert profiles.active() is None
    with pytest.raises(RuntimeError):
        with profiles.scope(profiles.COMPRESSED):
            assert profiles.limit("max_file_bytes", 1) == 4 * profiles.GIB
            raise RuntimeError("synthetic interruption")
    assert profiles.active() is None
    assert profiles.limit("max_file_bytes", 1) == 1
