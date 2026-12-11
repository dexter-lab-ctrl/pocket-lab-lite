"""Invocation-owned P3 synthetic workspace fixtures; no historical input."""
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_archive as archive
from dev_storage_execution import Manager, initialize_qualification
from dev_storage_receipts import DOMAIN

CREATED = "2026-11-01T10:00:00Z"
AT = "2026-11-09T10:00:00Z"


def capacity(*, available=32 * 1024**3, free_inodes=10000, total_inodes=20000, block=4096, flags=0):
    return SimpleNamespace(f_bavail=available // (block or 1), f_frsize=block,
                           f_favail=free_inodes, f_files=total_inodes, f_flag=flags)


def create_workspace(tmp_path, monkeypatch, kind="file"):
    root = tmp_path / "workspace"
    destination = tmp_path / "archives"
    destination.mkdir(mode=0o700)
    run = initialize_qualification(root, at=CREATED, kind=kind)
    clock = [AT]
    manager = Manager(root, archive_root=destination, clock=lambda: clock[0])
    # Reproducible immediate capacity fixtures, not physical-host proof.
    # Capacity rejection itself is independently exercised with this boundary.
    monkeypatch.setattr(archive.os, "fstatvfs", lambda fd: capacity())
    return SimpleNamespace(root=root, archive=destination, run=run, clock=clock,
        manager=manager, domain=root / DOMAIN,
        source=root / DOMAIN / "fixtures" / run / {"file": archive.MEMBER, "tree": "artifact", "compressed": "payload.gz", "profile-tree": "artifact", "profile-compressed": "payload.gz"}[kind],
        quarantine=root / DOMAIN / "quarantine" / (run + ".payload"),
        restore=root / DOMAIN / "restores" / (run + ".payload"))


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    return create_workspace(tmp_path, monkeypatch)


@pytest.fixture
def tree_workspace(tmp_path, monkeypatch):
    return create_workspace(tmp_path, monkeypatch, "tree")


@pytest.fixture
def compressed_workspace(tmp_path, monkeypatch):
    return create_workspace(tmp_path, monkeypatch, "compressed")


def approve(workspace, plan):
    oid = plan["plan_id"]
    return workspace.manager.approve(plan, digest=oid,
        intent="authorize:" + plan["action"] + ":" + oid)


def apply(workspace, plan, approval=None):
    approval = approval or approve(workspace, plan)
    return workspace.manager.apply(plan, digest=plan["plan_id"], approval_id=approval["approval_id"])


def operation(workspace, action, reference=None):
    plan = workspace.manager.plan(workspace.run, action, reference=reference)
    receipt = apply(workspace, plan)
    assert receipt["outcome"] == "completed"
    return plan, receipt
