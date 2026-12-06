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
