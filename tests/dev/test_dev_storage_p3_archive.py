"""P3 local archive publication, strict restore and interruption fixtures."""
import hashlib
import json
import os
import tarfile

import pytest

from p3_storage_fixture import workspace, approve, apply, operation, capacity
import dev_storage_archive as archive
import dev_storage_policy as p
import dev_storage_receipts as evidence


def test_archive_bundle_manifest_source_retention_and_idempotency(workspace):
    original = workspace.source.read_bytes()
    plan, receipt = operation(workspace, "archive")
    bundle = workspace.archive / archive.bundle_name(plan["plan_id"])
    manifest = json.loads((bundle / "manifest.json").read_text())
    p.validate_schema("p3-archive", manifest)
    p.validate_schema("p3-receipt", receipt)
    raw = (bundle / archive.archive_filename(manifest["format"])).read_bytes()
    assert manifest["archive_digest"] == hashlib.sha256(raw).hexdigest() == receipt["archive_digest"]
    assert manifest["members"] == [{"name":"payload.txt","type":"file","size":len(original),"sha256":hashlib.sha256(original).hexdigest()}]
    assert workspace.source.read_bytes() == original
    assert receipt["effects"] == ["archive_published"]
    assert receipt["actual_reclaimed_bytes"] is None
    assert workspace.manager.apply(plan, digest=plan["plan_id"], approval_id=receipt["approval_id"]) == receipt
    assert len(list(workspace.archive.iterdir())) == 1


def test_existing_destination_preserved(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    approval = approve(workspace, plan)
    final = workspace.archive / archive.bundle_name(plan["plan_id"])
    final.mkdir(mode=0o700)
    sentinel = final / "existing"
    sentinel.write_bytes(b"preserve")
    receipt = apply(workspace, plan, approval)
    assert receipt["outcome"] == "blocked"
    assert sentinel.read_bytes() == b"preserve"
    assert workspace.source.is_file()


@pytest.mark.parametrize("failure", ["partial_write", "source_changed", "publication_interrupted", "receipt"])
def test_archive_failure_never_retires_source(workspace, monkeypatch, failure):
    plan = workspace.manager.plan(workspace.run, "archive")
    approval = approve(workspace, plan)
    if failure == "partial_write":
        def broken(fd, *args, **kwargs):
            os.write(fd, b"partial")
            raise OSError("injected")
        monkeypatch.setattr(archive, "write_general_archive", broken)
    elif failure == "source_changed":
        original = archive.write_general_archive
        def changed(*args, **kwargs):
            original(*args, **kwargs)
            workspace.source.write_bytes(b"modified by fixture")
        monkeypatch.setattr(archive, "write_general_archive", changed)
    elif failure == "publication_interrupted":
        original = archive.rename_noreplace
        def interrupted(*args, **kwargs):
            original(*args, **kwargs)
            raise KeyboardInterrupt()
        monkeypatch.setattr(archive, "rename_noreplace", interrupted)
    else:
        def broken_receipt(*args, **kwargs):
            raise OSError("injected receipt publication failure")
        monkeypatch.setattr(evidence.Store, "receipt", broken_receipt)
    result = apply(workspace, plan, approval)
    assert result["recovery_required"] is True
    assert workspace.source.is_file()
    observed = workspace.manager.reconcile(plan["plan_id"])
    assert observed["recovery_required"] is True
    if failure in {"partial_write", "source_changed"}:
        assert observed["observed"]["archive_partial"] == "present"
        assert observed["observed"]["archive"] == "absent"
    if failure == "receipt":
        assert observed["observed"]["archive"] == "present"
        assert observed["observed"]["archive_verification"] == "verified_without_final_receipt"
    assert workspace.manager.reconcile(plan["plan_id"]) == observed


@pytest.mark.parametrize("problem", ["digest", "manifest", "missing_member", "unexpected_member"])
def test_corrupt_archive_or_manifest_cannot_restore(workspace, problem):
    plan, _ = operation(workspace, "archive")
    bundle = workspace.archive / archive.bundle_name(plan["plan_id"])
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    file = bundle / archive.archive_filename(manifest["format"])
    if problem == "digest":
        file.write_bytes(b"corrupt")
    elif problem == "manifest":
        manifest["artifact_id"] = "a"*64
        manifest_path.write_text(json.dumps(manifest))
    elif problem == "missing_member":
        file.unlink()
    else:
        (bundle / "unexpected").write_bytes(b"extra")
    with pytest.raises((OSError, p.PolicyError)):
        workspace.manager.plan(workspace.run, "restore", reference=plan["plan_id"])
    assert not workspace.restore.exists()
    assert workspace.source.is_file()


def test_restore_after_explicit_retirement(workspace):
    original = workspace.source.read_bytes()
    archived, _ = operation(workspace, "archive")
    operation(workspace, "quarantine")
    operation(workspace, "retire", reference=archived["plan_id"])
    plan, receipt = operation(workspace, "restore", reference=archived["plan_id"])
    assert workspace.restore.read_bytes() == original
    assert not workspace.source.exists() and not workspace.quarantine.exists()
    assert receipt["effects"] == ["restore_published"]
    assert workspace.manager.apply(plan, digest=plan["plan_id"], approval_id=receipt["approval_id"]) == receipt
    repeat = workspace.manager.plan(workspace.run, "restore", reference=archived["plan_id"])
    assert "P3_DESTINATION_CONFLICT" in repeat["reasons"]


def test_restore_from_quarantine_preserves_quarantine(workspace):
    original = workspace.source.read_bytes()
    quarantined, _ = operation(workspace, "quarantine")
    _, receipt = operation(workspace, "restore", reference=quarantined["plan_id"])
    assert receipt["outcome"] == "completed"
    assert workspace.restore.read_bytes() == workspace.quarantine.read_bytes() == original
    assert not workspace.source.exists()


def test_restore_conflict_and_interrupted_publication(workspace, monkeypatch):
    archived, _ = operation(workspace, "archive")
    plan = workspace.manager.plan(workspace.run, "restore", reference=archived["plan_id"])
    approval = approve(workspace, plan)
    original = evidence.Store.state
    def interrupted(self, fd, plan, approval, state, *args, **kwargs):
        if plan["action"] == "restore" and state == "completed":
            raise KeyboardInterrupt()
        return original(self, fd, plan, approval, state, *args, **kwargs)
    monkeypatch.setattr(evidence.Store, "state", interrupted)
    receipt = apply(workspace, plan, approval)
    assert receipt["outcome"] == "interrupted"
    assert workspace.restore.is_file()
    assert workspace.manager.reconcile(plan["plan_id"])["observed"]["restore"] == "verified-present"
    assert workspace.manager.reconcile(plan["plan_id"])["recovery_required"] is True


def tar_bytes(name, data=b"x", *, kind=tarfile.REGTYPE, extra=False, size=None):
    member = tarfile.TarInfo(name)
    member.mode = 0o600
    member.type = kind
    member.size = len(data) if size is None else size
    if kind == tarfile.SYMTYPE:
        member.linkname = "/outside"
    block = member.tobuf(format=tarfile.USTAR_FORMAT) + data + b"\0" * ((-len(data)) % 512)
    return block + (block if extra else b"") + b"\0"*1024


@pytest.mark.parametrize("problem", ["traversal", "absolute", "unexpected", "symlink", "fifo",
                                     "duplicate", "missing", "expansion", "checksum", "truncated"])
def test_strict_tar_parser_rejects_unsafe_members(tmp_path, problem):
    name = {"traversal":"../payload.txt","absolute":"/payload.txt","unexpected":"other.txt"}.get(problem,"payload.txt")
    kind = {"symlink":tarfile.SYMTYPE,"fifo":tarfile.FIFOTYPE}.get(problem,tarfile.REGTYPE)
    raw = tar_bytes(name, kind=kind, extra=problem == "duplicate", size=archive.MAX_PAYLOAD + 1 if problem == "expansion" else None)
    if problem == "missing":
        raw = b"\0"*1024
    if problem == "truncated":
        raw = raw[:512]
    path = tmp_path / "archive.tar"
    path.write_bytes(raw)
    manifest = {"format":"tar","archive_digest":hashlib.sha256(raw).hexdigest(),
                "members":[{"name":"payload.txt","size":archive.MAX_PAYLOAD+1 if problem == "expansion" else 1,
                            "sha256":"a"*64 if problem == "checksum" else hashlib.sha256(b"x").hexdigest()}]}
    fd = os.open(path, os.O_RDONLY)
    try:
        with pytest.raises(p.PolicyError):
            archive.verify_tar(fd, manifest)
    finally:
        os.close(fd)


@pytest.mark.parametrize("problem", ["unknown", "bytes", "inodes", "readonly"])
def test_capacity_rejects_unknown_or_insufficient(workspace, monkeypatch, problem):
    config = p.load_json(p.CONTRACT / "policy.json")
    values = {"unknown":capacity(block=0),"bytes":capacity(available=0),
              "inodes":capacity(free_inodes=1),"readonly":capacity(flags=getattr(os, "ST_RDONLY", 1))}[problem]
    monkeypatch.setattr(archive.os, "fstatvfs", lambda fd: values)
    with archive.local_provider(workspace.archive, workspace.root) as (fd, _):
        with pytest.raises(p.PolicyError):
            archive.require_capacity(fd, 1024, config)


def test_nas_default_disabled_wrong_mount_and_no_local_fallback(workspace, monkeypatch):
    assert archive.nas_observation()["reason"] == "P3_NAS_DISABLED"
    absent = archive.nas_observation(workspace.archive.with_name("missing"), "a"*64)
    assert absent["mount_present"] is False and absent["enabled"] is False
    real = archive.nas_observation(workspace.archive, "a"*64)
    assert real["mount_present"] is False and real["fallback_allowed"] is False
    monkeypatch.setattr(archive, "mount_details", lambda fd: {
        "filesystem":"cifs","mountpoint":workspace.archive,"mount_identity":"b"*64})
    wrong = archive.nas_observation(workspace.archive, "a"*64)
    assert wrong["mount_identity_matches"] is False
    match = archive.nas_observation(workspace.archive, "b"*64)
    assert match["mount_identity_matches"] is True
    assert match["enabled"] is False and match["reason"] == "P3_NAS_AUTHORIZATION_BLOCKED"
    workspace.manager.provider = "nas"
    with pytest.raises(p.PolicyError, match="P3_NAS_AUTHORIZATION_BLOCKED"):
        workspace.manager.plan(workspace.run, "archive")
    assert not list(workspace.archive.iterdir())
