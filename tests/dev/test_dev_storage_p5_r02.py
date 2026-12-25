"""P5 R02 bounded measurement and stage-aware admission fixtures.

These tests exercise only synthetic private directories.  They do not launch a
producer, a browser, a qualification runtime, or a release tool.
"""
from pathlib import Path
import os
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_policy as p
import dev_storage_r02_measurement as r02
import dev_storage_reservation as reservation


def binding(scope="run-a", producer="docs"):
    return {
        "reservation_id": "a" * 32,
        "workspace": "b" * 64,
        "producer": producer,
        "producer_id": r02.CANONICAL_PRODUCERS[producer],
        "scope": p.digest(scope),
        "source_head": "c" * 40,
        "source_tree": "d" * 40,
        "policy_digest": "e" * 64,
        "r03_binding_digest": "f" * 64,
    }


def capacity(monkeypatch):
    monkeypatch.setattr(r02.capacity, "workspace_observation", lambda root, at: {
        "platform": "linux", "observed_at": at,
        "source": {"free_bytes": 100 * 1024**3, "inode_total": 1000000, "inode_free": 900000,
                    "measurement_status": "current", "confidence": "verified"},
        "guest": None, "physical_host": None, "physical_host_status": "not_applicable",
        "physical_host_error": None, "complete": True,
    })


def test_bounded_measurement_counts_apparent_allocated_and_unique_inodes(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    (root / "payload").write_bytes(b"x" * 4096)
    sparse = root / "sparse"
    with sparse.open("wb") as stream:
        stream.seek(1024 * 1024)
        stream.write(b"x")
    result = r02._measure_roots([root])
    assert result["status"] == "complete"
    assert result["apparent_bytes"] >= 1024 * 1024
    assert result["allocated_bytes"] < result["apparent_bytes"]
    assert result["unique_inodes"] >= 3


def test_directory_enumeration_is_bounded_before_materialization(tmp_path, monkeypatch):
    root = tmp_path / "run"
    root.mkdir()
    monkeypatch.setattr(r02, "MAX_ENTRIES", 3)
    for index in range(5):
        (root / f"member-{index}").write_bytes(b"x")
    result = r02._measure_roots([root])
    assert result["status"] == "incomplete"
    assert "P5_R02_MEASUREMENT_LIMIT" in result["reasons"]
    assert result["entries"] <= 3


def test_hardlinks_symlinks_and_overlapping_roots_fail_closed(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    source = root / "source"
    source.write_text("bounded")
    os.link(source, root / "alias")
    (root / "link").symlink_to(source)
    result = r02._measure_roots([root, root])
    assert result["status"] == "incomplete"
    assert "P5_R02_HARDLINK_AMBIGUITY" in result["reasons"]
    assert "P5_R02_SYMLINK_UNFOLLOWED" in result["reasons"]
    assert "P5_R02_OVERLAP_OR_HARDLINK" in result["reasons"]


def test_missing_root_is_unknown_not_zero_and_status_is_read_only(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    assert r02.status(root)["state"] == "none"
    assert not (root / ".pocketlab-dev").exists()
    result = r02._measure_roots([root / "missing"])
    assert result["status"] == "incomplete"
    assert result["apparent_bytes"] is None
    assert result["allocated_bytes"] is None
    assert result["unique_inodes"] is None


def test_measurement_record_is_outside_run_root_and_stage_demand_is_bounded(tmp_path, monkeypatch):
    capacity(monkeypatch)
    run = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    run.mkdir(parents=True)
    (run / "first").write_bytes(b"a" * 32)
    value = binding()
    first = r02.observe(tmp_path, "docs", value, scope="run-a", event="admission")
    (run / "second").write_bytes(b"b" * 64)
    second = r02.observe(tmp_path, "docs", value, scope="run-a", stage="docs:finalization",
                         event="stage_recheck")
    slot = tmp_path / r02.DOMAIN / r02.SLOT
    assert slot.is_file() and not slot.is_relative_to(run)
    assert second["r03_binding_digest"] == value["r03_binding_digest"]
    assert second["coverage"]["status"] == "complete"
    demand = r02.stage_demand("docs", "docs:finalization", value, second,
                              peak_bytes=8 * 1024**3, peak_inodes=200000)
    assert demand["admission_mode"] == "stage-envelope"
    assert demand["required_bytes"] < 8 * 1024**3
    assert demand["required_inodes"] < 200000
    assert first["reservation_id"] == second["reservation_id"]


def test_incremental_high_water_uses_allocated_bytes_not_apparent_bytes(tmp_path, monkeypatch):
    capacity(monkeypatch)
    run = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    run.mkdir(parents=True)
    sparse = run / "sparse"
    with sparse.open("wb") as stream:
        stream.seek(4096)
        stream.write(b"x")
    value = binding()
    first = r02.observe(tmp_path, "docs", value, scope="run-a")
    with sparse.open("ab") as stream:
        stream.seek(64 * 1024 * 1024)
        stream.write(b"x")
    second = r02.observe(tmp_path, "docs", value, scope="run-a", event="stage_recheck")
    allocated_delta = max(0, second["current"]["allocated_bytes"] - first["current"]["allocated_bytes"])
    apparent_delta = max(0, second["current"]["apparent_bytes"] - first["current"]["apparent_bytes"])
    assert second["high_water"]["incremental_bytes"] == allocated_delta
    assert apparent_delta > allocated_delta


def test_terminal_record_can_be_replaced_by_a_fresh_next_run(tmp_path, monkeypatch):
    capacity(monkeypatch)
    first_root = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    first_root.mkdir(parents=True)
    (first_root / "first").write_bytes(b"a")
    first_binding = binding("run-a")
    r02.observe(tmp_path, "docs", first_binding, scope="run-a")
    terminal = r02.observe(tmp_path, "docs", first_binding, scope="run-a", stage="docs:finalization", event="terminal")
    assert terminal["event"] == "terminal"
    second_root = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-b"
    second_root.mkdir(parents=True)
    (second_root / "second").write_bytes(b"b")
    second_binding = {**binding("run-b"), "reservation_id": "9" * 32}
    current = r02.observe(tmp_path, "docs", second_binding, scope="run-b", event="admission")
    assert current["reservation_id"] == second_binding["reservation_id"]
    assert current["scope"] == second_binding["scope"]
    assert current["sequence"] == 1
    assert current["event"] == "admission"


def test_r03_binding_digest_change_is_fail_closed(tmp_path, monkeypatch):
    capacity(monkeypatch)
    run = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    run.mkdir(parents=True)
    value = binding()
    r02.observe(tmp_path, "docs", value, scope="run-a")
    changed = {**value, "r03_binding_digest": "0" * 64}
    with pytest.raises(p.PolicyError, match="P5_R02_BINDING_CHANGED"):
        r02.observe(tmp_path, "docs", changed, scope="run-a")


def test_uncertain_partial_publication_is_preserved_and_refused(tmp_path, monkeypatch):
    capacity(monkeypatch)
    run = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    run.mkdir(parents=True)
    (run / "first").write_bytes(b"a")
    value = binding()
    r02.observe(tmp_path, "docs", value, scope="run-a")
    partial = tmp_path / r02.DOMAIN / ".partial-fixture"
    partial.write_text("incomplete publication")
    with pytest.raises(p.PolicyError, match="P5_R02_PUBLICATION_UNCERTAIN"):
        r02.observe(tmp_path, "docs", value, scope="run-a")
    assert partial.read_text() == "incomplete publication"


def test_incomplete_unknown_or_changed_stage_uses_original_full_peak(tmp_path, monkeypatch):
    capacity(monkeypatch)
    value = binding()
    run = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    run.mkdir(parents=True)
    measurement = r02.observe(tmp_path, "docs", value, scope="run-a")
    full = r02.stage_demand("docs", "docs:finalization", value, measurement,
                            peak_bytes=8 * 1024**3, peak_inodes=200000)
    assert full["admission_mode"] == "full-peak-fallback"
    assert full["required_bytes"] == 8 * 1024**3
    assert "P5_R02_MEASUREMENT_INCOMPLETE" in full["reason_codes"]
    unknown = r02.stage_demand("docs", "docs:caller-assertion", value, measurement,
                               peak_bytes=8 * 1024**3, peak_inodes=200000)
    assert unknown["required_bytes"] == 8 * 1024**3
    assert "P5_R02_STAGE_UNKNOWN" in unknown["reason_codes"]
    changed = r02.stage_demand("browser", "browser:finalization", value, measurement,
                               peak_bytes=8 * 1024**3, peak_inodes=200000)
    assert "P5_R02_BINDING_CHANGED" in changed["reason_codes"]


def test_stage_assessment_keeps_original_peak_and_protected_floor(tmp_path, monkeypatch):
    capacity(monkeypatch)
    run = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    run.mkdir(parents=True)
    (run / "first").write_bytes(b"a")
    value = binding()
    r02.observe(tmp_path, "docs", value, scope="run-a")
    (run / "second").write_bytes(b"b")
    measurement = r02.observe(tmp_path, "docs", value, scope="run-a",
                              stage="docs:finalization", event="stage_recheck")
    observed = {}
    monkeypatch.setattr(reservation, "observations", lambda *args: ("linux", [{
        "filesystem_identity": "1" * 64, "free_bytes": 300 * 1024**3,
        "free_inodes": 3_000_000, "total_inodes": 4_000_000,
    }], []))
    monkeypatch.setattr(reservation, "now_utc", lambda: "2026-12-25T00:00:00Z")
    monkeypatch.setattr(reservation, "standard_admission", lambda rows, **kwargs: observed.update(kwargs) or {"allocatable_bytes": 1, "allocatable_inodes": 1})
    active = {**value, "state": "active", "filesystems": ["1" * 64]}
    result = reservation.assess(tmp_path, "docs", [tmp_path / "out"], active=active,
                               recheck=True, stage="docs:finalization", measurement=measurement)
    assert result["peak_bytes"] == 8 * 1024**3
    assert result["required_bytes"] < result["peak_bytes"]
    assert observed["protected_free_bytes"] == 8 * 1024**3
    assert observed["required_bytes"] == result["required_bytes"]


def _complete_stage_measurement(tmp_path, monkeypatch):
    capacity(monkeypatch)
    run = tmp_path / ".pocketlab-dev/validation/docs-scratch/runs/run-a"
    run.mkdir(parents=True)
    (run / "first").write_bytes(b"a")
    value = binding()
    r02.observe(tmp_path, "docs", value, scope="run-a")
    (run / "second").write_bytes(b"b")
    measurement = r02.observe(tmp_path, "docs", value, scope="run-a",
                              stage="docs:finalization", event="stage_recheck")
    return value, measurement


def _demand(value, measurement):
    return r02.stage_demand("docs", "docs:finalization", value, measurement,
                            peak_bytes=8 * 1024**3, peak_inodes=200000)


def test_stale_telemetry_falls_back_to_full_peak(tmp_path, monkeypatch):
    value, measurement = _complete_stage_measurement(tmp_path, monkeypatch)
    stale = p.decode(p.canonical(measurement))
    stale["updated_at"] = "2020-01-01T00:00:00Z"
    stale["baseline"]["at"] = stale["updated_at"]
    stale["current"]["at"] = stale["updated_at"]
    decision = _demand(value, stale)
    assert decision["admission_mode"] == "full-peak-fallback"
    assert decision["required_bytes"] == 8 * 1024**3
    assert "P5_R02_MEASUREMENT_STALE" in decision["reason_codes"]


def test_overlap_or_mismatched_telemetry_cannot_use_stage_envelope(tmp_path, monkeypatch):
    value, measurement = _complete_stage_measurement(tmp_path, monkeypatch)
    overlap = p.decode(p.canonical(measurement))
    overlap["samples"][0]["reasons"] = ["P5_R02_OVERLAP_OR_HARDLINK"]
    overlap_decision = _demand(value, overlap)
    assert overlap_decision["admission_mode"] == "full-peak-fallback"
    assert "P5_R02_OVERLAP_OR_HARDLINK" in overlap_decision["reason_codes"]

    mismatch = p.decode(p.canonical(measurement))
    mismatch["r03_binding_digest"] = "0" * 64
    mismatch_decision = _demand(value, mismatch)
    assert mismatch_decision["admission_mode"] == "full-peak-fallback"
    assert "P5_R02_BINDING_CHANGED" in mismatch_decision["reason_codes"]

    wrong_stage = p.decode(p.canonical(measurement))
    wrong_stage["stage"] = "docs:other"
    wrong_stage_decision = _demand(value, wrong_stage)
    assert wrong_stage_decision["admission_mode"] == "full-peak-fallback"
    assert "P5_R02_STAGE_MISMATCH" in wrong_stage_decision["reason_codes"]


def test_non_replayable_runtime_stage_and_physical_capacity_are_conservative(monkeypatch):
    value = binding("run-a", "coordinated-runtime")
    fallback = r02.stage_demand("coordinated-runtime", "coordinated-runtime:finalization", value, None,
                                peak_bytes=16 * 1024**3, peak_inodes=400000)
    assert fallback["required_bytes"] == 16 * 1024**3
    assert "P5_R02_STAGE_NOT_REPLAYABLE" in fallback["reason_codes"]
    raw = {"platform": "wsl2", "guest": {"free_bytes": 1},
           "physical_host": {"free_bytes": 2}, "physical_host_status": "current",
           "physical_host_error": None}
    monkeypatch.setattr(r02.capacity, "workspace_observation", lambda root, at: raw)
    row = r02._capacity(Path("/"), "2026-12-25T00:00:00Z")
    assert row["guest"] == {"free_bytes": 1, "inode_total": None, "inode_free": None,
                             "observed_at": None, "measurement_status": None,
                             "confidence": None, "filesystem": None, "mode": None,
                             "volume_identity": None, "backing_identity": None}
    assert row["physical_host"]["free_bytes"] == 2
