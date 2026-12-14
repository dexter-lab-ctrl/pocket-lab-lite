"""Pure/simulated admission; no actual host capacity or producer runs."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_admission as admission
import dev_storage_policy as p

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
    monkeypatch.setattr(admission, "preflight", lambda *a, **k: {
        "status": "blocked", "reason_codes": ["P5_OPERATIONAL_RESERVATION_AUTHORITY_UNAVAILABLE"]})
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
