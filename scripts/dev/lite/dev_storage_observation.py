"""R01 cooperative observation fence; no operation authority or payload retention.

Track descriptor-bound observations of the exact local evidence used by P2/P4.
A stat proof is not a filesystem snapshot: recheck every retained dependency
before a contribution is called current, within the configured observation
window. External/non-cooperative writers remain outside atomic guarantees.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import ctypes
import os
import platform
import stat
import time

import dev_storage_policy as p

_ACTIVE = ContextVar("p5_accounting_observation", default=None)
_DEADLINE = ContextVar("p5_accounting_deadline", default=None)
MAX_PATHS = 16384


@contextmanager
def budget(deadline):
    previous = _DEADLINE.get()
    token = _DEADLINE.set(min(previous, deadline) if previous is not None else deadline)
    try:
        yield
    finally:
        _DEADLINE.reset(token)


def remaining(default):
    deadline = _DEADLINE.get()
    if deadline is None:
        return default
    left = deadline - time.monotonic()
    if left <= 0:
        raise p.PolicyError("P5_ACCOUNTING_DEADLINE")
    return min(default, left)


def tick():
    remaining(1.0)


def _stamp(fd):
    from dev_storage_fs import identity, stat_key
    return p.digest([identity(fd), stat_key(os.fstat(fd))])


class Trace:
    def __init__(self, root):
        self.root = str(Path(root).absolute())
        self.paths = {}
        self.complete = True

    def remember(self, fd):
        tick()
        try:
            path = os.readlink("/proc/self/fd/" + str(fd))
            if path == self.root:
                # Workspace identity is separately bound. Root membership is
                # captured only when a caller actually observes an absent leaf.
                return
            prefix = self.root + "/"
            if not path.startswith(prefix) or not p.safe_path(path[len(prefix):]):
                self.complete = False
                return
            relative = path[len(prefix):]
            stamp = _stamp(fd)
            old = self.paths.get(relative)
            if old is not None and old != stamp:
                self.complete = False
            if len(self.paths) >= MAX_PATHS and old is None:
                self.complete = False
                return
            self.paths[relative] = stamp
        except (OSError, p.PolicyError):
            self.complete = False

    def missing(self, fd):
        # Absence is proved by the containing directory, not by a missing
        # metadata record alone. The workspace root is not a durable proof
        # boundary for an arbitrary absent top-level name.
        try:
            if os.readlink("/proc/self/fd/" + str(fd)) == self.root:
                self.complete = False
            else:
                self.remember(fd)
        except OSError:
            self.complete = False


@contextmanager
def capture(root, deadline):
    trace = Trace(root)
    token = _ACTIVE.set(trace)
    try:
        with budget(deadline):
            yield trace
    finally:
        _ACTIVE.reset(token)


def remember(fd):
    trace = _ACTIVE.get()
    if trace is not None:
        trace.remember(fd)


def missing(fd):
    trace = _ACTIVE.get()
    if trace is not None:
        trace.missing(fd)


def active():
    return _ACTIVE.get() is not None


def include(trace):
    """Associate one shared read-only evidence snapshot with the active proof."""
    current = _ACTIVE.get()
    if current is None:
        return
    if current.root != trace.root or not trace.complete:
        current.complete = False
    for path, stamp in trace.paths.items():
        tick()
        old = current.paths.get(path)
        if (old is not None and old != stamp) or (old is None and len(current.paths) >= MAX_PATHS):
            current.complete = False
        else:
            current.paths[path] = stamp


def probe_evidence(repo, relative):
    """Reopen exact relative path without following links, crossing mounts or
    reading payload content. Directory stat covers membership, not descendants;
    each observed descendant is a separate proof member.
    """
    from dev_storage_fs import parent_dir, open_member, same_mount, stat_key
    tick()
    try:
        with parent_dir(repo, relative) as (parent, name):
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            directory = stat.S_ISDIR(info.st_mode)
            with open_member(parent, name, directory=directory, metadata_only=True) as fd:
                same_mount(fd, repo)
                before = os.fstat(fd)
                ident = identity_for(fd)
                after = os.fstat(fd)
                if stat_key(before) != stat_key(after):
                    return None
                return (p.digest([ident, stat_key(after)]), p.digest(ident), after.st_blocks * 512)
    except (OSError, p.PolicyError):
        return None


def identity_for(fd):
    from dev_storage_fs import identity
    return identity(fd)


def probe(repo, relative):
    evidence = probe_evidence(repo, relative)
    return evidence[0] if evidence is not None else None


class _OpenHow(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint64), ("mode", ctypes.c_uint64),
                ("resolve", ctypes.c_uint64)]


class ProofReader:
    """Invocation-local fast proof reopens on supported Linux architectures.

    openat2 resolves the whole relative name from the already opened root
    with NO_XDEV, NO_MAGICLINKS, NO_SYMLINKS and BENEATH. A second resolution
    compares the name association, not only the original descriptor. The
    kernel enforces the root mount for every component, so the root mount ID
    may be used for the identity digest without reopening fdinfo per path.

    Feature probing is restricted to the root itself. Once selected, an
    individual unsafe or failed resolution is never retried via a weaker
    path. Unsupported kernels retain the existing descriptor walk.
    """
    def __init__(self, repo):
        self.repo = repo
        self.backend = "descriptor-walk"
        self.root_identity = None
        if platform.system() != "Linux" or platform.machine() not in {"x86_64", "aarch64"}:
            return
        try:
            self.root_identity = identity_for(repo)
            self.syscall = ctypes.CDLL(None, use_errno=True).syscall
            self.syscall.restype = ctypes.c_long
            fd = self._open(".")
            try:
                if identity_for(fd) != self.root_identity:
                    return
            finally:
                os.close(fd)
            self.backend = "openat2"
        except (AttributeError, OSError, p.PolicyError):
            pass

    def _open(self, relative):
        # Linux openat2 syscall 437 is defined for the two admitted ABIs.
        # No path creation, write flag, mode or caller-provided resolve mask.
        how = _OpenHow(os.O_PATH | os.O_CLOEXEC, 0, 0x0f)
        fd = self.syscall(ctypes.c_long(437), ctypes.c_int(self.repo),
                          ctypes.c_char_p(os.fsencode(relative)), ctypes.byref(how),
                          ctypes.c_size_t(ctypes.sizeof(how)))
        if fd < 0:
            raise OSError(ctypes.get_errno(), "R01 proof resolution failed")
        return int(fd)

    def probe(self, relative):
        from dev_storage_fs import stat_key
        tick()
        if not p.safe_path(relative):
            return None
        if self.backend != "openat2":
            return probe_evidence(self.repo, relative)
        first = second = None
        try:
            first = self._open(relative)
            before = os.fstat(first)
            if (not (stat.S_ISREG(before.st_mode) or stat.S_ISDIR(before.st_mode))
                    or before.st_dev != self.root_identity["device"]):
                return None
            tick()
            second = self._open(relative)
            after = os.fstat(second)
            if stat_key(before) != stat_key(after) or stat_key(before) != stat_key(os.fstat(first)):
                return None
            ident = {"device": after.st_dev, "inode": after.st_ino,
                     "mount": self.root_identity["mount"]}
            return p.digest([ident, stat_key(after)]), p.digest(ident), after.st_blocks * 512
        except OSError:
            return None
        finally:
            if second is not None:
                os.close(second)
            if first is not None:
                os.close(first)
