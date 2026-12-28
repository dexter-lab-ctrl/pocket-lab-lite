"""P5 advisory namespace continuation; no lifecycle or producer authority.

Linux 64-bit directory cookies are opaque continuation positions, not
lexicographic names or entry counts. Bind them to the exact unchanged directory.
Other supported local filesystems retain the small-directory bounded fallback.
"""
from __future__ import annotations

import ctypes
import heapq
import os
import re
import stat
import struct
import time
import uuid

import dev_storage_inventory as inv
import dev_storage_policy as p
from dev_storage_archive import mount_details
from dev_storage_fs import DIR_FLAGS, identity, relative_dir, same_mount, stat_key

# Native continuation is confined to local Linux filesystems with supported
# directory seek semantics. Unknown/remote filesystems retain the fail-closed
# bounded fallback. Exact native behavior is independently qualified later.
COOKIE_FILESYSTEMS = frozenset({"ext2", "ext3", "ext4", "xfs", "btrfs", "tmpfs", "f2fs"})

# Bounded ext4 membership census, retaining only limit+1 matching names.
# Other filesystems retain the previous small-directory contract.
LEXICAL_FILESYSTEMS = frozenset({"ext4"})
MAX_LEXICAL_ENUM = 8192
BUFFER_BYTES = 4096
MAX_COOKIE = (1 << 63) - 1
VERSION = "p5-namespace-continuation/v1"
# This is a separate, non-producer convenience authority. Its files must not
# invalidate absence proofs for the fixed P5 producer namespaces merely by
# being published under their common .pocketlab-dev parent.
OBSERVE_CACHE_CHILD = "storage-insights"


def stamp(fd):
    details = mount_details(fd)
    return p.digest([identity(fd), details["mount_identity"], stat_key(os.fstat(fd))])


def _absence_parent_stamp(fd):
    """Hash relevant parent membership while excluding the known cache child.

    The cache directory is deliberately outside the inventory namespace table.
    Its atomic file replacements change the cache directory metadata, but do
    not change producer membership. Unknown siblings remain in the digest;
    malformed cache custody fails closed instead of being ignored.
    """
    before = os.fstat(fd)
    names = []
    with os.scandir(fd) as entries:
        for index, entry in enumerate(entries):
            if index >= inv.MAX_ENUM:
                return None
            if entry.name == "storage-watch":
                try:
                    from storage_watch_db import validate_child
                    if not validate_child(fd):
                        return None
                except Exception:
                    return None
                continue
            if entry.name == OBSERVE_CACHE_CHILD:
                info = entry.stat(follow_symlinks=False)
                if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                        or stat.S_IMODE(info.st_mode) & 0o077):
                    return None
                continue
            names.append(entry.name)
    after = os.fstat(fd)
    if stat_key(before) != stat_key(after):
        return None
    details = mount_details(fd)
    return p.digest([identity(fd), details["mount_identity"],
                     [before.st_mode, before.st_uid, before.st_gid], sorted(names)])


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
                        parent_stamp = stamp(fd)
                        return p.digest(["absent", parent_stamp, relative])
                finally:
                    os.close(fd)
                return None
            with relative_dir(repo, "/".join(parts[:length])) as fd:
                try:
                    os.stat(parts[length], dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    parent = "/".join(parts[:length])
                    parent_stamp = (_absence_parent_stamp(fd)
                                    if parent == ".pocketlab-dev" else stamp(fd))
                    if parent_stamp is None:
                        return None
                    return p.digest(["absent", parent_stamp, relative])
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


def _matches(namespace, name):
    parent, pattern, suffix = inv.NAMESPACES[namespace]
    if name in {".", ".."} or not re.fullmatch(pattern, name):
        return False
    if not p.safe_path(name) or not p.safe_path(parent + "/" + name + suffix):
        raise p.PolicyError("P5_NAMESPACE_MEMBER_UNSUPPORTED")
    return not (namespace == "releases" and
                parent + "/" + name == inv.NAMESPACES["developer-packages"][0])


def _lexical_entries(fd, namespace, cursor, deadline, limit, maximum):
    """Bounded membership census, with O(limit) retained names.

    Reopen at offset zero rather than duplicate a positioned descriptor.
    Only an actual EOF within the cap can certify the lexical page's
    exhaustion. No producer metadata or payload is opened here.
    """
    fresh = os.open(".", DIR_FLAGS, dir_fd=fd)
    try:
        same_mount(fresh, fd)
        if identity(fresh) != identity(fd):
            raise p.PolicyError("P5_NAMESPACE_CHANGED")

        def candidates():
            with os.scandir(fresh) as entries:
                for index, entry in enumerate(entries):
                    if index >= maximum:
                        raise p.PolicyError("P5_ENUMERATION_INCOMPLETE")
                    if time.monotonic() >= deadline:
                        raise p.PolicyError("P5_ENUMERATION_DEADLINE")
                    name = entry.name
                    if _matches(namespace, name) and (cursor is None or name > cursor):
                        yield name

        names = heapq.nsmallest(limit + 1, candidates())
        return [(name, name) for name in names], len(names) <= limit
    finally:
        os.close(fresh)


def _anchor(entry):
    # Persist a digest, not the raw name of an unrelated directory member.
    return p.digest(["p5-resume", entry])


def _restart_lexical(state):
    return {**state, "kind": "lexical", "cursor": None, "exhausted": False,
            "generation": uuid.uuid4().hex, "started_at": state["observed_at"],
            "resume_anchor": None, "membership_verified": False}


def _native_page(fd, cursor, previous_anchor, deadline):
    entries, eof = _kernel_entries(fd, cursor, deadline)
    if cursor is not None and previous_anchor != _anchor(entries[0] if entries else None):
        raise p.PolicyError("P5_DIRECTORY_RESUME_MISMATCH")
    anchors = {}
    if entries:
        if len({name for name, _ in entries}) != len(entries):
            raise p.PolicyError("P5_DIRECTORY_COOKIE_AMBIGUOUS")
        # Compare a fresh seek with the continuous stream, including the
        # first entry across a buffer boundary.
        tail, tail_eof = _kernel_entries(fd, entries[-1][1], deadline, seek=False)
        if tail and set(name for name, _ in entries).intersection(name for name, _ in tail):
            raise p.PolicyError("P5_DIRECTORY_COOKIE_AMBIGUOUS")
        next_entry = tail[0] if tail else None
        anchors = {token: entries[i + 1] if i + 1 < len(entries) else next_entry
                   for i, (_, token) in enumerate(entries)}
        eof = tail_eof
    return entries, eof, anchors


def finalize(repo, namespace, state, cursor, exhausted, deadline):
    """Publish only a verified position; discard a failed native page.

    The coordinator may persist a fresh, empty lexical generation after
    a stable-directory seek mismatch, never the failed page's observations.
    """
    anchors = state.pop("_resume", {})
    try:
        if time.monotonic() >= deadline or scope_stamp(repo, namespace) != state["stamp"]:
            return False
        if state["kind"] == "cookie" and cursor != state["cursor"]:
            with relative_dir(repo, inv.NAMESPACES[namespace][0]) as fd:
                if stamp(fd) != state["stamp"]:
                    return False
                try:
                    if cursor not in anchors:
                        raise p.PolicyError("P5_DIRECTORY_RESUME_MISMATCH")
                    entries, eof = _kernel_entries(fd, cursor, deadline)
                    if (entries[0] if entries else None) != anchors[cursor]:
                        raise p.PolicyError("P5_DIRECTORY_RESUME_MISMATCH")
                    if exhausted and (entries or not eof):
                        raise p.PolicyError("P5_DIRECTORY_RESUME_MISMATCH")
                except (OSError, p.PolicyError):
                    if (time.monotonic() < deadline
                            and mount_details(fd)["filesystem"] in LEXICAL_FILESYSTEMS
                            and stamp(fd) == state["stamp"]
                            and scope_stamp(repo, namespace) == state["stamp"]):
                        state.update(_restart_lexical(state), _restart=True)
                    return False
                state["resume_anchor"] = _anchor(anchors[cursor])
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
            filesystem = mount_details(fd)["filesystem"]
            lexical_large = filesystem in LEXICAL_FILESYSTEMS
            old = previous or {}
            kind = "cookie" if filesystem in COOKIE_FILESYSTEMS else "lexical"
            if lexical_large and old.get("kind") == "lexical" and old.get("stamp") == before:
                kind = "lexical"
            # A producer revision is an advisory nested-content hint.  When
            # the native namespace stamp is unchanged, retain the verified
            # membership generation and cursor so the proof reducer can
            # reopen retained descendants and queue only changed rows.  A
            # changed directory/mount stamp still starts a fresh generation;
            # membership and continuation must never cross that fence.
            same_namespace = (old.get("version") == VERSION and old.get("stamp") == before
                              and old.get("kind") == kind
                              and old.get("generation") is not None
                              and old.get("observed_at") is not None
                              and p.instant(old["observed_at"]) <= p.instant(at))
            current = same_namespace and old.get("revision") == revision
            cursor = old["cursor"] if same_namespace else None
            if cursor is not None:
                valid = (re.fullmatch(r"0|[1-9][0-9]{0,18}", cursor)
                         and int(cursor) <= MAX_COOKIE) if kind == "cookie" else (
                             p.safe_path(cursor) and "/" not in cursor and _matches(namespace, cursor))
                if not valid:
                    if current:
                        raise p.PolicyError("P5_DIRECTORY_CURSOR_INVALID")
                    # A dirty revision is only an advisory nested-content
                    # hint when the retained continuation is usable.  An
                    # invalid retained cursor cannot be carried into the
                    # new revision; reset the membership generation and
                    # restart from a verified root instead.
                    same_namespace = False
                    cursor = None
            state = {"version": VERSION, "stamp": before, "revision": revision,
                     "kind": kind, "cursor": cursor, "exhausted": False,
                     "generation": old["generation"] if same_namespace else uuid.uuid4().hex,
                     "started_at": old["started_at"] if same_namespace else at, "observed_at": at,
                     "resume_anchor": old.get("resume_anchor") if same_namespace else None,
                     "membership_verified": bool(same_namespace and old.get("exhausted")
                                                  and old.get("membership_verified"))}
            if same_namespace and old["exhausted"] and kind == "lexical":
                return [], {**state, "exhausted": True}, cursor, True, None
            if kind == "cookie":
                try:
                    entries, eof, anchors = _native_page(fd, cursor, state["resume_anchor"], deadline)
                    if same_namespace and old["exhausted"] and (entries or not eof):
                        raise p.PolicyError("P5_DIRECTORY_RESUME_MISMATCH")
                    state["_resume"] = anchors
                except (OSError, p.PolicyError):
                    # Never guess at a colliding/nonmonotonic opaque token.
                    if not lexical_large or time.monotonic() >= deadline:
                        raise
                    if stamp(fd) != before or scope_stamp(repo, namespace) != before:
                        raise p.PolicyError("P5_NAMESPACE_CHANGED")
                    state = _restart_lexical(state)
                    kind, cursor = "lexical", None
            if kind == "lexical":
                entries, eof = _lexical_entries(fd, namespace, cursor, deadline, limit,
                    MAX_LEXICAL_ENUM if lexical_large else inv.MAX_ENUM)
            candidates = []
            end = cursor
            for name, token in entries:
                if time.monotonic() >= deadline:
                    raise p.PolicyError("P5_ENUMERATION_DEADLINE")
                match = _matches(namespace, name)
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


def verify_exhaustion(repo, namespace, state, observed, deadline):
    """Independent bounded membership census for a completed ext4 generation.

    observed(relative) requires a durably retained metadata observation in
    the same generation, or one staged in the transaction being published.
    It does not certify the classification or allocation of that member.
    Prior membership verification can be retained across a matching
    native stamp/generation even when the producer revision changes;
    nested authority proofs still reopen separately.  An invalid retained
    cursor forces a fresh generation.
    """
    if not state["exhausted"] or state.get("membership_verified"):
        return
    if state["kind"] == "absent":
        state["membership_verified"] = True
        return
    parent = inv.NAMESPACES[namespace][0]
    suffix = inv.NAMESPACES[namespace][2]
    with relative_dir(repo, parent) as fd:
        if mount_details(fd)["filesystem"] not in LEXICAL_FILESYSTEMS:
            return  # retain existing non-ext4 native/small-directory contract
        if stamp(fd) != state["stamp"]:
            raise p.PolicyError("P5_NAMESPACE_CHANGED")
        with os.scandir(fd) as entries:
            for index, entry in enumerate(entries):
                if index >= MAX_LEXICAL_ENUM:
                    raise p.PolicyError("P5_ENUMERATION_INCOMPLETE")
                if time.monotonic() >= deadline:
                    raise p.PolicyError("P5_ENUMERATION_DEADLINE")
                if _matches(namespace, entry.name) and not observed(parent + "/" + entry.name + suffix):
                    raise p.PolicyError("P5_DIRECTORY_MEMBERSHIP_UNVERIFIED")
        if stamp(fd) != state["stamp"] or scope_stamp(repo, namespace) != state["stamp"]:
            raise p.PolicyError("P5_NAMESPACE_CHANGED")
        state["membership_verified"] = True


def membership_census(repo, namespace, deadline):
    """Return a bounded ext4 namespace membership census for safe rebasing.

    A changed directory stamp normally starts a new generation.  On ext4, a
    complete lexical census can additionally distinguish retained metadata
    members from removed members without re-reading every retained producer
    row.  The caller still reopens every retained proof before projection;
    this helper only establishes the namespace membership set.  Unsupported,
    oversized, or concurrently changing namespaces return no reusable census.
    """
    parent, pattern, suffix = inv.NAMESPACES[namespace]
    with relative_dir(repo, parent) as fd:
        if mount_details(fd)["filesystem"] not in LEXICAL_FILESYSTEMS:
            return None
        before = stamp(fd)
        members = []
        with os.scandir(fd) as entries:
            for index, entry in enumerate(entries):
                if index >= MAX_LEXICAL_ENUM or time.monotonic() >= deadline:
                    raise p.PolicyError("P5_ENUMERATION_INCOMPLETE")
                if re.fullmatch(pattern, entry.name) and p.safe_path(entry.name):
                    members.append(parent + "/" + entry.name + suffix)
        if stamp(fd) != before or scope_stamp(repo, namespace) != before:
            raise p.PolicyError("P5_NAMESPACE_CHANGED")
        return members
