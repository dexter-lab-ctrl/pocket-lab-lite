#!/usr/bin/env python3
"""Producer-owned lifecycle metadata and safe finalization for docs tests.

P1A intentionally manages only the exact scratch directory created by one
documentation invocation.  It does not expire old roots, inspect age, touch
shared Playwright/MCP output, or clean unknown artifacts.
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any, Iterator, Mapping
import uuid


SCHEMA_VERSION = 1
PRODUCER = "pocketlab-lite.docs-playwright"
REPOSITORY = "dexter-lab-ctrl/pocket-lab-lite"
RUN_ID_RE = re.compile(r"^[0-9a-f]{32}$")
MAX_OWNED_ENTRIES = 200_000


class LifecycleSafetyError(RuntimeError):
    """Raised when ownership or path safety cannot be established."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def configured_scratch_root(repo_root: Path) -> Path:
    """Resolve the existing development scratch contract without hardcoding /tmp."""

    for variable in ("POCKETLAB_DEV_TMPDIR", "TMPDIR", "TMP", "TEMP"):
        value = os.environ.get(variable, "").strip()
        if not value:
            continue
        candidate = Path(value).expanduser()
        if not candidate.is_absolute():
            candidate = repo_root / candidate
        # Keep the configured path visible until _real_directory can reject a
        # symlinked component instead of silently authorizing its target.
        return candidate.absolute()
    return (repo_root / ".pocketlab-dev" / "tmp").absolute()


def _real_directory(path: Path, *, create: bool = False) -> Path:
    path = path.absolute()
    for candidate in (path, *path.parents):
        if candidate.exists() and candidate.is_symlink():
            raise LifecycleSafetyError(
                f"configured lifecycle path contains a symlink component: {candidate}"
            )
    if create:
        path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir() or path.is_symlink():
        raise LifecycleSafetyError(f"configured lifecycle path is not a real directory: {path}")
    if not os.access(path, os.W_OK | os.X_OK):
        raise LifecycleSafetyError(f"configured lifecycle path is not writable: {path}")
    return path.resolve()


def _git_identity(repo_root: Path) -> dict[str, str]:
    repo_root = repo_root.resolve()
    result = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--show-toplevel", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise LifecycleSafetyError("documentation lifecycle requires a Git repository")
    values = result.stdout.splitlines()
    if len(values) != 2 or Path(values[0]).resolve() != repo_root:
        raise LifecycleSafetyError("documentation lifecycle repository identity changed")
    head = values[1].strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", head):
        raise LifecycleSafetyError("documentation lifecycle Git identity is invalid")
    return {"repository": REPOSITORY, "repository_root": str(repo_root), "head_sha": head}


def _process_identity(pid: int) -> dict[str, Any] | None:
    """Return a PID plus a Linux start identity, or None when it is gone."""

    if pid <= 0:
        return None
    stat_path = Path("/proc") / str(pid) / "stat"
    try:
        raw = stat_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        return {
            "pid": pid,
            "start_identity": None,
            "process_group_id": None,
            "identity_reliable": False,
            "unresolved_reason": exc.__class__.__name__,
        }
    try:
        after_name = raw.rsplit(")", 1)[1].strip().split()
        start_ticks = after_name[19]
        process_group_id = os.getpgid(pid)
    except (IndexError, OSError, ValueError) as exc:
        return {
            "pid": pid,
            "start_identity": None,
            "process_group_id": None,
            "identity_reliable": False,
            "unresolved_reason": exc.__class__.__name__,
        }
    return {
        "pid": pid,
        "start_identity": f"proc-start:{start_ticks}",
        "process_group_id": process_group_id,
        "identity_reliable": True,
    }


def _assert_manifest_path(path: Path) -> Path:
    path = path.absolute()
    if path.parent.name != "manifests" or not RUN_ID_RE.fullmatch(path.stem):
        raise LifecycleSafetyError("ownership manifest path is outside the lifecycle manifest namespace")
    for candidate in (path, *path.parents):
        if candidate.exists() and candidate.is_symlink():
            raise LifecycleSafetyError("ownership manifest path contains a symlink component")
    return path


@contextlib.contextmanager
def _manifest_lock(manifest_path: Path) -> Iterator[None]:
    manifest_path = _assert_manifest_path(manifest_path)
    lock_path = manifest_path.with_name(manifest_path.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _atomic_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".partial", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _read_manifest(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise LifecycleSafetyError("ownership manifest is missing or is a symlink")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LifecycleSafetyError("ownership manifest is corrupt") from exc
    if not isinstance(payload, dict):
        raise LifecycleSafetyError("ownership manifest must be an object")
    if payload.get("schema_version") != SCHEMA_VERSION or payload.get("producer") != PRODUCER:
        raise LifecycleSafetyError("ownership manifest schema or producer is unsupported")
    run_id = payload.get("run_id")
    if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
        raise LifecycleSafetyError("ownership manifest run identity is invalid")
    cleanup = payload.get("cleanup")
    if not isinstance(cleanup, dict):
        raise LifecycleSafetyError("ownership manifest cleanup metadata is corrupt")
    if cleanup.get("receipt_path") != f"receipts/{run_id}.json":
        raise LifecycleSafetyError("ownership manifest receipt path is not canonical")
    leases = payload.get("active_leases")
    if not isinstance(leases, list):
        raise LifecycleSafetyError("ownership manifest lease metadata is corrupt")
    return payload


def _write_manifest_locked(path: Path, payload: Mapping[str, Any]) -> None:
    _atomic_json(path, payload)


def create_run(
    repo_root: Path,
    *,
    scratch_root: Path | None = None,
    evidence_root: Path | None = None,
    source_identity: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Allocate a unique run directory and its persistent ownership manifest."""

    repo_root = repo_root.resolve()
    identity = dict(source_identity or _git_identity(repo_root))
    if identity.get("repository_root") != str(repo_root):
        raise LifecycleSafetyError("source identity repository root does not match the current checkout")
    root = _real_directory(scratch_root or configured_scratch_root(repo_root), create=True)
    namespace = _real_directory(root / "playwright", create=True)
    evidence = _real_directory(
        evidence_root or repo_root / ".pocketlab-dev" / "validation" / "docs-scratch",
        create=True,
    )
    manifests = _real_directory(evidence / "manifests", create=True)
    _real_directory(evidence / "receipts", create=True)

    run_id = uuid.uuid4().hex
    owned = namespace / f"docs-{run_id}"
    try:
        owned.mkdir(mode=0o700)
        (owned / "tmp").mkdir(mode=0o700)
        (owned / "diagnostics").mkdir(mode=0o700)
        if owned.stat().st_dev != namespace.stat().st_dev:
            raise LifecycleSafetyError("documentation run crossed a filesystem boundary")
    except BaseException:
        if owned.exists() and not owned.is_symlink():
            shutil.rmtree(owned)
        raise

    manifest_path = manifests / f"{run_id}.json"
    owner = _process_identity(os.getpid())
    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "producer": PRODUCER,
        "run_id": run_id,
        "created_at": utc_now(),
        "completed_at": None,
        "lifecycle_state": "running",
        "repository": identity,
        "scratch_root": str(root),
        "owned_scratch_path": str(owned),
        "owner_process": owner or {"pid": os.getpid(), "start_identity": None, "identity_reliable": False},
        "owned_subprocesses": [],
        "active_leases": [],
        "server_ownership": "unowned-until-started",
        "disposable_artifacts": ["mkdocs-site", "mkdocs-temporary-files", "browser-temporary-files"],
        "preserved_artifacts": [
            "playwright-report",
            "junit-report",
            "failure-screenshots",
            "failure-traces",
            "failure-video",
            "mkdocs-diagnostics",
        ],
        "cleanup": {
            "status": "pending",
            "receipt_path": f"receipts/{run_id}.json",
        },
    }
    try:
        with _manifest_lock(manifest_path):
            if manifest_path.exists() or manifest_path.is_symlink():
                raise LifecycleSafetyError("documentation run identity already exists")
            _write_manifest_locked(manifest_path, manifest)
    except BaseException:
        if owned.exists() and not owned.is_symlink():
            shutil.rmtree(owned)
        raise
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def update_server_ownership(manifest_path: Path, ownership: str) -> None:
    if ownership not in {"external", "managed-or-reused", "owned"}:
        raise LifecycleSafetyError("unsupported documentation server ownership state")
    with _manifest_lock(manifest_path):
        manifest = _read_manifest(manifest_path)
        if manifest["lifecycle_state"] != "running":
            raise LifecycleSafetyError("cannot update a terminal documentation run")
        manifest["server_ownership"] = ownership
        _write_manifest_locked(manifest_path, manifest)


def register_process(manifest_path: Path, *, role: str, pid: int) -> None:
    if role not in {"playwright", "mkdocs"}:
        raise LifecycleSafetyError("unsupported documentation subprocess role")
    identity = _process_identity(pid)
    if identity is None:
        raise LifecycleSafetyError("cannot register a process that has already exited")
    with _manifest_lock(manifest_path):
        manifest = _read_manifest(manifest_path)
        if manifest["lifecycle_state"] != "running":
            raise LifecycleSafetyError("cannot register a process for a terminal documentation run")
        processes = list(manifest.get("owned_subprocesses") or [])
        if any(not isinstance(row, dict) for row in processes):
            raise LifecycleSafetyError("owned subprocess metadata is corrupt")
        processes = [
            row
            for row in processes
            if not (row.get("role") == role and row.get("pid") == pid)
        ]
        processes.append({"role": role, **identity})
        if len(processes) > 8:
            raise LifecycleSafetyError("documentation run owns too many subprocesses")
        manifest["owned_subprocesses"] = processes
        if role == "mkdocs":
            manifest["server_ownership"] = "owned"
        _write_manifest_locked(manifest_path, manifest)


def _owned_path(manifest: Mapping[str, Any]) -> tuple[Path, Path, Path]:
    root = Path(str(manifest.get("scratch_root") or ""))
    owned = Path(str(manifest.get("owned_scratch_path") or ""))
    run_id = str(manifest.get("run_id") or "")
    if not root.is_absolute() or not owned.is_absolute() or not RUN_ID_RE.fullmatch(run_id):
        raise LifecycleSafetyError("ownership manifest paths are not canonical")
    if root.is_symlink() or owned.is_symlink():
        raise LifecycleSafetyError("ownership manifest path is a symlink")
    for candidate in (root, root / "playwright", owned):
        for parent in (candidate, *candidate.parents):
            if parent.is_symlink():
                raise LifecycleSafetyError("ownership manifest path contains a symlink component")
            if parent == parent.anchor:
                break
    root = root.resolve(strict=False)
    owned = owned.resolve(strict=False)
    namespace = root / "playwright"
    expected = root / "playwright" / f"docs-{run_id}"
    if owned != expected or owned.parent != root / "playwright":
        raise LifecycleSafetyError("ownership manifest path is outside its exact run namespace")
    if not root.is_dir() or root.is_symlink() or not namespace.is_dir() or namespace.is_symlink():
        raise LifecycleSafetyError("configured scratch root is unavailable")
    if root.stat().st_dev != namespace.stat().st_dev:
        raise LifecycleSafetyError("scratch namespace crossed a filesystem boundary")
    return root, owned, expected


def _tracked_paths_under(repo_root: Path, owned: Path) -> bool:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "--cached", "-z"],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        raise LifecycleSafetyError("cannot revalidate tracked source identity")
    if not owned.is_relative_to(repo_root):
        return False
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        candidate = repo_root / Path(os.fsdecode(raw))
        if candidate.is_relative_to(owned):
            return True
    return False


def _inspect_owned_tree(owned: Path) -> int:
    if not owned.is_dir() or owned.is_symlink():
        raise LifecycleSafetyError("owned scratch root is missing or is a symlink")
    device = owned.stat().st_dev
    count = 0
    stack = [owned]
    while stack:
        current = stack.pop()
        with os.scandir(current) as entries:
            for entry in entries:
                count += 1
                if count > MAX_OWNED_ENTRIES:
                    raise LifecycleSafetyError("owned scratch root exceeds bounded cleanup admission")
                metadata = _entry_metadata(entry)
                if entry.is_symlink():
                    raise LifecycleSafetyError("owned scratch contains a symlink escape")
                if metadata.st_dev != device:
                    raise LifecycleSafetyError("owned scratch contains a nested mount")
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif not entry.is_file(follow_symlinks=False):
                    raise LifecycleSafetyError("owned scratch contains an unsupported special file")
    return count


def _entry_metadata(entry: os.DirEntry[str]) -> os.stat_result:
    return entry.stat(follow_symlinks=False)


def _active_owned_processes(manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    active: list[dict[str, Any]] = []
    for row in manifest.get("owned_subprocesses") or []:
        if not isinstance(row, dict):
            raise LifecycleSafetyError("owned subprocess metadata is corrupt")
        pid = row.get("pid")
        start_identity = row.get("start_identity")
        if not isinstance(pid, int) or not isinstance(start_identity, str):
            raise LifecycleSafetyError("owned subprocess identity is incomplete")
        actual = _process_identity(pid)
        if actual is None:
            continue
        if not actual.get("identity_reliable"):
            raise LifecycleSafetyError("owned subprocess identity cannot be revalidated")
        if actual.get("start_identity") == start_identity:
            active.append(row)
    return active


def _verify_owner_process(manifest: Mapping[str, Any]) -> None:
    owner = manifest.get("owner_process")
    current = _process_identity(os.getpid())
    if not isinstance(owner, dict) or current is None:
        raise LifecycleSafetyError("documentation owner process identity is unavailable")
    if (
        owner.get("pid") != current.get("pid")
        or not owner.get("identity_reliable")
        or owner.get("start_identity") != current.get("start_identity")
    ):
        raise LifecycleSafetyError("documentation owner process identity changed")


def _receipt_payload(
    manifest: Mapping[str, Any],
    *,
    outcome: str,
    exit_code: int,
    signal_number: int | None,
    lifecycle_state: str,
    cleanup_status: str,
    removed: bool,
    entry_count: int | None,
    diagnostics_preserved: bool,
    reason: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "producer": PRODUCER,
        "run_id": manifest["run_id"],
        "created_at": manifest["created_at"],
        "completed_at": manifest.get("completed_at"),
        "lifecycle_state": lifecycle_state,
        "test_outcome": {
            "status": outcome,
            "exit_code": exit_code,
            "signal": signal_number,
        },
        "server_ownership": manifest.get("server_ownership"),
        "cleanup": {
            "status": cleanup_status,
            "removed_owned_scratch": removed,
            "inspected_entry_count": entry_count,
        },
        "diagnostics_preserved": diagnostics_preserved,
    }
    if reason:
        payload["cleanup"]["reason"] = reason
    return payload


def _receipt_path(manifest_path: Path, manifest: Mapping[str, Any]) -> Path:
    evidence_root = manifest_path.parents[1]
    return evidence_root / str(manifest["cleanup"]["receipt_path"])


def _terminal_result(manifest_path: Path, manifest: Mapping[str, Any]) -> dict[str, Any]:
    receipt = _receipt_path(manifest_path, manifest)
    if not receipt.is_file() or receipt.is_symlink():
        raise LifecycleSafetyError("terminal documentation run is missing its cleanup receipt")
    try:
        payload = json.loads(receipt.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LifecycleSafetyError("cleanup receipt is corrupt") from exc
    if payload.get("run_id") != manifest.get("run_id"):
        raise LifecycleSafetyError("cleanup receipt run identity does not match manifest")
    return payload


def finalize_run(
    manifest_path: Path,
    *,
    outcome: str,
    exit_code: int,
    signal_number: int | None = None,
) -> dict[str, Any]:
    """Finalize one run, preserving failures and deleting only owned success scratch."""

    if outcome not in {"success", "failed", "startup-failure", "interrupted"}:
        raise LifecycleSafetyError("unsupported documentation test outcome")
    if not isinstance(exit_code, int):
        raise LifecycleSafetyError("documentation test exit code must be an integer")
    manifest_path = _assert_manifest_path(manifest_path)
    with _manifest_lock(manifest_path):
        manifest = _read_manifest(manifest_path)
        if manifest["lifecycle_state"] != "running":
            return _terminal_result(manifest_path, manifest)

        repo_data = manifest.get("repository")
        if not isinstance(repo_data, dict):
            raise LifecycleSafetyError("ownership manifest repository identity is corrupt")
        repo_root = Path(str(repo_data.get("repository_root") or ""))
        if repo_root.is_symlink() or not repo_root.is_dir():
            raise LifecycleSafetyError("repository identity is unavailable")
        current = _git_identity(repo_root)
        if current != repo_data:
            raise LifecycleSafetyError("repository identity changed before documentation finalization")

        _verify_owner_process(manifest)
        _root, owned, expected = _owned_path(manifest)
        if owned != expected:
            raise LifecycleSafetyError("owned scratch path identity changed")
        entry_count = _inspect_owned_tree(owned)
        if _tracked_paths_under(repo_root, owned):
            raise LifecycleSafetyError("owned scratch contains a tracked source path")
        active = _active_owned_processes(manifest)
        leases = manifest.get("active_leases") or []
        if leases:
            cleanup_status = "protected-active-lease"
            lifecycle_state = "protected"
            reason = "owned scratch has an unresolved active lease"
            removed = False
            preserve = True
        elif active:
            cleanup_status = "protected-active-owned-process"
            lifecycle_state = "protected"
            reason = "owned subprocess remains active"
            removed = False
            preserve = True
        elif outcome != "success" or exit_code != 0:
            cleanup_status = "preserved-diagnostics"
            lifecycle_state = "interrupted" if outcome == "interrupted" else "failed"
            reason = "test outcome was not a successful zero exit"
            removed = False
            preserve = True
        else:
            cleanup_status = "removed-owned-disposable-scratch"
            lifecycle_state = "completed"
            reason = None
            removed = False
            preserve = False

        if not preserve:
            try:
                if not getattr(shutil.rmtree, "avoids_symlink_attacks", True):
                    raise LifecycleSafetyError("platform cleanup cannot guarantee symlink safety")
                _root, owned, expected = _owned_path(manifest)
                if owned != expected:
                    raise LifecycleSafetyError("owned scratch path changed before cleanup")
                entry_count = _inspect_owned_tree(owned)
                if _tracked_paths_under(repo_root, owned):
                    raise LifecycleSafetyError("owned scratch became tracked before cleanup")
                shutil.rmtree(owned)
                if owned.exists() or owned.is_symlink():
                    raise LifecycleSafetyError("owned scratch remained after cleanup")
                removed = True
            except LifecycleSafetyError:
                cleanup_status = "protected-cleanup-safety-failure"
                lifecycle_state = "completed-cleanup-blocked"
                reason = "cleanup safety could not be revalidated"
                preserve = True
            except (OSError, PermissionError) as exc:
                cleanup_status = "cleanup-permission-or-filesystem-error"
                lifecycle_state = "completed-cleanup-blocked"
                reason = exc.__class__.__name__
                preserve = True

        completed_at = utc_now()
        manifest["completed_at"] = completed_at
        manifest["lifecycle_state"] = lifecycle_state
        manifest["test_outcome"] = {
            "status": outcome,
            "exit_code": exit_code,
            "signal": signal_number,
        }
        manifest["cleanup"] = {
            "status": cleanup_status,
            "receipt_path": manifest["cleanup"]["receipt_path"],
            "removed_owned_scratch": removed,
            "inspected_entry_count": entry_count,
        }
        receipt = _receipt_payload(
            manifest,
            outcome=outcome,
            exit_code=exit_code,
            signal_number=signal_number,
            lifecycle_state=lifecycle_state,
            cleanup_status=cleanup_status,
            removed=removed,
            entry_count=entry_count,
            diagnostics_preserved=preserve,
            reason=reason,
        )
        receipt["completed_at"] = completed_at
        _atomic_json(_receipt_path(manifest_path, manifest), receipt)
        _write_manifest_locked(manifest_path, manifest)
        return receipt


def manifest_summary(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Return only bounded, user-facing run information for wrapper output."""

    return {
        "run_id": manifest.get("run_id"),
        "lifecycle_state": manifest.get("lifecycle_state"),
        "server_ownership": manifest.get("server_ownership"),
        "owned_subprocess_count": len(manifest.get("owned_subprocesses") or []),
    }
