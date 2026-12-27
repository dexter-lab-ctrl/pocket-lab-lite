"""Pure/simulated admission; no actual host capacity or producer runs."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_admission as admission
import dev_storage_policy as p
import dev_storage_reservation as reservation

AT = "2026-12-05T10:00:00Z"


def test_unconsumed_reservations_count_once():
    boundary = {"filesystem_identity": "a" * 64, "free_bytes": 100, "free_inodes": 100}
    args = dict(peak_bytes=30, peak_inodes=10, reserve_bytes=40, reserve_inodes=5,
                outstanding_bytes=30, outstanding_inodes=5)
    result = admission.boundary_decision(boundary, **args)
    assert result["status"] == "proceed" and result["headroom_bytes"] == 0
    assert result["execution_authorization"] is False
    assert admission.boundary_decision(boundary, **{**args, "outstanding_bytes": 31})["status"] == "blocked"
    assert admission.boundary_decision(boundary, **{**args, "outstanding_inodes": 86})["status"] == "blocked"
    assert admission.boundary_decision(boundary, **{**args, "outstanding_bytes": None})["status"] == "blocked"


def test_physical_volume_mandatory_floor_and_preferred_warning():
    policy = p.load_json(p.CONTRACT / "policy.json")
    b = policy["budgets"]
    row = {"free_bytes": b["host_emergency_bytes"] + 20, "observed_at": AT,
           "confidence": "verified", "measurement_status": "current"}
    raw = {"platform": "wsl2", "physical_host_status": "current", "physical_host": row}
    assert admission.physical_decision(policy, raw, AT, peak_bytes=10, outstanding_bytes=10)["status"] == "warning"
    assert admission.physical_decision(policy, raw, AT, peak_bytes=11, outstanding_bytes=10)["status"] == "blocked"
    assert admission.physical_decision(policy, {**raw, "physical_host": None}, AT,
                                        peak_bytes=1, outstanding_bytes=0)["status"] == "blocked"
    assert admission.physical_decision(policy, raw, "2027-01-01T00:00:00Z",
                                        peak_bytes=1, outstanding_bytes=0)["status"] == "blocked"
    assert admission.physical_decision(policy, {"platform": "linux"}, AT,
                                        peak_bytes=1, outstanding_bytes=0)["physical_host"] == "not_applicable"


def test_explicit_required_lane_fails_before_allocation(tmp_path, monkeypatch):
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    def reject(*args, **kwargs):
        raise p.PolicyError("P5_PRODUCER_ADMISSION_BLOCKED")
    monkeypatch.setattr(reservation, "reserve", reject)
    monkeypatch.delenv("POCKETLAB_P4_STANDARD_RESERVATION", raising=False)
    from dev_storage_browser import managed_run
    with pytest.raises(p.PolicyError, match="P5_PRODUCER_ADMISSION_BLOCKED"):
        with managed_run(tmp_path):
            pytest.fail("producer allocation was reached")
    assert list(tmp_path.iterdir()) == []


def test_legacy_lane_explicitly_not_p5_admitted(tmp_path, monkeypatch):
    monkeypatch.delenv("POCKETLAB_P5_PRODUCER_ADMISSION", raising=False)
    monkeypatch.setattr(admission, "preflight", lambda *a, **k: pytest.fail("unselected preflight"))
    result = admission.require_if_selected(tmp_path, "docs")
    assert result["status"] == "unsupported"
    assert result["execution_authorization"] is False
    assert list(tmp_path.iterdir()) == []


@pytest.fixture
def admission_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(reservation, "LocalObservation", lambda *a: None)
    monkeypatch.setattr(reservation, "workspace_identity", lambda *a: "a" * 64)
    monkeypatch.setattr(reservation, "reject_tracked", lambda *a: None)
    monkeypatch.setattr(reservation, "fence_p3", lambda *a: None)
    monkeypatch.setattr(reservation, "git", lambda *a: "b" * 40)
    monkeypatch.setattr(reservation, "now_utc", lambda: AT)
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    return tmp_path


def test_durable_reservation_serializes_producers_and_binds_terminal(admission_workspace):
    root = admission_workspace
    paths = [root / "scratch"]
    assert admission.preflight(root, "docs", paths)["status"] == "proceed"
    assert list(root.iterdir()) == []
    first = reservation.reserve(root, "docs", paths, scope="run-a")
    assert first["reservation_created"] and first["execution_authorization"] is False
    assert reservation.status(root)["state"] == "active"
    with pytest.raises(p.PolicyError, match="P5_RESERVATION_UNRESOLVED"):
        reservation.reserve(root, "browser", paths, scope="run-b")
    with pytest.raises(p.PolicyError, match="P5_RESERVATION_TERMINAL_RUN_CHANGED"):
        reservation.complete(root, "docs", first["reservation_id"], {"run_id": "wrong"}, scope="run-a")
    assert reservation.status(root)["state"] == "active"
    reservation.complete(root, "docs", first["reservation_id"], {"run_id": "run-a"}, scope="run-a")
    assert reservation.status(root)["state"] == "completed"
    second = reservation.reserve(root, "browser", paths, scope="run-b")
    assert second["reservation_id"] != first["reservation_id"]


def test_changed_scope_and_capacity_never_clear_active(admission_workspace, monkeypatch):
    root = admission_workspace
    paths = [root / "scratch"]
    first = reservation.reserve(root, "docs", paths, scope="run-a")
    with pytest.raises(p.PolicyError, match="P5_RESERVATION_SOURCE_CHANGED"):
        reservation.recheck(root, "docs", first["reservation_id"], [root / "other"], scope="run-a")
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": "c" * 64, "free_bytes": 1,
         "free_inodes": 1, "total_inodes": 3_000_000}], []))
    with pytest.raises(p.PolicyError):
        reservation.recheck(root, "docs", first["reservation_id"], paths, scope="run-a")
    assert reservation.status(root)["state"] == "active"


def test_unproven_windows_backing_blocks_before_reservation(admission_workspace, monkeypatch):
    root = admission_workspace
    monkeypatch.setattr(reservation, "observations", lambda *a: ("wsl2", [
        {"filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    assert admission.preflight(root, "docs", [root / "scratch"])["status"] == "blocked"
    assert list(root.iterdir()) == []


def test_source_package_temp_backing_mismatch_fails_closed(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir(mode=0o700)
    seen = []

    def identity(_fd):
        seen.append(True)
        return {"device": 1 if len(seen) == 1 else 2, "mount": "native"}

    monkeypatch.setattr(admission, "identity", identity)
    with pytest.raises(p.PolicyError, match="P5_SOURCE_PACKAGE_TMPDIR_BACKING_CHANGED"):
        admission.approved_temporary_path(root)
    assert len(seen) == 2
