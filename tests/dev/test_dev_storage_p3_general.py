"""General P3 engine, exact trees, authority and archive formats (synthetic only)."""
from contextlib import contextmanager
import copy
import gzip
import hashlib
import json
import os
import shutil
import tarfile

import pytest

from p3_storage_fixture import workspace, tree_workspace, compressed_workspace, approve, apply, operation
import dev_storage_archive as archive
import dev_storage_authority as authority
import dev_storage_execution as execution
import dev_storage_fs as fs
import dev_storage_policy as p
import dev_storage_tree as tree


def inspect_tree(path, logical="artifact"):
    with fs.absolute_dir(path) as fd:
        return tree.observe(fd, logical)


def test_tree_full_lifecycle(tree_workspace):
    w = tree_workspace
    initial = inspect_tree(w.source)
    inventory = w.manager.fixture_inventory(w.run)
    assert inventory["member_inventory"] == initial["members"]
    assert inventory["member_digest"] == p.digest(initial["members"])
    assert inventory["execution_authorization"] is False
    assert inventory["authority"]["producer_id"] == authority.PRODUCER
    archived, ar = operation(w, "archive")
    assert archived["details"]["members"] == initial["members"]
    assert archived["details"]["format"] == "tar.gz"
    manifest = json.loads((w.archive / archive.bundle_name(archived["plan_id"]) / "manifest.json").read_text())
    p.validate_schema("p3-archive", manifest)
    assert manifest["schema_version"].endswith("/v2")
    assert manifest["members"] == initial["members"]
    assert manifest["archive_digest"] == ar["archive_digest"]
    assert inspect_tree(w.source) == initial
    quarantined, qr = operation(w, "quarantine")
    assert not w.source.exists()
    assert inspect_tree(w.quarantine)["members"] == initial["members"]
    assert w.quarantine.stat().st_ino == initial["identities"]["artifact"]["identity"]["inode"]
    assert qr["actual_reclaimed_bytes"] is None
    with pytest.raises(p.PolicyError, match="P3_ARCHIVE_REFERENCE_REQUIRED"):
        w.manager.plan(w.run, "retire")
    retirement = w.manager.plan(w.run, "retire", reference=archived["plan_id"])
    with pytest.raises((OSError, p.PolicyError)):
        w.manager.apply(retirement, digest=retirement["plan_id"], approval_id=qr["approval_id"])
    retired = apply(w, retirement)
    assert retired["outcome"] == "completed" and not w.quarantine.exists()
    assert retired["actual_reclaimed_bytes"] is None
    restored, rr = operation(w, "restore", reference=archived["plan_id"])
    assert inspect_tree(w.restore)["members"] == initial["members"]
    assert (w.restore / "empty").is_dir() and list((w.restore / "empty").iterdir()) == []
    assert (w.restore / "nested/data.bin").read_bytes() == bytes(range(32))
    assert not w.source.exists() and not w.quarantine.exists()
    assert w.manager.apply(restored, digest=restored["plan_id"], approval_id=rr["approval_id"]) == rr


def test_tree_restore_from_quarantine_preserves_tree(tree_workspace):
    w = tree_workspace
    expected = inspect_tree(w.source)["members"]
    q, _ = operation(w, "quarantine")
    operation(w, "restore", reference=q["plan_id"])
    assert inspect_tree(w.quarantine)["members"] == inspect_tree(w.restore)["members"] == expected
    assert not w.source.exists()


def test_compressed_bytes_are_preserved(compressed_workspace):
    w = compressed_workspace
    original = w.source.read_bytes()
    plan, receipt = operation(w, "archive")
    bundle = w.archive / archive.bundle_name(plan["plan_id"])
    manifest = json.loads((bundle / "manifest.json").read_text())
    assert plan["details"]["format"] == manifest["format"] == "tar"
    assert (bundle / "archive.tar").is_file() and not (bundle / "archive.tar.gz").exists()
    operation(w, "quarantine")
    operation(w, "retire", reference=plan["plan_id"])
    operation(w, "restore", reference=plan["plan_id"])
    assert w.restore.read_bytes() == original


@pytest.mark.parametrize("suffix", [".zip", ".tar.gz", ".tgz", ".gz", ".xz", ".zst", ".bz2", ".7z"])
def test_compression_selection_is_opaque_and_deterministic(suffix):
    row = {"name": "artifact" + suffix, "type": "file", "size": 1, "sha256": "a" * 64}
    assert tree.format_for([row]) == "tar"


@pytest.mark.parametrize("problem", ["added", "removed", "modified", "root_replaced", "directory_replaced",
                                     "symlink", "hardlink", "fifo", "mode", "case_collision"])
def test_tree_revalidation_fences_changed_members(tree_workspace, problem):
    w = tree_workspace
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    file = w.source / "note.txt"
    if problem == "added":
        (w.source / "new").write_bytes(b"unexpected")
    elif problem == "removed":
        file.unlink()
    elif problem == "modified":
        file.write_bytes(b"changed")
    elif problem == "root_replaced":
        replacement = w.source.with_name("old-artifact")
        w.source.rename(replacement)
        shutil.copytree(replacement, w.source)
    elif problem == "directory_replaced":
        nested = w.source / "nested"
        old = nested.with_name("old-nested")
        nested.rename(old)
        shutil.copytree(old, nested)
        # The moved directory is deliberately preserved as an unexpected member.
    elif problem == "symlink":
        (w.source / "link").symlink_to(file)
    elif problem == "hardlink":
        os.link(file, w.source / "alias")
    elif problem == "fifo":
        os.mkfifo(w.source / "fifo", 0o600)
    elif problem == "mode":
        file.chmod(0o644)
    else:
        (w.source / "NOTE.txt").write_bytes(b"collision")
    receipt = apply(w, plan, approval)
    assert receipt["outcome"] == "blocked"
    assert w.source.exists() and not list(w.archive.iterdir())


@pytest.mark.parametrize("limit,value", [("MAX_MEMBERS", 2), ("MAX_DEPTH", 0), ("MAX_PATH", 8),
    ("MAX_FILE", 1), ("MAX_TOTAL", 2), ("MAX_INVENTORY", 10), ("WORK_SECONDS", -1)])
def test_tree_limits_are_enforced_without_large_allocations(tree_workspace, monkeypatch, limit, value):
    monkeypatch.setattr(tree, limit, value)
    with pytest.raises(p.PolicyError):
        inspect_tree(tree_workspace.source)


def test_mount_uncertainty_blocks_tree(tree_workspace, monkeypatch):
    def reject(*args):
        raise p.PolicyError("P3_MOUNT_BOUNDARY")
    monkeypatch.setattr(tree, "same_mount", reject)
    with pytest.raises(p.PolicyError, match="P3_MOUNT_BOUNDARY"):
        inspect_tree(tree_workspace.source)


@pytest.mark.parametrize("signal", ["active_lease", "active_process", "process_identity_uncertain",
    "active_process_group", "checkpoint_present", "recovery_dependency", "promoted", "release_reference",
    "operator_pin", "audit_hold", "investigation_hold", "historical_exposure_hold",
    "reference_incomplete", "filesystem_uncertain", "mount_uncertain"])
def test_p2_protection_overrides_tree_review(tree_workspace, monkeypatch, signal):
    w = tree_workspace
    facts = w.manager.authority.facts
    def changed(*args, **kwargs):
        row, refs = facts(*args, **kwargs)
        row["signals"][signal] = True
        return row, refs
    monkeypatch.setattr(w.manager.authority, "facts", changed)
    plan = w.manager.plan(w.run, "archive")
    assert p.SIGNAL_REASONS[signal] in plan["reasons"]
    assert plan["execution_authorization"] is False
    with pytest.raises(p.PolicyError, match="P3_PLAN_BLOCKED"):
        approve(w, plan)
    assert w.source.exists() and not list(w.archive.iterdir())


@pytest.mark.parametrize("field,value", [("ownership","unknown"), ("reference_complete",False),
    ("regeneration_verified",False), ("sensitivity","unknown"), ("sensitivity","restricted")])
def test_missing_authoritative_facts_block(tree_workspace, monkeypatch, field, value):
    w = tree_workspace
    facts = w.manager.authority.facts
    def changed(*args, **kwargs):
        row, refs = facts(*args, **kwargs)
        row[field] = value
        return row, refs
    monkeypatch.setattr(w.manager.authority, "facts", changed)
    plan = w.manager.plan(w.run, "archive")
    assert plan["reasons"]
    with pytest.raises(p.PolicyError, match="P3_PLAN_BLOCKED"):
        approve(w, plan)


def test_trusted_authority_and_coordination_boundary(tree_workspace, monkeypatch):
    w = tree_workspace
    with pytest.raises(p.PolicyError, match="P3_PRODUCER_AUTHORITY_UNSUPPORTED"):
        authority.registered_authority(w.root, "pocketlab-lite.docs-playwright")
    with pytest.raises(p.PolicyError, match="P3_PRODUCER_AUTHORITY_UNSUPPORTED"):
        authority.registered_authority(w.root, "unknown")
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    def denied(*args):
        raise p.PolicyError("P3_PRODUCER_COORDINATION_UNPROVEN")
    monkeypatch.setattr(w.manager.authority, "coordinate", denied)
    receipt = apply(w, plan, approval)
    assert receipt["outcome"] == "blocked" and w.source.exists()
    assert not list(w.archive.iterdir())


def test_copied_marker_and_unsupported_capability(tree_workspace, monkeypatch):
    w = tree_workspace
    copied = w.root.with_name("copied")
    shutil.copytree(w.root, copied)
    other = execution.Manager(copied, archive_root=w.archive, clock=lambda: w.clock[0])
    with pytest.raises(p.PolicyError, match="P3_QUALIFICATION_PROVENANCE_INVALID"):
        other.plan(w.run, "archive")
    monkeypatch.setattr(w.manager.authority, "capabilities", frozenset({"restore"}))
    with pytest.raises(p.PolicyError, match="P3_ACTION_UNSUPPORTED"):
        w.manager.plan(w.run, "archive")


def test_operation_specific_eligibility_does_not_promote_archive_review():
    decision = {"execution_authorization":False, "ownership":"verified", "record_type":"exact",
                "sensitivity":"routine", "missing_evidence":[], "reference_ids":[],
                "protection":"retain", "advisory_action":"review", "reason_codes":["RETENTION_REVIEW_DUE"],
                "existence":"present", "retention":{"review_due":True}}
    assert execution.eligible(decision, "archive")
    assert not execution.eligible(decision, "retire")
    assert not execution.eligible(decision, "quarantine")
    decision["reason_codes"].append("AUDIT_HOLD")
    assert not execution.eligible(decision, "archive")


def test_member_inventory_rejects_unsafe_structures():
    root = {"name":"artifact", "type":"directory", "size":0, "sha256":None}
    file = {"name":"artifact/file", "type":"file", "size":1, "sha256":"a"*64}
    for members in (
        [root, file, file], [root, file, {**file,"name":"artifact/FILE"}],
        [root, {**file,"name":"artifact/../escape"}],
        [root, {**file,"name":"/outside"}],
        [root, {**file,"name":"artifact/missing/leaf"}],
        [root, file, {**file,"name":"artifact/file/leaf"}],
        [root, {**file,"type":"symlink"}], [root, {**file,"size":tree.MAX_FILE+1}],
    ):
        with pytest.raises(p.PolicyError):
            tree.validate_members(members)


@pytest.mark.parametrize("problem", ["missing", "unexpected", "duplicate", "traversal", "absolute",
    "symlink", "hardlink", "fifo", "wrong_size", "wrong_hash", "wrong_format", "truncated", "directory_conflict"])
def test_general_tar_verifier_rejects_untrusted_members(tree_workspace, problem, tmp_path):
    w = tree_workspace
    members = inspect_tree(w.source)["members"]
    rows = copy.deepcopy(members)
    raw = bytearray()
    if problem == "missing":
        rows.pop()
    elif problem == "unexpected":
        rows.append({**members[-1],"name":"artifact/unexpected"})
    elif problem == "duplicate":
        rows.append(members[-1])
    elif problem in {"traversal","absolute"}:
        rows[-1]["name"] = "../escape" if problem == "traversal" else "/outside"
    for index, row in enumerate(rows):
        info = tarfile.TarInfo(row["name"])
        directory = row["type"] == "directory"
        data = b"" if directory else (w.source / members[min(index,len(members)-1)]["name"].removeprefix("artifact/")).read_bytes()
        info.type = tarfile.DIRTYPE if directory else tarfile.REGTYPE
        info.mode, info.size = (0o700 if directory else 0o600), len(data)
        if index == len(rows)-1:
            if problem in {"symlink","hardlink","fifo","directory_conflict"}:
                info.type = {"symlink":tarfile.SYMTYPE,"hardlink":tarfile.LNKTYPE,
                             "fifo":tarfile.FIFOTYPE,"directory_conflict":tarfile.DIRTYPE}[problem]
                if problem in {"symlink","hardlink"}:
                    info.linkname = "artifact/empty"
            if problem == "wrong_size":
                info.size += 1
            if problem == "wrong_hash":
                data = b"x"*len(data)
        raw.extend(info.tobuf(format=tarfile.USTAR_FORMAT))
        raw.extend(data)
        raw.extend(b"\0"*((-len(data))%512))
    raw.extend(b"\0"*1024)
    payload = gzip.compress(bytes(raw), mtime=0)
    if problem == "truncated":
        payload = payload[:len(payload)//2]
    path = tmp_path / "malformed.tar.gz"
    path.write_bytes(payload)
    manifest = {"schema_version":"pocketlab-lite.dev-storage-archive/v2", "members":members,
                "format":"tar" if problem == "wrong_format" else "tar.gz",
                "archive_digest":hashlib.sha256(payload).hexdigest()}
    fd = os.open(path, os.O_RDONLY)
    try:
        with pytest.raises(p.PolicyError):
            archive.verify_tar(fd, manifest)
    finally:
        os.close(fd)


def test_source_mutation_after_stream_never_publishes(tree_workspace, monkeypatch):
    w = tree_workspace
    plan = w.manager.plan(w.run, "archive")
    approval = approve(w, plan)
    original = archive.write_general_archive
    def changed(*args, **kwargs):
        original(*args, **kwargs)
        (w.source / "note.txt").write_bytes(b"changed during publication")
    monkeypatch.setattr(archive, "write_general_archive", changed)
    result = apply(w, plan, approval)
    assert result["recovery_required"] and w.source.exists()
    assert not (w.archive / archive.bundle_name(plan["plan_id"])).exists()
