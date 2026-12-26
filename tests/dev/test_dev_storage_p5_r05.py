"""P5 R05 integrated seams: maintenance, R04 enrollment and fail-closed admission."""
import argparse
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_maintenance as maintenance
import dev_storage_policy as policy
import dev_storage_r02_measurement as r02
import dev_storage_r04_coordination as r04
import dev_storage_reservation as reservation


AT = "2026-12-26T10:00:00Z"


@pytest.fixture
def enrolled_workspace(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir(mode=0o700)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    monkeypatch.setattr(reservation, "LocalObservation", lambda *_args: None)
    monkeypatch.setattr(reservation, "reject_tracked", lambda *_args: None)
    monkeypatch.setattr(reservation, "fence_p3", lambda *_args: None)
    monkeypatch.setattr(reservation, "git", lambda *_args: "a" * 40)
    monkeypatch.setattr(reservation, "now_utc", lambda: AT)
    monkeypatch.setattr(
        reservation,
        "observations",
        lambda *_args: (
            "linux",
            [{
                "filesystem_identity": "c" * 64,
                "free_bytes": 200 * 1024**3,
                "free_inodes": 2_000_000,
                "total_inodes": 3_000_000,
            }],
            [],
        ),
    )
    monkeypatch.setattr(r04, "now_utc", lambda: AT)
    r04.enroll(root)
    return root


def dispatch(root, command, *, mode="observe", trigger="manual"):
    return maintenance.dispatch(
        root, argparse.Namespace(command=command, mode=mode, trigger=trigger)
    )


def _record_r02_state(root, monkeypatch):
    monkeypatch.setattr(r02, "now_utc", lambda: AT)
    monkeypatch.setattr(
        r02.capacity,
        "workspace_observation",
        lambda *_args: {
            "platform": "linux",
            "source": {
                "free_bytes": 64,
                "inode_total": 100,
                "inode_free": 90,
                "observed_at": AT,
                "measurement_status": "current",
                "confidence": "verified",
            },
            "guest": None,
            "physical_host": None,
            "physical_host_status": "not_applicable",
            "physical_host_error": None,
        },
    )
    value = {
        "reservation_id": "a" * 32,
        "workspace": "b" * 64,
        "producer": "docs",
        "producer_id": r02.CANONICAL_PRODUCERS["docs"],
        "scope": policy.digest("r05-r02"),
        "source_head": "c" * 40,
        "source_tree": "d" * 40,
        "policy_digest": "e" * 64,
        "r03_binding_digest": "f" * 64,
    }
    r02.observe(root, "docs", value, scope="r05-r02", event="admission")
    return root / r02.DOMAIN / r02.SLOT


def test_r05_read_only_maintenance_accepts_enrolled_r04_workspace(enrolled_workspace):
    result = dispatch(enrolled_workspace, "status")
    assert result["execution_authorization"] is False
    assert result["producer_reservation"]["state"] == "none"


def _configure_synthetic_observation(root, monkeypatch):
    """Use the real P5 coordinator/SQLite path with one owned fixture record."""
    import os

    import dev_storage_adapters as adapters
    import dev_storage_inventory as inventory
    import dev_storage_summary_authority as summary_authority
    from dev_storage_fs import absolute_dir, identity, open_member, parent_dir

    monkeypatch.setattr(maintenance, "workspace_identity", lambda *_args: "a" * 64)
    monkeypatch.setattr(maintenance, "reject_tracked", lambda *_args: None)
    monkeypatch.setattr(maintenance, "git", lambda *_args: "b" * 40)
    monkeypatch.setattr(maintenance, "now_utc", lambda: AT)
    monkeypatch.setattr(maintenance, "qualification_context", lambda: None)
    monkeypatch.setattr(maintenance, "fence", lambda *_args: None)
    monkeypatch.setattr(
        maintenance.capacity,
        "workspace_observation",
        lambda *_args: {
            "platform": "linux",
            "physical_host_status": "not_applicable",
            "source": {
                "free_bytes": 64,
                "observed_at": AT,
                "measurement_status": "current",
                "confidence": "verified",
                "origin": "fstatvfs",
                "scope": "fixture",
                "inode_total": 100,
                "inode_free": 90,
            },
            "guest": None,
            "physical_host": None,
        },
    )

    namespace = "browser-summaries"
    producer = "browser-tests"
    run = "0" * 32
    payload = root / inventory.NAMESPACES[namespace][0] / run / "summary.json"
    payload.parent.mkdir(mode=0o700, parents=True)
    payload.write_bytes(b"payload")
    owner = payload.parent / "owner.json"
    owner.write_bytes(b"owned fixture")
    relative = str(owner.relative_to(root))
    policy_config, registry, _ = maintenance.policy_context()
    owners = policy.validate_policy(policy_config, registry)

    def selected(observed_root, relatives, at):
        rows = []
        for item in relatives:
            if item != relative or not (observed_root / item).is_file():
                rows.append(adapters.unknown(item, at, "missing"))
                continue
            with absolute_dir(observed_root) as repo, parent_dir(repo, item) as (parent, leaf):
                with open_member(parent, leaf) as fd:
                    marker = os.read(fd, 128)
            row = adapters.facts_row(
                producer,
                run,
                str(payload.relative_to(root)),
                "regenerable_scratch",
                at,
                schema=summary_authority.VERSION,
                source="a" * 64,
                state="completed",
                outcome="success",
                original="completed",
                existence="present",
                ownership="verified",
                containment="verified",
                sensitivity="routine",
                anchor=at,
                evidence=["b" * 64],
                signals={**dict.fromkeys(policy.SIGNAL_REASONS, False), "audit_hold": marker == b"hold"},
            )
            row.update(reference_complete=True, regeneration_verified=True, storage_tier="local_working")
            rows.append(row)
        return {"artifacts": rows, "references": []}

    class SyntheticManager:
        def __init__(self, observed_root, *, producer_id, artifact_class, **_kwargs):
            self.root = observed_root
            self.producer = producer_id

        def accounting_observation(self, observed_run, *, at, deadline):
            assert observed_run == run
            row = selected(self.root, [relative], at)["artifacts"][0]
            with absolute_dir(self.root) as repo, parent_dir(repo, row["logical_path"]) as (parent, leaf):
                with open_member(parent, leaf, metadata_only=True) as fd:
                    stat_result = os.fstat(fd)
                    allocation_identity = policy.digest(identity(fd))
            row["measurement"].update(
                apparent_bytes=stat_result.st_size,
                allocated_bytes=stat_result.st_blocks * 512,
                measured_scope="exact",
                measurement_status="current",
                allocation_identity=allocation_identity,
                disjoint=True,
                reason=None,
            )
            decision = policy.decide(row, policy_config, *owners, [], policy.instant(at))
            return decision, [[allocation_identity, stat_result.st_blocks * 512, row["logical_path"]]]

    monkeypatch.setattr(adapters, "observe_selected", selected)
    monkeypatch.setattr(maintenance, "Manager", SyntheticManager)
    return payload


def test_r05_observe_accounting_and_r04_reservation_remain_fail_closed(
    enrolled_workspace, monkeypatch
):
    payload = _configure_synthetic_observation(enrolled_workspace, monkeypatch)
    r02_slot = _record_r02_state(enrolled_workspace, monkeypatch)
    local_slot = enrolled_workspace / r04.LOCAL_DOMAIN / r04.LOCAL_SLOT
    before_r02 = r02_slot.read_bytes()
    before_r04 = local_slot.read_bytes()
    preview = dispatch(enrolled_workspace, "preview")
    assert preview["execution_authorization"] is False
    assert not (enrolled_workspace / maintenance.DOMAIN / maintenance.LATEST).exists()
    assert r02_slot.read_bytes() == before_r02
    assert local_slot.read_bytes() == before_r04

    expected = payload.stat().st_blocks * 512
    result = dispatch(enrolled_workspace, "run")
    for _ in range(200):
        if result["accounting"]["complete"]:
            break
        result = dispatch(enrolled_workspace, "run")
    assert result["accounting"]["complete"], result["accounting"]
    assert result["managed_allocated_bytes"] == expected
    assert result["effects"] == []
    assert result["execution_authorization"] is False

    payload.write_bytes(b"changed payload" * 1024)
    assert maintenance.notify(enrolled_workspace, "browser-summaries")
    changed = dispatch(enrolled_workspace, "run")
    for _ in range(200):
        if changed["accounting"]["complete"]:
            break
        changed = dispatch(enrolled_workspace, "run")
    assert changed["accounting"]["complete"]
    assert changed["managed_allocated_bytes"] == payload.stat().st_blocks * 512

    active = reservation.reserve(
        enrolled_workspace,
        "docs",
        [enrolled_workspace / "owned"],
        scope="r05-reservation",
    )
    conservative = reservation.recheck(
        enrolled_workspace,
        "docs",
        active["reservation_id"],
        [enrolled_workspace / "owned"],
        scope="r05-reservation",
        stage="docs:finalization",
        measurement={"required_bytes": 1, "required_inodes": 1},
    )
    assert conservative["admission_mode"] == "full-peak"
    assert conservative["required_bytes"] == reservation.PEAKS["docs"][0]
    assert reservation.status(enrolled_workspace)["state"] == "active"
    status = dispatch(enrolled_workspace, "status")
    assert status["producer_reservation"]["state"] == "active"
    assert reservation.status(enrolled_workspace)["state"] == "active"
    assert r02_slot.read_bytes() == before_r02
    assert local_slot.read_bytes() == before_r04

    unknown = enrolled_workspace / maintenance.DOMAIN / "unrecognized"
    unknown.mkdir()
    with pytest.raises(policy.PolicyError, match="P5_PUBLICATION_UNCERTAIN"):
        dispatch(enrolled_workspace, "status")
