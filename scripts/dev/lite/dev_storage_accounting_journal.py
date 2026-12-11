"""Protected durable journal for P4 accounting authorities.

The case executor never opens this journal.  An accounting authority process
owns the file and exposes only the authenticated transport operations in
``dev_storage_accounting_transport``.  SQLite is used here as a small, local
durable state machine: every transition is committed in an IMMEDIATE
transaction, messages are hash-linked, and exact retries are idempotent while
conflicting retries are rejected.

This journal is a development/qualification implementation.  It provides
process and filesystem separation when the authority service is run by a
separate owner, but it does not by itself create operational trust.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from datetime import timedelta
import json
import os
from pathlib import Path
import re
import sqlite3
import stat

import dev_storage_policy as p


JOURNAL_VERSION = "pocketlab-lite.p4-accounting-journal/v1"
STATES = frozenset({
    "requested", "reserved", "begun", "executing", "interrupted",
    "recovering", "finalizing", "completed", "aborted", "recovery_required",
    "expired", "revoked",
})
TRANSITIONS = {
    "requested": {"reserved", "aborted", "expired", "revoked"},
    "reserved": {"begun", "aborted", "expired", "revoked"},
    "begun": {"executing", "interrupted", "recovering", "finalizing", "aborted", "expired", "revoked"},
    "executing": {"interrupted", "recovering", "finalizing", "aborted", "expired", "revoked"},
    "interrupted": {"recovering", "aborted", "expired", "revoked"},
    "recovering": {"executing", "interrupted", "finalizing", "aborted", "expired", "revoked"},
    "finalizing": {"completed", "interrupted", "recovering", "aborted", "expired", "revoked"},
    "completed": set(),
    "aborted": set(),
    "recovery_required": {"recovering", "aborted", "expired", "revoked"},
    "expired": set(),
    "revoked": set(),
}
HEX64 = re.compile(r"^[a-f0-9]{64}$")
HEX32 = re.compile(r"^[a-f0-9]{32}$")
MAX_RECORD = 256 * 1024
MAX_TRANSACTIONS = 4096
MANAGED_JOURNAL_VERSION = "pocketlab-lite.p4-standard-reservation-journal/v1"
MANAGED_STATES = frozenset({
    "reserved", "executing", "interrupted", "recovering", "completed",
    "aborted", "expired", "released",
})


class JournalError(p.PolicyError):
    """Sanitized durable-journal failure."""


def _fail(reason: str):
    raise JournalError("P4_ACCOUNTING_JOURNAL_" + reason)


def _json(value):
    raw = p.canonical(value)
    if len(raw) > MAX_RECORD:
        _fail("RECORD_LIMIT")
    return raw.decode("ascii")


def _decode(raw):
    try:
        value = p.decode(raw.encode("ascii"))
    except (UnicodeError, ValueError, TypeError) as exc:
        raise JournalError("P4_ACCOUNTING_JOURNAL_RECORD_INVALID") from exc
    return value


def _regular_private(path: Path, *, create=False):
    if not path.is_absolute() or path == Path("/"):
        _fail("PATH_INVALID")
    parent = path.parent
    if not parent.is_dir() or parent.is_symlink():
        _fail("PARENT_INVALID")
    if parent.stat().st_mode & 0o077:
        _fail("PARENT_NOT_PRIVATE")
    if create and not path.exists():
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        try:
            fd = os.open(path, flags, 0o600)
        except OSError as exc:
            raise JournalError("P4_ACCOUNTING_JOURNAL_CREATE_FAILED") from exc
        os.close(fd)
    try:
        info = path.lstat()
    except OSError as exc:
        raise JournalError("P4_ACCOUNTING_JOURNAL_MISSING") from exc
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        _fail("FILE_INVALID")
    if info.st_mode & 0o077:
        _fail("FILE_NOT_PRIVATE")
    return path


class ManagedReservationJournal:
    """Durable application-level reservations for the Standard profile.

    This deliberately reuses the accounting journal's protected SQLite
    conventions without pretending to be an authority-owned quota journal.
    It serializes Pocket Lab-managed admissions and preserves unresolved
    reservations across process restart; external writers remain outside its
    guarantee.
    """

    def __init__(self, path):
        self.path = _regular_private(Path(path), create=True)
        try:
            self.db = sqlite3.connect(
                self.path, timeout=5.0, isolation_level=None,
                check_same_thread=False)
            self.db.execute("PRAGMA busy_timeout=5000")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS managed_metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS managed_reservations ("
                "reservation_id TEXT PRIMARY KEY, state TEXT NOT NULL, binding_digest TEXT NOT NULL, "
                "binding TEXT NOT NULL, boundaries TEXT NOT NULL, expires_at TEXT NOT NULL, "
                "terminal TEXT, reason TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
            self.db.execute(
                "CREATE INDEX IF NOT EXISTS managed_reservations_state "
                "ON managed_reservations(state)")
            identity = {"schema_version": MANAGED_JOURNAL_VERSION, "profile": "standard"}
            row = self.db.execute(
                "SELECT value FROM managed_metadata WHERE name='identity'").fetchone()
            if row is None:
                self.db.execute("INSERT INTO managed_metadata(name,value) VALUES('identity',?)",
                                (_json(identity),))
            elif _decode(row[0]) != identity:
                _fail("MANAGED_IDENTITY_CHANGED")
        except sqlite3.Error as exc:
            raise JournalError("P4_ACCOUNTING_JOURNAL_MANAGED_OPEN_FAILED") from exc
        os.chmod(self.path, 0o600)

    def close(self):
        if getattr(self, "db", None) is not None:
            self.db.close()
            self.db = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @contextmanager
    def _write(self):
        try:
            self.db.execute("BEGIN IMMEDIATE")
            yield
            self.db.execute("COMMIT")
        except Exception:
            try:
                self.db.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise

    @staticmethod
    def _now():
        return p.utc(datetime.now(timezone.utc).isoformat())

    def _row(self, reservation_id):
        if not HEX32.fullmatch(reservation_id or ""):
            _fail("MANAGED_RESERVATION_ID_INVALID")
        row = self.db.execute(
            "SELECT reservation_id,state,binding_digest,binding,boundaries,expires_at,terminal,reason,created_at,updated_at "
            "FROM managed_reservations WHERE reservation_id=?", (reservation_id,)).fetchone()
        if row is None:
            _fail("MANAGED_RESERVATION_MISSING")
        keys = ("reservation_id", "state", "binding_digest", "binding", "boundaries",
                "expires_at", "terminal", "reason", "created_at", "updated_at")
        result = dict(zip(keys, row))
        for field in ("binding", "boundaries", "terminal"):
            if result[field] is not None:
                result[field] = _decode(result[field])
        return result

    @staticmethod
    def _validate_boundaries(boundaries):
        if not isinstance(boundaries, list) or not boundaries:
            _fail("MANAGED_BOUNDARIES_INVALID")
        seen = set()
        cleaned = []
        for row in boundaries:
            if not isinstance(row, dict):
                _fail("MANAGED_BOUNDARIES_INVALID")
            required = ("filesystem_identity", "free_bytes", "free_inodes",
                        "protected_free_bytes", "protected_free_inodes",
                        "required_bytes", "required_inodes")
            if set(row) != set(required) and set(row) != set(required) | {"path_digest", "root_identity"}:
                _fail("MANAGED_BOUNDARIES_INVALID")
            filesystem = row.get("filesystem_identity")
            if not HEX64.fullmatch(filesystem or "") or filesystem in seen:
                _fail("MANAGED_BOUNDARIES_INVALID")
            seen.add(filesystem)
            if any(type(row[key]) is not int or row[key] < 0 for key in required[1:]):
                _fail("MANAGED_BOUNDARIES_INVALID")
            if row["required_bytes"] <= 0 or row["required_inodes"] <= 0:
                _fail("MANAGED_BOUNDARIES_INVALID")
            cleaned.append(dict(row))
        return sorted(cleaned, key=lambda item: item["filesystem_identity"])

    def _active_rows(self):
        rows = self.db.execute(
            "SELECT reservation_id,state,boundaries FROM managed_reservations "
            "WHERE state IN ('reserved','executing','interrupted','recovering')").fetchall()
        return [(row[0], row[1], _decode(row[2])) for row in rows]

    def adopt_recovery(self, binding):
        """Adopt the one interrupted reservation for an exact recovery.

        Standard recovery continues the reservation created for the original
        lifecycle operation. It must not create a second reservation and
        leave the original one stranded after P3 has reconciled the effect.
        Boundary samples are intentionally excluded from the match because a
        recovery evidence directory may be a different disposable path; the
        identity and policy fields remain exact.
        """
        if not isinstance(binding, dict):
            _fail("MANAGED_RECOVERY_BINDING_INVALID")
        keys = (
            "case_id", "qualification_run_id", "executor_id", "source_head",
            "source_tree", "workspace", "producer_id", "artifact_class",
            "producer_profile", "assurance_profile", "assurance_classification",
            "operation", "filesystem_identities")
        if any(key not in binding for key in keys):
            _fail("MANAGED_RECOVERY_BINDING_INVALID")
        with self._write():
            rows = self.db.execute(
                "SELECT reservation_id,state,binding FROM managed_reservations "
                "WHERE state IN ('interrupted','recovering')").fetchall()
            matches = []
            for reservation_id, state, raw_binding in rows:
                candidate = _decode(raw_binding)
                if all(candidate.get(key) == binding[key] for key in keys):
                    matches.append((reservation_id, state))
            if len(matches) != 1:
                _fail("MANAGED_RECOVERY_RESERVATION_NOT_UNIQUE")
            reservation_id, state = matches[0]
            if state == "interrupted":
                self.db.execute(
                    "UPDATE managed_reservations SET state='recovering',reason=?,updated_at=? "
                    "WHERE reservation_id=? AND state='interrupted'",
                    ("recovery-adopted", self._now(), reservation_id))
        return self._row(reservation_id)

    def _outstanding(self, filesystem_identity):
        bytes_used = inodes_used = 0
        for _, _, boundaries in self._active_rows():
            for row in boundaries:
                if row["filesystem_identity"] == filesystem_identity:
                    bytes_used += row["required_bytes"]
                    inodes_used += row["required_inodes"]
        return bytes_used, inodes_used

    def reserve(self, *, reservation_id, binding, boundaries, expires_at, at=None):
        if not HEX32.fullmatch(reservation_id or "") or not isinstance(binding, dict):
            _fail("MANAGED_RESERVATION_INVALID")
        if binding.get("assurance_profile") != "standard":
            _fail("MANAGED_PROFILE_INVALID")
        cleaned = self._validate_boundaries(boundaries)
        binding_digest = p.digest(binding)
        now = at or self._now()
        if p.instant(expires_at) <= p.instant(now):
            _fail("MANAGED_RESERVATION_EXPIRED")
        with self._write():
            existing = self.db.execute(
                "SELECT state,binding_digest,binding,boundaries,expires_at FROM managed_reservations "
                "WHERE reservation_id=?", (reservation_id,)).fetchone()
            if existing:
                if (existing[1] != binding_digest or _decode(existing[2]) != binding
                        or _decode(existing[3]) != cleaned or existing[4] != expires_at):
                    _fail("MANAGED_RESERVATION_CONFLICT")
                return self._row(reservation_id)
            for boundary in cleaned:
                outstanding_bytes, outstanding_inodes = self._outstanding(
                    boundary["filesystem_identity"])
                from dev_storage_accounting_enforcement import standard_admission
                standard_admission(
                    [boundary], required_bytes=boundary["required_bytes"],
                    required_inodes=boundary["required_inodes"],
                    protected_free_bytes=boundary["protected_free_bytes"],
                    protected_free_inodes=boundary["protected_free_inodes"],
                    outstanding_bytes=outstanding_bytes,
                    outstanding_inodes=outstanding_inodes)
            count = self.db.execute("SELECT COUNT(*) FROM managed_reservations").fetchone()[0]
            if count >= MAX_TRANSACTIONS:
                _fail("MANAGED_RETENTION_LIMIT")
            self.db.execute(
                "INSERT INTO managed_reservations(reservation_id,state,binding_digest,binding,boundaries,"
                "expires_at,terminal,reason,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (reservation_id, "reserved", binding_digest, _json(binding), _json(cleaned),
                 expires_at, None, None, now, now))
        return self._row(reservation_id)

    def transition(self, reservation_id, state, *, reason=None, at=None):
        if state not in MANAGED_STATES:
            _fail("MANAGED_STATE_INVALID")
        now = at or self._now()
        transitions = {
            "reserved": {"executing", "aborted", "expired"},
            "executing": {"interrupted", "recovering", "completed", "aborted", "expired"},
            "interrupted": {"recovering", "aborted", "expired"},
            "recovering": {"executing", "interrupted", "completed", "aborted", "expired"},
            "completed": {"released"}, "aborted": {"released"},
            "expired": {"released"}, "released": set(),
        }
        with self._write():
            row = self._row(reservation_id)
            if state == row["state"]:
                return row
            if state not in transitions.get(row["state"], set()):
                _fail("MANAGED_STATE_CONFLICT")
            self.db.execute(
                "UPDATE managed_reservations SET state=?,reason=?,updated_at=? "
                "WHERE reservation_id=? AND state=?",
                (state, reason, now, reservation_id, row["state"]))
        return self._row(reservation_id)

    def complete(self, reservation_id, terminal):
        if not isinstance(terminal, dict):
            _fail("MANAGED_TERMINAL_INVALID")
        terminal_json = _json(terminal)
        with self._write():
            row = self._row(reservation_id)
            if row["state"] == "completed":
                if row["terminal"] != terminal:
                    _fail("MANAGED_TERMINAL_CONFLICT")
                return row
            if row["state"] not in {"executing", "recovering"}:
                _fail("MANAGED_TERMINAL_STATE_INVALID")
            self.db.execute(
                "UPDATE managed_reservations SET state='completed',terminal=?,updated_at=? WHERE reservation_id=?",
                (terminal_json, self._now(), reservation_id))
        return self._row(reservation_id)

    def get(self, reservation_id):
        row = self._row(reservation_id)
        if (p.instant(row["expires_at"]) < p.instant(self._now())
                and row["state"] in {"reserved", "executing", "interrupted", "recovering"}):
            return self.transition(reservation_id, "expired", reason="reservation-expired")
        return row

    def release(self, reservation_id):
        row = self._row(reservation_id)
        if row["state"] == "released":
            return row
        if row["state"] not in {"completed", "aborted", "expired"}:
            _fail("MANAGED_RELEASE_UNSAFE")
        return self.transition(reservation_id, "released", reason="verified-terminal")

    def integrity(self):
        result = self.db.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            _fail("MANAGED_INTEGRITY_FAILED")
        return {"journal_version": MANAGED_JOURNAL_VERSION, "integrity": result}

    @staticmethod
    def read_only_status(path):
        """Read the managed journal without opening a write-capable handle.

        Qualification replay and evidence archival must not advance SQLite
        state merely by inspecting it.  The normal constructor is retained
        for the mutating reservation path; this helper uses SQLite's read-only
        URI mode and reports every current-run state for fail-closed replay.
        """
        path = Path(path)
        _regular_private(path)
        uri = "file:" + str(path).replace("%", "%25").replace("?", "%3f") + "?mode=ro"
        try:
            db = sqlite3.connect(uri, uri=True, timeout=5.0,
                                 isolation_level=None)
            db.execute("PRAGMA query_only=ON")
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                _fail("MANAGED_INTEGRITY_FAILED")
            rows = db.execute(
                "SELECT reservation_id,state,binding_digest,terminal "
                "FROM managed_reservations ORDER BY reservation_id").fetchall()
            db.close()
        except sqlite3.Error as exc:
            raise JournalError("P4_ACCOUNTING_JOURNAL_MANAGED_READ_FAILED") from exc
        states = {state: 0 for state in MANAGED_STATES}
        reservations = []
        for reservation_id, state, binding_digest, terminal in rows:
            if state not in states:
                _fail("MANAGED_STATE_INVALID")
            states[state] += 1
            reservations.append({
                "reservation_id": reservation_id,
                "state": state,
                "binding_digest": binding_digest,
                "terminal_digest": p.digest(_decode(terminal)) if terminal is not None else None,
            })
        active = [row for row in reservations if row["state"] in {
            "reserved", "executing", "interrupted", "recovering"}]
        return {"journal_version": MANAGED_JOURNAL_VERSION,
                "integrity": integrity, "count": len(reservations),
                "states": states, "active": active, "reservations": reservations}


class Journal:
    """A single-authority SQLite state machine with exact replay semantics."""

    def __init__(self, path, *, authority_id, authority_type, key_id):
        self.path = _regular_private(Path(path), create=True)
        if not isinstance(authority_id, str) or not authority_id:
            _fail("AUTHORITY_INVALID")
        if authority_type not in {"physical_backing", "service_resource"}:
            _fail("AUTHORITY_TYPE_INVALID")
        if not HEX64.fullmatch(key_id or ""):
            _fail("KEY_INVALID")
        self.authority_id = authority_id
        self.authority_type = authority_type
        self.key_id = key_id
        try:
            self.db = sqlite3.connect(
                self.path, timeout=5.0, isolation_level=None,
                check_same_thread=False)
            self.db.execute("PRAGMA busy_timeout=5000")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA foreign_keys=ON")
            self._initialize()
        except sqlite3.Error as exc:
            raise JournalError("P4_ACCOUNTING_JOURNAL_OPEN_FAILED") from exc
        os.chmod(self.path, 0o600)

    def close(self):
        if getattr(self, "db", None) is not None:
            self.db.close()
            self.db = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _initialize(self):
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS metadata (
                name TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                state TEXT NOT NULL,
                binding_digest TEXT NOT NULL,
                begin_binding TEXT NOT NULL,
                final_binding TEXT,
                reservation TEXT NOT NULL,
                generation_reservation_id TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                chain_digest TEXT,
                terminal_digest TEXT,
                terminal_record TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                transaction_id TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                phase TEXT NOT NULL,
                digest TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (transaction_id, sequence),
                UNIQUE (transaction_id, digest),
                FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id)
            );
            CREATE TABLE IF NOT EXISTS requests (
                request_id TEXT PRIMARY KEY,
                nonce TEXT NOT NULL UNIQUE,
                request_digest TEXT NOT NULL,
                response TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS messages_digest ON messages(digest);
            """)
        rows = dict(self.db.execute("SELECT name, value FROM metadata"))
        identity = {
            "schema_version": JOURNAL_VERSION,
            "authority_id": self.authority_id,
            "authority_type": self.authority_type,
            "key_id": self.key_id,
        }
        if not rows:
            self.db.execute("INSERT INTO metadata(name, value) VALUES('identity', ?)",
                            (_json(identity),))
        else:
            try:
                old = _decode(rows["identity"])
            except KeyError:
                _fail("IDENTITY_MISSING")
            if old != identity:
                _fail("IDENTITY_CHANGED")

    @contextmanager
    def _write(self):
        try:
            self.db.execute("BEGIN IMMEDIATE")
            yield
            self.db.execute("COMMIT")
        except Exception:
            try:
                self.db.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise

    @staticmethod
    def _now():
        return p.utc(datetime.now(timezone.utc).isoformat())

    def _row(self, transaction_id):
        if not HEX64.fullmatch(transaction_id or ""):
            _fail("TRANSACTION_ID_INVALID")
        row = self.db.execute(
            "SELECT transaction_id,state,binding_digest,begin_binding,final_binding,reservation,"
            "generation_reservation_id,expires_at,sequence,chain_digest,terminal_digest,terminal_record,"
            "created_at,updated_at FROM transactions WHERE transaction_id=?", (transaction_id,)
        ).fetchone()
        if row is None:
            _fail("TRANSACTION_MISSING")
        keys = ("transaction_id", "state", "binding_digest", "begin_binding", "final_binding",
                "reservation", "generation_reservation_id", "expires_at", "sequence",
                "chain_digest", "terminal_digest", "terminal_record", "created_at", "updated_at")
        result = dict(zip(keys, row))
        for field in ("begin_binding", "final_binding", "reservation", "terminal_record"):
            if result[field] is not None:
                result[field] = _decode(result[field])
        return result

    def record_request(self, request_id, nonce, request_body, response):
        """Persist an authenticated request before returning its response."""
        if not HEX64.fullmatch(request_id or "") or not HEX64.fullmatch(nonce or ""):
            _fail("REQUEST_ID_INVALID")
        request_digest = p.digest(request_body)
        response_json = _json(response)
        with self._write():
            existing = self.db.execute(
                "SELECT nonce,request_digest,response FROM requests WHERE request_id=?",
                (request_id,)).fetchone()
            if existing:
                if existing[0] != nonce or existing[1] != request_digest:
                    _fail("REQUEST_CONFLICT")
                return _decode(existing[2])
            existing_nonce = self.db.execute(
                "SELECT request_id FROM requests WHERE nonce=?", (nonce,)).fetchone()
            if existing_nonce:
                _fail("REQUEST_REPLAY")
            count = self.db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
            if count >= MAX_TRANSACTIONS * 4:
                _fail("REQUEST_RETENTION_LIMIT")
            self.db.execute(
                "INSERT INTO requests(request_id,nonce,request_digest,response,created_at) VALUES(?,?,?,?,?)",
                (request_id, nonce, request_digest, response_json, self._now()))
        return response

    def lookup_request(self, request_id, nonce, request_body):
        """Return an exact persisted response without executing the request.

        This read is deliberately followed by the atomic insert in
        ``record_request``.  A concurrent first delivery may still win the
        insert race, but it cannot create a second journal response for the
        same request identity.
        """
        if not HEX64.fullmatch(request_id or "") or not HEX64.fullmatch(nonce or ""):
            _fail("REQUEST_ID_INVALID")
        request_digest = p.digest(request_body)
        row = self.db.execute(
            "SELECT nonce,request_digest,response FROM requests WHERE request_id=?",
            (request_id,)).fetchone()
        if row is None:
            nonce_row = self.db.execute(
                "SELECT request_id FROM requests WHERE nonce=?", (nonce,)).fetchone()
            if nonce_row is not None and nonce_row[0] != request_id:
                _fail("REQUEST_REPLAY")
            return None
        if row[0] != nonce or row[1] != request_digest:
            _fail("REQUEST_CONFLICT")
        return _decode(row[2])

    def reserve(self, *, transaction_id, binding, reservation,
                generation_reservation_id, expires_at, at=None):
        if not HEX64.fullmatch(transaction_id or "") or not HEX32.fullmatch(generation_reservation_id or ""):
            _fail("RESERVATION_ID_INVALID")
        if not isinstance(binding, dict) or not isinstance(reservation, dict):
            _fail("RESERVATION_INVALID")
        binding_digest = p.digest(binding)
        now = at or self._now()
        with self._write():
            existing = self.db.execute(
                "SELECT state,binding_digest,begin_binding,reservation,generation_reservation_id,expires_at "
                "FROM transactions WHERE transaction_id=?", (transaction_id,)).fetchone()
            if existing:
                if (existing[1] != binding_digest or _decode(existing[2]) != binding
                        or _decode(existing[3]) != reservation
                        or existing[4] != generation_reservation_id
                        or existing[5] != expires_at):
                    _fail("RESERVATION_CONFLICT")
                return self._row(transaction_id)
            if p.instant(expires_at) <= p.instant(now):
                _fail("RESERVATION_EXPIRED")
            count = self.db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            if count >= MAX_TRANSACTIONS:
                _fail("TRANSACTION_RETENTION_LIMIT")
            self.db.execute(
                "INSERT INTO transactions(transaction_id,state,binding_digest,begin_binding,final_binding,"
                "reservation,generation_reservation_id,expires_at,sequence,chain_digest,terminal_digest,"
                "terminal_record,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (transaction_id, "reserved", binding_digest, _json(binding), None,
                 _json(reservation), generation_reservation_id, expires_at, -1, None,
                 None, None, now, now))
        return self._row(transaction_id)

    def _transition(self, transaction_id, new_state, *, at=None, expected=None):
        if new_state not in STATES:
            _fail("STATE_INVALID")
        now = at or self._now()
        with self._write():
            row = self._row(transaction_id)
            old = row["state"]
            if expected is not None and old != expected:
                _fail("STATE_CONFLICT")
            if new_state != old and new_state not in TRANSITIONS.get(old, set()):
                _fail("STATE_TRANSITION_INVALID")
            if new_state == old:
                return row
            cursor = self.db.execute(
                "UPDATE transactions SET state=?,updated_at=? WHERE transaction_id=? AND state=?",
                (new_state, now, transaction_id, old))
            if cursor.rowcount != 1:
                _fail("STATE_CONFLICT")
        return self._row(transaction_id)

    def append_message(self, transaction_id, *, phase, body, state,
                       previous_digest=None, at=None, final_binding=None,
                       terminal_record=None):
        if phase not in {"begin", "recover", "finish", "generation"}:
            _fail("PHASE_INVALID")
        if not isinstance(body, dict):
            _fail("MESSAGE_INVALID")
        raw = _json(body)
        digest = p.digest(body)
        now = at or self._now()
        with self._write():
            row = self._row(transaction_id)
            if state not in STATES:
                _fail("STATE_INVALID")
            if state != row["state"] and state not in TRANSITIONS.get(row["state"], set()):
                _fail("STATE_TRANSITION_INVALID")
            sequence = row["sequence"] + 1
            if previous_digest != row["chain_digest"]:
                _fail("CHAIN_CHANGED")
            existing = self.db.execute(
                "SELECT digest,body FROM messages WHERE transaction_id=? AND sequence=?",
                (transaction_id, sequence)).fetchone()
            if existing:
                if existing[0] != digest or _decode(existing[1]) != body:
                    _fail("MESSAGE_CONFLICT")
                return self._row(transaction_id)
            self.db.execute(
                "INSERT INTO messages(transaction_id,sequence,phase,digest,body,created_at) VALUES(?,?,?,?,?,?)",
                (transaction_id, sequence, phase, digest, raw, now))
            self.db.execute(
                "UPDATE transactions SET state=?,sequence=?,chain_digest=?,final_binding=?,"
                "terminal_digest=?,terminal_record=?,updated_at=? WHERE transaction_id=?",
                (state, sequence, digest, _json(final_binding) if final_binding is not None else row["final_binding"],
                 digest if terminal_record is not None else row["terminal_digest"],
                 _json(terminal_record) if terminal_record is not None else row["terminal_record"],
                 now, transaction_id))
        return self._row(transaction_id)

    def transition(self, transaction_id, state, *, at=None):
        return self._transition(transaction_id, state, at=at)

    def get(self, transaction_id):
        row = self._row(transaction_id)
        if row["expires_at"] and p.instant(row["expires_at"]) < p.instant(self._now()):
            if row["state"] not in {"completed", "aborted", "expired", "revoked"}:
                try:
                    self._transition(transaction_id, "expired")
                except JournalError:
                    pass
                row = self._row(transaction_id)
        return row

    def messages(self, transaction_id):
        self._row(transaction_id)
        rows = self.db.execute(
            "SELECT sequence,phase,digest,body,created_at FROM messages "
            "WHERE transaction_id=? ORDER BY sequence", (transaction_id,)).fetchall()
        return [{"sequence": row[0], "phase": row[1], "digest": row[2],
                 "body": _decode(row[3]), "created_at": row[4]} for row in rows]

    def expire(self, *, at=None):
        now = at or self._now()
        expired = []
        with self._write():
            rows = self.db.execute(
                "SELECT transaction_id,state FROM transactions WHERE expires_at < ? "
                "AND state NOT IN ('completed','aborted','expired','revoked')", (now,)).fetchall()
            for transaction_id, state in rows:
                if "expired" not in TRANSITIONS.get(state, set()):
                    continue
                self.db.execute("UPDATE transactions SET state='expired',updated_at=? WHERE transaction_id=?",
                                (now, transaction_id))
                expired.append(transaction_id)
        return expired

    def integrity(self):
        try:
            result = self.db.execute("PRAGMA integrity_check").fetchone()[0]
        except sqlite3.Error as exc:
            raise JournalError("P4_ACCOUNTING_JOURNAL_INTEGRITY_UNAVAILABLE") from exc
        if result != "ok":
            _fail("INTEGRITY_FAILED")
        return {"journal_version": JOURNAL_VERSION, "integrity": result,
                "authority_id": self.authority_id, "authority_type": self.authority_type,
                "key_id": self.key_id}
