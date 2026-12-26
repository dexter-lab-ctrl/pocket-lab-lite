"""No actual systemd; fake command transport and invocation-owned units."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_schedule as scheduler
import dev_storage_policy as p


def test_render_is_fixed_oneshot_and_observe(tmp_path):
    stem, units = scheduler.render(tmp_path / "with space", "a" * 64)
    service = units[stem + ".service"].decode()
    timer = units[stem + ".timer"].decode()
    assert "Type=oneshot" in service and "maintenance run --mode observe --trigger scheduled" in service
    assert "OnCalendar=daily" in timer and "Persistent=true" in timer
    assert "OnUnitActiveSec=24h" in timer
    assert f"WorkingDirectory={tmp_path / 'with space'}\n" in service
    assert 'WorkingDirectory="' not in service
    assert "--mode automatic" not in service
    for path in ("/tmp/%n", "/tmp/$VAR", "/tmp/a\nExecStart=bad"):
        with pytest.raises(p.PolicyError):
            scheduler.unit_arg(path)


def test_unavailable_status_is_nonmutating(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = scheduler.schedule(tmp_path, "a" * 64, "status", enabled=False,
        persist_enabled=lambda _: pytest.fail("status mutated configuration"),
        command=lambda *args: (255, ""))
    assert not result["scheduler_available"]
    assert list(tmp_path.iterdir()) == []


def test_explicit_enable_idempotent_and_disable_timer_only(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    repo = tmp_path / "repo"
    python = repo / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text("fixture")
    python.chmod(0o700)
    manager = repo / "scripts/dev/lite/dev_storage_manager.py"
    manager.parent.mkdir(parents=True)
    manager.write_text("fixture")
    calls, configs = [], []

    def fake(*args):
        calls.append(args)
        return 0, "enabled"

    for _ in range(2):
        result = scheduler.schedule(repo, "a" * 64, "enable", enabled=False,
                                    persist_enabled=configs.append, command=fake)
        assert result["status"] == "enabled"
    result = scheduler.schedule(repo, "a" * 64, "disable", enabled=True,
                                persist_enabled=configs.append, command=fake)
    assert result["status"] == "disabled" and configs == [True, True, False]
    disabled = [call for call in calls if call[0] == "disable"]
    assert len(disabled) == 1 and disabled[0][-1].endswith(".timer")
    assert not any(call[0] == "stop" for call in calls)


def test_failed_enable_rolls_back_local_schedule_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    repo = tmp_path / "repo"
    python = repo / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text("fixture")
    python.chmod(0o700)
    manager = repo / "scripts/dev/lite/dev_storage_manager.py"
    manager.parent.mkdir(parents=True)
    manager.write_text("fixture")
    changes = []
    def fake(*args):
        return (1, "") if args[0] == "enable" else (0, "")
    with pytest.raises(p.PolicyError, match="P5_SCHEDULER_ENABLE_FAILED"):
        scheduler.schedule(repo, "a" * 64, "enable", enabled=False,
                           persist_enabled=changes.append, command=fake)
    assert changes == [True, False]
