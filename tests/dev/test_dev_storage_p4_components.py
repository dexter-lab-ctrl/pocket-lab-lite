"""Authored component boundary regressions; no actual validation or live runtime."""
from pathlib import Path
import sys
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_component_authority as components
import dev_storage_profiles as profiles
import dev_storage_activation as activation
import dev_storage_dependency_authority as dependencies
from dev_storage_authority import registered_authority
from dev_storage_fs import absolute_dir, relative_dir
from dev_storage_receipts import atomic_record, record, Store


def test_fixed_validation_component(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "ROOT", tmp_path)
    monkeypatch.setattr(components, "reject_tracked", lambda _: None)
    producer = "security-assurance"
    upstream = "a" * 32
    cls, base, source = profiles.COMPONENTS[producer]
    with absolute_dir(tmp_path) as root, relative_dir(root, source, create=True, private=True) as fd:
        atomic_record(fd, upstream + ".json", {
            "schema_version": "pocketlab-lite.p4-validation-receipt/v1",
            "record_digest": "b" * 64, "source_commit": "c" * 40,
            "started_at": "2026-01-01T00:00:00Z",
            "completed_at": "2026-01-01T00:00:01Z",
            "outcome": "success", "sensitivity": "restricted",
            "reference_complete": False, "execution_authorization": False,
        }, schema="p4-validation-receipt")
    run = components.publish(tmp_path, producer, upstream)
    authority = registered_authority(tmp_path, producer, artifact_class=cls)
    assert authority.capabilities == {"archive", "restore", "recover"}
    with absolute_dir(tmp_path) as root, relative_dir(root, base + "/" + run, private=True) as fd:
        owner = record(fd, "owner.json", "p4-component-owner")
        assert owner == components.expected(root, tmp_path, fd, producer, upstream)
        assert b"qualification_granted" in components.payload(owner)
        assert authority.members(owner)[0]["size"] <= 4096
        assert dependencies.require_publication(tmp_path, owner)["relation_type"] == "component_ownership"
        dependencies.record_source_reference_coverage(tmp_path, owner, "b" * 32)
        assert dependencies.target_status(tmp_path, owner)["reference_complete"] is True
    with pytest.raises(FileExistsError):
        components.publish(tmp_path, producer, upstream)


def test_component_scope_never_inherits_other_classes(tmp_path):
    for producer, (cls, _, _) in profiles.COMPONENTS.items():
        assert profiles.classes_for(producer) == {cls}
        assert activation.scope_label(producer, "archive", cls).endswith(":archive")
        with pytest.raises(p.PolicyError):
            registered_authority(tmp_path, producer, artifact_class="deterministic-completion-summary")
        with pytest.raises(p.PolicyError):
            activation.scope_label(producer, "archive", "sanitized-test-report-tree")
        with pytest.raises(p.PolicyError):
            components.source_path(producer, "../unsafe")


def test_lineage_class_isolation():
    producer = "browser-tests"
    run = "a" * 32
    assert Store.lineage_slot(producer, run, profiles.SMALL) != Store.lineage_slot(producer, run, profiles.TREE)
    assert Store.lineage_slot(producer, run, profiles.SMALL) == Store.lineage_slot(producer, run)

def test_stage2a_protected_component_inventory_never_grants_authority(tmp_path):
    from dev_storage_protected import publish_root_owner
    root = tmp_path / "owned"
    root.mkdir(mode=0o700)
    run, commit = "a" * 24, "b" * 40
    marker = publish_root_owner(root, "qualification-controller", run, commit)
    for role in components.CONTROLLER_RETAINED_ROLES:
        (root / role).mkdir(mode=0o700)
    paths = {role: role for role in components.CONTROLLER_RETAINED_ROLES}
    paths["candidate"] = "baseline"
    first = components.protected_component_inventory(
        root, "qualification-controller", run, commit, "c" * 40, marker,
        paths=paths, keep_root=False, quiescent=True, baseline_commit="d" * 40)
    second = components.protected_component_inventory(
        root, "qualification-controller", run, commit, "c" * 40, marker,
        paths=paths, keep_root=False, quiescent=True, baseline_commit="d" * 40)
    assert first == second
    assert first["execution_authorization"] is False
    assert first["reference_complete"] is False
    assert all(row["classification"] == "protected" for row in first["components"])
    assert {row["role"] for row in first["components"] if row["ownership"] == "unresolved"} == {"candidate", "baseline"}
    with pytest.raises(p.PolicyError, match="P4_COMPONENT_KEEP_ROOT_CHANGED"):
        components.protected_component_inventory(
            root, "qualification-controller", run, commit, "c" * 40, marker,
            paths=paths, keep_root=True, quiescent=True, baseline_commit="d" * 40)
