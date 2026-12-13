"""Authored fixed-block accounting regressions; no mount required."""
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import dev_storage_allocation_fs as fs
import dev_storage_policy as p


def allocator():
    return fs.Allocator(sqlite3.connect(":memory:"), {"qualification_run_id": "a" * 32}, 1000, 1000)


def test_sparse_blocks_and_transient_highwater():
    item = allocator()
    baseline = item.begin()
    temporary = item.child(fs.ROOT, b"temporary")["id"]
    ino = item.create(temporary, b"scratch", 0o600)
    item.write(ino, 2 * fs.BLOCK, b"x")
    assert item.node(ino)["size"] == 2 * fs.BLOCK + 1
    assert item.read(ino, 0, 2 * fs.BLOCK + 1) == bytes(2 * fs.BLOCK) + b"x"
    item.resize(ino, 0)
    item.remove(temporary, b"scratch")
    proof = item.finish()
    assert proof["final"] == baseline
    assert proof["peaks"]["temporary"] - baseline["groups"]["temporary"] == 2 * fs.BLOCK
    assert proof["peaks"]["aggregate"] - baseline["groups"]["aggregate"] == 2 * fs.BLOCK
    assert proof["host_backing_allocation_measured"] is False
    with pytest.raises(OSError):
        item.create(temporary, b"after-finish", 0o600)


def test_staging_role_transfer_and_combined_peak():
    item = allocator()
    baseline = item.begin()
    output = item.child(fs.ROOT, b"output")["id"]
    scope = item.create(output, b"synthetic-copy-" + b"a" * 32, 0o700, True)
    archives = item.create(scope, b"archives", 0o700, True)
    stage = item.create(archives, b".partial-a", 0o700, True)
    file = item.create(stage, b"archive.tar", 0o600)
    item.write(file, 0, b"x" * fs.BLOCK)
    item.rename(archives, b".partial-a", archives, b"published")
    proof = item.finish()
    assert proof["peaks"]["staging"] == 3 * fs.BLOCK
    assert proof["final"]["groups"]["staging"] == 0
    assert proof["final"]["roles"]["archive"]["allocated_bytes"] == 3 * fs.BLOCK
    assert proof["peaks"]["archive_restore"] == 3 * fs.BLOCK
    assert proof["baseline"] == baseline


def test_unlinked_open_file_remains_allocated_until_release():
    item = allocator()
    item.begin()
    temporary = item.child(fs.ROOT, b"temporary")["id"]
    ino = item.create(temporary, b"scratch", 0o600)
    handle = item.open(ino, 0)
    item.write(ino, 0, b"x")
    item.remove(temporary, b"scratch")
    with pytest.raises(p.PolicyError, match="P4_ALLOCATION_SCOPE_INCOMPLETE"):
        item.finish()
    item.release(handle)
    assert item.finish()["final"]["roles"]["temporary"]["data_bytes"] == 0


def test_budget_breach_rolls_back_allocation(monkeypatch):
    monkeypatch.setattr(fs, "LIMITS", {**fs.LIMITS, "temporary": fs.BLOCK})
    item = allocator()
    item.begin()
    temporary = item.child(fs.ROOT, b"temporary")["id"]
    ino = item.create(temporary, b"scratch", 0o600)
    with pytest.raises(OSError):
        item.write(ino, 0, b"x")
    assert item.node(ino)["size"] == 0
    assert item.finish()["peaks"]["temporary"] == 2 * fs.BLOCK


def test_exact_proof_rejects_replayed_scope_and_tampered_peaks():
    import copy
    import hashlib
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    import dev_storage_allocation as allocation
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    scope = {"qualification_run_id": "a" * 32, "case_id": "Q8-003",
             "source_head": "b" * 40, "source_tree": "c" * 40, "workspace": "d" * 64,
             "executor_id": "e" * 64, "producer_id": "browser-tests",
             "artifact_class": "deterministic-completion-summary",
             "capabilities": ["archive", "recover"], "profile_id": "p4-small-completion-summary/v1"}
    item = fs.Allocator(sqlite3.connect(":memory:"), scope, 1000, 1000)
    baseline = item.begin()
    temporary = item.child(fs.ROOT, b"temporary")["id"]
    ino = item.create(temporary, b"payload", 0o600)
    item.write(ino, 0, b"data")
    terminal = item.finish()
    def envelope(action, nonce, value):
        body = {"nonce": nonce * 64, "scope": scope, "action": action,
                "mount_identity": "f" * 64, "value": value}
        return {"body": body, "signature": key.sign(p.canonical(body)).hex()}
    proof = {"schema_version": allocation.VERSION, "public_key": public,
             "begin": envelope("begin", "1", baseline),
             "finish": envelope("finish", "2", terminal)}
    assert allocation.verify_proof(proof, scope)["temporary"] == 2 * fs.BLOCK
    with pytest.raises(p.PolicyError):
        allocation.verify_proof(proof, {**scope, "qualification_run_id": "0" * 32})
    with pytest.raises(p.PolicyError):
        allocation.verify_proof(proof, scope, "0" * 64)
    tampered = copy.deepcopy(proof)
    tampered["finish"]["body"]["value"]["peaks"]["temporary"] = 0
    with pytest.raises(p.PolicyError):
        allocation.verify_proof(tampered, scope)
    with pytest.raises(p.PolicyError):
        allocation.verify_proof(proof, {**scope, "executor_id": hashlib.sha256(bytes.fromhex(public)).hexdigest()})


def test_backing_capacity_failure_rolls_back_mutation():
    def reserve():
        raise OSError(28, "fixture reserve")
    item = fs.Allocator(sqlite3.connect(":memory:"), {"qualification_run_id": "a" * 32},
                        1000, 1000, backing_reserve=reserve)
    item.begin()
    temporary = item.child(fs.ROOT, b"temporary")["id"]
    with pytest.raises(OSError):
        item.create(temporary, b"not-written", 0o600)
    assert item.children(temporary) == []
