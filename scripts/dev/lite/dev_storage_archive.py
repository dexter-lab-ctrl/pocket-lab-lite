"""Bounded P3 archive publication and restore primitives.

No executor authority is granted here. The manager holds source and provider
locks, supplies an exact admitted source descriptor and journals intent first.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
import gzip
import hashlib
import os
from pathlib import Path
import re
import stat
import tarfile
import time

import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_tree as tree
from dev_storage_fs import (MAX_PAYLOAD, absolute_dir, component, hash_fd, identity, mount_id,
                            open_member, rename_noreplace, require_private, stat_key)
from dev_storage_receipts import atomic_record, record, exists

LOCAL_DURABLE_FS = {"ext2", "ext3", "ext4", "xfs", "btrfs", "f2fs", "zfs", "overlay"}
NAS_FS = {"cifs", "smb3"}
MAX_MOUNTINFO = 1024 * 1024
MAX_ARCHIVE = MAX_PAYLOAD + 1024 * 1024
ARCHIVE_VERSION = "pocketlab-lite.dev-storage-archive/v1"
MEMBER = "payload.txt"


def mount_details(fd):
    wanted = mount_id(fd)
    try:
        with open("/proc/self/mountinfo", "rb") as stream:
            raw = stream.read(MAX_MOUNTINFO + 1)
        if len(raw) > MAX_MOUNTINFO:
            raise p.PolicyError("P3_MOUNT_OBSERVATION_LIMIT")
        for line in raw.decode().splitlines():
            left, right = line.split(" - ", 1)
            fields, tail = left.split(), right.split()
            if int(fields[0]) != wanted:
                continue
            mountpoint = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), fields[4])
            mount_root = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), fields[3])
            return {"filesystem": tail[0], "mountpoint": Path(mountpoint),
                    "mount_root": Path(mount_root), "device": fields[2],
                    "mount_identity": p.digest([fields[0], fields[2], fields[3], fields[4], tail[0], tail[1]])}
    except (OSError, ValueError, IndexError, UnicodeError) as exc:
        raise p.PolicyError("P3_MOUNT_OBSERVATION_UNAVAILABLE") from exc
    raise p.PolicyError("P3_MOUNT_OBSERVATION_UNAVAILABLE")


def assert_disjoint_local(fd, path, workspace_fd, workspace):
    """Detect a lexical or bind-mount alias into the protected workspace.

    Mount roots and device coordinates are inspected only, not emitted.
    The caller supplies already-open descriptors. Missing coordinates block
    rather than treating a different mount ID as independent storage.
    """
    left, right = mount_details(fd), mount_details(workspace_fd)
    try:
        def coordinate(details, location):
            return details["mount_root"] / Path(location).relative_to(details["mountpoint"])
        a, b = coordinate(left, path), coordinate(right, workspace)
        if left["device"] == right["device"] and (a == b or a.is_relative_to(b) or b.is_relative_to(a)):
            raise p.PolicyError("P4_ARCHIVE_WORKSPACE_ALIAS")
        if os.fstat(fd).st_dev == os.fstat(workspace_fd).st_dev and left["device"] != right["device"]:
            raise p.PolicyError("P4_ARCHIVE_WORKSPACE_IDENTITY_UNCERTAIN")
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, p.PolicyError):
            raise
        raise p.PolicyError("P4_ARCHIVE_WORKSPACE_IDENTITY_UNCERTAIN") from exc


def provider_identity(fd, path):
    details = mount_details(fd)
    return p.digest([str(path), identity(fd), details["mount_identity"]])


def nas_observation(root=None, expected_mount=None):
    """Explicit metadata-only probe; never creates or opens archive members.

    P2's authorization-blocked posture is not overridden by an environment
    variable or by an apparently writable SMB mount. Activation needs a
    separate qualified operator decision and destination authority.
    """
    result = {"provider": "nas", "enabled": False, "fallback_allowed": False,
              "mount_present": None, "mount_identity_matches": None,
              "filesystem": None, "writable": None, "capacity_bytes": None,
              "reason": "P3_NAS_AUTHORIZATION_BLOCKED"}
    if not root or not expected_mount:
        result["reason"] = "P3_NAS_DISABLED"
        return result
    if not re.fullmatch(r"[a-f0-9]{64}", expected_mount):
        result["reason"] = "P3_NAS_MOUNT_ID_INVALID"
        return result
    try:
        path = Path(root)
        with absolute_dir(path) as fd:
            details = mount_details(fd)
            result["mount_present"] = details["filesystem"] in NAS_FS
            result["filesystem"] = details["filesystem"] if result["mount_present"] else None
            result["mount_identity_matches"] = bool(result["mount_present"]
                and details["mount_identity"] == expected_mount
                and (path == details["mountpoint"] or path.is_relative_to(details["mountpoint"])))
            if not result["mount_identity_matches"]:
                result["reason"] = "P3_NAS_MOUNT_UNPROVEN"
                return result
            values = os.fstatvfs(fd)
            result["capacity_bytes"] = values.f_bavail * values.f_frsize if values.f_frsize > 0 else None
            # No test write is allowed during observation; a mount flag is
            # not proof of SMB server-side authorization.
            result["writable"] = None if not hasattr(os, "ST_RDONLY") else not bool(values.f_flag & os.ST_RDONLY)
    except (OSError, p.PolicyError, ValueError):
        result["mount_present"] = False
        result["reason"] = "P3_NAS_UNAVAILABLE"
    return result


@contextmanager
def local_provider(root, workspace, *, qualification=False):
    if not root:
        raise p.PolicyError("P3_ARCHIVE_ROOT_REQUIRED")
    path, workspace = Path(root), Path(workspace)
    if (not path.is_absolute() or path == workspace or path.is_relative_to(workspace)
            or workspace.is_relative_to(path)):
        raise p.PolicyError("P3_ARCHIVE_ROOT_OVERLAP")
    with absolute_dir(path) as fd:
        require_private(fd)
        details = mount_details(fd)
        if details["filesystem"] not in LOCAL_DURABLE_FS:
            if not qualification:
                raise p.PolicyError("P3_LOCAL_PROVIDER_UNSUPPORTED")
            from dev_storage_allocation import allocation_binding_active, require_active_mount
            if not allocation_binding_active():
                raise p.PolicyError("P3_LOCAL_PROVIDER_UNSUPPORTED")
            require_active_mount(fd)
        yield fd, provider_identity(fd, path)


def provider_stable(fd, root, expected):
    with absolute_dir(Path(root)) as observed:
        require_private(observed)
        if (provider_identity(fd, Path(root)) != expected
                or provider_identity(observed, Path(root)) != expected):
            raise p.PolicyError("P3_DESTINATION_CHANGED")


def require_capacity(fd, peak, policy, *, reserve_bytes=None,
                     inode_min_free_percent=None):
    if type(peak) is not int or peak < 0:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN")
    try:
        values = os.fstatvfs(fd)
    except OSError as exc:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN") from exc
    budget = policy["budgets"]
    reserve = budget["routine_reserve_bytes"] if reserve_bytes is None else reserve_bytes
    inode_floor = (budget["inode_min_free_percent"]
                   if inode_min_free_percent is None else inode_min_free_percent)
    if type(reserve) is not int or reserve < 0 or type(inode_floor) is not int or not 0 <= inode_floor <= 100:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN")
    if values.f_frsize <= 0 or values.f_bavail < 0 or values.f_files <= 0 or values.f_favail < 0:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN")
    if (hasattr(os, "ST_RDONLY") and values.f_flag & os.ST_RDONLY):
        raise p.PolicyError("P3_DESTINATION_READ_ONLY")
    if (values.f_bavail * values.f_frsize < max(reserve, peak)
            or values.f_favail < 8
            or values.f_favail * 100 < values.f_files * inode_floor):
        raise p.PolicyError("P3_CAPACITY_INSUFFICIENT")


def archive_filename(fmt):
    if fmt == "tar":
        return "archive.tar"
    if fmt == "tar.gz":
        return "archive.tar.gz"
    raise p.PolicyError("P3_ARCHIVE_FORMAT_UNSUPPORTED")


def write_archive(fd, source_fd, member, fmt):
    before = os.fstat(source_fd)
    if (member["name"] != MEMBER or before.st_size != member["size"]
            or before.st_size > MAX_PAYLOAD or before.st_nlink != 1):
        raise p.PolicyError("P3_SOURCE_CHANGED")
    header = tarfile.TarInfo(member["name"])
    header.size, header.mode, header.mtime = member["size"], 0o600, 0
    header.uid = header.gid = 0
    header.type = tarfile.REGTYPE
    h = hashlib.sha256()
    deadline = time.monotonic() + 30
    os.lseek(source_fd, 0, os.SEEK_SET)
    with os.fdopen(os.dup(fd), "wb") as raw:
        with (gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0)
              if fmt == "tar.gz" else nullcontext(raw)) as out:
            out.write(header.tobuf(format=tarfile.USTAR_FORMAT))
            remaining = member["size"]
            while remaining:
                chunk = os.read(source_fd, min(remaining, 1024 * 1024))
                if not chunk or time.monotonic() > deadline:
                    raise p.PolicyError("P3_SOURCE_CHANGED_OR_TIMEOUT")
                h.update(chunk)
                out.write(chunk)
                remaining -= len(chunk)
            out.write(b"\0" * ((-member["size"]) % 512 + 1024))
        raw.flush()
        os.fsync(raw.fileno())
    if (os.read(source_fd, 1) or h.hexdigest() != member["sha256"]
            or stat_key(before) != stat_key(os.fstat(source_fd))):
        raise p.PolicyError("P3_SOURCE_CHANGED")


def verify_tar(fd, manifest, *, restore_fd=None):
    """Strict single-member USTAR; no generic extraction or PAX extensions."""
    if manifest.get("schema_version") in {"pocketlab-lite.dev-storage-archive/v2", "pocketlab-lite.dev-storage-archive/v3"}:
        return verify_general_tar(fd, manifest, restore_fd=restore_fd)
    members = manifest["members"]
    if len(members) != 1 or members[0]["name"] != MEMBER:
        raise p.PolicyError("P3_ARCHIVE_MEMBER_UNSUPPORTED")
    expected = members[0]
    if not 0 <= expected["size"] <= MAX_PAYLOAD:
        raise p.PolicyError("P3_ARCHIVE_EXPANSION_LIMIT")
    before = os.fstat(fd)
    if hash_fd(fd, MAX_ARCHIVE) != manifest["archive_digest"]:
        raise p.PolicyError("P3_ARCHIVE_DIGEST_MISMATCH")
    deadline = time.monotonic() + 30
    os.lseek(fd, 0, os.SEEK_SET)
    with os.fdopen(os.dup(fd), "rb") as raw:
        with (gzip.GzipFile(fileobj=raw, mode="rb") if manifest["format"] == "tar.gz"
              else nullcontext(raw)) as stream:
            def exact(n):
                if time.monotonic() > deadline:
                    raise p.PolicyError("P3_ARCHIVE_TIMEOUT")
                data = stream.read(n)
                if len(data) != n:
                    raise p.PolicyError("P3_ARCHIVE_TRUNCATED")
                return data
            try:
                block = exact(512)
                if block[257:263] != b"ustar\0":
                    raise p.PolicyError("P3_ARCHIVE_FORMAT_UNSUPPORTED")
                header = tarfile.TarInfo.frombuf(block, "utf-8", "strict")
                if (header.type != tarfile.REGTYPE or header.name != expected["name"]
                        or header.size != expected["size"] or header.linkname
                        or header.mode != 0o600 or header.uid != 0 or header.gid != 0):
                    raise p.PolicyError("P3_ARCHIVE_MEMBER_MISMATCH")
                h = hashlib.sha256()
                remaining = expected["size"]
                while remaining:
                    chunk = exact(min(remaining, 1024 * 1024))
                    h.update(chunk)
                    if restore_fd is not None:
                        view = memoryview(chunk)
                        while view:
                            written = os.write(restore_fd, view)
                            if written <= 0:
                                raise p.PolicyError("P3_RESTORE_WRITE_FAILED")
                            view = view[written:]
                    remaining -= len(chunk)
                if (h.hexdigest() != expected["sha256"]
                        or any(exact((-expected["size"]) % 512 + 1024)) or stream.read(1)):
                    raise p.PolicyError("P3_ARCHIVE_INVENTORY_MISMATCH")
            except (tarfile.TarError, EOFError, gzip.BadGzipFile, UnicodeError) as exc:
                raise p.PolicyError("P3_ARCHIVE_CORRUPT") from exc
    if stat_key(before) != stat_key(os.fstat(fd)) or hash_fd(fd, MAX_ARCHIVE) != manifest["archive_digest"]:
        raise p.PolicyError("P3_ARCHIVE_CHANGED")
    return manifest


def bundle_name(operation_id):
    from dev_storage_planning import check_id
    return "archive-" + check_id(operation_id)


def verify_bundle(provider_fd, name, *, plan, expected_member, expected_archive_digest=None, restore_fd=None):
    with open_member(provider_fd, name, directory=True, private=True) as bundle:
        manifest = record(bundle, "manifest.json", "p3-archive")
        if (manifest["archive_id"] != plan["plan_id"] or manifest["plan_id"] != plan["plan_id"]
                or manifest["artifact_id"] != plan["artifact_id"]
                or manifest["producer_id"] != plan["producer_id"]
                or manifest["producer_run_id"] != plan["producer_run_id"]
                or manifest["logical_path"] != plan["logical_path"]
                or manifest["source_fingerprint"] != plan["source"]["fingerprint"]
                or manifest.get("profile") != plan.get("details", {}).get("profile")
                or manifest.get("authority") != plan.get("details", {}).get("authority")
                or (plan.get("details", {}).get("authority") is not None and manifest["schema_version"] != "pocketlab-lite.dev-storage-archive/v3")
                or manifest["members"] != (expected_member if isinstance(expected_member, list) else [expected_member])
                or ("details" in plan and (manifest["format"] != plan["details"]["format"]
                                           or manifest["sensitivity"] != plan["details"]["sensitivity"]))
                or (expected_archive_digest is not None and manifest["archive_digest"] != expected_archive_digest)):
            raise p.PolicyError("P3_ARCHIVE_ASSOCIATION_MISMATCH")
        filename = archive_filename(manifest["format"])
        with os.scandir(bundle) as entries:
            names = []
            for entry in entries:
                names.append(entry.name)
                if len(names) > 2:
                    raise p.PolicyError("P3_ARCHIVE_BUNDLE_UNEXPECTED_MEMBER")
        if set(names) != {"manifest.json", filename}:
            raise p.PolicyError("P3_ARCHIVE_BUNDLE_UNEXPECTED_MEMBER")
        with open_member(bundle, filename, private=True) as fd:
            verify_tar(fd, manifest, restore_fd=restore_fd)
        if record(bundle, "manifest.json", "p3-archive") != manifest:
            raise p.PolicyError("P3_ARCHIVE_MANIFEST_CHANGED")
        with open_member(provider_fd, name, directory=True, private=True) as current:
            if identity(current) != identity(bundle):
                raise p.PolicyError("P3_DESTINATION_CHANGED")
        return manifest


def publish(provider_fd, source_fd, *, plan, member, at, revalidate, checkpoint=lambda phase, data: None):
    """Durable no-clobber bundle publication; never removes source or partials."""
    oid = plan["plan_id"]
    final, staging = bundle_name(oid), ".partial-" + oid
    if exists(provider_fd, final) or exists(provider_fd, staging):
        raise p.PolicyError("P3_DESTINATION_CONFLICT")
    revalidate()
    os.mkdir(staging, 0o700, dir_fd=provider_fd)
    os.fsync(provider_fd)
    with open_member(provider_fd, staging, directory=True, private=True) as bundle:
        stage_identity = identity(bundle)
        checkpoint("stage", {"identity": p.digest(stage_identity)})
        general = isinstance(member, list)
        fmt = tree.format_for(member) if general else "tar.gz"
        filename = archive_filename(fmt)
        fd = os.open(filename, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=bundle)
        try:
            if general:
                write_general_archive(fd, source_fd, member, fmt)
            else:
                write_archive(fd, source_fd, member, fmt)
            archive_digest = tree._profile_hash(fd, profiles.limit("max_archive_bytes", tree.MAX_ARCHIVE) if general else MAX_ARCHIVE)
        finally:
            os.close(fd)
        manifest = {"schema_version": "pocketlab-lite.dev-storage-archive/v2" if general else ARCHIVE_VERSION, "archive_id": oid,
                    "artifact_id": plan["artifact_id"], "producer_id": plan["producer_id"],
                    "producer_run_id": plan["producer_run_id"], "logical_path": plan["logical_path"],
                    "source_fingerprint": plan["source"]["fingerprint"], "plan_id": oid,
                    "created_at": p.utc(at), "format": fmt, "archive_digest": archive_digest,
                    "members": member if general else [member],
                    "source_apparent_bytes": tree.validate_members(member) if general else member["size"],
                    "source_allocated_bytes": plan["estimate"]["current_allocation"],
                    "sensitivity": plan.get("details", {}).get("sensitivity", "routine"), "verification": "verified",
                    "restore_policy": "no-clobber-private-staging"}
        if plan.get("details", {}).get("profile"):
            manifest["profile"] = plan["details"]["profile"]
        if plan.get("details", {}).get("authority"):
            manifest["schema_version"] = "pocketlab-lite.dev-storage-archive/v3"
            manifest["authority"] = plan["details"]["authority"]
        atomic_record(bundle, "manifest.json", manifest, schema="p3-archive")
        os.fsync(bundle)
    verified = verify_bundle(provider_fd, staging, plan=plan, expected_member=member, expected_archive_digest=archive_digest)
    with open_member(provider_fd, staging, directory=True, private=True) as staged:
        if identity(staged) != stage_identity:
            raise p.PolicyError("P3_STAGE_CHANGED")
        checkpoint("ready", {"identity": p.digest(stage_identity), "manifest_digest": p.digest(verified), "archive_digest": archive_digest})
        revalidate()
        with open_member(provider_fd, staging, directory=True, private=True) as current:
            if identity(current) != stage_identity:
                raise p.PolicyError("P3_STAGE_CHANGED")
            rename_noreplace(provider_fd, staging, provider_fd, final)
        os.fsync(provider_fd)
        with open_member(provider_fd, final, directory=True, private=True) as final_fd:
            if identity(final_fd) != stage_identity:
                raise p.PolicyError("P3_STAGE_CHANGED")
            checkpoint("published", {"identity": p.digest(identity(final_fd))})
    published = verify_bundle(provider_fd, final, plan=plan, expected_member=member,
                              expected_archive_digest=archive_digest)
    revalidate()
    with open_member(provider_fd, final, directory=True, private=True) as current:
        if identity(current) != stage_identity:
            raise p.PolicyError("P3_DESTINATION_CHANGED")
    return published


def write_general_archive(fd, source_fd, members, fmt):
    """Strict streaming USTAR writer, with deterministic header metadata."""
    tree.validate_members(members)
    before = tree.observe(source_fd, members[0]["name"])
    if before["members"] != members:
        raise p.PolicyError("P3_SOURCE_CHANGED")
    deadline = time.monotonic() + profiles.limit("work_seconds", tree.WORK_SECONDS)
    with os.fdopen(os.dup(fd), "wb") as raw:
        with (gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0)
              if fmt == "tar.gz" else nullcontext(raw)) as out:
            for row in members:
                tree.tick(deadline)
                header = tarfile.TarInfo(row["name"])
                directory = row["type"] == "directory"
                header.size, header.mode, header.mtime = row["size"], 0o700 if directory else 0o600, 0
                header.uid = header.gid = 0
                header.type = tarfile.DIRTYPE if directory else tarfile.REGTYPE
                out.write(header.tobuf(format=tarfile.USTAR_FORMAT))
                if directory:
                    continue
                with tree.member_fd(source_fd, members, row) as member_fd:
                    initial = os.fstat(member_fd)
                    if identity(member_fd) != before["identities"][row["name"]]["identity"]:
                        raise p.PolicyError("P3_SOURCE_CHANGED")
                    os.lseek(member_fd, 0, os.SEEK_SET)
                    remaining, checksum = row["size"], hashlib.sha256()
                    while remaining:
                        tree.tick(deadline)
                        chunk = os.read(member_fd, min(remaining, 1024*1024))
                        if not chunk:
                            raise p.PolicyError("P3_SOURCE_CHANGED")
                        out.write(chunk)
                        checksum.update(chunk)
                        remaining -= len(chunk)
                    if (os.read(member_fd, 1) or checksum.hexdigest() != row["sha256"]
                            or stat_key(initial) != stat_key(os.fstat(member_fd))):
                        raise p.PolicyError("P3_SOURCE_CHANGED")
                    out.write(b"\0" * ((-row["size"]) % 512))
            out.write(b"\0" * 1024)
        raw.flush()
        os.fsync(raw.fileno())
    if tree.observe(source_fd, members[0]["name"]) != before:
        raise p.PolicyError("P3_SOURCE_CHANGED")


def verify_general_tar(fd, manifest, *, restore_fd=None):
    members = manifest["members"]
    tree.validate_members(members)
    if manifest["format"] != tree.format_for(members):
        raise p.PolicyError("P3_ARCHIVE_FORMAT_UNSUPPORTED")
    initial = os.fstat(fd)
    if tree._profile_hash(fd, profiles.limit("max_archive_bytes", tree.MAX_ARCHIVE)) != manifest["archive_digest"]:
        raise p.PolicyError("P3_ARCHIVE_DIGEST_MISMATCH")
    deadline = time.monotonic() + profiles.limit("work_seconds", tree.WORK_SECONDS)
    with os.fdopen(os.dup(fd), "rb") as raw:
        with (gzip.GzipFile(fileobj=raw, mode="rb") if manifest["format"] == "tar.gz"
              else nullcontext(raw)) as stream:
            def exact(size):
                tree.tick(deadline)
                chunk = stream.read(size)
                if len(chunk) != size:
                    raise p.PolicyError("P3_ARCHIVE_TRUNCATED")
                return chunk
            try:
                for row in members:
                    block = exact(512)
                    if block[257:263] != b"ustar\0":
                        raise p.PolicyError("P3_ARCHIVE_FORMAT_UNSUPPORTED")
                    header = tarfile.TarInfo.frombuf(block, "ascii", "strict")
                    directory = row["type"] == "directory"
                    if (header.name != row["name"] or header.size != row["size"] or header.linkname
                            or header.type != (tarfile.DIRTYPE if directory else tarfile.REGTYPE)
                            or header.mode != (0o700 if directory else 0o600)
                            or header.uid != 0 or header.gid != 0):
                        raise p.PolicyError("P3_ARCHIVE_MEMBER_MISMATCH")
                    with (tree.stage_member(restore_fd, members, row) if restore_fd is not None
                          else nullcontext(None)) as out:
                        remaining, checksum = row["size"], hashlib.sha256()
                        while remaining:
                            chunk = exact(min(remaining, 1024*1024))
                            checksum.update(chunk)
                            if out is not None:
                                tree.write_all(out, chunk)
                            remaining -= len(chunk)
                        if not directory and checksum.hexdigest() != row["sha256"]:
                            raise p.PolicyError("P3_ARCHIVE_MEMBER_MISMATCH")
                        if any(exact((-row["size"]) % 512)):
                            raise p.PolicyError("P3_ARCHIVE_PADDING_INVALID")
                if any(exact(1024)) or stream.read(1):
                    raise p.PolicyError("P3_ARCHIVE_INVENTORY_MISMATCH")
            except (tarfile.TarError, EOFError, gzip.BadGzipFile, UnicodeError) as exc:
                raise p.PolicyError("P3_ARCHIVE_CORRUPT") from exc
    if stat_key(initial) != stat_key(os.fstat(fd)) or tree._profile_hash(fd, profiles.limit("max_archive_bytes", tree.MAX_ARCHIVE)) != manifest["archive_digest"]:
        raise p.PolicyError("P3_ARCHIVE_CHANGED")
    if restore_fd is not None and tree.observe(restore_fd, members[0]["name"])["members"] != members:
        raise p.PolicyError("P3_RESTORE_VERIFICATION_FAILED")
    return manifest

def bundle_snapshot(provider_fd, name, fmt):
    """Cheap exact-object continuity check after full content verification."""
    with open_member(provider_fd, name, directory=True, private=True) as bundle:
        rows = {"bundle": [identity(bundle), stat_key(os.fstat(bundle))]}
        for member in ("manifest.json", archive_filename(fmt)):
            with open_member(bundle, member, private=True) as fd:
                rows[member] = [identity(fd), stat_key(os.fstat(fd))]
        return rows


def assert_bundle_snapshot(provider_fd, name, fmt, expected):
    if bundle_snapshot(provider_fd, name, fmt) != expected:
        raise p.PolicyError("P3_ARCHIVE_CHANGED")
