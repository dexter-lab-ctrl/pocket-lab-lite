"""Bounded exact-artifact filesystem operations; caller must hold producer authority.

Member names are portable ASCII USTAR paths, rooted at one logical member.
No symlinks, shared file allocation, special objects or mount transitions.
"""
from contextlib import contextmanager, ExitStack
import hashlib
import json
import os
import stat
import sys
import time
import tarfile

import dev_storage_policy as p
import dev_storage_observation as observation
import dev_storage_profiles as profiles
from dev_storage_fs import (open_member, identity, same_mount, stat_key, parent_dir,
                            component, hash_fd, DIR_FLAGS)

MAX_MEMBERS = 512
MAX_DEPTH = 16
MAX_PATH = 200
MAX_FILE = 256 * 1024**2
MAX_TOTAL = 512 * 1024**2
MAX_INVENTORY = 96 * 1024
MAX_ARCHIVE = MAX_TOTAL + 8 * 1024**2
WORK_SECONDS = 120
COMPRESSED = (".zip", ".tar.gz", ".tgz", ".gz", ".xz", ".zst", ".bz2", ".7z")


def _profile_hash(fd, limit):
    if profiles.active() is None:
        return hash_fd(fd, limit)
    return hash_fd(fd, limit, seconds=profiles.limit("hash_seconds", 30))


def tick(deadline):
    if time.monotonic() > deadline:
        raise p.PolicyError("P3_TREE_WORK_LIMIT")


def _unsafe_member_diagnostic(current, name):
    if os.environ.get("P4_CAPTURE_DIAGNOSTICS") != "1":
        return
    try:
        info = os.fstat(current)
        value = {
            "member_digest": p.digest(name),
            "mode": stat.S_IMODE(info.st_mode),
            "uid": info.st_uid,
            "gid": info.st_gid,
            "size": info.st_size,
            "nlink": info.st_nlink,
            "device": info.st_dev,
            "inode": info.st_ino,
        }
    except OSError:
        value = {"member_digest": p.digest(name), "stat": "unavailable"}
    print("P4_TREE_DIAGNOSTIC " + json.dumps(value, sort_keys=True), file=sys.stderr)


def member_name(name):
    if not p.safe_path(name) or len(name) > profiles.limit("max_path", MAX_PATH) or ".git" in name.casefold().split("/"):
        raise p.PolicyError("P3_MEMBER_PATH_INVALID")
    try:
        tarfile.TarInfo(name).tobuf(format=tarfile.USTAR_FORMAT, encoding="ascii", errors="strict")
    except (ValueError, UnicodeError) as exc:
        raise p.PolicyError("P3_MEMBER_PATH_INVALID") from exc
    return name


def validate_members(members):
    if not isinstance(members, list) or not 1 <= len(members) <= profiles.limit("max_members", MAX_MEMBERS):
        raise p.PolicyError("P3_MEMBER_LIMIT")
    seen, folded, total = {}, set(), 0
    for row in members:
        if not isinstance(row, dict) or set(row) != {"name", "type", "size", "sha256"}:
            raise p.PolicyError("P3_MEMBER_INVALID")
        name = member_name(row["name"])
        if name.casefold() in folded or name.count("/") > profiles.limit("max_depth", MAX_DEPTH):
            raise p.PolicyError("P3_MEMBER_COLLISION_OR_DEPTH")
        folded.add(name.casefold())
        parent = name.rpartition("/")[0]
        if seen and (not parent or seen.get(parent) != "directory"):
            raise p.PolicyError("P3_MEMBER_PARENT_INVALID")
        if not seen and parent:
            raise p.PolicyError("P3_MEMBER_ROOT_INVALID")
        if type(row["size"]) is not int or not 0 <= row["size"] <= profiles.limit("max_file_bytes", MAX_FILE):
            raise p.PolicyError("P3_MEMBER_SIZE_LIMIT")
        if row["type"] == "directory":
            if row["size"] != 0 or row["sha256"] is not None:
                raise p.PolicyError("P3_DIRECTORY_MEMBER_INVALID")
        elif row["type"] == "file":
            from dev_storage_planning import check_id
            check_id(row["sha256"])
            total += row["size"]
        else:
            raise p.PolicyError("P3_MEMBER_TYPE_INVALID")
        seen[name] = row["type"]
    if list(seen) != sorted(seen, key=lambda n: n.split("/")):
        raise p.PolicyError("P3_MEMBER_ORDER_INVALID")
    if total > profiles.limit("max_total_bytes", MAX_TOTAL) or len(p.canonical(members)) > profiles.limit("max_inventory_bytes", MAX_INVENTORY):
        raise p.PolicyError("P3_TREE_SIZE_LIMIT")
    return total


def observe(fd, logical_name):
    """Content and identity inventory. Does not open unknown special files."""
    deadline = time.monotonic() + observation.remaining(profiles.limit("work_seconds", WORK_SECONDS))
    members, identities = [], {}
    allocation, total = 0, 0
    def visit(current, name, depth):
        nonlocal allocation, total
        tick(deadline)
        observation.remember(current)
        if len(members) >= profiles.limit("max_members", MAX_MEMBERS) or depth > profiles.limit("max_depth", MAX_DEPTH):
            raise p.PolicyError("P3_TREE_MEMBER_LIMIT")
        member_name(name)
        same_mount(current, fd)
        before = os.fstat(current)
        directory = stat.S_ISDIR(before.st_mode)
        if not directory and not stat.S_ISREG(before.st_mode):
            _unsafe_member_diagnostic(current, name)
            raise p.PolicyError("P3_UNSAFE_MEMBER")
        if before.st_uid != os.geteuid() or stat.S_IMODE(before.st_mode) & 0o077:
            raise p.PolicyError("P3_PRIVATE_OWNERSHIP_REQUIRED")
        if not directory and before.st_nlink != 1:
            raise p.PolicyError("P3_HARDLINK_AMBIGUITY")
        size = 0 if directory else before.st_size
        total += size
        if size > profiles.limit("max_file_bytes", MAX_FILE) or total > profiles.limit("max_total_bytes", MAX_TOTAL):
            raise p.PolicyError("P3_TREE_SIZE_LIMIT")
        checksum = None if directory else _profile_hash(current, profiles.limit("max_file_bytes", MAX_FILE))
        members.append({"name": name, "type": "directory" if directory else "file",
                        "size": size, "sha256": checksum})
        identities[name] = {"identity": identity(current), "stat": stat_key(before)}
        allocation += before.st_blocks * 512
        if directory:
            names = []
            with os.scandir(current) as entries:
                for entry in entries:
                    tick(deadline)
                    if len(names) + len(members) >= profiles.limit("max_members", MAX_MEMBERS):
                        raise p.PolicyError("P3_TREE_MEMBER_LIMIT")
                    names.append(component(entry.name))
            for child in sorted(names):
                info = os.stat(child, dir_fd=current, follow_symlinks=False)
                with open_member(current, child, directory=stat.S_ISDIR(info.st_mode), private=True) as opened:
                    visit(opened, name + "/" + child, depth + 1)
        if stat_key(before) != stat_key(os.fstat(current)):
            raise p.PolicyError("P3_SOURCE_CHANGED")
        observation.remember(current)
    visit(fd, logical_name, 0)
    validate_members(members)
    return {"members": members, "identities": identities, "allocated": allocation,
            "apparent": total, "fingerprint": p.digest([members, identities])}


@contextmanager
def member_fd(root_fd, members, row):
    root = members[0]["name"]
    if row["name"] == root:
        yield root_fd
    else:
        relative = row["name"].removeprefix(root + "/")
        with parent_dir(root_fd, relative) as (parent, leaf):
            with open_member(parent, leaf, directory=row["type"] == "directory", private=True) as fd:
                same_mount(fd, root_fd)
                yield fd


def format_for(members):
    validate_members(members)
    return "tar" if (len(members) == 1 and members[0]["type"] == "file"
                     and members[0]["name"].lower().endswith(COMPRESSED)) else "tar.gz"


def write_all(fd, data):
    view = memoryview(data)
    while view:
        size = os.write(fd, view)
        if size <= 0:
            raise p.PolicyError("P3_WRITE_FAILED")
        view = view[size:]


def copy_file(source, out, row, deadline):
    os.lseek(source, 0, os.SEEK_SET)
    remaining = row["size"]
    checksum = hashlib.sha256()
    while remaining:
        tick(deadline)
        chunk = os.read(source, min(1024*1024, remaining))
        if not chunk:
            raise p.PolicyError("P3_SOURCE_CHANGED")
        checksum.update(chunk)
        write_all(out, chunk)
        remaining -= len(chunk)
    if os.read(source, 1) or checksum.hexdigest() != row["sha256"]:
        raise p.PolicyError("P3_SOURCE_CHANGED")
    os.fsync(out)


@contextmanager
def stage_member(root_fd, members, row):
    if row is members[0] or row["name"] == members[0]["name"]:
        yield None if row["type"] == "directory" else root_fd
        return
    relative = row["name"].removeprefix(members[0]["name"] + "/")
    with parent_dir(root_fd, relative) as (parent, leaf):
        if row["type"] == "directory":
            os.mkdir(leaf, 0o700, dir_fd=parent)
            with open_member(parent, leaf, directory=True, private=True) as fd:
                os.fsync(fd)
            os.fsync(parent)
            yield None
        else:
            fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
            try:
                yield fd
                os.fsync(fd)
                os.fsync(parent)
            finally:
                os.close(fd)


@contextmanager
def staging(parent, name, members):
    directory = members[0]["type"] == "directory"
    if directory:
        os.mkdir(name, 0o700, dir_fd=parent)
        os.fsync(parent)
        with open_member(parent, name, directory=True, private=True) as fd:
            yield fd
            os.fsync(fd)
    else:
        fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        try:
            os.fsync(parent)
            yield fd
            os.fsync(fd)
        finally:
            os.close(fd)


def copy_tree(source, dest, members):
    deadline = time.monotonic() + profiles.limit("work_seconds", WORK_SECONDS)
    validate_members(members)
    for row in members:
        tick(deadline)
        with stage_member(dest, members, row) as out:
            if out is not None:
                with member_fd(source, members, row) as current:
                    copy_file(current, out, row, deadline)
    if observe(dest, members[0]["name"])["members"] != members:
        raise p.PolicyError("P3_RESTORE_VERIFICATION_FAILED")


def retire(parent, name, root_fd, snapshot, *, record_effect=lambda _: None, before_member=lambda: None):
    """Remove only enumerated objects, deepest first; never remove unexpected data.

    The producer lock is required for the entire operation. Same-UID adversaries
    deliberately violating that lock are outside the local operator trust model.
    """
    members = snapshot["members"]
    root_name = members[0]["name"]
    if observe(root_fd, root_name) != snapshot:
        raise p.PolicyError("P3_SOURCE_CHANGED")
    deadline = time.monotonic() + profiles.limit("work_seconds", WORK_SECONDS)
    for row in reversed(members):
        tick(deadline)
        before_member()
        logical = row["name"]
        is_root = logical == root_name
        @contextmanager
        def location():
            with ExitStack() as stack:
                # Reopen the actual selected root from its admitted parent;
                # never delete through a detached/replaced ancestor.
                actual = stack.enter_context(open_member(parent, name,
                    directory=members[0]["type"] == "directory", private=True))
                if identity(actual) != snapshot["identities"][root_name]["identity"]:
                    raise p.PolicyError("P3_RETIRE_ROOT_CHANGED")
                if is_root:
                    yield parent, name
                    return
                parts = logical.removeprefix(root_name + "/").split("/")
                current, prefix = actual, root_name
                for component_name in parts[:-1]:
                    prefix += "/" + component_name
                    current = stack.enter_context(open_member(current, component_name, directory=True, private=True))
                    if identity(current) != snapshot["identities"][prefix]["identity"]:
                        raise p.PolicyError("P3_RETIRE_PARENT_CHANGED")
                yield current, parts[-1]
        with location() as (directory, leaf):
            is_dir = row["type"] == "directory"
            with open_member(directory, leaf, directory=is_dir, private=True) as fd:
                same_mount(fd, root_fd)
                expected = snapshot["identities"][logical]
                if identity(fd) != expected["identity"]:
                    raise p.PolicyError("P3_RETIRE_MEMBER_CHANGED")
                if is_dir:
                    # rmdir itself also rejects any unexpected member.
                    with os.scandir(fd) as entries:
                        if next(entries, None) is not None:
                            raise p.PolicyError("P3_RETIRE_UNEXPECTED_MEMBER")
                elif stat_key(os.fstat(fd)) != expected["stat"] or _profile_hash(fd, profiles.limit("max_file_bytes", MAX_FILE)) != row["sha256"]:
                    raise p.PolicyError("P3_RETIRE_MEMBER_CHANGED")
                current = os.stat(leaf, dir_fd=directory, follow_symlinks=False)
                if (current.st_dev, current.st_ino) != (os.fstat(fd).st_dev, os.fstat(fd).st_ino):
                    raise p.PolicyError("P3_RETIRE_MEMBER_CHANGED")
                (os.rmdir if is_dir else os.unlink)(leaf, dir_fd=directory)
                os.fsync(directory)
                record_effect(p.digest(logical))
