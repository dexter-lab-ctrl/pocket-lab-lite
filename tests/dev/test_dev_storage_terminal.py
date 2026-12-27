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
