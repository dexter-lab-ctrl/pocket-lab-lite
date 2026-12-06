"""Bounded cooperative coordination for documentation tool cache consumers.

Existing roots are not adopted into storage execution authority. This lock
covers the actual installer cache download, verification and consumption.
Installed tools, external readers, unknown cache roots and all cache retirement
remain protected. No stale-PID lock stealing or persistent lock file.
"""
from contextlib import contextmanager
from functools import wraps
import errno
import fcntl
import os
from pathlib import Path
import stat
import time


MANAGED_GENERATIONS = Path(__file__).resolve().parents[3] / ".pocketlab-dev/tools/p4-cache-generations"


def reject_managed_installer_root(root):
    """Ordinary installer must not read or replace producer-owned generations.

    This is a cooperative lexical/canonical boundary, not evidence about
    arbitrary external readers or bind mounts.
    """
    root = Path(root).absolute().resolve()
    managed = MANAGED_GENERATIONS.resolve()
    if root == managed or root.is_relative_to(managed) or managed.is_relative_to(root):
        raise ValueError("P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN")


@contextmanager
def cache_scope(root, *, timeout=10):
    root = Path(root)
    if not root.is_absolute() or root.resolve() != root or root == Path("/"):
        raise ValueError("P4_CACHE_ROOT_INVALID")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        st = os.fstat(fd)
        if st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022:
            raise ValueError("P4_CACHE_ROOT_OWNERSHIP_UNCERTAIN")
        end = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EAGAIN, errno.EACCES):
                    raise
                if time.monotonic() >= end:
                    raise TimeoutError("P4_CACHE_BUSY") from None
                time.sleep(0.05)
        def stable():
            current = os.stat(root, follow_symlinks=False)
            if (current.st_dev, current.st_ino, current.st_uid) != (st.st_dev, st.st_ino, st.st_uid) or not stat.S_ISDIR(current.st_mode):
                raise ValueError("P4_CACHE_ROOT_CHANGED")
        stable()
        yield
        stable()
    finally:
        os.close(fd)


def coordinated_install(function):
    @wraps(function)
    def wrapped(tool, install_root, cache_root, arch, offline):
        reject_managed_installer_root(install_root)
        reject_managed_installer_root(cache_root)
        with cache_scope(Path(cache_root).absolute()):
            return function(tool, install_root, cache_root, arch, offline)
    return wrapped
