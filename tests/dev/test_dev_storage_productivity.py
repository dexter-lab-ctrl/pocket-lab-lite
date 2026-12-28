"""Synthetic development-only regression lane. No managed producer execution."""
from contextlib import nullcontext
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_admission as admission
import dev_storage_reservation as slots
import storage_productivity as app
import storage_terminal as ui


@pytest.fixture
def readonly(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected authority acquisition or write")
    import dev_storage_maintenance as maintenance
    import dev_storage_r02_measurement as r02
    import dev_storage_r04_coordination as r04
    for module, names in ((slots, ("reserve", "publish", "complete")), (admission, ("require_if_selected",)),
                          (maintenance, ("run", "publish_latest")), (r02, ("observe",)), (r04, ("prepare",))):
        for name in names:
            monkeypatch.setattr(module, name, forbidden)


@pytest.mark.parametrize("free,inodes,host,status", [
    (2**44, 10**7, 2**44, "proceed"), (0, 10**7, 2**44, "blocked"),
    (2**44, 1, 2**44, "blocked"), (2**44, 10**7, 1, "blocked"),
    (2**44, 10**7, None, "unknown"),
])
def test_real_peak_formula(tmp_path, monkeypatch, readonly, free, inodes, host, status):
    import dev_storage_r04_coordination as r04
    import dev_storage_p5_recovery as recovery
    monkeypatch.setattr(r04, "status", lambda root: dict(status="ready", state="none", reason_codes=["CLEAR"]))
    monkeypatch.setattr(recovery, "inspect", lambda root: dict(status="none", next_action="none", reason_codes=["CLEAR"]))
    monkeypatch.setattr(slots, "fence_p3", lambda root: None)
    monkeypatch.setattr(slots, "gate", lambda root, *, shared: nullcontext((None, "workspace")) if shared else pytest.fail())
    row = dict(free_bytes=free, free_inodes=inodes, total_inodes=10**7, filesystem_identity="a"*64)
    monkeypatch.setattr(slots, "observations", lambda *a: ("wsl2", [row], [] if host is None else [{"free_bytes": host}]))
    result = app.preflight(tmp_path, "browser-tests")
    assert result["status"] == status and result["peak_bytes"] == slots.PEAKS["browser"][0]
    assert result["admission_mode"] == "full-peak"
    assert not result["reservation_created"] and not result["execution_authorization"]
    assert not list(tmp_path.iterdir())
    monkeypatch.setattr(slots, "current", lambda *a: {"state": "active", "peak_bytes": 100})
    assert app.preflight(tmp_path, "browser-tests")["status"] == "blocked"


def test_no_temporary_setup(tmp_path, monkeypatch):
    monkeypatch.setenv("POCKETLAB_DEV_TMPDIR", "absent")
    with pytest.raises(ValueError):
        admission.approved_temporary_path(tmp_path, prepare=False)
    assert not list(tmp_path.iterdir())


def test_doctor_missing_and_stale(tmp_path, monkeypatch, readonly):
    import dev_storage_maintenance as maintenance
    for name in ("capacity_rows", "coordination", "recovery", "syft", "peak", "scheduler_rows"):
        monkeypatch.setattr(app, name, lambda *a: None)
    def unavailable(*args):
        raise OSError("password=private")
    monkeypatch.setattr(maintenance, "dispatch", unavailable)
    monkeypatch.setattr(slots, "fence_p3", lambda root: None)
    result = app.doctor(tmp_path)
    assert result["status"] == "unknown" and "private" not in str(result)
    monkeypatch.setattr(maintenance, "dispatch", lambda *a: dict(status="ready_for_observation",
        producer_reservation={"state": "none"}, latest={"freshness": "stale", "accounting": {"coverage": "stale"}}))
    assert app.doctor(tmp_path)["status"] == "warning"
    def blocked(root):
        raise app.policy.PolicyError("P3_UNRESOLVED_OPERATION")
    monkeypatch.setattr(slots, "fence_p3", blocked)
    assert app.doctor(tmp_path)["next_command"] == app.PREFIX + "history"


@pytest.mark.parametrize("args", [["preflight", "--producer", "all"], ["doctor", "--repair"],
    ["doctor", "--storage-task=--json ; echo password=bad"], ["doctor", "--format", "rich", "--json"]])
def test_invalid_arguments(args, capsys):
    with pytest.raises(SystemExit):
        app.main(args)
    assert "password" not in capsys.readouterr().err


import storage_observations as cache
import storage_insights as insights


def sample(day=22, sequence=1, allocated=42):
    return dict(run_id=f"{sequence:032x}", source=dict(head="a"*40, tree="b"*40), workspace="c"*64,
                policy_digest="d"*64, config_digest="e"*64, observed_at=f"2026-12-{day}T01:00:00Z",
                trigger="scheduled", platform="wsl2", status="no_work", source_bytes=1024,
                guest_bytes=100, physical_bytes=200, managed_bytes=allocated, coverage="complete",
                protected=1, protected_lower_bound=20, unresolved=[], elapsed_ms=7, cpu_ms=2)


def test_calendar_gaps_comparability_and_units():
    end = app.policy.instant("2026-12-28T02:00:00Z")
    rows = [sample(21, 0), sample(), dict(sample(28, 2, 82), physical_bytes=100), sample(29, 3)]
    data = insights.window(rows, 7, end)
    assert data["count"] == 2 and len(data["missing_days"]) == 5
    assert data["deltas"]["managed_bytes"]["change_bytes"] == 40
    assert data["deltas"]["physical_bytes"]["change_bytes"] == -100
    assert data["measured_runs"] == 2 and data["cpu_ms"] == 4
    for key in ("policy_digest", "config_digest", "workspace", "source"):
        value = {"head": "f"*40, "tree": "d"*40} if key == "source" else "f"*64
        assert insights.window([sample(), dict(rows[2], **{key: value})], 7, end)["deltas"]["managed_bytes"] is None
    assert insights.window([], 7, end)["elapsed_ms"] is None


def test_retention_and_deduplication(monkeypatch):
    rows = cache.retain([sample(20, 1), sample(25, 2)], sample(25, 2))
    assert len(rows) == 2
    assert cache.retain(rows, sample(28, 2)) == [sample(28, 2)]
    rows = cache.retain([sample(22, i) for i in range(120)], sample(28, 150))
    assert len(rows) <= cache.MAX_ROWS
    monkeypatch.setattr(cache, "LIMIT", 2048)
    assert len(app.policy.canonical(cache.envelope(cache.retain(rows, sample(28, 151))))) < 2048


@pytest.mark.parametrize("change", [{"managed_bytes": -1}, {"trigger": "preview"}, {"password": "hidden"},
                                     {"unresolved": ["unknown"]}, {"coverage": "partial"}, {"cpu_ms": True}])
def test_history_rejects_invalid_shape(change):
    assert not cache.valid(dict(sample(), **change), sample()["workspace"])


def test_private_cache_roundtrip_corruption_and_links(tmp_path):
    from dev_storage_fs import absolute_dir
    from dev_storage_receipts import atomic_record
    row = sample()
    with absolute_dir(tmp_path) as fd:
        atomic_record(fd, cache.SLOT, cache.envelope([row]))
        assert cache.read(fd, row["workspace"]) == [row]
        path = tmp_path / cache.SLOT
        path.write_text('{"version":"bad"}')
        with pytest.raises(ValueError):
            cache.read(fd, row["workspace"])
        path.unlink()
        path.symlink_to(tmp_path / "elsewhere")
        with pytest.raises((ValueError, OSError)):
            cache.read(fd, row["workspace"])


def test_insights_no_writes_and_partial_receipts(tmp_path, monkeypatch, readonly):
    monkeypatch.setattr(insights, "samples", lambda root, issues: [])
    monkeypatch.setattr(insights, "now_utc", lambda: "2026-12-28T02:00:00Z")
    monkeypatch.setattr(insights.maintenance.Manager, "history", lambda *a, **kw: dict(records=[
        dict(operation_id="a"*64, outcome="interrupted", verification="unverified", recorded_at=sample()["observed_at"]),
        dict(operation_id="b"*64, outcome="recovery_required")], next_cursor="b"*64))
    report = insights.report(tmp_path, 7)
    assert report["status"] == "unknown" and report["operations"]["interrupted"] == 1
    assert {"P3_MORE_PAGES", "P3_UNDATED_EVIDENCE"} <= set(report["issues"])
    assert not list(tmp_path.iterdir())
