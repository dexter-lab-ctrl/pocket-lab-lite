#!/usr/bin/env python3
"""Resumable, run-owned coordinator for Trusted Lifecycle qualification.

The existing ``run-coordinated-runtime-qualification.py`` remains the fast
preflight entry point.  This controller supplies the continuation boundary
that preflight deliberately did not own: a durable, expiring run manifest;
explicit start/await/resume/cutover/recover/cleanup operations; and delegation
to the existing coordinated promotion owner for every mutable runtime action.

The manifest contains no session token, cookie, private key, signature, or
credential.  It is an operator checkpoint, not an authority.  ``cutover`` and
``recover`` still require the independently issued, exact-bound authorization
files consumed by ``coordinated_runtime_promotion``.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterator, Mapping
import zipfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


ROOT = Path(__file__).resolve().parents[3]
# Direct script execution places ``scripts/dev/lite`` on ``sys.path`` rather
# than the checkout root.  The controller intentionally imports the existing
# repository-owned qualification modules as a namespace package, so make the
# exact checkout root available without depending on the caller's cwd.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
RUNNER_PATH = ROOT / "scripts" / "dev" / "lite" / "run-coordinated-runtime-qualification.py"
PROMOTION = ROOT / "scripts" / "dev" / "lite" / "backend_runtime_promotion.py"
TRUST_BOOTSTRAP = ROOT / "scripts" / "dev" / "lite" / "qualification_trust_bootstrap.py"
MANIFEST_NAME = "qualification-run.json"
SCHEMA = "pocketlab.coordinated-runtime-qualification/v2"
# The qualification harness is intentionally long-lived enough for a human
# operator to pause between browser, device and runtime checkpoints.  This is
# a run lease, not an authorization grant.  The trust bootstrap bounds the
# same value to 24 hours and the explicit ``renew`` command extends an active
# run without resurrecting an expired checkpoint.
DEFAULT_TTL_MINUTES = 24 * 60
QUALIFICATION_OWNER_SESSION_IDLE_SECONDS = 7 * 24 * 60 * 60
QUALIFICATION_OWNER_SESSION_ABSOLUTE_SECONDS = 30 * 24 * 60 * 60
EXIT_SUCCESS = 0
EXIT_AWAITING_OPERATOR = 3
EXIT_FAILED = 2
EXIT_BLOCKED = 4

QUALIFICATION_ASSURANCE_PROFILE = "security-assurance-runner"
QUALIFICATION_ASSURANCE_KEY_DIR = ".pocketlab-qualification"

# Candidate review owns only the isolated OPA process.  Once the review lane
# is stopped, the live promotion owner starts and quiesces the complete
# run-owned runtime through the same qualification PM2 shim.  Keep this list
# finite and explicit: the shim must never become an unrestricted process
# controller.
COORDINATED_PM2_SERVICES = (
    "pocket-nats",
    "pocket-opa",
    "pocket-worker",
    "pocket-api",
    "pocket-node-agent",
    "caddy-proxy",
    "pocket-telemetry",
    "pocketlab-core-supervisor",
    "pocketlab-runtime-reconciler",
)


class QualificationControllerError(RuntimeError):
    """A bounded, sanitized qualification-controller failure."""

    def __init__(self, reason_code: str, message: str):
        super().__init__(message)
        self.reason_code = reason_code
        self.message = message


def _runner():
    """Load the existing runner without duplicating its setup primitives."""
    spec = importlib.util.spec_from_file_location("pocketlab_coordinated_runner", RUNNER_PATH)
    if spec is None or spec.loader is None:
        raise QualificationControllerError("runner_unavailable", "The coordinated qualification runner is unavailable.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _promotion_module():
    """Load the existing native promotion owner without duplicating it."""
    module_name = "pocketlab_backend_runtime_promotion"
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(module_name, PROMOTION)
    if spec is None or spec.loader is None:
        raise QualificationControllerError("promotion_owner_unavailable", "The native promotion owner is unavailable.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _expiry(minutes: int = DEFAULT_TTL_MINUTES) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def _apply_qualification_owner_lifetime(env: dict[str, str]) -> dict[str, str]:
    """Give the disposable qualification Owner a long, bounded session.

    This deliberately does not change owner-setup claims, WebAuthn challenge
    TTLs, or purpose-bound step-up assurance.  Those values must remain
    short-lived and one-use.  Only an explicitly isolated qualification
    environment receives the session lifetime override; production and normal
    development processes retain their repository defaults.
    """
    if (
        env.get("POCKETLAB_ENVIRONMENT") == "qualification"
        and env.get("POCKETLAB_HARNESS_ENABLED") == "1"
        and env.get("POCKETLAB_TEST_AUTH_BYPASS") == "0"
    ):
        env.update(
            {
                "POCKETLAB_IDENTITY_SESSION_IDLE_SECONDS": str(QUALIFICATION_OWNER_SESSION_IDLE_SECONDS),
                "POCKETLAB_IDENTITY_SESSION_ABSOLUTE_SECONDS": str(QUALIFICATION_OWNER_SESSION_ABSOLUTE_SECONDS),
                "POCKETLAB_QUALIFICATION_OWNER_SESSION_POLICY": "bounded-long-lived",
            }
        )
    return env


def _epoch(value: str | None) -> float:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError, OverflowError):
        return 0.0


def _sha256(value: bytes | Path) -> str:
    """Hash either in-memory bytes or a run-owned file.

    Authority pinning calls this helper with the public-key path after the
    native checkpoint has been created.  Keep the file read explicit here so
    callers cannot accidentally hash a path's string representation.
    """
    if isinstance(value, Path):
        value = value.read_bytes()
    return hashlib.sha256(value).hexdigest()


def _qualification_assurance_key_path(run: Mapping[str, Any]) -> Path:
    """Return the deterministic external path for one run's assurance key.

    The path is deliberately outside both the repository and the run root.
    The manifest records only the public fingerprint that is passed to the
    isolated API process; it never records this path or private key material.
    """
    run_id = str(run.get("run_id") or "")
    if len(run_id) != 24 or any(char not in "0123456789abcdef" for char in run_id.casefold()):
        raise QualificationControllerError("run_identity_invalid", "The qualification run identity is invalid for assurance material.")
    home = Path.home().expanduser().resolve(strict=False)
    directory = home / QUALIFICATION_ASSURANCE_KEY_DIR
    if directory.is_symlink():
        raise QualificationControllerError("assurance_key_directory_invalid", "The qualification assurance directory may not be a symlink.")
    return directory / f"pocketlab-lite-{run_id}-security-assurance.key"


def _assurance_material(run: Mapping[str, Any], *, create: bool) -> dict[str, str] | None:
    """Create or validate the run-owned synthetic assurance signer.

    This signer is only for the non-Owner policy-source synchronization step.
    It is intentionally distinct from the human Owner WebAuthn authority,
    release-signing key, trusted-time key, promotion key and recovery key.
    """
    path = _qualification_assurance_key_path(run)
    directory = path.parent
    if directory.exists() and (directory.is_symlink() or not directory.is_dir()):
        raise QualificationControllerError("assurance_key_directory_invalid", "The qualification assurance directory is not a regular directory.")
    if create:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.is_symlink():
            raise QualificationControllerError("assurance_key_directory_invalid", "The qualification assurance directory may not be a symlink.")
        try:
            directory.chmod(0o700)
        except OSError as exc:
            raise QualificationControllerError("assurance_key_directory_invalid", "The qualification assurance directory permissions could not be restricted.") from exc
        if not path.exists():
            key = Ed25519PrivateKey.generate()
            raw = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            try:
                descriptor = os.open(path, flags, 0o600)
            except FileExistsError:
                descriptor = -1
            if descriptor >= 0:
                try:
                    written = os.write(descriptor, raw)
                    if written != len(raw):
                        raise OSError("assurance key write was incomplete")
                    os.fchmod(descriptor, stat.S_IRUSR | stat.S_IWUSR)
                finally:
                    os.close(descriptor)
                path.chmod(0o600)
    if not path.exists():
        if create:
            raise QualificationControllerError("assurance_key_create_failed", "The qualification assurance key could not be created.")
        return None
    if path.is_symlink() or not path.is_file():
        raise QualificationControllerError("assurance_key_invalid", "The qualification assurance key is not a regular file.")
    if stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise QualificationControllerError("assurance_key_permissions_invalid", "The qualification assurance key must be mode 0600.")
    try:
        raw = path.read_bytes()
        key = Ed25519PrivateKey.from_private_bytes(raw)
    except (OSError, ValueError) as exc:
        raise QualificationControllerError("assurance_key_invalid", "The qualification assurance key is invalid.") from exc
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return {
        "principal_id": f"qualification-{str(run['run_id'])}",
        "public_key_fingerprint": "sha256:" + hashlib.sha256(public).hexdigest(),
    }


def _qualification_assurance_env(run: Mapping[str, Any]) -> dict[str, str]:
    """Return only public, process-approval assurance settings for a run."""
    material = _assurance_material(run, create=False)
    if material is None:
        return {}
    return {
        "POCKETLAB_HARNESS_BOOTSTRAP_APPROVED": "1",
        "POCKETLAB_HARNESS_BOOTSTRAP_PROFILE": QUALIFICATION_ASSURANCE_PROFILE,
        "POCKETLAB_HARNESS_BOOTSTRAP_PRINCIPAL_ID": material["principal_id"],
        "POCKETLAB_HARNESS_BOOTSTRAP_PUBLIC_KEY_FINGERPRINT": material["public_key_fingerprint"],
    }


def _remove_qualification_assurance_key(run: Mapping[str, Any]) -> bool:
    """Remove only the exact disposable assurance key owned by this run."""
    path = _qualification_assurance_key_path(run)
    directory = path.parent
    if path.is_symlink():
        return False
    if not path.exists():
        return True
    if path.is_symlink() or not path.is_file() or stat.S_IMODE(path.stat().st_mode) != 0o600:
        return False
    try:
        raw = path.read_bytes()
        Ed25519PrivateKey.from_private_bytes(raw)
        path.unlink()
        if directory.is_dir() and not directory.is_symlink() and not any(directory.iterdir()):
            directory.rmdir()
        return True
    except (OSError, ValueError):
        return False


def _contract_digest(value: Any) -> str:
    """Match the lifecycle contract's deterministic JSON digest."""
    return _sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii"))


def _atomic_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        with temporary.open("x", encoding="utf-8") as handle:
            json.dump(dict(value), handle, ensure_ascii=True, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        temporary.chmod(0o600)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _read_manifest(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise QualificationControllerError("manifest_invalid", "The qualification run manifest is unavailable or invalid.") from exc
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise QualificationControllerError("manifest_invalid", "The qualification run manifest schema is unsupported.")
    return value


def _manifest_path(run_root: Path) -> Path:
    root = run_root.expanduser().resolve(strict=False)
    return root / MANIFEST_NAME


def _run_id() -> str:
    return secrets.token_hex(12)


def _full_sha(value: str, label: str) -> str:
    text = str(value or "").strip().lower()
    if len(text) != 40 or any(char not in "0123456789abcdef" for char in text):
        raise QualificationControllerError(f"{label}_invalid", f"The {label} must be a full commit SHA.")
    return text


def _root_relative(path: Path, root: Path) -> str:
    try:
        return path.resolve(strict=False).relative_to(root.resolve(strict=False)).as_posix()
    except ValueError as exc:
        raise QualificationControllerError("run_path_outside_root", "A qualification path escaped the run root.") from exc


def _root_path(run: Mapping[str, Any], key: str) -> Path:
    root = Path(str(run.get("run_root") or "")).expanduser().resolve(strict=True)
    relative = str((run.get("paths") or {}).get(key) or "")
    if not relative or relative.startswith("/") or ".." in Path(relative).parts:
        raise QualificationControllerError("manifest_path_invalid", f"The manifest {key} path is invalid.")
    candidate = (root / relative).resolve(strict=False)
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("manifest_path_invalid", f"The manifest {key} path escaped the run root.") from exc
    return candidate


def _safe_paths(run: Mapping[str, Any]) -> dict[str, Path]:
    keys = ("baseline", "candidate", "runtime", "state", "base_dir", "evidence", "manifest")
    values = {key: _root_path(run, key) for key in keys}
    for path in values.values():
        if path.is_symlink():
            raise QualificationControllerError("run_path_symlink", "Qualification paths may not be symlinks.")
    return values


def _run_owned_path(run: Mapping[str, Any], relative: str, label: str) -> Path:
    """Resolve a manifest-relative path without following an escape or link."""
    root = Path(str(run.get("run_root") or "")).expanduser().resolve(strict=True)
    value = str(relative or "")
    candidate = Path(value)
    if not value or candidate.is_absolute() or ".." in candidate.parts:
        raise QualificationControllerError("manifest_path_invalid", f"The manifest {label} path is invalid.")
    resolved = (root / candidate).resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("manifest_path_invalid", f"The manifest {label} path escaped the run root.") from exc
    current = root
    for part in candidate.parts:
        current = current / part
        if current.is_symlink():
            raise QualificationControllerError("run_path_symlink", f"The manifest {label} path contains a symlink.")
    return resolved


def _run_argument_path(run: Mapping[str, Any], value: Path, label: str) -> Path:
    """Resolve a CLI path relative to the invoking directory, inside the run.

    Recovery is launched with the baseline checkout as its working directory.
    Resolving a caller-supplied relative journal or authority path there would
    make a valid path such as ``.pocketlab-dev/.../journal.json`` disappear
    from the recovery owner's view.  Normalize the argument once at the
    controller boundary, then apply the same run-root and symlink checks used
    for manifest-owned paths.
    """
    root = Path(str(run.get("run_root") or "")).expanduser().resolve(strict=True)
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    try:
        relative = candidate.relative_to(root).as_posix()
    except ValueError as exc:
        raise QualificationControllerError("run_path_outside_root", f"The qualification {label} escaped the run root.") from exc
    return _run_owned_path(run, relative, label)


def _copy_sqlite_snapshot(source: Path, destination: Path, root: Path) -> dict[str, Any]:
    """Create a consistent run-owned SQLite backup without copying a live WAL."""
    source = source.resolve(strict=True)
    destination = destination.resolve(strict=False)
    try:
        source.relative_to(root)
        destination.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("review_database_outside_root", "The trust-review database must remain inside the run root.") from exc
    if source.is_symlink() or destination.is_symlink():
        raise QualificationControllerError("review_database_symlink", "The trust-review database may not be a symlink.")
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    destination.unlink(missing_ok=True)
    try:
        source_conn = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=15)
        destination_conn = sqlite3.connect(destination, timeout=15)
        source_conn.backup(destination_conn)
        check = str(destination_conn.execute("PRAGMA quick_check").fetchone()[0])
        destination_conn.commit()
    except sqlite3.Error as exc:
        raise QualificationControllerError("review_database_backup_failed", "The isolated trust-review database backup failed.") from exc
    finally:
        try:
            source_conn.close()
        except UnboundLocalError:
            pass
        try:
            destination_conn.close()
        except UnboundLocalError:
            pass
    if check != "ok":
        raise QualificationControllerError("review_database_integrity_failed", "The isolated trust-review database failed SQLite quick_check.")
    with destination.open("rb") as handle:
        os.fsync(handle.fileno())
    return {"status": "PASS", "quick_check": check, "sanitized": True}


def _copy_run_tree(source: Path, destination: Path, root: Path) -> None:
    """Copy static qualification state while preserving only safe links.

    OPA keeps its active and known-good policy pointers as symlinks. Those
    pointers are part of the runtime state contract, but copying an absolute
    link verbatim would rebind the review runtime to the source run. Validate
    every link against the source tree, copy ordinary entries first, and
    recreate links as relative links inside the destination tree.
    """
    source = source.resolve(strict=True)
    destination = destination.resolve(strict=False)
    try:
        source.relative_to(root)
        destination.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("review_state_outside_root", "The trust-review state must remain inside the run root.") from exc
    if source.is_symlink() or destination.is_symlink():
        raise QualificationControllerError("review_state_symlink", "The trust-review state may not contain a symlink root.")

    source_root = source
    destination_root = destination

    def validate(entry: Path) -> None:
        if entry.is_symlink():
            try:
                resolved = entry.resolve(strict=True)
                resolved.relative_to(source_root)
            except (OSError, RuntimeError, ValueError) as exc:
                raise QualificationControllerError(
                    "review_state_symlink",
                    "The trust-review state contains a symlink outside its source tree.",
                ) from exc
            if not resolved.is_file() and not resolved.is_dir():
                raise QualificationControllerError("review_state_special_file", "The trust-review state contains an unsupported link target.")
            return
        if entry.is_file() or entry.is_dir():
            return
        raise QualificationControllerError("review_state_special_file", "The trust-review state contains an unsupported file.")

    validate(source_root)
    for entry in source_root.rglob("*"):
        validate(entry)

    def copy_tree(current_source: Path, current_destination: Path) -> None:
        current_destination.mkdir(mode=0o700, parents=True, exist_ok=True)
        entries = sorted(current_source.iterdir(), key=lambda item: item.name)
        for entry in entries:
            target = current_destination / entry.name
            if entry.is_symlink():
                continue
            if entry.is_dir():
                copy_tree(entry, target)
            elif entry.is_file():
                shutil.copy2(entry, target)
                target.chmod(entry.stat().st_mode & 0o700 or 0o400)
            else:
                raise QualificationControllerError("review_state_special_file", "The trust-review state contains an unsupported file.")
        for entry in entries:
            if not entry.is_symlink():
                continue
            resolved = entry.resolve(strict=True)
            relative_target = resolved.relative_to(source_root)
            target = current_destination / entry.name
            link_target = os.path.relpath(destination_root / relative_target, target.parent)
            target.symlink_to(link_target, target_is_directory=resolved.is_dir())

    copy_tree(source_root, destination_root)


def _copy_backend_runtime_state(source: Path, destination: Path, root: Path) -> None:
    """Copy the baseline backend identity and rebind its release pointer.

    The candidate review DB/state is a new run-owned namespace.  Copying the
    baseline pointer verbatim would leave its embedded ``release_root``
    pointing back into the source state tree, which makes recovery unable to
    prove the previous installed artifact.  Rebind only that pointer after
    the bounded state copy; the release bytes remain independently copied and
    are never read from the ordinary runtime state.
    """
    source = source.resolve(strict=True)
    destination = destination.resolve(strict=False)
    source.relative_to(root)
    destination.relative_to(root)
    _copy_run_tree(source, destination, root)
    pointer_path = destination / "active.json"
    if not pointer_path.exists():
        return
    try:
        pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise QualificationControllerError("baseline_runtime_pointer_invalid", "The copied baseline runtime pointer is invalid.") from exc
    if not isinstance(pointer, dict) or pointer.get("kind") != "artifact":
        raise QualificationControllerError("baseline_runtime_pointer_invalid", "The copied baseline runtime pointer is not an artifact identity.")
    release_root = Path(str(pointer.get("release_root") or "")).expanduser().resolve(strict=True)
    source_root = source.resolve(strict=True)
    try:
        relative = release_root.relative_to(source_root)
    except ValueError as exc:
        raise QualificationControllerError("baseline_runtime_pointer_invalid", "The baseline runtime pointer escaped its source state.") from exc
    rebound = (destination / relative).resolve(strict=True)
    try:
        rebound.relative_to(destination.resolve(strict=True))
    except ValueError as exc:
        raise QualificationControllerError("baseline_runtime_pointer_invalid", "The rebound baseline runtime pointer escaped review state.") from exc
    if not rebound.is_dir() or rebound.is_symlink():
        raise QualificationControllerError("baseline_runtime_release_missing", "The copied baseline runtime release is unavailable.")
    pointer["release_root"] = str(rebound)
    _atomic_json(pointer_path, pointer)


def _review_projection_digest(database: Path) -> str:
    """Hash only bounded release identity rows for baseline-preservation proof."""
    try:
        conn = sqlite3.connect(database, timeout=15)
        conn.row_factory = sqlite3.Row
        values: dict[str, Any] = {}
        for table in ("release_runtime_projection", "lite_release_trust_observation", "lite_release_trusted_time"):
            exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
            if not exists:
                values[table] = "missing"
                continue
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
            values[table] = [dict(row) for row in rows]
        return _sha256(json.dumps(values, ensure_ascii=True, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8"))
    except sqlite3.Error as exc:
        raise QualificationControllerError("baseline_projection_unavailable", "The baseline release identity projection could not be observed.") from exc
    finally:
        try:
            conn.close()
        except UnboundLocalError:
            pass


def _prepare_trust_review(run: Mapping[str, Any]) -> dict[str, Any]:
    """Create a disposable review DB/state pair; never review into baseline state."""
    paths = _safe_paths(run)
    root = paths["manifest"].parent
    review_root = root / "trust-review"
    if review_root.exists():
        if review_root.is_symlink():
            raise QualificationControllerError("review_state_symlink", "The trust-review root may not be a symlink.")
        shutil.rmtree(review_root)
    review_state = review_root / "state"
    review_db = review_state / "pocketlab-lite.sqlite3"
    backup = _copy_sqlite_snapshot(paths["state"] / "pocketlab-lite.sqlite3", review_db, root)
    source_state = paths["state"]
    for relative in ("release-trust", "opa"):
        source = source_state / relative
        if source.exists():
            _copy_run_tree(source, review_state / relative, root)
    return {
        "status": "READY",
        "database": _root_relative(review_db, root),
        "state": _root_relative(review_state, root),
        "baseline_projection_digest": _review_projection_digest(paths["state"] / "pocketlab-lite.sqlite3"),
        "backup": backup,
        "candidate_sha": str(run["candidate_sha"]),
        "baseline_sha": str(run["baseline_sha"]),
        "sanitized": True,
    }


def _validate_run(run: Mapping[str, Any], *, expected_run_id: str | None = None, allow_expired: bool = False) -> dict[str, Any]:
    if run.get("p5_r03"):
        from dev_storage_controller_recovery import require_invocation
        require_invocation(run)
    if str(run.get("run_id") or "") != (expected_run_id or str(run.get("run_id") or "")):
        raise QualificationControllerError("run_identity_mismatch", "The qualification run identity does not match the checkpoint.")
    if not allow_expired and _epoch(str(run.get("expires_at") or "")) <= time.time():
        raise QualificationControllerError("checkpoint_expired", "The qualification checkpoint has expired and cannot retain authority.")
    _full_sha(str(run.get("candidate_sha") or ""), "candidate_sha")
    _full_sha(str(run.get("baseline_sha") or ""), "baseline_sha")
    if run.get("candidate_sha") == run.get("baseline_sha"):
        raise QualificationControllerError("baseline_candidate_not_distinct", "The baseline and candidate must be different exact commits.")
    paths = _safe_paths(run)
    if paths["manifest"] != _manifest_path(paths["manifest"].parent):
        raise QualificationControllerError("manifest_path_invalid", "The manifest path is not run-owned.")
    return {**dict(run), "paths_resolved": paths}


def _git(repo: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=45,
        check=False,
    )
    if check and result.returncode != 0:
        raise QualificationControllerError("git_identity_unavailable", "The exact qualification commit could not be verified.")
    return result.stdout.strip()


def _find_binary(value: str | None, name: str) -> Path:
    selected = Path(value).expanduser() if value else None
    if selected is None:
        resolved = shutil.which(name)
        selected = Path(resolved) if resolved else None
    if selected is None or not selected.is_file() or not os.access(selected, os.X_OK):
        raise QualificationControllerError(f"{name.replace('-', '_')}_unavailable", f"The {name} binary is unavailable.")
    return selected.resolve()


def _node_for_npm(npm: Path) -> Path:
    candidates = [npm.parent / "node", *(parent / "bin" / "node" for parent in npm.parents)]
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate.resolve()
    raise QualificationControllerError("node_unavailable", "The Node.js binary is unavailable.")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _ports() -> dict[str, int]:
    result: dict[str, int] = {}
    for name in ("api", "caddy", "nats", "monitor", "opa", "release", "time"):
        port = _free_port()
        while port in result.values():
            port = _free_port()
        result[name] = port
    return result


def _write_phase(run: dict[str, Any], *, phase: str, next_action: str, status: str = "RUNNING", **fields: Any) -> dict[str, Any]:
    run = dict(run)
    # ``_validate_run`` attaches resolved Path objects for the current
    # operation.  They are an in-memory convenience only; persisting them
    # would make the JSON checkpoint unserializable and would prevent cleanup
    # or a later resumable invocation from reaching its next action.
    run.pop("paths_resolved", None)
    run.update({"phase": phase, "next_action": next_action, "status": status, "updated_at": _utc(), **fields})
    path = _manifest_path(Path(str(run["run_root"])))
    _atomic_json(path, run)
    return run


def _base_env(run: Mapping[str, Any]) -> dict[str, str]:
    runner = _runner()
    root = Path(str(run["run_root"])).resolve(strict=True)
    paths = _safe_paths(run)
    binaries = {name: Path(value) for name, value in (run.get("binaries") or {}).items()}
    node = Path(str(run.get("node") or ""))
    if not node.is_file() or not all(path.is_file() for path in binaries.values()):
        raise QualificationControllerError("runtime_toolchain_missing", "The run-owned qualification toolchain is unavailable.")
    env = runner._environment(root, str(run["run_id"]), str(run["baseline_sha"]), dict(run["ports"]), binaries, node)
    _apply_qualification_owner_lifetime(env)
    env.update({
        "POCKETLAB_REPO_ROOT": str(paths["baseline"]),
        "POCKETLAB_CANDIDATE_SOURCE_COMMIT": str(run["baseline_sha"]),
        # The baseline is the installed runtime identity for the review lane.
        # Do not let a source checkout or a candidate build marker become the
        # durable baseline identity before the coordinated transition.
        "POCKETLAB_LITE_SOURCE_COMMIT": str(run["baseline_sha"]),
        "POCKETLAB_LOCAL_DIST_ZIP": str(root / "baseline-assets" / "assets" / "dist.zip"),
        "POCKETLAB_LOCAL_RELEASE_MANIFEST": str(root / "baseline-assets" / "assets" / "pocketlab-lite-release.json"),
        "POCKETLAB_LOCAL_RELEASE_CHECKSUMS": str(root / "baseline-assets" / "assets" / "checksums.txt"),
        "POCKETLAB_LOCAL_RELEASE_TAG": str(run.get("baseline_release_tag") or ""),
        "PYTHONPATH": os.pathsep.join((str(paths["baseline"] / "pocket-lab-final-structure" / "runtime"), str(paths["baseline"] / "pocket-lab-final-structure" / "runtime" / "supervisors"), os.environ.get("PYTHONPATH", ""))),
    })
    # Keep the baseline pointer and PWA current link in the same live-owned
    # roots used by the later candidate transition.  This gives the journal a
    # real previous target for separately authorized recovery instead of a
    # null pointer from an unrelated review-only base directory.
    pwa = root / "pwa_dist"
    env.update({
        "POCKET_LAB_PWA_DIR": str(pwa),
        "POCKETLAB_LITE_PWA_CURRENT_LINK": str(pwa / "current"),
        "POCKETLAB_LITE_PWA_RELEASES_DIR": str(pwa / "releases"),
        "PWA_DIR": str(pwa),
    })
    _bind_run_nats_credentials(env, paths["state"])
    # The exact main baseline predates the qualification PM2-shim branch in
    # common.sh.  Its PM2 wrapper therefore invokes the configured "native
    # node" as ``node <cli>``.  In this disposable lane the run-owned PM2
    # implementation is Python; point that compatibility invocation at the
    # repository venv interpreter while leaving the manifest's real Node
    # identity unchanged for asset/build work.  The candidate-side common.sh
    # takes its explicit qualification branch and invokes the same shim
    # directly.  No application owner uses this value to execute JavaScript.
    env["POCKETLAB_NATIVE_NODE"] = sys.executable
    trust = run.get("trust") if isinstance(run.get("trust"), Mapping) else {}
    if trust.get("status") == "PASS":
        trust_root = paths["state"] / "release-trust"
        certificate = root / str(trust.get("certificate_relative") or "")
        env.update({
            "POCKETLAB_RELEASE_TRUST_SOURCE": "local",
            "POCKETLAB_RELEASE_PROVENANCE_SOURCE": "qualification",
            "POCKETLAB_RELEASE_ROOT_SHA256": str(trust.get("root_sha256") or ""),
            "POCKETLAB_RELEASE_ATTESTATION_ROOT_SHA256": str(trust.get("attestation_root_sha256") or ""),
            "POCKETLAB_RELEASE_TRUST_TIME_SOURCE": "signed_challenge",
            "POCKETLAB_RELEASE_TIME_URL": f"https://127.0.0.1:{int(run['ports']['time'])}/time",
            "POCKETLAB_RELEASE_TIME_KEY_SHA256": str(trust.get("time_key_sha256") or ""),
            "POCKETLAB_RELEASE_COORDINATED_PREFLIGHT": "1",
            # The migration rehearsal is a bounded, synthetic SQLite check
            # performed by the isolated release verifier.  Bind it only to
            # the run-owned qualification environment so a production
            # release worker remains fail-closed by default.
            "POCKETLAB_RELEASE_MIGRATION_REHEARSAL": "1",
            "POCKETLAB_RELEASE_POLICY_DIFFERENTIAL": "1",
            "POCKETLAB_GITHUB_RELEASES_API": f"http://127.0.0.1:{int(run['ports']['release'])}/releases",
            "POCKETLAB_RELEASE_ALLOW_INSECURE_SOURCE": "1",
            "POCKETLAB_RELEASE_ALLOWED_HOSTS": "127.0.0.1",
            "SSL_CERT_FILE": str(certificate),
            "REQUESTS_CA_BUNDLE": str(certificate),
        })
    return env


_NATS_CREDENTIAL_KEYS = frozenset(
    {
        "POCKETLAB_NATS_API_USER",
        "POCKETLAB_NATS_API_PASSWORD",
        "POCKETLAB_NATS_WORKER_USER",
        "POCKETLAB_NATS_WORKER_PASSWORD",
        "POCKETLAB_NATS_AGENT_USER",
        "POCKETLAB_NATS_AGENT_PASSWORD",
    }
)


def _bind_run_nats_credentials(env: dict[str, str], state: Path) -> None:
    """Bind generated run-owned NATS identities to later candidate owners.

    The baseline startup script creates the disposable NATS credential file in
    a child process, so those values cannot flow back into the controller's
    original environment. Candidate review and promotion are separate child
    processes and must read the same run-owned values explicitly. The parser
    accepts only the six generated credential keys and never writes them to a
    manifest or evidence report.
    """
    credential_file = state / "nats" / "pocketlab-nats.env"
    try:
        lines = credential_file.read_text(encoding="utf-8").splitlines()
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return
    values: dict[str, str] = {}
    for line in lines:
        key, separator, value = line.partition("=")
        if not separator or key not in _NATS_CREDENTIAL_KEYS:
            continue
        value = value.strip()
        if value:
            values[key] = value
    if not values:
        return
    env.update(values)
    if values.get("POCKETLAB_NATS_API_USER") and values.get("POCKETLAB_NATS_API_PASSWORD"):
        env["POCKETLAB_NATS_USER"] = values["POCKETLAB_NATS_API_USER"]
        env["POCKETLAB_NATS_PASSWORD"] = values["POCKETLAB_NATS_API_PASSWORD"]
    if values.get("POCKETLAB_NATS_AGENT_USER") and values.get("POCKETLAB_NATS_AGENT_PASSWORD"):
        env["POCKETLAB_AGENT_NATS_USER"] = values["POCKETLAB_NATS_AGENT_USER"]
        env["POCKETLAB_AGENT_NATS_PASSWORD"] = values["POCKETLAB_NATS_AGENT_PASSWORD"]


def _baseline_start_script(run: Mapping[str, Any]) -> Path:
    """Create a run-owned compatibility overlay for an older exact baseline.

    The T0--T2 baseline predates the isolated-runtime port contract and writes
    NATS directly to 4222/8222.  Some older baselines also start OPA through a
    script that does not understand the qualification port contract.  Copying
    or editing the checked-out baseline would blur the source identity, so the
    controller creates disposable sibling scripts that keep the baseline
    startup owners and replace only those hard-coded listener values with the
    already allocated run ports.
    """
    paths = _safe_paths(run)
    source = paths["baseline"] / "pocket-lab-final-structure" / "pocket-lab-bootstrap-production-scripts-patched" / "scripts" / "start-dashboard.sh"
    try:
        text = source.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise QualificationControllerError("baseline_startup_unavailable", "The exact baseline startup owner is unavailable.") from exc
    candidate_common = paths["candidate"] / "pocket-lab-final-structure" / "pocket-lab-bootstrap-production-scripts-patched" / "scripts" / "lib" / "common.sh"
    candidate_opa = paths["candidate"] / "pocket-lab-final-structure" / "pocket-lab-bootstrap-production-scripts-patched" / "scripts" / "lite" / "start-opa-runtime.sh"
    try:
        common_text = candidate_common.read_text(encoding="utf-8")
        opa_text = candidate_opa.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise QualificationControllerError("qualification_runtime_overlay_unavailable", "The candidate qualification runtime overlay is unavailable.") from exc
    replacements = {
        "listen: 0.0.0.0:4222": "listen: ${POCKETLAB_NATS_LISTEN_HOST:-127.0.0.1}:${POCKETLAB_LITE_NATS_PORT:-4222}",
        "http: 127.0.0.1:8222": "http: 127.0.0.1:${POCKETLAB_LITE_NATS_MONITOR_PORT:-8222}",
        "http://127.0.0.1:8222/healthz": "http://127.0.0.1:${POCKETLAB_LITE_NATS_MONITOR_PORT:-8222}/healthz",
    }
    changed = False
    for old, new in replacements.items():
        if old in text:
            text = text.replace(old, new)
            changed = True
    if not changed and "POCKETLAB_LITE_NATS_PORT" not in text:
        raise QualificationControllerError("baseline_startup_contract_unsupported", "The exact baseline has no safe isolated NATS port contract.")
    overlay = source.with_name(".qualification-start-dashboard.sh")
    common_overlay = source.parent / "lib" / ".qualification-common.sh"
    opa_overlay = source.parent / "lite" / ".qualification-start-opa-runtime.sh"
    try:
        common_overlay.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        opa_overlay.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        overlay.write_text(text, encoding="utf-8")
        overlay.chmod(0o700)
        common_overlay.write_text(common_text, encoding="utf-8")
        common_overlay.chmod(0o700)
        opa_overlay.write_text(
            opa_text.replace(
                'source "$ROOT_SCRIPT_DIR/lib/common.sh"',
                'source "$ROOT_SCRIPT_DIR/lib/.qualification-common.sh"',
                1,
            ),
            encoding="utf-8",
        )
        opa_overlay.chmod(0o700)
        rendered = overlay.read_text(encoding="utf-8")
        source_import = 'source "$SCRIPT_DIR/lib/common.sh"'
        if source_import not in rendered:
            raise QualificationControllerError("baseline_startup_contract_unsupported", "The exact baseline startup owner has no stable common-shell import.")
        rendered = rendered.replace(source_import, 'source "$SCRIPT_DIR/lib/.qualification-common.sh"', 1)
        opa_reference = 'OPA_RUNTIME_START="$SCRIPT_DIR/lite/start-opa-runtime.sh"'
        if opa_reference not in rendered:
            raise QualificationControllerError("baseline_startup_contract_unsupported", "The exact baseline startup owner has no stable OPA startup import.")
        overlay.write_text(
            rendered.replace(
                opa_reference,
                'OPA_RUNTIME_START="$SCRIPT_DIR/lite/.qualification-start-opa-runtime.sh"',
                1,
            ),
            encoding="utf-8",
        )
    except OSError as exc:
        raise QualificationControllerError("baseline_startup_overlay_failed", "The run-owned baseline startup overlay could not be created.") from exc
    return overlay


@contextmanager
def _environment(env: Mapping[str, str]) -> Iterator[None]:
    previous = os.environ.copy()
    try:
        os.environ.clear()
        os.environ.update({str(key): str(value) for key, value in env.items()})
        yield
    finally:
        os.environ.clear()
        os.environ.update(previous)


def _run(command: list[str], *, env: Mapping[str, str] | None = None, cwd: Path | None = None, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(command, env=dict(env) if env is not None else None, cwd=str(cwd) if cwd else None, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise QualificationControllerError("qualification_command_unavailable", "A qualification owner could not be invoked.") from exc
    return result


def _baseline_package(runner: Any, repo: Path, baseline: str, root: Path) -> dict[str, Any]:
    """Build the baseline artifact from an exact temporary Git worktree.

    ``backend_runtime_promotion.prepare`` intentionally rejects a dirty or
    mismatched checkout.  The controller must not switch the developer's
    feature worktree merely to build the distinct baseline, so it gives the
    existing builder its own detached, exact-SHA worktree and removes that
    worktree after the artifact is sealed.
    """
    worktree = root / "baseline-package" / "exact-source"
    worktree.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    added = _run(["git", "-C", str(repo), "worktree", "add", "--detach", str(worktree), baseline], timeout=90)
    if added.returncode != 0:
        raise QualificationControllerError("baseline_worktree_failed", "The exact baseline worktree could not be created.")
    try:
        return runner._promotion_artifact(worktree, baseline, root / "baseline-package")
    finally:
        removed = _run(["git", "-C", str(repo), "worktree", "remove", "--force", str(worktree)], timeout=90)
        if removed.returncode != 0:
            raise QualificationControllerError("baseline_worktree_cleanup_failed", "The temporary baseline worktree could not be removed safely.")


def _package_inputs(run: Mapping[str, Any], lane: str, source_sha: str) -> dict[str, Any]:
    """Resolve the sealed package inputs for one exact run-owned lane.

    ``prepare`` deliberately keeps the manifest sanitized, so it records the
    verified package identity rather than absolute build paths.  The package
    names are deterministic and remain inside the run root; resolving them at
    startup lets the existing promotion owner verify and stage the exact
    artifact without rebuilding or trusting an expected digest alone.
    """
    if lane not in {"baseline", "candidate"}:
        raise QualificationControllerError("package_lane_invalid", "The qualification package lane is invalid.")
    root = Path(str(run["run_root"])).resolve(strict=True)
    package_root = (root / f"{lane}-package" / "backend-artifact").resolve(strict=True)
    try:
        package_root.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("package_path_invalid", "The qualification package escaped its run root.") from exc
    prefix = f"pocketlab-lite-backend-{source_sha}"
    inputs = {
        "artifact": package_root / f"{prefix}.zip",
        "manifest": package_root / f"{prefix}.manifest.json",
        "checksums": package_root / f"{prefix}.checksums.txt",
    }
    if not all(path.is_file() and not path.is_symlink() for path in inputs.values()):
        raise QualificationControllerError("package_inputs_missing", "The sealed qualification package inputs are incomplete.")
    artifact_record = ((run.get("package") or {}).get(lane) or {}).get("artifact")
    if not isinstance(artifact_record, dict) or artifact_record.get("source_commit") != source_sha:
        raise QualificationControllerError("package_identity_missing", "The sealed qualification package identity is incomplete.")
    return {
        "prepared": {key: str(path) for key, path in inputs.items()},
        "verified": artifact_record,
    }


def _reconcile_baseline_pwa_identity(run: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Reconcile a pre-T3 baseline PWA with the live owner's identity contract.

    The exact ``main`` baseline used by the qualification lane predates the
    release-aware PWA installer.  Its source-bootstrap path safely extracts
    the verified archive but intentionally writes a ``source`` build marker
    and no installed-release marker.  That is correct for the historical
    installer, but it leaves the current coordinated owner unable to capture
    the previous frontend identity before a cutover.

    This is a qualification-only bridge: it validates the run-owned release
    manifest, checksums and archive, reads the embedded marker from that
    verified archive, and atomically materializes the two filesystem markers
    required by the live promotion owner.  It never changes the database,
    baseline source checkout or production state, and it never turns an
    expected value into evidence without checking the authenticated package.
    """
    root = Path(str(run.get("run_root") or "")).expanduser().resolve(strict=True)
    baseline_sha = str(run.get("baseline_sha") or "").strip().lower()

    def owned_file(raw: str | None, label: str) -> Path:
        candidate = Path(str(raw or "")).expanduser()
        if not candidate or candidate.is_symlink() or not candidate.is_file():
            raise QualificationControllerError("baseline_pwa_identity_inputs_missing", f"The baseline {label} is unavailable.")
        resolved = candidate.resolve(strict=True)
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise QualificationControllerError("baseline_pwa_identity_path_invalid", f"The baseline {label} escaped the qualification root.") from exc
        return resolved

    archive = owned_file(env.get("POCKETLAB_LOCAL_DIST_ZIP"), "PWA archive")
    manifest_path = owned_file(env.get("POCKETLAB_LOCAL_RELEASE_MANIFEST"), "PWA release manifest")
    checksums_path = owned_file(env.get("POCKETLAB_LOCAL_RELEASE_CHECKSUMS"), "PWA checksums")
    pwa_raw = Path(str(env.get("POCKET_LAB_PWA_DIR") or "")).expanduser()
    if not pwa_raw or pwa_raw.is_symlink() or not pwa_raw.is_dir():
        raise QualificationControllerError("baseline_pwa_identity_root_missing", "The baseline PWA root is unavailable.")
    pwa_dir = pwa_raw.resolve(strict=True)
    try:
        pwa_dir.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("baseline_pwa_identity_path_invalid", "The baseline PWA root escaped the qualification root.") from exc
    current_link = pwa_dir / "current"
    if not current_link.is_symlink():
        raise QualificationControllerError("baseline_pwa_identity_current_missing", "The baseline PWA current pointer is unavailable.")
    current_target = current_link.resolve(strict=True)
    try:
        current_target.relative_to(pwa_dir)
    except ValueError as exc:
        raise QualificationControllerError("baseline_pwa_identity_current_invalid", "The baseline PWA current pointer escaped its run-owned root.") from exc
    build_path = current_target / "pocketlab-lite-build.json"
    if build_path.is_symlink() or not build_path.is_file():
        raise QualificationControllerError("baseline_pwa_identity_build_missing", "The baseline PWA build marker is unavailable.")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        checksum_rows = checksums_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise QualificationControllerError("baseline_pwa_identity_manifest_invalid", "The baseline PWA release inputs are not valid JSON or text.") from exc
    if not isinstance(manifest, dict) or manifest.get("product") != "pocket-lab-lite" or manifest.get("schema_version") != 1:
        raise QualificationControllerError("baseline_pwa_identity_manifest_invalid", "The baseline PWA release manifest is unsupported.")
    release_tag = str(manifest.get("release_tag") or "")
    source_commit = str(manifest.get("source_commit") or "").strip().lower()
    expected_tag = str(env.get("POCKETLAB_LOCAL_RELEASE_TAG") or run.get("baseline_release_tag") or "")
    if source_commit != baseline_sha or not release_tag.startswith("lite-") or release_tag != expected_tag or manifest.get("artifact") != "dist.zip":
        raise QualificationControllerError("baseline_pwa_identity_manifest_mismatch", "The baseline PWA release manifest is not bound to the exact baseline.")
    artifact_digest = _sha256(archive)
    if str(manifest.get("artifact_sha256") or "").lower() != artifact_digest:
        raise QualificationControllerError("baseline_pwa_identity_artifact_mismatch", "The baseline PWA archive does not match its authenticated manifest.")
    checksums: dict[str, str] = {}
    for line in checksum_rows:
        parts = line.split()
        if len(parts) != 2 or parts[1].lstrip("*") in checksums:
            raise QualificationControllerError("baseline_pwa_identity_checksums_invalid", "The baseline PWA checksums are malformed or duplicated.")
        checksums[parts[1].lstrip("*")] = parts[0].lower()
    if checksums.get("dist.zip") != artifact_digest or checksums.get("pocketlab-lite-release.json") != _sha256(manifest_path):
        raise QualificationControllerError("baseline_pwa_identity_checksums_mismatch", "The baseline PWA checksums do not match the authenticated inputs.")

    embedded: dict[str, Any] | None = None
    try:
        with zipfile.ZipFile(archive) as bundle:
            names = [info.filename for info in bundle.infolist()]
            folded = [name.casefold() for name in names]
            if len(names) != len(set(names)) or len(folded) != len(set(folded)) or names.count("pocketlab-lite-build.json") != 1:
                raise QualificationControllerError("baseline_pwa_identity_archive_invalid", "The baseline PWA archive has duplicate or ambiguous identity entries.")
            info = next(info for info in bundle.infolist() if info.filename == "pocketlab-lite-build.json")
            if info.is_dir():
                raise QualificationControllerError("baseline_pwa_identity_archive_invalid", "The baseline PWA identity entry is not a file.")
            value = json.loads(bundle.read(info).decode("utf-8"))
            if isinstance(value, dict):
                embedded = value
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError, StopIteration) as exc:
        if isinstance(exc, QualificationControllerError):
            raise
        raise QualificationControllerError("baseline_pwa_identity_archive_invalid", "The baseline PWA archive identity could not be verified.") from exc
    if (not isinstance(embedded, dict) or embedded.get("product") != "pocket-lab-lite"
            or embedded.get("install_mode") != "release" or embedded.get("release_tag") != release_tag
            or str(embedded.get("source_commit") or "").strip().lower() != source_commit):
        raise QualificationControllerError("baseline_pwa_identity_build_mismatch", "The baseline PWA archive identity does not match its authenticated manifest.")

    # The old installer overwrote this file with a source-bootstrap marker.
    # Restore only the marker that was read from the verified release archive.
    _atomic_json(build_path, embedded)
    marker = {
        "product": "pocket-lab-lite",
        "install_mode": "release",
        "release_tag": release_tag,
        "source_repository": str(manifest.get("source_repository") or "dexter-lab-ctrl/pocket-lab-lite"),
        "source_commit": source_commit,
        "artifact_name": "dist.zip",
        "artifact_sha256": artifact_digest,
        "installed_at": _utc(),
        "installer_schema": 1,
        "identity_revision": 1,
        "verified": True,
    }
    marker_path = pwa_dir / "installed-release-identity.json"
    if marker_path.is_symlink():
        raise QualificationControllerError("baseline_pwa_identity_marker_invalid", "The baseline PWA identity marker may not be a symlink.")
    _atomic_json(marker_path, marker)
    return {
        "status": "PASS",
        "source_commit": source_commit,
        "release_tag": release_tag,
        "artifact_sha256": artifact_digest,
        "identity_source": "verified_baseline_release_assets",
        "build_marker": _root_relative(build_path, root),
        "installed_marker": _root_relative(marker_path, root),
        "sanitized": True,
    }


def _owned_process(pid: int, run_id: str) -> bool:
    if pid <= 0:
        return False
    try:
        marker = Path(f"/proc/{pid}/environ").read_bytes().replace(b"\x00", b"\n")
        return f"POCKETLAB_QUALIFICATION_RUN_ID={run_id}".encode() in marker
    except (FileNotFoundError, OSError):
        return False


def _start_trust_services(run: Mapping[str, Any], env: Mapping[str, str]) -> list[dict[str, Any]]:
    trust = run.get("trust") if isinstance(run.get("trust"), Mapping) else {}
    if trust.get("status") != "PASS":
        raise QualificationControllerError("qualification_trust_unavailable", "The isolated runtime has no verified qualification trust bootstrap.")
    root = Path(str(run["run_root"])).resolve(strict=True)
    assets = root / "candidate-assets" / "assets"
    private = root / "secrets" / "trusted-time-signing.key"
    certificate = root / str(trust.get("certificate_relative") or "")
    tls_key = root / "secrets" / "trusted-time-key.pem"
    if not assets.is_dir() or assets.is_symlink():
        raise QualificationControllerError("qualification_trust_material_missing", "The run-owned release asset directory is incomplete.")
    for path in (private, certificate, tls_key):
        if not path.is_file() or path.is_symlink():
            raise QualificationControllerError("qualification_trust_material_missing", "The run-owned trust service material is incomplete.")
    log_root = root / "logs"
    log_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    commands = [
        ("trusted-time", [sys.executable, str(TRUST_BOOTSTRAP), "serve-time", "--port", str(run["ports"]["time"]), "--private-key", str(private), "--cert", str(certificate), "--tls-key", str(tls_key)]),
        ("release-metadata", [sys.executable, str(TRUST_BOOTSTRAP), "serve-release", "--port", str(run["ports"]["release"]), "--assets", str(assets), "--tag", str(run["candidate_release_tag"]), "--commit", str(run["candidate_sha"])]),
    ]
    started: list[dict[str, Any]] = []
    try:
        for name, command in commands:
            log = (log_root / f"{name}.log").open("ab", buffering=0)
            process = subprocess.Popen(command, cwd=str(root), env=dict(env), stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            log.close()
            started.append({"name": name, "pid": int(process.pid), "status": "started", "sanitized": True})
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if all(_owned_process(int(item["pid"]), str(run["run_id"])) for item in started):
                return started
            time.sleep(0.1)
    except OSError as exc:
        _stop_trust_services({"run_root": str(root), "run_id": run["run_id"], "trust_services": started})
        raise QualificationControllerError("qualification_trust_service_start_failed", "A run-owned trust service could not start.") from exc
    _stop_trust_services({"run_root": str(root), "run_id": run["run_id"], "trust_services": started})
    raise QualificationControllerError("qualification_trust_service_identity_failed", "A trust service did not retain its run identity.")


def _stop_trust_services(run: Mapping[str, Any]) -> bool:
    stopped = True
    run_id = str(run.get("run_id") or "")
    for item in run.get("trust_services") or []:
        try:
            pid = int(item.get("pid") or 0)
        except (AttributeError, TypeError, ValueError):
            stopped = False
            continue
        if pid <= 0 or not _owned_process(pid, run_id):
            continue
        try:
            os.killpg(pid, __import__("signal").SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            stopped = False
            continue
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and _owned_process(pid, run_id):
            time.sleep(0.1)
        if _owned_process(pid, run_id):
            try:
                os.killpg(pid, __import__("signal").SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                stopped = False
    return stopped


def _replace_run_owned_tree(source: Path, destination: Path, root: Path) -> None:
    """Atomically replace a run-owned trust tree with validated files.

    Trust renewal must not leave a partially copied root visible to a release
    worker.  The source is first copied to a sibling staging directory and
    the completed directory is then swapped into place.  This helper is
    intentionally limited to the disposable qualification root.
    """
    root = root.resolve(strict=True)
    source_input = source.expanduser()
    destination_input = destination.expanduser()
    if source_input.is_symlink() or destination_input.is_symlink():
        raise QualificationControllerError("trust_renewal_tree_invalid", "The run-owned trust tree may not be a symlink.")
    source = source_input.resolve(strict=True)
    destination = destination_input.resolve(strict=False)
    for path, label in ((source, "trust source"), (destination, "trust destination")):
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise QualificationControllerError("trust_renewal_path_invalid", f"The {label} escaped the qualification root.") from exc
    if not source.is_dir():
        raise QualificationControllerError("trust_renewal_tree_invalid", "The run-owned trust tree is not a regular directory.")
    stage = destination.parent / f".{destination.name}.renewal-{secrets.token_hex(8)}"
    backup = destination.parent / f".{destination.name}.previous-{secrets.token_hex(8)}"
    try:
        shutil.copytree(source, stage, symlinks=False)
        if destination.exists():
            os.replace(destination, backup)
        os.replace(stage, destination)
    except (OSError, shutil.Error) as exc:
        if not destination.exists() and backup.exists():
            os.replace(backup, destination)
        raise QualificationControllerError("trust_renewal_replace_failed", "The run-owned trust tree could not be replaced atomically.") from exc
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)


def _replace_run_owned_file(source: Path, destination: Path, root: Path) -> None:
    """Atomically replace one run-owned trust file while preserving mode."""
    root = root.resolve(strict=True)
    source_input = source.expanduser()
    destination_input = destination.expanduser()
    if source_input.is_symlink() or destination_input.is_symlink():
        raise QualificationControllerError("trust_renewal_file_invalid", "The run-owned trust file may not be a symlink.")
    source = source_input.resolve(strict=True)
    destination = destination_input.resolve(strict=False)
    for path, label in ((source, "trust source"), (destination, "trust destination")):
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise QualificationControllerError("trust_renewal_path_invalid", f"The {label} escaped the qualification root.") from exc
    if not source.is_file():
        raise QualificationControllerError("trust_renewal_file_invalid", "The run-owned trust file is not a regular file.")
    stage = destination.with_name(f".{destination.name}.renewal-{secrets.token_hex(8)}")
    try:
        shutil.copy2(source, stage)
        stage.chmod(source.stat().st_mode & 0o777)
        os.replace(stage, destination)
    except (OSError, shutil.Error) as exc:
        raise QualificationControllerError("trust_renewal_replace_failed", "The run-owned trust file could not be replaced atomically.") from exc
    finally:
        stage.unlink(missing_ok=True)


def _renew_qualification_trust(run: dict[str, Any], *, ttl_minutes: int) -> dict[str, Any]:
    """Rotate only disposable trust/time inputs for an active qualification run.

    The original controller made the run lease renewable but left the signed
    metadata and local trusted-time certificate at the lifetime chosen during
    ``prepare``.  A human pause could therefore outlive the trust inputs and
    fail closed with ``metadata_expired``.  Renewal preserves the isolated
    databases and Owner session, rotates only run-owned disposable authorities,
    and records fresh material before the release worker is invoked again.
    """
    validated = _validate_run(run)
    trust = validated.get("trust") if isinstance(validated.get("trust"), Mapping) else {}
    if trust.get("status") != "PASS" or not validated.get("services", {}).get("started"):
        return validated
    phase = str(validated.get("phase") or "")
    if phase in {"committed", "recovery_required", "recovering", "recovered", "cleaned"}:
        raise QualificationControllerError("trust_renewal_phase_invalid", "Qualification trust cannot be renewed after coordinated cutover has begun.")
    root = Path(str(validated["run_root"])).resolve(strict=True)
    assets = root / "candidate-assets" / "assets"
    if not assets.is_dir() or assets.is_symlink():
        raise QualificationControllerError("qualification_trust_material_missing", "The run-owned candidate assets are unavailable for trust renewal.")
    renewal_root = root / f".trust-renewal-{secrets.token_hex(8)}"
    renewal_root.mkdir(mode=0o700)
    try:
        from scripts.dev.lite.qualification_trust_bootstrap import renew as renew_trust

        renewed = renew_trust(
            run_root=renewal_root,
            source_run_root=root,
            assets=assets,
            tag=str(validated["candidate_release_tag"]),
            commit=str(validated["candidate_sha"]),
            release_port=int(validated["ports"]["release"]),
            time_port=int(validated["ports"]["time"]),
            ttl_minutes=ttl_minutes,
            source_root=root / "candidate",
            source_root_boundary=root,
        )
        _stop_trust_services(validated)

        new_trust_root = renewal_root / "state" / "release-trust"
        primary_trust_root = root / "state" / "release-trust"
        _replace_run_owned_tree(new_trust_root, primary_trust_root, root)
        for relative in ("trust-review/state/release-trust", "candidate-review/state/release-trust"):
            destination = root / relative
            if destination.exists() and not destination.is_symlink():
                _replace_run_owned_tree(new_trust_root, destination, root)
        secrets_source = renewal_root / "secrets"
        secrets_destination = root / "secrets"
        secrets_destination.mkdir(mode=0o700, parents=True, exist_ok=True)
        for name in (
            "release-signing.key",
            "provenance-signing.key",
            "trusted-time-signing.key",
            "trusted-time-cert.pem",
            "trusted-time-key.pem",
        ):
            _replace_run_owned_file(secrets_source / name, secrets_destination / name, root)
        metadata = renewal_root / "trust-metadata"
        if metadata.is_dir():
            _replace_run_owned_tree(metadata, root / "trust-metadata", root)

        refreshed = dict(validated)
        refreshed["trust"] = dict(renewed)
        refreshed["trust_renewal"] = {
            "status": "PASS",
            "renewed_at": _utc(),
            "ttl_minutes": int(ttl_minutes),
            "candidate_sha": refreshed["candidate_sha"],
            "same_candidate_assets": True,
            "production_execution": False,
            "sanitized": True,
        }
        refreshed["trust_services"] = []
        services = _start_trust_services(refreshed, _base_env(refreshed))
        refreshed["trust_services"] = services
        updated = _write_phase(
            refreshed,
            phase=phase,
            next_action=str(validated.get("next_action") or "status"),
            status=str(validated.get("status") or "RUNNING"),
            trust=dict(renewed),
            trust_renewal=refreshed["trust_renewal"],
            trust_services=services,
        )
        _report(updated, "qualification-trust-renewal.json", {
            **refreshed["trust_renewal"],
            "trust_root_sha256": renewed.get("root_sha256"),
            "attestation_root_sha256": renewed.get("attestation_root_sha256"),
            "time_key_sha256": renewed.get("time_key_sha256"),
        })
        return updated
    except QualificationControllerError:
        raise
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        raise QualificationControllerError("qualification_trust_renewal_failed", "The disposable qualification trust could not be renewed safely.") from exc
    finally:
        shutil.rmtree(renewal_root, ignore_errors=True)


def _initialize_release_projection(
    run: Mapping[str, Any],
    env: Mapping[str, str],
    *,
    expected_source_commit: str,
    owner_label: str,
    cwd: Path,
) -> dict[str, Any]:
    """Establish an installed identity through the existing release owner.

    The installer owns the immutable backend artifact pointer and the PWA
    identity marker, while the lifecycle preparation contract intentionally
    reads ``release_runtime_projection``. Qualification review lanes must
    therefore invoke the same release-runtime initialization and worker-owned
    check as the live owner. This never writes lifecycle authority rows or
    fabricates a release observation.
    """
    validated = _validate_run(dict(run))
    worker_env = dict(env)
    worker_env["POCKETLAB_PROCESS_ROLE"] = "worker"
    origin = _git(ROOT, "remote", "get-url", "origin")
    if origin:
        worker_env["POCKETLAB_LITE_VERIFIED_ORIGIN"] = origin
    initialize = _run(
        [
            sys.executable,
            "-c",
            "from api_fastapi.services import release_runtime; release_runtime.initialize_release_runtime()",
        ],
        cwd=cwd,
        env=worker_env,
        timeout=120,
    )
    if initialize.returncode != 0:
        raise QualificationControllerError(
            f"{owner_label}_release_runtime_initialization_failed",
            f"The isolated {owner_label} release-runtime owner could not initialize its installed identity projection.",
        )
    command_id = f"qualification-{owner_label}-projection-" + str(validated["run_id"])
    checked = _run(
        [sys.executable, str(TRUST_BOOTSTRAP), "release-check", "--command-id", command_id],
        cwd=cwd,
        env=worker_env,
        timeout=360,
    )
    try:
        payload = json.loads(checked.stdout or checked.stderr or "{}")
    except json.JSONDecodeError:
        payload = {"status": "BLOCKED", "reason_code": f"{owner_label}_release_worker_invalid_output"}
    if not isinstance(payload, Mapping):
        payload = {"status": "BLOCKED", "reason_code": f"{owner_label}_release_worker_invalid_output"}
    worker = payload.get("release_worker") if isinstance(payload.get("release_worker"), Mapping) else {}
    if (
        checked.returncode != 0
        or payload.get("status") != "PASS"
        or worker.get("installed_source_commit") != expected_source_commit
    ):
        raise QualificationControllerError(
            f"{owner_label}_release_projection_failed",
            f"The isolated {owner_label} release worker did not establish the exact installed-source projection.",
        )
    return {
        "status": "PASS",
        "installed_source_commit": expected_source_commit,
        "release_worker": {
            "status": worker.get("status"),
            "phase": worker.get("phase"),
            "last_terminal_status": worker.get("last_terminal_status"),
            "latest_tag": worker.get("latest_tag"),
        },
        "trust_observation": payload.get("trust_observation") if isinstance(payload.get("trust_observation"), Mapping) else {},
        "trusted_time": payload.get("trusted_time") if isinstance(payload.get("trusted_time"), Mapping) else {},
        "production_execution": False,
        "sanitized": True,
    }


def _initialize_baseline_release_projection(run: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Establish the installed-baseline identity through the release owner."""
    validated = _validate_run(dict(run))
    return _initialize_release_projection(
        validated,
        env,
        expected_source_commit=str(validated["baseline_sha"]),
        owner_label="baseline",
        cwd=validated["paths_resolved"]["baseline"],
    )


def _initialize_candidate_review_release_projection(run: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Bind candidate review to its independently observed baseline.

    Candidate review serves the target package, but must not claim the target
    has already been installed. The release-runtime projection is initialized
    with the exact baseline source identity before a purpose-bound preparation
    grant can be issued.
    """
    validated = _validate_run(dict(run))
    return _initialize_release_projection(
        validated,
        env,
        expected_source_commit=str(validated["baseline_sha"]),
        owner_label="candidate-review",
        cwd=validated["paths_resolved"]["candidate"],
    )


def _sanitize_tail(text: str, root: Path) -> list[str]:
    output: list[str] = []
    for line in (text or "").splitlines()[-16:]:
        value = line.replace(str(root), "<qualification-root>").replace(str(ROOT), "<repository-root>").strip()
        lowered = value.casefold()
        if any(marker in lowered for marker in ("password", "token", "secret", "cookie", "private key", "authorization:")):
            continue
        if value:
            output.append(value[:240])
    return output


def _report(run: Mapping[str, Any], name: str, payload: Mapping[str, Any]) -> Path:
    paths = _safe_paths(run)
    path = paths["evidence"] / name
    _atomic_json(path, payload)
    return path


def _ensure_private_run_root(path: Path) -> None:
    """Create a run root without leaving private managed parents at 0755."""
    path = path.absolute()
    try:
        relative = path.relative_to(ROOT)
    except ValueError:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = path.stat()
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise QualificationControllerError(
                "run_root_private_custody_invalid",
                "The qualification run root is not private to the executor.",
            )
        return
    if not relative.parts:
        raise QualificationControllerError(
            "run_root_invalid", "The repository root cannot be a qualification run root."
        )
    from dev_storage_fs import absolute_dir, relative_dir
    with absolute_dir(ROOT) as repo:
        with relative_dir(repo, "/".join(relative.parts), create=True, private=True):
            pass


def prepare(*, baseline_sha: str, candidate_sha: str, run_root: Path | None, evidence_dir: Path | None, npm_bin: str | None, nats_bin: str | None, caddy_bin: str | None, opa_bin: str | None, ttl_minutes: int, run_id_override: str | None = None, assurance_stream=None) -> dict[str, Any]:
    binding = None
    admission_options = {}
    owner_options = {}
    if assurance_stream is not None:
        from types import SimpleNamespace
        from assurance_contract import prepare_input
        if run_id_override is not None:
            raise ValueError("CONTRACT_RUN_OVERRIDE")
        requested = SimpleNamespace(baseline_sha=baseline_sha, candidate_sha=candidate_sha,
                                    ttl_minutes=ttl_minutes, run_root=run_root, evidence_dir=evidence_dir,
                                    npm_bin=npm_bin, nats_bin=nats_bin, caddy_bin=caddy_bin, opa_bin=opa_bin)
        try:
            binding = prepare_input(ROOT, requested, assurance_stream)
        except Exception as exc:
            raise QualificationControllerError("assurance_contract_rejected",
                "The prepare proposal is unavailable, incompatible or stale. Replan.") from exc
        admission_options["predecessor"] = binding["resources"]["fence"]["predecessor"]
        owner_options["assurance_contract_id"] = binding["contract_id"]
    runner = _runner()
    repo = ROOT
    candidate = _full_sha(candidate_sha, "candidate_sha")
    baseline = _full_sha(baseline_sha, "baseline_sha")
    if candidate == baseline:
        raise QualificationControllerError("baseline_candidate_not_distinct", "The baseline and candidate must be different exact commits.")
    observed = _git(repo, "rev-parse", "HEAD").lower()
    if observed != candidate:
        raise QualificationControllerError("candidate_checkout_mismatch", "The working checkout does not match the requested candidate SHA.")
    if _git(repo, "status", "--porcelain"):
        raise QualificationControllerError("candidate_checkout_dirty", "The candidate checkout is not clean.")
    selected_run_id = str(run_id_override or _run_id()).strip().lower()
    if len(selected_run_id) != 24 or any(char not in "0123456789abcdef" for char in selected_run_id):
        raise QualificationControllerError("run_identity_invalid", "The qualification run identity is invalid.")
    root = (run_root or (ROOT / ".pocketlab-dev" / "qualification-runs" / selected_run_id)).expanduser().resolve()
    if binding is not None and (root != ROOT / ".pocketlab-dev/qualification-runs" / selected_run_id
                                or root.exists()):
        raise ValueError("CONTRACT_NEW_ROOT_REQUIRED")
    newly_allocated = not root.exists()
    if root.exists():
        if root.is_symlink() or any(root.iterdir()):
            raise QualificationControllerError("run_root_not_empty", "The qualification run root must be a new empty directory.")
    if binding is None:
        _ensure_private_run_root(root)
    sibling = str(Path(__file__).resolve().parent)
    if sibling not in sys.path:
        sys.path.insert(0, sibling)
    from dev_storage_admission import require_if_selected, tool_paths
    run_id = selected_run_id
    recovery_selected = (newly_allocated and root == ROOT / ".pocketlab-dev/qualification-runs" / run_id
                         and (evidence_dir or root / "evidence").expanduser().resolve() == root / "evidence")
    storage_paths = [root, (evidence_dir or root / "evidence").expanduser().resolve(), *tool_paths(npm=True, pip=True)]
    reservation = require_if_selected(repo, "qualification-controller", storage_paths, scope=run_id,
                                      recovery=recovery_selected, **admission_options)
    if binding is not None:
        from assurance_contract import claim
        claim(binding, reservation, run_id)
        # The admission owner observes the nearest existing ancestor. Do not
        # create a run directory for a rejected proposal or a lost slot race.
        from dev_storage_fs import absolute_dir, relative_dir
        with absolute_dir(repo) as parent, relative_dir(
                parent, ".pocketlab-dev/qualification-runs", create=True, private=True) as runs:
            os.mkdir(run_id, mode=0o700, dir_fd=runs)
            os.fsync(runs)
            with relative_dir(runs, run_id, private=True):
                pass
    recovery_selected = recovery_selected and bool(reservation.get("reservation_id"))
    # The run identity is a random hex value, never a user-selected path
    # name.  qualification_context validates this value before arming any
    # mutable owner, so a path such as ``fc01-candidate`` must not become an
    # accepted process identity.
    storage_owner = None
    if newly_allocated and root.parent == ROOT / ".pocketlab-dev/qualification-runs":
        from scripts.dev.lite.dev_storage_protected import publish_root_owner
        try:
            storage_owner = publish_root_owner(root, "qualification-controller", run_id, candidate)
        except (OSError, ValueError):
            pass  # legacy observation only; never grants storage authority
    if recovery_selected:
        if storage_owner is None:
            raise QualificationControllerError("storage_recovery_owner_missing", "R03 controller owner evidence unavailable.")
        from dev_storage_controller_recovery import ControllerOwner
        from dev_storage_p5_recovery import bind_owner
        ControllerOwner(repo).capture(run_id, root, candidate, baseline,
                                      _git(repo, "rev-parse", candidate + "^{tree}"), storage_owner, **owner_options)
        bind_owner(repo, reservation["reservation_id"], run_id, producer="qualification-controller")
        from dev_storage_admission import recheck
        recheck(repo, "qualification-controller", reservation, storage_paths, scope=run_id)
    evidence = (evidence_dir or root / "evidence").expanduser().resolve()
    try:
        evidence.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("evidence_outside_run_root", "Qualification evidence must remain inside the run-owned root.") from exc
    evidence.mkdir(mode=0o700, parents=True, exist_ok=True)
    binaries = {
        "nats": _find_binary(nats_bin or os.environ.get("NATS_SERVER_BIN"), "nats-server"),
        "caddy": _find_binary(caddy_bin or os.environ.get("CADDY_BIN"), "caddy"),
        "opa": _find_binary(opa_bin or os.environ.get("OPA_BIN"), "opa"),
    }
    npm = _find_binary(npm_bin or os.environ.get("NPM_BIN"), "npm")
    node = _node_for_npm(npm)
    if binding is not None:
        from assurance_contract import check_tools
        check_tools(binding, {**binaries, "npm": npm, "node": node})
    copied = runner._copy_binaries(root, binaries)
    baseline_source = root / "baseline"
    candidate_source = root / "candidate"
    runner._extract_commit(repo, baseline, baseline_source)
    runner._extract_commit(repo, candidate, candidate_source)
    baseline_assets = runner._release_assets(baseline_source, baseline, root / "baseline-assets", npm)
    candidate_assets = runner._release_assets(candidate_source, candidate, root / "candidate-assets", npm)
    baseline_package = _baseline_package(runner, repo, baseline, root)
    candidate_package = runner._promotion_artifact(repo, candidate, root / "candidate-package")
    ports = _ports()
    try:
        from scripts.dev.lite.qualification_trust_bootstrap import bootstrap as bootstrap_trust
        trust = bootstrap_trust(
            run_root=root,
            assets=root / "candidate-assets" / "assets",
            tag=candidate_assets["tag"],
            commit=candidate,
            release_port=ports["release"],
            time_port=ports["time"],
            ttl_minutes=ttl_minutes,
        )
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as exc:
        raise QualificationControllerError("qualification_trust_bootstrap_failed", "The disposable release-trust and trusted-time inputs could not be prepared.") from exc
    run = {
        "schema": SCHEMA,
        "run_id": run_id,
        "status": "PREPARED",
        "phase": "prepared",
        "next_action": "start",
        "baseline_sha": baseline,
        "candidate_sha": candidate,
        "baseline_release_tag": baseline_assets["tag"],
        "candidate_release_tag": candidate_assets["tag"],
        "run_root": str(root),
        "created_at": _utc(),
        "updated_at": _utc(),
        "expires_at": _expiry(ttl_minutes),
        "qualification_owner_policy": {
            "session_idle_seconds": QUALIFICATION_OWNER_SESSION_IDLE_SECONDS,
            "session_absolute_seconds": QUALIFICATION_OWNER_SESSION_ABSOLUTE_SECONDS,
            "run_lease_minutes": int(ttl_minutes),
            "run_lease_mode": "bounded-renewable",
            "webauthn_challenge_policy": "short-lived-one-use-unchanged",
            "purpose_bound_assurance_policy": "short-lived-one-use-unchanged",
            "production_activation": False,
            "sanitized": True,
        },
        "ports": ports,
        "binaries": {key: str(value) for key, value in copied.items() if key != "pm2"},
        "pm2": {"path": str(copied["pm2"]), "mode": "qualification_pm2_shim", "native_pm2_qualification": "not_run"},
        "node": str(node),
        "paths": {
            "baseline": _root_relative(baseline_source, root),
            "candidate": _root_relative(candidate_source, root),
            "runtime": _root_relative(root / "runtime", root),
            "state": _root_relative(root / "state", root),
            "base_dir": _root_relative(root / "base", root),
            "evidence": _root_relative(evidence, root),
            "manifest": MANIFEST_NAME,
        },
        "package": {
            "baseline": {"artifact": baseline_package["verified"], "pwa": {"source_commit": baseline, "artifact_sha256": baseline_assets["digest"]}},
            "candidate": {"artifact": candidate_package["verified"], "pwa": {"source_commit": candidate, "artifact_sha256": candidate_assets["digest"]}},
        },
        "trust": trust,
        "services": {"started": False, "owned": list(runner.SERVICE_NAMES)},
        "authority": {"owner": "not_authenticated", "promotion": "not_issued", "recovery": "not_issued"},
        "origin": {"status": "not_verified", "url": None},
        "evidence": [],
        "cleanup_obligations": ["stop_run_owned_services", "revoke_qualification_sessions", "remove_run_root"],
        "production_execution": False,
        "sanitized": True,
    }
    if reservation.get("reservation_id"):
        run["p5_reservation_id"] = reservation["reservation_id"]
    if recovery_selected:
        run["p5_r03"] = True
    if reservation.get("qualification_reservation_id"):
        run["p5_qualification_reservation_id"] = reservation["qualification_reservation_id"]
    if storage_owner is not None:
        run["p4_storage_owner_digest"] = storage_owner
    if binding is not None:
        from assurance_contract import observe_run
        recheck(repo, "qualification-controller", reservation, storage_paths, scope=run_id)
        run["assurance"] = observe_run(repo, run, binding)
    path = _manifest_path(root)
    _atomic_json(path, run)
    run["manifest"] = str(path)
    _report(run, "qualification-controller.json", {**run, "manifest": "<qualification-root>/qualification-run.json"})
    return run


def renew(run: dict[str, Any], *, ttl_minutes: int = DEFAULT_TTL_MINUTES) -> dict[str, Any]:
    """Extend an active qualification lease without reviving an expired run.

    Renewal is intentionally an operator action.  It updates only the
    run-owned checkpoint and never changes database sessions, Owner identity,
    WebAuthn challenges, grants, promotion authority or recovery authority.
    """
    validated = _validate_run(run, allow_expired=True)
    if _epoch(str(validated.get("expires_at") or "")) <= time.time():
        raise QualificationControllerError("checkpoint_expired", "The qualification checkpoint has expired and cannot be renewed.")
    if str(validated.get("phase") or "") == "cleaned" or str(validated.get("status") or "") in {"PASS", "FAIL"}:
        raise QualificationControllerError("run_not_renewable", "The qualification run is terminal and cannot be renewed.")
    if not isinstance(ttl_minutes, int) or not 1 <= ttl_minutes <= 24 * 60:
        raise QualificationControllerError("qualification_ttl_invalid", "The qualification lease must be between 1 minute and 24 hours.")
    renewed_trust = _renew_qualification_trust(validated, ttl_minutes=ttl_minutes)
    updated = _write_phase(
        renewed_trust,
        phase=str(renewed_trust.get("phase") or "prepared"),
        next_action=str(renewed_trust.get("next_action") or "status"),
        status=str(renewed_trust.get("status") or "RUNNING"),
        expires_at=_expiry(ttl_minutes),
        qualification_owner_policy={
            "session_idle_seconds": QUALIFICATION_OWNER_SESSION_IDLE_SECONDS,
            "session_absolute_seconds": QUALIFICATION_OWNER_SESSION_ABSOLUTE_SECONDS,
            "run_lease_minutes": int(ttl_minutes),
            "run_lease_mode": "bounded-renewable",
            "webauthn_challenge_policy": "short-lived-one-use-unchanged",
            "purpose_bound_assurance_policy": "short-lived-one-use-unchanged",
            "production_activation": False,
            "sanitized": True,
        },
    )
    _report(
        updated,
        "qualification-lease.json",
        {
            "status": "PASS",
            "run_id": updated["run_id"],
            "candidate_sha": updated["candidate_sha"],
            "expires_at": updated["expires_at"],
            "lease_mode": "bounded-renewable",
            "owner_session_policy": "qualification-only-7d-idle-30d-absolute",
            "webauthn_policy": "short-lived-one-use-unchanged",
            "production_activation": False,
            "sanitized": True,
        },
    )
    return updated


def _recheck_storage_admission(validated):
    if "assurance" in validated:
        from assurance_contract import revalidate
        try:
            revalidate(ROOT, validated)
        except Exception as exc:
            raise QualificationControllerError("assurance_contract_rejected",
                "Source, toolchain or prepared evidence has changed. Retain the run for review.") from exc
    if not (validated.get("p5_reservation_id") or validated.get("p5_qualification_reservation_id")):
        # Old protected runs retain existing recovery/cleanup; no new
        # allocation phase on them is admitted by the P5 producer path.
        if validated.get("p4_storage_owner_digest"):
            raise QualificationControllerError("storage_reservation_missing", "The exact run has no current storage reservation.")
        return
    sibling = str(Path(__file__).resolve().parent)
    if sibling not in sys.path:
        sys.path.insert(0, sibling)
    from dev_storage_admission import recheck, tool_paths
    paths = validated["paths_resolved"]
    recheck(ROOT, "qualification-controller",
            {"reservation_id": validated.get("p5_reservation_id"),
             "qualification_reservation_id": validated.get("p5_qualification_reservation_id")},
            [paths["manifest"].parent, paths["evidence"], *tool_paths(npm=True, pip=True)],
            scope=validated["run_id"])


def _start(run: dict[str, Any]) -> dict[str, Any]:
    runner = _runner()
    validated = _validate_run(run)
    _recheck_storage_admission(validated)
    paths = validated["paths_resolved"]
    env = _base_env(validated)
    runner._assert_isolated_environment(env, paths["manifest"].parent)
    Path(env["HOME"]).mkdir(mode=0o700, parents=True, exist_ok=True)
    trust_services = _start_trust_services(validated, env)
    # The preflight runner installs and records these two independent identity
    # anchors before it starts the owners.  The resumable controller must do
    # the same work for its real baseline checkpoint; otherwise the runtime
    # reconciler correctly reports an incomplete artifact/policy projection and
    # the continuation can never reach owner authentication.
    baseline_package = _package_inputs(validated, "baseline", validated["baseline_sha"])
    installed_baseline = runner._install_backend_baseline(
        baseline_package,
        env,
        commit=validated["baseline_sha"],
        run_id=str(validated["run_id"]),
    )
    # Install the baseline PWA through the exact baseline installer.  Running
    # the candidate installer here would execute the candidate release-runtime
    # reconciliation against the shared baseline database and apply candidate
    # migrations before the baseline API starts.  That would turn a distinct
    # baseline checkpoint into a mixed-generation database and make startup
    # fail closed with "database schema is newer than this runtime".  The
    # baseline installer already records the run-owned prior PWA identity; its
    # contract is the correct owner for this pre-cutover generation.
    install = paths["baseline"] / "pocket-lab-final-structure" / "pocket-lab-bootstrap-production-scripts-patched" / "scripts" / "install-pwa-ui.sh"
    installed = _run(["bash", str(install)], cwd=paths["baseline"], env=env, timeout=180)
    if installed.returncode != 0:
        raise QualificationControllerError("baseline_install_failed", "The isolated baseline PWA installation failed.")
    baseline_pwa_identity = _reconcile_baseline_pwa_identity(validated, env)
    start_script = _baseline_start_script(validated)
    started = _run(["bash", str(start_script), "--lite", "--reconcile-only"], cwd=paths["baseline"], env=env, timeout=300)
    if started.returncode != 0:
        raise QualificationControllerError("runtime_start_failed", "The isolated runtime owners did not start.")
    baseline_release_projection = _initialize_baseline_release_projection(validated, env)
    policy_baseline = runner._seed_policy_baseline(env, run_id=str(validated["run_id"]))
    observation: dict[str, Any] = {}
    status = health = ready = 0
    runtime: dict[str, Any] = {}
    projection: dict[str, Any] = {}
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        observation = runner._observe(env, str(validated["run_id"]))
        status, runtime = runner._http_json(env["POCKETLAB_COORDINATED_API_URL"] + "/api/lite/runtime")
        health, _ = runner._http_json(env["POCKETLAB_COORDINATED_API_URL"] + "/health")
        ready, _ = runner._http_json(env["POCKETLAB_COORDINATED_API_URL"] + "/ready")
        projection = runner._identity_projection(env)
        if (
            observation.get("all_required_online")
            and status == 200
            and health == 200
            and ready == 200
            and runtime.get("stable") is True
            and projection.get("status") == "stable"
        ):
            break
        time.sleep(2)
    identity_module = paths["baseline"] / "pocket-lab-final-structure" / "runtime" / "api_fastapi" / "services" / "lite_runtime_identity.py"
    baseline_has_identity_contract = identity_module.is_file()
    baseline_ready = status == 200 and health == 200 and ready == 200 and observation.get("all_required_online") is True
    baseline_projection = projection
    if not baseline_has_identity_contract and projection.get("status") == "unknown":
        # The exact T0--T2 baseline is intentionally pre-identity.  Keep the
        # bounded startup checkpoint usable for a real baseline-to-candidate
        # transition while recording that this old runtime cannot prove the
        # new identity projection.  The candidate post-cutover observation is
        # still required to be stable and complete before qualification can
        # commit.
        baseline_projection = {
            "status": "not_available",
            "reason_code": "baseline_pre_identity_contract",
            "source_commit": validated["baseline_sha"],
            "sanitized": True,
        }
    if not baseline_ready or (baseline_has_identity_contract and (runtime.get("stable") is not True or projection.get("status") != "stable")):
        raise QualificationControllerError("runtime_convergence_failed", "The isolated baseline did not converge with independently observed identity.")
    updated = _write_phase(validated, phase="awaiting_owner", next_action="verify_candidate_https_then_request_owner_authentication", status="AWAITING_OPERATOR", services={"started": True, "owned": list(runner.SERVICE_NAMES), "process_manager": "qualification_pm2_shim"}, trust_services=trust_services, baseline_identity={"status": "PASS" if baseline_projection.get("status") == "stable" and runtime.get("stable") is True else "PARTIAL", "source_commit": validated["baseline_sha"], "installed_artifact": installed_baseline, "pwa_identity": baseline_pwa_identity, "release_projection": baseline_release_projection, "policy": policy_baseline, "runtime": runtime, "projection": baseline_projection, "observation": observation}, startup={"status": "PASS", "owner": "exact_baseline_start_dashboard", "qualification_overlay": "isolated_nats_port_and_process_identity"}, evidence=["baseline_identity", "baseline_pwa_identity", "baseline_release_projection", "qualification_trust_material"])
    updated["manifest"] = str(_manifest_path(paths["manifest"].parent))
    _report(updated, "baseline-start.json", {"status": "PASS", "run_id": updated["run_id"], "baseline_sha": updated["baseline_sha"], "runtime": runtime, "projection": projection, "pwa_identity": baseline_pwa_identity, "release_projection": baseline_release_projection, "services": observation, "sanitized": True})
    return updated


def _verify_origin(origin: str, *, expected_source_commit: str | None = None) -> dict[str, Any]:
    value = str(origin or "").strip().rstrip("/")
    if not value.startswith("https://") or any(marker in value for marker in ("@", "?", "#")):
        raise QualificationControllerError("candidate_https_origin_invalid", "The candidate origin must be an HTTPS URL without credentials or query state.")
    try:
        parsed = urllib.parse.urlparse(value)
        if not parsed.hostname:
            raise ValueError("missing host")
        context = ssl.create_default_context()
        request = urllib.request.Request(value + "/health", headers={"Cache-Control": "no-store"})
        with urllib.request.urlopen(request, timeout=8, context=context) as response:
            status = int(response.status)
            body = response.read(128 * 1024)
            source_commit = str(response.headers.get("X-PocketLab-Source-Commit") or "")
    except (OSError, urllib.error.URLError, ValueError, ssl.SSLError) as exc:
        raise QualificationControllerError("candidate_https_unavailable", "The candidate HTTPS origin could not be verified with normal certificate validation.") from exc
    if expected_source_commit and source_commit != expected_source_commit:
        raise QualificationControllerError("candidate_https_identity_mismatch", "The HTTPS origin did not serve the exact candidate runtime.")
    return {"status": "PASS" if status == 200 else "FAIL", "url": value, "health_status": status, "response_sha256": _sha256(body), "source_commit": source_commit or None, "sanitized": True}


def await_owner(run: dict[str, Any], origin: str) -> dict[str, Any]:
    validated = _validate_run(run)
    if str(validated.get("phase")) not in {"awaiting_owner", "owner_ready", "candidate_owner_ready"}:
        raise QualificationControllerError("owner_checkpoint_invalid", "The qualification run is not at its owner-authentication checkpoint.")
    candidate_review = validated.get("candidate_review") if isinstance(validated.get("candidate_review"), Mapping) else {}
    if candidate_review.get("status") != "PASS":
        raise QualificationControllerError("candidate_review_not_ready", "The isolated candidate review runtime must be started before owner authentication.")
    verified = _verify_origin(origin, expected_source_commit=str(validated["candidate_sha"]))
    updated = _write_phase(validated, phase="owner_ready", next_action="open_origin_and_complete_purpose_bound_webauthn", status="AWAITING_OPERATOR", origin=verified)
    updated["operator_prompt"] = "HUMAN INTERVENTION REQUIRED: complete the displayed Pocket Lab Lite Owner passkey ceremony, then resume this exact run."
    _atomic_json(_manifest_path(Path(str(updated["run_root"]))), updated)
    _report(updated, "owner-checkpoint.json", {"status": "AWAITING_OPERATOR", "run_id": updated["run_id"], "candidate_sha": updated["candidate_sha"], "origin": verified, "operator_prompt": updated["operator_prompt"], "credentials_excluded": True, "sanitized": True})
    return updated


def _owner_evidence(run: Mapping[str, Any], path: Path | None) -> dict[str, Any]:
    if path is None:
        raise QualificationControllerError("owner_authorization_required", "A backend-issued owner checkpoint is required before execution.")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise QualificationControllerError("owner_evidence_invalid", "The backend-issued owner checkpoint is unavailable or invalid.") from exc
    if not isinstance(value, dict) or value.get("sanitized") is not True or value.get("candidate_sha") != run.get("candidate_sha"):
        raise QualificationControllerError("owner_evidence_binding_invalid", "The owner checkpoint is not sanitized and bound to this candidate.")
    if any(key in value for key in ("cookie", "token", "signature", "assertion", "private_key")):
        raise QualificationControllerError("owner_evidence_secret", "Owner evidence must not contain credential material.")
    if value.get("authentication") != "backend_confirmed_human_owner":
        raise QualificationControllerError("owner_authentication_unconfirmed", "The backend has not confirmed human Owner authentication for this run.")
    return {"status": "PASS", "authentication": "backend_confirmed_human_owner", "purpose": str(value.get("purpose") or "")[:120], "candidate_sha": run["candidate_sha"], "authority_epoch": value.get("authority_epoch"), "policy_revision": value.get("policy_revision"), "expires_at": value.get("expires_at"), "sanitized": True}


def _owner_evidence_from_backend(run: dict[str, Any], *, output: Path, grant_id: str | None = None) -> dict[str, Any]:
    """Materialize sanitized owner evidence from the backend's prepared grant.

    The controller never turns browser state into authority.  This command is
    intentionally read-only with respect to lifecycle authority: it proves
    that the running backend has already recorded a prepared release grant,
    a human Owner policy decision, and both release-worker audit transitions.
    """
    validated = _validate_run(run)
    review = validated.get("candidate_review") if isinstance(validated.get("candidate_review"), Mapping) else {}
    database = _run_owned_path(validated, str(review.get("database") or ""), "candidate_review_database")
    root = Path(str(validated["run_root"])).resolve(strict=True)
    try:
        relative_output = _root_relative(Path(output).expanduser().resolve(strict=False), root)
        output_path = _run_owned_path(validated, relative_output, "owner_evidence_output")
    except (OSError, QualificationControllerError) as exc:
        if isinstance(exc, QualificationControllerError):
            raise
        raise QualificationControllerError("owner_evidence_output_invalid", "The owner evidence output must remain inside the qualification root.") from exc
    requested = str(grant_id or "").strip().lower()
    if requested and (len(requested) != 32 or any(char not in "0123456789abcdef" for char in requested)):
        raise QualificationControllerError("grant_id_invalid", "The release execution grant identifier is invalid.")
    try:
        with sqlite3.connect(database, timeout=2) as conn:
            conn.row_factory = sqlite3.Row
            if requested:
                grant = conn.execute(
                    "SELECT grant_id,state,binding_json,decision_id,expires_at,revoked_at,handoff_sha256 "
                    "FROM lite_lifecycle_release_execution WHERE grant_id=?",
                    (requested,),
                ).fetchone()
            else:
                grant = conn.execute(
                    "SELECT grant_id,state,binding_json,decision_id,expires_at,revoked_at,handoff_sha256 "
                    "FROM lite_lifecycle_release_execution ORDER BY issued_at DESC LIMIT 1"
                ).fetchone()
            if not grant:
                raise QualificationControllerError("owner_grant_unavailable", "The backend has not recorded a release execution grant for this run.")
            if grant["state"] != "prepared" or grant["revoked_at"] is not None or _epoch(str(grant["expires_at"] or "")) <= time.time():
                raise QualificationControllerError("owner_grant_not_prepared", "The backend release execution grant is not current and prepared.")
            if not isinstance(grant["handoff_sha256"], str) or len(grant["handoff_sha256"]) != 64:
                raise QualificationControllerError("owner_handoff_unavailable", "The backend release execution grant has no complete immutable handoff.")
            try:
                binding = json.loads(grant["binding_json"] or "{}")
            except json.JSONDecodeError as exc:
                raise QualificationControllerError("owner_binding_invalid", "The backend release execution binding is invalid.") from exc
            scope = binding.get("release_preparation") if isinstance(binding, dict) else None
            if (binding.get("action") != "lifecycle.release.prepare" or not isinstance(scope, Mapping)
                    or scope.get("source_commit") != validated["candidate_sha"]
                    or scope.get("baseline_commit") != validated["baseline_sha"]
                    or binding.get("policy_revision") is None
                    or binding.get("authority_epoch") is None):
                raise QualificationControllerError("owner_binding_invalid", "The prepared grant is not bound to this exact candidate and baseline.")
            decision = conn.execute(
                "SELECT actor_type,actor_id,action_id,target_revision,allow,policy_revision "
                "FROM policy_decisions WHERE decision_id=?",
                (grant["decision_id"],),
            ).fetchone()
            if (not decision or decision["actor_type"] != "human" or decision["action_id"] != "lifecycle.release.prepare"
                    or not bool(decision["allow"]) or decision["policy_revision"] != binding["policy_revision"]
                    or decision["target_revision"] != _contract_digest(binding)):
                raise QualificationControllerError("owner_policy_decision_invalid", "The prepared grant is not backed by the current human Owner policy decision.")
            audit_events = conn.execute(
                "SELECT DISTINCT event_type FROM lite_lifecycle_audit WHERE grant_id=?",
                (grant["grant_id"],),
            ).fetchall()
            events = {str(row["event_type"]) for row in audit_events}
            if not {"release_preparation_admitted", "release_preparation_prepared"}.issubset(events):
                raise QualificationControllerError("owner_audit_incomplete", "The backend has not recorded the complete release preparation audit chain.")
            evidence = {
                "sanitized": True,
                "candidate_sha": validated["candidate_sha"],
                "authentication": "backend_confirmed_human_owner",
                "purpose": "lifecycle.release.prepare",
                "authority_epoch": binding["authority_epoch"],
                "policy_revision": binding["policy_revision"],
                "expires_at": grant["expires_at"],
                "grant_state": "prepared",
                "handoff_ready": True,
                "backend_evidence": "release_execution_grant_and_human_policy_decision",
            }
    except sqlite3.Error as exc:
        raise QualificationControllerError("owner_evidence_unavailable", "The backend owner evidence could not be observed safely.") from exc
    _atomic_json(output_path, evidence)
    return {"status": "PASS", "output": relative_output, "candidate_sha": validated["candidate_sha"], "grant_state": "prepared", "authentication": evidence["authentication"], "purpose": evidence["purpose"], "sanitized": True}


def _newer_write_evidence(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Preserve the recovery owner's actual newer-write disposition.

    A successful recovery only proves that the owner restored a checkpoint
    after proving that no newer writes were present at the restore boundary.
    It does not prove the separate qualification scenario in which committed
    writes are deliberately created after the checkpoint and then protected.
    That scenario must be reported independently and may not be inferred from
    a terminal recovery status.
    """
    observation = payload.get("newer_write_observation")
    if isinstance(observation, Mapping):
        state = str(observation.get("state") or "").strip().lower()
        if state in {"preserved", "blocked"} and observation.get("independently_verified") is True:
            return {
                "state": state,
                "independently_verified": True,
                "preserved": state == "preserved",
                "sanitized": True,
            }
    if payload.get("newer_writes_preserved") is True and payload.get("newer_writes_independently_verified") is True:
        return {"state": "preserved", "independently_verified": True, "preserved": True, "sanitized": True}
    if payload.get("reason_code") == "post_promotion_writes_observed":
        return {"state": "blocked", "independently_verified": False, "preserved": None, "sanitized": True}
    return {"state": "not_executed", "independently_verified": False, "preserved": None, "sanitized": True}


def trust_check(run: dict[str, Any]) -> dict[str, Any]:
    """Run the existing release worker against an isolated review database.

    Trust review is candidate evidence, not baseline runtime state.  The
    release worker owns the observation and receipt writes, but those writes
    must land in a disposable SQLite backup and state tree so a review cannot
    silently convert the baseline into the candidate.
    """
    validated = _validate_run(run)
    if not validated.get("services", {}).get("started"):
        raise QualificationControllerError("runtime_not_started", "The isolated runtime must be started before trust verification.")
    paths = validated["paths_resolved"]
    review = _prepare_trust_review(validated)
    review_database = _run_owned_path(validated, review["database"], "trust_review_database")
    review_state = _run_owned_path(validated, review["state"], "trust_review_state")
    checkpoint = _write_phase(
        validated,
        phase="trust_check",
        next_action="verify_candidate_release_trust_in_isolated_review_state",
        status="RUNNING",
        trust_review=review,
    )
    validated = _validate_run(checkpoint)
    env = _base_env(validated)
    # The exact candidate release-worker code performs the trust observation,
    # while all release projection and trusted-time writes land in the
    # run-owned review copy rather than the running baseline database.
    env["POCKETLAB_REPO_ROOT"] = str(paths["candidate"])
    env["POCKETLAB_CANDIDATE_SOURCE_COMMIT"] = str(validated["candidate_sha"])
    env["PYTHONPATH"] = os.pathsep.join((str(paths["candidate"] / "pocket-lab-final-structure" / "runtime"), str(paths["candidate"] / "pocket-lab-final-structure" / "runtime" / "supervisors"), os.environ.get("PYTHONPATH", "")))
    env["POCKETLAB_STATE_DIR"] = str(review_state)
    env["POCKETLAB_QUALIFICATION_STATE_DIR"] = str(review_state)
    env["POCKETLAB_LITE_DB_PATH"] = str(review_database)
    env["POCKETLAB_OPA_ACTIVE_POLICY_DIR"] = str(review_state / "opa" / "active")
    # A release check is a durable worker operation.  Reusing the same
    # command id after a successful check makes the worker correctly return
    # its deduplicated terminal result, but it also prevents a later
    # continuation from renewing the bounded trusted-time receipt.  Keep the
    # qualification run identity for auditability and add a fresh nonce for
    # each explicit refresh.
    command = [sys.executable, str(TRUST_BOOTSTRAP), "release-check", "--command-id", "qualification-trust-" + str(validated["run_id"]) + "-" + secrets.token_hex(8)]
    result = _run(command, env=env, cwd=paths["candidate"], timeout=360)
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        payload = {"status": "BLOCKED", "reason_code": "trust_worker_invalid_output", "sanitized": True}
    if not isinstance(payload, dict):
        payload = {"status": "BLOCKED", "reason_code": "trust_worker_invalid_output", "sanitized": True}
    payload["stderr_tail"] = _sanitize_tail(result.stderr, Path(str(validated["run_root"])))
    payload["returncode"] = int(result.returncode)
    payload["sanitized"] = True
    baseline_digest_after = _review_projection_digest(paths["state"] / "pocketlab-lite.sqlite3")
    baseline_preserved = baseline_digest_after == str(review.get("baseline_projection_digest") or "")
    payload["review_database"] = {
        "status": "PASS" if baseline_preserved else "FAIL",
        "relative_path": review["database"],
        "state_relative_path": review["state"],
        "baseline_projection_preserved": baseline_preserved,
        "baseline_projection_digest": review.get("baseline_projection_digest"),
        "baseline_projection_digest_after": baseline_digest_after,
        "sanitized": True,
    }
    passed = result.returncode == 0 and payload.get("status") == "PASS" and payload.get("trust_observation", {}).get("state") == "historical_evidence"
    passed = passed and baseline_preserved
    if not passed:
        updated = _write_phase(validated, phase="trust_required", next_action="repair_qualification_trust_inputs", status="BLOCKED", trust_observation=payload, trust_review={**review, "status": "BLOCKED", "baseline_projection_preserved": baseline_preserved})
        _report(updated, "trust-observation.json", payload)
        raise QualificationControllerError("qualification_trust_verification_failed", "The running release worker did not establish an independently verified qualification trust observation.")
    updated = _write_phase(validated, phase="awaiting_owner", next_action="open_origin_and_complete_purpose_bound_webauthn", status="AWAITING_OPERATOR", trust_observation=payload, trust_review={**review, "status": "PASS", "baseline_projection_preserved": True}, evidence=[*(validated.get("evidence") or []), "qualification_trust_material", "trust_observation", "isolated_trust_review"])
    _report(updated, "trust-observation.json", payload)
    return updated


def _candidate_review_env(
    run: Mapping[str, Any],
    *,
    database: Path,
    state: Path,
    base: Path,
    api_port: int,
    caddy_port: int,
    opa_port: int | None = None,
    pm2_home: Path | None = None,
) -> dict[str, str]:
    """Build the candidate-only API environment for live browser review."""
    validated = _validate_run(run)
    paths = validated["paths_resolved"]
    env = _base_env(validated)
    candidate = paths["candidate"]
    run_root = Path(str(validated["run_root"])).resolve(strict=True)
    candidate_assets = run_root / "candidate-assets" / "assets"
    env.update({
        "POCKETLAB_REPO_ROOT": str(candidate),
        "POCKETLAB_CANDIDATE_SOURCE_COMMIT": str(validated["candidate_sha"]),
        "PYTHONPATH": os.pathsep.join((str(candidate / "pocket-lab-final-structure" / "runtime"), str(candidate / "pocket-lab-final-structure" / "runtime" / "supervisors"), os.environ.get("PYTHONPATH", ""))),
        "POCKETLAB_STATE_DIR": str(state),
        "POCKETLAB_QUALIFICATION_STATE_DIR": str(state),
        "POCKETLAB_LITE_DB_PATH": str(database),
        "POCKETLAB_OPA_ACTIVE_POLICY_DIR": str(state / "opa" / "active"),
        "POCKETLAB_BASE_DIR": str(base),
        "POCKET_LAB_BASE_DIR": str(base),
        "POCKET_LAB_PWA_DIR": str(base / "pwa"),
        "POCKET_LAB_API_DIR": str(base / "api"),
        "POCKETLAB_LITE_PWA_CURRENT_LINK": str(base / "pwa" / "current"),
        "POCKETLAB_LITE_PWA_RELEASES_DIR": str(base / "pwa" / "releases"),
        "PWA_DIR": str(base / "pwa"),
        "POCKETLAB_API_HOST": "127.0.0.1",
        "POCKETLAB_API_PORT": str(api_port),
        "API_PORT": str(api_port),
        "DASH_PORT": str(caddy_port),
        "POCKETLAB_CADDY_PORT": str(caddy_port),
        "POCKETLAB_COORDINATED_API_URL": f"http://127.0.0.1:{api_port}",
        "POCKETLAB_COORDINATED_PROXY_URL": f"http://127.0.0.1:{caddy_port}",
        "POCKETLAB_LOCAL_DIST_ZIP": str(candidate_assets / "dist.zip"),
        "POCKETLAB_LOCAL_RELEASE_MANIFEST": str(candidate_assets / "pocketlab-lite-release.json"),
        "POCKETLAB_LOCAL_RELEASE_CHECKSUMS": str(candidate_assets / "checksums.txt"),
        "POCKETLAB_LOCAL_RELEASE_TAG": str(validated.get("candidate_release_tag") or ""),
        "POCKET_LAB_CADDYFILE": str(base / "caddy" / "Caddyfile"),
        "POCKETLAB_CADDYFILE": str(base / "caddy" / "Caddyfile"),
        "CADDYFILE": str(base / "caddy" / "Caddyfile"),
        "POCKETLAB_PROCESS_ROLE": "api",
        "POCKETLAB_DISABLE_RELEASE_UPDATER": "1",
        "POCKETLAB_IDENTITY_SETUP_TOKEN": "qualification-owner-setup-" + str(validated["run_id"]),
        # This gate is scoped to the run-owned candidate review/runtime lane.
        # Production defaults remain fail-closed when the variable is absent.
        "POCKETLAB_RELEASE_COORDINATED_EXECUTION": "1",
        # The resumable controller is the explicit owner of the disposable
        # live-coordination lane.  Keep this separate from the production
        # default and pass it only to the run-owned promotion environment;
        # otherwise the native owner correctly falls back to rehearsal mode.
        "POCKETLAB_COORDINATED_LIVE_QUALIFICATION": "1",
        "POCKETLAB_RELEASE_MIGRATION_REHEARSAL": "1",
    })
    # The controller creates one disposable security-assurance signer before
    # the candidate API starts.  Bind only its public process-approval
    # metadata here; the private key remains outside the repository and is
    # used in memory only by the policy-sync continuation.
    env.update(_qualification_assurance_env(validated))
    machine = validated.get("machine_authority")
    if isinstance(machine, Mapping):
        from scripts.dev.lite.qualification_machine_controller import machine_environment
        env.update(machine_environment(validated))
        env.pop("POCKETLAB_HARNESS_PROVISIONING_TOKEN", None)
    if opa_port is not None:
        if not 1024 <= int(opa_port) <= 65535 or int(opa_port) == 8181:
            raise QualificationControllerError("candidate_opa_port_invalid", "The candidate OPA endpoint must use a run-owned loopback port.")
        root = Path(str(validated["run_root"])).resolve(strict=True)
        selected_pm2_home = (pm2_home or (root / "candidate-review" / "pm2")).expanduser().resolve(strict=False)
        try:
            selected_pm2_home.relative_to(root)
        except ValueError as exc:
            raise QualificationControllerError("candidate_pm2_home_invalid", "The candidate PM2 state escaped the qualification root.") from exc
        configured_pm2 = Path(str((validated.get("pm2") or {}).get("path") or (root / "bin" / "pm2"))).expanduser().resolve(strict=False)
        try:
            configured_pm2.relative_to(root)
        except ValueError as exc:
            raise QualificationControllerError("candidate_pm2_cli_invalid", "The candidate PM2 CLI escaped the qualification root.") from exc
        opa_binary = Path(str((validated.get("binaries") or {}).get("opa") or "")).expanduser().resolve(strict=False)
        try:
            opa_binary.relative_to(root)
        except ValueError as exc:
            raise QualificationControllerError("candidate_opa_binary_invalid", "The candidate OPA binary escaped the qualification root.") from exc
        env.update({
            "POCKETLAB_OPA_URL": f"http://127.0.0.1:{int(opa_port)}",
            "POCKETLAB_OPA_BIN": str(opa_binary),
            "POCKETLAB_OPA_POLICY_SOURCE_DIR": str(paths["candidate"] / "security" / "policies" / "opa" / "pocketlab"),
            "PM2_HOME": str(selected_pm2_home),
            "POCKETLAB_PM2_CLI": str(configured_pm2),
            "POCKETLAB_QUALIFICATION_PM2_ALLOW_SERVICES": "pocket-opa",
            "POCKETLAB_QUALIFICATION_LOG_DIR": str(selected_pm2_home / "logs"),
        })
    return env


def _spawn_candidate_service(run: Mapping[str, Any], name: str, command: list[str], *, cwd: Path, env: Mapping[str, str], log_name: str) -> dict[str, Any]:
    root = Path(str(run["run_root"])).resolve(strict=True)
    log_path = root / "logs" / log_name
    log_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        log = log_path.open("ab", buffering=0)
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=dict(env),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except OSError as exc:
        raise QualificationControllerError("candidate_review_start_failed", f"The candidate {name} owner could not start.") from exc
    finally:
        try:
            log.close()
        except UnboundLocalError:
            pass
    return {"name": name, "pid": int(process.pid), "log": _root_relative(log_path, root), "status": "started", "sanitized": True}


def _stop_candidate_review_services(run: Mapping[str, Any]) -> bool:
    review = run.get("candidate_review") if isinstance(run.get("candidate_review"), Mapping) else {}
    stopped = True
    run_id = str(run.get("run_id") or "")
    for item in review.get("services") or []:
        try:
            pid = int(item.get("pid") or 0)
        except (AttributeError, TypeError, ValueError):
            stopped = False
            continue
        if pid <= 0 or not _owned_process(pid, run_id):
            continue
        try:
            os.killpg(pid, __import__("signal").SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            stopped = False
            continue
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and _owned_process(pid, run_id):
            time.sleep(0.1)
        if _owned_process(pid, run_id):
            try:
                os.killpg(pid, __import__("signal").SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                stopped = False
    return stopped


def _candidate_pm2_record(run: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Read the run-owned OPA PM2 record without touching the normal daemon."""
    cli = Path(str(env.get("POCKETLAB_PM2_CLI") or "")).expanduser()
    root = Path(str(run["run_root"])).resolve(strict=True)
    try:
        cli.resolve(strict=True).relative_to(root)
    except (OSError, RuntimeError, ValueError) as exc:
        raise QualificationControllerError("candidate_pm2_cli_invalid", "The candidate PM2 CLI is not a run-owned executable.") from exc
    result = _run([str(cli), "jlist"], env=env, cwd=root, timeout=20)
    if result.returncode != 0:
        raise QualificationControllerError("candidate_opa_process_unavailable", "The run-owned candidate PM2 owner could not report OPA.")
    try:
        records = json.loads(result.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise QualificationControllerError("candidate_opa_process_invalid", "The run-owned candidate PM2 owner returned invalid OPA evidence.") from exc
    if not isinstance(records, list):
        raise QualificationControllerError("candidate_opa_process_invalid", "The run-owned candidate PM2 owner returned invalid OPA evidence.")
    record = next((item for item in records if isinstance(item, dict) and item.get("name") == "pocket-opa"), None)
    if not isinstance(record, dict):
        raise QualificationControllerError("candidate_opa_process_missing", "The isolated candidate OPA process is not registered with its run-owned owner.")
    try:
        pid = int(record.get("pid") or 0)
    except (TypeError, ValueError) as exc:
        raise QualificationControllerError("candidate_opa_process_invalid", "The isolated candidate OPA process identity is invalid.") from exc
    if pid <= 0 or not _owned_process(pid, str(run["run_id"])):
        raise QualificationControllerError("candidate_opa_process_unowned", "The isolated candidate OPA process is not owned by this qualification run.")
    return {"pid": pid, "status": str((record.get("pm2_env") or {}).get("status") or "unknown"), "name": "pocket-opa", "sanitized": True}


def _candidate_opa_revision(state: Path) -> str:
    try:
        active = (state / "opa" / "active").resolve(strict=True)
        revision = (active / "revision.txt").read_text(encoding="utf-8").strip()
    except (OSError, RuntimeError) as exc:
        raise QualificationControllerError("candidate_opa_revision_missing", "The isolated candidate OPA active revision could not be observed.") from exc
    if not revision or len(revision) > 80:
        raise QualificationControllerError("candidate_opa_revision_invalid", "The isolated candidate OPA active revision is invalid.")
    return revision


def _candidate_opa_observation(run: Mapping[str, Any], env: Mapping[str, str], state: Path, opa_port: int) -> dict[str, Any]:
    process = _candidate_pm2_record(run, env)
    expected = _candidate_opa_revision(state)
    base = f"http://127.0.0.1:{int(opa_port)}"
    health_status, _ = _runner()._http_json(base + "/health")
    revision_status, revision_payload = _runner()._http_json(base + "/v1/data/pocketlab/meta/revision")
    observed = revision_payload.get("result") if isinstance(revision_payload, dict) else None
    return {
        "process": process,
        "health_status": int(health_status),
        "revision_status": int(revision_status),
        "expected_revision": expected,
        "observed_revision": observed if isinstance(observed, str) else None,
        "ready": health_status == 200 and revision_status == 200 and observed == expected and process.get("status") == "online",
        "sanitized": True,
    }


def _candidate_opa_command(*, cli: Path, opa_binary: Path, active_link: Path, opa_port: int) -> list[str]:
    """Build the run-owned OPA command without dereferencing its active pointer."""
    return [
        str(cli),
        "start",
        str(opa_binary),
        "--name",
        "pocket-opa",
        "--",
        "run",
        "--server",
        f"--addr=127.0.0.1:{int(opa_port)}",
        str(active_link),
    ]


def _start_candidate_opa(run: Mapping[str, Any], *, env: Mapping[str, str], state: Path, opa_port: int, candidate_root: Path) -> dict[str, Any]:
    """Start OPA through the run-owned PM2 owner used by the real supervisor."""
    validated = _validate_run(run)
    root = Path(str(validated["run_root"])).resolve(strict=True)
    cli = Path(str(env.get("POCKETLAB_PM2_CLI") or "")).expanduser().resolve(strict=False)
    opa_binary = Path(str(env.get("POCKETLAB_OPA_BIN") or "")).expanduser().resolve(strict=False)
    # Keep the process argument bound to the governed active pointer.  OPA
    # must follow an owner-controlled generation switch after a restart; using
    # ``active.resolve()`` here freezes the process on the baseline directory
    # and makes a legitimate policy activation appear uncertain.  Validate the
    # resolved target for containment, but pass the symlink path to OPA.
    active_link = Path(str(env.get("POCKETLAB_OPA_ACTIVE_POLICY_DIR") or "")).expanduser()
    active = active_link.resolve(strict=False)
    for path, label in ((cli, "candidate PM2 CLI"), (opa_binary, "candidate OPA binary"), (active, "candidate OPA policy"), (active_link, "candidate OPA policy pointer")):
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise QualificationControllerError("candidate_owner_path_invalid", f"The {label} escaped the qualification root.") from exc
    if not cli.is_file() or not opa_binary.is_file() or not active_link.is_symlink() or not active.exists():
        raise QualificationControllerError("candidate_owner_input_missing", "The candidate OPA owner inputs are incomplete.")
    command = _candidate_opa_command(cli=cli, opa_binary=opa_binary, active_link=active_link, opa_port=opa_port)
    started = _run(command, env=env, cwd=candidate_root, timeout=30)
    if started.returncode != 0:
        raise QualificationControllerError("candidate_opa_start_failed", "The run-owned candidate OPA owner could not start.")
    try:
        process = _candidate_pm2_record(validated, env)
        deadline = time.monotonic() + 30
        observation = {"ready": False}
        while time.monotonic() < deadline:
            observation = _candidate_opa_observation(validated, env, state, opa_port)
            if observation.get("ready") is True:
                break
            time.sleep(0.5)
        if observation.get("ready") is not True:
            raise QualificationControllerError("candidate_opa_not_ready", "The isolated candidate OPA owner did not prove its active revision.")
    except Exception:
        _run([str(cli), "delete", "pocket-opa"], env=env, cwd=candidate_root, timeout=20)
        raise
    log_path = Path(str(env.get("POCKETLAB_QUALIFICATION_LOG_DIR") or (root / "logs"))) / "pocket-opa.log"
    return {
        "name": "candidate-opa",
        "pm2_name": "pocket-opa",
        "pid": process["pid"],
        "pm2_home": _root_relative(Path(str(env["PM2_HOME"])), root),
        "pm2_cli": _root_relative(cli, root),
        "log": _root_relative(log_path, root),
        "opa_port": int(opa_port),
        "revision": observation.get("observed_revision"),
        "status": "started",
        "sanitized": True,
    }


def _candidate_review_caddyfile(path: Path, *, caddy_port: int, api_port: int, dist: Path, source_sha: str, run_id: str) -> None:
    for item in (dist, path.parent):
        if item.is_symlink():
            raise QualificationControllerError("candidate_review_symlink", "The candidate review serving path may not be a symlink.")
    content = f'''{{
    auto_https off
    admin off
}}

http://:{caddy_port} {{
    header {{
        X-PocketLab-Source-Commit "{source_sha}"
        X-PocketLab-Qualification-Run "{run_id}"
        Cache-Control "no-store"
    }}
    @api path /api/* /health /healthz /ready
    handle @api {{
        reverse_proxy 127.0.0.1:{api_port} {{
            # The browser-facing HTTPS bridge supplies these validated
            # authorities. Preserve them instead of letting the private
            # loopback upstream become the WebAuthn origin on refresh-time
            # requests that do not carry an Origin header.
            header_up Host {{http.request.header.X-Forwarded-Host}}
            header_up X-Forwarded-Proto {{http.request.header.X-Forwarded-Proto}}
        }}
    }}
    handle {{
        root * {dist}
        try_files {{path}} /index.html
        file_server
    }}
}}
'''
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def _candidate_review(run: dict[str, Any]) -> dict[str, Any]:
    """Start the candidate API/PWA review lane after trust is verified."""
    validated = _validate_run(run)
    _recheck_storage_admission(validated)
    trust_review = validated.get("trust_review") if isinstance(validated.get("trust_review"), Mapping) else {}
    if trust_review.get("status") != "PASS":
        raise QualificationControllerError("qualification_trust_unavailable", "Candidate review requires a passing isolated release-trust review.")
    paths = validated["paths_resolved"]
    root = paths["manifest"].parent
    prior = validated.get("candidate_review") if isinstance(validated.get("candidate_review"), Mapping) else {}
    prior_services = prior.get("services") if isinstance(prior.get("services"), list) else []
    if prior.get("status") == "PASS" and prior_services and all(_owned_process(int(item.get("pid") or 0), str(validated["run_id"])) for item in prior_services):
        return validated
    _stop_candidate_review_services(validated)
    # Provision the process-level approval before starting the API.  This
    # keeps policy-source reconciliation on the existing backend harness path
    # and avoids an untracked manual API restart during a live qualification.
    _assurance_material(validated, create=True)
    candidate_root = root / "candidate-review"
    if candidate_root.exists():
        if validated.get("p5_r03"):
            from dev_storage_controller_recovery import require_candidate_state_replaceable
            require_candidate_state_replaceable(validated)
        if candidate_root.is_symlink():
            raise QualificationControllerError("candidate_review_symlink", "The candidate review root may not be a symlink.")
        shutil.rmtree(candidate_root)
    candidate_state = candidate_root / "state"
    candidate_database = candidate_state / "pocketlab-lite.sqlite3"
    source_database = _run_owned_path(validated, str(trust_review.get("database") or ""), "trust_review_database")
    source_state = _run_owned_path(validated, str(trust_review.get("state") or ""), "trust_review_state")
    _copy_sqlite_snapshot(source_database, candidate_database, root)
    _copy_run_tree(source_state, candidate_state, root)
    baseline_state = paths["state"] / "backend-runtime"
    if baseline_state.is_dir() and not baseline_state.is_symlink():
        _copy_backend_runtime_state(baseline_state, candidate_state / "backend-runtime", root)
    candidate_base = candidate_root / "base"
    release_dir = candidate_base / "pwa" / "releases" / str(validated["candidate_sha"])
    shutil.copytree(paths["candidate"] / "dist", release_dir, symlinks=False)
    (candidate_base / "pwa").mkdir(mode=0o700, parents=True, exist_ok=True)
    (candidate_base / "pwa" / "current").symlink_to(release_dir, target_is_directory=True)
    ports = dict(validated.get("ports") or {})
    used_ports = {int(value) for value in ports.values() if isinstance(value, int)}
    candidate_api_port = int(ports.get("candidate_api") or 0)
    while not candidate_api_port or candidate_api_port in used_ports:
        candidate_api_port = _free_port()
    ports["candidate_api"] = candidate_api_port
    used_ports.add(candidate_api_port)
    candidate_caddy_port = int(ports.get("candidate_caddy") or 0)
    while not candidate_caddy_port or candidate_caddy_port in used_ports:
        candidate_caddy_port = _free_port()
    ports["candidate_caddy"] = candidate_caddy_port
    used_ports.add(candidate_caddy_port)
    candidate_opa_port = int(ports.get("candidate_opa") or 0)
    while not candidate_opa_port or candidate_opa_port in used_ports:
        candidate_opa_port = _free_port()
    ports["candidate_opa"] = candidate_opa_port
    candidate_pm2_home = candidate_root / "pm2"
    env = _candidate_review_env(
        validated,
        database=candidate_database,
        state=candidate_state,
        base=candidate_base,
        api_port=ports["candidate_api"],
        caddy_port=ports["candidate_caddy"],
        opa_port=ports["candidate_opa"],
        pm2_home=candidate_pm2_home,
    )
    source_schema_probe = _run(
        [
            sys.executable,
            "-c",
            "from api_fastapi.db.migrations import current_schema_version; print(current_schema_version())",
        ],
        env=env,
        cwd=paths["candidate"],
        timeout=60,
    )
    try:
        from_schema = int((source_schema_probe.stdout or "0").strip())
    except ValueError as exc:
        raise QualificationControllerError("candidate_migration_invalid", "The candidate migration owner returned an invalid source schema.") from exc
    if source_schema_probe.returncode != 0:
        raise QualificationControllerError("candidate_migration_invalid", "The candidate migration owner could not inspect the source schema.")
    migration = _run(
        [
            sys.executable,
            "-c",
            "from api_fastapi.db.migrations import apply_migrations,current_schema_version; import json; print(json.dumps({'applied': apply_migrations(), 'schema': current_schema_version()}, sort_keys=True))",
        ],
        env=env,
        cwd=paths["candidate"],
        timeout=120,
    )
    try:
        migration_evidence = json.loads(migration.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise QualificationControllerError("candidate_migration_invalid", "The candidate migration owner returned invalid evidence.") from exc
    if int(migration_evidence.get("schema") or 0) < 69:
        raise QualificationControllerError("candidate_migration_incomplete", "The candidate review database did not reach the candidate schema.")
    candidate_release_projection = _initialize_candidate_review_release_projection(validated, env)
    caddyfile = candidate_root / "caddy" / "Caddyfile"
    _candidate_review_caddyfile(caddyfile, caddy_port=ports["candidate_caddy"], api_port=ports["candidate_api"], dist=release_dir, source_sha=str(validated["candidate_sha"]), run_id=str(validated["run_id"]))
    services: list[dict[str, Any]] = []
    services.append(_start_candidate_opa(validated, env=env, state=candidate_state, opa_port=ports["candidate_opa"], candidate_root=candidate_root))
    api_server = paths["candidate"] / "pocket-lab-final-structure" / "runtime" / "api_fastapi" / "pocket_lab_fastapi_server.py"
    services.append(_spawn_candidate_service(validated, "candidate-api", [sys.executable, str(api_server)], cwd=paths["candidate"], env=env, log_name="candidate-api.log"))
    api_url = f"http://127.0.0.1:{ports['candidate_api']}"
    deadline = time.monotonic() + 60
    api_status = 0
    while time.monotonic() < deadline:
        api_status, _ = _runner()._http_json(api_url + "/health")
        if api_status == 200:
            break
        if not _owned_process(int(services[0]["pid"]), str(validated["run_id"])):
            break
        time.sleep(1)
    if api_status != 200:
        _stop_candidate_review_services({**validated, "candidate_review": {"services": services}})
        raise QualificationControllerError("candidate_api_not_ready", "The candidate API did not become healthy.")
    services.append(_spawn_candidate_service(validated, "candidate-caddy", [str((validated.get("binaries") or {}).get("caddy") or ""), "run", "--config", str(caddyfile)], cwd=candidate_root, env=env, log_name="candidate-caddy.log"))
    caddy_url = f"http://127.0.0.1:{ports['candidate_caddy']}"
    deadline = time.monotonic() + 30
    caddy_status = 0
    while time.monotonic() < deadline:
        caddy_status, _ = _runner()._http_json(caddy_url + "/health")
        if caddy_status == 200:
            break
        if not _owned_process(int(services[-1]["pid"]), str(validated["run_id"])):
            break
        time.sleep(0.5)
    if caddy_status != 200:
        _stop_candidate_review_services({**validated, "candidate_review": {"services": services}})
        raise QualificationControllerError("candidate_caddy_not_ready", "The candidate same-origin proxy did not become healthy.")
    review = {
        "status": "PASS",
        "database": _root_relative(candidate_database, root),
        "state": _root_relative(candidate_state, root),
        "base": _root_relative(candidate_base, root),
        "caddyfile": _root_relative(caddyfile, root),
        "api_url": api_url,
        "proxy_url": caddy_url,
        "ports": {"api": ports["candidate_api"], "caddy": ports["candidate_caddy"], "opa": ports["candidate_opa"]},
        "pm2_home": _root_relative(candidate_pm2_home, root),
        "services": services,
        "migration": {"status": "PASS", "from_schema": from_schema, "to_schema": int(migration_evidence["schema"]), "applied": migration_evidence.get("applied") or [], "sanitized": True},
        "release_projection": candidate_release_projection,
        "source_commit": str(validated["candidate_sha"]),
        "sanitized": True,
    }
    updated = _write_phase(validated, phase="candidate_owner_ready", next_action="verify_candidate_https_then_request_owner_authentication", status="AWAITING_OPERATOR", ports=ports, candidate_review=review, evidence=[*(validated.get("evidence") or []), "candidate_review_runtime", "candidate_migration", "candidate_release_projection"])
    _report(updated, "candidate-review.json", {key: value for key, value in review.items() if key != "services"} | {"services": [{"name": item["name"], "pid_present": True, "log": item["log"], "sanitized": True} for item in services]})
    return updated


def _candidate_runtime_env(run: Mapping[str, Any]) -> dict[str, str]:
    """Build the exact candidate environment used by the live owner.

    Browser review has its own API/Caddy processes so a human can authenticate
    without touching the baseline PM2 generation.  Once the grant exists those
    processes are stopped and the native promotion owner starts the candidate
    through the normal PM2/reconciler path.  This second environment keeps the
    candidate database/state while rebinding the runtime-owned PWA and Caddy
    roots to the run root.
    """
    validated = _validate_run(run)
    review = validated.get("candidate_review") if isinstance(validated.get("candidate_review"), Mapping) else {}
    if review.get("status") != "PASS":
        raise QualificationControllerError("candidate_review_not_ready", "The exact candidate review runtime is not ready for live promotion.")
    paths = validated["paths_resolved"]
    root = Path(str(validated["run_root"])).resolve(strict=True)
    database = _run_owned_path(validated, str(review.get("database") or ""), "candidate_runtime_database")
    state = _run_owned_path(validated, str(review.get("state") or ""), "candidate_runtime_state")
    candidate_base = _run_owned_path(validated, str(review.get("base") or ""), "candidate_runtime_base")
    ports = review.get("ports") if isinstance(review.get("ports"), Mapping) else {}
    api_port = int(ports.get("api") or 0)
    caddy_port = int(ports.get("caddy") or 0)
    if not (1024 <= api_port <= 65535 and 1024 <= caddy_port <= 65535):
        raise QualificationControllerError("candidate_runtime_ports_invalid", "The candidate runtime ports are not valid run-owned ports.")
    primary_ports = validated.get("ports") if isinstance(validated.get("ports"), Mapping) else {}
    primary_opa_port = int(primary_ports.get("opa") or 0)
    if not 1024 <= primary_opa_port <= 65535 or primary_opa_port == 8181:
        raise QualificationControllerError("candidate_runtime_opa_port_invalid", "The live qualification OPA endpoint is not a valid run-owned port.")
    # The browser-review lane deliberately owns only its isolated OPA process.
    # The live continuation must instead use the run's primary PM2 owner,
    # which was populated by the baseline startup with the complete finite
    # service set.  Rebinding live promotion to candidate-review/pm2 leaves
    # pocket-api, worker, agents, Caddy and the supervisors absent, so the
    # first guarded quiescence operation fails closed before a journal exists.
    # The review-only OPA is stopped before live promotion.  Observe the
    # current baseline through the primary run-owned OPA port, then let the
    # normal reconciler restart that owned process against the candidate
    # state/policy pointer during the guarded switch.
    live_pm2_home = (root / "pm2").resolve(strict=False)
    try:
        live_pm2_home.relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("candidate_runtime_pm2_home_invalid", "The live qualification PM2 state escaped the run root.") from exc
    env = _candidate_review_env(
        run,
        database=database,
        state=state,
        base=root,
        api_port=api_port,
        caddy_port=caddy_port,
        opa_port=primary_opa_port,
        pm2_home=live_pm2_home,
    )
    pwa = root / "pwa_dist"
    env.update({
        "POCKETLAB_QUALIFICATION_CANDIDATE_SHA": str(validated["candidate_sha"]),
        # After the live owner installs the candidate PWA/runtime, new
        # processes must initialize against the admitted target identity.
        # The copied review database still carries the independently observed
        # baseline until the guarded cutover occurs.
        "POCKETLAB_LITE_SOURCE_COMMIT": str(validated["candidate_sha"]),
        "POCKETLAB_REPO_ROOT": str(paths["candidate"]),
        "POCKETLAB_BASE_DIR": str(root),
        "POCKETLAB_QUALIFICATION_STATE_DIR": str(state),
        "POCKET_LAB_BASE_DIR": str(root),
        "POCKET_LAB_PWA_DIR": str(pwa),
        "PWA_DIR": str(pwa),
        "POCKETLAB_LITE_PWA_CURRENT_LINK": str(pwa / "current"),
        "POCKETLAB_LITE_PWA_RELEASES_DIR": str(pwa / "releases"),
        "POCKETLAB_COORDINATED_RUNTIME_ROOT": str(root / "runtime"),
        "POCKETLAB_QUALIFICATION_TEST_ORIGIN": f"https://127.0.0.1:{caddy_port}",
        "POCKETLAB_QUALIFICATION_CONTROL_ORIGIN": f"https://127.0.0.1:{api_port}",
        "POCKETLAB_PROCESS_ROLE": "coordinated-promotion-controller",
        "POCKETLAB_CADDYFILE": str(_run_owned_path(validated, str(review.get("caddyfile") or ""), "candidate_runtime_caddyfile")),
        "CADDYFILE": str(_run_owned_path(validated, str(review.get("caddyfile") or ""), "candidate_runtime_caddyfile")),
        "POCKET_LAB_CADDYFILE": str(_run_owned_path(validated, str(review.get("caddyfile") or ""), "candidate_runtime_caddyfile")),
        # The review environment intentionally permits only pocket-opa.  The
        # live owner must be able to quiesce and restart the complete finite
        # runtime set, while remaining bounded to this run-owned allowlist.
        "POCKETLAB_QUALIFICATION_PM2_ALLOW_SERVICES": ",".join(COORDINATED_PM2_SERVICES),
    })
    baseline_recovery_database = str(validated.get("baseline_recovery_database") or "").strip()
    if baseline_recovery_database:
        recovery_path = _run_owned_path(validated, baseline_recovery_database, "baseline_recovery_database")
        if recovery_path.is_symlink() or not recovery_path.is_file():
            raise QualificationControllerError("baseline_recovery_database_missing", "The isolated baseline recovery database is unavailable.")
        env["POCKETLAB_QUALIFICATION_RECOVERY_DATABASE"] = str(recovery_path)
        env["POCKETLAB_QUALIFICATION_BASELINE_DATABASE"] = str(recovery_path)
    return env


def _candidate_review_context(run: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Path, Path, dict[str, str], int]:
    """Resolve the candidate review DB, state, env and isolated OPA port."""
    validated = _validate_run(run)
    review = validated.get("candidate_review") if isinstance(validated.get("candidate_review"), Mapping) else {}
    if review.get("status") != "PASS":
        raise QualificationControllerError("candidate_review_not_ready", "The exact candidate review runtime is not ready.")
    paths = validated["paths_resolved"]
    root = Path(str(validated["run_root"])).resolve(strict=True)
    database = _run_owned_path(validated, str(review.get("database") or ""), "candidate_review_database")
    state = _run_owned_path(validated, str(review.get("state") or ""), "candidate_review_state")
    base = _run_owned_path(validated, str(review.get("base") or ""), "candidate_review_base")
    ports = review.get("ports") if isinstance(review.get("ports"), Mapping) else {}
    api_port = int(ports.get("api") or 0)
    caddy_port = int(ports.get("caddy") or 0)
    opa_port = int(ports.get("opa") or 0)
    if not (1024 <= api_port <= 65535 and 1024 <= caddy_port <= 65535 and 1024 <= opa_port <= 65535 and opa_port != 8181):
        raise QualificationControllerError("candidate_review_ports_invalid", "The candidate review owner ports are incomplete or invalid.")
    pm2_home = _run_owned_path(validated, str(review.get("pm2_home") or ""), "candidate_review_pm2_home")
    env = _candidate_review_env(
        validated,
        database=database,
        state=state,
        base=base,
        api_port=api_port,
        caddy_port=caddy_port,
        opa_port=opa_port,
        pm2_home=pm2_home,
    )
    env["POCKETLAB_PROCESS_ROLE"] = "qualification-owner"
    return validated, dict(review), database, state, env, opa_port


def _refresh_candidate_opa_service(run: Mapping[str, Any], review: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Refresh the recorded OPA PID after the real supervisor restarts it."""
    current = _candidate_pm2_record(run, env)
    services = []
    for item in review.get("services") or []:
        if isinstance(item, Mapping) and item.get("pm2_name") == "pocket-opa":
            services.append({**dict(item), "pid": current["pid"], "status": current["status"]})
        else:
            services.append(dict(item) if isinstance(item, Mapping) else item)
    return {**dict(review), "services": services}


def _candidate_policy_runtime_observation(database: Path, env: Mapping[str, str], opa_port: int) -> dict[str, Any]:
    """Observe policy DB state and the candidate OPA after owner reconciliation."""
    try:
        with sqlite3.connect(database, timeout=15) as conn:
            row = conn.execute(
                "SELECT active_revision_id,known_good_revision_id FROM policy_runtime_state WHERE state_id=1"
            ).fetchone()
            operation = conn.execute(
                "SELECT state FROM policy_activation_operations ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
    except sqlite3.Error as exc:
        raise QualificationControllerError("candidate_policy_observation_failed", "The candidate policy runtime state could not be observed.") from exc
    health, _ = _runner()._http_json(f"http://127.0.0.1:{int(opa_port)}/health")
    revision_status, revision_payload = _runner()._http_json(f"http://127.0.0.1:{int(opa_port)}/v1/data/pocketlab/meta/revision")
    observed = revision_payload.get("result") if isinstance(revision_payload, dict) else None
    active = str(row[0]) if row else ""
    known_good = str(row[1]) if row else ""
    return {
        "database_active_revision": active,
        "database_known_good_revision": known_good,
        "operation_state": str(operation[0]) if operation else None,
        "opa_health_status": int(health),
        "opa_revision_status": int(revision_status),
        "opa_observed_revision": observed if isinstance(observed, str) else None,
        "sanitized": True,
    }


def _candidate_policy_supervisor(run: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Run the existing candidate core supervisor for one queued policy op."""
    validated = _validate_run(run)
    paths = validated["paths_resolved"]
    supervisor_env = dict(env)
    supervisor_env["POCKETLAB_PROCESS_ROLE"] = "core-supervisor"
    command = [
        sys.executable,
        "-c",
        "from pocketlab_core_supervisor import LiteCoreSupervisor; import json; result = LiteCoreSupervisor().reconcile_policy_activation(); print(json.dumps(result or {'event': 'no_policy_activation'}, sort_keys=True))",
    ]
    result = _run(command, env=supervisor_env, cwd=paths["candidate"], timeout=180)
    try:
        payload = json.loads((result.stdout or "{}").strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        payload = {"event": "policy_reconciliation_invalid_output", "acted": False}
    if not isinstance(payload, dict):
        payload = {"event": "policy_reconciliation_invalid_output", "acted": False}
    payload["stderr_tail"] = _sanitize_tail(result.stderr, Path(str(validated["run_root"])))
    payload["returncode"] = int(result.returncode)
    payload["sanitized"] = True
    return payload


def _candidate_policy_source_sync(run: Mapping[str, Any], review: Mapping[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    """Queue the fixed policy-source sync through the existing assurance API.

    The policy-sync endpoint is intentionally not a generic policy loader.  It
    accepts only a short-lived, key-bound ``security-assurance-runner`` session
    and owns the source-selection/verification rules on the backend.  Keep the
    session token in this process only, revoke it in all paths, and persist
    only sanitized operation state.
    """
    validated = _validate_run(run)
    material = _assurance_material(validated, create=False)
    api_url = str(review.get("api_url") or "").strip()
    if material is None or not api_url:
        raise QualificationControllerError("candidate_policy_assurance_unavailable", "The candidate policy owner has no run-owned assurance bootstrap material.")
    # Capture the external key path before entering the isolated child
    # environment.  That environment intentionally points HOME at the
    # run-owned root; recomputing Path.home() inside it would make the
    # harness see a repository-local key and reject the bootstrap.
    assurance_key_file = str(_qualification_assurance_key_path(validated))
    assurance_env = dict(env)
    assurance_env["POCKETLAB_HARNESS_API_URL"] = api_url
    lease: dict[str, Any] | None = None
    sync: dict[str, Any] | None = None
    revoke: dict[str, Any] | None = None
    session_token = ""
    try:
        from scripts.dev.lite import harness as harness_client
        from scripts.dev.lite import security_assurance

        with _environment(assurance_env):
            lease = harness_client.bootstrap_session(
                principal_id=material["principal_id"],
                key_file=assurance_key_file,
                ttl_seconds=300,
            )
            session_token = str(lease.get("session_token") or "").strip()
            if not session_token:
                raise QualificationControllerError("candidate_policy_assurance_failed", "The assurance bootstrap did not return a session.")
            try:
                # The API queues the source-selected operation; the existing
                # core supervisor is the owner that validates and applies it.
                # Queueing and waiting in ``security_assurance._sync_policy``
                # before invoking that owner would deadlock this isolated
                # candidate-review lane, which intentionally starts only the
                # API, Caddy and OPA services.
                queued = security_assurance._request(
                    "POST",
                    "/api/lite/harness/security-assurance/policy-sync",
                    {},
                    authenticated=True,
                    session_token=session_token,
                )
                owner = _candidate_policy_supervisor(validated, env)
                deadline = time.monotonic() + 120.0
                source_status: dict[str, Any] = {}
                while True:
                    source_status = security_assurance._request(
                        "GET",
                        "/api/lite/harness/security-assurance/policy-sync/status",
                        authenticated=True,
                        session_token=session_token,
                    )
                    source = source_status.get("source") if isinstance(source_status.get("source"), Mapping) else {}
                    active_revision = str(source.get("active_revision") or "")
                    known_good_revision = str(source.get("known_good_revision") or "")
                    repository_revision = str(source.get("repository_revision") or "")
                    source_ready = (
                        bool(source.get("durable"))
                        and not bool(source.get("source_update_required"))
                        and not bool(source.get("activation_in_progress"))
                        and bool(active_revision)
                        and active_revision == known_good_revision == repository_revision
                    )
                    if source_ready or time.monotonic() >= deadline:
                        break
                    time.sleep(min(2.0, max(0.1, deadline - time.monotonic())))
                source = source_status.get("source") if isinstance(source_status.get("source"), Mapping) else {}
                active_revision = str(source.get("active_revision") or "")
                known_good_revision = str(source.get("known_good_revision") or "")
                repository_revision = str(source.get("repository_revision") or "")
                source_ready = (
                    bool(source.get("durable"))
                    and not bool(source.get("source_update_required"))
                    and not bool(source.get("activation_in_progress"))
                    and bool(active_revision)
                    and active_revision == known_good_revision == repository_revision
                )
                sync = {
                    "status": "PASS" if source_ready and int(owner.get("returncode", 1)) == 0 else "BLOCKED",
                    "request": queued,
                    "owner": owner,
                    "source_status": source_status,
                    "sanitized": True,
                }
            finally:
                revoke = harness_client.revoke_authenticated_principal(session_token=session_token)
    except QualificationControllerError:
        raise
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        raise QualificationControllerError("candidate_policy_assurance_failed", "The candidate policy source sync could not obtain valid assurance.") from exc
    sanitized_sync = sync if isinstance(sync, dict) else {"status": "BLOCKED"}
    sanitized_revoke = revoke if isinstance(revoke, dict) else {"status": "UNKNOWN"}
    sync_status = str(sanitized_sync.get("status") or "").upper()
    revoke_status = str(sanitized_revoke.get("status") or "").upper()
    evidence = {
        "status": "PASS" if sync_status == "PASS" and revoke_status in {"PASS", "REVOKED", "OK", ""} else "BLOCKED",
        "sync": sanitized_sync,
        "session_revocation": sanitized_revoke,
        "principal_id": material["principal_id"],
        "public_key_fingerprint": material["public_key_fingerprint"],
        "api_origin": api_url,
        "session_token_persisted": False,
        "sanitized": True,
    }
    if evidence["status"] != "PASS":
        raise QualificationControllerError("candidate_policy_assurance_failed", "The candidate policy source sync did not complete with independently bounded assurance.")
    return evidence


def candidate_policy_reconcile(run: dict[str, Any]) -> dict[str, Any]:
    """Advance the actual candidate policy owner for a queued source update."""
    validated, review, database, state, env, opa_port = _candidate_review_context(run)
    assurance = _candidate_policy_source_sync(validated, review, env)
    payload = ((assurance.get("sync") or {}).get("owner") if isinstance(assurance.get("sync"), Mapping) else None)
    if not isinstance(payload, dict):
        payload = _candidate_policy_supervisor(validated, env)
    try:
        refreshed_review = _refresh_candidate_opa_service(validated, review, env)
    except QualificationControllerError:
        refreshed_review = review
    observation = _candidate_policy_runtime_observation(database, env, opa_port)
    expected = str(payload.get("revision") or observation.get("database_active_revision") or "")
    independently_converged = (
        expected
        and observation.get("database_active_revision") == expected
        and observation.get("database_known_good_revision") == expected
        and observation.get("opa_observed_revision") == expected
        and observation.get("opa_health_status") == 200
        and observation.get("opa_revision_status") == 200
        and observation.get("operation_state") in {None, "active"}
    )
    activation_owned = payload.get("event") == "policy_activation_active" and payload.get("acted") is True
    already_converged = payload.get("event") == "no_policy_activation" and independently_converged
    passed = int(payload.get("returncode", 1)) == 0 and independently_converged and (activation_owned or already_converged)
    if already_converged:
        payload["event"] = "policy_already_converged"
        payload["acted"] = False
        payload["convergence_observed"] = True
    reconciliation = {"status": "PASS" if passed else "BLOCKED", "assurance": assurance, "owner": payload, "observation": observation, "sanitized": True}
    if not passed:
        updated = _write_phase(validated, phase="policy_reconciliation_required", next_action="repair_candidate_policy_owner", status="BLOCKED", candidate_review=refreshed_review, policy_reconciliation=reconciliation)
        _report(updated, "policy-reconciliation.json", reconciliation)
        raise QualificationControllerError("candidate_policy_reconciliation_failed", "The candidate policy owner did not establish independently observed policy convergence.")
    updated = _write_phase(
        validated,
        phase="candidate_policy_ready",
        next_action="refresh_candidate_trust_observation",
        status="RUNNING",
        candidate_review=refreshed_review,
        policy_reconciliation=reconciliation,
        evidence=[*(validated.get("evidence") or []), "candidate_policy_owner", "candidate_policy_convergence"],
    )
    _report(updated, "policy-reconciliation.json", reconciliation)
    return updated


def candidate_trust_check(run: dict[str, Any]) -> dict[str, Any]:
    """Refresh the release worker's trust receipt in the candidate review DB."""
    validated, review, database, state, env, _opa_port = _candidate_review_context(run)
    paths = validated["paths_resolved"]
    env["POCKETLAB_PROCESS_ROLE"] = "release-worker"
    # Do not reuse a completed worker command id: the release owner treats it
    # as a replay and returns the old result without obtaining a fresh
    # independently signed time receipt.
    command = [sys.executable, str(TRUST_BOOTSTRAP), "release-check", "--command-id", "qualification-candidate-trust-" + str(validated["run_id"]) + "-" + secrets.token_hex(8)]
    result = _run(command, env=env, cwd=paths["candidate"], timeout=360)
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        payload = {"status": "BLOCKED", "reason_code": "candidate_trust_worker_invalid_output"}
    if not isinstance(payload, dict):
        payload = {"status": "BLOCKED", "reason_code": "candidate_trust_worker_invalid_output"}
    payload["stderr_tail"] = _sanitize_tail(result.stderr, Path(str(validated["run_root"])))
    payload["returncode"] = int(result.returncode)
    payload["sanitized"] = True
    receipt: dict[str, Any] = {}
    try:
        with sqlite3.connect(database, timeout=15) as conn:
            row = conn.execute("SELECT state,review_json FROM lite_release_trust_observation WHERE singleton_id=1").fetchone()
            if row:
                receipt = json.loads(row[1] or "{}")
    except (sqlite3.Error, json.JSONDecodeError) as exc:
        raise QualificationControllerError("candidate_trust_observation_failed", "The candidate release-trust receipt could not be independently observed.") from exc
    observed = payload.get("trust_observation") if isinstance(payload.get("trust_observation"), Mapping) else {}
    receipt_source = str(receipt.get("source_commit") or observed.get("source_commit") or "")
    passed = (
        result.returncode == 0
        and payload.get("status") == "PASS"
        and observed.get("state") == "historical_evidence"
        and observed.get("source_commit") == validated["candidate_sha"]
        and receipt_source == validated["candidate_sha"]
        and receipt.get("authenticity") == "verified"
        and receipt.get("integrity") == "verified"
        and receipt.get("provenance") == "verified"
    )
    payload["candidate_database_receipt"] = {
        "state": str(receipt.get("state") or "") or None,
        "source_commit": receipt_source or None,
        "authenticity": receipt.get("authenticity"),
        "integrity": receipt.get("integrity"),
        "provenance": receipt.get("provenance"),
        "sanitized": True,
    }
    payload["status"] = "PASS" if passed else "BLOCKED"
    if not passed:
        updated = _write_phase(validated, phase="trust_required", next_action="repair_candidate_trust_inputs", status="BLOCKED", candidate_trust_observation=payload)
        _report(updated, "candidate-trust-observation.json", payload)
        raise QualificationControllerError("candidate_trust_verification_failed", "The candidate release worker did not establish a current authenticated trust receipt.")
    updated = _write_phase(
        validated,
        phase="awaiting_owner",
        next_action="review_candidate_and_request_purpose_bound_execution_authorization",
        status="AWAITING_OPERATOR",
        candidate_trust_observation=payload,
        evidence=[*(validated.get("evidence") or []), "candidate_trust_observation", "candidate_trust_receipt"],
    )
    _report(updated, "candidate-trust-observation.json", payload)
    return updated


def _prepared_release_handoff(run: Mapping[str, Any], grant_id: str) -> bool:
    """Return whether the backend-owned grant has a complete handoff.

    Owner confirmation creates a pending grant.  The release worker is the
    only component allowed to claim that grant and materialize its immutable
    handoff.  Keep this check read-only so the continuation cannot promote a
    pending, claimed, expired, or partially staged grant.
    """
    value = str(grant_id or "").strip().lower()
    if len(value) != 32 or any(char not in "0123456789abcdef" for char in value):
        raise QualificationControllerError("grant_id_invalid", "The release execution grant identifier is invalid.")
    review = run.get("candidate_review") if isinstance(run.get("candidate_review"), Mapping) else {}
    database = _run_owned_path(run, str(review.get("database") or ""), "candidate_review_database")
    state = _run_owned_path(run, str(review.get("state") or ""), "candidate_review_state")
    handoff = state / "backend-runtime" / "coordinated" / value / "handoff.json"
    try:
        handoff.relative_to(Path(str(run["run_root"])).resolve(strict=True))
    except ValueError as exc:
        raise QualificationControllerError("handoff_path_invalid", "The release handoff escaped the qualification root.") from exc
    try:
        with sqlite3.connect(database, timeout=2) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT state,handoff_sha256,expires_at,revoked_at FROM lite_lifecycle_release_execution WHERE grant_id=?",
                (value,),
            ).fetchone()
    except sqlite3.Error as exc:
        raise QualificationControllerError("execution_state_unavailable", "The candidate execution state could not be observed safely.") from exc
    return bool(
        row
        and row["state"] == "prepared"
        and row["revoked_at"] is None
        and _epoch(str(row["expires_at"] or "")) > time.time()
        and isinstance(row["handoff_sha256"], str)
        and len(row["handoff_sha256"]) == 64
        and handoff.is_file()
        and not handoff.is_symlink()
    )


def _wait_for_candidate_database_quiescence(run: Mapping[str, Any], *, timeout_seconds: float = 12.0) -> None:
    """Wait for the review API's SQLite writer to release its run-owned DB.

    Stopping the browser review process is asynchronous.  The live promotion
    owner must not race its final request/connection close; a bounded
    ``BEGIN IMMEDIATE`` probe proves that no review writer still holds the
    database before the native owner takes its writer fence.
    """
    review = run.get("candidate_review") if isinstance(run.get("candidate_review"), Mapping) else {}
    database = _run_owned_path(run, str(review.get("database") or ""), "candidate_review_database")
    deadline = time.monotonic() + max(1.0, min(float(timeout_seconds), 30.0))
    while time.monotonic() < deadline:
        try:
            with sqlite3.connect(database, timeout=0.25, isolation_level=None) as conn:
                conn.execute("PRAGMA busy_timeout=250")
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("ROLLBACK")
            return
        except sqlite3.OperationalError:
            time.sleep(0.2)
        except sqlite3.Error as exc:
            raise QualificationControllerError("candidate_database_quiescence_failed", "The candidate review database could not be quiesced safely.") from exc
    raise QualificationControllerError("candidate_database_quiescence_timeout", "The candidate review writer did not release its database within the bounded handoff window.")


def _prepare_baseline_recovery_snapshot(run: Mapping[str, Any]) -> dict[str, Any]:
    """Capture the exact pre-candidate SQLite generation for live recovery.

    The browser review database is deliberately migrated to the candidate
    schema so the candidate API can own the review and execution-grant flow.
    It is therefore not a valid checkpoint for restarting the older baseline
    runtime.  Keep the baseline generation as a separate, run-owned SQLite
    backup; the native promotion owner still claims and finalizes authority
    in the candidate control database.
    """
    validated = _validate_run(dict(run))
    paths = validated["paths_resolved"]
    root = Path(str(validated["run_root"])).resolve(strict=True)
    source = paths["state"] / "pocketlab-lite.sqlite3"
    target = paths["state"] / "backend-runtime" / "qualification-baseline-recovery.sqlite3"
    if source.is_symlink() or not source.is_file():
        raise QualificationControllerError("baseline_recovery_database_missing", "The isolated baseline database is unavailable for recovery.")
    try:
        source.resolve(strict=True).relative_to(root)
        target.resolve(strict=False).relative_to(root)
    except ValueError as exc:
        raise QualificationControllerError("baseline_recovery_database_scope_invalid", "The isolated baseline recovery database escaped the qualification root.") from exc
    if target.is_symlink():
        raise QualificationControllerError("baseline_recovery_database_symlink", "The baseline recovery database may not be a symlink.")
    backup = _copy_sqlite_snapshot(source, target, root)
    try:
        with sqlite3.connect(f"file:{target}?mode=ro", uri=True, timeout=5) as conn:
            row = conn.execute("SELECT COALESCE(MAX(version),0) FROM schema_migrations").fetchone()
            schema = int(row[0] or 0) if row else 0
    except sqlite3.Error as exc:
        raise QualificationControllerError("baseline_recovery_database_invalid", "The isolated baseline recovery database schema could not be observed.") from exc
    if schema <= 0:
        raise QualificationControllerError("baseline_recovery_database_invalid", "The isolated baseline recovery database has no migration ledger.")
    return {
        "status": "PASS",
        "database": _root_relative(target, root),
        "schema": schema,
        "sha256": _sha256(target),
        "backup": backup,
        "sanitized": True,
    }


def _ensure_prepared_handoff(run: dict[str, Any], grant_id: str) -> dict[str, Any]:
    """Complete the release-worker handoff before stopping the review lane."""
    validated = _validate_run(run)
    if _prepared_release_handoff(validated, grant_id):
        return validated
    # This invokes the real release worker against the candidate review DB.
    # It may claim a pending grant and finish the durable handoff; it never
    # inserts or edits lifecycle authority rows from the controller.
    refreshed = candidate_trust_check(validated)
    if not _prepared_release_handoff(refreshed, grant_id):
        raise QualificationControllerError("execution_handoff_unavailable", "The release worker did not produce a current prepared handoff for the authorized grant.")
    return refreshed


def _issue_qualification_authorities(run: Mapping[str, Any], *, grant_id: str, preparation: Mapping[str, Any]) -> dict[str, Any]:
    """Issue disposable authorities after the native checkpoint is immutable."""
    scope = preparation.get("scope") if isinstance(preparation.get("scope"), Mapping) else {}
    checkpoint_sha = str(preparation.get("checkpoint_sha256") or "")
    preflight_sha = str(preparation.get("preflight_sha256") or "")
    artifact_sha = str(scope.get("source_sha256") or "")
    target_schema = scope.get("target_schema")
    if (not scope or scope.get("source_commit") != run.get("candidate_sha")
            or scope.get("baseline_commit") != run.get("baseline_sha")
            or not isinstance(target_schema, int) or not all(len(value) == 64 and all(char in "0123456789abcdef" for char in value) for value in (checkpoint_sha, preflight_sha, artifact_sha))):
        raise QualificationControllerError("coordinated_authority_binding_invalid", "The native checkpoint is incomplete or is not bound to this exact candidate.")
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:
        raise QualificationControllerError("qualification_crypto_unavailable", "Disposable qualification authorities require Ed25519 support.") from exc
    root = _run_owned_path(run, "state/backend-runtime/qualification-authority", "qualification_authority")
    if root.exists() and root.is_symlink():
        raise QualificationControllerError("qualification_authority_path_invalid", "The qualification authority directory may not be a symlink.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    device_id = "qualification-" + str(run["run_id"])
    promotion_private = root / "promotion-key"
    promotion_public = root / "promotion-key.pub"
    recovery_private = root / "recovery-key"
    recovery_public = root / "recovery-key.pub"
    promotion_authorization = root / "promotion-authorization.json"
    recovery_authorization = root / "recovery-authorization.json"
    for path in (promotion_private, promotion_public, recovery_private, recovery_public, promotion_authorization, recovery_authorization):
        if path.is_symlink():
            raise QualificationControllerError("qualification_authority_path_invalid", "A qualification authority file may not be a symlink.")
        path.unlink(missing_ok=True)

    def create_key(private_path: Path, public_path: Path) -> None:
        key = Ed25519PrivateKey.generate()
        private_path.write_bytes(key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()))
        private_path.chmod(0o600)
        public_path.write_text(_promotion_module()._b64u(key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)) + "\n", encoding="ascii")
        public_path.chmod(0o600)

    create_key(promotion_private, promotion_public)
    create_key(recovery_private, recovery_public)
    promotion = _promotion_module()
    payload = promotion.authorization_payload(
        candidate_sha=str(scope["source_commit"]),
        current_sha=str(scope["baseline_commit"]),
        device_id=device_id,
        target_schema=target_schema,
        artifact_sha256=artifact_sha,
        backup_receipt_sha256=checkpoint_sha,
        restore_receipt_sha256=checkpoint_sha,
        preflight_sha256=preflight_sha,
        audit_identity="isolated-coordinated-runtime-qualification",
    )
    promotion.issue_authorization(private_key=promotion_private, output=promotion_authorization, payload=payload)
    promotion.issue_recovery_authorization(
        private_key=recovery_private,
        output=recovery_authorization,
        candidate_sha=str(scope["source_commit"]),
        current_sha=str(scope["baseline_commit"]),
        device_id=device_id,
        checkpoint_sha256=checkpoint_sha,
        audit_identity="isolated-coordinated-runtime-recovery",
    )
    expected = {
        "candidate_sha": str(scope["source_commit"]),
        "current_production_sha": str(scope["baseline_commit"]),
        "target_device_id": device_id,
        "target_schema": target_schema,
        "artifact_sha256": artifact_sha,
        "backup_receipt_sha256": checkpoint_sha,
        "restore_receipt_sha256": checkpoint_sha,
        "preflight_sha256": preflight_sha,
    }
    promotion.verify_authorization(promotion_authorization, expected=expected, public_key=promotion_public)
    return {
        "authorization": promotion_authorization,
        "promotion_public_key": promotion_public,
        "recovery_authorization": recovery_authorization,
        "recovery_public_key": recovery_public,
        "promotion_public_key_sha256": _sha256(promotion_public.read_bytes()),
        "recovery_public_key_sha256": _sha256(recovery_public.read_bytes()),
        "checkpoint_sha256": checkpoint_sha,
        "preflight_sha256": preflight_sha,
        "status": "PASS",
        "sanitized": True,
    }


def _promotion(run: dict[str, Any], *, owner_evidence: Path | None, grant_id: str | None, authorization: Path | None, promotion_public_key: Path | None, recovery_authorization: Path | None, recovery_public_key: Path | None, issue_qualification_authorities: bool = False, interrupt_after: str | None = None) -> dict[str, Any]:
    validated = _validate_run(run)
    required = {"owner_evidence": owner_evidence, "grant_id": grant_id}
    if not issue_qualification_authorities:
        required.update({"authorization": authorization, "promotion_public_key": promotion_public_key, "recovery_authorization": recovery_authorization, "recovery_public_key": recovery_public_key})
    elif any(value is not None for value in (authorization, promotion_public_key, recovery_authorization, recovery_public_key)):
        raise QualificationControllerError("execution_authority_inputs_conflict", "Automatic qualification authority issuance cannot be combined with supplied authority files.")
    missing = [key for key, value in required.items() if value is None]
    if missing:
        raise QualificationControllerError("execution_authority_incomplete", "The execution continuation is missing: " + ", ".join(missing) + ".")
    allowed_interrupts = {"checkpointed", "database_staged", "cutover_started", "pointer_and_database_promoted"}
    if interrupt_after is not None and interrupt_after not in allowed_interrupts:
        raise QualificationControllerError("qualification_interrupt_phase_invalid", "The requested qualification interruption phase is unsupported.")
    _recheck_storage_admission(validated)
    validated = _ensure_prepared_handoff(validated, str(grant_id))
    owner = _owner_evidence(validated, owner_evidence)
    paths = validated["paths_resolved"]
    if ((validated.get("candidate_review") or {}).get("status") if isinstance(validated.get("candidate_review"), Mapping) else None) != "PASS":
        raise QualificationControllerError("candidate_review_not_ready", "Actual coordinated promotion requires the exact candidate runtime review lane.")
    if not _stop_candidate_review_services(validated):
        raise QualificationControllerError("candidate_review_cleanup_failed", "The browser review owners could not be stopped before live promotion.")
    recovery_snapshot = _prepare_baseline_recovery_snapshot(validated)
    validated = _write_phase(
        validated,
        phase=str(validated.get("phase") or "owner_ready"),
        next_action="prepare_current_isolated_cutover_checkpoint",
        status=str(validated.get("status") or "RUNNING"),
        baseline_recovery_database=recovery_snapshot["database"],
        baseline_recovery_snapshot=recovery_snapshot,
    )
    _wait_for_candidate_database_quiescence(validated)
    validated = dict(validated)
    validated["candidate_review"] = {**(validated.get("candidate_review") or {}), "services": [], "status": "PASS", "review_services_stopped": True}
    env = _candidate_runtime_env(validated)
    # The cutover checkpoint must be created only after the browser review
    # owners have stopped and their SQLite writer has released the database.
    # Preparing it earlier lets the review API append projection telemetry
    # between checkpoint creation and the native writer fence; the live owner
    # must reject that drift rather than treating it as a safe cutover.
    prepare_command = [
        sys.executable,
        str(PROMOTION),
        "prepare-coordinated",
        "--grant-id",
        str(grant_id),
    ]
    if validated.get("p5_r03"):
        from dev_storage_controller_recovery import mark_native_operation
        mark_native_operation(validated, str(grant_id))
    prepare_result = _run(prepare_command, env=env, cwd=paths["baseline"], timeout=600)
    try:
        prepare_payload = json.loads(prepare_result.stdout or prepare_result.stderr)
    except json.JSONDecodeError:
        prepare_payload = {"status": "FAIL", "reason_code": "coordinated_prepare_invalid_output"}
    if prepare_result.returncode != 0 or prepare_payload.get("status") != "checkpoint_ready":
        updated = _write_phase(
            validated,
            phase="owner_ready",
            next_action="repair_coordinated_checkpoint_preparation",
            status="BLOCKED",
            authority={"owner": owner, "promotion": "checkpoint_not_prepared", "recovery": "available_if_valid"},
            cutover={"status": "BLOCKED", "preparation": prepare_payload, "production_execution": False},
        )
        _report(updated, "cutover.json", {"status": "BLOCKED", "run_id": updated["run_id"], "candidate_sha": updated["candidate_sha"], "owner": owner, "preparation": prepare_payload, "production_execution": False, "sanitized": True})
        raise QualificationControllerError("coordinated_checkpoint_prepare_failed", "The native promotion owner could not prepare a current isolated cutover checkpoint.")
    issued = None
    if issue_qualification_authorities:
        issued = _issue_qualification_authorities(validated, grant_id=str(grant_id), preparation=prepare_payload)
        authorization = issued["authorization"]
        promotion_public_key = issued["promotion_public_key"]
        recovery_authorization = issued["recovery_authorization"]
        recovery_public_key = issued["recovery_public_key"]
        authority = {"owner": owner, "promotion": "issued_after_native_checkpoint", "recovery": "issued_after_native_checkpoint", "key_pins": {"promotion": issued["promotion_public_key_sha256"], "recovery": issued["recovery_public_key_sha256"]}, "sanitized": True}
    else:
        authority = {"owner": owner, "promotion": "supplied_exact_bound_authority", "recovery": "supplied_exact_bound_authority", "sanitized": True}
    # The live owner independently pins both disposable authority public-key
    # files.  The private keys remain outside the manifest and are never
    # passed through evidence or browser state.
    env["POCKETLAB_RELEASE_PROMOTION_KEY_SHA256"] = _sha256(Path(str(promotion_public_key)))
    env["POCKETLAB_RELEASE_RECOVERY_KEY_SHA256"] = _sha256(Path(str(recovery_public_key)))
    if interrupt_after is not None:
        env["POCKETLAB_QUALIFICATION_INTERRUPT_AFTER"] = interrupt_after
    command = [sys.executable, str(PROMOTION), "activate-coordinated", "--grant-id", str(grant_id), "--authorization", str(authorization), "--promotion-public-key", str(promotion_public_key), "--recovery-authorization", str(recovery_authorization), "--recovery-public-key", str(recovery_public_key), "--confirm-cutover"]
    if validated.get("p5_r03"):
        mark_native_operation(validated, str(grant_id), activation=True)
    result = _run(command, env=env, cwd=paths["baseline"], timeout=600)
    try:
        payload = json.loads(result.stdout or result.stderr)
    except json.JSONDecodeError:
        payload = {
            "status": "FAIL",
            "reason_code": "promotion_owner_invalid_output",
            "returncode": int(result.returncode),
            "stdout_tail": _sanitize_tail(result.stdout, Path(str(validated["run_root"]))),
            "stderr_tail": _sanitize_tail(result.stderr, Path(str(validated["run_root"]))),
            "sanitized": True,
        }
    if result.returncode != 0 or payload.get("status") != "committed":
        updated = _write_phase(validated, phase="recovery_required", next_action="inspect_journal_and_use_separate_recovery_authorization", status="BLOCKED", authority={**authority, "promotion": "rejected_or_uncertain", "recovery": "available_if_valid"}, cutover={"status": "FAIL", "preparation": prepare_payload, "owner": payload, "production_execution": False})
        _report(updated, "cutover.json", {"status": "FAIL", "run_id": updated["run_id"], "candidate_sha": updated["candidate_sha"], "owner": owner, "preparation": prepare_payload, "promotion": payload, "production_execution": False, "sanitized": True})
        raise QualificationControllerError("coordinated_cutover_failed", "The existing coordinated promotion owner did not commit the isolated cutover.")
    updated = _write_phase(validated, phase="committed", next_action="recover_or_cleanup", status="PASS", authority={**authority, "promotion": "backend_verified", "recovery": "separately_bound"}, cutover={"status": "PASS", "preparation": prepare_payload, "owner": payload, "production_execution": False})
    _report(updated, "cutover.json", {"status": "PASS", "run_id": updated["run_id"], "baseline_sha": updated["baseline_sha"], "candidate_sha": updated["candidate_sha"], "owner": owner, "preparation": prepare_payload, "promotion": payload, "authority": {"status": "PASS", "issued_after_native_checkpoint": bool(issued), "sanitized": True}, "production_execution": False, "sanitized": True})
    return updated


def _recover(run: dict[str, Any], *, journal: Path, recovery_authorization: Path, recovery_public_key: Path) -> dict[str, Any]:
    validated = _validate_run(run)
    paths = validated["paths_resolved"]
    candidate_review = validated.get("candidate_review") if isinstance(validated.get("candidate_review"), Mapping) else {}
    if candidate_review.get("status") != "PASS":
        raise QualificationControllerError("candidate_review_not_ready", "Actual coordinated recovery requires the exact candidate runtime lane.")
    journal = _run_argument_path(validated, journal, "recovery journal")
    if validated.get("p5_r03"):
        from dev_storage_controller_recovery import require_recovery_lineage
        require_recovery_lineage(validated, journal)
    recovery_authorization = _run_argument_path(validated, recovery_authorization, "recovery authorization")
    recovery_public_key = _run_argument_path(validated, recovery_public_key, "recovery public key")
    env = _candidate_runtime_env(validated)
    command = [sys.executable, str(PROMOTION), "recover-coordinated", "--journal", str(journal), "--candidate-sha", str(validated["candidate_sha"]), "--current-sha", str(validated["baseline_sha"]), "--device-id", "qualification-" + str(validated["run_id"]), "--recovery-authorization", str(recovery_authorization), "--recovery-public-key", str(recovery_public_key), "--confirm-recovery"]
    result = _run(command, env=env, cwd=paths["baseline"], timeout=600)
    try:
        payload = json.loads(result.stdout or result.stderr)
    except json.JSONDecodeError:
        payload = {"status": "FAIL", "reason_code": "recovery_owner_invalid_output"}
    newer_writes = _newer_write_evidence(payload)
    if result.returncode == 0 and payload.get("status") == "already_terminal":
        # A committed or already-rolled-back journal is not a recovery
        # execution.  Preserve the cutover result, but make the missing
        # recovery qualification explicit so this command cannot manufacture
        # a recovery PASS from a terminal-state acknowledgement.
        updated = _write_phase(
            validated,
            phase=str(validated.get("phase") or "committed"),
            next_action="cleanup_or_new_interruption_run",
            status="BLOCKED",
            recovery={
                "status": "NOT_RUN",
                "reason_code": "already_terminal",
                "owner": payload,
                "newer_writes": newer_writes,
            },
        )
        _report(
            updated,
            "recovery.json",
            {
                "status": "NOT_RUN",
                "qualification_status": "BLOCKED",
                "run_id": updated["run_id"],
                "candidate_sha": updated["candidate_sha"],
                "owner": payload,
                "newer_writes": newer_writes,
                "sanitized": True,
            },
        )
        return updated
    if (
        result.returncode == 0
        and payload.get("status") == "aborted"
        and payload.get("disposition") == "no_cutover_observed"
    ):
        # A separately authorized recovery can safely reconcile an
        # interruption that stopped before the active pointer/database
        # changed, but that is not a recovery execution PASS. Preserve the
        # blocked qualification disposition so a cleanup success cannot mask
        # the need for a later post-cutover recovery scenario.
        updated = _write_phase(
            validated,
            phase="recovery_required",
            next_action="cleanup_or_new_interruption_run",
            status="BLOCKED",
            recovery={
                "status": "NOT_RUN",
                "reason_code": "no_cutover_observed",
                "owner": payload,
                "newer_writes": newer_writes,
            },
        )
        _report(
            updated,
            "recovery.json",
            {
                "status": "NOT_RUN",
                "qualification_status": "BLOCKED",
                "run_id": updated["run_id"],
                "candidate_sha": updated["candidate_sha"],
                "owner": payload,
                "newer_writes": newer_writes,
                "sanitized": True,
            },
        )
        return updated
    if result.returncode != 0 or payload.get("status") not in {"recovered", "rolled_back", "already_terminal"}:
        updated = _write_phase(validated, phase="recovery_required", next_action="manual_recovery_review", status="BLOCKED", recovery={"status": "FAIL", "owner": payload, "newer_writes": newer_writes})
        _report(updated, "recovery.json", {"status": "FAIL", "run_id": updated["run_id"], "candidate_sha": updated["candidate_sha"], "owner": payload, "sanitized": True})
        raise QualificationControllerError("recovery_failed", "The existing recovery owner did not independently verify recovery.")
    updated = _write_phase(validated, phase="recovered", next_action="cleanup", status="PASS", recovery={"status": "PASS", "owner": payload, "newer_writes": newer_writes})
    _report(updated, "recovery.json", {"status": "PASS", "run_id": updated["run_id"], "candidate_sha": updated["candidate_sha"], "owner": payload, "newer_writes": newer_writes, "sanitized": True})
    return updated


def cleanup(run: dict[str, Any], *, remove_root: bool) -> dict[str, Any]:
    runner = _runner()
    validated = _validate_run(run, allow_expired=True)
    if validated.get("p5_r03"):
        # Do not mark a run cleaned, stop its recovery services or discard
        # its journal while an original native operation remains unresolved.
        from dev_storage_controller_recovery import require_native_terminal
        require_native_terminal(validated)
    paths = validated["paths_resolved"]
    env = _base_env(validated)
    candidate_services_stopped = _stop_candidate_review_services(validated)
    trust_cleanup_ok = _stop_trust_services(validated)
    runtime_cleanup_ok = runner._cleanup(env)
    assurance_key_cleanup_ok = _remove_qualification_assurance_key(validated)
    cleanup_ok = candidate_services_stopped and trust_cleanup_ok and runtime_cleanup_ok and assurance_key_cleanup_ok
    quiescence = None
    if cleanup_ok and validated.get("p4_storage_owner_digest"):
        sibling = str(Path(__file__).resolve().parent)
        if sibling not in sys.path:
            sys.path.insert(0, sibling)
        from dev_storage_run_quiescence import guarded
        quiescence = guarded(Path(validated["run_root"]), str(validated["run_id"]))
        cleanup_ok = quiescence is not None
    prior_status = str(validated.get("status") or "UNVALIDATED")
    # Cleanup is an operational disposition, never qualification evidence.
    # Preserve an unresolved or failed result even when owned services stop
    # cleanly; otherwise a cleanup-only success would mask a missing cutover,
    # recovery or human-authority requirement.
    qualification_status = prior_status if cleanup_ok else "BLOCKED"
    updated = _write_phase(validated, phase="cleaned", next_action="none", status=qualification_status, trust_services=[], candidate_review={**(validated.get("candidate_review") or {}), "services": [], "cleanup_status": "PASS" if candidate_services_stopped else "BLOCKED"}, cleanup={"status": "PASS" if cleanup_ok else "BLOCKED", "run_owned_services_stopped": cleanup_ok, "candidate_review_services_stopped": candidate_services_stopped, "trust_services_stopped": trust_cleanup_ok, "runtime_services_stopped": runtime_cleanup_ok, "assurance_key_removed": assurance_key_cleanup_ok, "prior_status": prior_status, "qualification_status": qualification_status, "root_removed": False})
    if updated.get("p5_r03"):
        updated["cleanup"]["p4_quiescence"] = quiescence
        _atomic_json(_manifest_path(Path(updated["run_root"])), updated)
    component_authority = None
    if cleanup_ok and updated.get("p4_storage_owner_digest"):
        try:
            from dev_storage_component_authority import (
                CONTROLLER_RETAINED_ROLES, protected_component_inventory,
                reconcile_terminal_inventory)
            component_authority = (CONTROLLER_RETAINED_ROLES,
                                   protected_component_inventory,
                                   reconcile_terminal_inventory)
            updated["cleanup"]["p4_protected_components"] = protected_component_inventory(
                Path(updated["run_root"]), "qualification-controller", updated["run_id"],
                updated["candidate_sha"], _git(ROOT, "rev-parse", updated["candidate_sha"] + "^{tree}"),
                updated["p4_storage_owner_digest"],
                paths={role: updated["paths"][role] for role in CONTROLLER_RETAINED_ROLES},
                keep_root=False, quiescent=True, baseline_commit=updated["baseline_sha"])
        except (OSError, ValueError, KeyError, TypeError, ImportError, subprocess.SubprocessError):
            updated["cleanup"]["p4_protected_components"] = {"status": "unresolved",
                "reference_complete": False, "execution_authorization": False}
        # Preserve the exact protected observation in the producer's manifest,
        # so the existing cleanup-source digest binds it.
        _atomic_json(_manifest_path(Path(updated["run_root"])), updated)
    if remove_root and cleanup_ok:
        root = Path(str(updated["run_root"]))
        if not root.is_absolute() or root.resolve() != root or root == ROOT or root == Path("/") or root.is_symlink():
            raise QualificationControllerError("run_root_cleanup_invalid", "The requested cleanup root is not a safe run-owned directory.")
        marker_digest = updated.get("p4_storage_owner_digest")
        if marker_digest is not None:
            from scripts.dev.lite.dev_storage_protected import require_root_owner
            try:
                require_root_owner(root, "qualification-controller", updated["run_id"], updated["candidate_sha"], marker_digest)
                if guarded(root, str(updated["run_id"])) is None:
                    raise ValueError("owned process references unresolved")
            except (OSError, ValueError, TypeError, KeyError) as exc:
                raise QualificationControllerError("run_root_cleanup_provenance_changed", "The newly managed run root ownership could not be verified; retain it for review.") from exc
        if updated.get("p5_r03"):
            from dev_storage_controller_recovery import capture_cleanup_removal
            capture_cleanup_removal(updated)
        shutil.rmtree(root)
        if root.exists():
            raise QualificationControllerError("run_root_cleanup_incomplete", "The owned run root remained after bounded cleanup.")
        updated["cleanup"]["root_removed"] = True
    if cleanup_ok and updated.get("p4_storage_owner_digest"):
        try:
            if component_authority is None:
                raise ValueError("P4_COMPONENT_AUTHORITY_UNAVAILABLE")
            retained_roles, observe_components, reconcile_components = component_authority
            inventory = updated["cleanup"].get("p4_protected_components")
            if not isinstance(inventory, dict):
                raise ValueError("P4_COMPONENT_INVENTORY_UNAVAILABLE")
            if updated["cleanup"].get("root_removed") is True:
                updated["cleanup"]["p4_terminal_components"] = reconcile_components(
                    inventory, root_removed=True, root_absence_observed=not root.exists())
            else:
                terminal_inventory = observe_components(
                    Path(updated["run_root"]), "qualification-controller", updated["run_id"],
                    updated["candidate_sha"], _git(ROOT, "rev-parse", updated["candidate_sha"] + "^{tree}"),
                    updated["p4_storage_owner_digest"],
                    paths={role: updated["paths"][role] for role in retained_roles},
                    keep_root=False, quiescent=True, baseline_commit=updated["baseline_sha"])
                updated["cleanup"]["p4_terminal_components"] = reconcile_components(
                    inventory, root_removed=False, terminal_inventory=terminal_inventory)
        except (OSError, ValueError, KeyError, TypeError, ImportError, subprocess.SubprocessError):
            updated["cleanup"]["p4_terminal_components"] = {
                "status": "unresolved", "reference_complete": False,
                "execution_authorization": False}
        try:
            sibling = str(Path(__file__).resolve().parent)
            if sibling not in sys.path:
                sys.path.insert(0, sibling)
            from dev_storage_component_authority import publish_controller
            if updated.get("p5_r03"):
                from dev_storage_controller_recovery import capture_cleanup_terminal
                if not updated["cleanup"]["root_removed"]:
                    _atomic_json(_manifest_path(Path(updated["run_root"])), updated)
                capture_cleanup_terminal(updated)
            publish_controller(ROOT, updated)
        except (OSError, ValueError, KeyError, TypeError, ImportError):
            print("WARNING P4 component observation unavailable; original cleanup semantics preserved", file=sys.stderr)
    # Do not recreate an R03 root after its native owner has removed it.
    # The existing P4 cleanup-source/component projection is outside that root.
    if not (updated.get("p5_r03") and updated["cleanup"].get("root_removed")):
        _report(updated, "cleanup.json", {"p4_protected_components": updated["cleanup"].get("p4_protected_components"), "p4_terminal_components": updated["cleanup"].get("p4_terminal_components"), "status": updated["status"], "cleanup_status": "PASS" if cleanup_ok else "BLOCKED", "qualification_status": qualification_status, "run_id": updated["run_id"], "services_stopped": cleanup_ok, "candidate_review_services_stopped": candidate_services_stopped, "trust_services_stopped": trust_cleanup_ok, "runtime_services_stopped": runtime_cleanup_ok, "assurance_key_removed": assurance_key_cleanup_ok, "root_removed": updated["cleanup"].get("root_removed", False), "sanitized": True})
    try:
        sibling = str(Path(__file__).resolve().parent)
        if sibling not in sys.path:
            sys.path.insert(0, sibling)
        from dev_storage_admission import notify_many, complete
        if cleanup_ok and updated.get("p5_reservation_id") and updated.get("p4_storage_owner_digest"):
            if updated.get("p5_r03"):
                # Preserve native cleanup semantics; only the exact owner
                # may publish the separate R03 readiness marker.
                try:
                    from dev_storage_controller_recovery import publish_cleanup_ready
                    if not updated["cleanup"]["root_removed"]:
                        _atomic_json(_manifest_path(Path(updated["run_root"])), updated)
                    publish_cleanup_ready(ROOT, updated)
                    updated["p5_r03_ready"] = True
                except (OSError, ValueError, KeyError, TypeError):
                    print("WARNING R03 controller storage finalization unproven", file=sys.stderr)
            else:
                complete(ROOT, "qualification-controller", {"reservation_id": updated["p5_reservation_id"]}, {"run_id": updated["run_id"], "cleanup": updated["cleanup"]}, scope=updated["run_id"])
        notify_many(ROOT, "qualification", "controller-summaries")
    except ImportError:
        pass
    return updated


def _print(value: Mapping[str, Any]) -> None:
    sanitized = dict(value)
    sanitized.pop("paths_resolved", None)
    print(json.dumps(sanitized, ensure_ascii=True, sort_keys=True, indent=2))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Pocket Lab Lite resumable coordinated-runtime qualification controller")
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--assurance-contract-stdin", action="store_true",
                                help="Require a canonical Increment A proposal on stdin for new managed prepare")
    prepare_parser.add_argument("--baseline-sha", required=True)
    prepare_parser.add_argument("--candidate-sha", required=True)
    prepare_parser.add_argument("--run-root", type=Path)
    prepare_parser.add_argument("--evidence-dir", type=Path)
    prepare_parser.add_argument("--ttl-minutes", type=int, default=DEFAULT_TTL_MINUTES)
    for name in ("npm-bin", "nats-bin", "caddy-bin", "opa-bin"):
        prepare_parser.add_argument("--" + name)
    for name in ("start", "status", "cleanup"):
        command = commands.add_parser(name)
        command.add_argument("--run-root", type=Path, required=True)
    commands.choices["cleanup"].add_argument("--remove-root", action="store_true")
    renew_parser = commands.add_parser("renew")
    renew_parser.add_argument("--run-root", type=Path, required=True)
    renew_parser.add_argument("--ttl-minutes", type=int, default=DEFAULT_TTL_MINUTES)
    owner = commands.add_parser("await-owner")
    owner.add_argument("--run-root", type=Path, required=True)
    owner.add_argument("--origin", required=True)
    trust_check_parser = commands.add_parser("trust-check")
    trust_check_parser.add_argument("--run-root", type=Path, required=True)
    candidate_trust_parser = commands.add_parser("candidate-trust-check")
    candidate_trust_parser.add_argument("--run-root", type=Path, required=True)
    candidate_start = commands.add_parser("candidate-start")
    candidate_start.add_argument("--run-root", type=Path, required=True)
    policy_reconcile = commands.add_parser("policy-reconcile")
    policy_reconcile.add_argument("--run-root", type=Path, required=True)
    owner_evidence = commands.add_parser("owner-evidence")
    owner_evidence.add_argument("--run-root", type=Path, required=True)
    owner_evidence.add_argument("--output", type=Path, required=True)
    owner_evidence.add_argument("--grant-id")
    resume = commands.add_parser("resume")
    resume.add_argument("--run-root", type=Path, required=True)
    resume.add_argument("--owner-evidence", type=Path, required=True)
    resume.add_argument("--grant-id", required=True)
    resume.add_argument("--authorization", type=Path)
    resume.add_argument("--promotion-public-key", type=Path)
    resume.add_argument("--recovery-authorization", type=Path)
    resume.add_argument("--recovery-public-key", type=Path)
    resume.add_argument("--issue-qualification-authorities", action="store_true")
    cutover = commands.add_parser("cutover")
    cutover.add_argument("--run-root", type=Path, required=True)
    cutover.add_argument("--owner-evidence", type=Path, required=True)
    cutover.add_argument("--grant-id", required=True)
    cutover.add_argument("--authorization", type=Path)
    cutover.add_argument("--promotion-public-key", type=Path)
    cutover.add_argument("--recovery-authorization", type=Path)
    cutover.add_argument("--recovery-public-key", type=Path)
    cutover.add_argument("--issue-qualification-authorities", action="store_true")
    for command in (resume, cutover):
        command.add_argument("--interrupt-after", choices=("checkpointed", "database_staged", "cutover_started", "pointer_and_database_promoted"), help="Qualification-only fault injection after a durable live phase.")
    recover = commands.add_parser("recover")
    recover.add_argument("--run-root", type=Path, required=True)
    recover.add_argument("--journal", type=Path, required=True)
    recover.add_argument("--recovery-authorization", type=Path, required=True)
    recover.add_argument("--recovery-public-key", type=Path, required=True)
    qualify = commands.add_parser("qualify")
    qualify.add_argument("--baseline-sha", required=True)
    qualify.add_argument("--candidate-sha", required=True)
    qualify.add_argument("--run-root", type=Path)
    qualify.add_argument("--evidence-dir", type=Path)
    qualify.add_argument("--origin")
    qualify.add_argument("--ttl-minutes", type=int, default=DEFAULT_TTL_MINUTES)
    return parser


def _dispatch_existing(args, run):
    if args.command == "start":
        _print(_start(run))
        return EXIT_AWAITING_OPERATOR
    if args.command == "status":
        validated = _validate_run(run, allow_expired=True)
        runner = _runner()
        env = _base_env(validated)
        observation = runner._observe(env, str(validated["run_id"])) if validated.get("services", {}).get("started") else {"status": "not_started"}
        _print({**validated, "runtime_observation": observation})
        if validated.get("phase") in {"awaiting_owner", "owner_ready", "candidate_owner_ready", "recovery_required"}:
            return EXIT_AWAITING_OPERATOR
        if validated.get("status") == "BLOCKED":
            return EXIT_BLOCKED
        return EXIT_SUCCESS
    if args.command == "renew":
        renewed = renew(run, ttl_minutes=args.ttl_minutes)
        _print(renewed)
        return EXIT_AWAITING_OPERATOR
    if args.command == "await-owner":
        _print(await_owner(run, args.origin))
        return EXIT_AWAITING_OPERATOR
    if args.command == "trust-check":
        _print(trust_check(run))
        return EXIT_AWAITING_OPERATOR
    if args.command == "candidate-trust-check":
        _print(candidate_trust_check(run))
        return EXIT_AWAITING_OPERATOR
    if args.command == "candidate-start":
        _print(_candidate_review(run))
        return EXIT_AWAITING_OPERATOR
    if args.command == "policy-reconcile":
        _print(candidate_policy_reconcile(run))
        return EXIT_AWAITING_OPERATOR
    if args.command == "owner-evidence":
        _print(_owner_evidence_from_backend(run, output=args.output, grant_id=args.grant_id))
        return EXIT_SUCCESS
    if args.command in {"resume", "cutover"}:
        _print(_promotion(run, owner_evidence=args.owner_evidence, grant_id=args.grant_id, authorization=args.authorization, promotion_public_key=args.promotion_public_key, recovery_authorization=args.recovery_authorization, recovery_public_key=args.recovery_public_key, issue_qualification_authorities=args.issue_qualification_authorities, interrupt_after=args.interrupt_after))
        return EXIT_SUCCESS
    if args.command == "recover":
        result = _recover(run, journal=args.journal, recovery_authorization=args.recovery_authorization, recovery_public_key=args.recovery_public_key)
        _print(result)
        return EXIT_SUCCESS if result.get("recovery", {}).get("status") == "PASS" else EXIT_BLOCKED

    raise QualificationControllerError("command_invalid", "The qualification controller command is invalid.")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "prepare":
            extra = {"assurance_stream": sys.stdin.buffer} if args.assurance_contract_stdin else {}
            result = prepare(baseline_sha=args.baseline_sha, candidate_sha=args.candidate_sha, run_root=args.run_root, evidence_dir=args.evidence_dir, npm_bin=args.npm_bin, nats_bin=args.nats_bin, caddy_bin=args.caddy_bin, opa_bin=args.opa_bin, ttl_minutes=args.ttl_minutes, **extra)
            _print(result)
            return EXIT_SUCCESS
        if args.command == "qualify":
            prepared = prepare(baseline_sha=args.baseline_sha, candidate_sha=args.candidate_sha,
                               run_root=args.run_root, evidence_dir=args.evidence_dir, npm_bin=None,
                               nats_bin=None, caddy_bin=None, opa_bin=None, ttl_minutes=args.ttl_minutes)
            if prepared.get("p5_r03"):
                from dev_storage_controller_recovery import ControllerOwner
                with ControllerOwner(ROOT).invocation(prepared) as current:
                    started = _start(current)
                    ready = await_owner(started, args.origin) if args.origin else started
            else:
                started = _start(prepared)
                ready = await_owner(started, args.origin) if args.origin else started
            _print(ready)
            return EXIT_AWAITING_OPERATOR
        root = args.run_root.expanduser().resolve()
        run = _read_manifest(_manifest_path(root))
        if run.get("p5_r03"):
            from dev_storage_controller_recovery import ControllerOwner
            # A read-only status of a cleaned run is allowed without invoking
            # native observation or reopening a settled admission.
            if args.command == "status" and run.get("phase") == "cleaned":
                _print(run)
                return EXIT_SUCCESS if run.get("status") == "PASS" else EXIT_BLOCKED
            adapter = ControllerOwner(ROOT)
            if args.command == "status":
                snapshot = adapter.snapshot(run)
                _print({**snapshot, "runtime_observation": {"status": "not_observed"}})
                if snapshot.get("phase") in {"awaiting_owner", "owner_ready", "candidate_owner_ready", "recovery_required"}:
                    return EXIT_AWAITING_OPERATOR
                return EXIT_BLOCKED if snapshot.get("status") == "BLOCKED" else EXIT_SUCCESS
            with adapter.invocation(run, allow_pre_start_cleanup=args.command == "cleanup") as current:
                if args.command != "cleanup":
                    return _dispatch_existing(args, current)
                result = cleanup(current, remove_root=args.remove_root)
            # Settlement is outside the invocation lease. No native owner
            # operation is executed from the reconciliation path.
            if result.get("p5_r03_ready"):
                from dev_storage_admission import complete
                complete(ROOT, "qualification-controller", {"reservation_id": result["p5_reservation_id"]},
                         {"run_id": result["run_id"], "cleanup": result["cleanup"]}, scope=result["run_id"])
            _print(result)
            return EXIT_SUCCESS if result.get("status") == "PASS" else EXIT_BLOCKED
        if args.command == "cleanup":
            result = cleanup(run, remove_root=args.remove_root)
            _print(result)
            return EXIT_SUCCESS if result.get("status") == "PASS" else EXIT_BLOCKED
        return _dispatch_existing(args, run)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # R03 errors are bounded stable codes; never print paths or receipts.
        from dev_storage_receipts import reason
        print(json.dumps({"status": "BLOCKED", "reason_code": reason(exc), "sanitized": True}), file=sys.stderr)
        return EXIT_BLOCKED
    except QualificationControllerError as exc:
        print(json.dumps({"status": "BLOCKED", "reason_code": exc.reason_code, "message": exc.message, "sanitized": True}, ensure_ascii=True, sort_keys=True), file=sys.stderr)
        return EXIT_BLOCKED if exc.reason_code in {"assurance_contract_rejected", "owner_authorization_required", "candidate_https_origin_invalid", "candidate_https_unavailable", "owner_authentication_unconfirmed", "execution_authority_incomplete", "checkpoint_expired", "qualification_trust_verification_failed", "qualification_trust_bootstrap_failed", "qualification_trust_unavailable", "qualification_trust_material_missing", "runtime_not_started"} else EXIT_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
