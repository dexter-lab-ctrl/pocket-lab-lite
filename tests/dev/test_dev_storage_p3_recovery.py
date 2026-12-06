"""Explicit recovery through the same approval and executor boundary."""
import copy
import json
import os

import pytest

from p3_storage_fixture import workspace, tree_workspace, approve, apply, operation
import dev_storage_archive as archive
import dev_storage_policy as p
import dev_storage_receipts as evidence
import dev_storage_tree as tree


def recover(w, original, disposition):
    plan = w.manager.plan(w.run, "recover", reference=original["plan_id"])
    assert plan["details"]["recovery"]["disposition"] == disposition
    assert plan["details"]["recovery"]["original_id"] == original["plan_id"]
    assert not plan["reasons"]
    with pytest.raises((OSError, p.PolicyError)):
        w.manager.apply(plan, digest=plan["plan_id"], approval_id="a"*64)
    approval = approve(w, plan)
    result = apply(w, plan, approval)
    assert not result["recovery_required"]
    assert result["recovery_id"] == plan["plan_id"]
    assert result["disposition"] == disposition
    assert w.manager.apply(plan, digest=plan["plan_id"], approval_id=approval["approval_id"]) == result
    return plan, result


@pytest.mark.parametrize("action", ["archive", "quarantine", "restore"])
def test_published_effect_without_receipt_is_recovered(tree_workspace, monkeypatch, action):
    w = tree_workspace
    reference = None
    if action in {"quarantine","restore"}:
        archived, _ = operation(w, "archive")
        if action == "restore":
            reference = archived["plan_id"]
    plan = w.manager.plan(w.run, action, reference=reference)
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        def fail(*args, **kwargs):
            raise OSError("private raw failure")
        m.setattr(evidence.Store, "receipt", fail)
        result = apply(w, plan, approval)
    assert result["recovery_required"] and "private raw failure" not in json.dumps(result)
    with pytest.raises(p.PolicyError, match="P3_UNRESOLVED_OPERATION"):
        w.manager.plan(w.run, "archive")
    recovery, linked = recover(w, plan, "confirm_" + action)
    original = w.manager.reconcile(plan["plan_id"])
    assert original["receipt"] is None
    assert original["effective_receipt"]["outcome"] == "completed"
    assert original["linked_recovery"] == linked
    assert original["recovery_required"] is False
    assert w.manager.reconcile(recovery["plan_id"])["linked_recovery"] == linked
    if action == "archive":
        assert w.source.exists()
    if action == "quarantine":
        assert not w.source.exists() and w.quarantine.is_dir()
        assert not w.manager.plan(w.run, "retire", reference=archived["plan_id"])["reasons"]
    if action == "restore":
        assert w.restore.is_dir()


def test_partial_archive_is_preserved_not_deleted(tree_workspace, monkeypatch):
    w = tree_workspace
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        def broken(fd, *args, **kwargs):
            os.write(fd, b"partial invocation-owned archive")
            raise OSError("injected")
        m.setattr(archive, "write_general_archive", broken)
        original = apply(w, plan, approval)
    assert original["recovery_required"]
    _, linked = recover(w, plan, "preserve_partial_archive")
    assert linked["outcome"] == "preserved"
    retained = w.archive / (".retained-" + plan["plan_id"])
    assert retained.is_dir() and (retained / "archive.tar.gz").read_bytes() == b"partial invocation-owned archive"
    assert w.source.is_dir()
    assert w.manager.reconcile(plan["plan_id"])["receipt"] == original


def test_unknown_partial_is_never_adopted(tree_workspace, monkeypatch):
    w = tree_workspace
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        def fail(*args, **kwargs):
            raise OSError("injected")
        m.setattr(archive, "write_general_archive", fail)
        original = apply(w, plan, approval)
    partial = w.archive / (".partial-" + plan["plan_id"])
    old = partial.with_name("preserved-original")
    partial.rename(old)
    partial.mkdir(mode=0o700)
    sentinel = partial / "unknown"
    sentinel.write_text("do not adopt")
    with pytest.raises(p.PolicyError, match="P3_RECOVERY_STAGE_UNPROVEN"):
        w.manager.plan(w.run, "recover", reference=plan["plan_id"])
    assert sentinel.read_text() == "do not adopt" and old.exists()


def test_incomplete_restore_stage_has_explicit_preservation(tree_workspace, monkeypatch):
    w = tree_workspace
    archived, _ = operation(w, "archive")
    plan = w.manager.plan(w.run, "restore", reference=archived["plan_id"])
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        original = archive.verify_bundle
        def fail(*args, **kwargs):
            if kwargs.get("restore_fd") is not None:
                raise OSError("injected")
            return original(*args, **kwargs)
        m.setattr(archive, "verify_bundle", fail)
        result = apply(w, plan, approval)
    assert result["recovery_required"] and not w.restore.exists()
    _, linked = recover(w, plan, "preserve_partial_restore")
    assert linked["outcome"] == "preserved"
    assert (w.domain / "restores" / (".retained-" + plan["plan_id"])).is_dir()
    assert not w.restore.exists() and w.source.exists()


def test_interrupted_retirement_resumes_only_verified_remaining_members(tree_workspace, monkeypatch):
    w = tree_workspace
    archived, _ = operation(w, "archive")
    operation(w, "quarantine")
    plan = w.manager.plan(w.run, "retire", reference=archived["plan_id"])
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        original = tree.retire
        def interrupt(*args, **kwargs):
            record = kwargs["record_effect"]
            def first(member_id):
                record(member_id)
                raise KeyboardInterrupt()
            kwargs["record_effect"] = first
            return original(*args, **kwargs)
        m.setattr(tree, "retire", interrupt)
        receipt = apply(w, plan, approval)
    assert receipt["outcome"] == "interrupted" and w.quarantine.exists()
    rp = w.manager.plan(w.run, "recover", reference=plan["plan_id"])
    observed = rp["details"]["recovery"]["observed"]
    assert observed["removed_count"] == 1 and observed["remaining_count"] == len(plan["details"]["members"])-1
    assert rp["details"]["recovery"]["disposition"] == "resume_retirement"
    _, linked = recover(w, plan, "resume_retirement")
    assert not w.quarantine.exists() and (w.archive / archive.bundle_name(archived["plan_id"])).is_dir()
    assert w.manager.reconcile(plan["plan_id"])["receipt"] == receipt
    assert linked["outcome"] == "completed"


def test_retirement_recovery_rejects_new_unadmitted_member(tree_workspace, monkeypatch):
    w = tree_workspace
    archived, _ = operation(w, "archive")
    operation(w, "quarantine")
    plan = w.manager.plan(w.run, "retire", reference=archived["plan_id"])
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        def fail(*args, **kwargs):
            raise KeyboardInterrupt()
        m.setattr(tree, "retire", fail)
        result = apply(w, plan, approval)
    assert result["recovery_required"]
    extra = w.quarantine / "new"
    extra.write_bytes(b"unadmitted")
    extra.chmod(0o600)
    with pytest.raises(p.PolicyError, match="P3_RECOVERY_UNEXPECTED_MEMBER"):
        w.manager.plan(w.run, "recover", reference=plan["plan_id"])
    assert extra.read_bytes() == b"unadmitted"


def test_cancel_before_effect_and_recovery_expiry(tree_workspace, monkeypatch):
    w = tree_workspace
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        def interrupted(*args, **kwargs):
            raise KeyboardInterrupt()
        m.setattr(w.manager, "_effect", interrupted)
        result = apply(w, plan, approval)
    assert result["recovery_required"] and not list(w.archive.iterdir())
    rp = w.manager.plan(w.run, "recover", reference=plan["plan_id"])
    assert rp["details"]["recovery"]["disposition"] == "cancel_no_effect"
    ra = approve(w, rp)
    changed = copy.deepcopy(rp)
    changed["details"]["recovery"]["disposition"] = "confirm_archive"
    with pytest.raises(p.PolicyError, match="P3_PLAN_DIGEST_MISMATCH"):
        w.manager.apply(changed, digest=rp["plan_id"], approval_id=ra["approval_id"])
    w.clock[0] = rp["expires_at"]
    expired = apply(w, rp, ra)
    assert expired["recovery_required"] and "P3_PLAN_EXPIRED_OR_FUTURE" in expired["reason_codes"]
    recover(w, plan, "cancel_no_effect")
    assert not list(w.archive.iterdir()) and w.source.exists()


def test_interrupted_index_creation_can_be_reconciled_without_artifact_effect(workspace):
    w = workspace
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    oid = plan["plan_id"]
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        store.begin(plan, approval)
        with store.directory("operations") as parent:
            os.mkdir("p-" + oid[:2], 0o700, dir_fd=parent)
        with store.directory("operations/p-" + oid[:2]) as shard:
            os.mkdir(oid, 0o700, dir_fd=shard)
    with pytest.raises(p.PolicyError, match="P3_UNRESOLVED_OPERATION"):
        w.manager.plan(w.run, "quarantine")
    recover(w, plan, "cancel_unstarted")
    assert w.source.exists() and not list(w.archive.iterdir())
    with evidence.open_store(w.root) as store:
        assert store.active()["operation_id"] is None
        assert store.read_effective_receipt(oid)["recovery_required"] is False


def test_recovery_policy_change_requires_fresh_plan(tree_workspace, monkeypatch):
    w = tree_workspace
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    with monkeypatch.context() as m:
        m.setattr(w.manager, "_effect", lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt()))
        result = apply(w, plan, approval)
    rp = w.manager.plan(w.run, "recover", reference=plan["plan_id"])
    ra = approve(w, rp)
    load = p.load_json
    def changed(path, *args, **kwargs):
        value = load(path,*args,**kwargs)
        if str(path).endswith("/policy.json"):
            value = copy.deepcopy(value)
            value["retention_days"]["regenerable_scratch"] = 8
        return value
    monkeypatch.setattr(p, "load_json", changed)
    result = apply(w, rp, ra)
    assert result["recovery_required"] and w.source.exists()
    assert not list(w.archive.iterdir())
