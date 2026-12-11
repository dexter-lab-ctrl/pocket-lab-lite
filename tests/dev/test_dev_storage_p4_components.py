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


def test_controller_terminal_source_is_published_before_component_projection(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "ROOT", tmp_path)
    run_id = "a" * 24
    marker = "d" * 64
    run = {
        "run_id": run_id,
        "production_execution": False,
        "candidate_sha": "b" * 40,
        "baseline_sha": "c" * 40,
        "p4_storage_owner_digest": marker,
        "run_root": str(tmp_path / "removed-run"),
        "cleanup": {
            "status": "PASS",
            "run_owned_services_stopped": True,
            "candidate_review_services_stopped": True,
            "trust_services_stopped": True,
            "runtime_services_stopped": True,
            "assurance_key_removed": True,
            "root_removed": True,
            "p4_terminal_components": {
                "root_state": "removed", "run_id": run_id,
                "root_owner_digest": marker,
            },
        },
    }
    result = components.publish_controller(tmp_path, run)
    assert result == components.component_id("qualification-controller", run_id)
    source_base = profiles.COMPONENTS["qualification-controller"][2]
    with absolute_dir(tmp_path) as root, relative_dir(
            root, source_base, private=True) as source:
        source_record = record(source, run_id + ".json", "p4-controller-cleanup-source")
    assert source_record["cleanup_digest"] == p.digest(run["cleanup"])
    assert source_record["qualification_granted"] is False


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


def test_terminal_inventory_distinguishes_removed_and_unresolved_roles():
    inventory = {
        "producer_id": "qualification-controller", "run_id": "a" * 24,
        "source_commit": "b" * 40, "source_tree": "c" * 40,
        "baseline_commit": "d" * 40, "root_identity": "e" * 64,
        "root_owner_digest": "f" * 64, "keep_root": False,
        "components": [
            {"component_id": "1" * 64, "role": "candidate",
             "path_state": "present", "identity_digest": "2" * 64},
            {"component_id": "3" * 64, "role": "baseline",
             "path_state": "unresolved", "identity_digest": None},
        ],
    }
    terminal = components.reconcile_terminal_inventory(
        inventory, root_removed=True, root_absence_observed=True)
    assert terminal["root_state"] == "removed"
    assert {row["role"]: row["disposition"] for row in terminal["components"]} == {
        "candidate": "removed", "baseline": "unresolved"}
    with pytest.raises(p.PolicyError, match="P4_COMPONENT_TERMINAL_REMOVAL_UNCONFIRMED"):
        components.reconcile_terminal_inventory(inventory, root_removed=True)


def test_terminal_inventory_rejects_recreated_role_identity():
    inventory = {
        "producer_id": "coordinated-runtime", "run_id": "a" * 24,
        "source_commit": "b" * 40, "source_tree": "c" * 40,
        "root_identity": "d" * 64, "root_owner_digest": "e" * 64,
        "keep_root": True,
        "components": [{"component_id": "1" * 64, "role": "runtime",
                         "path_state": "present", "identity_digest": "2" * 64}],
    }
    after = {**inventory, "components": [{"component_id": "1" * 64, "role": "runtime",
                                            "path_state": "present", "identity_digest": "3" * 64}]}
    with pytest.raises(p.PolicyError, match="P4_COMPONENT_TERMINAL_IDENTITY_CHANGED"):
        components.reconcile_terminal_inventory(inventory, root_removed=False,
                                                terminal_inventory=after)
