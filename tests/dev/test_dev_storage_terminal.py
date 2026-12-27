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
