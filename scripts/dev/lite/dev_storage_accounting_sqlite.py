"""Private R01 SQLite convenience ledger, under the existing P5 lease.

The database is derived evidence, never ownership, activation, approval,
reservation, recovery or lifecycle state. A single transaction publishes
observations, descendant identities, coverage cursors and the latest P5 result.
The read path does not create a database, run migrations, or inspect payloads.
"""
from __future__ import annotations

from collections import OrderedDict, defaultdict
from contextlib import contextmanager
import os
import re
import sqlite3
import stat
import time
import uuid

import dev_storage_accounting as accounting
import dev_storage_adapters as adapters
import dev_storage_inventory as inv
import dev_storage_observation as observation
import dev_storage_policy as p
from dev_storage_fs import relative_dir, require_private, rename_noreplace

DIRECTORY = "accounting"
NAME = "ledger.sqlite3"
INVALID = "ledger.invalid"
VERSION = "pocketlab-lite.dev-storage-accounting-sqlite/v2"
APPLICATION_ID = 0x504C3501
SCHEMA_VERSION = 2
PAGE_SIZE = 4096
MAX_PAGES = 16384
MAX_DB_BYTES = PAGE_SIZE * MAX_PAGES
MAX_RECORDS = 8192
MAX_MEMBERS = 131072
MAX_ROW_BYTES = 4096
MAX_PUBLICATION = 4 * 1024**2
MAX_PROBE_CACHE = 4096
HEX = re.compile(r"^[a-f0-9]{64}$")
GEN = re.compile(r"^[a-f0-9]{32}$")

SCHEMA = """
CREATE TABLE ledger_generation (
    id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT NOT NULL,
    generation TEXT NOT NULL, publication TEXT, state BLOB,
    sequence INTEGER NOT NULL DEFAULT 0, reconcile_after TEXT
);
CREATE TABLE namespace_coverage (
    namespace TEXT PRIMARY KEY, generation TEXT NOT NULL, body BLOB NOT NULL
);
CREATE TABLE artifact_observation (
    namespace TEXT NOT NULL, artifact_key TEXT NOT NULL,
    metadata_path TEXT NOT NULL, logical_path TEXT NOT NULL,
    scope TEXT NOT NULL, body BLOB NOT NULL, proof_complete INTEGER NOT NULL,
    refresh INTEGER NOT NULL DEFAULT 0, sequence INTEGER NOT NULL,
    PRIMARY KEY(namespace,artifact_key)
);
CREATE INDEX artifact_by_metadata ON artifact_observation(namespace,metadata_path);
CREATE INDEX artifact_by_scope ON artifact_observation(namespace,scope);
CREATE INDEX artifact_refresh ON artifact_observation(refresh,sequence);
CREATE TABLE proof_group (group_id TEXT PRIMARY KEY);
CREATE TABLE proof_member (
    group_id TEXT NOT NULL REFERENCES proof_group(group_id) ON DELETE CASCADE,
    path TEXT NOT NULL, stamp TEXT NOT NULL, PRIMARY KEY(group_id,path)
);
CREATE TABLE artifact_proof (
    namespace TEXT NOT NULL, artifact_key TEXT NOT NULL,
    group_id TEXT NOT NULL REFERENCES proof_group(group_id),
    PRIMARY KEY(namespace,artifact_key,group_id),
    FOREIGN KEY(namespace,artifact_key) REFERENCES
      artifact_observation(namespace,artifact_key) ON DELETE CASCADE
);
CREATE INDEX artifact_proof_group ON artifact_proof(group_id);
CREATE TABLE allocation_identity (
    namespace TEXT NOT NULL, artifact_key TEXT NOT NULL,
    inode TEXT NOT NULL, allocated INTEGER NOT NULL CHECK(allocated>=0),
    member_path TEXT NOT NULL,
    PRIMARY KEY(namespace,artifact_key,inode),
    FOREIGN KEY(namespace,artifact_key) REFERENCES
      artifact_observation(namespace,artifact_key) ON DELETE CASCADE
);
CREATE INDEX allocation_inode ON allocation_identity(inode);
"""

OBJECTS = {
    ("table", name) for name in (
        "ledger_generation", "namespace_coverage", "artifact_observation",
        "proof_group", "proof_member", "artifact_proof", "allocation_identity")
} | {
    ("index", name) for name in (
        "artifact_by_metadata", "artifact_by_scope", "artifact_refresh",
        "artifact_proof_group", "allocation_inode")
}


class LedgerInvalid(p.PolicyError):
    pass


class LedgerCapacity(p.PolicyError):
    pass


def _invalid():
    return LedgerInvalid("P5_ACCOUNTING_LEDGER_INVALID")


def _safe_file(fd, name, *, limit=MAX_DB_BYTES + 2 * 1024**2):
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) & 0o077 or info.st_nlink != 1
            or info.st_dev != os.fstat(fd).st_dev or info.st_size > limit):
        raise p.PolicyError("P5_ACCOUNTING_STORAGE_UNSAFE")
    return info


def _directory_entries(fd):
    allowed = {NAME, NAME + "-journal", INVALID, INVALID + "-journal"}
    with os.scandir(fd) as entries:
        for index, entry in enumerate(entries):
            if index >= len(allowed) or entry.name not in allowed:
                raise p.PolicyError("P5_ACCOUNTING_STORAGE_UNSAFE")
            _safe_file(fd, entry.name)


def _connect(fd, *, write, deadline):
    _directory_entries(fd)
    old = _safe_file(fd, NAME)
    if old is None:
        if not write:
            return None
        if _safe_file(fd, NAME + "-journal") is not None:
            raise _invalid()
        handle = os.open(NAME, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=fd)
        os.close(handle)
        os.fsync(fd)
        old = _safe_file(fd, NAME)
    # The path is a fixed member of the already leased private directory.
    # No caller-controlled SQLite URI, ATTACH, extension or journal path.
    db = sqlite3.connect("file:/proc/self/fd/" + str(fd) + "/" + NAME +
                         ("?mode=rw" if write else "?mode=ro"),
                         uri=True, timeout=min(0.1, max(0.0, deadline - time.monotonic())))
    try:
        new = _safe_file(fd, NAME)
        if new is None or (old.st_dev, old.st_ino) != (new.st_dev, new.st_ino):
            raise p.PolicyError("P5_ACCOUNTING_STORAGE_CHANGED")
        _configure(db, deadline, write=write)
        if write and old.st_size == 0:
            _initialize(db)
        _verify_schema(db)
        return db
    except BaseException:
        db.close()
        raise


def _configure(db, deadline, *, write):
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA cache_size=-2048")
    db.execute("PRAGMA temp_store=MEMORY")
    db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
    if write:
        db.execute("PRAGMA synchronous=FULL")
    else:
        db.execute("PRAGMA query_only=ON")


def _initialize(db):
    db.execute("PRAGMA page_size=" + str(PAGE_SIZE))
    db.execute("PRAGMA journal_mode=DELETE")
    db.execute("PRAGMA max_page_count=" + str(MAX_PAGES))
    # executescript is used only for a newly created derived database.
    db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA +
                     "\nPRAGMA application_id=" + str(APPLICATION_ID) +
                     ";\nPRAGMA user_version=" + str(SCHEMA_VERSION) + ";\nCOMMIT;")


def _normalized_sql(value):
    return " ".join(value.rstrip(";").split())


def _verify_schema(db):
    if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION
            or db.execute("PRAGMA page_size").fetchone()[0] != PAGE_SIZE
            or db.execute("PRAGMA page_count").fetchone()[0] > MAX_PAGES
            or db.execute("PRAGMA journal_mode").fetchone()[0].lower() not in {"delete", "memory"}
            or set(db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")) != OBJECTS):
        raise _invalid()
    expected = {_normalized_sql(sql) for sql in SCHEMA.split(";") if sql.strip()}
    actual = {_normalized_sql(sql) for (sql,) in db.execute(
        "SELECT sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'") if sql}
    if actual != expected:
        raise _invalid()


def _corrupt(exc):
    return isinstance(exc, LedgerInvalid) or (
        isinstance(exc, sqlite3.DatabaseError)
        and (getattr(exc, "sqlite_errorcode", 0) & 255) in
        {sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB})


def _quarantine(fd):
    # Preserve one bounded corrupt derived database and its journal. Never
    # overwrite an older quarantine or unlink an unknown/private-link object.
    _directory_entries(fd)
    if (_safe_file(fd, INVALID) is not None
            or _safe_file(fd, INVALID + "-journal") is not None):
        raise p.PolicyError("P5_ACCOUNTING_RECOVERY_REVIEW_REQUIRED")
    if _safe_file(fd, NAME) is not None:
        rename_noreplace(fd, NAME, fd, INVALID)
    if _safe_file(fd, NAME + "-journal") is not None:
        rename_noreplace(fd, NAME + "-journal", fd, INVALID + "-journal")
    os.fsync(fd)


def _state(db):
    row = db.execute("SELECT binding,generation,publication,state FROM ledger_generation WHERE id=1").fetchone()
    if row is None:
        return None
    binding, generation, publication, raw = row
    if publication is None and raw is None:
        return None
    if (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_PUBLICATION
            or not isinstance(binding, str) or not HEX.fullmatch(binding)
            or not isinstance(generation, str) or not GEN.fullmatch(generation)
            or not isinstance(publication, str) or not GEN.fullmatch(publication)):
        raise _invalid()
    try:
        value = p.decode(raw)
        ref = value["allocation_ref"]
        if (ref != {"schema_version": VERSION, "binding": binding,
                    "generation": generation, "publication": publication,
                    "coverage_digest": p.digest(value["enumeration"])}
                or value["summary"]["run_id"] != publication):
            raise _invalid()
        persisted = {}
        for ns, generation_id, body in db.execute(
                "SELECT namespace,generation,body FROM namespace_coverage"):
            state = p.decode(body)
            if state["generation"] != generation_id:
                raise _invalid()
            persisted[ns] = state
        if persisted != value["enumeration"]:
            raise _invalid()
        p.validate_schema("p5-maintenance-state", value)
        p.validate_schema("p5-maintenance-result", value["summary"])
        return value
    except (KeyError, TypeError, ValueError, p.PolicyError) as exc:
        raise _invalid() from exc


def read_publication(parent, *, deadline):
    """Return (state, reason, exists). No writes even after interrupted commit."""
    if parent is None:
        return None, None, False
    try:
        with relative_dir(parent, DIRECTORY, private=True) as fd:
            require_private(fd)
            db = _connect(fd, write=False, deadline=deadline)
            if db is None:
                return None, "P5_ACCOUNTING_LEDGER_UNAVAILABLE", True
            try:
                value = _state(db)
                recovery = value is None and _safe_file(fd, INVALID) is not None
                return value, "P5_ACCOUNTING_LEDGER_UNAVAILABLE" if recovery else None, True
            finally:
                db.close()
    except FileNotFoundError:
        return None, None, False
    except (sqlite3.Error, OSError, p.PolicyError, ValueError):
        return None, "P5_ACCOUNTING_LEDGER_UNAVAILABLE", True


@contextmanager
def session(parent, *, persist, deadline):
    """Caller owns the P5 exclusive directory lease for all persistent work."""
    if not persist:
        db = sqlite3.connect(":memory:")
        try:
            _configure(db, deadline, write=True)
            _initialize(db)
            _verify_schema(db)
            db.execute("BEGIN IMMEDIATE")
            yield Ledger(db, deadline, recovered=False)
        finally:
            if db.in_transaction:
                db.set_progress_handler(None, 0)
                db.rollback()
            db.close()
        return
    with relative_dir(parent, DIRECTORY, create=True, private=True) as fd:
        require_private(fd)
        recovered = False
        try:
            db = _connect(fd, write=True, deadline=deadline)
            try:
                _state(db)
            except BaseException:
                db.close()
                raise
        except (sqlite3.Error, LedgerInvalid) as exc:
            if not _corrupt(exc):
                raise
            _quarantine(fd)
            recovered = True
            db = _connect(fd, write=True, deadline=deadline)
        try:
            db.execute("PRAGMA max_page_count=" + str(MAX_PAGES))
            db.execute("BEGIN IMMEDIATE")
            ledger = Ledger(db, deadline, recovered=recovered, directory_fd=fd)
            quarantine = False
            try:
                yield ledger
                if not ledger.published:
                    db.set_progress_handler(None, 0)
                    db.rollback()
            except BaseException as exc:
                if db.in_transaction:
                    db.set_progress_handler(None, 0)
                    db.rollback()
                quarantine = _corrupt(exc)
                raise
            finally:
                # A corrupt row may first be discovered during reduction.
                # Roll back first and isolate only the derived ledger; the
                # invocation itself fails, with manual re-observation next.
                if quarantine:
                    db.close()
                    db = None
                    _quarantine(fd)
        finally:
            if db is not None:
                db.close()
            _directory_entries(fd)


class Ledger:
    def __init__(self, db, deadline, *, recovered, directory_fd=None):
        self.db = db
        self.deadline = deadline
        self.transaction_deadline = deadline
        self.directory_fd = directory_fd
        self.rows_inserted = self.rows_updated = self.rows_retired = self.rows_unchanged = 0
        self.recovered = recovered
        self.published = False
        self.generation = None
        self.binding = None
        self.reused = False

    def _tick(self):
        if time.monotonic() >= self.deadline:
            raise p.PolicyError("P5_ACCOUNTING_DEADLINE")

    def previous(self):
        return _state(self.db)

    def bind(self, binding):
        old = self.db.execute("SELECT binding,generation FROM ledger_generation WHERE id=1").fetchone()
        self.binding = binding
        self.reused = old is not None and old[0] == binding
        if self.reused:
            self.generation = old[1]
            if not isinstance(self.generation, str) or not GEN.fullmatch(self.generation):
                raise _invalid()
            return
        self.generation = uuid.uuid4().hex
        self.rows_retired += self.db.execute("DELETE FROM artifact_observation").rowcount
        self.db.execute("DELETE FROM proof_group")
        self.db.execute("DELETE FROM namespace_coverage")
        self.db.execute("DELETE FROM ledger_generation")
        self.db.execute("INSERT INTO ledger_generation(id,binding,generation) VALUES(1,?,?)",
                        (binding, self.generation))

    def _sequence(self):
        self.db.execute("UPDATE ledger_generation SET sequence=sequence+1 WHERE id=1")
        return self.db.execute("SELECT sequence FROM ledger_generation WHERE id=1").fetchone()[0]

    def _prune_proofs(self):
        self.db.execute("DELETE FROM proof_group WHERE NOT EXISTS "
                        "(SELECT 1 FROM artifact_proof a WHERE a.group_id=proof_group.group_id)")

    def _bounds(self):
        for table, cap in (("artifact_observation", MAX_RECORDS),
                           ("proof_member", MAX_MEMBERS),
                           ("allocation_identity", MAX_MEMBERS),
                           ("artifact_proof", MAX_MEMBERS)):
            if self.db.execute("SELECT count(*) FROM " + table).fetchone()[0] > cap:
                raise LedgerCapacity("P5_ACCOUNTING_CAPACITY")
        if self.db.execute("PRAGMA page_count").fetchone()[0] > MAX_PAGES:
            raise LedgerCapacity("P5_ACCOUNTING_CAPACITY")

    def has_member(self, namespace, relative, generation):
        """Membership is not proof of authoritative classification."""
        self._tick()
        return self.db.execute(
            "SELECT 1 FROM artifact_observation WHERE namespace=? AND metadata_path=? AND scope=? LIMIT 1",
            (namespace, relative, generation)).fetchone() is not None

    def pending(self, limit, enumeration=None):
        query = ("SELECT namespace,metadata_path FROM artifact_observation "
                 "WHERE refresh=1")
        args = []
        if enumeration is not None:
            current = [(name, state["generation"])
                       for name, state in enumeration.items()
                       if isinstance(state, dict) and state.get("generation")]
            if not current:
                return []
            query += " AND (" + " OR ".join("(namespace=? AND scope=?)" for _ in current) + ")"
            for name, generation in current:
                args.extend((name, generation))
        query += (" GROUP BY namespace,metadata_path "
                  "ORDER BY min(sequence),namespace,metadata_path LIMIT ?")
        args.append(limit)
        return list(self.db.execute(query, args))

    def review_metadata(self, limit, namespaces, enumeration=None):
        placeholders = ",".join("?" for _ in namespaces)
        query = ("SELECT namespace,metadata_path FROM artifact_observation WHERE namespace IN (" +
                 placeholders + ")")
        args = list(namespaces)
        if enumeration is not None:
            current = [(name, state["generation"])
                       for name, state in enumeration.items()
                       if name in namespaces and isinstance(state, dict) and state.get("generation")]
            if not current:
                return []
            query += " AND (" + " OR ".join("(namespace=? AND scope=?)" for _ in current) + ")"
            for name, generation in current:
                args.extend((name, generation))
        query += (" GROUP BY namespace,metadata_path "
                  "ORDER BY min(sequence),namespace,metadata_path LIMIT ?")
        args.append(limit)
        return list(self.db.execute(query, args))

    def rebase_namespace(self, namespace, previous_generation, generation, members):
        """Carry retained members across a verified native namespace change.

        A complete ext4 membership census proves which metadata members still
        exist, but it does not prove their contents or allocation.  Retained
        rows therefore move into the new generation only as a membership
        optimization; ``project`` must reopen every retained proof before any
        value can contribute to the current aggregate.  Members absent from
        the census remain in the old generation for exact absence
        reconciliation instead of being deleted by inference.
        """
        self._tick()
        if (namespace not in inv.NAMESPACES
                or not isinstance(previous_generation, str)
                or not GEN.fullmatch(previous_generation)
                or not isinstance(generation, str)
                or not GEN.fullmatch(generation)
                or previous_generation == generation):
            raise _invalid()
        if (not isinstance(members, list) or len(members) > MAX_RECORDS
                or len(set(members)) != len(members)
                or any(not p.safe_path(member) for member in members)):
            raise _invalid()
        table = "_r01_membership_rebase"
        self.db.execute("CREATE TEMP TABLE " + table + " (path TEXT PRIMARY KEY) WITHOUT ROWID")
        try:
            self.db.executemany("INSERT INTO " + table + "(path) VALUES(?)",
                                ((member,) for member in members))
            existing = {path for (path,) in self.db.execute(
                "SELECT metadata_path FROM artifact_observation "
                "WHERE namespace=? AND scope=?", (namespace, previous_generation))}
            retained = self.db.execute(
                "SELECT artifact_key,body FROM artifact_observation "
                "WHERE namespace=? AND scope=? AND metadata_path IN (SELECT path FROM " + table + ")",
                (namespace, previous_generation)).fetchall()
            for key, raw in retained:
                self._tick()
                body = p.decode(raw)
                if body.get("scope") != previous_generation:
                    raise _invalid()
                body["scope"] = generation
                encoded = p.canonical(body)
                if len(encoded) > MAX_ROW_BYTES:
                    raise LedgerCapacity("P5_ACCOUNTING_CAPACITY")
                self.db.execute("UPDATE artifact_observation SET scope=?,body=? "
                                "WHERE namespace=? AND artifact_key=?",
                                (generation, encoded, namespace, key))
            self.rows_updated += len(retained)
            return [member for member in members if member not in existing]
        finally:
            self.db.execute("DROP TABLE " + table)

    def merge(self, enumeration, decisions, namespaces, metadata, run_id, proofs):
        """One bounded page transaction; never append the same artifact twice."""
        self.db.execute("SAVEPOINT merge_page")
        inserted = updated = retired = unchanged = 0
        try:
            for raw in decisions:
                self._tick()
                ident = raw["artifact_id"]
                ns, relative = namespaces[ident], metadata[ident]
                if ns not in enumeration:
                    continue
                if ns not in inv.NAMESPACES or not p.safe_path(relative):
                    raise _invalid()
                # Exact P4 replacement is keyed by the selected adapter row,
                # not by its newly projected artifact ID or a payload alias.
                proof = proofs.get(ident, {})
                row = proof.get("decision", raw)
                exact = row is not raw
                item = accounting.artifact(row, enumeration[ns]["generation"], run_id, exact=exact)
                # Stat revalidation is a new observation of unchanged local
                # evidence. Retention due/age does not change the P2 bucket.
                # Packages retain a periodic exact classification time fence.
                item["renewable"] = (ns != "developer-packages"
                    and not {"RETENTION_ANCHOR_UNRESOLVED", "CONFLICTING_EVIDENCE", "EVIDENCE_STALE"}
                            .intersection(row["reason_codes"]))
                item["selected_path"] = raw["logical_path"]
                # Keep distinct producer metadata members distinct. Conflict
                # exclusion, not last-writer-wins, handles case/path aliases.
                key = p.digest([relative, raw["logical_path"], raw["producer_id"],
                                p.digest(raw["producer_run_id"])])
                paths = proof.get("paths", {})
                allocations = proof.get("allocations", [])
                valid = bool(proof.get("complete") and paths
                             and len(paths) <= observation.MAX_PATHS)
                if item["allocated"] is not None:
                    if (not exact or not allocations
                            or len({x[0] for x in allocations}) != len(allocations)
                            or any(len(x) != 3 or not isinstance(x[0], str) or not HEX.fullmatch(x[0])
                                   or type(x[1]) is not int or x[1] < 0
                                   or not p.safe_path(x[2]) or not p.within(x[2], item["path"])
                                   or x[2] not in paths for x in allocations)
                            or len({x[2] for x in allocations}) != len(allocations)
                            or item["path"] not in {x[2] for x in allocations}
                            or sum(x[1] for x in allocations) != item["allocated"]):
                        # A stat-only derivative is still useful historical
                        # evidence, but cannot certify a disjoint current sum.
                        valid = False
                        allocations = []
                if (proof.get("historical_only") and ns == "developer-packages"
                        and item["class"] == "historical_archive" and item["bucket"] == "protected"
                        and valid and not exact):
                    item["relevant"] = False
                    item["unresolved"] = False
                if item["relevant"] and item["existence"] != "absent" and not exact:
                    item["unresolved"] = True
                if item["relevant"] and not valid:
                    item["unresolved"] = True
                if not valid:
                    allocations = []
                body = p.canonical(item)
                if len(body) > MAX_ROW_BYTES:
                    raise LedgerCapacity("P5_ACCOUNTING_CAPACITY")
                # Renewable, resolved exact rows may retain their historical
                # observation time when the complete semantics and proof set
                # are unchanged. A current contribution still requires a
                # new descriptor reopen in project(). Pending rows must be
                # rewritten so the refresh queue can make progress.
                if exact and valid and not item["unresolved"] and item["renewable"]:
                    prior = self.db.execute(
                        "SELECT body,proof_complete,refresh FROM artifact_observation "
                        "WHERE namespace=? AND artifact_key=?", (ns, key)).fetchone()
                    if prior and prior[1:] == (1, 0):
                        old_item = p.decode(prior[0])
                        ignored = {"run_id", "observed_at"}
                        same_body = ({k: v for k, v in old_item.items() if k not in ignored} ==
                                     {k: v for k, v in item.items() if k not in ignored})
                        if same_body and p.instant(old_item["observed_at"]) <= p.instant(item["observed_at"]):
                            new_groups = defaultdict(list)
                            for path, stamp in paths.items():
                                new_groups[path.rpartition("/")[0]].append((path, stamp))
                            group_ids = {p.digest(sorted(members)) for members in new_groups.values()}
                            old_groups = {value[0] for value in self.db.execute(
                                "SELECT group_id FROM artifact_proof WHERE namespace=? AND artifact_key=?",
                                (ns, key))}
                            signature = sorted((inode, size, path, paths[path])
                                               for inode, size, path in allocations)
                            if (group_ids == old_groups and
                                    self._allocation_signature(ns, key) == signature):
                                unchanged += 1
                                continue
                # A newly interpreted exact metadata candidate supersedes
                # its former synthetic unknown row, not a real present path.
                if row["producer_id"] != "unknown":
                    unknown = p.digest([relative, "unknown/" + p.digest(relative)[:32],
                                        "unknown", p.digest(p.digest(relative)[:24])])
                    retired += self.db.execute("DELETE FROM artifact_observation WHERE namespace=? "
                                    "AND metadata_path=? AND artifact_key=?", (ns, relative, unknown)).rowcount
                # Supersede an old attribution only if its complete physical
                # member proof agrees with this exact, newly bound observation.
                # A reused path/inode or a producer ID alone is insufficient.
                if exact and valid and not item["unresolved"] and allocations:
                    signature = sorted((inode, size, path, paths[path])
                                       for inode, size, path in allocations)
                    for old_key, old_raw in self.db.execute(
                            "SELECT artifact_key,body FROM artifact_observation "
                            "WHERE namespace=? AND metadata_path=? AND logical_path=? AND artifact_key<>?",
                            (ns, relative, item["path"], key)).fetchall():
                        old = p.decode(old_raw)
                        if (old["producer"] == item["producer"] and old["exact"]
                                and self._allocation_signature(ns, old_key) == signature):
                            retired += self.db.execute("DELETE FROM artifact_observation WHERE namespace=? AND artifact_key=?",
                                            (ns, old_key)).rowcount
                replaced = self.db.execute("DELETE FROM artifact_observation WHERE namespace=? AND artifact_key=?", (ns, key)).rowcount
                updated += replaced
                inserted += 1 - replaced
                refresh = int(item["unresolved"] or not valid)
                self.db.execute("INSERT INTO artifact_observation VALUES(?,?,?,?,?,?,?,?,?)",
                                (ns, key, relative, item["path"], item["scope"], body,
                                 int(valid), refresh, self._sequence()))
                if valid:
                    # Identical shared registry/schema/path evidence is
                    # normalized once, not copied into each artifact row.
                    groups = defaultdict(list)
                    for path, stamp in paths.items():
                        if not p.safe_path(path) or not isinstance(stamp, str) or not HEX.fullmatch(stamp):
                            raise _invalid()
                        groups[path.rpartition("/")[0]].append((path, stamp))
                    for members in groups.values():
                        members.sort()
                        group = p.digest(members)
                        self.db.execute("INSERT OR IGNORE INTO proof_group VALUES(?)", (group,))
                        self.db.executemany("INSERT OR IGNORE INTO proof_member VALUES(?,?,?)",
                                            ((group, path, stamp) for path, stamp in members))
                        self.db.execute("INSERT INTO artifact_proof VALUES(?,?,?)", (ns, key, group))
                    self.db.executemany("INSERT INTO allocation_identity VALUES(?,?,?,?,?)",
                                        ((ns, key, inode, size, path) for inode, size, path in allocations))
            self._prune_proofs()
            self._bounds()
            self.db.execute("RELEASE merge_page")
            self.rows_inserted += inserted
            self.rows_updated += updated
            self.rows_retired += retired
            self.rows_unchanged += unchanged
        except BaseException:
            if self.db.in_transaction:
                # Cleanup must not itself be interrupted by the expired work budget.
                self.db.set_progress_handler(None, 0)
                try:
                    self.db.execute("ROLLBACK TO merge_page")
                    self.db.execute("RELEASE merge_page")
                finally:
                    self.db.set_progress_handler(lambda: int(time.monotonic() >= self.transaction_deadline), 1000)
            raise

    def _allocation_signature(self, ns, key):
        """Exact allocation members and their bound stat stamps, not inode alone."""
        members = list(self.db.execute(
            "SELECT a.inode,a.allocated,a.member_path,m.stamp "
            "FROM allocation_identity a JOIN artifact_proof ap "
            "ON ap.namespace=a.namespace AND ap.artifact_key=a.artifact_key "
            "JOIN proof_member m ON m.group_id=ap.group_id AND m.path=a.member_path "
            "WHERE a.namespace=? AND a.artifact_key=? ORDER BY a.inode", (ns, key)))
        count = self.db.execute(
            "SELECT count(*) FROM allocation_identity WHERE namespace=? AND artifact_key=?",
            (ns, key)).fetchone()[0]
        if (not members or count != len(members) or count > observation.MAX_PATHS
                or len({member[0] for member in members}) != count):
            return None
        return sorted(members)

    def _decode_row(self, record):
        ns, key, relative, logical, scope, raw, proof_complete = record
        self._tick()
        if not isinstance(raw, bytes) or len(raw) > MAX_ROW_BYTES:
            raise _invalid()
        try:
            row = p.decode(raw)
            if (ns not in inv.NAMESPACES or not HEX.fullmatch(key)
                    or not p.safe_path(relative) or not p.safe_path(logical)
                    or not GEN.fullmatch(scope) or row["path"] != logical or row["scope"] != scope
                    or not p.safe_path(row["selected_path"])
                    or key != p.digest([relative, row["selected_path"], row["producer"], row["run"]])
                    or row["bucket"] not in {"managed", "protected", "persistent_evidence"}
                    or row["existence"] not in {"present", "absent", "unknown"}
                    or type(row["relevant"]) is not bool or type(row["unresolved"]) is not bool
                    or (row["allocated"] is not None and
                        (type(row["allocated"]) is not int or row["allocated"] < 0))
                    or proof_complete not in (0, 1)):
                raise _invalid()
        except (KeyError, TypeError, ValueError, p.PolicyError) as exc:
            raise _invalid() from exc
        return ns, key, relative, row, bool(proof_complete)

    def _rows(self, *, after=None, through=None):
        query = ("SELECT namespace,artifact_key,metadata_path,logical_path,scope,body,proof_complete "
                 "FROM artifact_observation")
        args = ()
        if after is not None:
            query += " WHERE (namespace,artifact_key)>(?,?)"
            args = after
        elif through is not None:
            query += " WHERE (namespace,artifact_key)<=(?,?)"
            args = through
        for count, record in enumerate(self.db.execute(query + " ORDER BY namespace,artifact_key", args), 1):
            if count > MAX_RECORDS:
                raise _invalid()
            yield self._decode_row(record)

    def _proof_order(self, after):
        """Persist only a scheduling hint, never a prior invocation's proof."""
        ns, _, key = (after or "").partition(":")
        if ns in inv.NAMESPACES and HEX.fullmatch(key):
            yield from self._rows(after=(ns, key))
            yield from self._rows(through=(ns, key))
        else:
            yield from self._rows()

    def _reconciliation_page(self, enumeration, scopes, limit):
        """Bounded keyset page over stale and invalidated derived rows.

        The primary key supports seeking within each namespace. Do not decode,
        sort or retain every artifact merely to select a few retirement checks.
        Wrap once; a problematic artifact must not monopolize the first page.
        """
        names = sorted(name for name, state in scopes.items()
                       if state in {"enumerated", "partial"} and name in enumeration)
        if not names or limit <= 0:
            return []
        cursor = self.db.execute("SELECT reconcile_after FROM ledger_generation WHERE id=1").fetchone()[0]
        after_ns, _, after_key = (cursor or "").partition(":")
        if after_ns not in names or not HEX.fullmatch(after_key):
            after_ns, after_key = names[0], ""
        index = names.index(after_ns)
        order = [(name, after_key if name == after_ns else "", None)
                 for name in names[index:] + names[:index]]
        if after_key:
            order.append((after_ns, "", after_key))
        result = []
        for name, lower, upper in order:
            self._tick()
            query = ("SELECT namespace,artifact_key,metadata_path,logical_path,scope,body,proof_complete "
                     "FROM artifact_observation WHERE namespace=? AND artifact_key>? "
                     "AND (scope<>? OR refresh=1)")
            args = [name, lower, enumeration[name]["generation"]]
            if upper is not None:
                query += " AND artifact_key<=?"
                args.append(upper)
            query += " ORDER BY artifact_key LIMIT ?"
            args.append(limit - len(result))
            for record in self.db.execute(query, args):
                result.append(self._decode_row(record))
            if len(result) >= limit:
                break
        return result

    def reconcile_absent(self, enumeration, scopes, root, policy, registry, limit):
        _, owners = p.validate_policy(policy, registry)
        pending = self._reconciliation_page(enumeration, scopes, limit)
        if not pending:
            return
        with observation.budget(self.deadline):
            obs = adapters.LocalObservation(root)
            for ns, key, relative, row, valid in pending:
                self._tick()
                logical = row["path"]
                retire = False
                old_metadata = obs.existence(relative)
                if row["producer"] == "unknown":
                    # A synthetic placeholder never asserts ownership of a
                    # payload. Only its selected metadata may prove absence.
                    retire = old_metadata == ("absent", "verified")
                elif p.owner_for(logical, owners) == row["producer"]:
                    existence, containment = obs.existence(logical)
                    absent = existence == "absent" and containment == "verified"
                    if absent and old_metadata == ("absent", "verified"):
                        retire = True
                    elif absent:
                        # Metadata still exists. Keep the unresolved record
                        # unless a current observation covers that metadata.
                        for candidate_raw, in self.db.execute(
                                "SELECT body FROM artifact_observation WHERE namespace=? "
                                "AND metadata_path=? AND scope=? AND artifact_key<>?",
                                (ns, relative, enumeration[ns]["generation"], key)):
                            candidate = p.decode(candidate_raw)
                            if candidate["producer"] == row["producer"] and candidate["exact"]:
                                retire = True
                                break
                    elif (old_metadata == ("absent", "verified")
                          and scopes.get(ns) == "enumerated"):
                        # Metadata rename with an extant payload: compare all
                        # physical member stamps before retiring a duplicate.
                        signature = self._allocation_signature(ns, key) if valid and row["exact"] else None
                        if signature is not None:
                            for candidate_key, candidate_raw in self.db.execute(
                                    "SELECT artifact_key,body FROM artifact_observation WHERE namespace=? "
                                    "AND logical_path=? AND scope=? AND metadata_path<>? AND proof_complete=1",
                                    (ns, logical, enumeration[ns]["generation"], relative)):
                                self._tick()
                                candidate = p.decode(candidate_raw)
                                if (candidate["producer"] == row["producer"] and candidate["exact"]
                                        and not candidate["unresolved"] and candidate["existence"] == "present"
                                        and self._allocation_signature(ns, candidate_key) == signature):
                                    retire = True
                                    break
                self._tick()
                if retire:
                    self.rows_retired += self.db.execute("DELETE FROM artifact_observation WHERE namespace=? AND artifact_key=?",
                                    (ns, key)).rowcount
                self.db.execute("UPDATE ledger_generation SET reconcile_after=? WHERE id=1",
                                (ns + ":" + key,))
        self._prune_proofs()

    def diagnostics(self):
        pages = self.db.execute("PRAGMA page_count").fetchone()[0]
        def size(name):
            if self.directory_fd is None:
                return None
            info = _safe_file(self.directory_fd, name)
            return info.st_size if info is not None else 0
        invalid, invalid_journal = size(INVALID), size(INVALID + "-journal")
        return {"rows_inserted": self.rows_inserted, "rows_updated": self.rows_updated,
                "rows_retired": self.rows_retired, "rows_unchanged": self.rows_unchanged, "database_pages": pages,
                "database_logical_bytes": pages * PAGE_SIZE,
                "main_database_bytes": size(NAME), "journal_bytes": size(NAME + "-journal"),
                "quarantine_bytes": (invalid + invalid_journal if invalid is not None else None)}

    def project(self, repo, enumeration, scopes, at, age, *, after=None, current_run_id=None):
        """Only proof reopens in this invocation can contribute current bytes.

        A bounded rotating keyset prevents repeated deadline deferrals from
        starving the tail. Prior proof values are never carried into a new
        current sum. A complete total still requires one complete current
        proof sweep; the scheduling cursor is not an observation epoch.
        """
        self._bounds()
        # Keep only fields needed for the global overlap test. Decode the
        # remaining observation bodies on demand, not all into a second ledger.
        keys, conflict_rows = [], []
        for ns, key, _, row, _ in self._rows():
            keys.append((ns, key))
            conflict_rows.append({k: row[k] for k in ("path", "identity", "existence")})
        total = len(keys)
        bad_keys = {keys[i] for i in accounting.conflicts(conflict_rows)}
        del keys, conflict_rows
        self._tick()
        bad_keys.update(self.db.execute(
            "SELECT namespace,artifact_key FROM allocation_identity WHERE inode IN "
            "(SELECT inode FROM allocation_identity GROUP BY inode HAVING count(*)>1)"))
        paths, groups = OrderedDict(), OrderedDict()
        proof_reader = observation.ProofReader(repo)
        sampled = dict.fromkeys(("managed", "protected", "persistent_evidence"), 0)
        measured = dict.fromkeys(sampled, 0)
        verified = dict.fromkeys(sampled, 0)
        verified_counts = dict.fromkeys(sampled, 0)
        unresolved = checked = reused = valid_records = processed = 0
        last = after
        refreshed_scopes = set()
        now = p.instant(at)

        def cached(cache, key, value):
            cache[key] = value
            cache.move_to_end(key)
            if len(cache) > MAX_PROBE_CACHE:
                cache.popitem(last=False)
            return value

        def probe(path):
            nonlocal checked
            self._tick()
            if path in paths:
                paths.move_to_end(path)
                return paths[path]
            evidence = proof_reader.probe(path)
            self._tick()
            checked += 1
            return cached(paths, path, evidence)

        def refresh(ns, key):
            self.db.execute("UPDATE artifact_observation SET refresh=1 "
                            "WHERE namespace=? AND artifact_key=? AND refresh=0", (ns, key))

        try:
            for ns, key, relative, row, proof_complete in self._proof_order(after):
                self._tick()
                compatible = (scopes.get(ns) in {"enumerated", "partial"}
                              and row["scope"] == enumeration[ns]["generation"]
                              and p.instant(row["observed_at"]) <= now
                              # Local stat stamps cannot renew an external trust checkpoint.
                              and (ns != "developer-packages" or not row["exact"]
                                   or (current_run_id is not None and row["run_id"] == current_run_id))
                              and (row.get("renewable", False) or p.fresh(row["observed_at"], now, age)))
                conflict = (ns, key) in bad_keys
                current = compatible and proof_complete and not conflict
                allocated = None
                if current:
                    group_ids = [x[0] for x in self.db.execute(
                        "SELECT group_id FROM artifact_proof WHERE namespace=? AND artifact_key=?",
                        (ns, key))]
                    current = bool(group_ids)
                    for group in group_ids:
                        self._tick()
                        if group in groups:
                            groups.move_to_end(group)
                            reused += 1
                        else:
                            members = list(self.db.execute(
                                "SELECT path,stamp FROM proof_member WHERE group_id=? ORDER BY path LIMIT ?",
                                (group, observation.MAX_PATHS + 1)))
                            if not members or len(members) > observation.MAX_PATHS or p.digest(members) != group:
                                raise _invalid()
                            good = True
                            for path, stamp in members:
                                evidence = probe(path)
                                if evidence is None or evidence[0] != stamp:
                                    good = False
                                    break
                            cached(groups, group, good)
                        if not groups[group]:
                            current = False
                            break
                    if current and not row["unresolved"] and row["allocated"] is not None and row["exact"]:
                        signature = self._allocation_signature(ns, key)
                        if (not signature or not any(member[2] == row["path"] for member in signature)
                                or sum(member[1] for member in signature) != row["allocated"]
                                or any(not p.safe_path(member[2]) or not p.within(member[2], row["path"])
                                       for member in signature)):
                            raise _invalid()
                        allocated = 0
                        for inode, size, path, stamp in signature:
                            evidence = probe(path)
                            if evidence is None or evidence[0] != stamp:
                                current = False
                                break
                            if evidence[1:] != (inode, size):
                                raise _invalid()
                            allocated += evidence[2]
                    if not current:
                        refreshed_scopes.add(ns)
                        refresh(ns, key)
                if (not compatible and row["scope"] == enumeration.get(ns, {}).get("generation")) or conflict:
                    refresh(ns, key)
                if compatible and not conflict and row["allocated"] is not None:
                    sampled[row["bucket"]] += row["allocated"]
                    measured[row["bucket"]] += 1
                if not current or row["unresolved"]:
                    unresolved += 1
                else:
                    valid_records += 1
                    if allocated is not None:
                        verified[row["bucket"]] += allocated
                        verified_counts[row["bucket"]] += 1
                processed += 1
                last = ns + ":" + key
        except p.PolicyError as exc:
            if str(exc) != "P5_ACCOUNTING_DEADLINE":
                raise

        deferred = total - processed
        if deferred < 0:
            raise _invalid()
        unresolved += deferred
        complete = (not unresolved and set(scopes) == set(inv.NAMESPACES)
                    and all(state == "enumerated" for state in scopes.values()))
        display_scopes = {name: ("invalidated" if name in refreshed_scopes else state)
                          for name, state in scopes.items()}
        if refreshed_scopes:
            complete = False
        lower = verified["managed"] if verified_counts["managed"] or complete else None
        return {"schema_version": accounting.VERSION, "generation": self.generation,
                "coverage": "complete" if complete else "partial" if total else "unknown",
                "complete": complete, "namespace_states": display_scopes,
                "measured_records": sum(measured.values()), "excluded_records": len(bad_keys),
                "unresolved_records": unresolved,
                "sampled_managed_bytes": sampled["managed"] if measured["managed"] else None,
                "sampled_protected_bytes": sampled["protected"] if measured["protected"] else None,
                "sampled_evidence_bytes": sampled["persistent_evidence"] if measured["persistent_evidence"] else None,
                "verified_protected_lower_bound": verified["protected"] if verified_counts["protected"] else None,
                "verified_evidence_lower_bound": verified["persistent_evidence"] if verified_counts["persistent_evidence"] else None,
                "verified_records": valid_records, "proof_members_checked": checked,
                "shared_proofs_reused": reused, "proof_reopen_backend": proof_reader.backend,
                "proof_cursor": last if deferred else None,
                "proof_records_deferred": deferred,
                "allocation_identities": self.db.execute("SELECT count(*) FROM allocation_identity").fetchone()[0],
                "ledger_backend": "sqlite", "pending_reconciliation": not complete,
                "reason": ("P5_ACCOUNTING_DEADLINE" if deferred else
                           None if complete else "P5_ACCOUNTING_COVERAGE_INCOMPLETE"),
                "managed_allocated_bytes": verified["managed"] if complete else None,
                "managed_lower_bound": lower, **self.diagnostics()}

    def reference(self, enumeration, publication):
        return {"schema_version": VERSION, "binding": self.binding,
                "generation": self.generation, "publication": publication,
                "coverage_digest": p.digest(enumeration)}

    def publish(self, value):
        self._tick()
        self._bounds()
        raw = p.canonical(value)
        if len(raw) > MAX_PUBLICATION:
            raise LedgerCapacity("P5_ACCOUNTING_CAPACITY")
        ref = value["allocation_ref"]
        if ref != self.reference(value["enumeration"], value["summary"]["run_id"]):
            raise _invalid()
        names = tuple(value["enumeration"])
        if names:
            self.db.execute("DELETE FROM namespace_coverage WHERE namespace NOT IN (" +
                            ",".join("?" for _ in names) + ")", names)
        else:
            self.db.execute("DELETE FROM namespace_coverage")
        self.db.executemany("INSERT INTO namespace_coverage VALUES(?,?,?) "
                            "ON CONFLICT(namespace) DO UPDATE SET generation=excluded.generation,body=excluded.body "
                            "WHERE generation<>excluded.generation OR body<>excluded.body",
                            ((ns, state["generation"], p.canonical(state))
                             for ns, state in value["enumeration"].items()))
        self.db.execute("UPDATE ledger_generation SET publication=?,state=? WHERE id=1",
                        (ref["publication"], raw))
        self.db.commit()
        self.published = True
