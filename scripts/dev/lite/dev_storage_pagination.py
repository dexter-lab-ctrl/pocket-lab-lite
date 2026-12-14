"""P5 advisory namespace continuation; no lifecycle or producer authority.

Linux 64-bit directory cookies are opaque continuation positions, not
lexicographic names or entry counts. Bind them to the exact unchanged directory.
Other supported local filesystems retain the small-directory bounded fallback.
"""
from __future__ import annotations

import ctypes
import os
import re
import struct
import time
import uuid

import dev_storage_inventory as inv
import dev_storage_policy as p
from dev_storage_archive import mount_details
from dev_storage_fs import identity, relative_dir, stat_key

# Native continuation is confined to local Linux filesystems with supported
# directory seek semantics. Unknown/remote filesystems retain the fail-closed
# bounded fallback. Exact native behavior is independently qualified later.
COOKIE_FILESYSTEMS = frozenset({"ext2", "ext3", "ext4", "xfs", "btrfs", "tmpfs", "f2fs"})

BUFFER_BYTES = 4096
MAX_COOKIE = (1 << 63) - 1
VERSION = "p5-namespace-continuation/v1"


def stamp(fd):
    details = mount_details(fd)
    return p.digest([identity(fd), details["mount_identity"], stat_key(os.fstat(fd))])


def _absence_stamp(repo, relative):
    """Prove an absent namespace through its nearest existing ancestor.

    A missing directory is different from an inaccessible/symlinked/mounted
    directory. Reopen the prefix no-follow; never create a namespace merely
    to report empty coverage.
    """
    parts = relative.split("/")
    for length in range(len(parts) - 1, -1, -1):
        try:
            if length == 0:
                fd = os.dup(repo)
                try:
                    try:
                        os.stat(parts[0], dir_fd=fd, follow_symlinks=False)
                    except FileNotFoundError:
                        return p.digest(["absent", stamp(fd), relative])
                finally:
                    os.close(fd)
                return None
            with relative_dir(repo, "/".join(parts[:length])) as fd:
                try:
                    os.stat(parts[length], dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    return p.digest(["absent", stamp(fd), relative])
                return None
        except FileNotFoundError:
            continue
        except (OSError, p.PolicyError):
            return None
    return None


def scope_stamp(repo, namespace):
    relative = inv.NAMESPACES[namespace][0]
    try:
        with relative_dir(repo, relative) as fd:
            return stamp(fd)
    except FileNotFoundError:
        return _absence_stamp(repo, relative)
    except (OSError, p.PolicyError):
        return None


def _kernel_entries(fd, cursor, deadline, *, seek=True):
    """One bounded getdents64 buffer; never skip a non-increasing cookie.

    Reopening a supported directory at a cookie is supported only on the stable-directory
    contract. Ambiguous/colliding offsets fail closed rather than guessing.
    """
    if time.monotonic() >= deadline:
        raise p.PolicyError("P5_ENUMERATION_DEADLINE")
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        raise p.PolicyError("P5_DIRECTORY_COOKIE_UNSUPPORTED")
    call = getattr(ctypes.CDLL(None, use_errno=True), "getdents64", None)
    if call is None:
        raise p.PolicyError("P5_DIRECTORY_COOKIE_UNSUPPORTED")
    call.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
    call.restype = ctypes.c_ssize_t
    start = int(cursor or "0")
    if seek and os.lseek(fd, start, os.SEEK_SET) != start:
        raise p.PolicyError("P5_DIRECTORY_COOKIE_INVALID")
    buf = ctypes.create_string_buffer(BUFFER_BYTES)
    size = call(fd, buf, BUFFER_BYTES)
    if size < 0:
        raise OSError(ctypes.get_errno(), "directory enumeration failed")
    if size == 0:
        return [], True
    result = []
    pos, last = 0, start
    while pos < size:
        if time.monotonic() >= deadline:
            raise p.PolicyError("P5_ENUMERATION_DEADLINE")
        if size - pos < 20:
            raise p.PolicyError("P5_DIRECTORY_COOKIE_INVALID")
        _, cookie, length, _ = struct.unpack_from("=QqHB", buf, pos)
        if length < 20 or pos + length > size or not last < cookie <= MAX_COOKIE:
            raise p.PolicyError("P5_DIRECTORY_COOKIE_AMBIGUOUS")
        name = buf.raw[pos + 19:pos + length].split(b"\0", 1)[0]
        if not name:
            raise p.PolicyError("P5_DIRECTORY_COOKIE_INVALID")
        result.append((os.fsdecode(name), str(cookie)))
        pos += length
        last = cookie
    return result, False


def _small_entries(fd, cursor, deadline):
    """Compatibility fallback: never claim exhaustion beyond the old cap."""
    names = []
    with os.scandir(fd) as entries:
        for index, entry in enumerate(entries):
            if index >= inv.MAX_ENUM or time.monotonic() >= deadline:
                raise p.PolicyError("P5_ENUMERATION_INCOMPLETE")
            if cursor is None or entry.name > cursor:
                names.append(entry.name)
    return [(name, name) for name in sorted(names)], True


def finalize(repo, namespace, state, cursor, exhausted, deadline):
    """Commit only a verified continuation, without persisting raw names."""
    anchors = state.pop("_resume", {})
    try:
        if state["kind"] == "cookie" and cursor in anchors:
            with relative_dir(repo, inv.NAMESPACES[namespace][0]) as fd:
                if stamp(fd) != state["stamp"]:
                    return False
                entries, eof = _kernel_entries(fd, cursor, deadline)
                if (entries[0] if entries else None) != anchors[cursor]:
                    return False
                if exhausted and (entries or not eof):
                    return False
        if time.monotonic() >= deadline or scope_stamp(repo, namespace) != state["stamp"]:
            return False
        state.update(cursor=cursor, exhausted=exhausted)
        return True
    except (OSError, p.PolicyError, TypeError, ValueError):
        return False


def batch(repo, namespace, previous, revision, at, max_age, limit, deadline):
    """Return candidates, initial state, terminal cursor and EOF indication.

    Caller commits only the cursor of the last processed member (or terminal
    cursor after all candidates), after rechecking the directory stamp.
    """
    parent, pattern, suffix = inv.NAMESPACES[namespace]
    try:
        with relative_dir(repo, parent) as fd:
            before = stamp(fd)
            kind = "cookie" if mount_details(fd)["filesystem"] in COOKIE_FILESYSTEMS else "lexical"
            old = previous or {}
            current = (old.get("version") == VERSION and old.get("stamp") == before
                       and old.get("revision") == revision and old.get("kind") == kind
                       and old.get("generation") is not None
                       and old.get("observed_at") is not None
                       and p.instant(old["observed_at"]) <= p.instant(at))
            if current and old["exhausted"]:
                return [], {**old, "observed_at": at}, old["cursor"], True, None
            cursor = old["cursor"] if current else None
            if cursor is not None:
                valid = (re.fullmatch(r"0|[1-9][0-9]{0,18}", cursor)
                         and int(cursor) <= MAX_COOKIE) if kind == "cookie" else (
                             p.safe_path(cursor) and "/" not in cursor)
                if not valid:
                    raise p.PolicyError("P5_DIRECTORY_CURSOR_INVALID")
            state = {"version": VERSION, "stamp": before, "revision": revision,
                     "kind": kind, "cursor": cursor, "exhausted": False,
                     "generation": old["generation"] if current else uuid.uuid4().hex,
                     "started_at": old["started_at"] if current else at, "observed_at": at}
            # Small fallback must filter before cursor publication: unrelated
            # filenames may not fit the safe relative-name contract.
            if kind == "cookie":
                entries, eof = _kernel_entries(fd, cursor, deadline)
                if entries:
                    # Compare a subsequent fresh-descriptor seek with the
                    # continuous kernel stream, including buffer boundaries.
                    tail, tail_eof = _kernel_entries(fd, entries[-1][1], deadline, seek=False)
                    next_entry = tail[0] if tail else None
                    state["_resume"] = {token: entries[i + 1] if i + 1 < len(entries) else next_entry
                                        for i, (_, token) in enumerate(entries)}
                    eof = tail_eof
            else:
                entries, eof = _small_entries(fd, cursor, deadline)
            candidates = []
            end = cursor
            for name, token in entries:
                if time.monotonic() >= deadline:
                    raise p.PolicyError("P5_ENUMERATION_DEADLINE")
                match = re.fullmatch(pattern, name) and p.safe_path(name)
                # The exact developer-copy namespace has its own owner
                # adapter; never treat its container as a historical release.
                if namespace == "releases" and parent + "/" + name == inv.NAMESPACES["developer-packages"][0]:
                    match = False
                if match and suffix:
                    # A matching non-directory or symlink is an unresolved
                    # metadata candidate, not silently skipped coverage.
                    try:
                        os.stat(name, dir_fd=fd, follow_symlinks=False)
                    except FileNotFoundError:
                        raise p.PolicyError("P5_NAMESPACE_CHANGED")
                if match and len(candidates) >= limit:
                    eof = False
                    break
                if match:
                    candidates.append((token, parent + "/" + name + suffix))
                if kind == "cookie" or match:
                    end = token
            if stamp(fd) != before or scope_stamp(repo, namespace) != before:
                raise p.PolicyError("P5_NAMESPACE_CHANGED")
            return candidates, state, end, eof, None
    except FileNotFoundError:
        missing = _absence_stamp(repo, parent)
        if missing is None or time.monotonic() >= deadline:
            return [], None, None, False, "P5_NAMESPACE_UNAVAILABLE"
        old = previous or {}
        unchanged = (old.get("version") == VERSION and old.get("kind") == "absent"
                     and old.get("stamp") == missing and old.get("revision") == revision
                     and old.get("observed_at") is not None
                     and p.instant(old["observed_at"]) <= p.instant(at))
        state = {"version": VERSION, "stamp": missing, "revision": revision,
                 "kind": "absent", "cursor": None, "exhausted": True,
                 "generation": old["generation"] if unchanged else uuid.uuid4().hex,
                 "started_at": old["started_at"] if unchanged else at, "observed_at": at}
        return [], state, None, True, None
    except (OSError, p.PolicyError, KeyError, TypeError, ValueError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_NAMESPACE_UNAVAILABLE"
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,159}", code):
            code = "P5_NAMESPACE_UNAVAILABLE"
        return [], None, None, False, code
