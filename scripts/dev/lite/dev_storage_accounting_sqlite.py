"""Private R01 SQLite convenience ledger, under the existing P5 lease.

The database is derived evidence, never ownership, activation, approval,
reservation, recovery or lifecycle state. A single transaction publishes
observations, descendant identities, coverage cursors and the latest P5 result.
The read path does not create a database, run migrations, or inspect payloads.
"""
from __future__ import annotations

from collections import defaultdict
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
            ledger = Ledger(db, deadline, recovered=recovered)
            quarantine = False
            try:
                yield ledger
                if not ledger.published:
                    db.rollback()
            except BaseException as exc:
                if db.in_transaction:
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
    def __init__(self, db, deadline, *, recovered):
        self.db = db
        self.deadline = deadline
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
        self.db.execute("DELETE FROM artifact_observation")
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

    def pending(self, limit):
        return list(self.db.execute(
            "SELECT namespace,metadata_path FROM artifact_observation WHERE refresh=1 "
            "GROUP BY namespace,metadata_path ORDER BY min(sequence),namespace,metadata_path LIMIT ?", (limit,)))

    def review_metadata(self, limit, namespaces):
        placeholders = ",".join("?" for _ in namespaces)
        return list(self.db.execute(
            "SELECT namespace,metadata_path FROM artifact_observation WHERE namespace IN (" +
            placeholders + ") GROUP BY namespace,metadata_path ORDER BY min(sequence),namespace,metadata_path LIMIT ?",
            (*namespaces, limit)))

    def merge(self, enumeration, decisions, namespaces, metadata, run_id, proofs):
        """One bounded page transaction; never append the same artifact twice."""
        self.db.execute("SAVEPOINT merge_page")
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
                # A newly interpreted exact metadata candidate supersedes
                # its former synthetic unknown row, not a real present path.
                if row["producer_id"] != "unknown":
                    unknown = p.digest([relative, "unknown/" + p.digest(relative)[:32],
                                        "unknown", p.digest(p.digest(relative)[:24])])
                    self.db.execute("DELETE FROM artifact_observation WHERE namespace=? "
                                    "AND metadata_path=? AND artifact_key=?", (ns, relative, unknown))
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
                            self.db.execute("DELETE FROM artifact_observation WHERE namespace=? AND artifact_key=?",
                                            (ns, old_key))
                self.db.execute("DELETE FROM artifact_observation WHERE namespace=? AND artifact_key=?", (ns, key))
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
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK TO merge_page")
                self.db.execute("RELEASE merge_page")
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

    def _rows(self):
        for count, record in enumerate(self.db.execute(
                "SELECT namespace,artifact_key,metadata_path,logical_path,scope,body,proof_complete "
                "FROM artifact_observation ORDER BY namespace,artifact_key"), 1):
            if count > MAX_RECORDS:
                raise _invalid()
            yield self._decode_row(record)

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
                    self.db.execute("DELETE FROM artifact_observation WHERE namespace=? AND artifact_key=?",
                                    (ns, key))
                self.db.execute("UPDATE ledger_generation SET reconcile_after=? WHERE id=1",
                                (ns + ":" + key,))
        self._prune_proofs()

    def project(self, repo, enumeration, scopes, at, age):
        """Revalidate every contributing proof, irrespective of its run ID.

        Cached stat stamps include exact evidence and descendant allocation
        identities. A changed/missing proof is excluded immediately and
        queued for a later bounded metadata re-observation.
        """
        self._bounds()
        items = list(self._rows())
        rows = [item[3] for item in items]
        bad_indexes = accounting.conflicts(rows)
        bad_keys = {(items[i][0], items[i][1]) for i in bad_indexes}
        self._tick()
        bad_keys.update(self.db.execute(
            "SELECT namespace,artifact_key FROM allocation_identity WHERE inode IN "
            "(SELECT inode FROM allocation_identity GROUP BY inode HAVING count(*)>1)"))
        paths, groups = {}, {}
        sampled = dict.fromkeys(("managed", "protected", "persistent_evidence"), 0)
        measured = dict.fromkeys(sampled, 0)
        verified = dict.fromkeys(sampled, 0)
        verified_counts = dict.fromkeys(sampled, 0)
        unresolved = 0
        checked = 0
        valid_records = 0
        refreshed_scopes = set()
        now = p.instant(at)
        for ns, key, relative, row, proof_complete in items:
            self._tick()
            compatible = (scopes.get(ns) in {"enumerated", "partial"}
                          and row["scope"] == enumeration[ns]["generation"]
                          and p.instant(row["observed_at"]) <= now
                          and (row.get("renewable", False) or p.fresh(row["observed_at"], now, age)))
            conflict = (ns, key) in bad_keys
            current = compatible and proof_complete
            if current:
                group_ids = [x[0] for x in self.db.execute(
                    "SELECT group_id FROM artifact_proof WHERE namespace=? AND artifact_key=?",
                    (ns, key))]
                current = bool(group_ids)
                for group in group_ids:
                    self._tick()
                    if group not in groups:
                        members = list(self.db.execute("SELECT path,stamp FROM proof_member WHERE group_id=?", (group,)))
                        if not members or len(members) > observation.MAX_PATHS or p.digest(sorted(members)) != group:
                            raise _invalid()
                        good = True
                        for path, stamp in members:
                            self._tick()
                            if path not in paths:
                                paths[path] = observation.probe_evidence(repo, path)
                                checked += 1
                            if paths[path] is None or paths[path][0] != stamp:
                                good = False
                                break
                        groups[group] = good
                    if not groups[group]:
                        current = False
                        break
                if not current:
                    refreshed_scopes.add(ns)
                    self.db.execute("UPDATE artifact_observation SET refresh=1 WHERE namespace=? AND artifact_key=?",
                                    (ns, key))
            if not compatible and row["scope"] == enumeration.get(ns, {}).get("generation"):
                self.db.execute("UPDATE artifact_observation SET refresh=1 WHERE namespace=? AND artifact_key=?",
                                (ns, key))
            if compatible and not conflict and row["allocated"] is not None:
                sampled[row["bucket"]] += row["allocated"]
                measured[row["bucket"]] += 1
            if conflict:
                current = False
                self.db.execute("UPDATE artifact_observation SET refresh=1 WHERE namespace=? AND artifact_key=? AND refresh=0",
                                (ns, key))
            if not current or row["unresolved"]:
                unresolved += 1
            if current and not row["unresolved"]:
                # Preserve the exact observation time. Current stat proof
                # revalidation does not rewrite every row every invocation.
                valid_records += 1
                if row["allocated"] is not None and row["exact"]:
                    count = allocated = 0
                    root_seen = False
                    for inode, size, path in self.db.execute(
                            "SELECT inode,allocated,member_path FROM allocation_identity "
                            "WHERE namespace=? AND artifact_key=?", (ns, key)):
                        self._tick()
                        # Reconstruct bytes from descriptor observations,
                        # not solely from cached SQLite allocation integers.
                        evidence = paths.get(path)
                        if (not p.safe_path(path) or not p.within(path, row["path"])
                                or evidence is None or evidence[1:] != (inode, size)):
                            raise _invalid()
                        count += 1
                        allocated += evidence[2]
                        root_seen |= path == row["path"]
                    if count < 1 or not root_seen or allocated != row["allocated"]:
                        raise _invalid()
                    verified[row["bucket"]] += allocated
                    verified_counts[row["bucket"]] += 1
        self._tick()
        complete = (not unresolved and set(scopes) == set(inv.NAMESPACES)
                    and all(state == "enumerated" for state in scopes.values()))
        # A fully enumerated namespace may contain a nested mutation whose
        # metadata directory stamp is unchanged. Mark that scope incomplete
        # without discarding compatible evidence from its other records.
        display_scopes = {name: ("invalidated" if name in refreshed_scopes else state)
                          for name, state in scopes.items()}
        if refreshed_scopes:
            complete = False
        lower = verified["managed"] if verified_counts["managed"] or complete else None
        return {"schema_version": accounting.VERSION, "generation": self.generation,
                "coverage": "complete" if complete else "partial" if items else "unknown",
                "complete": complete, "namespace_states": display_scopes,
                "measured_records": sum(measured.values()), "excluded_records": len(bad_keys),
                "unresolved_records": unresolved,
                "sampled_managed_bytes": sampled["managed"] if measured["managed"] else None,
                "sampled_protected_bytes": sampled["protected"] if measured["protected"] else None,
                "sampled_evidence_bytes": sampled["persistent_evidence"] if measured["persistent_evidence"] else None,
                "verified_protected_lower_bound": verified["protected"] if verified_counts["protected"] else None,
                "verified_evidence_lower_bound": verified["persistent_evidence"] if verified_counts["persistent_evidence"] else None,
                "verified_records": valid_records, "proof_members_checked": checked,
                "allocation_identities": self.db.execute("SELECT count(*) FROM allocation_identity").fetchone()[0],
                "ledger_backend": "sqlite", "pending_reconciliation": not complete,
                "reason": None if complete else "P5_ACCOUNTING_COVERAGE_INCOMPLETE",
                "managed_allocated_bytes": verified["managed"] if complete else None,
                "managed_lower_bound": lower}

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
        self.db.execute("DELETE FROM namespace_coverage")
        self.db.executemany("INSERT INTO namespace_coverage VALUES(?,?,?)",
                            ((ns, state["generation"], p.canonical(state))
                             for ns, state in value["enumeration"].items()))
        self.db.execute("UPDATE ledger_generation SET publication=?,state=? WHERE id=1",
                        (ref["publication"], raw))
        self.db.commit()
        self.published = True
