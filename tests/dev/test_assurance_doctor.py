"""Disposable observations only, including when this file runs on a developer host."""
import json
from pathlib import Path
import sys

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance as cli
import assurance_catalog as routes
import assurance_doctor as app
import assurance_source as source
import storage_terminal as ui


def test_registry_and_closed_routes():
    rows, _ = routes.catalog()
    assert all(r["registered"] and (ROOT / r["owner"]).is_file() for r in rows)
    assert len(rows) == len({r["task"] for r in rows})
    assert set(app.counts(ROOT)) == {"profiles", "scenarios", "toolchain"}
    for bad in (routes.LANES * 2, (), (routes.lane("x", "lite:x && echo"),),
                (routes.lane("a", "lite:a", deps="b"),)):
        with pytest.raises(ValueError):
            routes.validate(bad)


def clean():
    return dict(candidate_commit="1"*40, candidate_tree="2"*40, base_commit="3"*40,
                base_tree="4"*40, checkout="MATCH", workspace_state="CLEAN", repository="local-root",
                untracked=False, shallow=False, ignored=True)


def observe(root, producer):
    return dict(producer=producer, status="UNKNOWN", boundaries=[], peak_bytes=None,
                peak_inodes=None, reasons=[], accounting="INCOMPLETE", reservation="unknown",
                physical="UNKNOWN", execution_authorization=False)


def test_lane_scope_and_schema(monkeypatch):
    monkeypatch.setenv("POCKETLAB_ENVIRONMENT", "development")
    for key in ("HARNESS_ENABLED", "HARNESS_DESTRUCTIVE", "QUALIFICATION_OWNER"):
        monkeypatch.delenv("POCKETLAB_" + key, raising=False)
    monkeypatch.setattr(app, "history", lambda *a: {"records": [], "state": "EMPTY"})
    def probe(root, name):
        return ("BLOCKED" if name == "node" else "DEFERRED" if name == "authority" else "VERIFIED"), None
    for lane, expected in (("backend", "OBSERVED"), ("docs", "BLOCKED"), ("physical", "PARTIAL"),
                           ("controller", "BLOCKED")):
        result = app.doctor(ROOT, lane, clean(), probe=probe, observe=observe)
        jsonschema.validate(result, json.loads((ROOT / "contracts/assurance/doctor.schema.json").read_text()))
        assert result["readiness"] == expected and result["execution_authorization"] is False
        assert len({c["id"] for c in result["checks"]}) == len(result["checks"])
    for changes in ({"checkout": "MISMATCH"}, {"workspace_state": "DIRTY"}):
        assert app.doctor(ROOT, "backend", {**clean(), **changes}, probe=probe,
                          observe=observe)["readiness"] == "BLOCKED"
    monkeypatch.setenv("POCKETLAB_ENVIRONMENT", "production")
    monkeypatch.setenv("POCKETLAB_API_TOKEN", "never-render")
    result = app.doctor(ROOT, "backend", clean(), probe=probe, observe=observe)
    assert result["readiness"] == "BLOCKED" and "never-render" not in str(result)


@pytest.mark.parametrize("fmt", ["rich", "text", "json"])
def test_redirect_and_render_once(fmt, capsys, monkeypatch):
    calls = []
    def read(*args):
        calls.append(args)
        return {"command": "status", "execution_authorization": False}
    monkeypatch.setattr(cli, "observe", read)
    monkeypatch.setattr(ui, "terminal", lambda: False)
    monkeypatch.setenv("COLUMNS", "22")
    monkeypatch.setenv("NO_COLOR", "1")
    assert cli.main(["console", "--options=--format " + fmt]) == 0
    output = capsys.readouterr().out
    assert "\x1b" not in output and len(calls) == 1
    if fmt == "json":
        assert json.loads(output)["execution_authorization"] is False
    else:
        monkeypatch.setattr(cli, "render", lambda *a: 1/0)
        assert cli.main(["status"]) == 2 and len(calls) == 2


@pytest.mark.parametrize("end", ["q", EOFError, KeyboardInterrupt])
def test_navigation_cancel(monkeypatch, end):
    import storage_console
    monkeypatch.setattr(ui, "terminal", lambda: True)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    answers = iter(["bad", "0", "1", end])
    def choose(*a):
        answer = next(answers)
        if answer != "q" and answer == end:
            raise end
        return answer
    monkeypatch.setattr(storage_console, "choose", choose)
    calls = []
    monkeypatch.setattr(cli, "display", lambda key, *a: calls.append(key))
    assert cli.main(["console", "--format=text"]) == 0
    assert calls == ["doctor"]


def test_invalid_args_hide_values(capsys):
    with pytest.raises(SystemExit):
        cli.main(["doctor", "--options=--lane never-render"])
    assert "never-render" not in capsys.readouterr().err


def test_version_timeout(monkeypatch):
    def timeout(root, argv, limit, seconds):
        assert argv == ["node", "--version"] and limit <= 512 and seconds == 1
        raise ValueError("LOCAL_TIMEOUT")
    monkeypatch.setattr(source, "_capture", timeout)
    assert source.version(ROOT, "node") is None
    assert source.version(ROOT, "adb") is None


@pytest.mark.parametrize("status", ["PASS", "PARTIAL", "FAIL", "UNRECOGNIZED"])
def test_bounded_private_history(tmp_path, status):
    assert app.history(tmp_path, None)["records"] == []
    assert not list(tmp_path.iterdir())
    key = "a"*24
    run = tmp_path / app.RUNS / key
    run.mkdir(mode=0o700, parents=True)
    manifest = run / app.MANIFEST
    manifest.write_text(json.dumps(dict(schema="pocketlab.coordinated-runtime-qualification/v2",
        run_id=key, candidate_sha="0"*40, production_execution=False, status=status, private="never-render")))
    manifest.chmod(0o600)
    result = app.history(tmp_path, "2"*40)
    assert "never-render" not in str(result)
    row = result["records"][0]
    assert row["freshness"] == "STALE" and row["observation"] == "UNVALIDATED"
    assert row["reported"] == ("UNKNOWN" if status == "UNRECOGNIZED" else status)
    manifest.write_bytes(b"{")
    assert app.history(tmp_path, None)["state"] == "PARTIAL"
    manifest.unlink()
    manifest.symlink_to(tmp_path / "other")
    assert app.history(tmp_path, None)["records"] == []


@pytest.mark.parametrize("state", ["blocked", "unknown", "proceed_with_warning"])
def test_preflight_never_converts_uncertainty_to_permission(tmp_path, monkeypatch, state):
    import storage_productivity as storage
    import dev_storage_capacity as cap
    monkeypatch.setattr(cap, "platform_kind", lambda: "wsl2")
    monkeypatch.setattr(storage, "preflight", lambda *a: dict(status=state, boundaries=[], peak_bytes=100,
                        peak_inodes=10, findings=[dict(state="blocked", code="P5_R04_SHARED_SLOT_BUSY")]))
    monkeypatch.setattr(storage, "accounting_rows", lambda *a: None)
    result = app.capacity(tmp_path, routes.CONTROLLER)
    assert result["status"] in ("BLOCKED", "UNKNOWN")
    assert result["accounting"] == "INCOMPLETE" and not list(tmp_path.iterdir())


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_completion_is_inert_and_preserves_storage(shell):
    result = cli.observe("completion", cli.options(["completion", "--shell", shell]))
    assert "lite:dev:storage:doctor" in result["script"]
    assert "lite:dev:assurance:contract:check" in result["script"]
    assert "lite:dev:assurance:advanced:regression" in result["script"]
    assert result["execution_authorization"] is False


@pytest.mark.parametrize("color", [True, False])
def test_narrow_optional_rich_fallback(monkeypatch, capsys, color):
    from types import SimpleNamespace
    monkeypatch.setattr(ui, "terminal", lambda: True)
    monkeypatch.setattr(ui.shutil, "get_terminal_size", lambda *a: SimpleNamespace(columns=20))
    if color:
        monkeypatch.delenv("NO_COLOR", raising=False)
        monkeypatch.setitem(sys.modules, "rich.console", None)
    else:
        monkeypatch.setenv("NO_COLOR", "1")
    view = ui.View("rich")
    assert view.rich is None and view.width == 20
    cli.render(view, {"command": "status", "error": "OBSERVATION_UNAVAILABLE"}, False)
    output = capsys.readouterr().out
    assert "BLOCKED" in output and "\x1b" not in output
    assert max(map(len, output.splitlines())) <= 20
