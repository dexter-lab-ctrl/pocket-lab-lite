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
