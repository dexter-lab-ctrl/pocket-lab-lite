"""Fixture-only Task emission, no live gate, pytest child, or CI execution."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_receipts as lanes
import assurance_run as runner
from assurance_pytest import Inventory
from assurance_source import ERRORS, digest


def test_catalog_and_actual_owners():
    tasks = {}
    for name in ("lite", "docs"):
        tasks.update(yaml.safe_load((ROOT / f"tasks/Taskfile.{name}.yml").read_text())["tasks"])
    for key in ("assurance backend diagnostics docs edge-review events full invariants isolated negative "
                "product-review registry remote-review resilience security-review").split():
        row, mode = lanes.route(key)
        command = tasks[row.task]["cmds"][0]
        assert ("--full" in command if key == "isolated" else "assurance_run.py " + key in command)
        if mode == "pytest":
            assert "pytest" in command
            with pytest.raises(ValueError):
                runner.pytest_command(ROOT, row, ["-m", "pytest", "foreign"])
    assert tasks["lite:dev:assurance:regression"]["cmds"][0].count("test_assurance_receipts.py") == 1
    assert len(set(runner.gate_steps(ROOT))) == len(runner.gate_steps(ROOT))
    assert "backend-full" in runner.gate_steps(ROOT) and "e2e-live" not in runner.gate_steps(ROOT)
    with pytest.raises(ValueError):
        lanes.route("physical")


def test_pytest_observes_all_phases_and_deselection():
    cases = Inventory()
    cases.cases = {"a": dict(setup="passed", call="passed", teardown="passed"),
                   "b": dict(setup="skipped"), "c": dict(call="passed"), "d": dict(call="failed")}
    assert cases.record("fake")["states"] == "PSBF"
    cases.pytest_deselected(["other"])
    assert cases.record("fake")["states"] == "BSBF"


@pytest.mark.parametrize("code", [0, 1, 2, -15])
def test_one_command_preserves_exit_when_custody_unavailable(monkeypatch, code, capsys):
    calls = []
    monkeypatch.setenv("POCKETLAB_LANE_RECEIPTS", "1")
    monkeypatch.setattr(runner, "facts", lambda *a: (_ for _ in ()).throw(OSError()))
    monkeypatch.setattr(runner.subprocess, "run",
                        lambda argv, **kw: calls.append(argv) or SimpleNamespace(returncode=code))
    assert runner.main("registry", []) == (code if code >= 0 else 143)
    assert calls == [[sys.executable, "scripts/dev/lite/security_assurance.py", "check"]]
    assert capsys.readouterr().out == ""


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="P3 descriptor custody")
def test_owned_run_is_no_replace_and_foreign_copy_rejected(tmp_path):
    import shutil
    commit = "a"*40
    start = lanes.begin(tmp_path, dict(checkout=commit))
    key = start["run"]
    with lanes.opened(tmp_path, commit, key) as (fd, _):
        with pytest.raises(ERRORS):
            lanes.store(fd, "start", {})
    with pytest.raises(ERRORS):
        lanes.original(tmp_path, commit, key, lanes.utc(), digest("synthetic"))
    copy = tmp_path / "copy"
    copy.mkdir(mode=0o700)
    shutil.copytree(tmp_path / ".pocketlab-dev", copy / ".pocketlab-dev")
    with pytest.raises(ValueError):
        with lanes.opened(copy, commit, key):
            pytest.fail("copy accepted")
    run = tmp_path / lanes.DOMAIN / "lane-receipts" / commit / key
    os.rename(run, run.with_name("moved"))
    run.symlink_to(run.with_name("moved"), target_is_directory=True)
    with pytest.raises(ERRORS):
        with lanes.opened(tmp_path, commit, key):
            pytest.fail("symlink accepted")


def test_three_jobs_preserve_scope_and_record_separate_artifacts():
    workflow = yaml.safe_load((ROOT / ".github/workflows/lite-quality.yml").read_text())
    assert workflow["permissions"] == {"contents": "read"}
    assert len(workflow["jobs"]) == 3
    for job, spec in workflow["jobs"].items():
        steps = spec["steps"]
        assert ("ref" in steps[0]["with"]) == (job == "isolated-devpc-qualification")
        assert steps[1]["name"] == "Observe actual quality checkout"
        assert steps[-2]["id"] == "lane_upload" and steps[-2]["with"]["retention-days"] == 14
        assert steps[-1]["name"].startswith("Record lane artifact ")


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="P3 descriptor custody")
def test_checkout_bound_preserves_prior_attempts(tmp_path, monkeypatch):
    monkeypatch.setattr(lanes, "MAX_CHECKOUTS", 1)
    first = lanes.begin(tmp_path, dict(checkout="a"*40))
    with pytest.raises(ValueError):
        lanes.begin(tmp_path, dict(checkout="b"*40))
    with lanes.opened(tmp_path, first["checkout"], first["run"]) as (_, observed):
        assert first == observed
