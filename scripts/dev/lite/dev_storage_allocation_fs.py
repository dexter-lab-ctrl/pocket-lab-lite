"""Independent, single-case fixed-block qualification filesystem.

The allocator is the filesystem authority for its own virtual data blocks and
inode charges. It is not a host disk-space monitor or production filesystem.
All visible allocation transitions and high-water counters commit together.
No compression, reflinks, hardlinks, delayed allocation or external backing
file adoption. Optional Linux pyfuse3 adapter is for isolated Dev-PC only.
"""
from __future__ import annotations

from contextlib import contextmanager
import errno
import os
from pathlib import Path
import re
import sqlite3
import stat
import threading
import time

import dev_storage_policy as p

BLOCK = 4096
ROLES = ("temporary", "archive_staging", "restore_staging", "archive", "restore",
         "source", "metadata")
GROUPS = {"temporary": ("temporary",), "staging": ("archive_staging", "restore_staging"),
          "archive_restore": ("archive_staging", "restore_staging", "archive", "restore"),
          "aggregate": ROLES}
VERSION = "pocketlab-lite.p4-fixed-block-allocation/v1"
FS_TYPE = "fuse.pocketlab-p4-accounting"
# Source-owned qualification-only budgets; not a change to producer profiles.
LIMITS = {"temporary": 64 * 1024**2, "staging": 64 * 1024**2,
          "archive_restore": 128 * 1024**2, "aggregate": 256 * 1024**2}
CAPACITY = 4 * 1024**3
INODES = 8192
MEMBERS = 4096
MAX_FILE = 64 * 1024**2
MAX_IO = 1024**2
ROOT = 1


def _name(value):
    if (not isinstance(value, bytes) or not 1 <= len(value) <= 200
            or value in {b".", b".."} or not re.fullmatch(rb"[A-Za-z0-9_.-]+", value)):
        raise OSError(errno.EINVAL, "qualification name invalid")
    return value.decode("ascii")


class Allocator:
    """SQLite-backed exact virtual block allocator; all mutations serialized.

    A fresh database is created by the independent administrator. SQLite
    backing-file bytes are deliberately not the virtual allocation metric.
    """
    def __init__(self, db, scope, uid, gid, *, backing_reserve=None):
        self.db = db
        self.scope = scope
        self.uid, self.gid = uid, gid
        self.guard = threading.RLock()
        self.backing_reserve = backing_reserve or (lambda: None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA max_page_count=196608")
        self.db.executescript("""
            CREATE TABLE inode (id INTEGER PRIMARY KEY AUTOINCREMENT,
              parent INTEGER, name TEXT, mode INTEGER NOT NULL, size INTEGER NOT NULL,
              mtime INTEGER NOT NULL, ctime INTEGER NOT NULL, role TEXT NOT NULL,
              UNIQUE(parent,name));
            CREATE TABLE block (inode INTEGER NOT NULL REFERENCES inode(id) ON DELETE CASCADE,
              number INTEGER NOT NULL, data BLOB NOT NULL CHECK(length(data)=4096),
              PRIMARY KEY(inode,number));
            CREATE TABLE accounting (id INTEGER PRIMARY KEY CHECK(id=1),
              status TEXT NOT NULL, mutations INTEGER NOT NULL, baseline BLOB,
              peaks BLOB NOT NULL, terminal BLOB, scope BLOB NOT NULL);
        """)
        now = time.time_ns()
        with self.db:
            self.db.execute("INSERT INTO inode VALUES (1,NULL,'',?,0,?,?,'metadata')",
                            (stat.S_IFDIR | 0o755, now, now))
            for name, role in (("output", "metadata"), ("temporary", "temporary")):
                self.db.execute("INSERT INTO inode(parent,name,mode,size,mtime,ctime,role) VALUES(1,?,?,0,?,?,?)",
                                (name, stat.S_IFDIR | 0o700, now, now, role))
            self.db.execute("INSERT INTO accounting VALUES(1,'fresh',0,NULL,?,NULL,?)",
                            (p.canonical({group: 0 for group in (*ROLES, *GROUPS)}), p.canonical(scope)))
        self.handles = {}
        self.lookups = {}
        self.next_handle = 1

    def state(self):
        return self.db.execute("SELECT * FROM accounting WHERE id=1").fetchone()

    def node(self, ino):
        row = self.db.execute("SELECT * FROM inode WHERE id=?", (ino,)).fetchone()
        if row is None:
            raise OSError(errno.ENOENT, "qualification inode missing")
        return row

    def directory(self, ino):
        row = self.node(ino)
        if not stat.S_ISDIR(row["mode"]):
            raise OSError(errno.ENOTDIR, "qualification directory required")
        return row

    def child(self, parent, name):
        self.directory(parent)
        row = self.db.execute("SELECT * FROM inode WHERE parent=? AND name=?",
                              (parent, _name(name))).fetchone()
        if row is None:
            raise OSError(errno.ENOENT, "qualification member missing")
        return row

    def children(self, parent):
        self.directory(parent)
        return self.db.execute("SELECT * FROM inode WHERE parent=? ORDER BY id", (parent,)).fetchall()

    def path(self, ino):
        parts = []
        while ino != ROOT:
            if len(parts) >= 32:
                raise OSError(errno.ELOOP, "qualification directory depth")
            row = self.node(ino)
            if row["parent"] is None:
                raise OSError(errno.ESTALE, "unlinked qualification inode")
            parts.append(row["name"])
            ino = row["parent"]
        return tuple(reversed(parts))

    def role(self, parent, name):
        parts = (*self.path(parent), name)
        if parts[0] == "temporary":
            return "temporary"
        if parts[0] != "output":
            raise OSError(errno.EPERM, "qualification root is fixed")
        expected = "synthetic-copy-" + self.scope["qualification_run_id"]
        if len(parts) < 2 or parts[1] != expected:
            raise OSError(errno.EPERM, "qualification fixture scope changed")
        if len(parts) == 2:
            return "metadata"
        if parts[2] == "archives" and len(parts) >= 4:
            return "archive_staging" if parts[3].startswith(".partial-") else "archive"
        if parts[2:5] == ("workspace", ".pocketlab-dev", "storage-p3") and len(parts) >= 6:
            if parts[5] == "fixtures":
                return "source"
            if parts[5] == "restores" and len(parts) >= 7:
                return "restore_staging" if parts[6].startswith(".partial-") else "restore"
        return "metadata"

    def metrics(self):
        rows = {role: {"logical_bytes": 0, "data_bytes": 0, "inode_bytes": 0,
                       "inodes": 0, "allocated_bytes": 0} for role in ROLES}
        for role, logical, count in self.db.execute(
                "SELECT role, sum(size), count(*) FROM inode GROUP BY role"):
            rows[role].update(logical_bytes=logical, inode_bytes=count * BLOCK, inodes=count)
        for role, count in self.db.execute(
                "SELECT inode.role, count(*) FROM block JOIN inode ON inode.id=block.inode GROUP BY inode.role"):
            rows[role]["data_bytes"] = count * BLOCK
        for row in rows.values():
            row["allocated_bytes"] = row["data_bytes"] + row["inode_bytes"]
        groups = {group: sum(rows[role]["allocated_bytes"] for role in roles)
                  for group, roles in GROUPS.items()}
        return {"roles": rows, "groups": groups, "capacity_bytes": CAPACITY,
                "free_bytes": CAPACITY - groups["aggregate"], "inode_capacity": INODES,
                "free_inodes": INODES - sum(row["inodes"] for row in rows.values())}

    def _account(self):
        state = self.state()
        current = self.metrics()
        baseline = p.decode(state["baseline"])
        if (current["free_bytes"] < 2 * 1024**3 or current["free_inodes"] < 4096
                or INODES - current["free_inodes"] > MEMBERS):
            raise OSError(errno.ENOSPC, "qualification reserve exceeded")
        peaks = p.decode(state["peaks"])
        for group, value in current["groups"].items():
            delta = max(0, value - baseline["groups"][group])
            if delta > LIMITS[group]:
                raise OSError(errno.ENOSPC, "qualification allocation limit")
            peaks[group] = max(peaks[group], value)
        for role, row in current["roles"].items():
            peaks[role] = max(peaks[role], row["allocated_bytes"])
        self.db.execute("UPDATE accounting SET peaks=?, mutations=mutations+1 WHERE id=1",
                        (p.canonical(peaks),))

    @contextmanager
    def mutate(self):
        with self.guard:
            if self.state()["status"] != "running":
                raise OSError(errno.EROFS, "qualification allocation not active")
            self.backing_reserve()
            with self.db:
                yield
                self._account()
                self.backing_reserve()

    def begin(self):
        with self.guard, self.db:
            state = self.state()
            if state["status"] == "running" and state["mutations"] == 0:
                return p.decode(state["baseline"])
            if state["status"] != "fresh":
                raise p.PolicyError("P4_ALLOCATION_SCOPE_ALREADY_USED")
            baseline = self.metrics()
            peaks = {**baseline["groups"],
                     **{role: row["allocated_bytes"] for role, row in baseline["roles"].items()}}
            self.db.execute("UPDATE accounting SET status='running',baseline=?,peaks=? WHERE id=1",
                            (p.canonical(baseline), p.canonical(peaks)))
            return baseline

    def finish(self):
        with self.guard, self.db:
            state = self.state()
            if state["status"] == "terminal":
                return p.decode(state["terminal"])
            if (state["status"] != "running" or not state["mutations"]
                    or any(flags & os.O_ACCMODE != os.O_RDONLY for _, flags, _ in self.handles.values())
                    or self.db.execute("SELECT 1 FROM inode WHERE parent IS NULL AND id!=1 LIMIT 1").fetchone()):
                raise p.PolicyError("P4_ALLOCATION_SCOPE_INCOMPLETE")
            # No writes can enter after this transaction. Retained files remain
            # readable for independent signing; unknown orphans are preserved.
            result = {"schema_version": VERSION, "scope": self.scope, "block_bytes": BLOCK,
                      "baseline": p.decode(state["baseline"]), "final": self.metrics(),
                      "peaks": p.decode(state["peaks"]), "limits": LIMITS,
                      "mutations": state["mutations"], "disposition": "terminal-frozen",
                      "metric": "committed-virtual-filesystem-allocation",
                      "host_backing_allocation_measured": False}
            self.db.execute("UPDATE accounting SET status='terminal',terminal=? WHERE id=1",
                            (p.canonical(result),))
            return result

    def create(self, parent, name, mode, directory=False):
        name = _name(name)
        with self.mutate():
            self.directory(parent)
            if parent == ROOT:
                raise OSError(errno.EPERM, "qualification root is fixed")
            if self.db.execute("SELECT 1 FROM inode WHERE parent=? AND name=?", (parent, name)).fetchone():
                raise OSError(errno.EEXIST, "qualification member exists")
            now = time.time_ns()
            kind = stat.S_IFDIR if directory else stat.S_IFREG
            cursor = self.db.execute("INSERT INTO inode(parent,name,mode,size,mtime,ctime,role) VALUES(?,?,?,0,?,?,?)",
                    (parent, name, kind | (mode & 0o700), now, now, self.role(parent, name)))
            self.touch(parent, now)
            return cursor.lastrowid

    def touch(self, ino, now=None):
        now = time.time_ns() if now is None else now
        self.db.execute("UPDATE inode SET mtime=?,ctime=? WHERE id=?", (now, now, ino))

    def data(self, ino, number):
        row = self.db.execute("SELECT data FROM block WHERE inode=? AND number=?", (ino, number)).fetchone()
        return bytes(BLOCK) if row is None else row[0]

    def write(self, ino, offset, value):
        if not isinstance(value, bytes):
            value = bytes(value)
        if offset < 0 or len(value) > MAX_IO or offset + len(value) > MAX_FILE:
            raise OSError(errno.EFBIG, "qualification write limit")
        if not value:
            return 0
        with self.mutate():
            row = self.node(ino)
            if not stat.S_ISREG(row["mode"]):
                raise OSError(errno.EISDIR, "qualification file required")
            pos = 0
            while pos < len(value):
                number, within = divmod(offset + pos, BLOCK)
                count = min(BLOCK - within, len(value) - pos)
                block = bytearray(self.data(ino, number))
                block[within:within + count] = value[pos:pos + count]
                self.db.execute("INSERT INTO block VALUES(?,?,?) ON CONFLICT(inode,number) DO UPDATE SET data=excluded.data",
                                (ino, number, bytes(block)))
                pos += count
            self.db.execute("UPDATE inode SET size=? WHERE id=?", (max(row["size"], offset + len(value)), ino))
            self.touch(ino)
        return len(value)

    def read(self, ino, offset, length):
        if offset < 0 or not 0 <= length <= MAX_IO:
            raise OSError(errno.EINVAL, "qualification read limit")
        with self.guard:
            row = self.node(ino)
            length = min(length, max(0, row["size"] - offset))
            result = bytearray()
            while len(result) < length:
                number, within = divmod(offset + len(result), BLOCK)
                count = min(BLOCK - within, length - len(result))
                result.extend(self.data(ino, number)[within:within + count])
            return bytes(result)

    def truncate(self, ino, size):
        if not 0 <= size <= MAX_FILE:
            raise OSError(errno.EFBIG, "qualification file limit")
        row = self.node(ino)
        if not stat.S_ISREG(row["mode"]):
            raise OSError(errno.EISDIR, "qualification file required")
        if size < row["size"]:
            number, within = divmod(size, BLOCK)
            self.db.execute("DELETE FROM block WHERE inode=? AND number>=?", (ino, number + bool(within)))
            if within:
                old = self.db.execute("SELECT data FROM block WHERE inode=? AND number=?", (ino, number)).fetchone()
                if old is not None:
                    self.db.execute("UPDATE block SET data=? WHERE inode=? AND number=?",
                                    (old[0][:within] + bytes(BLOCK - within), ino, number))
        self.db.execute("UPDATE inode SET size=? WHERE id=?", (size, ino))
        self.touch(ino)

    def resize(self, ino, size):
        with self.mutate():
            self.truncate(ino, size)

    def rename(self, old_parent, old_name, parent, name, *, replace=False):
        name = _name(name)
        with self.mutate():
            row = self.child(old_parent, old_name)
            self.directory(parent)
            if old_parent == ROOT or parent == ROOT:
                raise OSError(errno.EPERM, "qualification root is fixed")
            existing = self.db.execute("SELECT * FROM inode WHERE parent=? AND name=?", (parent, name)).fetchone()
            if existing is not None:
                if (not replace or old_parent != parent or name != "active.json"
                        or self.role(parent, name) != "metadata" or row["role"] != "metadata"
                        or existing["id"] == row["id"]
                        or not stat.S_ISREG(existing["mode"]) or not stat.S_ISREG(row["mode"])):
                    raise OSError(errno.EEXIST, "qualification rename cannot overwrite")
                self.db.execute("UPDATE inode SET parent=NULL WHERE id=?", (existing["id"],))
                self._reap(existing["id"])
            cursor = parent
            while cursor != ROOT:
                if cursor == row["id"]:
                    raise OSError(errno.EINVAL, "qualification rename cycle")
                cursor = self.node(cursor)["parent"]
            self.db.execute("UPDATE inode SET parent=?,name=? WHERE id=?", (parent, name, row["id"]))
            # Role transfers (e.g. staging -> archive) are accounted in the
            # same atomic transaction as the rename, including descendants.
            pending = [row["id"]]
            count = 0
            while pending:
                ino = pending.pop()
                count += 1
                if count > MEMBERS:
                    raise OSError(errno.EFBIG, "qualification rename scope limit")
                item = self.node(ino)
                role = self.role(item["parent"], item["name"])
                self.db.execute("UPDATE inode SET role=? WHERE id=?", (role, ino))
                pending.extend(child[0] for child in self.db.execute("SELECT id FROM inode WHERE parent=?", (ino,)))
            now = time.time_ns()
            self.touch(old_parent, now)
            self.touch(parent, now)
            self.db.execute("UPDATE inode SET ctime=? WHERE id=?", (now, row["id"]))

    def remove(self, parent, name, *, directory=False):
        with self.mutate():
            row = self.child(parent, name)
            if parent == ROOT or stat.S_ISDIR(row["mode"]) != directory:
                raise OSError(errno.EPERM, "qualification removal scope")
            if directory and self.children(row["id"]):
                raise OSError(errno.ENOTEMPTY, "qualification directory not empty")
            self.db.execute("UPDATE inode SET parent=NULL WHERE id=?", (row["id"],))
            self.touch(parent)
            self._reap(row["id"])

    def _reap(self, ino):
        row = self.node(ino)
        if (ino != ROOT and row["parent"] is None and not self.lookups.get(ino)
                and not any(value[0] == ino for value in self.handles.values())):
            self.db.execute("DELETE FROM inode WHERE id=?", (ino,))

    def open(self, ino, flags, directory=False):
        with self.guard:
            row = self.node(ino)
            if stat.S_ISDIR(row["mode"]) != directory:
                raise OSError(errno.EINVAL, "qualification handle type")
            if not directory and flags & os.O_ACCMODE != os.O_RDONLY:
                if self.state()["status"] != "running":
                    raise OSError(errno.EROFS, "qualification allocation not active")
            handle = self.next_handle
            self.next_handle += 1
            self.handles[handle] = (ino, flags, directory)
            return handle

    def release(self, handle):
        with self.guard:
            ino, _, _ = self.handles.pop(handle)
            if self.state()["status"] == "running" and self.node(ino)["parent"] is None and ino != ROOT:
                with self.mutate():
                    self._reap(ino)

    def seen(self, ino, count=1):
        self.lookups[ino] = self.lookups.get(ino, 0) + count

    def forget(self, ino, count):
        with self.guard:
            remaining = self.lookups.get(ino, 0) - count
            if remaining > 0:
                self.lookups[ino] = remaining
            else:
                self.lookups.pop(ino, None)
                if self.state()["status"] == "running" and ino != ROOT:
                    row = self.db.execute("SELECT parent FROM inode WHERE id=?", (ino,)).fetchone()
                    if row is not None and row[0] is None:
                        with self.mutate():
                            self._reap(ino)


def fuse_operations(allocator):
    """Lazy optional dependency: ordinary P2/P3 and Termux do not import FUSE."""
    import pyfuse3 as fuse

    def guarded(fn):
        async def call(*args, **kwargs):
            try:
                with allocator.guard:
                    return fn(*args, **kwargs)
            except OSError as exc:
                raise fuse.FUSEError(exc.errno or errno.EIO) from None
            except (sqlite3.Error, KeyError, ValueError):
                raise fuse.FUSEError(errno.EIO) from None
        return call

    def attributes(ino):
        row = allocator.node(ino)
        item = fuse.EntryAttributes()
        item.st_ino = ino
        item.st_mode = row["mode"]
        item.st_uid, item.st_gid = allocator.uid, allocator.gid
        item.st_nlink = (2 + sum(stat.S_ISDIR(child["mode"]) for child in allocator.children(ino))
                         if stat.S_ISDIR(row["mode"]) else 1) if row["parent"] is not None or ino == ROOT else 0
        item.st_size = BLOCK if stat.S_ISDIR(row["mode"]) else row["size"]
        item.st_blocks = (BLOCK // 512 if stat.S_ISDIR(row["mode"]) else
                          allocator.db.execute("SELECT count(*) FROM block WHERE inode=?", (ino,)).fetchone()[0] * BLOCK // 512)
        item.st_blksize = BLOCK
        item.st_atime_ns = item.st_mtime_ns = row["mtime"]
        item.st_ctime_ns = row["ctime"]
        item.generation = 0
        item.entry_timeout = item.attr_timeout = 0
        return item

    def check(ctx, write=False):
        if ctx.uid != allocator.uid and (write or ctx.uid != os.geteuid()):
            raise OSError(errno.EACCES, "qualification client identity")

    class Operations(fuse.Operations):
        enable_writeback_cache = False

        @guarded
        def getattr(self, ino, ctx):
            check(ctx)
            return attributes(ino)

        @guarded
        def lookup(self, parent, name, ctx):
            check(ctx)
            ino = parent if name == b"." else (allocator.node(parent)["parent"] or ROOT) if name == b".." else allocator.child(parent, name)["id"]
            allocator.seen(ino)
            return attributes(ino)

        @guarded
        def mkdir(self, parent, name, mode, ctx):
            check(ctx, True)
            ino = allocator.create(parent, name, mode, True)
            allocator.seen(ino)
            return attributes(ino)

        @guarded
        def create(self, parent, name, mode, flags, ctx):
            check(ctx, True)
            ino = allocator.create(parent, name, mode)
            allocator.seen(ino)
            result = fuse.FileInfo(fh=allocator.open(ino, flags))
            result.direct_io = True
            return result, attributes(ino)

        @guarded
        def open(self, ino, flags, ctx):
            check(ctx, bool(flags & os.O_ACCMODE))
            result = fuse.FileInfo(fh=allocator.open(ino, flags))
            result.direct_io = True
            return result

        @guarded
        def opendir(self, ino, ctx):
            check(ctx)
            return allocator.open(ino, os.O_RDONLY, True)

        @guarded
        def readdir(self, fh, start, token):
            ino = allocator.handles[fh][0]
            for row in allocator.children(ino):
                if row["id"] > start:
                    if not fuse.readdir_reply(token, row["name"].encode(), attributes(row["id"]), row["id"]):
                        break
                    allocator.seen(row["id"])

        @guarded
        def read(self, fh, offset, size):
            return allocator.read(allocator.handles[fh][0], offset, size)

        @guarded
        def write(self, fh, offset, buf):
            ino, flags, directory = allocator.handles[fh]
            if directory or flags & os.O_ACCMODE == os.O_RDONLY:
                raise OSError(errno.EBADF, "qualification handle not writable")
            if flags & os.O_APPEND:
                offset = allocator.node(ino)["size"]
            return allocator.write(ino, offset, bytes(buf))

        @guarded
        def setattr(self, ino, attr, fields, fh, ctx):
            check(ctx, True)
            if fields.update_uid or fields.update_gid:
                raise OSError(errno.EPERM, "qualification ownership is fixed")
            with allocator.mutate():
                if fields.update_size:
                    allocator.truncate(ino, attr.st_size)
                if fields.update_mode:
                    row = allocator.node(ino)
                    allocator.db.execute("UPDATE inode SET mode=? WHERE id=?",
                                         (stat.S_IFMT(row["mode"]) | (attr.st_mode & 0o700), ino))
                if fields.update_mtime:
                    allocator.db.execute("UPDATE inode SET mtime=? WHERE id=?", (attr.st_mtime_ns, ino))
                allocator.db.execute("UPDATE inode SET ctime=? WHERE id=?", (time.time_ns(), ino))
            return attributes(ino)

        @guarded
        def rename(self, old_parent, old_name, parent, name, flags, ctx):
            check(ctx, True)
            if flags not in (0, fuse.RENAME_NOREPLACE):
                raise OSError(errno.EPERM, "qualification rename flags")
            allocator.rename(old_parent, old_name, parent, name, replace=flags == 0)

        @guarded
        def unlink(self, parent, name, ctx):
            check(ctx, True)
            allocator.remove(parent, name)

        @guarded
        def rmdir(self, parent, name, ctx):
            check(ctx, True)
            allocator.remove(parent, name, directory=True)

        @guarded
        def release(self, fh):
            allocator.release(fh)

        @guarded
        def releasedir(self, fh):
            allocator.release(fh)

        @guarded
        def flush(self, fh):
            allocator.handles[fh]

        @guarded
        def fsync(self, fh, datasync):
            allocator.handles[fh]  # each committed mutation is synchronous FULL

        @guarded
        def fsyncdir(self, fh, datasync):
            allocator.handles[fh]

        @guarded
        def forget(self, inode_list):
            for ino, count in inode_list:
                allocator.forget(ino, count)

        @guarded
        def statfs(self, ctx):
            check(ctx)
            values = allocator.metrics()
            item = fuse.StatvfsData()
            item.f_bsize = item.f_frsize = BLOCK
            item.f_blocks = CAPACITY // BLOCK
            item.f_bfree = item.f_bavail = values["free_bytes"] // BLOCK
            item.f_files = INODES
            item.f_ffree = item.f_favail = values["free_inodes"]
            item.f_namemax = 200
            return item

    return Operations()
