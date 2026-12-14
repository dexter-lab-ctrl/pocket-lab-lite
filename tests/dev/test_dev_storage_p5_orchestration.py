"""Private invocation fixtures; mocked Git/capacity/P3 authority only."""
import argparse
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_maintenance as m
import dev_storage_policy as p

AT = "2026-12-05T10:00:00Z"


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "workspace_identity", lambda *args: "a" * 64)
    import dev_storage_reservation as reservation
    monkeypatch.setattr(reservation, "workspace_identity", lambda *args: "a" * 64)
    monkeypatch.setattr(m, "reject_tracked", lambda *args: None)
    monkeypatch.setattr(m, "git", lambda *args: "b" * 40)
    monkeypatch.setattr(m, "now_utc", lambda: AT)
    monkeypatch.setattr(m, "qualification_context", lambda: None)
    monkeypatch.setattr(m, "fence", lambda root: "P5_AUTHORITY_DOMAIN_UNAVAILABLE")
    monkeypatch.setattr(m.capacity, "workspace_observation", lambda *args: {
        "platform": "linux", "physical_host_status": "not_applicable",
        "source": {"free_bytes": 64, "observed_at": AT, "measurement_status": "current",
                   "confidence": "verified", "origin": "fstatvfs", "scope": "fixture",
                   "inode_total": 100, "inode_free": 90},
        "guest": None, "physical_host": None})
    return tmp_path


def dispatch(root, command, mode="observe", trigger="manual"):
    return m.dispatch(root, argparse.Namespace(command=command, mode=mode, trigger=trigger))


def test_status_and_preview_do_not_create_state(workspace):
    status = dispatch(workspace, "status")
    assert status["latest"] is None
    result = dispatch(workspace, "preview")
    assert result["execution_authorization"] is False
    assert result["inventory_complete"] is False
    # A complete proof that all namespaces are absent is a real zero.
    # An incomplete observation must still be unknown.
    if result["accounting"]["complete"]:
        assert result["managed_allocated_bytes"] == 0
        assert result["managed_pressure"] == "low"
    else:
        assert result["managed_pressure"] == "unknown"
    assert list(workspace.iterdir()) == []


def test_all_modes_no_automatic_effect_and_pause(workspace):
    observe = dispatch(workspace, "run", "observe")
    assisted = dispatch(workspace, "run", "assisted")
    automatic = dispatch(workspace, "run", "automatic")
    for result in (observe, assisted, automatic):
        p.validate_schema("p5-maintenance-result", result)
        assert result["effects"] == [] and result["receipt_ids"] == []
        assert not result["operational_trust"] and not result["qualification_granted"]
    assert automatic["status"] == "blocked"
    assert "P5_STANDING_AUTHORIZATION_UNSUPPORTED" in automatic["reason_codes"]
    dispatch(workspace, "pause")
    assert dispatch(workspace, "run")["reason_codes"] == ["P5_PAUSED"]
    dispatch(workspace, "resume")
    assert dispatch(workspace, "run", trigger="scheduled")["reason_codes"] == ["P5_SCHEDULE_DISABLED"]
    assert not (workspace / ".pocketlab-dev/storage-p3").exists()


def test_recovery_fence_takes_priority(workspace, monkeypatch):
    monkeypatch.setattr(m, "fence", lambda root: "P3_UNRESOLVED_OPERATION")
    result = dispatch(workspace, "run", "automatic")
    assert result["status"] == "recovery_required"
    assert result["effects"] == []


def test_dirty_revision_change_is_not_lost(workspace):
    dispatch(workspace, "run")
    assert m.notify(workspace, "browser")
    with m.domain(workspace, shared=True) as (_, fd, identity):
        first = m.read_dirty(fd, identity)["browser"]["revision"]
    assert m.notify(workspace, "browser")
    with m.domain(workspace, shared=True) as (_, fd, identity):
        second = m.read_dirty(fd, identity)["browser"]["revision"]
    assert first != second
    assert not (workspace / ".pocketlab-dev/storage-p3").exists()


def test_forged_local_binding_is_not_permissive(workspace):
    dispatch(workspace, "pause")
    _, _, digest = m.policy_context()
    with m.domain(workspace, create=True) as (_, fd, identity):
        body = {"schema_version": m.VERSION, "workspace": "e" * 64,
                "policy_digest": digest, "config": m.load_defaults()}
        m.replace_record(fd, m.OVERRIDE, body, limit=16384)
    with pytest.raises(p.PolicyError, match="P5_CONFIG_BINDING_INVALID"):
        dispatch(workspace, "run")


def test_scheduled_cadence_survives_manual_observation(workspace, monkeypatch):
    dispatch(workspace, "run")
    _, _, digest = m.policy_context()
    with m.domain(workspace, create=True) as (_, fd, identity):
        config = m.load_defaults()
        config["schedule_enabled"] = True
        m.replace_record(fd, m.OVERRIDE, {"schema_version": m.VERSION, "workspace": identity,
            "policy_digest": digest, "config": config}, limit=16384)
    first = dispatch(workspace, "run", trigger="scheduled")
    assert first["freshness"] == "current"
    monkeypatch.setattr(m, "now_utc", lambda: "2026-12-05T11:00:00Z")
    dispatch(workspace, "run")
    result = dispatch(workspace, "run", trigger="scheduled")
    assert result["reason_codes"] == ["P5_SCHEDULE_COALESCED"]
    assert not result["effects"]
