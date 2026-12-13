"""Bounded cooperative coordination for documentation tool cache consumers.

Existing roots are not adopted into storage execution authority. This lock
covers the actual installer cache download, verification and consumption.
Installed tools, external readers, unknown cache roots and all cache retirement
remain protected. No stale-PID lock stealing or persistent lock file.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import re
from functools import wraps
import os
from pathlib import Path
import stat


MANAGED_GENERATIONS = Path(__file__).resolve().parents[3] / ".pocketlab-dev/tools/p4-cache-generations"


_MANAGED = ContextVar("p4_managed_cache_producer", default=None)


@contextmanager
def managed_process_scope():
    """Keep a managed-generation boundary through a child-process read.

    Ordinary installers have already been rejected by
    ``reject_managed_installer_root``.  This narrow scope is for producer or
    verification subprocesses that are explicitly running inside the managed
    generation context; it rechecks descriptor identity before and after the
    child lifetime and never creates lifecycle authority.
    """
    selected = _MANAGED.get()
    if selected is None:
        yield
        return
    from dev_storage_fs import absolute_dir, identity, require_private
    generation, namespace_fd, generation_fd, _tool_digest, _arch = selected
    with absolute_dir(generation.parent) as namespace, absolute_dir(generation) as current:
        require_private(namespace)
        require_private(current)
        if identity(namespace) != identity(namespace_fd) or identity(current) != identity(generation_fd):
            raise ValueError("P4_CACHE_ROOT_CHANGED")
    try:
        yield
    finally:
        with absolute_dir(generation.parent) as namespace, absolute_dir(generation) as current:
            require_private(namespace)
            require_private(current)
            if identity(namespace) != identity(namespace_fd) or identity(current) != identity(generation_fd):
                raise ValueError("P4_CACHE_ROOT_CHANGED")


@contextmanager
def managed_generation(repo, namespace_fd, generation_fd, run, tool, arch):
    """Producer-only cooperative reader boundary; caller owns both directory locks.

    This is not a lifecycle grant or an OS sandbox. Keep the namespace and
    generation descriptors live throughout downloads and offline readback.
    """
    from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
    import dev_storage_policy as p
    repo = Path(repo)
    if repo != p.ROOT or not re.fullmatch(r"[a-f0-9]{32}", run):
        raise ValueError("P4_CACHE_GENERATION_SCOPE_CHANGED")
    relative = ".pocketlab-dev/tools/p4-cache-generations"
    generation = repo / relative / run
    require_private(namespace_fd)
    require_private(generation_fd)
    with absolute_dir(repo) as root, relative_dir(root, relative) as current:
        if identity(current) != identity(namespace_fd):
            raise ValueError("P4_CACHE_ROOT_CHANGED")
        with relative_dir(current, run, private=True) as owned:
            if identity(owned) != identity(generation_fd):
                raise ValueError("P4_CACHE_ROOT_CHANGED")
    token = _MANAGED.set((generation, namespace_fd, generation_fd, p.digest(tool), arch))
    try:
        require_managed_generation(generation, tool, arch)
        yield
        require_managed_generation(generation, tool, arch)
    finally:
        _MANAGED.reset(token)


def require_managed_generation(root, tool, arch):
    from dev_storage_fs import absolute_dir, identity, require_private
    import dev_storage_policy as p
    selected = _MANAGED.get()
    root = Path(root)
    if selected is None or selected[0] != root or selected[3:] != (p.digest(tool), arch):
        raise ValueError("P4_MANAGED_CACHE_PRODUCER_REQUIRED")
    with absolute_dir(root.parent) as namespace, absolute_dir(root) as generation:
        require_private(namespace)
        require_private(generation)
        if identity(namespace) != identity(selected[1]) or identity(generation) != identity(selected[2]):
            raise ValueError("P4_CACHE_ROOT_CHANGED")
    return selected[2]


def reject_managed_installer_root(root):
    """Ordinary installer must not read or replace producer-owned generations.

    This is a cooperative lexical/canonical boundary, not evidence about
    arbitrary external readers or bind mounts.
    """
    lexical = Path(root).absolute()
    root = lexical.resolve()
    managed_lexical = MANAGED_GENERATIONS.absolute()
    managed = managed_lexical.resolve()
    if any(a == b or a.is_relative_to(b) or b.is_relative_to(a)
           for a in (lexical, root) for b in (managed_lexical, managed)):
        raise ValueError("P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN")
    if managed.exists():
        # Compare actual mount coordinates, not just path spelling. For a
        # prospective root, its nearest existing ancestor supplies the mount.
        from dev_storage_archive import assert_disjoint_local
        from dev_storage_fs import absolute_dir
        probe = root
        while not probe.exists():
            probe = probe.parent
        if probe == Path("/"):
            raise ValueError("P4_MANAGED_CACHE_INSTALLER_SCOPE_UNCERTAIN")
        with absolute_dir(managed) as protected:
            if probe.is_file():
                # A file may itself be a bind mount; its parent descriptor
                # cannot establish the file's mount identity. Ordinary tool
                # resolution must check the exact executable.
                with absolute_dir(probe.parent) as parent:
                    target = os.open(probe.name, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
                    try:
                        st = os.fstat(target)
                        if not stat.S_ISREG(st.st_mode):
                            raise ValueError("P4_MANAGED_CACHE_INSTALLER_SCOPE_UNCERTAIN")
                        assert_disjoint_local(target, root, protected, managed)
                    finally:
                        os.close(target)
            else:
                with absolute_dir(probe) as target:
                    assert_disjoint_local(target, root, protected, managed)


def reject_managed_install_targets(tool, root):
    """Check fixed ordinary consumer destinations, not merely install root."""
    root = Path(root)
    for target in (root, root / "bin", root / "bin" / str(tool["binary"]),
                   root / "receipts", root / "receipts" / (str(tool["id"]) + ".json"),
                   root / "venvs", root / "venvs" / str(tool["id"])):
        reject_managed_installer_root(target)


@contextmanager
def cache_scope(root, *, timeout=10):
    root = Path(root)
    if not root.is_absolute() or root.resolve() != root or root == Path("/"):
        raise ValueError("P4_CACHE_ROOT_INVALID")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    from dev_storage_fs import absolute_dir, descriptor_lease, identity
    import dev_storage_policy as p
    with absolute_dir(root) as fd:
        st = os.fstat(fd)
        if st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o022:
            raise ValueError("P4_CACHE_ROOT_OWNERSHIP_UNCERTAIN")
        bound = identity(fd)

        def stable():
            with absolute_dir(root) as current:
                if identity(current) != bound:
                    raise ValueError("P4_CACHE_ROOT_CHANGED")
                info = os.fstat(current)
                if info.st_uid != st.st_uid or stat.S_IMODE(info.st_mode) & 0o022:
                    raise ValueError("P4_CACHE_ROOT_OWNERSHIP_UNCERTAIN")

        try:
            with descriptor_lease(fd, timeout=timeout, busy="P4_CACHE_BUSY"):
                stable()
                yield
                stable()
        except p.PolicyError as exc:
            if str(exc) == "P4_CACHE_BUSY":
                raise TimeoutError("P4_CACHE_BUSY") from None
            raise


def coordinated_install(function):
    @wraps(function)
    def wrapped(tool, install_root, cache_root, arch, offline):
        reject_managed_install_targets(tool, install_root)
        reject_managed_installer_root(cache_root)
        with cache_scope(Path(cache_root).absolute()):
            # Re-admit the paths after acquiring the actual writer lease.
            # A path changing while waiting must not bypass the generation
            # boundary. This still does not establish external reader closure.
            reject_managed_install_targets(tool, install_root)
            reject_managed_installer_root(cache_root)
            result = function(tool, install_root, cache_root, arch, offline)
            reject_managed_install_targets(tool, install_root)
            reject_managed_installer_root(cache_root)
            return result
    return wrapped
