"""Isolated Watch qualification. All native submissions are replaced or fenced."""
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import resource
import sqlite3
import sys
import time
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_inventory as inventory
import dev_storage_maintenance as m
import dev_storage_pagination as pagination
import dev_storage_policy as p
import dev_storage_reservation as slots
from dev_storage_fs import absolute_dir
import storage_observations as cache
import storage_watch as watch
import storage_watch_cli as cli
import storage_watch_db as db
import storage_watch_delivery as delivery
import storage_watch_native as native

WARNING = watch.Fact("physical", 1, "WATCH_HOST_HIGH", "f"*64)
CRITICAL = watch.Fact("physical", 2, "WATCH_HOST_CRITICAL", "f"*64)
CLEAR = watch.Fact("physical", 0, "WATCH_HOST_NORMAL", "f"*64)
CONFIG = dict(db.DEFAULT, adapter="linux")
START = datetime.now(timezone.utc) - timedelta(hours=1)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("Real dispatch, inventory or authority acquisition")
    for name in ("reserve", "complete", "publish"):
        monkeypatch.setattr(slots, name, forbidden)
    monkeypatch.setattr(native, "invoke", forbidden)
    monkeypatch.setattr(inventory, "select_metadata", forbidden)
    monkeypatch.setattr(cli.ui, "protected", lambda: False)
    monkeypatch.delenv("POCKETLAB_QUALIFICATION_CONTEXT", raising=False)
    monkeypatch.setattr(p, "ROOT", tmp_path)


def sample(root, n=1, **changes):
    with absolute_dir(root) as fd:
        workspace = m.workspace_identity(root, fd)
    row = dict(run_id=f"{n:032x}", workspace=workspace, source=dict(head="a"*40, tree="b"*40),
               observed_at=p.utc((START+timedelta(seconds=n)).isoformat()), policy_digest="c"*64,
               config_digest="d"*64, trigger="manual", status="deferred", platform="wsl2",
               source_bytes=1, guest_bytes=1, physical_bytes=2, managed_bytes=None, coverage="partial",
               unresolved=[], protected=0, protected_lower_bound=0, elapsed_ms=2, cpu_ms=1)
    return dict(row, **changes)


def write(root, n, *facts, **changes):
    row = sample(root, n, **changes)
    db.record(root, row, lambda previous: facts)
    return row


def events(root):
    return [r["kind"] for r in reversed(cli.listing(root, history=True)["entries"])]


def test_contract_and_ownership(tmp_path, capsys):
    registry = p.load_json(p.CONTRACT / "derived-producer-registry.json")
    assert registry["execution_authorization"] is False
    assert {x["producer_id"]: tuple(x["members"]) for x in registry["producers"]} == inventory.DERIVED
    watch_owner = registry["producers"][1]
    assert watch_owner["namespace"] == db.DIRECTORY
    assert watch_owner["limits"] == dict(database=db.LIMIT, journal=db.JOURNAL, active=db.ACTIVE,
                                        events=db.EVENTS, deliveries=db.DELIVERIES)
    assert db.CHILD not in inventory.NAMESPACES
    assert cli.main(["alerts", "--json", "--interactive"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "no_store"
    assert not list(tmp_path.iterdir())
    write(tmp_path, 1, WARNING)
    for words in (["alerts"], ["alerts", "--history"], ["status"]):
        assert cli.main([*words, "--json"]) == 0
        raw = capsys.readouterr().out
        assert "\x1b" not in raw
        data = json.loads(raw)
        p.validate_schema("storage-watch", data)
        with pytest.raises(p.PolicyError):
            p.validate_schema("storage-watch", dict(data, execution_authorization=True))


def test_transitions_exact_ack_and_replayed_runs(tmp_path):
    write(tmp_path, 1, CLEAR)
    assert not events(tmp_path)
    write(tmp_path, 2, WARNING)
    entry = cli.listing(tmp_path)["entries"][0]
    aid = entry["alert_id"]
    with pytest.raises(ValueError):
        db.acknowledge(tmp_path, aid[:-1])
    assert db.acknowledge(tmp_path, aid) == "acknowledged"
    assert db.acknowledge(tmp_path, aid) == "already_acknowledged"
    write(tmp_path, 3, WARNING)
    write(tmp_path, 3, CRITICAL)
    write(tmp_path, 1, CLEAR)
    assert cli.listing(tmp_path)["entries"][0]["ack"]
    write(tmp_path, 4, CRITICAL)
    write(tmp_path, 5)
    write(tmp_path, 6, CLEAR, policy_digest="e"*64)
    write(tmp_path, 7, CLEAR, source=dict(head="e"*40, tree="f"*40))
    top = cli.listing(tmp_path)["entries"][0]
    assert top["uncertain"] and top["level"] == 2 and top["ack"] is None
    write(tmp_path, 8, CLEAR)
    write(tmp_path, 9, WARNING)
    assert events(tmp_path) == ["open", "acknowledgement", "escalation", "resolution", "recurrence"]
    assert cli.listing(tmp_path)["entries"][0]["alert_id"] != aid
    assert not cli.listing(tmp_path, severity="critical")["entries"]
    assert cli.listing(tmp_path, history=True, state="resolved")["entries"][0]["kind"] == "resolution"


def test_bands_history_and_fingerprint(tmp_path):
    policy = p.load_json(p.CONTRACT / "policy.json")
    budget = policy["budgets"]
    rows = [sample(tmp_path, i+1, coverage="complete", managed_bytes=i*budget["managed_bytes"],
                   observed_at=p.utc((START-timedelta(days=2-i)).isoformat())) for i in range(3)]
    assert watch.growth(rows, rows[-1], budget).level == 1
    changed = dict(rows[0], source=dict(tree="d"*40, head="e"*40))
    assert watch.growth([changed, *rows[1:]], rows[-1], budget).level == -1
    assert watch.growth([], rows[0], budget).level == -1
    assert WARNING.fingerprint("w") == CRITICAL.fingerprint("w") != CRITICAL.fingerprint("another")
    capacity = dict(physical_host_status="current", physical_host=dict(pressure="critical"))
    findings = list(watch.conditions(dict(capacity=capacity), rows[-1], policy, {"volume": "f"*64}, None))
    assert [(f.rule, f.level) for f in findings[:2]] == [("physical", 2), ("managed", 1)]
    partial = sample(tmp_path)
    conditions = lambda previous: list(watch.conditions({}, partial, policy, {}, previous))
    assert all(f.level < 1 for f in conditions(None))
    assert any(f.rule == "coverage" and f.level == 1 for f in conditions(
        dict(binding=watch.binding(partial), complete=1, lost=0)))


@pytest.mark.parametrize("free,inodes,ending", [(0, 10**7, "BYTES_INSUFFICIENT"), (2**40, 1, "INODES_INSUFFICIENT")])
def test_exact_reserve_boundaries(tmp_path, free, inodes, ending):
    budget = p.load_json(p.CONTRACT / "policy.json")["budgets"]
    row = sample(tmp_path, platform="linux")
    active = dict(peak_bytes=1024, peak_inodes=2, filesystems=["e"*64])
    boundary = dict(confidence="verified", measurement_status="current", observed_at=row["observed_at"],
                    free_bytes=free, inode_total=10**7, inode_free=inodes)
    assert watch.reserve_failure(active, row, {"devices": [("e"*64, boundary)]}, budget).endswith(ending)
    assert not watch.reserve_failure(active, row, {"devices": [("f"*64, boundary)]}, budget)
    assert watch.reserve_failure(active, dict(row, platform="wsl2"), {"volume": "a"*64}, budget) == (
        "P5_PHYSICAL_CAPACITY_INSUFFICIENT")


@pytest.mark.parametrize("status,level", [("active", None), ("stopped_incomplete", 2),
                                          ("terminal_ready", 2), ("completed", 0), ("unresolved", None)])
def test_no_time_based_recovery(tmp_path, monkeypatch, status, level):
    from contextlib import nullcontext
    import dev_storage_p5_recovery as r03
    row = sample(tmp_path)
    monkeypatch.setattr(r03, "inspect", lambda root: dict(status=status, execution_authorization=False,
                        producer_id="browser-tests", reservation_id="1"*32, reason_codes=["P5_R03_FINALIZATION_MISSING"]))
    monkeypatch.setattr(slots, "gate", lambda *a, **kw: nullcontext((None, row["workspace"])))
    facts = list(watch.recovery(tmp_path, row, {}, {}))
    assert (facts[0].level if facts else None) == level


@pytest.mark.parametrize("defect", ["version", "app", "extra", "symlink", "hardlink", "journal", "mode",
                                     "oversize", "unknown", "corrupt", "directory-link"])
def test_namespace_custody_and_absence(tmp_path, defect):
    parent = tmp_path / ".pocketlab-dev"
    parent.mkdir(mode=0o700)
    (parent / "storage-insights").mkdir(mode=0o700)
    folder = tmp_path / db.DIRECTORY
    path = folder / db.NAME
    with absolute_dir(tmp_path) as repo:
        stamp = lambda: pagination.scope_stamp(repo, "browser-report-trees")
        initial = stamp()
        assert initial
        write(tmp_path, 1, WARNING)
        write(tmp_path, 2, CRITICAL)
        assert stamp() == initial
        (parent / "new-sibling").mkdir()
        assert stamp() != initial
        if defect in {"version", "app", "extra"}:
            with sqlite3.connect(path) as conn:
                conn.execute({"version":"PRAGMA user_version=9", "app":"PRAGMA application_id=0",
                              "extra":"CREATE TABLE extra(k)"}[defect])
            conn.close()
        elif defect == "symlink":
            path.rename(folder / "copy")
            path.symlink_to(folder / "copy")
        elif defect == "directory-link":
            folder.rename(parent / "copy")
            folder.symlink_to(parent / "copy")
        elif defect == "hardlink":
            os.link(path, tmp_path / "alias")
        elif defect == "journal":
            sidecar = folder / (db.NAME + "-journal")
            sidecar.touch(mode=0o600)
            os.truncate(sidecar, db.JOURNAL+1)
        elif defect == "oversize":
            os.truncate(path, db.LIMIT+1)
        elif defect == "mode":
            path.chmod(0o644)
        elif defect == "unknown":
            (folder / "unknown").touch()
        else:
            path.write_bytes(b"unverified")
        assert stamp() is None
        with pytest.raises((ValueError, OSError)):
            cli.listing(tmp_path)


def test_atomic_rollback_and_contention(tmp_path, monkeypatch):
    db.configure(tmp_path, CONFIG)
    with db.store(tmp_path, write=True):
        with pytest.raises(ValueError):
            write(tmp_path, 1, WARNING)
    monkeypatch.setattr(db, "DELIVERIES", 0)
    with pytest.raises(ValueError, match="WATCH_CAPACITY"):
        write(tmp_path, 2, CRITICAL)
    assert not events(tmp_path)
    with db.store(tmp_path) as conn:
        assert conn.execute("SELECT count(*) FROM notification_deliveries").fetchone()[0] == 0
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM alerts")


def test_claim_coalesces_and_releases_every_lock(tmp_path, monkeypatch):
    db.configure(tmp_path, CONFIG)
    row = write(tmp_path, 1, CRITICAL, watch.Fact("managed", 1, "WATCH_MANAGED_HIGH"))
    calls = []
    def fake(config, key, level):
        with db.store(tmp_path, write=True) as conn:
            assert not delivery.claim(conn, row, int(time.time()))
        calls.append((key, level))
        raise TimeoutError()
    monkeypatch.setattr(native, "deliver", fake)
    delivery.dispatch(tmp_path, row)
    delivery.dispatch(tmp_path, row)
    assert len(calls) == 1 and calls[0][1] == "critical"
    with db.store(tmp_path) as conn:
        assert [r[0] for r in conn.execute("SELECT status FROM notification_deliveries")] == ["uncertain"]*2


def test_retry_expiry_cooldown_and_disable(tmp_path):
    db.configure(tmp_path, CONFIG)
    row = write(tmp_path, 1, WARNING)
    now = int(time.time())
    with db.store(tmp_path, write=True) as conn:
        token, config, _, _ = delivery.claim(conn, row, now)
        delivery.finish(conn, token, config, "deferred", now)
        assert not delivery.claim(conn, row, now+1)
        token, config, _, _ = delivery.claim(conn, row, now+901)
        delivery.finish(conn, token, config, "deferred", now+901)
        assert conn.execute("SELECT status FROM notification_deliveries").fetchone()[0] == "unavailable"
    row = write(tmp_path, 2, CRITICAL)
    with db.store(tmp_path, write=True) as conn:
        assert not delivery.claim(conn, row, now+2*db.DAY)
        assert conn.execute("SELECT count(*) FROM notification_deliveries WHERE status='expired'").fetchone()[0] == 1
    write(tmp_path, 3, CLEAR)
    write(tmp_path, 4, WARNING)
    db.configure(tmp_path, db.DEFAULT)
    db.configure(tmp_path, CONFIG)
    with db.store(tmp_path) as conn:
        assert not conn.execute("SELECT 1 FROM notification_deliveries WHERE status='pending'").fetchone()


def test_interrupted_claim_preserved_across_retention(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "EVENTS", 4)
    monkeypatch.setattr(db, "DELIVERIES", 3)
    db.configure(tmp_path, CONFIG)
    row = write(tmp_path, 1, WARNING)
    now = int(time.time())
    with db.store(tmp_path, write=True) as conn:
        assert delivery.claim(conn, row, now)
        assert not delivery.claim(conn, row, now+32)
    for i in range(2, 14):
        write(tmp_path, i, WARNING if i%2 else CLEAR)
    with db.store(tmp_path, write=True) as conn:
        db.retain(conn, now+40*db.DAY)
        assert conn.execute("SELECT count(*) FROM notification_deliveries WHERE status='uncertain'").fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM alert_events").fetchone()[0] <= 4
        assert conn.execute("SELECT count(*) FROM alerts WHERE state='open'").fetchone()[0] == 1


@pytest.mark.parametrize("trigger,commit", [("manual", True), ("scheduled", True), ("manual", False)])
def test_post_commit_isolation(tmp_path, monkeypatch, trigger, commit):
    log = []
    @contextmanager
    def domain(*args, **kw):
        yield None, None, "a"*64
        log.append("released")
    @contextmanager
    def session(*a, **kw):
        yield SimpleNamespace(previous=lambda: None, recovered=False, reused=False,
                              bind=lambda value: None, published=commit)
        log.append("commit" if commit else "rollback")
        if not commit:
            raise m.accounting_db.LedgerCapacity("P5_ACCOUNTING_CAPACITY")
    def failure(*a, **kw):
        log.append("history")
        raise OSError()
    def watch_failure(*a, **kw):
        log.append("watch")
        raise ValueError("sensitive text")
    from contextlib import nullcontext
    monkeypatch.setattr(m, "domain", domain)
    monkeypatch.setattr(m, "relative_dir", lambda *a, **kw: nullcontext())
    monkeypatch.setattr(m, "read_config", lambda *a: dict(observation_seconds=15, paused=False, schedule_enabled=True))
    monkeypatch.setattr(m, "read_latest_detail", lambda *a: (None, None))
    monkeypatch.setattr(m, "git", lambda *a: "a"*40)
    monkeypatch.setattr(m, "qualification_context", lambda: None)
    monkeypatch.setattr(m.accounting, "binding", lambda *a: "binding")
    monkeypatch.setattr(m.accounting_db, "session", session)
    monkeypatch.setattr(m, "run_observation", lambda *a, **kw: kw["summary"])
    monkeypatch.setattr(cache, "publish", failure)
    monkeypatch.setattr(watch, "publish", watch_failure)
    result = m.dispatch(tmp_path, SimpleNamespace(command="run", mode="observe", trigger=trigger))
    assert result["status"] == ("no_work" if commit else "deferred")
    assert log == (["commit", "history", "released", "watch"] if commit else ["rollback", "released"])


@pytest.mark.parametrize("host,selected,expected", [
    ("linux","linux","ready"), ("linux","windows","unsupported_channel"),
    ("wsl2","windows","ready"), ("wsl2","linux","ready"), ("macos","macos","denied"),
    ("windows","windows","ready"), ("unsupported","linux","unsupported_channel")])
def test_routing_without_popup(monkeypatch, host, selected, expected):
    monkeypatch.setattr(native, "environment", lambda: host)
    monkeypatch.setattr(native, "restricted", lambda: False)
    monkeypatch.setattr(native, "linux_session", lambda: "ready")
    monkeypatch.setattr(native, "interoperability", lambda: "socket_present")
    monkeypatch.setattr(native, "native_result", lambda config, action: "denied" if host == "macos" else "ready")
    assert native.capability(dict(CONFIG, adapter=selected)) == expected


def test_privacy_and_fallback(tmp_path, monkeypatch, capsys):
    assert native.capability(CONFIG) == "session_restricted"
    assert native.deliver(CONFIG, "e"*64, "test") == "deferred"
    for bad in ("\x1b]0;bad", "<b>path</b>", "https://invalid", "$(touch x)", "../path", "x"*4096):
        with pytest.raises(ValueError):
            native.payload(bad, "warning")
        with pytest.raises(ValueError):
            native.payload("f"*64, bad)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("COLUMNS", "28")
    monkeypatch.setattr(cli.ui, "terminal", lambda: False)
    write(tmp_path, 1, WARNING)
    assert cli.main(["alerts", "--interactive", "--format", "text"]) == 0
    output = capsys.readouterr().out
    assert "\x1b" not in output
    with db.store(tmp_path, write=True) as conn:
        conn.execute("UPDATE alerts SET reason=?", ("\x1b]0;private-secret",))
    assert cli.main(["alerts", "--json"]) == 2
    assert "private-secret" not in capsys.readouterr().out


def test_bounded_cost(tmp_path, record_property):
    start, cpu = time.monotonic(), time.process_time()
    for i in range(1, 25):
        write(tmp_path, i, WARNING if i%2 else CLEAR)
    record_property("observe_seconds", time.monotonic()-start)
    record_property("cpu_seconds", time.process_time()-cpu)
    record_property("rss_kib", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    start = time.monotonic()
    result = cli.listing(tmp_path, history=True)
    record_property("query_seconds", time.monotonic()-start)
    record_property("sqlite_bytes", (tmp_path / db.DIRECTORY / db.NAME).stat().st_size)
    assert len(result["entries"]) == 8 and result["more"]
    assert (tmp_path / db.DIRECTORY / db.NAME).stat().st_size <= db.LIMIT



def test_absence_checks_never_attach_watch_to_a_producer_proof(tmp_path):
    import dev_storage_observation as evidence
    write(tmp_path, 1, WARNING)
    with absolute_dir(tmp_path) as root, evidence.capture(tmp_path, time.monotonic()+3) as trace:
        assert pagination.scope_stamp(root, "browser-report-trees")
    assert not any(key.startswith(db.DIRECTORY) for key in trace.paths)


def test_directory_replacement_aborts_transaction(tmp_path):
    write(tmp_path, 1, WARNING)
    folder = tmp_path / db.DIRECTORY
    with pytest.raises(ValueError):
        with db.store(tmp_path, write=True) as conn:
            conn.execute("UPDATE alerts SET ack='unexpected'")
            folder.rename(tmp_path / "preserved")
            folder.mkdir(mode=0o700)
    assert not list(folder.iterdir())


def test_adapters_filter_paths_interop_and_nonresponse(monkeypatch, tmp_path):
    monkeypatch.setattr(native, "restricted", lambda: False)
    monkeypatch.setattr(native, "environment", lambda: "wsl2")
    monkeypatch.delenv("WSL_INTEROP", raising=False)
    windows = dict(CONFIG, adapter="windows", helper="/wrong/Other.exe", digest="a"*64)
    assert native.capability(windows) == "interop_unavailable"
    with pytest.raises(ValueError):
        native.helper(windows, "wsl2")
    monkeypatch.setattr(native, "environment", lambda: "linux")
    monkeypatch.delenv("DBUS_SESSION_BUS_ADDRESS", raising=False)
    assert native.capability(CONFIG) == "session_bus_unavailable"
    monkeypatch.setattr(native, "linux_session", lambda: "ready")
    monkeypatch.setattr(native, "trusted_tool", lambda name: "/usr/bin/"+name)
    calls = []
    def slow(argv, **kw):
        calls.append(argv)
        raise TimeoutError()
    monkeypatch.setattr(native, "invoke", slow)
    assert native.deliver(CONFIG, "f"*64, "warning") == "uncertain"
    assert calls == [["/usr/bin/notify-send", "--app-name", native.TITLE, "--",
                      native.TITLE, native.MESSAGES["warning"]]]


def test_read_only_terminal_cancel_and_selection(tmp_path, monkeypatch, capsys):
    import storage_console as console
    import storage_catalog as catalog
    write(tmp_path, 1, WARNING)
    monkeypatch.setattr(cli.ui, "terminal", lambda: True)
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    answers = iter(["1", "q"])
    monkeypatch.setattr(console, "choose", lambda *a: next(answers))
    assert console.route(14, "text", cli.ui.View()) == 0
    assert events(tmp_path) == ["open"]
    assert "Alert ID" in capsys.readouterr().out
    for shell in ("bash", "zsh"):
        assert "lite:dev:storage:alerts" in catalog.completion(ROOT, shell)["script"]
    for words in (["alerts", "--ack"], ["test", "--adapter", "linux"], ["acknowledge", "--alert-id", "a"]):
        with pytest.raises(SystemExit):
            cli.parse(words)


def test_publish_current_row_without_history(tmp_path, monkeypatch):
    policy, _, digest = m.policy_context()
    row = sample(tmp_path, policy_digest=digest)
    summary = {key: row[key] for key in ("source", "observed_at", "trigger", "status", "run_id",
                                         "workspace", "policy_digest")}
    summary.update(mode="observe", freshness="current", config_digest=p.digest({}), counts={},
                   accounting=dict(ledger_backend="sqlite", coverage="partial", complete=False),
                   managed_allocated_bytes=None, managed_observed_bytes=2,
                   capacity=dict(platform="wsl2", physical_host_status="current",
                                 physical_host=dict(free_bytes=1, pressure="critical")))
    monkeypatch.setattr(m, "git", lambda root, *args: ("a" if args[-1] == "HEAD" else "b")*40)
    monkeypatch.setattr(watch, "supplement", lambda *a: ())
    monkeypatch.setattr(delivery, "dispatch", lambda *a: pytest.fail("desktop default must be off"))
    meta = dict(volume="f"*64, partial=True)
    assert watch.publish(tmp_path, summary, meta, policy, row["workspace"], digest, {}) == "WATCH_SUPPLEMENT_UNAVAILABLE"
    assert cli.listing(tmp_path)["critical"] == 1
    assert watch.publish(tmp_path, dict(summary, freshness="stale"), meta, policy, row["workspace"],
                         digest, {}) == "WATCH_EVIDENCE_INCOMPATIBLE"
    assert events(tmp_path) == ["open"]


def test_channel_change_does_not_replay(tmp_path):
    db.configure(tmp_path, CONFIG)
    write(tmp_path, 1, WARNING)
    db.configure(tmp_path, dict(CONFIG, adapter="windows", digest="f"*64, helper="/p/PocketLab.StorageWatch.exe"))
    row = write(tmp_path, 2, WARNING)
    with db.store(tmp_path, write=True) as conn:
        assert not delivery.claim(conn, row, int(time.time()))
        assert conn.execute("SELECT status FROM notification_deliveries").fetchone()[0] == "cancelled"
