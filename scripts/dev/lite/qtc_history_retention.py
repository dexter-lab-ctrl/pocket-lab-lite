#!/usr/bin/env python3
"""Bounded cold-storage retention for protected QTC upgrade history.

This utility is deliberately independent of the enrollment publisher.  It has
only two fixed roots: the protected upgrade history on the local host and the
Pocket Lab Lite qualification archive on the mounted NAS.  It never accepts a
caller-selected filesystem path, trust anchor, transaction, or executable.

``archive`` keeps the current completed transaction and its rollback material
local.  Historical transaction payloads and complete historical bootstrap
records are copied to the NAS, verified, and then removed locally.  Transaction
directories themselves remain as compact metadata stubs because the publisher
uses their lineage records during recovery admission.

``preflight`` is read-only and proves whether the archive set is available and
whether the active local transaction remains complete.  ``rehydrate`` restores
archived objects to their exact protected paths with no-clobber semantics.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from typing import Iterable


SCHEMA = "pocketlab-lite.qtc-history-retention/v1"
RUN_PREFIX = "qtc-history-retention-"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
PRIVATE_NAME = re.compile(
    r"(^|/)(?:id_[^/]+|authorized_keys|[^/]+\.(?:key|pem|p12|pfx|secret|secrets))$",
    re.IGNORECASE,
)

UPGRADE_ROOT = Path("/opt/pocketlab-qualification/bootstrap/publisher-upgrade")
TRANSACTION_ROOT = UPGRADE_ROOT / "publisher/transactions"
HISTORY_ROOT = UPGRADE_ROOT / "history"
UPGRADE_STATE = Path("/etc/pocketlab-lite/qtc-upgrade-state.json")
BOOTSTRAP_STATE = UPGRADE_ROOT / "bootstrap-state.json"
PUBLICATION_STATE = Path("/etc/pocketlab-lite/qtc-publication-state.json")
NAS_ARCHIVE_ROOT = Path(
    "/mnt/pocketlab-nas/Pocket-Lab-Lite-Dev/archives/qualification"
)
LOCAL_INDEX = UPGRADE_ROOT / "history-retention-index.json"
UPGRADE_LOCK = UPGRADE_ROOT / ".qtc-upgrade.lock"
ENROLLMENT_LOCK = UPGRADE_ROOT.parent / ".qtc-enrollment.lock"

KEEP_TRANSACTION_PAYLOADS = {
    "previous/protected-source",
    "previous/reviewed-source.bundle",
    "replacement/protected-source",
    "replacement/reviewed-source.bundle",
}
ARCHIVE_WORKERS = 4


class RetentionError(RuntimeError):
    pass


def fail(code: str, detail: str = "") -> None:
    raise RetentionError(code + (":" + detail if detail else ""))


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            + "\n").encode("utf-8")


def write_json(path: Path, value: object, *, mode: int = 0o600) -> None:
    temporary = path.with_name("." + path.name + ".partial")
    if temporary.exists() or temporary.is_symlink():
        fail("QTC_RETENTION_PARTIAL_CONFLICT", str(temporary))
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        os.fchmod(fd, mode)
        data = json_bytes(value)
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                fail("QTC_RETENTION_MANIFEST_WRITE_FAILED", str(path))
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temporary, path)
    fsync_dir(path.parent)


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def path_digest(path: Path) -> str:
    return sha256_file(path)


def require_root() -> None:
    if os.geteuid() != 0:
        fail("QTC_RETENTION_ROOT_REQUIRED")


def require_fixed_dir(path: Path, *, mode: int = 0o700, owner: int = 0) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        fail("QTC_RETENTION_PATH_MISSING", str(path))
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != owner
            or stat.S_IMODE(info.st_mode) != mode):
        fail("QTC_RETENTION_CUSTODY_INVALID", str(path))


def require_mount() -> dict[str, str]:
    if not NAS_ARCHIVE_ROOT.is_dir() or NAS_ARCHIVE_ROOT.is_symlink():
        fail("QTC_RETENTION_NAS_UNAVAILABLE", str(NAS_ARCHIVE_ROOT))
    try:
        output = subprocess.check_output(
            ["findmnt", "-n", "-T", str(NAS_ARCHIVE_ROOT), "-o", "FSTYPE,SOURCE,TARGET"],
            text=True, stderr=subprocess.STDOUT, timeout=10,
        ).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        fail("QTC_RETENTION_NAS_MOUNT_UNPROVEN", str(exc))
    fields = output.split(None, 2)
    if len(fields) != 3 or fields[0] not in {"cifs", "smb3"}:
        fail("QTC_RETENTION_NAS_MOUNT_UNPROVEN", output)
    try:
        usage = shutil.disk_usage(NAS_ARCHIVE_ROOT)
    except OSError as exc:
        fail("QTC_RETENTION_NAS_CAPACITY_UNKNOWN", str(exc))
    return {"filesystem": fields[0], "source": fields[1], "target": fields[2],
            "available_bytes": str(usage.free), "total_bytes": str(usage.total)}


def acquire_locks() -> list[int]:
    fds: list[int] = []
    for path in (UPGRADE_LOCK, ENROLLMENT_LOCK):
        try:
            fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
        except OSError as exc:
            for previous in fds:
                os.close(previous)
            fail("QTC_RETENTION_LOCK_UNAVAILABLE", str(path))
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(fd)
            for previous in fds:
                os.close(previous)
            fail("QTC_RETENTION_ACTIVE_OPERATION", str(path))
        fds.append(fd)
    return fds


def release_locks(fds: Iterable[int]) -> None:
    for fd in fds:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        fail("QTC_RETENTION_STATE_INVALID", str(path))
    if not isinstance(value, dict):
        fail("QTC_RETENTION_STATE_INVALID", str(path))
    return value


def current_transaction() -> str:
    state = read_json(UPGRADE_STATE)
    transaction = state.get("transaction_id")
    if (state.get("status") != "COMPLETED" or not isinstance(transaction, str)
            or not HEX64.fullmatch(transaction)):
        fail("QTC_RETENTION_ACTIVE_TRANSACTION_INVALID")
    transaction_path = TRANSACTION_ROOT / transaction
    require_fixed_dir(transaction_path)
    for relative in (
            "previous/protected-source",
            "previous/reviewed-source.bundle",
            "replacement/reviewed-source.bundle",
    ):
        if not (transaction_path / relative).exists():
            fail("QTC_RETENTION_ACTIVE_ROLLBACK_MATERIAL_MISSING", relative)
        reject_unsafe_tree(transaction_path / relative)
    return transaction


def reject_unsafe_name(relative: str) -> None:
    normalized = relative.replace(os.sep, "/")
    if normalized.startswith("/") or ".." in normalized.split("/"):
        fail("QTC_RETENTION_PATH_TRAVERSAL", relative)
    if PRIVATE_NAME.search(normalized):
        fail("QTC_RETENTION_SENSITIVE_FILE", relative)
    if normalized.endswith(("-wal", "-shm")):
        fail("QTC_RETENTION_ACTIVE_DATABASE", relative)


def is_regenerable_cache(relative: str) -> bool:
    normalized = relative.replace(os.sep, "/")
    return (normalized == "__pycache__" or "/__pycache__/" in "/" + normalized
            or normalized.endswith(".pyc"))


def reject_unsafe_tree(root: Path) -> None:
    if root.is_symlink():
        fail("QTC_RETENTION_SYMLINK", str(root))
    if not root.exists():
        fail("QTC_RETENTION_PATH_MISSING", str(root))
    for path in iter_entries(root)[1:]:
        relative = str(path.relative_to(root)).replace(os.sep, "/")
        if is_regenerable_cache(relative):
            continue
        reject_unsafe_name(relative)
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            fail("QTC_RETENTION_SYMLINK", str(path))
        if not stat.S_ISDIR(info.st_mode) and not stat.S_ISREG(info.st_mode):
            fail("QTC_RETENTION_UNSUPPORTED_FILE", str(path))
        if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
            fail("QTC_RETENTION_HARDLINK", str(path))


def iter_entries(root: Path) -> list[Path]:
    entries = [root]
    for directory, directories, files in os.walk(root, topdown=True, followlinks=False):
        directories.sort()
        files.sort()
        relative_directory = Path(directory).relative_to(root)
        directories[:] = [
            name for name in directories
            if not is_regenerable_cache(str(relative_directory / name))
        ]
        files = [
            name for name in files
            if not is_regenerable_cache(str(relative_directory / name))
        ]
        for name in directories + files:
            entries.append(Path(directory) / name)
    return entries


def record_entry(path: Path, root: Path, *, include_hash: bool = True) -> dict:
    relative = "." if path == root else str(path.relative_to(root)).replace(os.sep, "/")
    reject_unsafe_name(relative if relative != "." else root.name)
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode):
        fail("QTC_RETENTION_SYMLINK", str(path))
    if stat.S_ISDIR(info.st_mode):
        return {"path": relative, "type": "directory", "size": 0,
                "mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid,
                "gid": info.st_gid, "mtime_ns": info.st_mtime_ns,
                "sha256": None}
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        fail("QTC_RETENTION_UNSUPPORTED_FILE", str(path))
    digest = sha256_file(path) if include_hash else None
    return {"path": relative, "type": "file", "size": info.st_size,
            "mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid,
            "gid": info.st_gid, "mtime_ns": info.st_mtime_ns,
            "sha256": digest}


def inventory(root: Path, *, include_hash: bool = True) -> list[dict]:
    reject_unsafe_tree(root)
    rows = [record_entry(path, root, include_hash=include_hash)
            for path in iter_entries(root)]
    return rows


class DigestWriter:
    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.count = 0

    def write(self, data: bytes) -> int:
        self.digest.update(data)
        self.count += len(data)
        return self.stream.write(data)

    def flush(self) -> None:
        self.stream.flush()


class DigestReader:
    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.count = 0

    def read(self, size: int = -1) -> bytes:
        data = self.stream.read(size)
        if data:
            self.digest.update(data)
            self.count += len(data)
        return data


def tar_info(row: dict) -> tarfile.TarInfo:
    info = tarfile.TarInfo(row["path"])
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mode = row["mode"]
    info.mtime = row["mtime_ns"] // 1_000_000_000
    info.type = tarfile.DIRTYPE if row["type"] == "directory" else tarfile.REGTYPE
    info.size = 0 if row["type"] == "directory" else row["size"]
    return info


def _write_archive_simple(root: Path, rows: list[dict], destination: Path) -> tuple[str, int]:
    """Stream each source file once while calculating its manifest hash."""
    partial = destination.with_name(destination.name + ".partial")
    if partial.exists() or partial.is_symlink() or destination.exists():
        fail("QTC_RETENTION_ARCHIVE_CONFLICT", str(destination))
    if not rows:
        fail("QTC_RETENTION_EMPTY_ARCHIVE", str(root))
    writer = None
    try:
        stream = partial.open("xb")
        writer = DigestWriter(stream)
        with tarfile.open(fileobj=writer, mode="w|gz", compresslevel=1) as archive:
            for row in sorted(rows, key=lambda value: value["path"]):
                source = root / row["path"]
                info = tar_info(row)
                if row["type"] == "directory":
                    archive.addfile(info)
                    continue
                reader = DigestReader(source.open("rb"))
                try:
                    archive.addfile(info, reader)
                finally:
                    reader.stream.close()
                row["sha256"] = reader.digest.hexdigest()
                if reader.count != row["size"]:
                    fail("QTC_RETENTION_SOURCE_CHANGED", str(source))
        stream.flush()
        os.fsync(stream.fileno())
    except (OSError, tarfile.TarError) as exc:
        fail("QTC_RETENTION_ARCHIVE_WRITE_FAILED", str(exc))
    finally:
        if writer is not None:
            writer.stream.close()
    digest, size = writer.digest.hexdigest(), writer.count
    os.replace(partial, destination)
    fsync_dir(destination.parent)
    return digest, size


def compare_inventory(root: Path, expected: list[dict]) -> None:
    observed = inventory(root)
    if observed != expected:
        fail("QTC_RETENTION_SOURCE_CHANGED", str(root))


def verify_stat_inventory(root: Path, rows: list[dict]) -> None:
    for row in rows:
        path = root / row["path"]
        try:
            info = path.lstat()
        except OSError as exc:
            fail("QTC_RETENTION_SOURCE_CHANGED", str(path))
        expected_type = stat.S_ISDIR(info.st_mode) and "directory" or "file"
        if (expected_type != row["type"]
                or (expected_type == "file" and info.st_size != row["size"])
                or stat.S_IMODE(info.st_mode) != row["mode"]
                or info.st_uid != row["uid"] or info.st_gid != row["gid"]
                or info.st_mtime_ns != row["mtime_ns"]):
            fail("QTC_RETENTION_SOURCE_CHANGED", str(path))


def safe_remove(path: Path) -> int:
    if path.is_symlink():
        fail("QTC_RETENTION_SYMLINK", str(path))
    if not path.exists():
        return 0
    before = directory_bytes(path)
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()
    return before


def directory_bytes(path: Path) -> int:
    total = 0
    for item in iter_entries(path):
        if item.is_file() and not item.is_symlink():
            total += item.stat().st_size
    return total


@dataclass(frozen=True)
class ArchiveItem:
    kind: str
    item_id: str
    source_root: Path
    restore_root: Path
    archive_root_name: str
    remove_paths: tuple[Path, ...]


def planned_items(active_transaction: str) -> list[ArchiveItem]:
    items: list[ArchiveItem] = []
    for directory in sorted(TRANSACTION_ROOT.iterdir(), key=lambda p: p.name):
        if directory.name == active_transaction:
            continue
        if directory.is_symlink() or not HEX64.fullmatch(directory.name):
            fail("QTC_RETENTION_TRANSACTION_CUSTODY_INVALID", str(directory))
        require_fixed_dir(directory)
        members = tuple(directory / relative for relative in sorted(KEEP_TRANSACTION_PAYLOADS)
                        if (directory / relative).exists())
        if members:
            items.append(ArchiveItem("transaction", directory.name, directory, directory,
                                     "transaction-" + directory.name, members))
    for directory in sorted(HISTORY_ROOT.iterdir(), key=lambda p: p.name):
        if directory.is_symlink() or not HEX64.fullmatch(directory.name):
            fail("QTC_RETENTION_HISTORY_CUSTODY_INVALID", str(directory))
        require_fixed_dir(directory)
        items.append(ArchiveItem("history", directory.name, directory, HISTORY_ROOT,
                                 "history-" + directory.name, (directory,)))
    return items


def item_rows(item: ArchiveItem) -> list[dict]:
    if item.kind == "history":
        rows = [row for row in inventory(item.source_root, include_hash=False)
                if row["path"] != "."]
        return [{**row, "path": row["path"]} for row in rows]
    rows: list[dict] = []
    for member in item.remove_paths:
        base = item.source_root
        for row in inventory(member, include_hash=False):
            prefix = str(member.relative_to(base)).replace(os.sep, "/")
            relative = prefix if row["path"] == "." else prefix + "/" + row["path"]
            rows.append({**row, "path": relative})
    return sorted(rows, key=lambda row: row["path"])


def run_manifest(run_dir: Path) -> dict:
    path = run_dir / "run-manifest.json"
    if not path.is_file() or path.is_symlink():
        fail("QTC_RETENTION_RUN_MANIFEST_MISSING", str(path))
    return read_json(path)


def write_item_metadata(item_dir: Path, manifest: dict, rows: list[dict], archive_digest: str) -> None:
    files_jsonl = item_dir / "files.jsonl"
    with files_jsonl.open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
    files_digest = sha256_file(files_jsonl)
    manifest = dict(manifest)
    manifest.update({
        "archive_digest": archive_digest,
        "files_manifest": "files.jsonl",
        "files_manifest_sha256": files_digest,
        "files": rows,
        "file_count": len(rows),
        "file_bytes": sum(row["size"] for row in rows if row["type"] == "file"),
        "status": "ARCHIVED_VERIFIED",
    })
    write_json(item_dir / "manifest.json", manifest)
    (item_dir / "archive.sha256").write_text(archive_digest + "  payload.tar.gz\n", encoding="ascii")
    (item_dir / "manifest.sha256").write_text(
        sha256_file(item_dir / "manifest.json") + "  manifest.json\n", encoding="ascii")
    (item_dir / "files.sha256").write_text(files_digest + "  files.jsonl\n", encoding="ascii")
    (item_dir / "README.txt").write_text(
        "Protected QTC historical retention item.\n"
        "Restore with the fixed qtc_history_retention.py rehydrate command; do not extract manually.\n"
        f"kind={manifest['kind']}\nitem_id={manifest['item_id']}\n"
        f"restore_root={manifest['restore_root']}\n",
        encoding="utf-8",
    )
    for path in item_dir.iterdir():
        if path.is_file():
            os.chmod(path, 0o600)
    fsync_dir(item_dir)


def archive_one(item: ArchiveItem, run_dir: Path, current_transaction: str,
                source_identity: dict) -> dict:
    item_dir = run_dir / ("transactions" if item.kind == "transaction" else "history") / item.archive_root_name
    item_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    rows = item_rows(item)
    archive_path = item_dir / "payload.tar.gz"
    archive_digest, archive_size = _write_archive_simple(item.source_root, rows, archive_path)
    verify_stat_inventory(item.source_root, rows)
    manifest = {
        "schema_version": SCHEMA,
        "kind": item.kind,
        "item_id": item.item_id,
        "run_id": run_dir.name.removeprefix(RUN_PREFIX),
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source_root": str(item.source_root),
        "restore_root": str(item.restore_root),
        "archive_file": "payload.tar.gz",
        "archive_size": archive_size,
        "current_transaction_id": current_transaction,
        "effective_upgrade_state": source_identity,
        "remove_paths": [str(path) for path in item.remove_paths],
    }
    write_item_metadata(item_dir, manifest, rows, archive_digest)
    return {"kind": item.kind, "item_id": item.item_id,
            "archive": str(item_dir.relative_to(run_dir)),
            "archive_digest": archive_digest,
            "file_count": len(rows),
            "file_bytes": sum(row["size"] for row in rows if row["type"] == "file"),
            "local_remove_paths": [str(path) for path in item.remove_paths]}


def archive() -> dict:
    require_root()
    require_fixed_dir(UPGRADE_ROOT)
    require_fixed_dir(TRANSACTION_ROOT)
    require_fixed_dir(HISTORY_ROOT)
    nas = require_mount()
    locks = acquire_locks()
    try:
        active = current_transaction()
        state = read_json(UPGRADE_STATE)
        source_identity = {
            "transaction_id": state.get("transaction_id"),
            "status": state.get("status"),
            "package_identity": state.get("replacement", {}).get("package_identity"),
            "source_commit": state.get("replacement", {}).get("source_commit"),
            "source_tree": state.get("replacement", {}).get("source_tree"),
        }
        items = planned_items(active)
        run_id = utc_now()
        run_dir = NAS_ARCHIVE_ROOT / (RUN_PREFIX + run_id)
        if run_dir.exists() or run_dir.is_symlink():
            fail("QTC_RETENTION_RUN_CONFLICT", str(run_dir))
        run_dir.mkdir(mode=0o700)
        (run_dir / "transactions").mkdir(mode=0o700)
        (run_dir / "history").mkdir(mode=0o700)
        write_json(run_dir / "run-manifest.json", {
            "schema_version": SCHEMA, "run_id": run_id,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "source_root": str(UPGRADE_ROOT), "nas": nas,
            "active_transaction_id": active,
            "transaction_count": len([i for i in items if i.kind == "transaction"]),
            "history_count": len([i for i in items if i.kind == "history"]),
            "status": "PLANNED", "items": [],
        })
        completed: dict[str, dict] = {}
        with ThreadPoolExecutor(max_workers=ARCHIVE_WORKERS,
                                thread_name_prefix="qtc-retention") as executor:
            futures = {
                executor.submit(archive_one, item, run_dir, active, source_identity): item
                for item in items
            }
            for future in as_completed(futures):
                item = futures[future]
                completed[item.item_id] = future.result()
                results = [completed[planned.item_id] for planned in items
                           if planned.item_id in completed]
                write_json(run_dir / "run-manifest.json", {
                    "schema_version": SCHEMA, "run_id": run_id,
                    "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    "source_root": str(UPGRADE_ROOT), "nas": nas,
                    "active_transaction_id": active,
                    "transaction_count": len([i for i in items if i.kind == "transaction"]),
                    "history_count": len([i for i in items if i.kind == "history"]),
                    "status": "ARCHIVES_VERIFIED", "items": results,
                })
        results = [completed[item.item_id] for item in items]
        reclaimed = 0
        for item, result in zip(items, results):
            if item.kind == "history":
                reclaimed += safe_remove(item.source_root)
            else:
                for path in item.remove_paths:
                    reclaimed += safe_remove(path)
        final = read_json(run_dir / "run-manifest.json")
        final["status"] = "ARCHIVED_VERIFIED_AND_REMOVED"
        final["local_bytes_reclaimed"] = reclaimed
        final["active_transaction_preserved"] = str(TRANSACTION_ROOT / active)
        write_json(run_dir / "run-manifest.json", final)
        write_json(LOCAL_INDEX, {
            "schema_version": SCHEMA, "status": "ARCHIVED_VERIFIED_AND_REMOVED",
            "run_id": run_id, "run_path": str(run_dir),
            "run_manifest_sha256": sha256_file(run_dir / "run-manifest.json"),
            "active_transaction_id": active,
            "local_bytes_reclaimed": reclaimed,
            "archive_items": len(results),
            "rehydration": "required before accessing archived payloads or history",
        }, mode=0o600)
        return {"status": "QTC_HISTORY_ARCHIVED", "run_id": run_id,
                "run_path": str(run_dir), "items": len(results),
                "local_bytes_reclaimed": reclaimed,
                "active_transaction": active, "production_access": False,
                "qualification_execution": "not_started"}
    finally:
        release_locks(locks)


def verify_item(item_dir: Path) -> dict:
    manifest = read_json(item_dir / "manifest.json")
    if manifest.get("schema_version") != SCHEMA:
        fail("QTC_RETENTION_MANIFEST_SCHEMA_INVALID", str(item_dir))
    archive_path = item_dir / manifest.get("archive_file", "")
    if not archive_path.is_file() or archive_path.is_symlink():
        fail("QTC_RETENTION_ARCHIVE_MISSING", str(archive_path))
    actual_digest = sha256_file(archive_path)
    if actual_digest != manifest.get("archive_digest"):
        fail("QTC_RETENTION_ARCHIVE_DIGEST_MISMATCH", str(archive_path))
    archive_checksum = item_dir / "archive.sha256"
    if (not archive_checksum.is_file()
            or archive_checksum.read_text(encoding="ascii")
            != actual_digest + "  payload.tar.gz\n"):
        fail("QTC_RETENTION_ARCHIVE_CHECKSUM_INVALID", str(item_dir))
    files_path = item_dir / manifest.get("files_manifest", "")
    if not files_path.is_file() or sha256_file(files_path) != manifest.get("files_manifest_sha256"):
        fail("QTC_RETENTION_FILE_MANIFEST_DIGEST_MISMATCH", str(item_dir))
    try:
        listed = [json.loads(line) for line in files_path.read_text(encoding="utf-8").splitlines()]
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        fail("QTC_RETENTION_FILE_MANIFEST_INVALID", str(item_dir))
    if listed != manifest.get("files"):
        fail("QTC_RETENTION_FILE_MANIFEST_INVALID", str(item_dir))
    manifest_checksum = item_dir / "manifest.sha256"
    if (not manifest_checksum.is_file()
            or manifest_checksum.read_text(encoding="ascii")
            != sha256_file(item_dir / "manifest.json") + "  manifest.json\n"):
        fail("QTC_RETENTION_MANIFEST_CHECKSUM_INVALID", str(item_dir))
    rows = manifest.get("files")
    if not isinstance(rows, list):
        fail("QTC_RETENTION_FILE_MANIFEST_INVALID", str(item_dir))
    return manifest


def preflight() -> dict:
    require_root()
    require_fixed_dir(UPGRADE_ROOT)
    require_fixed_dir(TRANSACTION_ROOT)
    require_fixed_dir(HISTORY_ROOT)
    require_mount()
    active = current_transaction()
    if not LOCAL_INDEX.is_file() or LOCAL_INDEX.is_symlink():
        fail("QTC_RETENTION_INDEX_MISSING")
    index = read_json(LOCAL_INDEX)
    run_dir = Path(index.get("run_path", ""))
    if run_dir.parent != NAS_ARCHIVE_ROOT or not run_dir.name.startswith(RUN_PREFIX):
        fail("QTC_RETENTION_INDEX_PATH_INVALID")
    manifest = run_manifest(run_dir)
    if manifest.get("status") != "ARCHIVED_VERIFIED_AND_REMOVED":
        fail("QTC_RETENTION_ARCHIVE_INCOMPLETE")
    verified = 0
    for item in manifest.get("items", []):
        item_dir = run_dir / item["archive"]
        verify_item(item_dir)
        verified += 1
    return {"status": "QTC_HISTORY_REHYDRATION_AVAILABLE",
            "run_id": manifest["run_id"], "items_verified": verified,
            "active_transaction": active,
            "active_transaction_complete": True,
            "message": "Archived history is available; no local state was changed.",
            "production_access": False, "qualification_execution": "not_started"}


def extract_verified(item_dir: Path, manifest: dict) -> Path:
    temporary = UPGRADE_ROOT / (".retention-restore-" + manifest["kind"] + "-" + manifest["item_id"])
    if temporary.exists() or temporary.is_symlink():
        fail("QTC_RETENTION_RESTORE_TEMP_CONFLICT", str(temporary))
    temporary.mkdir(mode=0o700)
    try:
        with tarfile.open(item_dir / manifest["archive_file"], mode="r:gz") as archive:
            rows = manifest["files"]
            expected = {row["path"]: row for row in rows}
            seen: set[str] = set()
            for member in archive:
                name = member.name
                reject_unsafe_name(name)
                if name not in expected or name in seen or member.issym() or member.islnk() \
                        or not (member.isdir() or member.isfile()):
                    fail("QTC_RETENTION_ARCHIVE_MEMBER_INVALID", name)
                row = expected[name]
                if member.isdir() != (row["type"] == "directory") or member.size != row["size"]:
                    fail("QTC_RETENTION_ARCHIVE_MEMBER_MISMATCH", name)
                target = temporary / name
                if member.isdir():
                    target.mkdir(mode=row["mode"], parents=True, exist_ok=False)
                else:
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    stream = archive.extractfile(member)
                    if stream is None:
                        fail("QTC_RETENTION_ARCHIVE_MEMBER_INVALID", name)
                    with target.open("xb") as output:
                        shutil.copyfileobj(stream, output, length=1024 * 1024)
                    os.chmod(target, row["mode"])
                    if sha256_file(target) != row["sha256"]:
                        fail("QTC_RETENTION_ARCHIVE_MEMBER_DIGEST_MISMATCH", name)
                seen.add(name)
            if seen != set(expected):
                fail("QTC_RETENTION_ARCHIVE_INVENTORY_MISMATCH", str(item_dir))
        return temporary
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def merge_no_clobber(source: Path, destination: Path) -> None:
    if source.is_symlink() or destination.is_symlink():
        fail("QTC_RETENTION_RESTORE_SYMLINK", str(destination))
    if source.is_dir():
        if destination.exists():
            if not destination.is_dir():
                fail("QTC_RETENTION_RESTORE_CONFLICT", str(destination))
        else:
            destination.mkdir(mode=0o700)
        for child in sorted(source.iterdir(), key=lambda p: p.name):
            merge_no_clobber(child, destination / child.name)
        return
    if destination.exists():
        fail("QTC_RETENTION_RESTORE_CONFLICT", str(destination))
    os.replace(source, destination)


def rehydrate() -> dict:
    require_root()
    require_fixed_dir(UPGRADE_ROOT)
    require_fixed_dir(TRANSACTION_ROOT)
    require_fixed_dir(HISTORY_ROOT)
    require_mount()
    locks = acquire_locks()
    try:
        state = preflight()
        run_dir = Path(read_json(LOCAL_INDEX)["run_path"])
        run = run_manifest(run_dir)
        restored = 0
        for item in run["items"]:
            item_dir = run_dir / item["archive"]
            manifest = verify_item(item_dir)
            temporary = extract_verified(item_dir, manifest)
            try:
                if manifest["kind"] == "history":
                    destination = HISTORY_ROOT / manifest["item_id"]
                else:
                    destination = TRANSACTION_ROOT / manifest["item_id"]
                merge_no_clobber(temporary, destination)
                restored += 1
            finally:
                shutil.rmtree(temporary, ignore_errors=True)
        return {"status": "QTC_HISTORY_REHYDRATED", "run_id": state["run_id"],
                "items_restored": restored, "active_transaction": state["active_transaction"],
                "production_access": False, "qualification_execution": "not_started"}
    finally:
        release_locks(locks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("archive", "preflight", "rehydrate"))
    args = parser.parse_args(argv)
    try:
        result = {"archive": archive, "preflight": preflight, "rehydrate": rehydrate}[args.command]()
    except RetentionError as exc:
        print(json.dumps({"status": "ENROLLMENT_BLOCKED", "reason_codes": [str(exc)],
                          "sanitized": True, "production_access": False,
                          "qualification_execution": "not_started"}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
