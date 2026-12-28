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
