#!/usr/bin/env python3
"""Stage Zero Owner-Authorized Trust Enrollment for QTC.

``prepare`` is an unprivileged, reviewable plan generator.  ``enroll`` has a
fixed no-argument interface and is valid only when this module has been
staged below the protected QTC root and invoked by the operating-system
administrator.  It never accepts a candidate-selected command, path,
environment or key.  The current Codex session does not invoke ``enroll``.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import platform
import pwd
import secrets
import shutil
import stat
import subprocess
import sys
from typing import Any

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
import qualification_trust_capsule as qtc
from qualification_cli import render_snapshot, with_guidance


VERSION = "pocketlab-lite.qtc-enrollment/v1"
PLAN_VERSION = "pocketlab-lite.qtc-enrollment-plan/v1"
PLAN_KEYS = {
    "schema_version", "plan_id", "prepared_at", "source_identity", "bundle",
    "scope", "paths", "service_definitions", "required_operations",
    "denied_capabilities", "persistent_state", "rollback", "owner_authorization",
    "external_prerequisites", "production_access", "qualification_execution",
    "sanitized",
}
ENROLLMENT_ROOT = Path(".pocketlab-dev/qtc-enrollment")
PROTECTED_BOOTSTRAP_ROOT = qtc.TRUST_ROOT / "bootstrap"
PROTECTED_STAGED_SOURCE = PROTECTED_BOOTSTRAP_ROOT / "source"
PROTECTED_PLAN = Path("/etc/pocketlab-lite/qtc-enrollment-plan.json")
ENROLLMENT_STATE = qtc.STATE_ROOT / "enrollment-state.json"
ROOT_KEY_PATH = qtc.STATE_ROOT / "keys" / "administrator-root.key"
NEW_SERVICE_ROLES = (
    "producer_reviewer", "containment_observer", "delegated_authority",
)
OWNER_AUTHORIZATION_STATUSES = {"OWNER_AUTHORIZATION_REQUIRED", "OWNER_APPROVED"}


class EnrollmentError(ValueError):
    pass


def _utc(value: datetime | None = None) -> str:
    return (value or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")


def _safe_workspace(root: Path) -> Path:
    root = root.expanduser().resolve(strict=True)
    expected = (root / ENROLLMENT_ROOT).resolve()
    if not expected.is_relative_to(root) or not root.joinpath(".git").exists():
        raise EnrollmentError("QTC_ENROLLMENT_WORKSPACE_INVALID")
    return expected


def _write_json(path: Path, value: dict, *, owner: int, mode: int) -> None:
    parent = path.parent
    if not parent.is_dir() or parent.is_symlink():
        raise EnrollmentError("QTC_ENROLLMENT_DESTINATION_INVALID")
    fd, temporary = __import__("tempfile").mkstemp(prefix=".qtc-enrollment-", dir=str(parent))
    temporary_path = Path(temporary)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(p.canonical(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        if owner != os.geteuid():
            os.chown(path, owner, -1)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def _file_digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise EnrollmentError("QTC_ENROLLMENT_SOURCE_FILE_INVALID")
    digest = __import__("hashlib").sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(128 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _dependency_identity(name: str) -> dict:
    code = (
        "import hashlib, importlib.metadata, json, sys; "
        "name = sys.argv[1]; distribution = importlib.metadata.distribution(name); "
        "record = distribution.read_text('RECORD') or ''; "
        "digest = hashlib.sha256(json.dumps(record, sort_keys=True, separators=(',', ':'), "
        "ensure_ascii=True, allow_nan=False).encode()).hexdigest(); "
        "print(json.dumps({'name': name, 'version': distribution.version, 'digest': digest}, "
        "sort_keys=True))"
    )
    try:
        result = subprocess.run(
            [str(qtc.INTERPRETER_PATH), "-c", code, name], check=True, timeout=10,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONNOUSERSITE": "1"},
        )
        value = json.loads(result.stdout)
        if not isinstance(value, dict) or set(value) != {"name", "version", "digest"}:
            raise ValueError("dependency identity shape")
        return value
    except (OSError, subprocess.SubprocessError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise EnrollmentError("QTC_ENROLLMENT_DEPENDENCY_UNAVAILABLE:" + name) from exc


def _bundle(root: Path) -> dict:
    files = {}
    for relative in qtc.REQUIRED_BUNDLE_FILES:
        path = root / relative
        if not path.is_relative_to(root) or path.is_symlink() or not path.is_file():
            raise EnrollmentError("QTC_ENROLLMENT_BUNDLE_FILE_MISSING:" + relative)
        files[relative] = _file_digest(path)
    resolved, interpreter_digest = qtc._trusted_interpreter()
    return {
        "source_identity": qtc.source_identity(root),
        "file_digests": files,
        "dependencies": [_dependency_identity(name) for name in ("cryptography", "jsonschema")],
        "interpreter": {"path": str(qtc.INTERPRETER_PATH),
                        "resolved_path": str(resolved), "sha256": interpreter_digest},
        "architecture": qtc._architecture(),
        "entrypoints": {name: qtc.SERVICE_UNITS[name] for name in qtc.SERVICE_NAMES},
    }


def _service_definitions() -> list[dict]:
    return [{"name": name, "unit": qtc.SERVICE_UNITS[name],
             "account": qtc.SERVICE_ACCOUNTS[name],
             "effect": "persistent-purpose-limited-service"}
            for name in qtc.SERVICE_NAMES]


def _plan_body(root: Path) -> dict:
    source = qtc.source_identity(root)
    if source["repository"] not in {qtc.REPOSITORY, "https://github.com/" + qtc.REPOSITORY}:
        raise EnrollmentError("QTC_ENROLLMENT_REPOSITORY_INVALID")
    if source["branch"] != qtc.BRANCH:
        raise EnrollmentError("QTC_ENROLLMENT_BRANCH_INVALID")
    if source["dirty"] is not False:
        raise EnrollmentError("QTC_ENROLLMENT_SOURCE_DIRTY")
    bundle = _bundle(root)
    qli_status = "not_observed"
    try:
        qli_policy, qli_digest = load()
        require_complete_qli_policy(qli_policy)
        qli_status = "protected_policy_observed:" + qli_digest
    except (OSError, ValueError, TypeError, KeyError):
        qli_status = "external_staging_required"
    now = datetime.now(timezone.utc)
    body = {
        "schema_version": PLAN_VERSION,
        "prepared_at": _utc(now),
        "source_identity": source,
        "bundle": bundle,
        "scope": {"repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
                   "environment": "development-only", "purpose": "qtc-stage-zero-enrollment"},
        "paths": {"trusted_root": str(qtc.TRUST_ROOT), "state_root": str(qtc.STATE_ROOT),
                  "run_root": str(qtc.RUN_ROOT), "policy": str(qtc.POLICY_PATH),
                  "protected_plan": str(PROTECTED_PLAN),
                  "staged_source": str(PROTECTED_STAGED_SOURCE)},
        "service_definitions": _service_definitions(),
        "required_operations": [
            "verify protected staged source against this exact bundle manifest",
            "verify existing QL-I policy and administrator root pin",
            "reuse or establish fixed service identities under the approved policy",
            "establish the purpose-limited delegated candidate authority",
            "publish the signed QTC policy and approved bundle record atomically",
            "reconcile fixed service units and read back readiness",
        ],
        "denied_capabilities": [
            "arbitrary privileged command", "production access", "Server Phone access",
            "candidate-controlled policy mutation", "root-key export", "native qualification execution",
        ],
        "persistent_state": [
            "administrator root pin", "delegated authority key and revision", "service identities",
            "signer and C3 ledgers", "protected policy", "one approved rollback bundle",
        ],
        "rollback": {"software": "restore one approved previous version only",
                      "ledgers": "preserve and never rewind", "unknown_state": "block and preserve"},
        "owner_authorization": {"required": True, "mode": "one-consolidated-owner-authorization",
                                "status": "OWNER_AUTHORIZATION_REQUIRED",
                                "credential_handling": "Codex must not receive or relay credentials"},
        "external_prerequisites": {"qli_policy": qli_status,
                                    "independent_review": "required",
                                    "protected_staging": "required",
                                    "administrator_root_key": "must be protected and independently pinned"},
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }
    body["plan_id"] = _plan_identity(body)
    return body


def _plan_identity(value: dict) -> str:
    """Hash the reviewed plan while leaving the Owner decision mutable."""
    body = {key: item for key, item in value.items() if key != "plan_id"}
    authorization = dict(body.get("owner_authorization") or {})
    authorization["status"] = "OWNER_AUTHORIZATION_REQUIRED"
    body["owner_authorization"] = authorization
    return p.digest(body)


def prepare(root: Path) -> dict:
    output_root = _safe_workspace(root)
    output_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    plan = _plan_body(root)
    target = output_root / plan["plan_id"][:16]
    if target.exists() or target.is_symlink():
        raise EnrollmentError("QTC_ENROLLMENT_PLAN_DESTINATION_EXISTS")
    target.mkdir(mode=0o700)
    _write_json(target / "plan.json", plan, owner=os.geteuid(), mode=0o600)
    manifest = {"schema_version": VERSION, "plan_id": plan["plan_id"],
                "plan_path": str(target / "plan.json"), "private_material": False,
                "production_access": False, "qualification_execution": "not_started",
                "sanitized": True}
    _write_json(target / "manifest.json", manifest, owner=os.geteuid(), mode=0o600)
    return with_guidance({"status": "ENROLLMENT_PREPARED", "plan_id": plan["plan_id"],
                          "plan_path": str(target / "plan.json"), "source": plan["source_identity"],
                          "owner_authorization": plan["owner_authorization"],
                          "production_access": False, "qualification_execution": "not_started",
                          "reason_codes": ["OWNER_AUTHORIZATION_REQUIRED"], "sanitized": True})


def _protected_entrypoint() -> None:
    if os.geteuid() != 0:
        raise EnrollmentError("QTC_OWNER_ADMINISTRATOR_REQUIRED")
    raw = Path(__file__)
    current = raw.resolve()
    if (raw.is_symlink() or not current.is_relative_to(PROTECTED_BOOTSTRAP_ROOT)
            or current.is_relative_to(Path.home())):
        raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_REQUIRED")
    if os.environ.get("PYTHONPATH") or os.environ.get("PYTHONUSERBASE") \
            or os.environ.get("PYTHONNOUSERSITE") != "1":
        raise EnrollmentError("QTC_TRUSTED_ENVIRONMENT_REQUIRED")
    info = current.stat()
    if info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022:
        raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
    parent = current.parent
    while True:
        if parent.is_symlink():
            raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
        parent_info = parent.stat()
        if parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022:
            raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
        if parent == PROTECTED_BOOTSTRAP_ROOT:
            break
        if not parent.is_relative_to(PROTECTED_BOOTSTRAP_ROOT) or parent == parent.parent:
            raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
        parent = parent.parent


def _protected_plan() -> dict:
    parent = PROTECTED_PLAN.parent
    if (parent.is_symlink() or not parent.is_dir() or parent.stat().st_uid != 0
            or stat.S_IMODE(parent.stat().st_mode) & 0o022
            or PROTECTED_PLAN.is_symlink() or not PROTECTED_PLAN.is_file()):
        raise EnrollmentError("QTC_ENROLLMENT_PLAN_REQUIRED")
    info = PROTECTED_PLAN.stat()
    if info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077:
        raise EnrollmentError("QTC_ENROLLMENT_PLAN_CUSTODY_INVALID")
    value = p.decode(PROTECTED_PLAN.read_bytes())
    if not isinstance(value, dict) or set(value) != PLAN_KEYS or value["schema_version"] != PLAN_VERSION:
        raise EnrollmentError("QTC_ENROLLMENT_PLAN_INVALID")
    if (value["plan_id"] != _plan_identity(value)
            or value["owner_authorization"]["status"] not in OWNER_AUTHORIZATION_STATUSES
            or value["production_access"] is not False
            or value["qualification_execution"] != "not_started"):
        raise EnrollmentError("QTC_ENROLLMENT_OWNER_APPROVAL_INVALID")
    return value


def _enrollment_state() -> dict | None:
    if not ENROLLMENT_STATE.exists():
        return None
    if ENROLLMENT_STATE.is_symlink() or not ENROLLMENT_STATE.is_file():
        raise EnrollmentError("QTC_ENROLLMENT_STATE_INVALID")
    info = ENROLLMENT_STATE.stat()
    if info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600:
        raise EnrollmentError("QTC_ENROLLMENT_STATE_CUSTODY_INVALID")
    value = p.decode(ENROLLMENT_STATE.read_bytes())
    if not isinstance(value, dict) or value.get("schema_version") != VERSION:
        raise EnrollmentError("QTC_ENROLLMENT_STATE_INVALID")
    return value


def _protected_staging() -> None:
    for path in (PROTECTED_BOOTSTRAP_ROOT, PROTECTED_STAGED_SOURCE):
        if path.is_symlink() or not path.is_dir():
            raise EnrollmentError("QTC_TRUSTED_STAGING_REQUIRED")
        info = path.stat()
        if info.st_uid != 0 or stat.S_IMODE(info.st_mode) & 0o022:
            raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
    for relative in qtc.REQUIRED_BUNDLE_FILES:
        path = PROTECTED_STAGED_SOURCE / relative
        if (not path.is_relative_to(PROTECTED_STAGED_SOURCE) or path.is_symlink()
                or not path.is_file()):
            raise EnrollmentError("QTC_TRUSTED_STAGING_FILE_INVALID")
        info = path.stat()
        if (info.st_uid != 0 or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) & 0o022):
            raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
        parent = path.parent
        while True:
            if parent.is_symlink() or not parent.is_dir():
                raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
            parent_info = parent.stat()
            if parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022:
                raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
            if parent == PROTECTED_STAGED_SOURCE:
                break
            if not parent.is_relative_to(PROTECTED_STAGED_SOURCE) or parent == parent.parent:
                raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
            parent = parent.parent


def _private_key(path: Path, owner: int):
    if path.parent != qtc.STATE_ROOT / "keys" or path.parent.is_symlink() or not path.parent.is_dir():
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_CUSTODY_INVALID")
    parent_info = path.parent.stat()
    if parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022:
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_CUSTODY_INVALID")
    if path.is_symlink() or not path.is_file():
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_REQUIRED")
    info = path.stat()
    if info.st_uid != owner or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600:
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_CUSTODY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        raw = path.read_bytes()
        if len(raw) != 32:
            raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_INVALID")
        return Ed25519PrivateKey.from_private_bytes(raw)
    except EnrollmentError:
        raise
    except (ImportError, OSError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_INVALID") from exc


def _public_hex(key) -> str:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _ensure_account(name: str) -> int:
    try:
        account = pwd.getpwnam(name)
    except KeyError:
        try:
            subprocess.run(["/usr/sbin/useradd", "--system", "--home-dir", "/nonexistent",
                            "--shell", "/usr/sbin/nologin", "--no-create-home", name],
                           check=True, timeout=20, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
        except (OSError, subprocess.SubprocessError) as exc:
            raise EnrollmentError("QTC_SERVICE_IDENTITY_ESTABLISHMENT_FAILED") from exc
        account = pwd.getpwnam(name)
    if account.pw_shell not in {"/usr/sbin/nologin", "/bin/false"}:
        raise EnrollmentError("QTC_SERVICE_IDENTITY_INVALID")
    return account.pw_uid


def _new_service_key(path: Path, owner: int):
    if path.parent != qtc.STATE_ROOT / "keys":
        raise EnrollmentError("QTC_SERVICE_KEY_CUSTODY_INVALID")
    path.parent.mkdir(mode=0o711, parents=True, exist_ok=True)
    parent_info = path.parent.stat()
    if parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022:
        raise EnrollmentError("QTC_SERVICE_KEY_CUSTODY_INVALID")
    if path.exists() or path.is_symlink():
        return _private_key(path, owner)
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        key = Ed25519PrivateKey.generate()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
            stream.write(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
            stream.flush()
            os.fsync(stream.fileno())
        os.chown(path, owner, -1)
        return key
    except (ImportError, OSError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_SERVICE_KEY_ESTABLISHMENT_FAILED") from exc


def _signed(value: dict, key) -> dict:
    value = dict(value)
    value["signature"] = base64.urlsafe_b64encode(
        key.sign(p.canonical(qtc._signed_body(value)))).decode("ascii").rstrip("=")
    return value


def _initial_policy(qli: dict, qli_digest: str, plan: dict, root_key, role_keys: dict,
                    role_uids: dict) -> dict:
    authority = qli["authority"]
    c3 = qli["c3"]
    credentials = qli["credentials"]
    now = datetime.now(timezone.utc)
    expires = min(now + timedelta(days=30), datetime.fromisoformat(
        plan["prepared_at"].replace("Z", "+00:00")) + timedelta(days=30))
    root_public = _public_hex(root_key)
    delegated_public = _public_hex(role_keys["delegated_authority"])
    delegated_key_id = "qtc-delegated-" + plan["plan_id"][:16]
    delegated_scope = qtc.delegation_scope({"repository": qtc.REPOSITORY,
                                            "branch": qtc.BRANCH,
                                            "environment": "development-only"})
    delegated_socket = str(qtc.DELEGATED_AUTHORITY_SOCKET)
    services = {
        "signer": {"uid": authority["signer_service_uid"], "socket": authority["signer_socket"], "unit": qtc.SERVICE_UNITS["signer"], "enabled": True, "public_key": authority["evidence_public_key"]},
        "runtime_observer": {"uid": authority["runtime_observer_service_uid"], "socket": authority["runtime_observer_socket"], "unit": qtc.SERVICE_UNITS["runtime_observer"], "enabled": True, "public_key": authority["runtime_observer_public_key"]},
        "producer_reviewer": {"uid": role_uids["producer_reviewer"], "socket": str(qtc.RUN_ROOT / "producer-reviewer" / "reviewer.sock"), "unit": qtc.SERVICE_UNITS["producer_reviewer"], "enabled": True, "public_key": _public_hex(role_keys["producer_reviewer"])},
        "c3": {"uid": c3["service_uid"], "socket": c3["socket"], "unit": qtc.SERVICE_UNITS["c3"], "enabled": True, "public_key": c3["public_key"]},
        "credential_custodian": {"uid": credentials["service_uid"], "socket": credentials["socket"], "unit": qtc.SERVICE_UNITS["credential_custodian"], "enabled": True, "public_key": credentials["reviewer_public_key"]},
        "containment_observer": {"uid": role_uids["containment_observer"], "socket": str(qtc.RUN_ROOT / "containment-observer" / "observer.sock"), "unit": qtc.SERVICE_UNITS["containment_observer"], "enabled": True, "public_key": _public_hex(role_keys["containment_observer"])},
        "delegated_authority": {"uid": role_uids["delegated_authority"], "socket": delegated_socket, "unit": qtc.SERVICE_UNITS["delegated_authority"], "enabled": True, "public_key": delegated_public},
        "administrator": {"uid": 0, "socket": str(qtc.DEFAULT_ADMIN_SOCKET), "unit": qtc.SERVICE_UNITS["administrator"], "enabled": True, "public_key": root_public},
    }
    egress = qli.get("egress") or {}
    import qualification_containment_enforcement as enforcement_module
    namespace_path = qtc.CONTAINMENT_NETNS_PATH
    namespace = enforcement_module.namespace_identity(namespace_path)
    if namespace != egress.get("network_namespace"):
        raise EnrollmentError("QTC_CONTAINMENT_NAMESPACE_MISMATCH")
    enforcement = enforcement_module.readback(allowed_hosts=egress["allowed_hosts"],
                                              namespace_path=namespace_path)
    body = {
        "schema_version": qtc.POLICY_VERSION, "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
        "environment": "development-only", "qli_policy_digest": qli_digest,
        "policy_revision": "qtc-enrolled-" + plan["plan_id"][:16],
        "authority_epoch": "qtc-root-" + plan["plan_id"][:16],
        "delegation_revision": "qtc-delegation-" + plan["plan_id"][:16],
        "expires_at": _utc(expires), "revoked": False,
        "administrator": {"uid": 0, "public_key": root_public, "key_id": "qtc-administrator-root"},
        "root_of_trust": {"key_id": "qtc-administrator-root", "public_key": root_public,
                           "custody": "owner-controlled", "private_key_access": "administrator-only",
                           "offline_after_enrollment": True},
        "delegated_authority": {"key_id": delegated_key_id, "public_key": delegated_public,
                                 "purpose": "candidate-eligibility", "scope_digest": delegated_scope,
                                 "issued_by": "qtc-administrator-root", "expires_at": _utc(expires),
                                 "revoked": False, "service_uid": role_uids["delegated_authority"],
                                 "socket": delegated_socket, "unit": qtc.SERVICE_UNITS["delegated_authority"]},
        "executor_uid": qli["executor_uid"],
        "paths": {"trusted_root": str(qtc.TRUST_ROOT), "state_root": str(qtc.STATE_ROOT),
                  "run_root": str(qtc.RUN_ROOT), "admin_socket": str(qtc.DEFAULT_ADMIN_SOCKET),
                  "bundle_record": str(qtc.APPROVAL_RECORD_PATH), "candidate_record": str(qtc.CANDIDATE_RECORD_PATH),
                  "containment_record": egress["attestation_path"],
                  "credential_state": str(qtc.STATE_ROOT / "credentials" / "state.json"),
                  "delegated_state": str(qtc.STATE_ROOT / "delegated"),
                  "approved_bundle_root": str(qtc.APPROVED_BUNDLE_ROOT)},
        "services": services,
        "allowed_actions": ["ensure_directories", "ensure_service_identities", "install_approved_bundle",
                            "publish_service_units", "enable_approved_services", "start_approved_services",
                            "refresh_containment_observation"],
        "candidate_eligibility": {"approval_record": str(qtc.CANDIDATE_RECORD_PATH),
                                   "baseline_commit": qli["source_head"], "require_clean": True,
                                   "environment": "development-only", "production_access": False,
                                   "qualification_execution": "not_started"},
        "containment": {"launcher": egress["launcher"], "launcher_sha256": egress["launcher_sha256"],
                         "enforcement_config_sha256": enforcement["ruleset_digest"],
                         "attestation_path": egress["attestation_path"],
                         "observer_public_key": _public_hex(role_keys["containment_observer"]),
                         "observer_key_id": "qtc-containment-observer-" + plan["plan_id"][:16],
                         "cgroup_parent": qli["cgroup_parent"], "allowed_hosts": egress["allowed_hosts"],
                         "network_namespace": namespace,
                         "network_namespace_path": str(namespace_path),
                         "cgroup_identity": egress["cgroup_identity"],
                         "max_response_bytes": egress["max_response_bytes"],
                         "freshness_seconds": min(int(egress.get("total_seconds", 60)), 900),
                         "resource_scope_digest": p.digest(qli.get("resource_scope", {}))},
        "resource_scope": {"qli_policy_digest": qli_digest, "resource_scope_digest": p.digest(qli.get("resource_scope", {})), "environment": "development-only"},
        "production_access": False, "qualification_execution": "not_started", "signature": "", "sanitized": True,
    }
    return _signed(body, root_key)


def _start_administrator_service() -> None:
    try:
        subprocess.run(["systemctl", "start", qtc.SERVICE_UNITS["administrator"]],
                       check=True, timeout=20, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,
                       env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnrollmentError("QTC_ADMINISTRATOR_SERVICE_START_FAILED") from exc


def enroll() -> dict:
    _protected_entrypoint()
    plan = _protected_plan()
    _protected_staging()
    existing = _enrollment_state()
    resume = False
    if existing is not None:
        if existing.get("plan_id") != plan["plan_id"]:
            raise EnrollmentError("QTC_ENROLLMENT_PLAN_CHANGED")
        if existing.get("status") == "ENROLLED":
            return with_guidance({"status": "ENROLLED", "plan_id": plan["plan_id"],
                                  "policy_revision": existing.get("policy_revision"),
                                  "effects": ["enrollment_reused"],
                                  "production_access": False,
                                  "qualification_execution": "not_started",
                                  "reason_codes": ["QTC_ENROLLMENT_ALREADY_COMPLETE"],
                                  "sanitized": True})
        if existing.get("status") not in {"ENROLLMENT_IN_PROGRESS", "ENROLLMENT_RECONCILIATION_REQUIRED"}:
            raise EnrollmentError("QTC_ACTIVE_TRANSACTION")
        resume = True
    qli_policy, qli_digest = load()
    require_complete_qli_policy(qli_policy)
    root_key = _private_key(ROOT_KEY_PATH, 0)
    root_public = _public_hex(root_key)
    if root_public != (qli_policy.get("c3") or {}).get("administrator_public_key"):
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_PIN_MISMATCH")
    source = plan["source_identity"]
    staged = qtc.source_identity(PROTECTED_STAGED_SOURCE)
    if {key: staged.get(key) for key in ("repository", "commit", "tree")} != {
            key: source.get(key) for key in ("repository", "commit", "tree")}:
        raise EnrollmentError("QTC_TRUSTED_STAGING_SOURCE_MISMATCH")
    qtc.STATE_ROOT.mkdir(mode=0o751, parents=True, exist_ok=True)
    qtc._directory(qtc.STATE_ROOT, owner=0, code="QTC_STATE_CUSTODY_INVALID")
    state = existing or {
        "schema_version": VERSION, "status": "ENROLLMENT_IN_PROGRESS", "plan_id": plan["plan_id"],
        "policy_revision": "pending-" + plan["plan_id"][:16], "effects": [],
        "production_access": False, "qualification_execution": "not_started", "sanitized": True,
    }
    if resume:
        state.update(status="ENROLLMENT_IN_PROGRESS", reason_codes=["QTC_ENROLLMENT_RESUMED"])
    _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o600)
    keys = qtc.STATE_ROOT / "keys"
    keys.mkdir(mode=0o711, exist_ok=True)
    qtc._directory(keys, owner=0, code="QTC_KEY_DIRECTORY_CUSTODY_INVALID")
    role_uids = {name: _ensure_account(qtc.SERVICE_ACCOUNTS[name]) for name in NEW_SERVICE_ROLES}
    role_keys = {name: _new_service_key(keys / (name.replace("_", "-") + ".key"), role_uids[name])
                 for name in NEW_SERVICE_ROLES}
    policy = _initial_policy(qli_policy, qli_digest, plan, root_key, role_keys, role_uids)
    qtc._validate_policy(policy, qli_policy, qli_digest)
    state.update(status="ENROLLMENT_IN_PROGRESS", policy_revision=policy["policy_revision"],
                 effects=sorted(set([*(state.get("effects") or []), "service_identities_reconciled"])),
                 reason_codes=[])
    _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o600)
    bundle_version = "qtc-" + source["commit"][:16]
    approved = qtc.APPROVED_BUNDLE_ROOT / bundle_version
    approved.mkdir(mode=0o751, parents=True, exist_ok=True)
    for relative, digest in plan["bundle"]["file_digests"].items():
        origin = PROTECTED_STAGED_SOURCE / relative
        destination = approved / relative
        if destination.exists() or destination.is_symlink():
            if destination.is_symlink() or _file_digest(destination) != digest:
                raise EnrollmentError("QTC_APPROVED_BUNDLE_CHANGED")
            continue
        destination.parent.mkdir(mode=0o751, parents=True, exist_ok=True)
        shutil.copyfile(origin, destination)
        os.chmod(destination, 0o755 if destination.suffix == ".py" else 0o644)
        os.chown(destination, 0, -1)
        if _file_digest(destination) != digest:
            raise EnrollmentError("QTC_APPROVED_BUNDLE_DIGEST_MISMATCH")
    record = {"schema_version": qtc.BUNDLE_VERSION, "bundle_version": bundle_version,
              "source_identity": {key: source[key] for key in ("repository", "commit", "tree")},
              "file_digests": plan["bundle"]["file_digests"], "dependencies": plan["bundle"]["dependencies"],
              "interpreter": plan["bundle"]["interpreter"], "architecture": plan["bundle"]["architecture"],
              "entrypoints": plan["bundle"]["entrypoints"], "policy_revision": policy["policy_revision"],
              "authority_epoch": policy["authority_epoch"], "approved_at": _utc(),
              "expires_at": policy["expires_at"], "revoked": False,
              "approver_key_id": policy["administrator"]["key_id"], "approver_public_key": root_public,
              "independent_approval": True, "production_access": False, "signature": ""}
    record = _signed(record, root_key)
    _write_json(qtc.POLICY_PATH, policy, owner=0, mode=0o600)
    _write_json(qtc.APPROVAL_RECORD_PATH, record, owner=0, mode=0o600)
    try:
        result = qtc.reconcile(qli_policy, qli_digest, apply=True)
        _start_administrator_service()
    except Exception as exc:
        state.update(status="ENROLLMENT_RECONCILIATION_REQUIRED", effects=state["effects"], reason_codes=[str(exc) or "QTC_RECONCILIATION_REQUIRED"])
        _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o600)
        raise
    state.update(status="ENROLLED", effects=sorted(set([*state["effects"], *(result.get("effects") or [])])),
                 trusted_bundle=result.get("trusted_bundle", {}))
    _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o600)
    return with_guidance({"status": "ENROLLED", "plan_id": plan["plan_id"],
                          "policy_revision": policy["policy_revision"], "effects": state["effects"],
                          "production_access": False, "qualification_execution": "not_started",
                          "reason_codes": ["QUALIFICATION_NOT_STARTED"], "sanitized": True})


def status() -> dict:
    if not ENROLLMENT_STATE.exists():
        return with_guidance({"status": "INITIAL_TRUST_REQUIRED",
                              "reason_codes": ["QTC_INITIAL_TRUST_REQUIRED"],
                              "production_access": False, "qualification_execution": "not_started",
                              "sanitized": True})
    try:
        value = _enrollment_state()
        if value is None:
            raise EnrollmentError("QTC_INITIAL_TRUST_REQUIRED")
        return with_guidance(value)
    except (OSError, ValueError, TypeError) as exc:
        return with_guidance({"status": "ENROLLMENT_BLOCKED", "reason_codes": [str(exc)],
                              "production_access": False, "qualification_execution": "not_started",
                              "sanitized": True})


def render(value: dict) -> None:
    render_snapshot(value, title="Owner-Authorized Trust Enrollment",
                    subtitle="Qualification Trust Capsule | Stage Zero", rows=(
        ("Status", value.get("status", "ENROLLMENT_BLOCKED")),
        ("Plan", value.get("plan_id", "not prepared")),
        ("Policy revision", value.get("policy_revision", "not established")),
        ("Effects", ", ".join(value.get("effects") or []) or "none"),
        ("Reason codes", ", ".join(value.get("reason_codes") or []) or "none"),
    ))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "enroll", "status"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        root = Path(__file__).resolve().parents[3]
        if args.command == "prepare":
            result = prepare(root)
        elif args.command == "status":
            result = status()
        else:
            result = enroll()
    except (EnrollmentError, qtc.QTCError, OSError, ValueError, TypeError, KeyError) as exc:
        result = with_guidance({"status": "ENROLLMENT_BLOCKED",
                                "reason_codes": [str(exc) or "QTC_ENROLLMENT_BLOCKED"],
                                "production_access": False,
                                "qualification_execution": "not_started", "sanitized": True})
    if args.json:
        print(p.canonical(result).decode())
    else:
        render(result)
    return 0 if result.get("status") in {"ENROLLED", "INFRASTRUCTURE_READY"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
