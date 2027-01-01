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


import storage_observations as cache
import storage_insights as insights


def sample(day=22, sequence=1, allocated=42):
    return dict(run_id=f"{sequence:032x}", source=dict(head="a"*40, tree="b"*40), workspace="c"*64,
                policy_digest="d"*64, config_digest="e"*64, observed_at=f"2026-12-{day}T01:00:00Z",
                trigger="scheduled", platform="wsl2", status="no_work", source_bytes=1024,
                guest_bytes=100, physical_bytes=200, managed_bytes=allocated, coverage="complete",
                protected=1, protected_lower_bound=20, unresolved=[], elapsed_ms=7, cpu_ms=2)


def test_calendar_gaps_comparability_and_units():
    end = app.policy.instant("2026-12-28T02:00:00Z")
    rows = [sample(21, 0), sample(), dict(sample(28, 2, 82), physical_bytes=100), sample(29, 3)]
    data = insights.window(rows, 7, end)
    assert data["count"] == 2 and len(data["missing_days"]) == 5
    assert data["deltas"]["managed_bytes"]["change_bytes"] == 40
    assert data["deltas"]["physical_bytes"]["change_bytes"] == -100
    assert data["measured_runs"] == 2 and data["cpu_ms"] == 4
    for key in ("policy_digest", "config_digest", "workspace", "source"):
        value = {"head": "f"*40, "tree": "d"*40} if key == "source" else "f"*64
        assert insights.window([sample(), dict(rows[2], **{key: value})], 7, end)["deltas"]["managed_bytes"] is None
    assert insights.window([], 7, end)["elapsed_ms"] is None


def test_retention_and_deduplication(monkeypatch):
    rows = cache.retain([sample(20, 1), sample(25, 2)], sample(25, 2))
    assert len(rows) == 2
    assert cache.retain(rows, sample(28, 2)) == [sample(28, 2)]
    rows = cache.retain([sample(22, i) for i in range(120)], sample(28, 150))
    assert len(rows) <= cache.MAX_ROWS
    monkeypatch.setattr(cache, "LIMIT", 2048)
    assert len(app.policy.canonical(cache.envelope(cache.retain(rows, sample(28, 151))))) < 2048


@pytest.mark.parametrize("change", [{"managed_bytes": -1}, {"trigger": "preview"}, {"password": "hidden"},
                                     {"unresolved": ["unknown"]}, {"coverage": "partial"}, {"cpu_ms": True}])
def test_history_rejects_invalid_shape(change):
    assert not cache.valid(dict(sample(), **change), sample()["workspace"])


def test_private_cache_roundtrip_corruption_and_links(tmp_path):
    from dev_storage_fs import absolute_dir
    from dev_storage_receipts import atomic_record
    row = sample()
    with absolute_dir(tmp_path) as fd:
        atomic_record(fd, cache.SLOT, cache.envelope([row]))
        assert cache.read(fd, row["workspace"]) == [row]
        path = tmp_path / cache.SLOT
        path.write_text('{"version":"bad"}')
        with pytest.raises(ValueError):
            cache.read(fd, row["workspace"])
        path.unlink()
        path.symlink_to(tmp_path / "elsewhere")
        with pytest.raises((ValueError, OSError)):
            cache.read(fd, row["workspace"])


def test_insights_no_writes_and_partial_receipts(tmp_path, monkeypatch, readonly):
    monkeypatch.setattr(insights, "samples", lambda root, issues: [])
    monkeypatch.setattr(insights, "now_utc", lambda: "2026-12-28T02:00:00Z")
    monkeypatch.setattr(insights.maintenance.Manager, "history", lambda *a, **kw: dict(records=[
        dict(operation_id="a"*64, outcome="interrupted", verification="unverified", recorded_at=sample()["observed_at"]),
        dict(operation_id="b"*64, outcome="recovery_required")], next_cursor="b"*64))
    report = insights.report(tmp_path, 7)
    assert report["status"] == "unknown" and report["operations"]["interrupted"] == 1
    assert {"P3_MORE_PAGES", "P3_UNDATED_EVIDENCE"} <= set(report["issues"])
    assert not list(tmp_path.iterdir())


import storage_catalog as catalog
import storage_console as console


def test_task_catalog_is_complete_and_scoped():
    import yaml
    source = yaml.safe_load((ROOT / "Taskfile.yml").read_text())["tasks"]
    expected = {name for name in source if name == catalog.BASE or name.startswith(catalog.BASE + ":")}
    rows = catalog.catalog(ROOT, "", {})["tasks"]
    assert {row["name"] for row in rows} == expected
    assert set(catalog.CATEGORIES) == {row["category"] for row in rows}
    for row in rows:
        assert row["description"] == ui.safe(source[row["name"]]["desc"])
        assert row["formats"] and row["scope"]
    tasks = {r["name"]: r for r in rows}
    assert tasks[catalog.BASE + ":p3:archive"]["effect"] == "protected/native"
    assert tasks[catalog.BASE + ":maintenance:observe"]["effect"] == "evidence-refreshing"
    assert tasks[catalog.BASE + ":p5:r04:enroll"]["effect"] == "explicitly mutating"
    assert "POCKETLAB_STORAGE_MANIFEST" in tasks[catalog.BASE + ":explain"]["required_inputs"]


@pytest.mark.parametrize("term,expected", [
    ("P5_R03_WRAPPER_ACTIVE", "p5:r03:status"), ("recovery", "p5:r04:status"),
    ("source-packaging", "p4:source:managed"), ("ACTIVE_LEASE", "policy:explain"),
    ("P5_PHYSICAL_CAPACITY_INSUFFICIENT", "doctor"), ("insights", "insights"),
])
def test_search(term, expected):
    routes = {pid: app.ROUTES[alias] for pid, alias in app.producers().items()}
    result = catalog.catalog(ROOT, term, routes)
    assert catalog.BASE + ":" + expected in {item["name"] for item in result["tasks"]}
    if term.isupper():
        assert term in result["reasons"]


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_shell_metadata_only(shell, monkeypatch, readonly, capsys):
    import subprocess
    monkeypatch.setattr(ui, "protected", lambda: False)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected shell"))
    assert app.main(["completion", "--shell", shell]) == 0
    script = capsys.readouterr().out
    assert "lite:dev:storage:preflight" in script
    assert not any(text in script for text in ("eval ", "$(", "sudo", "python", "task lite:", "\x1b", "POCKETLAB_"))
    assert app.main(["completion", "--shell", shell, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["script"] == script


def test_completion_rejects_untrusted_names(tmp_path):
    (tmp_path / "Taskfile.yml").write_text("tasks:\n  'lite:dev:storage:$(date)': {}\n")
    with pytest.raises(ValueError):
        catalog.completion(tmp_path, "bash")


@pytest.mark.parametrize("key,answer,command", [(10, "recovery", "help"), (11, "", "insights"),
                                               (12, "", "doctor"), (13, "1", "preflight")])
def test_safe_console_routes(monkeypatch, key, answer, command):
    calls = []
    monkeypatch.setattr(app, "main", lambda args: calls.append(args) or 0)
    monkeypatch.setattr(console, "answer", lambda prompt: answer)
    assert console.route(key, "text", ui.View()) == 0
    assert len(calls) == 1 and calls[0][0] == command
    if key == 13:
        assert calls[0][2] in app.producers()
        monkeypatch.setattr(console, "answer", lambda prompt: "1; exit")
        console.route(key, "text", ui.View())
        assert len(calls) == 1


def test_editor_tasks_are_explicit_and_portable():
    config = json.loads((ROOT / ".vscode/tasks.json").read_text())
    assert config["options"]["cwd"] == "${workspaceFolder}"
    assert set(config["inputs"][0]["options"]) == set(app.producers())
    expected = {"maintenance:status", "doctor", "preflight", "maintenance:preview", "maintenance:observe",
                "insights", "p5:r02:status", "history", "alerts"}
    assurance = {
        "lite:dev:assurance:advanced:regression",
        "lite:dev:assurance:remote:doctor",
        "lite:dev:assurance:remote:plan",
        "lite:dev:assurance:remote:status",
        "lite:dev:assurance:remote:report",
        "lite:dev:assurance:security:overview",
        "lite:dev:assurance:security:coverage",
        "lite:dev:assurance:security:remediation",
        "lite:dev:assurance:edge:matrix",
        "lite:dev:assurance:edge:preflight",
        "lite:dev:assurance:performance:compare",
        "lite:dev:assurance:results",
        "lite:dev:assurance:trace",
        "lite:dev:assurance:failures",
        "lite:dev:assurance:experiments",
        "lite:dev:assurance:plan",
        "lite:dev:assurance",
        "lite:dev:assurance:doctor",
        "lite:dev:assurance:status",
        "lite:dev:assurance:readiness",
        "lite:dev:assurance:readiness:checklist",
        "lite:dev:assurance:readiness:regression",
        "lite:dev:assurance:receipts:regression",
    }
    assurance_args = {
        "lite:dev:assurance:results": ["--", "--report", "playwright"],
        "lite:dev:assurance:failures": ["--", "--report", "playwright"],
    }
    assert len(config["tasks"]) == len(expected) + len(assurance)
    for spec in config["tasks"]:
        assert spec["type"] == "process" and spec["command"] == "task"
        assert not {"runOptions", "dependsOn", "isBackground"} & spec.keys()
        if spec["args"][0] in assurance:
            assert spec["args"][1:] == assurance_args.pop(spec["args"][0], [])
            assurance.remove(spec["args"][0])
            continue
        suffix = spec["args"][0].removeprefix(catalog.BASE + ":")
        expected.remove(suffix)
        if suffix == "preflight":
            assert spec["args"][1:] == ["--", "--producer", "${input:storageProducer}"]
        elif suffix == "alerts":
            assert spec["args"][1:] == ["--", "--format", "text"]
        else:
            assert len(spec["args"]) == 1
    assert not expected and not assurance and not assurance_args


@pytest.mark.parametrize("fmt", ["text", "rich", "json", None])
def test_redaction_and_noninteractive(monkeypatch, fmt, capsys):
    items = []
    app.finding(items, "Evidence", "Test", "unknown", "TEST", "password=sentinel\x1b[31m")
    app.finding(items, "Evidence", "Test", "unknown", "TEST", "\x1b]52;payload\a")
    monkeypatch.setattr(app, "doctor", lambda root: app.disposition(items))
    monkeypatch.setattr(ui, "terminal", lambda: False)
    monkeypatch.setattr(ui, "protected", lambda: False)
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("prompt"))
    monkeypatch.setenv("COLUMNS", "24")
    monkeypatch.setenv("NO_COLOR", "1")
    assert app.main(["doctor"] + (["--format", fmt] if fmt else [])) == 2
    output = capsys.readouterr().out
    assert "sentinel" not in output and "\x1b" not in output and "[redacted]" in output
    if fmt in {"json", None}:
        assert json.loads(output)["execution_authorization"] is False


def test_rich_unavailable_and_ascii(monkeypatch, capsys):
    monkeypatch.setattr(ui, "terminal", lambda: True)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setitem(sys.modules, "rich.console", None)
    view = ui.View("rich")
    view.unicode = False
    items = []
    app.finding(items, "Capacity", "Storage", "healthy", "READY", "Verified")
    app.render(view, dict(app.disposition(items), command="doctor", as_of=app.now_utc()))
    output = capsys.readouterr().out
    assert view.rich is None and output.isascii() and "HEALTHY" in output


def test_shared_slot_contention_and_local_fallback(tmp_path, monkeypatch):
    import dev_storage_r04_coordination as r04
    for status, slot, expected in (("ready", "prepared", "blocked"), ("blocked", "unknown", "unknown"),
                                   ("unenrolled", "none", "deferred"), ("ready", "completed", "healthy")):
        monkeypatch.setattr(r04, "status", lambda root: dict(status=status, state=slot, reason_codes=["CODE"]))
        items = []
        app.coordination(tmp_path, items)
        assert app.disposition(items)["status"] == expected


def test_protected_context_has_no_optional_dispatch(monkeypatch):
    monkeypatch.setattr(ui, "protected", lambda: True)
    monkeypatch.setattr(app, "doctor", lambda root: pytest.fail("protected dispatch"))
    with pytest.raises(SystemExit):
        app.main(["doctor", "--json"])


def test_legacy_assessment_shape(monkeypatch, tmp_path):
    monkeypatch.setattr(slots, "observations", lambda *a: ("linux", [
        dict(free_bytes=2**44, free_inodes=10**7, total_inodes=10**7, filesystem_identity="a"*64)], []))
    monkeypatch.setattr(slots, "now_utc", lambda: sample()["observed_at"])
    details = []
    original = slots.assess(tmp_path, "browser", [tmp_path])
    assert original == slots.assess(tmp_path, "browser", [tmp_path], details=details)
    assert "details" not in original and details[0]["reserve_inodes"] > 0
    assert original["execution_authorization"] is False


@pytest.mark.parametrize("words", [["completion", "--shell", "zsh"], ["help", "--search", "browser"],
                                   ["insights", "--days", "7"], ["doctor"],
                                   ["preflight", "--producer", "browser-tests"]])
def test_productivity_json_envelope(monkeypatch, tmp_path, capsys, words, readonly):
    monkeypatch.setattr(ui, "protected", lambda: False)
    monkeypatch.delenv("POCKETLAB_QUALIFICATION_CONTEXT", raising=False)
    if words[0] not in {"completion", "help"}:
        monkeypatch.setattr(app.policy, "ROOT", tmp_path)
    monkeypatch.setattr(app, "doctor", lambda root: app.disposition([]))
    monkeypatch.setattr(app, "paths_for", lambda *a: (_ for _ in ()).throw(ValueError()))
    monkeypatch.setattr(app, "coordination", lambda *a: None)
    monkeypatch.setattr(app, "recovery", lambda *a: None)
    monkeypatch.setattr(app, "lifecycle", lambda *a: None)
    monkeypatch.setattr(insights, "samples", lambda *a: [])
    monkeypatch.setattr(insights, "settlements", lambda *a: None)
    monkeypatch.setattr(insights, "slot", lambda *a: None)
    app.main([words[0], "--storage-task=" + " ".join([*words[1:], "--format", "json"])])
    payload = json.loads(capsys.readouterr().out)
    app.policy.validate_schema("storage-productivity", payload)
    assert "reason_code" not in payload and payload["command"] == words[0]
    assert not list(tmp_path.iterdir())


def test_scheduler_disabled_and_missing_systemd(monkeypatch, tmp_path):
    import dev_storage_schedule as scheduler
    monkeypatch.setattr(insights.maintenance, "domain", lambda *a, **k: nullcontext((None, None, "a"*64)))
    monkeypatch.setattr(insights.maintenance, "read_config", lambda *a: {"schedule_enabled": False})
    def query(*args, **kwargs):
        assert args[0] in {"show", "is-enabled", "is-active"}
        return 255, ""
    monkeypatch.setattr(scheduler, "systemctl", query)
    items = []
    app.scheduler_rows(tmp_path, items)
    assert items[0]["state"] == "unknown" and items[0]["next_command"].endswith("schedule:status")


def test_publication_is_atomic_and_does_not_adopt_partial(tmp_path, monkeypatch):
    from dev_storage_fs import absolute_dir, relative_dir
    monkeypatch.setattr(cache, "compact", lambda *a: sample())
    (tmp_path / ".pocketlab-dev").mkdir(mode=0o700)
    with absolute_dir(tmp_path) as repo:
        cache.publish(tmp_path, repo, sample(), 7, 2)
        cache.publish(tmp_path, repo, sample(), 7, 2)
        with relative_dir(repo, cache.DIRECTORY) as directory:
            assert cache.read(directory, sample()["workspace"]) == [sample()]
            partial = tmp_path / cache.DIRECTORY / (".next-" + cache.SLOT)
            partial.write_bytes(b"unverified")
            with pytest.raises(FileExistsError):
                cache.publish(tmp_path, repo, sample(), 7, 2)
            assert partial.read_bytes() == b"unverified"
            assert cache.read(directory, sample()["workspace"]) == [sample()]


def test_cache_failure_after_authoritative_commit_does_not_change_result(monkeypatch, tmp_path):
    import dev_storage_accounting_sqlite as accounting_db
    import dev_storage_maintenance as maintenance

    events = []

    class Ledger:
        recovered = False
        reused = False
        published = False

        def previous(self):
            return None

        def bind(self, value):
            events.append("bind")

        def publish(self, value):
            events.append("ledger-publish")
            self.published = True

    ledger = Ledger()

    class Session:
        def __enter__(self):
            return ledger

        def __exit__(self, exc_type, exc, tb):
            events.append("ledger-commit")
            return False

    monkeypatch.setattr(maintenance, "read_latest_detail", lambda *args: (None, None))
    monkeypatch.setattr(maintenance, "qualification_context", lambda: None)
    monkeypatch.setattr(maintenance, "git",
                        lambda root, *args: "a" * 40 if args[-1] == "HEAD" else "b" * 40)
    monkeypatch.setattr(maintenance.accounting, "binding", lambda *args: "binding")
    monkeypatch.setattr(accounting_db, "session", lambda *args, **kwargs: Session())

    def fake_observation(*args, ledger, **kwargs):
        ledger.publish({"schema_version": "fixture"})
        return {"run_id": "a" * 32, "status": "no_work"}

    monkeypatch.setattr(maintenance, "run_observation", fake_observation)

    def failed_cache_publish(*args, **kwargs):
        events.append("cache-publish")
        raise OSError("cache unavailable")

    monkeypatch.setattr(cache, "publish", failed_cache_publish)
    result = maintenance.run(tmp_path, None, None, "c" * 64,
                             {"observation_seconds": 15, "paused": False,
                              "schedule_enabled": False}, {}, {},
                             "d" * 64, mode="observe", trigger="manual", persist=True)

    assert result == {"run_id": "a" * 32, "status": "no_work"}
    assert events == ["bind", "ledger-publish", "ledger-commit", "cache-publish"]


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_parse_completion_in_clean_shell_when_installed(shell):
    import shutil
    import subprocess
    executable = shutil.which(shell)
    if not executable:
        pytest.skip("Optional shell missing. Record this in the native qualification handover.")
    script = catalog.completion(ROOT, shell)["script"]
    subprocess.run([executable, "-n"], input=script, text=True, timeout=5, check=True, env={})
    if shell == "bash":
        smoke = """
COMP_LINE='task lite:dev:storage:doc'
COMP_POINT=${#COMP_LINE}
COMP_WORDBREAKS=':'
_pocketlab_storage
[[ "${COMPREPLY[0]}" == doctor ]]
"""
        subprocess.run([executable, "--noprofile", "--norc"], input=script + smoke,
                       text=True, timeout=5, check=True, env={})
