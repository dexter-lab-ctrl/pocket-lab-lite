"""Storage presentation regressions. UNVALIDATED / NOT RUN in the authoring session."""
import argparse
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import storage_terminal as ui
import storage_views as views


@pytest.mark.parametrize("state,tone", [
    ("healthy", "ok"), ("incomplete", "warn"), ("stale", "warn"), ("unknown", "secondary"),
    ("protected", "warn"), ("deferred", "warn"), ("blocked", "danger"), ("paused", "warn"),
    ("busy", "warn"), ("failed", "danger"), ("interrupted", "danger"),
    ("recovery_required", "danger"), ("retained_incomplete", "warn"),
])
def test_disposition(state, tone, capsys):
    ui.View().show("Review", {"status": state})
    assert state in capsys.readouterr().out
    assert ui.role(state) == tone


@pytest.mark.parametrize("width", [24, 80, 140])
def test_unknown_is_not_zero(width, capsys):
    view = ui.View()
    view.width = width
    view.unicode = False
    view.show("Preview", {"accounting": {"coverage": "partial", "complete": False},
        "freshness": "current", "managed_allocated_bytes": 999, "managed_observed_bytes": 1024,
        "capacity": {"guest": {"free_bytes": 4096}, "physical_host": {"free_bytes": None},
                     "destination": {"free_bytes": 2048}}, "status": "deferred",
        "reason_codes": ["P5_ACCOUNTING_COVERAGE_INCOMPLETE"]})
    output = capsys.readouterr().out
    assert output.isascii() and "999 B" not in output and "Unknown" in output
    assert "1.00 KiB" in output and "4.00 KiB" in output and "2.00 KiB" in output
    assert "P5_ACCOUNTING_COVERAGE_INCOMPLETE" in output.replace("\n", "")


def test_display_boundary(capsys):
    ui.View().show("Review", {"state": "blocked", "reason_codes": [
        "\033]52;c;test\a", "[bold]not markup[/bold]", "password=neverprint", "\u202ereverse"],
        "private_key": "neverprint"})
    output = capsys.readouterr().out
    assert "neverprint" not in output and "\033" not in output and "\u202e" not in output
    assert "[bold]" in output and "[redacted]" in output


@pytest.mark.parametrize("args", ["--format text --json", "--mode automatic", "--intent yes",
                                  "--trigger scheduled", "--format rich ; exit", "--approval x"])
def test_fixed_command(args):
    with pytest.raises(SystemExit):
        ui.task_options(args)


def test_no_color_and_no_rich(monkeypatch):
    monkeypatch.setattr(ui, "terminal", lambda: True)
    monkeypatch.setenv("NO_COLOR", "")
    assert ui.View("rich").rich is None
    monkeypatch.delenv("NO_COLOR")
    monkeypatch.setitem(sys.modules, "rich.console", None)
    assert ui.View("rich").rich is None


def test_machine_never_starts_view(monkeypatch):
    monkeypatch.setattr(ui, "View", lambda *a, **k: pytest.fail("started a renderer"))
    assert ui.select(argparse.Namespace(format="json", interactive=True)) is None
    assert ui.select(argparse.Namespace(trigger="scheduled", format="rich")) is None
    assert ui.select(argparse.Namespace(format=None)) is None


@pytest.mark.parametrize("state,code", [("deferred", 0), ("blocked", 2), ("recovery_required", 3)])
@pytest.mark.parametrize("args", [["status"], ["preview", "--json"], ["--storage-task=--format json", "status"],
                                  ["run", "--trigger", "scheduled"], ["run", "--format", "json"]])
def test_maintenance_bytes_and_exit(monkeypatch, args, state, code, capsys):
    import dev_storage_maintenance as maintenance
    payload = {"status": state, "execution_authorization": False, "reason_codes": ["P5_PAUSED"]}
    calls = []
    monkeypatch.setattr(maintenance, "dispatch", lambda root, parsed: calls.append(parsed) or payload)
    assert maintenance.main(args) == code
    captured = capsys.readouterr()
    assert len(calls) == 1 and calls[0].view is None
    assert captured.out == maintenance.p.canonical(payload).decode() + "\n"
    assert captured.err == ""


def test_cached_data_cannot_be_current(capsys):
    ui.View().show("Status", {"latest": {"freshness": "current", "managed_allocated_bytes": 888,
        "accounting": {"complete": True, "coverage": "complete"}}, "status": "ready_for_observation"})
    text = capsys.readouterr().out
    assert "888 B" not in text and "Cached snapshot" in text and "Not loaded" in text


def test_current_zero_and_proof_counters(capsys):
    ui.View().show("Observe", {"freshness": "current", "managed_allocated_bytes": 0,
        "accounting": {"complete": True, "coverage": "complete", "proof_members_checked": 37,
                       "rows_retired": 17}, "status": "no_work"})
    text = capsys.readouterr().out
    assert "0 B" in text and "37" in text and "17" in text


def test_telemetry_claim_and_retained_allowance(capsys):
    view = ui.View()
    view.show("R02", {"reservation_id": "new-id", "sequence": 6,
        "coverage": {"status": "incomplete", "sample_count": 3},
        "stage_demand": {"admission_mode": "full-peak-fallback", "required_bytes": 8192}})
    view.show("R03", {"status": "retained_incomplete", "receipt_id": "receipt-id", "released_bytes": 512})
    view.show("R04", {"status": "blocked", "transaction_id": "exact-claim", "state": "conflict"})
    text = capsys.readouterr().out
    for word in ("full-peak-fallback", "Sample count", "new-id", "exact-claim",
                 "receipt-id", "Released allowance", "Not established", "retained_incomplete"):
        assert word in text


def test_review_filter_exact_id_and_quit(monkeypatch, capsys):
    view = ui.View()
    view.interactive = True
    prompts = iter(["?", "f", "browser", "1", "j", "q"])
    monkeypatch.setattr(views, "answer", lambda _: next(prompts))
    called = []
    row = {"producer_id": "browser", "artifact_id": "a"*64, "plan_id": "b"*64,
           "disposition": "protected"}
    views.review(view, {"candidates": [{"producer_id": "docs"}, row]},
                 explain=lambda identity: called.append(identity) or {"artifact": row})
    out = capsys.readouterr().out
    assert called == ["a"*64] and '"plan_id"' in out and "protected" in out
    assert "Choose an available row" in out


def test_cursor_used_once(monkeypatch):
    view = ui.View()
    view.interactive = True
    answers = iter(["n", "b"])
    monkeypatch.setattr(views, "answer", lambda _: next(answers))
    calls = []
    views.review(view, {"records": [], "next_cursor": "exact"},
                 more=lambda cursor: calls.append(cursor) or {"records": []})
    assert calls == ["exact"]


def test_render_failure_does_not_repeat(monkeypatch, capsys):
    import dev_storage_maintenance as m
    calls = []
    monkeypatch.setattr(m, "dispatch", lambda root, args: calls.append(args) or {"status": "blocked"})
    monkeypatch.setattr(views, "render", lambda *a, **kw: 1/0)
    assert m.main(["run", "--format", "text"]) == 2
    assert len(calls) == 1 and "unavailable" in capsys.readouterr().err


def test_console_noninteractive_and_observe_confirmation(monkeypatch, capsys):
    import storage_console as menu
    import dev_storage_manager as manager
    monkeypatch.setattr(ui, "terminal", lambda: False)
    monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("unexpected prompt"))
    calls = []
    monkeypatch.setattr(manager, "main", lambda words: calls.append(words) or 0)
    assert menu.main([]) == 0
    assert "Run Observe" in capsys.readouterr().out and not calls
    monkeypatch.setattr(menu, "answer", lambda _: "")
    menu.route(3, "text", ui.View())
    assert not calls
    monkeypatch.setattr(menu, "answer", lambda _: "observe")
    menu.route(3, "text", ui.View())
    assert calls == [["maintenance", "run", "--mode", "observe", "--format", "text"]]


def test_progress_bound_and_failure(monkeypatch, capsys):
    view = ui.View()
    for _ in range(200):
        view.event("Inspect scopes")
    out = capsys.readouterr().out
    assert out.count("Inspect scopes") == 32 and "completed" not in out
    view = ui.View()
    monkeypatch.setattr(view, "line", lambda *args: 1/0)
    view.event("one")
    view.settled({"reservation_id": "exact"})
    assert view.context["settlement"] == "completed"


@pytest.mark.parametrize("setting,value", [("CI", "true"), ("TERM", "dumb"), ("INVOCATION_ID", "timer")])
def test_quiet_context(setting, value, monkeypatch):
    monkeypatch.setenv(setting, value)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert not ui.terminal()
    assert not ui.View("rich", interactive=True).interactive


@pytest.mark.parametrize("ci_key", ["CI", "GITHUB_ACTIONS"])
def test_ci_service_invocation_keeps_explicit_text_fallback(monkeypatch, ci_key):
    monkeypatch.setenv("INVOCATION_ID", "runner-invocation")
    monkeypatch.setenv(ci_key, "true")
    selected = ui.select(argparse.Namespace(format="text", interactive=False))
    assert selected is not None and not selected.interactive


def test_redirected_task_defaults(monkeypatch):
    monkeypatch.setattr(ui, "terminal", lambda: False)
    assert ui.task_args(["--storage-task=", "run", "--mode", "observe"], legacy="text") == (
        ["run", "--mode", "observe", "--format=text"], "legacy")
    assert ui.task_args(["--storage-task=", "status"]) == (["status"], "legacy")
    assert ui.task_args(["--storage-task=--format json", "run", "--mode", "observe"], legacy="text") == (
        ["run", "--mode", "observe", "--format=json"], True)
    assert ui.task_options("--manifest 'one two' --measure", selection="inventory")[2] == [
        "--manifest=one two", "--measure"]


def test_maintenance_error_and_no_renderer(monkeypatch, capsys):
    import dev_storage_maintenance as m
    def blocked(root, args):
        raise m.p.PolicyError("P3_LOCK_BUSY")
    monkeypatch.setattr(m, "dispatch", blocked)
    monkeypatch.setattr(ui, "View", lambda *a, **kw: pytest.fail("machine renderer"))
    assert m.main(["run", "--format", "json"]) == 0
    text = capsys.readouterr().out
    assert text == m.p.canonical({"status": "deferred", "reason_codes": ["P3_LOCK_BUSY"],
                                 "execution_authorization": False}).decode() + "\n"


def test_stage_cancel_inside_finalizer(monkeypatch):
    view = ui.View()
    def interrupt(*args):
        raise KeyboardInterrupt
    monkeypatch.setattr(view, "line", interrupt)
    view.receipt("Terminal recorded", "failed")
    assert view.context["display_interrupted"]


def test_managed_source_machine_and_human_dispatch(monkeypatch, capsys):
    import dev_storage_package_producer as source
    calls = []
    result = {"outcome": "protected_incomplete", "run_id": "fixture",
              "execution_authorization": False}
    def fixture(root, *, intent, view):
        calls.append(intent)
        if view:
            view.reservation({"reservation_created": True, "reservation_id": "fixture"})
            view.event("Verify archive")
        return result
    monkeypatch.setattr(source, "create", fixture)
    assert source.main(["--intent", source.INTENT, "--format", "json"]) == 2
    assert capsys.readouterr().out == source.p.canonical(result).decode() + "\n"
    assert source.main(["--storage-task=--format text", "--intent", source.INTENT]) == 2
    output = capsys.readouterr().out
    assert "Verify archive" in output and "protected_incomplete" in output
    assert "settlement returned" not in output and len(calls) == 2


def test_history_default_and_explicit_machine(monkeypatch, capsys):
    import dev_storage_manager as manager
    result = {"records": [], "next_cursor": None, "execution_authorization": False}
    monkeypatch.setattr(manager.Manager, "history", lambda *args, **kwargs: result)
    for suffix in ([], ["--format", "json"], ["--json"]):
        assert manager.main(["history", *suffix]) == 0
        assert capsys.readouterr().out == json.dumps(result, indent=2, sort_keys=True) + "\n"


def test_r02_detail_does_not_expand_status_contract(monkeypatch):
    import dev_storage_r02_measurement as measurement
    monkeypatch.setattr(measurement, "_read_latest", lambda _: {
        "high_water": {"allocated_bytes": 2048}, "run_id": "run", "samples": [{"sensitive": True}]})
    assert "high_water" not in measurement.status(None)
    detail = measurement.status(None, display_details=True)
    assert detail["high_water"]["allocated_bytes"] == 2048 and "samples" not in detail


@pytest.mark.parametrize("trigger,expected", [("0", "Never triggered"), ("", "Unknown"),
                                               ("2026-01-02", "2026-01-02")])
def test_scheduler_details(trigger, expected, monkeypatch, capsys):
    import storage_console as menu
    import dev_storage_schedule as schedule
    def fake(*args):
        assert args[0] == "show"
        if args[1].endswith(".service"):
            return 0, "LoadState=loaded\nActiveState=inactive\nResult=success"
        return 0, "LoadState=loaded\nLastTriggerUSec=" + trigger
    monkeypatch.setattr(schedule, "systemctl", fake)
    view = ui.View()
    view.context["workspace"] = "a"*64
    menu.schedule_details(view, Path("/fixture"))
    view.show("Schedule", {"scheduler_available": True, "status": "observed"})
    out = capsys.readouterr().out
    assert expected in out and "success" not in out


def test_history_back_cancel(monkeypatch):
    view = ui.View()
    view.interactive = True
    def cancel(_):
        raise KeyboardInterrupt
    monkeypatch.setattr(views, "answer", cancel)
    view.show("History", {"records": [{"operation_id": "op", "outcome": "failed"}]})
    assert not view.interactive


def test_report_is_bounded_and_unverified(capsys):
    import io
    import storage_report as report
    raw = {"result": {"status": "PREPARED_FOR_STAGE2C_NOT_EXECUTED",
                      "counts": {"standard_completed": 2, "enhanced_excluded": 6}},
           "cases": [{"case_id": str(i), "private_key": "neverprint"} for i in range(34)],
           "historical_reservation_id": "prior", "r03_disposition": "retained_incomplete",
           "gates": {"no_false_low": "unavailable"}, "secret": "neverprint"}
    row = report.read(io.BytesIO(json.dumps(raw).encode()))
    assert len(row["cases"]) == 8 and row["reported_rows"] == 34
    assert "neverprint" not in json.dumps(row)
    ui.View().show("Report", row)
    text = capsys.readouterr().out
    assert "prior" in text and "Standard completed" in text and "unavailable" in text
    assert "passed" not in text
    for data in (b"[]" , b'{"a":1,"a":2}', b" "*(report.MAX_REPORT+1)):
        with pytest.raises(ValueError):
            report.read(io.BytesIO(data))


@pytest.mark.parametrize("background", ["0;15", "15;0"])
def test_rich_literal_text_and_default_background(monkeypatch, capsys, background):
    pytest.importorskip("rich")
    monkeypatch.setenv("COLORFGBG", background)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr(ui, "terminal", lambda: True)
    view = ui.View("rich")
    assert view.rich is not None
    view.line(ui.safe("[red]literal[/red]\033[2J"))
    text = capsys.readouterr().out
    assert "[red]literal[/red]" in text and "\033[2J" not in text
    assert all(" on " not in style for style in ui.PALETTE.values())


def test_task_console_smoke_no_storage_dispatch():
    import os
    import shutil
    import subprocess
    import storage_console as menu
    task = shutil.which("task")
    if not task:
        pytest.skip("Go Task missing")
    process = subprocess.run([task, "lite:dev:storage", "PYTHON=" + sys.executable, "--", "--json"],
        cwd=ROOT, env={**os.environ, "CI": "true"}, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=30, check=True)
    payload = json.loads(process.stdout)
    assert payload["execution_authorization"] is False
    assert payload["commands"] == [
        "Storage overview (cached)", "Maintenance preview",
        "Run Observe (writes observation evidence only)", "Artifact inventory",
        "Producer measurements", "Recovery status", "Workspace coordination",
        "Scheduler status", "Operation history", "Help and task reference (search)",
        "Seven-day insights", "Storage Doctor", "Producer preflight (advisory)",
        "Storage Watch alerts", "Notification status",
    ] == list(menu.MENU)
    assert "\033" not in process.stdout


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX PTY simulation")
def test_console_pty_plain_quit_restores_terminal():
    import os
    import pty
    import subprocess
    import termios
    master, slave = pty.openpty()
    before = termios.tcgetattr(slave)
    env = {**os.environ, "TERM": "xterm", "NO_COLOR": "1"}
    for key in ("CI", "GITHUB_ACTIONS", "INVOCATION_ID", "POCKETLAB_P4_QUALIFICATION_TMPDIR"):
        env.pop(key, None)
    try:
        with subprocess.Popen([sys.executable, "-c",
                "import storage_console as c; raise SystemExit(c.main(['--format','text']))"],
                cwd=ROOT / "scripts/dev/lite", env=env, stdin=slave, stdout=slave, stderr=slave) as child:
            try:
                os.write(master, b"q\n")
                assert child.wait(timeout=10) == 0
                assert termios.tcgetattr(slave) == before
            finally:
                if child.poll() is None:
                    child.kill()
    finally:
        os.close(master)
        os.close(slave)
