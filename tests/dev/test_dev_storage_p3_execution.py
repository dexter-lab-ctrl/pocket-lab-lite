"""P3 approval/admission, exact quarantine/retirement, receipts and recovery."""
import copy
import json
import os
from pathlib import Path
import sys

import pytest

from p3_storage_fixture import workspace, approve, apply, operation, AT, CREATED, capacity
import dev_storage_archive as archive
import dev_storage_execution as execution
import dev_storage_policy as p
import dev_storage_receipts as evidence
from dev_storage_planning import admit_plan


def test_explicit_plan_and_approval_required(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    assert plan["reasons"] == []
    assert plan["execution_authorization"] is False
    assert workspace.manager.plan(workspace.run, "archive") == plan
    assert workspace.manager.preview(plan, digest=plan["plan_id"])["status"] == "review_only"
    assert not list(workspace.archive.iterdir())
    assert not list((workspace.domain / "approvals").iterdir())
    with pytest.raises((OSError, p.PolicyError)):
        workspace.manager.apply(plan, digest=plan["plan_id"], approval_id="a"*64)
    with pytest.raises(p.PolicyError, match="P3_EXPLICIT_INTENT_REQUIRED"):
        workspace.manager.approve(plan, digest=plan["plan_id"], intent="yes")
    approval = approve(workspace, plan)
    assert approval == approve(workspace, plan)
    with pytest.raises(p.PolicyError, match="P3_APPROVAL_BINDING_INVALID"):
        workspace.manager.apply(plan, digest=plan["plan_id"], approval_id="b"*64)
    assert workspace.source.is_file()
    assert not list(workspace.archive.iterdir())


def test_tampered_plan_and_forged_approval_rejected(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    approval = approve(workspace, plan)
    changed = {**plan, "action":"retire"}
    with pytest.raises(p.PolicyError, match="P3_PLAN_DIGEST_MISMATCH"):
        workspace.manager.apply(changed, digest=plan["plan_id"], approval_id=approval["approval_id"])
    path = workspace.domain / "approvals" / (plan["plan_id"] + ".json")
    envelope = json.loads(path.read_text())
    envelope["mac"] = "0"*64
    path.write_text(json.dumps(envelope))
    with pytest.raises(p.PolicyError, match="P3_APPROVAL_PROVENANCE_INVALID"):
        apply(workspace, plan, approval)
    assert workspace.source.is_file()
    assert not list(workspace.archive.iterdir())


def test_expiry_and_future_clock_block(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    approval = approve(workspace, plan)
    workspace.clock[0] = plan["expires_at"]
    with pytest.raises(p.PolicyError, match="P3_PLAN_EXPIRED_OR_FUTURE"):
        apply(workspace, plan, approval)
    workspace.clock[0] = CREATED
    with pytest.raises(p.PolicyError, match="P3_PLAN_EXPIRED_OR_FUTURE"):
        apply(workspace, plan, approval)
    assert not list(workspace.archive.iterdir())


def test_retention_review_is_not_permission(workspace):
    workspace.clock[0] = "2026-11-02T10:00:00Z"
    plan = workspace.manager.plan(workspace.run, "archive")
    assert "P3_P2_REVIEW_NOT_ELIGIBLE" in plan["reasons"]
    with pytest.raises(p.PolicyError, match="P3_PLAN_BLOCKED"):
        approve(workspace, plan)
    assert workspace.source.is_file()


@pytest.mark.parametrize("change", ["inode", "payload", "symlink", "hardlink", "owner", "destination", "registry", "policy"])
def test_apply_revalidation_changes_block_without_artifact_mutation(workspace, monkeypatch, change):
    plan = workspace.manager.plan(workspace.run, "archive")
    approval = approve(workspace, plan)
    original = workspace.source.read_bytes()
    if change == "inode":
        original_path = workspace.source.with_name("old")
        workspace.source.rename(original_path)
        workspace.source.write_bytes(original)
        workspace.source.chmod(0o600)
    elif change == "payload":
        workspace.source.write_bytes(b"changed")
    elif change == "symlink":
        original_path = workspace.source.with_name("old")
        workspace.source.rename(original_path)
        workspace.source.symlink_to(original_path)
    elif change == "hardlink":
        os.link(workspace.source, workspace.source.with_name("alias"))
    elif change == "owner":
        owner = workspace.source.with_name("owner.json")
        value = json.loads(owner.read_text())
        value["nonce"] = "a"*32
        owner.write_text(json.dumps(value))
    elif change == "destination":
        workspace.archive.rename(workspace.archive.with_name("old-archives"))
        workspace.archive.mkdir(mode=0o700)
    elif change in {"registry", "policy"}:
        load = p.load_json
        def changed(path, *args, **kwargs):
            value = load(path, *args, **kwargs)
            if Path(path).name == ("producer-registry.json" if change == "registry" else "policy.json"):
                value = copy.deepcopy(value)
                if change == "registry":
                    value["producers"][0]["display_name"] += " revised"
                else:
                    value["retention_days"]["regenerable_scratch"] = 8
            return value
        monkeypatch.setattr(p, "load_json", changed)
    result = apply(workspace, plan, approval)
    assert result["outcome"] == "blocked"
    assert workspace.source.exists()
    assert not list(workspace.archive.iterdir())


def test_capacity_rejection_and_no_clobber(workspace, monkeypatch):
    plan = workspace.manager.plan(workspace.run, "archive")
    approval = approve(workspace, plan)
    monkeypatch.setattr(archive.os, "fstatvfs", lambda fd: capacity(available=0))
    result = apply(workspace, plan, approval)
    assert result["outcome"] == "blocked"
    assert "P3_CAPACITY_INSUFFICIENT" in result["reason_codes"]
    assert workspace.source.is_file()
    assert not list(workspace.archive.iterdir())


def test_lock_busy_no_stale_lock_break(workspace, monkeypatch):
    plan = workspace.manager.plan(workspace.run, "archive")
    monkeypatch.setattr(evidence, "LOCK_SECONDS", 0.02)
    with evidence.open_store(workspace.root) as store, evidence.lock(store.domain):
        with pytest.raises(p.PolicyError, match="P3_LOCK_BUSY"):
            approve(workspace, plan)
    assert approve(workspace, plan)["plan_id"] == plan["plan_id"]


def test_real_repo_marker_cannot_grant_authority(workspace):
    (workspace.root / ".git").mkdir()
    with pytest.raises(p.PolicyError, match="P3_REAL_PRODUCER_AUTHORITY_REQUIRED"):
        workspace.manager.plan(workspace.run, "archive")
    assert workspace.source.is_file()


def test_quarantine_no_savings_and_separate_retirement_approval(workspace):
    original = workspace.source.read_bytes()
    archive_plan, archived = operation(workspace, "archive")
    assert workspace.source.read_bytes() == original
    quarantine_plan, quarantined = operation(workspace, "quarantine")
    assert not workspace.source.exists()
    assert workspace.quarantine.read_bytes() == original
    assert quarantined["actual_reclaimed_bytes"] is None
    assert quarantined["source_before"] == archive_plan["source"]["fingerprint"]
    assert quarantined["source_after"]
    with pytest.raises(p.PolicyError, match="P3_ARCHIVE_REFERENCE_REQUIRED"):
        workspace.manager.plan(workspace.run, "retire")
    retire = workspace.manager.plan(workspace.run, "retire", reference=archive_plan["plan_id"])
    assert retire["artifact_id"] != archive_plan["artifact_id"]  # new exact location, lineage retained
    with pytest.raises((OSError, p.PolicyError)):
        workspace.manager.apply(retire, digest=retire["plan_id"], approval_id=quarantined["approval_id"])
    receipt = apply(workspace, retire)
    assert receipt["outcome"] == "completed"
    assert receipt["effects"] == ["source_retired"]
    assert not workspace.quarantine.exists()
    assert receipt["actual_reclaimed_bytes"] is None
    assert workspace.manager.apply(retire, digest=retire["plan_id"],
        approval_id=receipt["approval_id"]) == receipt
    assert (workspace.archive / archive.bundle_name(archive_plan["plan_id"])).is_dir()


def test_quarantine_conflict_and_cross_mount_rejection(workspace, monkeypatch):
    plan = workspace.manager.plan(workspace.run, "quarantine")
    approval = approve(workspace, plan)
    workspace.quarantine.write_bytes(b"existing")
    receipt = apply(workspace, plan, approval)
    assert receipt["outcome"] == "blocked"
    assert workspace.quarantine.read_bytes() == b"existing"
    assert workspace.source.is_file()
    workspace.quarantine.unlink()
    monkeypatch.setattr(execution, "same_mount", lambda *args: (_ for _ in ()).throw(p.PolicyError("P3_MOUNT_BOUNDARY")))
    with pytest.raises(p.PolicyError, match="P3_MOUNT_BOUNDARY"):
        workspace.manager.plan(workspace.run, "quarantine")


def test_retirement_interrupted_after_effect_is_not_complete(workspace, monkeypatch):
    archived, _ = operation(workspace, "archive")
    operation(workspace, "quarantine")
    plan = workspace.manager.plan(workspace.run, "retire", reference=archived["plan_id"])
    approval = approve(workspace, plan)
    original = workspace.manager._effect
    def interrupt(*args, **kwargs):
        original(*args, **kwargs)
        raise KeyboardInterrupt()
    monkeypatch.setattr(workspace.manager, "_effect", interrupt)
    receipt = apply(workspace, plan, approval)
    assert receipt["outcome"] == "interrupted"
    assert not workspace.quarantine.exists()
    observed = workspace.manager.reconcile(plan["plan_id"])
    assert observed["observed"]["quarantine"] == "absent"
    assert observed["recovery_required"] is True
    assert workspace.manager.apply(plan, digest=plan["plan_id"],
                                   approval_id=approval["approval_id"]) == receipt


def test_history_pagination_and_receipt_no_clobber(workspace):
    first, receipt = operation(workspace, "archive")
    second, _ = operation(workspace, "quarantine")
    rows = workspace.manager.history(limit=1)
    assert len(rows["records"]) == 1 and rows["next_cursor"]
    remaining = workspace.manager.history(limit=1, cursor=rows["next_cursor"])
    assert len(remaining["records"]) == 1
    assert sorted([first["plan_id"], second["plan_id"]]) == [
        rows["records"][0]["operation_id"], remaining["records"][0]["operation_id"]]
    assert len(workspace.manager.history(outcome="completed")["records"]) == 2
    with evidence.open_store(workspace.root) as store, store.operation(first["plan_id"]) as fd:
        with pytest.raises(p.PolicyError, match="P3_DESTINATION_CONFLICT"):
            evidence.atomic_record(fd, "receipt.json", receipt, schema="p3-receipt")
        assert store.read_receipt(first["plan_id"]) == receipt


def test_unknown_operation_evidence_fences_later_mutation(workspace, monkeypatch):
    plan = workspace.manager.plan(workspace.run, "archive")
    approval = approve(workspace, plan)
    def fail(*args, **kwargs):
        raise OSError("private diagnostic marker should never be reported")
    monkeypatch.setattr(archive, "write_general_archive", fail)
    result = apply(workspace, plan, approval)
    assert result["recovery_required"]
    assert "private diagnostic marker" not in json.dumps(result)
    assert workspace.source.is_file()
    with pytest.raises(p.PolicyError, match="P3_UNRESOLVED_OPERATION"):
        workspace.manager.plan(workspace.run, "quarantine")
