"""Private, expendable projection. No writes to R01 or lifecycle records."""
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
from pathlib import Path
import os
import sqlite3
import stat
import time

import dev_storage_policy as p
from dev_storage_fs import (absolute_dir, relative_dir, require_private, identity, stat_key,
                            same_mount, DIR_FLAGS, FILE_FLAGS)
from dev_storage_planning import now_utc
from dev_storage_receipts import lock
from storage_watch import binding, transition, WARNING, CRITICAL

CHILD = "storage-watch"
DIRECTORY = ".pocketlab-dev/" + CHILD
NAME = "alerts.sqlite3"
APP = 0x504C5754
LIMIT = 4 * 1024**2
JOURNAL = LIMIT + 128 * 1024
ACTIVE, EVENTS, DELIVERIES = 64, 512, 256
DAY = 86400
PROTECTED = "('pending','attempted','deferred','uncertain')"
DEFAULT = dict(adapter="off", minimum=1, cooldown=900, attempts=2, recovery=False, helper="", digest="")
SCHEMA = """
CREATE TABLE control (
 id INTEGER PRIMARY KEY CHECK(id=1), workspace TEXT NOT NULL, config TEXT NOT NULL,
 binding TEXT, observed TEXT, run TEXT, complete INTEGER, lost INTEGER, last_sent INTEGER DEFAULT 0
);
CREATE TABLE alerts (
 fingerprint TEXT PRIMARY KEY, alert_id TEXT UNIQUE NOT NULL, occurrence INTEGER NOT NULL,
 rule TEXT NOT NULL, resource TEXT NOT NULL, producer TEXT NOT NULL,
 level INTEGER NOT NULL CHECK(level IN (1,2)), state TEXT NOT NULL CHECK(state IN ('open','resolved')),
 first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, ack TEXT, uncertain INTEGER NOT NULL,
 binding TEXT NOT NULL, reason TEXT NOT NULL, value INTEGER, target INTEGER,
 run TEXT NOT NULL, head TEXT NOT NULL, tree TEXT NOT NULL, policy TEXT NOT NULL,
 coverage TEXT NOT NULL, latest TEXT NOT NULL
);
CREATE INDEX priority ON alerts(state,level DESC,last_seen DESC);
CREATE TABLE alert_events (
 event_id TEXT PRIMARY KEY, alert_id TEXT NOT NULL, occurrence INTEGER NOT NULL, kind TEXT NOT NULL,
 recorded INTEGER NOT NULL, rule TEXT NOT NULL, resource TEXT NOT NULL, producer TEXT NOT NULL,
 level INTEGER NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL, last_seen TEXT NOT NULL,
 run TEXT NOT NULL, head TEXT NOT NULL, tree TEXT NOT NULL, policy TEXT NOT NULL, coverage TEXT NOT NULL
);
CREATE INDEX chronology ON alert_events(recorded DESC);
CREATE TABLE notification_deliveries (
 event_id TEXT PRIMARY KEY REFERENCES alert_events(event_id), adapter TEXT NOT NULL,
 status TEXT NOT NULL, attempts INTEGER DEFAULT 0, token TEXT, changed INTEGER NOT NULL,
 due INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE INDEX pending ON notification_deliveries(status,due);
CREATE INDEX attempts ON notification_deliveries(token);
"""


@contextmanager
def child_fd(parent, name, flags):
    # These mutable private files must never become producer proof members.
    before = os.stat(name, dir_fd=parent, follow_symlinks=False)
    if not (stat.S_ISDIR(before.st_mode) if flags == DIR_FLAGS else stat.S_ISREG(before.st_mode)):
        raise ValueError("WATCH_UNSAFE")
    child = os.open(name, flags, dir_fd=parent)
    try:
        same_mount(child, parent)
        require_private(child)
        if not os.path.samestat(before, os.fstat(child)):
            raise ValueError("WATCH_UNSAFE")
        yield child
    finally:
        os.close(child)


def files(fd):
    require_private(fd)
    info = None
    with os.scandir(fd) as entries:
        for entry in entries:
            if entry.name not in {NAME, NAME + "-journal"}:
                raise ValueError("WATCH_UNSAFE")
            with child_fd(fd, entry.name, FILE_FLAGS) as member:
                st = os.fstat(member)
                if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.geteuid()
                        or stat.S_IMODE(st.st_mode) != 0o600 or st.st_dev != os.fstat(fd).st_dev
                        or st.st_size > (LIMIT if entry.name == NAME else JOURNAL)):
                    raise ValueError("WATCH_UNSAFE")
                if entry.name != NAME:
                    # No adoption, SQLite automatic rollback or blind deletion on a hot journal.
                    raise ValueError("WATCH_INTERRUPTED")
                info = st
    return info


def verify(db):
    def pragma(key):
        return db.execute("PRAGMA " + key).fetchone()[0]
    expected = {s.strip() for s in SCHEMA.split(";") if s.strip()}
    actual = {r[0] for r in db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL LIMIT 16")}
    if (pragma("application_id") != APP or pragma("user_version") != 1 or pragma("page_size") != 4096
            or pragma("page_count") > LIMIT // 4096 or pragma("journal_mode") != "delete"
            or actual != expected or pragma("quick_check(1)") != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()):
        raise ValueError("WATCH_CORRUPT")
    bounds(db)


def bounds(db):
    for table, limit in (("alerts", 2 * ACTIVE), ("alert_events", EVENTS),
                         ("notification_deliveries", DELIVERIES), ("alerts WHERE state='open'", ACTIVE)):
        if db.execute("SELECT count(*) FROM " + table).fetchone()[0] > limit:
            raise ValueError("WATCH_CAPACITY")


@contextmanager
def connection(fd, workspace, *, write=False, create=False):
    with lock(fd, shared=not write, timeout=0.08):
        original = files(fd)
        if original is None and not create:
            raise ValueError("WATCH_INTERRUPTED")
        if original is None:
            handle = os.open(NAME, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600, dir_fd=fd)
            os.close(handle)
            os.fsync(fd)
        before = files(fd)
        if not before or (original and not before.st_size):
            raise ValueError("WATCH_CORRUPT")
        uri = f"file:/proc/self/fd/{fd}/{NAME}?mode=" + ("rw" if write else "ro")
        db = sqlite3.connect(uri, uri=True, timeout=0.05, isolation_level=None)
        try:
            end = time.monotonic() + 0.45
            db.set_progress_handler(lambda: int(time.monotonic() >= end), 500)
            db.row_factory = sqlite3.Row
            db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 16384)
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA cache_size=-512")
            if write:
                db.execute("PRAGMA synchronous=FULL")
                if original is None:
                    db.execute("PRAGMA page_size=4096")
                    db.execute("PRAGMA journal_mode=DELETE")
                db.execute("PRAGMA max_page_count=1024")
            else:
                db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if original is None:
                for sql in SCHEMA.split(";"):
                    if sql.strip():
                        db.execute(sql)
                db.execute(f"PRAGMA application_id={APP}")
                db.execute("PRAGMA user_version=1")
                db.execute("INSERT INTO control(id,workspace,config) VALUES(1,?,?)",
                           (workspace, p.canonical(DEFAULT).decode()))
            verify(db)
            current = db.execute("SELECT * FROM control").fetchone()
            from storage_watch import HEX
            if (not current or not HEX.fullmatch(current["workspace"]) or (workspace and current["workspace"] != workspace)
                    or (current["run"] is not None and (not HEX.fullmatch(current["binding"])
                        or p.utc(current["observed"]) != current["observed"]))):
                raise ValueError("WATCH_UNSAFE")
            settings(db)
            yield db
            if write:
                bounds(db)
            latest = os.stat(NAME, dir_fd=fd, follow_symlinks=False)
            if not os.path.samestat(before, latest) or latest.st_nlink != 1:
                raise ValueError("WATCH_UNSAFE")
            db.commit()
            if write:
                files(fd)
                os.fsync(fd)
        finally:
            db.close()


# A directory stamp may be requested for many absent namespaces during one
# R01 pass. Reuse only a successful check of the very same unchanged inode.
_last_verified = None


def validate_child(parent):
    global _last_verified
    with child_fd(parent, CHILD, DIR_FLAGS) as fd:
        before = stat_key(os.fstat(fd))
        info = files(fd)
        if not info:
            return False
        key = (identity(parent), identity(fd), before, stat_key(info))
        if key != _last_verified:
            with connection(fd, None):
                pass
        if (before != stat_key(os.fstat(fd)) or stat_key(info) != stat_key(files(fd))
                or not os.path.samestat(os.fstat(fd), os.stat(CHILD, dir_fd=parent, follow_symlinks=False))):
            return False
        _last_verified = key
        return True


@contextmanager
def store(root, *, write=False, create=False, expected=None):
    from dev_storage_adapters import LocalObservation
    from dev_storage_authority import reject_tracked, workspace_identity
    from dev_storage_observation import budget
    root = Path(root).absolute()
    LocalObservation(root)
    with absolute_dir(root) as repo, ExitStack() as stack:
        workspace = workspace_identity(root, repo)
        if expected and workspace != expected:
            raise ValueError("WATCH_UNSAFE")
        if write:
            with budget(time.monotonic() + 0.7):
                reject_tracked(root / DIRECTORY)
        try:
            fd = stack.enter_context(relative_dir(repo, DIRECTORY, create=create))
        except FileNotFoundError:
            if create or write:
                raise ValueError("WATCH_MISSING")
            yield None
            return
        try:
            with connection(fd, workspace, write=write, create=create) as db:
                yield db
                with relative_dir(repo, DIRECTORY) as current, absolute_dir(root) as parent:
                    if identity(current) != identity(fd) or identity(parent) != identity(repo):
                        raise ValueError("WATCH_UNSAFE")
        except p.PolicyError as exc:
            raise ValueError("WATCH_BUSY" if str(exc) == "P3_LOCK_BUSY" else "WATCH_UNSAFE") from exc
        except sqlite3.Error as exc:
            code = getattr(exc, "sqlite_errorcode", 0) & 255
            raise ValueError({sqlite3.SQLITE_FULL: "WATCH_CAPACITY", sqlite3.SQLITE_BUSY: "WATCH_BUSY",
                              sqlite3.SQLITE_LOCKED: "WATCH_BUSY", sqlite3.SQLITE_INTERRUPT: "WATCH_BUSY"
                              }.get(code, "WATCH_CORRUPT")) from exc


def settings(db):
    if db is None:
        return DEFAULT.copy()
    value = p.decode(db.execute("SELECT config FROM control").fetchone()[0].encode())
    validate_config(value)
    return value


def validate_config(v):
    from storage_watch import HEX
    if (not isinstance(v, dict) or set(v) != set(DEFAULT)
            or any(type(v[k]) is not type(default) for k, default in DEFAULT.items())
            or v["adapter"] not in {"off", "linux", "windows", "macos"}
            or v["minimum"] not in {1, 2} or not 60 <= v["cooldown"] <= DAY or not 1 <= v["attempts"] <= 3
            or (v["adapter"] in {"windows", "macos"} and (
                not HEX.fullmatch(v["digest"]) or not 1 <= len(v["helper"]) <= 512
                or not v["helper"].isprintable()))
            or (v["adapter"] in {"linux", "off"} and (v["helper"] or v["digest"]))):
        raise ValueError("WATCH_CONFIG_INVALID")


def configure(root, config):
    validate_config(config)
    with store(root, write=True, create=True) as db:
        db.execute("UPDATE control SET config=?", (p.canonical(config).decode(),))
        db.execute("""UPDATE notification_deliveries SET status='cancelled',changed=?
                      WHERE status IN ('pending','deferred')""", (int(time.time()),))


def retain(db, now):
    cutoff = now - 30 * DAY
    db.execute(f"""DELETE FROM notification_deliveries WHERE status NOT IN {PROTECTED}
        AND (changed < ? OR event_id IN (SELECT event_id FROM notification_deliveries
        WHERE status NOT IN {PROTECTED} ORDER BY changed DESC,event_id LIMIT -1 OFFSET
        max(0, ? - (SELECT count(*) FROM notification_deliveries WHERE status IN {PROTECTED}))))""", (cutoff, DELIVERIES))
    db.execute("""WITH pinned AS (SELECT event_id FROM notification_deliveries
                    UNION SELECT latest FROM alerts WHERE state='open')
        DELETE FROM alert_events WHERE event_id NOT IN pinned
        AND (recorded < ? OR event_id IN (SELECT event_id FROM alert_events WHERE event_id NOT IN pinned
        ORDER BY recorded DESC,rowid DESC LIMIT -1 OFFSET max(0, ? - (SELECT count(*) FROM pinned))))""",
               (cutoff, EVENTS))
    db.execute("""DELETE FROM alerts WHERE state='resolved' AND
        (last_seen < ? OR fingerprint IN (SELECT fingerprint FROM alerts WHERE state='resolved'
        ORDER BY last_seen DESC,fingerprint LIMIT -1 OFFSET ?))""",
               (p.utc(datetime.fromtimestamp(cutoff, timezone.utc).isoformat()), ACTIVE))
    bounds(db)


def event(db, alert, kind, config, now):
    eid = p.digest([alert["alert_id"], kind, alert["run"], alert["level"]])
    db.execute("""INSERT INTO alert_events SELECT ?,alert_id,occurrence,?,?,rule,resource,producer,
                  level,state,reason,last_seen,run,head,tree,policy,coverage FROM alerts WHERE alert_id=?""",
               (eid, kind, now, alert["alert_id"]))
    if kind == "acknowledgement":
        return
    db.execute("UPDATE alerts SET latest=? WHERE alert_id=?", (eid, alert["alert_id"]))
    db.execute("""UPDATE notification_deliveries SET status='superseded',changed=?
                  WHERE status IN ('pending','deferred') AND event_id IN
                  (SELECT event_id FROM alert_events WHERE alert_id=?)""", (now, alert["alert_id"]))
    if (config["adapter"] != "off" and alert["level"] >= config["minimum"]
            and (kind != "resolution" or config["recovery"])):
        last = db.execute("SELECT last_sent FROM control").fetchone()[0]
        due = now if alert["level"] == CRITICAL and kind != "resolution" else max(now, last + config["cooldown"])
        db.execute("""INSERT INTO notification_deliveries(event_id,adapter,status,changed,due,expires)
                      VALUES(?,?,'pending',?,?,?)""", (eid, config["adapter"], now, due, now + DAY))


def acknowledge(root, alert_id):
    with store(root, write=True) as db:
        row = db.execute("SELECT * FROM alerts WHERE alert_id=? AND state='open'", (alert_id,)).fetchone()
        if not row:
            raise ValueError("WATCH_SELECTION_INVALID")
        if row["ack"]:
            return "already_acknowledged"
        now = int(time.time())
        db.execute("UPDATE alerts SET ack=? WHERE alert_id=?", (now_utc(), alert_id))
        event(db, row, "acknowledgement", settings(db), now)
        db.execute("""UPDATE notification_deliveries SET status='cancelled',changed=?
                      WHERE event_id=? AND status IN ('pending','deferred')""", (now, row["latest"]))
        retain(db, now)
    return "acknowledged"


def record(root, row, evaluate):
    now = int(time.time())
    with store(root, write=True, create=True, expected=row["workspace"]) as db:
        previous = db.execute("SELECT * FROM control").fetchone()
        observed, run = row["observed_at"], row["run_id"]
        if (previous["run"] == run or previous["observed"] and
                p.instant(previous["observed"]) >= p.instant(observed)
                or db.execute("SELECT 1 FROM alert_events WHERE run=? LIMIT 1", (run,)).fetchone()):
            return "duplicate"
        config = settings(db)
        scope = binding(row)
        db.execute("UPDATE alerts SET uncertain=1 WHERE state='open'")
        lost = False
        for fact in evaluate(previous):
            key = fact.fingerprint(row["workspace"])
            old = db.execute("SELECT * FROM alerts WHERE fingerprint=?", (key,)).fetchone()
            action = transition(old, fact, old is not None and old["binding"] == scope)
            if action in {"silent", "uncertain"}:
                continue
            lost |= fact.rule == "coverage" and fact.level == WARNING
            opening = action in {"open", "recurrence"}
            occurrence = (old["occurrence"] if old else 0) + int(opening)
            aid = p.digest([key, run]) if opening else old["alert_id"]
            level = fact.level if opening else max(old["level"], fact.level)
            state = "resolved" if action == "resolution" else "open"
            ack = None if opening or action == "escalation" else old["ack"]
            db.execute("""INSERT OR REPLACE INTO alerts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (key, aid, occurrence, fact.rule, fact.resource, fact.producer, level, state,
                        observed if opening else old["first_seen"], observed, ack, 0, scope, fact.reason,
                        fact.value, fact.target, run, row["source"]["head"], row["source"]["tree"],
                        row["policy_digest"], row["coverage"], "" if opening else old["latest"]))
            if action != "refresh":
                event(db, dict(alert_id=aid, run=run, level=level), action, config, now)
        db.execute("UPDATE control SET binding=?,observed=?,run=?,complete=?,lost=?",
                   (scope, observed, run, int(row["managed_bytes"] is not None), int(lost)))
        retain(db, now)
        return "recorded" if config["adapter"] != "off" else "cli_only"
