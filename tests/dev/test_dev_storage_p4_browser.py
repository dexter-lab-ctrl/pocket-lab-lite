"""Managed browser producer records and protected P2 observations; no browser launch."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_browser as browser
import dev_storage_adapters as adapters
import dev_storage_policy as p


def test_managed_browser_runs_are_distinct_and_protected(tmp_path, monkeypatch):
    monkeypatch.setattr(browser, "_git_identity", lambda root: {"head_sha": "a" * 40})
    monkeypatch.setattr(adapters, "mounts", lambda: [(Path("/"), "ext4")])
    with browser.managed_run(tmp_path) as (first, result):
        result["exit_code"] = 0
    with browser.managed_run(tmp_path) as (second, result):
        result["exit_code"] = 1
    assert first != second
    for root, state in ((first, "completed"), (second, "failed")):
        relative = (root / "owner.json").relative_to(tmp_path).as_posix()
        facts = adapters.observe_selected(tmp_path, [relative], browser.now_utc())
        assert len(facts["artifacts"]) == 4
        for item in facts["artifacts"]:
            assert item["producer_id"] == "browser-tests"
            assert item["lifecycle_state"] == state
            assert item["reference_complete"] is False
            assert item["ownership"] == "partial"
            assert item["signals"]["audit_hold"] is True
        decision = p.evaluate(p.load_json(p.CONTRACT / "policy.json"),
                              p.load_json(p.CONTRACT / "producer-registry.json"),
                              facts, browser.now_utc())
        assert decision["execution_authorization"] is False
        assert all(item["execution_authorization"] is False for item in decision["decisions"])
    assert (first / "terminal.json").is_file()
    assert (second / "terminal.json").is_file()
    assert (tmp_path / ".pocketlab-dev").stat().st_mode & 0o077 == 0


def test_interrupted_run_preserves_owner_and_terminal(tmp_path, monkeypatch):
    monkeypatch.setattr(browser, "_git_identity", lambda root: {"head_sha": "b" * 40})
    with pytest.raises(KeyboardInterrupt):
        with browser.managed_run(tmp_path) as (owned, result):
            raise KeyboardInterrupt
    receipt = p.load_json(owned / "terminal.json")
    assert receipt["outcome"] == "interrupted"
    assert receipt["exit_code"] is None
    assert receipt["execution_authorization"] is False


def test_browser_uses_private_external_qualification_scratch(tmp_path, monkeypatch):
    root = tmp_path / "pocketlab-p4-qualification-browser"
    root.mkdir(mode=0o700)
    scratch = tmp_path / "browser-scratch"
    scratch.mkdir(mode=0o700)
    owned = root / ("a" * 32)
    owned.mkdir(mode=0o700)
    monkeypatch.setenv("POCKETLAB_DEV_TMPDIR", str(scratch))

    selected = browser.qualification_tmpdir(root, owned)

    assert selected == scratch / owned.name
    assert selected.is_dir()
    assert selected.stat().st_mode & 0o077 == 0


def test_browser_accepts_runner_qualification_scratch_name(tmp_path, monkeypatch):
    root = tmp_path / "pocketlab-p4-qualification-browser-runner"
    root.mkdir(mode=0o700)
    scratch = tmp_path / "short-scratch"
    scratch.mkdir(mode=0o700)
    owned = root / ("b" * 32)
    owned.mkdir(mode=0o700)
    monkeypatch.setenv("POCKETLAB_P4_QUALIFICATION_TMPDIR", str(scratch))

    selected = browser.qualification_tmpdir(root, owned)

    assert selected == scratch / owned.name
    assert selected.is_dir()
    assert selected.stat().st_mode & 0o077 == 0


def test_runner_scratch_takes_precedence_over_general_developer_tmpdir(tmp_path, monkeypatch):
    root = tmp_path / "pocketlab-p4-qualification-browser-priority"
    root.mkdir(mode=0o700)
    general = tmp_path / "general"
    runner = tmp_path / "runner"
    general.mkdir(mode=0o700)
    runner.mkdir(mode=0o700)
    owned = root / ("c" * 32)
    owned.mkdir(mode=0o700)
    monkeypatch.setenv("POCKETLAB_DEV_TMPDIR", str(general))
    monkeypatch.setenv("POCKETLAB_P4_QUALIFICATION_TMPDIR", str(runner))

    assert browser.qualification_tmpdir(root, owned) == runner / owned.name


def test_managed_browser_keeps_only_bounded_p4_reporters():
    source = (ROOT / "playwright.managed.config.ts").read_text(encoding="utf-8")
    reporters = source[source.index("reporter: ["):source.index("  ],", source.index("reporter: ["))]
    assert "['list']" in reporters
    assert "p4-playwright-report.ts" in reporters
    assert "['html'" not in reporters
    assert "['json'" not in reporters
    assert "['junit'" not in reporters
