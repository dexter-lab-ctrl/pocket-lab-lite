"""P3 Linux/WSL filesystem primitives. No arbitrary-path removal interface."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import ctypes
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

from dev_storage_policy import PolicyError, digest, safe_path
import dev_storage_observation as observation

# Standard managed producer roots include bounded producer output plus the
# append-only qualification/dependency journals.  Keep traversal finite while
# leaving headroom for legitimate journal history; this is still a hard
# measurement boundary, not an unbounded filesystem walk.
MAX_ENTRIES = 8192
MAX_DEPTH = 16
MAX_SECONDS = 2.0
MAX_METADATA = 256 * 1024
MAX_PAYLOAD = 64 * 1024 * 1024
DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
FILE_FLAGS = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)


def _unsafe_member_diagnostic(name, info):
    """Emit bounded type diagnostics without disclosing the member name."""
    if os.environ.get("P4_CAPTURE_DIAGNOSTICS") != "1":
        return
    print("P4_OPEN_MEMBER_DIAGNOSTIC " + json.dumps({
        "member_digest": digest(name),
        "mode": stat.S_IMODE(info.st_mode),
        "uid": info.st_uid,
        "gid": info.st_gid,
        "size": info.st_size,
        "nlink": info.st_nlink,
        "device": info.st_dev,
        "inode": info.st_ino,
    }, sort_keys=True), file=sys.stderr)


def require_platform():
    if not all(hasattr(os, name) for name in ("O_DIRECTORY", "O_NOFOLLOW", "O_PATH")):
        raise PolicyError("P3_PLATFORM_UNSUPPORTED")
    if not Path("/proc/self/fdinfo").is_dir():
        raise PolicyError("P3_MOUNT_ID_UNAVAILABLE")


def mount_id(fd):
    try:
        with open(f"/proc/self/fdinfo/{fd}", "r", encoding="ascii") as stream:
            for line in stream:
                if line.startswith("mnt_id:"):
                    return int(line.split()[1])
    except (OSError, ValueError, UnicodeError):
        pass
    raise PolicyError("P3_MOUNT_ID_UNAVAILABLE")


def identity(fd):
    info = os.fstat(fd)
    return {"device": info.st_dev, "inode": info.st_ino, "mount": mount_id(fd)}


def stat_key(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_uid, info.st_gid, info.st_size, info.st_mtime_ns,
            info.st_ctime_ns, info.st_blocks]


def component(name):
    if not safe_path(name) or "/" in name:
        raise PolicyError("P3_PATH_INVALID")
    return name


def same_mount(fd, root):
    if identity(fd)["mount"] != identity(root)["mount"] or os.fstat(fd).st_dev != os.fstat(root).st_dev:
        raise PolicyError("P3_MOUNT_BOUNDARY")


@contextmanager
def absolute_dir(path):
    """Open all components without following links; no implicit creation."""
    require_platform()
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts or str(path) == "/":
        raise PolicyError("P3_ROOT_INVALID")
    fd = os.open("/", DIR_FLAGS)
    try:
        for part in path.parts[1:]:
            if part in ("", ".", ".."):
                raise PolicyError("P3_ROOT_INVALID")
            new = os.open(part, DIR_FLAGS, dir_fd=fd)
            info = os.fstat(new)
            if not stat.S_ISDIR(info.st_mode) or info.st_nlink < 2:
                os.close(new)
                raise PolicyError("P3_DIRECTORY_CUSTODY_INVALID")
            os.close(fd)
            fd = new
        yield fd
    finally:
        os.close(fd)


@contextmanager
def relative_dir(root, relative, *, create=False, private=False):
    if not safe_path(relative):
        raise PolicyError("P3_PATH_INVALID")
    fd = os.dup(root)
    try:
        for part in relative.split("/"):
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                    os.fsync(fd)
                except FileExistsError:
                    pass
            try:
                new = os.open(part, DIR_FLAGS, dir_fd=fd)
            except FileNotFoundError:
                observation.missing(fd)
                raise
            try:
                same_mount(new, root)
                info = os.fstat(new)
                if not stat.S_ISDIR(info.st_mode) or info.st_nlink < 2:
                    raise PolicyError("P3_DIRECTORY_CUSTODY_INVALID")
                if private:
                    require_private(new)
            except BaseException:
                os.close(new)
                raise
            os.close(fd)
            fd = new
        observation.remember(fd)
        yield fd
        observation.remember(fd)
    finally:
        os.close(fd)


def require_private(fd):
    info = os.fstat(fd)
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise PolicyError("P3_PRIVATE_OWNERSHIP_REQUIRED")


@contextmanager
def parent_dir(root, relative):
    if not safe_path(relative):
        raise PolicyError("P3_PATH_INVALID")
    parent, _, name = relative.rpartition("/")
    if not parent:
        yield root, name
    else:
        with relative_dir(root, parent) as fd:
            yield fd, name


@contextmanager
def open_member(parent, name, *, directory=False, metadata_only=False, private=False):
    component(name)
    parent_identity = identity(parent)
    try:
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        observation.missing(parent)
        raise
    if directory:
        if not stat.S_ISDIR(before.st_mode):
            raise PolicyError("P3_NOT_DIRECTORY")
    elif not stat.S_ISREG(before.st_mode):
        _unsafe_member_diagnostic(name, before)
        raise PolicyError("P3_UNSAFE_MEMBER")
    flags = DIR_FLAGS if directory else (os.O_PATH | os.O_NOFOLLOW if metadata_only else FILE_FLAGS)
    fd = os.open(name, flags, dir_fd=parent)
    try:
        after = os.fstat(fd)
        if directory and (not stat.S_ISDIR(after.st_mode) or after.st_nlink < 2):
            raise PolicyError("P3_DIRECTORY_CUSTODY_INVALID")
        if stat_key(before) != stat_key(after):
            raise PolicyError("P3_SOURCE_CHANGED")
        if identity(parent) != parent_identity:
            raise PolicyError("P3_PARENT_CHANGED")
        same_mount(fd, parent)
        if private:
            require_private(fd)
            if not directory and after.st_nlink != 1:
                raise PolicyError("P3_HARDLINK_AMBIGUITY")
        observation.remember(fd)
        yield fd
        observation.remember(fd)
    finally:
        changed = False
        try:
            changed = identity(parent) != parent_identity
        finally:
            os.close(fd)
        if changed:
            raise PolicyError("P3_PARENT_CHANGED")


def read_bounded(parent, name, limit=MAX_METADATA, *, private=True):
    with open_member(parent, name, private=private) as fd:
        before = os.fstat(fd)
        if before.st_size > limit or before.st_nlink != 1:
            raise PolicyError("P3_RECORD_LIMIT")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(limit + 1)
        if not raw or len(raw) > limit or stat_key(before) != stat_key(os.fstat(fd)):
            raise PolicyError("P3_RECORD_CHANGED_OR_LIMIT")
        return raw


def hash_fd(fd, limit=MAX_PAYLOAD, *, seconds=30):
    before = os.fstat(fd)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
        raise PolicyError("P3_PAYLOAD_LIMIT_OR_LINK")
    os.lseek(fd, 0, os.SEEK_SET)
    total = 0
    h = hashlib.sha256()
    deadline = time.monotonic() + observation.remaining(seconds)
    observation.remember(fd)
    while True:
        observation.tick()
        data = os.read(fd, 1024 * 1024)
        if not data:
            break
        total += len(data)
        if total > limit or time.monotonic() > deadline:
            raise PolicyError("P3_PAYLOAD_LIMIT")
        h.update(data)
    if total != before.st_size or stat_key(before) != stat_key(os.fstat(fd)):
        raise PolicyError("P3_SOURCE_CHANGED")
    os.lseek(fd, 0, os.SEEK_SET)
    observation.remember(fd)
    return h.hexdigest()


def rename_noreplace(source_fd, source, dest_fd, dest):
    """Linux atomic no-clobber rename, including directories. No fallback."""
    component(source)
    component(dest)
    try:
        rename = ctypes.CDLL(None, use_errno=True).renameat2
    except AttributeError as exc:
        raise PolicyError("P3_NOREPLACE_UNSUPPORTED") from exc
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(source_fd, os.fsencode(source), dest_fd, os.fsencode(dest), 1):
        error = ctypes.get_errno()
        if error in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
            raise PolicyError("P3_NOREPLACE_UNSUPPORTED")
        if error == errno.EEXIST:
            raise PolicyError("P3_DESTINATION_CONFLICT")
        raise OSError(error, "P3_RENAME_FAILED")


def measure(root, relative, *, deadline=None):
    """Stat-only bounded observation. Never reports guaranteed reclaimable bytes."""
    local_deadline = time.monotonic() + MAX_SECONDS
    deadline = min(deadline, local_deadline) if deadline is not None else local_deadline
    entries, apparent, allocated = 0, 0, 0
    seen = set()
    records = []
    hardlinks = False

    def visit(parent, name, logical, depth):
        nonlocal entries, apparent, allocated, hardlinks
        entries += 1
        if entries > MAX_ENTRIES or depth > MAX_DEPTH or time.monotonic() > deadline:
            raise PolicyError("P3_MEASUREMENT_LIMIT")
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        directory = stat.S_ISDIR(info.st_mode)
        with open_member(parent, name, directory=directory, metadata_only=True) as fd:
            same_mount(fd, root)
            initial = os.fstat(fd)
            # Device/inode pairs are scoped by the native mount identity.  The
            # same descriptor-bound mount check already rejects a crossing,
            # but retaining the mount in the allocation key prevents a future
            # caller from treating an inode alias from another mount as
            # verified shared allocation.
            native_mount = mount_id(fd)
            key = (initial.st_dev, initial.st_ino, native_mount)
            if not directory and initial.st_nlink != 1:
                hardlinks = True
            if key not in seen:
                seen.add(key)
                apparent += initial.st_size
                allocated += initial.st_blocks * 512
            records.append([logical, native_mount, stat_key(initial)])
            if directory:
                # Enumerate at most the remaining budget before sorting.
                names = []
                with os.scandir(fd) as children:
                    for entry in children:
                        if len(names) + entries >= MAX_ENTRIES or time.monotonic() > deadline:
                            raise PolicyError("P3_MEASUREMENT_LIMIT")
                        names.append(component(entry.name))
                for child in sorted(names):
                    visit(fd, child, logical + "/" + child, depth + 1)
            if stat_key(initial) != stat_key(os.fstat(fd)):
                raise PolicyError("P3_SOURCE_CHANGED")

    try:
        with parent_dir(root, relative) as (parent, name):
            visit(parent, name, ".", 0)
        return {"complete": not hardlinks, "apparent_bytes": apparent, "allocated_bytes": allocated,
                "fingerprint": digest(records), "entries": entries,
                "reason": "P3_HARDLINK_AMBIGUITY" if hardlinks else None}
    except (OSError, PolicyError) as exc:
        return {"complete": False, "apparent_bytes": None, "allocated_bytes": None,
                "fingerprint": None, "entries": min(entries, MAX_ENTRIES),
                "reason": str(exc) if isinstance(exc, PolicyError) else "P3_MEASUREMENT_UNAVAILABLE"}


@contextmanager
def descriptor_lease(fd, *, shared=False, timeout=1.0, cancelled=None,
                     busy="P3_LOCK_BUSY"):
    """Cooperative directory-inode lease, never a global reader-closure proof.

    Reopen the directory rather than dup its open file description: two
    acquisitions in the same process must contend just like separate processes.
    The kernel owns release, including process exit. No PID/expiry stealing.
    """
    if not 0 <= timeout <= 60:
        raise PolicyError("P4_LEASE_TIMEOUT_INVALID")
    expected = identity(fd)
    lease = os.open(".", DIR_FLAGS, dir_fd=fd)
    try:
        if identity(lease) != expected:
            raise PolicyError("P4_LEASE_IDENTITY_CHANGED")
        deadline = time.monotonic() + timeout
        mode = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        while True:
            if cancelled is not None and cancelled():
                raise PolicyError("P4_LEASE_CANCELLED")
            try:
                fcntl.flock(lease, mode | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EAGAIN, errno.EACCES):
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise PolicyError(busy) from None
                time.sleep(min(0.025, remaining))
        if identity(fd) != expected or identity(lease) != expected:
            raise PolicyError("P4_LEASE_IDENTITY_CHANGED")
        if cancelled is not None and cancelled():
            raise PolicyError("P4_LEASE_CANCELLED")
        yield expected
        if identity(fd) != expected or identity(lease) != expected:
            raise PolicyError("P4_LEASE_IDENTITY_CHANGED")
    finally:
        os.close(lease)


@contextmanager
def ordered_artifact_leases(descriptors, *, shared=False, timeout=1.0, cancelled=None):
    """Acquire sibling artifacts after the existing domain/namespace locks.

    Sort by mount and physical inode, not producer name or caller-selected path.
    Reject aliases (including different mount IDs for the same inode).
    Callers must still verify pathname/namespace and mount closure separately.
    """
    if not 0 <= timeout <= 60:
        raise PolicyError("P4_LEASE_TIMEOUT_INVALID")
    rows = []
    for fd in descriptors:
        if len(rows) >= 64:
            raise PolicyError("P4_LEASE_SCOPE_LIMIT")
        bound = identity(fd)
        rows.append(((bound["mount"], bound["device"], bound["inode"]), fd, bound))
    if len({(row[2]["device"], row[2]["inode"]) for row in rows}) != len(rows):
        raise PolicyError("P4_LEASE_ALIAS")
    deadline = time.monotonic() + timeout
    with ExitStack() as stack:
        for _, fd, bound in sorted(rows, key=lambda row: row[0]):
            current = stack.enter_context(descriptor_lease(
                fd, shared=shared, timeout=max(0, deadline - time.monotonic()),
                cancelled=cancelled))
            if current != bound:
                raise PolicyError("P4_LEASE_IDENTITY_CHANGED")
        for _, fd, bound in rows:
            if identity(fd) != bound:
                raise PolicyError("P4_LEASE_IDENTITY_CHANGED")
        yield
