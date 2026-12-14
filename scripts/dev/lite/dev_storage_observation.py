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
import os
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
