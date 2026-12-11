"""P4 protected child and retained report observations — authored, not executed."""
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import dev_storage_browser as browser
import dev_storage_policy as p
import dev_storage_child_session as children
import dev_storage_retained_reports as retained
from dev_storage_fs import absolute_dir
from dev_storage_receipts import record


def test_real_managed_child_binds_terminal_and_rejects_tamper(tmp_path, monkeypatch):
    monkeypatch.setattr(browser, "_git_identity", lambda root: {"head_sha": "a" * 40})
    monkeypatch.setattr(browser, "reject_tracked", lambda path: None)
    with browser.managed_run(tmp_path) as (owned, result):
        assert children.run_child(owned, result, [sys.executable, "-c", "pass"], cwd=tmp_path, env={}) == 0
    with absolute_dir(owned) as fd:
        terminal = record(fd, "terminal.json", "p4-browser-run")
        assert children.verified_terminal(fd, owned.name, terminal["child_terminal_digest"])["remaining"] == 0
        with pytest.raises(p.PolicyError, match="P4_CHILD_SESSION_NOT_QUIESCENT"):
            children.verified_terminal(fd, owned.name, "0" * 64)


def test_retained_report_observation_never_emits_raw_names_or_contents(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "secret-token-value.png").write_bytes(b"private payload")
    (reports / "trace.zip").write_bytes(b"private trace")
    with absolute_dir(tmp_path) as fd:
        rows = retained.observe(fd)
        assert {row["classification"] for row in rows} == {"screenshot", "potential_trace"}
        assert all(row["sensitivity"] == "protected" for row in rows)
        assert "secret-token-value" not in str(rows)
        assert "private payload" not in str(rows)
        os.link(reports / "trace.zip", reports / "second.zip")
        with pytest.raises(p.PolicyError, match="P4_RETAINED_REPORT_MEMBER_UNCERTAIN"):
            retained.observe(fd)


def test_detached_descendant_must_exit_before_browser_terminal(tmp_path, monkeypatch):
    monkeypatch.setattr(browser, "_git_identity", lambda root: {"head_sha": "a" * 40})
    monkeypatch.setattr(browser, "reject_tracked", lambda path: None)
    marker = tmp_path / "descendant-exited"
    detached = "import pathlib,sys,time; time.sleep(0.2); pathlib.Path(sys.argv[1]).write_text('done')"
    launch = "import subprocess,sys; subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2]],start_new_session=True)"
    with browser.managed_run(tmp_path) as (owned, result):
        assert children.run_child(owned, result,
            [sys.executable, "-c", launch, detached, str(marker)], cwd=tmp_path, env={}) == 0
        assert marker.read_text() == "done"
        with absolute_dir(owned) as fd:
            terminal = children.verified_terminal(fd, owned.name, result["child_terminal_digest"])
            assert terminal["state"] == "contained_quiescent"
            assert terminal["schema_version"] == children.VERSION


def test_legacy_session_receipt_does_not_prove_containment(tmp_path, monkeypatch):
    from dev_storage_receipts import atomic_record
    owned = tmp_path / ("a" * 32)
    owned.mkdir(mode=0o700)
    start = {"schema_version": children.LEGACY_VERSION, "record_type": "start",
             "run_id": owned.name, "pid": 1, "start_ticks": 0, "boot": "a" * 64,
             "at": "2026-12-06T00:00:00Z"}
    terminal = {"schema_version": children.LEGACY_VERSION, "record_type": "terminal",
                "run_id": owned.name, "start_digest": p.digest(start),
                "at": start["at"], "exit_code": 0, "state": "session_quiescent",
                "remaining": 0, "reference_complete": False}
    with absolute_dir(owned) as fd:
        atomic_record(fd, children.START, start, schema="p4-child-session")
        atomic_record(fd, children.END, terminal, schema="p4-child-session")
        with pytest.raises(p.PolicyError, match="P4_CHILD_SESSION_NOT_QUIESCENT"):
            children.verified_terminal(fd, owned.name, p.digest(terminal))

def test_stage2a_projection_rejects_changed_terminal_pair(tmp_path, monkeypatch):
    import dev_storage_report_authority as reports
    run = "a" * 32
    path = tmp_path / reports.projection_path("browser-tests", run)
    path.parent.mkdir(parents=True)
    values = iter([("2026-12-11T00:00:00Z", "b" * 64),
                   ("2026-12-11T00:00:00Z", "c" * 64)])
    monkeypatch.setattr(reports, "_source_record", lambda *args: next(values))
    monkeypatch.setattr(reports, "record", lambda *args, **kwargs: {"stable": True})
    with absolute_dir(tmp_path) as repo:
        with pytest.raises(p.PolicyError, match="P4_REPORT_SOURCE_CHANGED"):
            reports.projection(repo, "browser-tests", run)


def test_stage2a_validation_source_identity_rejects_dirty_source(tmp_path, monkeypatch):
    import validation_evidence as validation
    import dev_storage_qualification_preflight as preflight
    def git(root, *args):
        if args[0] == "status":
            return " M tracked.py"
        return "a" * 40
    monkeypatch.setattr(preflight, "git", git)
    assert validation.p4_source_identity(tmp_path) is None
