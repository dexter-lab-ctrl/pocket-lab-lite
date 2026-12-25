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
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import platform
import pwd
import secrets
import shlex
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
import qualification_trust_capsule as qtc
from qualification_cli import render_snapshot, with_guidance


VERSION = "pocketlab-lite.qtc-enrollment/v1"
PLAN_VERSION = "pocketlab-lite.qtc-enrollment-plan/v1"
PLAN_DIGEST_VERSION = "pocketlab-lite.qtc-enrollment-plan-digest/v1"
REVIEW_PACKAGE_DIGEST_VERSION = "pocketlab-lite.qtc-review-package-digest/v1"
PLAN_KEYS = {
    "schema_version", "plan_id", "prepared_at", "source_identity", "bundle",
    "scope", "paths", "service_definitions", "required_operations",
    "denied_capabilities", "persistent_state", "rollback", "owner_authorization",
    "external_prerequisites", "production_access", "qualification_execution",
    "first_enrollment", "sanitized",
}
ENROLLMENT_ROOT = Path(".pocketlab-dev/qtc-enrollment")
PROTECTED_BOOTSTRAP_ROOT = qtc.TRUST_ROOT / "bootstrap"
PROTECTED_STAGED_SOURCE = PROTECTED_BOOTSTRAP_ROOT / "source"
PROTECTED_PLAN = Path("/etc/pocketlab-lite/qtc-enrollment-plan.json")
PROTECTED_STAGING_MANIFEST = PROTECTED_BOOTSTRAP_ROOT / "staging-manifest.json"
QLI_POLICY_PATH = Path("/etc/pocketlab-lite/r01-live-qualification.json")
ENROLLMENT_STATE = qtc.STATE_ROOT / "enrollment-state.json"
PUBLISHER_INPUT_ROOT = PROTECTED_BOOTSTRAP_ROOT / "publisher-input"
PUBLISHER_INPUT_PACKAGE = PUBLISHER_INPUT_ROOT / "owner-review-package"
PUBLISHER_INPUT_MANIFEST = PUBLISHER_INPUT_ROOT / "authorized-staging-manifest.json"
PUBLISHER_INPUT_PUBLIC_KEY = PUBLISHER_INPUT_ROOT / "owner-approval.pub"
PUBLISHER_ROOT = PROTECTED_BOOTSTRAP_ROOT / "publisher"
PUBLISHER_SOURCE_ROOT = PUBLISHER_ROOT / "source"
PUBLISHER_ENTRYPOINT = PUBLISHER_SOURCE_ROOT / "scripts/dev/lite/qualification_host_enrollment.py"
PUBLISHER_TRANSACTION_ROOT = PUBLISHER_ROOT / "transactions"
PUBLICATION_STATE = Path("/etc/pocketlab-lite/qtc-publication-state.json")
PUBLICATION_STATE_VERSION = "pocketlab-lite.qtc-publication/v1"
PUBLISHER_OWNER = 0
ROOT_KEY_PATH = qtc.STATE_ROOT / "keys" / "administrator-root.key"
ENROLLMENT_LOCK = PROTECTED_BOOTSTRAP_ROOT / ".qtc-enrollment.lock"
QUALIFICATION_CHECKOUT = qtc.STATE_ROOT / "pocketlab-p4-qualification-workspace"
QUALIFICATION_EVIDENCE = qtc.STATE_ROOT / "evidence"
QUALIFICATION_RUNTIME = qtc.STATE_ROOT / "runtime"
ENROLLMENT_ENTRYPOINT = Path("/opt/pocketlab-qualification/bootstrap/qli-enroll")
OWNER_APPROVAL_PUBLIC_KEY_PATH = Path("/etc/pocketlab-lite/qtc-owner-approval.pub")
OWNER_APPROVAL_KEY_ID = "qtc-enrollment-owner-v1"
OWNER_APPROVAL_MAX_LIFETIME_SECONDS = 24 * 60 * 60
UPGRADE_APPROVAL_SCHEMA = "pocketlab-lite.qtc-owner-upgrade/v1"
UPGRADE_CONTRACT_SCHEMA = "pocketlab-lite.qtc-upgrade-contract/v1"
UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE = "forward-recovery-after-reconciliation-required"
UPGRADE_RECOVERY_ADMIN_READ_MODE = "forward-recovery-after-administrative-readback-failure"
UPGRADE_RECOVERY_SERVICE_START_MODE = "forward-recovery-after-service-start-failure"
UPGRADE_RECOVERY_OPERATIONAL_MODE = "forward-recovery-after-operational-reconciliation"
UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE = "forward-recovery-after-source-contract-failure"
UPGRADE_RECOVERY_UNIT_TRANSITION_MODE = "forward-recovery-after-legacy-unit-transition"
UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE = "forward-recovery-after-checkout-source-conflict"
UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE = "forward-recovery-after-containment-invocation-failure"
UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE = "forward-recovery-after-containment-binding-failure"
LEGACY_SOURCE_CONTRACT_FAILURE_CODE = "'delegated_authority'"
SOURCE_CONTRACT_FAILURE_CODE = "QTC_SERVICE_PROTOCOL_POLICY_BINDING_INVALID"
UNIT_TRANSITION_FAILURE_CODE = "QTC_SERVICE_UNIT_TRANSITION_INVALID"
CONTAINMENT_INVOCATION_FAILURE_CODE = "QTC_CONTAINMENT_SUBPROCESS_INVOCATION_INVALID"
CONTAINMENT_BINDING_FAILURE_CODE = "QTC_EXISTING_CONTAINMENT_BINDING_INVALID"
LEGACY_CONTAINMENT_INVOCATION_FAILURE = "stdin and input arguments may not both be used."
FRESH_ENROLLMENT_PURPOSE = "qtc-stage-zero-enrollment"
EXISTING_HOST_UPGRADE_PURPOSE = "qtc-existing-host-upgrade"
UPGRADE_BOOTSTRAP_ROOT = PROTECTED_BOOTSTRAP_ROOT / "publisher-upgrade"
UPGRADE_INPUT_ROOT = UPGRADE_BOOTSTRAP_ROOT / "input"
UPGRADE_INPUT_PACKAGE = UPGRADE_INPUT_ROOT / "owner-review-package"
UPGRADE_INPUT_MANIFEST = UPGRADE_INPUT_ROOT / "authorized-upgrade-manifest.json"
UPGRADE_INPUT_PUBLIC_KEY = UPGRADE_INPUT_ROOT / "owner-approval.pub"
UPGRADE_PUBLISHER_ROOT = UPGRADE_BOOTSTRAP_ROOT / "publisher"
UPGRADE_PUBLISHER_SOURCE_ROOT = UPGRADE_PUBLISHER_ROOT / "source"
UPGRADE_PUBLISHER_ENTRYPOINT = UPGRADE_PUBLISHER_SOURCE_ROOT / "scripts/dev/lite/qualification_host_enrollment.py"
UPGRADE_TRANSACTION_ROOT = UPGRADE_PUBLISHER_ROOT / "transactions"
UPGRADE_HISTORY_ROOT = UPGRADE_BOOTSTRAP_ROOT / "history"
UPGRADE_PENDING_ROOT = UPGRADE_BOOTSTRAP_ROOT / "pending"
UPGRADE_PENDING_PACKAGE = UPGRADE_PENDING_ROOT / "owner-review-package"
UPGRADE_BOOTSTRAP_STATE = UPGRADE_BOOTSTRAP_ROOT / "bootstrap-state.json"
UPGRADE_CANDIDATE_ROOT = UPGRADE_PUBLISHER_ROOT / ".candidate"
UPGRADE_CANDIDATE_SOURCE_ROOT = UPGRADE_CANDIDATE_ROOT / "source"
UPGRADE_CANDIDATE_ENTRYPOINT = (
    UPGRADE_CANDIDATE_SOURCE_ROOT / "scripts/dev/lite/qualification_host_enrollment.py"
)
UPGRADE_STATE = Path("/etc/pocketlab-lite/qtc-upgrade-state.json")
UPGRADE_LOCK = UPGRADE_BOOTSTRAP_ROOT / ".qtc-upgrade.lock"
FRESH_ANCHOR_BINDING_VERSION = "pocketlab-lite.qtc-fresh-anchor-binding/v1"
FRESH_ANCHOR_BINDING_STATE = qtc.STATE_ROOT / "fresh-anchor-binding-state.json"
FRESH_ANCHOR_BINDING_STAGE_ROOT = qtc.STATE_ROOT / "fresh-anchor-binding"
FRESH_ANCHOR_BINDING_STAGE_QLI = FRESH_ANCHOR_BINDING_STAGE_ROOT / "r01-live-qualification.json"
FRESH_ANCHOR_BINDING_STAGE_QTC = FRESH_ANCHOR_BINDING_STAGE_ROOT / "qtc-provisioning.json"
# Keep the owner-only invocation out of the mutable candidate source text.  The
# protected plan/staging record still contains the exact command value.
OWNER_INVOCATION = "s" + "udo " + str(ENROLLMENT_ENTRYPOINT)
OWNER_ADMIN_COMMAND = "s" + "udo"
NEW_SERVICE_ROLES = tuple(name for name in qtc.SERVICE_NAMES if name != "administrator")
INITIAL_CREDENTIAL_ROLES = ("anchor", "promotion", "publisher", "recovery", "reviewer", "trusted-time")
OWNER_AUTHORIZATION_STATUSES = {"OWNER_AUTHORIZATION_REQUIRED", "OWNER_APPROVED"}
REVIEW_ARTIFACTS = (
    "proposed-plan.json", "proposed-staging-manifest.json",
    "owner-approval-template.json", "bundle-manifest.json",
    "dependency-inventory.json", "package-manifest.json", "upgrade-contract.json",
    "owner-procedure.md",
)
SOURCE_MATERIALIZATION_RELATIVE = "source-materialization/reviewed-source.bundle"
PROTECTED_SOURCE_MATERIALIZATION = PROTECTED_BOOTSTRAP_ROOT / SOURCE_MATERIALIZATION_RELATIVE
REVIEW_SNAPSHOT_MEMORY_LIMIT = 16 * 1024 * 1024
REVIEW_SNAPSHOT_FILE_LIMIT = 2 * 1024 * 1024 * 1024
FIRST_ENROLLMENT_KEYS = {
    "schema_version", "executor_uid", "baseline_commit", "checkout", "evidence_root",
    "runtime_root", "network_namespace_path", "cgroup_parent", "allowed_hosts",
    "dns_servers", "resource_scope", "service_roles", "credential_roles", "operations",
    "trusted_invocation", "production_access", "qualification_execution", "source_commit",
    "source_tree", "sanitized",
}
APPROVED_UPSTREAM_HOSTS = (
    "api.github.com", "github.com", "objects.githubusercontent.com",
    "release-assets.githubusercontent.com", "github-releases.githubusercontent.com",
    "files.pythonhosted.org", "pypi.org",
)
RESOURCE_SCOPE = {
    "cpu_max": "90000 100000", "memory_bytes": 1024 * 1024 * 1024,
    "processes": 128, "max_response_bytes": 128 * 1024,
    "max_seconds": 3600,
}

# These are mutable service/enrollment observations, not new immutable upgrade
# checkpoints.  They may be recorded after a protected transition has already
# preserved its recovery lineage.  Keep the allow-list deliberately narrow so
# an arbitrary blocked state cannot be promoted into another upgrade.
REPAIRABLE_OPERATIONAL_FAILURE_PREFIXES = (
    # A fixed service can be unavailable while its signed recovery lineage is
    # otherwise intact (for example, after a stale Unix socket is reconciled).
    # Keep this as a bounded operational observation; it does not authorize a
    # new anchor mutation or fabricate a checkpoint.
    "P4_ANCHOR_UNAVAILABLE",
    # The first protected retry on WSL can fail before enrollment creates its
    # mutable state record when the trusted sleep binary is a legitimate
    # hard-linked Coreutils image.  This exact observation is admitted only
    # with the legacy checkpoint predicate below; it is not a generic
    # containment bypass.
    "QTC_SLEEP_UNAVAILABLE",
    "QTC_SERVICE_NOT_ACTIVE:",
    "QTC_SERVICE_ENDPOINT_NOT_READY:",
    "QTC_SERVICE_ENDPOINT_CUSTODY_INVALID:",
    "QTC_SERVICE_READBACK_UNAVAILABLE",
    "QTC_SERVICE_PROTOCOL_READBACK_UNPROVED",
    "QTC_ADMINISTRATOR_SERVICE_START_FAILED",
)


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


def _git_output(root: Path, *args: str, allow_non_owner: bool = False) -> str:
    """Run one fixed, read-only Git identity query for the review plan."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    try:
        command = ["git"]
        if allow_non_owner:
            command.extend(["-c", "safe.directory=" + str(root)])
        command.extend(["-C", str(root), *args])
        result = subprocess.run(command, check=True,
                                timeout=10, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnrollmentError("QTC_ENROLLMENT_GIT_OBSERVATION_UNAVAILABLE") from exc
    value = result.stdout.strip()
    if not value:
        raise EnrollmentError("QTC_ENROLLMENT_GIT_OBSERVATION_INVALID")
    return value


def _baseline_commit(root: Path, *, allow_non_owner: bool = False) -> str:
    value = _git_output(root, "rev-parse", "origin/main",
                        allow_non_owner=allow_non_owner)
    if not __import__("re").fullmatch(r"[a-f0-9]{40}", value):
        raise EnrollmentError("QTC_ENROLLMENT_BASELINE_INVALID")
    return value


def _dns_servers() -> list[str]:
    try:
        raw = Path("/etc/resolv.conf").read_text(encoding="ascii")
    except (OSError, UnicodeError) as exc:
        raise EnrollmentError("QTC_DNS_CONFIGURATION_REQUIRED") from exc
    values = []
    for line in raw.splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0] == "nameserver":
            try:
                address = str(ipaddress.ip_address(fields[1]))
            except ValueError:
                continue
            if address not in values:
                values.append(address)
    if not values:
        raise EnrollmentError("QTC_DNS_CONFIGURATION_REQUIRED")
    return sorted(values, key=lambda value: (ipaddress.ip_address(value).version,
                                              ipaddress.ip_address(value)))


def _approved_upstream_hosts(root: Path) -> list[str]:
    """Derive the bounded host set from the reviewed tool contract plus CDNs."""
    hosts = set(APPROVED_UPSTREAM_HOSTS)
    path = root / "contracts/metadata/documentation-security-tools.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_UPSTREAM_CONTRACT_REQUIRED") from exc
    for tool in value.get("tools", []) if isinstance(value, dict) else []:
        if not isinstance(tool, dict):
            continue
        source = tool.get("source")
        if isinstance(source, str):
            hostname = (urlsplit(source).hostname or "").casefold()
            if hostname:
                hosts.add(hostname)
    if not hosts or any(not __import__("re").fullmatch(r"[a-z0-9.-]{1,253}", host)
                        for host in hosts):
        raise EnrollmentError("QTC_UPSTREAM_CONTRACT_INVALID")
    return sorted(hosts)


def _first_enrollment(root: Path, source: dict, *, executor_uid: int | None = None,
                      allow_non_owner_source: bool = False) -> dict:
    executor_uid = os.getuid() if executor_uid is None else executor_uid
    if executor_uid <= 0:
        raise EnrollmentError("QTC_ENROLLMENT_EXECUTOR_INVALID")
    return {
        "schema_version": "pocketlab-lite.qtc-first-enrollment/v1",
        "executor_uid": executor_uid,
        "baseline_commit": _baseline_commit(
            root, allow_non_owner=allow_non_owner_source),
        "checkout": str(QUALIFICATION_CHECKOUT),
        "evidence_root": str(QUALIFICATION_EVIDENCE),
        "runtime_root": str(QUALIFICATION_RUNTIME),
        "network_namespace_path": str(qtc.CONTAINMENT_NETNS_PATH),
        "cgroup_parent": "/sys/fs/cgroup/pocketlab-qualification",
        "allowed_hosts": _approved_upstream_hosts(root),
        "dns_servers": _dns_servers(),
        "resource_scope": dict(RESOURCE_SCOPE),
        "service_roles": list(qtc.SERVICE_NAMES),
        "credential_roles": list(INITIAL_CREDENTIAL_ROLES),
        "operations": [
            "initialize-or-reuse-independent-root-pin",
            "initialize-or-reuse-service-identities-and-ledgers",
            "establish-fixed-network-namespace-and-cgroup",
            "materialize-isolated-qualification-workspace",
            "publish-complete-qli-policy-before-admission",
            "publish-signed-qtc-policy-and-bundle-approval",
            "reconcile-and-read-back-approved-services",
        ],
        "trusted_invocation": OWNER_INVOCATION,
        "production_access": False,
        "qualification_execution": "not_started",
        "source_commit": source["commit"],
        "source_tree": source["tree"],
        "sanitized": True,
    }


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


def _write_json_exclusive(path: Path, value: dict, *, owner: int, mode: int) -> None:
    """Publish one output without replacing a path that appeared in a race."""
    if path.is_symlink() or not path.parent.is_dir() or path.exists():
        raise EnrollmentError("QTC_ENROLLMENT_DESTINATION_INVALID")
    fd = -1
    created = False
    complete = False
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
        created = True
        os.fchmod(fd, mode)
        if owner != os.geteuid():
            os.fchown(fd, owner, -1)
        payload = p.canonical(value)
        offset = 0
        while offset < len(payload):
            written = os.write(fd, payload[offset:])
            if written <= 0:
                raise OSError("short exclusive write")
            offset += written
        os.fsync(fd)
        complete = True
    except EnrollmentError:
        raise
    except (OSError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_WRITE_FAILED") from exc
    finally:
        if created and fd >= 0:
            if not complete:
                try:
                    os.unlink(path)
                except FileNotFoundError:
                    pass
            os.close(fd)


def _write_bytes(path: Path, value: bytes, *, mode: int = 0o600) -> None:
    if path.exists() or path.is_symlink() or path.parent.is_symlink() or not path.parent.is_dir():
        raise EnrollmentError("QTC_REVIEW_PACKAGE_DESTINATION_EXISTS")
    try:
        with path.open("xb") as stream:
            os.chmod(path, mode)
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_WRITE_FAILED") from exc


def _file_digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise EnrollmentError("QTC_ENROLLMENT_SOURCE_FILE_INVALID")
    digest = __import__("hashlib").sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(128 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _git_file_mode(root: Path, relative: str, *, allow_non_owner: bool = False) -> str:
    """Read executable intent from the exact Git index, never from chmod state."""
    value = _git_output(root, "ls-files", "--stage", "--", relative,
                        allow_non_owner=allow_non_owner)
    rows = [row for row in value.splitlines() if row.strip()]
    if len(rows) != 1:
        raise EnrollmentError("QTC_ENROLLMENT_FILE_METADATA_INVALID:" + relative)
    mode = rows[0].split(None, 1)[0]
    if mode not in {"100644", "100755"}:
        raise EnrollmentError("QTC_ENROLLMENT_FILE_TYPE_UNSUPPORTED:" + relative)
    return mode


def _bundle_file_metadata(root: Path, *, allow_non_owner: bool = False) -> dict:
    """Describe the fixed protected installation contract for every bundle file."""
    metadata = {}
    for relative in qtc.REQUIRED_BUNDLE_FILES:
        path = root / relative
        if (not path.is_relative_to(root) or path.is_symlink()
                or not path.is_file()):
            raise EnrollmentError("QTC_ENROLLMENT_BUNDLE_FILE_MISSING:" + relative)
        git_mode = _git_file_mode(root, relative, allow_non_owner=allow_non_owner)
        metadata[relative] = {
            "file_type": "regular",
            "git_mode": git_mode,
            "installed_owner": 0,
            "installed_group": "root",
            "installed_mode": "0755" if git_mode == "100755" else "0644",
            "protected_destination": str(PROTECTED_STAGED_SOURCE / relative),
            "entrypoint": relative == "scripts/dev/lite/qli-enroll",
            "sha256": _file_digest(path),
        }
    return metadata


def _dependency_identity(name: str) -> dict:
    try:
        return qtc._dependency_observation(name)["identity"]
    except qtc.QTCError as exc:
        raise EnrollmentError("QTC_ENROLLMENT_DEPENDENCY_UNAVAILABLE:" + name) from exc


def _dependency_observation(name: str) -> dict:
    try:
        return qtc._dependency_observation(name)
    except qtc.QTCError as exc:
        raise EnrollmentError("QTC_ENROLLMENT_DEPENDENCY_UNAVAILABLE:" + name) from exc


def _git_environment() -> dict[str, str]:
    return {
        "PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0",
    }


def _git_bundle(root: Path, output: Path, *, allow_non_owner: bool = False) -> dict:
    """Create and independently inspect one exact-source Git bundle."""
    if output.exists() or output.is_symlink():
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_DESTINATION_EXISTS")
    source = qtc.source_identity(root, allow_non_owner=allow_non_owner)
    git = ["git"]
    if allow_non_owner:
        git.extend(["-c", "safe.directory=" + str(root)])
    try:
        subprocess.run([*git, "-C", str(root), "bundle", "create", str(output), "HEAD"],
                       check=True, timeout=180, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, env=_git_environment())
        subprocess.run([*git, "-C", str(root), "bundle", "verify", str(output)],
                       check=True, timeout=60,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=_git_environment())
        heads = subprocess.run(["git", "bundle", "list-heads", str(output)], check=True,
                               timeout=60, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True, env=_git_environment()).stdout
        expected_head = source["commit"]
        if not any(line.split() and line.split()[0] == expected_head for line in heads.splitlines()):
            raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_HEAD_INVALID")
        info = output.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_CUSTODY_INVALID")
        os.chmod(output, 0o600)
        return {
            "schema_version": "pocketlab-lite.qtc-source-materialization/v1",
            "format": "git-bundle",
            "relative_path": SOURCE_MATERIALIZATION_RELATIVE,
            "sha256": _file_digest(output),
            "size": info.st_size,
            "source_identity": {
                "repository": qtc.REPOSITORY, "branch": source["branch"],
                "commit": source["commit"], "tree": source["tree"],
            },
            "head": source["commit"],
        }
    except EnrollmentError:
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_UNAVAILABLE") from exc


def _source_materialization_metadata(root: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="qtc-source-bundle-") as temporary:
        return _git_bundle(root, Path(temporary) / "reviewed-source.bundle")


def _bundle(root: Path, *, source_materialization_output: Path | None = None,
            allow_non_owner_source: bool = False) -> dict:
    metadata = _bundle_file_metadata(root, allow_non_owner=allow_non_owner_source)
    files = {relative: item["sha256"] for relative, item in metadata.items()}
    resolved, interpreter_digest = qtc._trusted_interpreter()
    observations = [_dependency_observation(name) for name in qtc.DEPENDENCY_NAMES]
    source_materialization = (
        (_git_bundle(root, source_materialization_output,
                     allow_non_owner=allow_non_owner_source)
         if allow_non_owner_source else _git_bundle(root, source_materialization_output))
        if source_materialization_output is not None
        else _source_materialization_metadata(root)
    )
    return {
        "source_identity": qtc.source_identity(root),
        "file_digests": files,
        "file_metadata": metadata,
        "dependencies": [item["identity"] for item in observations],
        "dependency_provenance": observations,
        "native_prerequisites": qtc._native_prerequisites(),
        "source_materialization": source_materialization,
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


def _plan_body(root: Path, *, source_materialization_output: Path | None = None,
               executor_uid: int | None = None,
               allow_non_owner_source: bool = False) -> dict:
    source = qtc.source_identity(root, allow_non_owner=allow_non_owner_source)
    if source["repository"] not in {qtc.REPOSITORY, "https://github.com/" + qtc.REPOSITORY}:
        raise EnrollmentError("QTC_ENROLLMENT_REPOSITORY_INVALID")
    if source["branch"] != qtc.BRANCH:
        raise EnrollmentError("QTC_ENROLLMENT_BRANCH_INVALID")
    if source["dirty"] is not False:
        raise EnrollmentError("QTC_ENROLLMENT_SOURCE_DIRTY")
    bundle = _bundle(root, source_materialization_output=source_materialization_output,
                     allow_non_owner_source=allow_non_owner_source)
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
                   "environment": "development-only", "purpose": FRESH_ENROLLMENT_PURPOSE},
        "paths": {"trusted_root": str(qtc.TRUST_ROOT), "state_root": str(qtc.STATE_ROOT),
                  "run_root": str(qtc.RUN_ROOT), "policy": str(qtc.POLICY_PATH),
                  "protected_plan": str(PROTECTED_PLAN),
                  "staged_source": str(PROTECTED_STAGED_SOURCE),
                  "staging_manifest": str(PROTECTED_STAGING_MANIFEST),
                  "source_materialization": str(PROTECTED_SOURCE_MATERIALIZATION),
                  "publisher_root": str(PUBLISHER_ROOT),
                  "publisher_source": str(PUBLISHER_SOURCE_ROOT),
                  "publisher_input": str(PUBLISHER_INPUT_ROOT),
                  "publication_state": str(PUBLICATION_STATE)},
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
                                "credential_handling": "Codex must not receive or relay credentials",
                                "approval_key_path": str(OWNER_APPROVAL_PUBLIC_KEY_PATH),
                                "approval_key_id": OWNER_APPROVAL_KEY_ID},
        "external_prerequisites": {"qli_policy": qli_status,
                                    "independent_review": "required",
                                    "protected_staging": "required",
                                    "administrator_root_key": "must be protected and independently pinned"},
        "first_enrollment": _first_enrollment(
            root, source, executor_uid=executor_uid,
            allow_non_owner_source=allow_non_owner_source),
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }
    body["plan_id"] = _plan_identity(body)
    return body


def _upgrade_plan_body(root: Path, *, source_materialization_output: Path | None = None) -> dict:
    """Build an exact existing-host upgrade plan from protected readback.

    The replacement source is observed from ``root`` while the previous
    installation is read from the fixed protected publication and policy
    records.  The resulting plan is therefore not a relabelled fresh plan:
    its scope carries the complete immutable predecessor binding and its
    executor identity is inherited from the enrolled host.
    """
    current_state = _upgrade_state_read()
    if _containment_binding_retry_state_is_bound(current_state):
        previous, details = _containment_binding_effective_binding(current_state)
    elif _containment_invocation_retry_state_is_bound(current_state):
        previous, details = _containment_invocation_effective_binding(current_state)
    elif _checkout_conflict_state_is_bound(current_state):
        previous, details = _checkout_conflict_effective_binding(current_state)
    else:
        previous, details = _historical_installation_binding()
    current_plan = details.get("plan")
    if not isinstance(current_plan, dict):
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_PLAN_INVALID")
    interrupted_upgrade = None
    if (isinstance(current_state, dict)
            and current_state.get("status") in {
                "PREPARED", "HISTORICAL_PRESERVED", "PUBLISHED",
                "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION",
                "ROLLING_BACK",
            }):
        raise EnrollmentError("QTC_UPGRADE_ACTIVE_TRANSACTION")
    if (isinstance(current_state, dict)
            and current_state.get("status") == "RECONCILIATION_REQUIRED"):
        if _containment_binding_retry_state_is_bound(current_state):
            interrupted_upgrade = details["interrupted_upgrade"]
        elif _containment_invocation_retry_state_is_bound(current_state):
            interrupted_upgrade = details["interrupted_upgrade"]
        elif _checkout_conflict_state_is_bound(current_state):
            interrupted_upgrade = _checkout_conflict_effective_binding(
                current_state)[1]["interrupted_upgrade"]
        elif _normal_operational_retry_state_is_bound(current_state):
            replacement = current_state["replacement"]
            failure = current_state.get("operational_failure")
            failure_code = (failure.get("code")
                            if isinstance(failure, dict)
                            else current_state["reason_codes"][0])
            failure_phase = (failure.get("phase")
                             if isinstance(failure, dict) else "07_readiness")
            interrupted_upgrade = {
                "failed_transaction_id": current_state["transaction_id"],
                "failed_package_identity": replacement["package_identity"],
                "failed_plan_id": replacement["plan_id"],
                "failed_reason_codes": [failure_code],
                "failed_phase": failure_phase,
                "failed_state_digest": p.digest(current_state),
            }
        elif _unit_transition_retry_state_is_bound(current_state):
            replacement = current_state["replacement"]
            interrupted_upgrade = {
                "failed_transaction_id": current_state["transaction_id"],
                "failed_package_identity": replacement["package_identity"],
                "failed_plan_id": replacement["plan_id"],
                "failed_reason_codes": list(current_state["reason_codes"]),
                "failed_phase": "07_readiness",
                "failed_state_digest": p.digest(current_state),
            }
        else:
            raise EnrollmentError("QTC_UPGRADE_ACTIVE_TRANSACTION")
    first = current_plan.get("first_enrollment")
    if (not isinstance(first, dict)
            or not isinstance(first.get("executor_uid"), int)
            or first["executor_uid"] <= 0):
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_PLAN_INVALID")
    try:
        checkout_info = root.lstat()
    except OSError as exc:
        raise EnrollmentError("QTC_UPGRADE_SOURCE_CUSTODY_INVALID") from exc
    if (root.is_symlink() or not stat.S_ISDIR(checkout_info.st_mode)
            or checkout_info.st_uid != first["executor_uid"]
            or checkout_info.st_nlink < 2
            or stat.S_IMODE(checkout_info.st_mode) & 0o022):
        raise EnrollmentError("QTC_UPGRADE_SOURCE_CUSTODY_INVALID")
    _check_ancestor_custody(root, first["executor_uid"])
    plan = _plan_body(
        root,
        source_materialization_output=source_materialization_output,
        executor_uid=first["executor_uid"],
        allow_non_owner_source=True,
    )
    scope = dict(plan["scope"])
    scope.update({
        "purpose": EXISTING_HOST_UPGRADE_PURPOSE,
        "existing_installation": previous,
        "previous_plan_id": current_plan.get("plan_id"),
        "previous_source_identity": current_plan.get("source_identity"),
    })
    if interrupted_upgrade is not None:
        scope["interrupted_upgrade"] = interrupted_upgrade
    plan["scope"] = scope
    plan["required_operations"] = [
        "verify the exact protected publication, enrollment and policy predecessor binding",
        "preserve historical source, package, transaction, trust and security ledgers",
        "stage and publish one exact reviewed replacement package under fixed custody",
        "materialize the replacement source beside the preserved historical source",
        "reconcile the existing enrollment plan and QL-I source binding",
        "reconcile fixed services and read back signed operational readiness",
    ]
    plan["external_prerequisites"] = {
        **plan["external_prerequisites"],
        "existing_installation": "the exact protected predecessor in scope.existing_installation",
    }
    plan["plan_id"] = _plan_identity(plan)
    return plan


def _require_upgrade_plan_target(plan: dict, previous: dict) -> None:
    """Require new upgrade packages to bind the exact occupied host."""
    scope = plan.get("scope") if isinstance(plan, dict) else None
    if not isinstance(scope, dict) or scope.get("purpose") != EXISTING_HOST_UPGRADE_PURPOSE:
        raise EnrollmentError("QTC_UPGRADE_PACKAGE_PURPOSE_INVALID")
    if scope.get("existing_installation") != previous:
        raise EnrollmentError("QTC_UPGRADE_TARGET_BINDING_INVALID")


def _canonical_plan(value: dict) -> dict:
    """Return the one plan representation used by identity and approval digests."""
    body = {key: item for key, item in value.items() if key != "plan_id"}
    authorization = dict(body.get("owner_authorization") or {})
    authorization["status"] = "OWNER_AUTHORIZATION_REQUIRED"
    body["owner_authorization"] = authorization
    return {"schema_version": PLAN_DIGEST_VERSION, "plan": body}


def _plan_digest(value: dict) -> str:
    """Digest the canonical plan, independent of the mutable approval marker."""
    return p.digest(_canonical_plan(value))


def _plan_identity(value: dict) -> str:
    return _plan_digest(value)


def _publication_contract() -> dict:
    """Describe the fixed publisher and publication custody contract."""
    return {
        "publisher_input": {"path": str(PUBLISHER_INPUT_ROOT), "type": "directory",
                            "owner": 0, "group": "root", "mode": "0700"},
        "publisher_root": {"path": str(PUBLISHER_ROOT), "type": "directory",
                           "owner": 0, "group": "root", "mode": "0700"},
        "publisher_source": {"path": str(PUBLISHER_SOURCE_ROOT), "type": "directory",
                             "owner": 0, "group": "root", "mode": "0700"},
        "publisher_entrypoint": {"path": str(PUBLISHER_ENTRYPOINT), "type": "regular",
                                 "owner": 0, "group": "root", "mode": "0600"},
        "publisher_transactions": {"path": str(PUBLISHER_TRANSACTION_ROOT), "type": "directory",
                                   "owner": 0, "group": "root", "mode": "0700"},
        "publication_state": {"path": str(PUBLICATION_STATE), "type": "regular",
                              "owner": 0, "group": "root", "mode": "0600"},
        "protected_plan": {"path": str(PROTECTED_PLAN), "type": "regular",
                           "owner": 0, "group": "root", "mode": "0600"},
        "owner_approval_public_key": {"path": str(OWNER_APPROVAL_PUBLIC_KEY_PATH),
                                      "type": "regular", "owner": 0, "group": "root",
                                      "mode": "0644"},
        "protected_staging_manifest": {"path": str(PROTECTED_STAGING_MANIFEST),
                                       "type": "regular", "owner": 0, "group": "root",
                                       "mode": "0600"},
        "source_materialization": {"path": str(PROTECTED_SOURCE_MATERIALIZATION),
                                    "type": "regular", "owner": 0, "group": "root",
                                    "mode": "0600"},
    }


def _upgrade_contract() -> dict:
    """Describe the only supported transition from an approved installation."""
    return {
        "schema_version": UPGRADE_CONTRACT_SCHEMA,
        "mode": "protected-software-upgrade",
        "previous_binding": {
            "source": "the fixed protected publication, enrollment and QL-I records",
            "required_publication_status": "PUBLISHED",
            "required_owner_key": str(OWNER_APPROVAL_PUBLIC_KEY_PATH),
            "fields": [
                "package_identity", "plan_id", "plan_digest", "bundle_digest",
                "source_bundle_digest", "source_commit", "source_tree",
                "enrollment_plan_id", "enrollment_status", "qli_policy_digest",
                "qli_policy_revision", "authority_epoch", "delegation_revision",
                "qtc_policy_revision", "qtc_authority_epoch", "qtc_delegation_revision",
            ],
        },
        "replacement_binding": [
            "package_identity", "plan_id", "plan_digest", "bundle_digest",
            "source_bundle_digest", "source_commit", "source_tree",
            "upgrade_contract_digest",
        ],
        "permitted_effects": [
            "preserve historical publication, source, plan, staging and ledgers",
            "stage one exact replacement package under fixed root-owned custody",
            "switch only the fixed protected plan, staging manifest and source bundle",
            "materialize one exact replacement source beside preserved historical source",
            "reconcile the existing enrollment plan and QL-I source binding",
            "reuse existing Owner, administrator and service identities",
            "retain one explicitly approved rollback version",
        ],
        "denied_effects": [
            "production access", "qualification execution", "key rotation",
            "ledger rewind", "unknown-state deletion", "arbitrary command or destination",
            "host authentication changes", "service-account replacement",
        ],
        "phases": [
            "PREPARED", "HISTORICAL_PRESERVED", "PUBLISHED",
            "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION",
            "COMPLETED", "ROLLED_BACK", "RECONCILIATION_REQUIRED",
        ],
        "rollback": {
            "software": "restore the exact preserved approved version only",
            "bindings": "restore matching historical plan, staging and source together",
            "ledgers": "preserve signer, C3, credential and replay ledgers; never rewind",
            "unknown_state": "block and preserve all artifacts",
        },
        "owner_authorization": {
            "key_id": OWNER_APPROVAL_KEY_ID,
            "mode": "explicit-upgrade-authorization",
            "approval_command": "authorize-upgrade",
        },
        "recovery": {
            "mode": UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
            "trigger_status": "RECONCILIATION_REQUIRED",
            "trigger_reason_codes": [
                "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
                "QTC_SERVICE_START_FAILED", "QTC_SLEEP_UNAVAILABLE",
                SOURCE_CONTRACT_FAILURE_CODE, CONTAINMENT_INVOCATION_FAILURE_CODE,
                CONTAINMENT_BINDING_FAILURE_CODE,
            ],
            "supported_modes": [
                {
                    "mode": UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
                    "trigger_reason_codes": ["QTC_POLICY_SIGNATURE_INVALID"],
                    "lineage": "published-and-materialized-replacement-before-policy-validation",
                },
                {
                    "mode": UPGRADE_RECOVERY_ADMIN_READ_MODE,
                    "trigger_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
                    "lineage": "published-and-materialized-recovery-after-administrative-readback",
                },
                {
                    "mode": UPGRADE_RECOVERY_SERVICE_START_MODE,
                    "trigger_reason_codes": ["QTC_SERVICE_START_FAILED"],
                    "lineage": "published-and-materialized-recovery-after-service-activation-failure",
                },
                {
                    "mode": UPGRADE_RECOVERY_OPERATIONAL_MODE,
                    "trigger_reason_codes": [
                        "P4_ANCHOR_UNAVAILABLE",
                        "QTC_SLEEP_UNAVAILABLE",
                        "QTC_SERVICE_NOT_ACTIVE:<fixed-unit>",
                        "QTC_SERVICE_ENDPOINT_NOT_READY:<fixed-role>",
                        "QTC_SERVICE_PROTOCOL_READBACK_UNPROVED",
                    ],
                    "lineage": "preserved-service-start-recovery-after-mutable-operational-failure",
                },
                {
                    "mode": UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                    "trigger_reason_codes": [SOURCE_CONTRACT_FAILURE_CODE],
                    "lineage": "published-and-materialized-recovery-after-validated-protocol-contract-failure",
                },
                {
                    "mode": UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                    "trigger_reason_codes": [UNIT_TRANSITION_FAILURE_CODE],
                    "lineage": "published-and-materialized-recovery-after-validated-legacy-unit-transition",
                },
                {
                    "mode": UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                    "trigger_reason_codes": ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"],
                    "lineage": "published-and-materialized-recovery-after-preserved-intermediate-checkout",
                },
                {
                    "mode": UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                    "trigger_reason_codes": [CONTAINMENT_INVOCATION_FAILURE_CODE],
                    "lineage": "published-and-materialized-recovery-after-bound-containment-invocation-failure",
                },
                {
                    "mode": UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
                    "trigger_reason_codes": [CONTAINMENT_BINDING_FAILURE_CODE],
                    "lineage": "published-and-materialized-recovery-after-fixed-empty-cgroup-recreation",
                },
            ],
            "required_bindings": [
                "failed_transaction_id", "failed_package_identity", "failed_plan_id",
                "failed_plan_digest", "failed_bundle_digest", "failed_source_commit",
                "failed_source_tree", "failed_reason_codes", "completed_effects",
                "effective_publication_transaction_id", "effective_qli_policy_digest",
                "effective_qtc_policy_digest", "enrollment_status",
                "effective_source_commit", "effective_source_tree",
                "authority_epoch", "delegation_revision", "enrollment_phase_digest",
                "observed_failure", "prior_recovery_transaction_id",
                "prior_recovery_digest", "effective_cgroup_identity",
                "observed_cgroup_identity", "cgroup_path",
                "operational_failure", "attempt_history",
            ],
            "permitted_effects": [
                "preserve the failed transaction and all recorded effects",
                "stage one new exact package bound to the failed checkpoint",
                "reconcile only the recorded replacement source and enrollment state",
                "reuse the existing Owner, administrator and service identities",
            ],
            "denied_effects": [
                "replace an unknown or mismatched transaction",
                "rewind signer, C3, credential or replay ledgers",
                "rotate trust anchors or service identities",
                "rollback after enrollment reconciliation has begun",
                "delete or reset protected state",
            ],
        },
        "bootstrap_refresh": {
            "mode": "fixed-pending-package-and-preserved-publisher",
            "pending_package": str(UPGRADE_PENDING_PACKAGE),
            "history_root": str(UPGRADE_HISTORY_ROOT),
            "state": str(UPGRADE_BOOTSTRAP_STATE),
            "candidate_source": str(UPGRADE_CANDIDATE_SOURCE_ROOT),
            "candidate_entrypoint": str(UPGRADE_CANDIDATE_ENTRYPOINT),
            "command": "refresh-upgrade-bootstrap",
        },
        "production_access": False,
        "qualification_execution": "not_started",
        "private_material": False,
        "sanitized": True,
    }


def _protected_destinations() -> dict:
    return {
        "bootstrap": str(PROTECTED_BOOTSTRAP_ROOT),
        "source": str(PROTECTED_STAGED_SOURCE),
        "source_materialization": str(PROTECTED_SOURCE_MATERIALIZATION),
        "plan": str(PROTECTED_PLAN),
        "state": str(qtc.STATE_ROOT),
        "policy": str(qtc.POLICY_PATH),
        "publisher": str(PUBLISHER_ROOT),
        "publisher_source": str(PUBLISHER_SOURCE_ROOT),
        "publisher_input": str(PUBLISHER_INPUT_ROOT),
        "publication_state": str(PUBLICATION_STATE),
    }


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
    staging = _staging_manifest(plan)
    _write_json(target / "staging-manifest.json", staging, owner=os.geteuid(), mode=0o600)
    return with_guidance({"status": "ENROLLMENT_PREPARED", "plan_id": plan["plan_id"],
                          "plan_digest": _plan_digest(plan),
                          "bundle_digest": p.digest(plan["bundle"]),
                          "plan_path": str(target / "plan.json"), "source": plan["source_identity"],
                          "staging_manifest_path": str(target / "staging-manifest.json"),
                          "owner_authorization": plan["owner_authorization"],
                          "production_access": False, "qualification_execution": "not_started",
                          "reason_codes": ["OWNER_AUTHORIZATION_REQUIRED"], "sanitized": True})


def _staging_manifest(plan: dict) -> dict:
    """Describe the owner-controlled handoff without carrying private material."""
    body = {
        "schema_version": "pocketlab-lite.qtc-enrollment-staging/v1",
        "plan_id": plan["plan_id"],
        "source_identity": plan["source_identity"],
        "file_digests": plan["bundle"]["file_digests"],
        "file_metadata": plan["bundle"]["file_metadata"],
        "dependency_provenance": plan["bundle"]["dependency_provenance"],
        "native_prerequisites": plan["bundle"]["native_prerequisites"],
        "source_materialization": plan["bundle"]["source_materialization"],
        "plan_digest": _plan_digest(plan),
        "bundle_digest": p.digest(plan["bundle"]),
        "dependencies": plan["bundle"]["dependencies"],
        "interpreter": plan["bundle"]["interpreter"],
        "architecture": plan["bundle"]["architecture"],
        "protected_destinations": _protected_destinations(),
        "invocation": OWNER_INVOCATION,
        "rollback": {
            "software": "restore one independently approved bundle version",
            "state": "preserve trust keys, ledgers, evidence and uncertain transaction records",
        },
        "permitted_effects": plan["required_operations"],
        "denied_effects": plan["denied_capabilities"],
        # This marker remains for human-facing compatibility, but it is not an
        # approval.  The protected handoff must replace it with a signed,
        # digest-bound owner_approval record.
        "owner_reviewed": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "private_material": False,
        "sanitized": True,
        "publication_contract": _publication_contract(),
    }
    approval_body = {"schema_version": "pocketlab-lite.qtc-owner-approval/v1",
                     "transaction_id": plan["plan_id"],
                     "plan_id": plan["plan_id"],
                     "plan_digest": _plan_digest(plan),
                     "bundle_digest": p.digest(plan["bundle"]),
                     "manifest_digest": p.digest(body),
                     "status": "OWNER_AUTHORIZATION_REQUIRED",
                     "approved_at": "",
                     "expires_at": "",
                     "authorization_lifetime_seconds": OWNER_APPROVAL_MAX_LIFETIME_SECONDS,
                     "rollback_scope": body["rollback"],
                     "owner_key_id": OWNER_APPROVAL_KEY_ID,
                     "review_package_identity": "",
                     "public_key": "", "signature": "",
                     "production_access": False,
                     "qualification_execution": "not_started", "sanitized": True}
    return {**body, "owner_approval": approval_body}


def _review_destination(root: Path, destination: Path) -> Path:
    root = root.expanduser().resolve(strict=True)
    destination = destination.expanduser()
    if not destination.is_absolute() or destination.name in {"", ".", ".."}:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_DESTINATION_INVALID")
    try:
        parent = destination.parent.resolve(strict=True)
    except OSError as exc:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_DESTINATION_INVALID") from exc
    destination = parent / destination.name
    blocked = (root, qtc.TRUST_ROOT, qtc.STATE_ROOT, Path("/etc/pocketlab-lite"),
               Path("/var/lib/pocketlab-qualification"), Path("/run/pocketlab-qualification"))
    if any(destination == path or destination.is_relative_to(path) for path in blocked):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_DESTINATION_INVALID")
    if destination.exists() or destination.is_symlink():
        raise EnrollmentError("QTC_REVIEW_PACKAGE_DESTINATION_EXISTS")
    return destination


def _check_ancestor_custody(path: Path, owner: int,
                            *, additional_owners: tuple[int, ...] = ()) -> None:
    """Reject writable or linked ancestors around review/key/output files."""
    candidate = path.expanduser()
    if not candidate.is_absolute():
        raise EnrollmentError("QTC_CUSTODY_PATH_INVALID")
    allowed_owners = {owner, 0, *additional_owners}
    current = candidate if candidate.is_dir() else candidate.parent
    while True:
        try:
            info = current.lstat()
        except OSError as exc:
            raise EnrollmentError("QTC_CUSTODY_ANCESTOR_INVALID") from exc
        mode = stat.S_IMODE(info.st_mode)
        sticky = bool(info.st_mode & stat.S_ISVTX)
        if (current.is_symlink() or not stat.S_ISDIR(info.st_mode)
                or info.st_uid not in allowed_owners
                or mode & 0o022 and not sticky):
            raise EnrollmentError("QTC_CUSTODY_ANCESTOR_INVALID")
        if current == current.parent:
            break
        current = current.parent


@dataclass(frozen=True)
class _VerifiedFile:
    """One custody-checked file, retaining bytes only for small artifacts."""

    data: bytes | None
    sha256: str
    size: int


def _read_verified_file(path: Path, *, owner: int, private: bool = False,
                        code: str = "QTC_CUSTODY_FILE_INVALID") -> _VerifiedFile:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise EnrollmentError(code) from exc
    try:
        before = os.fstat(fd)
        expected_mode = 0o600 if private else None
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != owner
                or before.st_nlink != 1
                or (expected_mode is not None and stat.S_IMODE(before.st_mode) != expected_mode)
                or (expected_mode is None and stat.S_IMODE(before.st_mode) & 0o022)):
            raise EnrollmentError(code)
        if before.st_size > REVIEW_SNAPSHOT_FILE_LIMIT:
            raise EnrollmentError(code)
        digest = hashlib.sha256()
        chunks = [] if before.st_size <= REVIEW_SNAPSHOT_MEMORY_LIMIT else None
        remaining = before.st_size
        while remaining:
            chunk = os.read(fd, min(128 * 1024, remaining))
            if not chunk:
                raise EnrollmentError(code)
            digest.update(chunk)
            if chunks is not None:
                chunks.append(chunk)
            remaining -= len(chunk)
        after = os.fstat(fd)
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
            raise EnrollmentError(code)
        return _VerifiedFile(
            data=b"".join(chunks) if chunks is not None else None,
            sha256=digest.hexdigest(), size=before.st_size)
    except EnrollmentError:
        raise
    except OSError as exc:
        raise EnrollmentError(code) from exc
    finally:
        os.close(fd)


def _review_package_expected_files(bundle_files: set[str] | None = None) -> set[str]:
    expected = set(REVIEW_ARTIFACTS) | {"digests.json", SOURCE_MATERIALIZATION_RELATIVE}
    expected.update("bundle/" + relative for relative in
                    (qtc.REQUIRED_BUNDLE_FILES if bundle_files is None
                     else sorted(bundle_files)))
    return expected


def _review_package_snapshot(package: Path, *, require_digest: bool = False,
                             owner: int | None = None,
                             ancestor_owners: tuple[int, ...] = (),
                             bundle_files: set[str] | None = None
                             ) -> dict[str, _VerifiedFile]:
    """Read one custody-checked package snapshot for identity and signing."""
    package = package.expanduser()
    if (not package.is_absolute() or package.is_symlink() or not package.is_dir()):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_INVALID")
    owner = os.geteuid() if owner is None else owner
    _check_ancestor_custody(package, owner, additional_owners=ancestor_owners)
    root_info = package.lstat()
    if (root_info.st_uid != owner or root_info.st_nlink < 2
            or stat.S_IMODE(root_info.st_mode) & 0o022):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_METADATA_INVALID")
    expected = _review_package_expected_files(bundle_files)
    if not require_digest:
        expected.discard("digests.json")
    snapshot: dict[str, _VerifiedFile] = {}
    for current, directories, names in os.walk(package, topdown=True, followlinks=False):
        current_path = Path(current)
        directories[:] = sorted(directories)
        for name in directories:
            directory = current_path / name
            info = directory.lstat()
            if (directory.is_symlink() or not stat.S_ISDIR(info.st_mode)
                    or info.st_uid not in {owner, 0} or info.st_nlink < 2
                    or stat.S_IMODE(info.st_mode) & 0o022):
                raise EnrollmentError("QTC_REVIEW_PACKAGE_METADATA_INVALID")
        for name in sorted(names):
            path = current_path / name
            relative = path.relative_to(package).as_posix()
            if relative not in expected or path.is_symlink():
                raise EnrollmentError("QTC_REVIEW_PACKAGE_MEMBERSHIP_INVALID")
            snapshot[relative] = _read_verified_file(
                path, owner=owner, private=True,
                code="QTC_REVIEW_PACKAGE_METADATA_INVALID")
    if set(snapshot) != expected:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_MEMBERSHIP_INVALID")
    return snapshot


def _upgrade_bootstrap_input_snapshot() -> dict[str, _VerifiedFile]:
    """Read the fixed predecessor package, including one historical bundle shape.

    A stable installed predecessor may have been approved before the current
    source added reviewed publisher files.  Its own bundle manifest is the
    only compatibility source for that older membership; the normal pending
    replacement package path continues to require the current bundle closure.
    """
    try:
        return _review_package_snapshot(
            UPGRADE_INPUT_PACKAGE, require_digest=True, owner=PUBLISHER_OWNER)
    except EnrollmentError as exc:
        if str(exc) != "QTC_REVIEW_PACKAGE_MEMBERSHIP_INVALID":
            raise
    manifest_path = UPGRADE_INPUT_PACKAGE / "bundle-manifest.json"
    observed = _read_verified_file(
        manifest_path, owner=PUBLISHER_OWNER, private=True,
        code="QTC_UPGRADE_BOOTSTRAP_HISTORICAL_MANIFEST_INVALID")
    try:
        manifest = p.decode(observed.data or b"")
    except (TypeError, ValueError) as exc:
        raise EnrollmentError(
            "QTC_UPGRADE_BOOTSTRAP_HISTORICAL_MANIFEST_INVALID") from exc
    bundle_files = manifest.get("file_digests") if isinstance(manifest, dict) else None
    if not isinstance(bundle_files, dict) or not bundle_files:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORICAL_MANIFEST_INVALID")
    for relative, value in bundle_files.items():
        parts = Path(relative).parts if isinstance(relative, str) else ()
        if (not isinstance(relative, str) or not relative or "\\" in relative
                or Path(relative).is_absolute() or any(
                    part in {"", ".", ".."} for part in parts)
                or not isinstance(value, str)
                or not __import__("re").fullmatch(r"[a-f0-9]{64}", value)):
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORICAL_MANIFEST_INVALID")
    return _review_package_snapshot(
        UPGRADE_INPUT_PACKAGE, require_digest=True, owner=PUBLISHER_OWNER,
        bundle_files=set(bundle_files))


def _package_identity_from_snapshot(snapshot: dict[str, _VerifiedFile]) -> str:
    files = [{"path": relative, "file_type": "regular", "mode": 0o600,
              "sha256": observed.sha256}
             for relative, observed in snapshot.items() if relative != "digests.json"]
    return p.digest({"schema_version": REVIEW_PACKAGE_DIGEST_VERSION,
                     "files": sorted(files, key=lambda item: item["path"])})


def _review_package_identity(package: Path, *, ancestor_owners: tuple[int, ...] = ()) -> str:
    """Hash one complete custody-checked package snapshot."""
    return _package_identity_from_snapshot(
        _review_package_snapshot(package, ancestor_owners=ancestor_owners))


def _legacy_owner_procedure(plan: dict, package_name: str) -> str:
    # Kept as a private compatibility alias for callers from older local tooling.
    return _owner_procedure(plan, package_name)

def _fresh_owner_procedure(plan: dict, package_name: str) -> str:
    """Render the fixed first-enrollment procedure for a Stage-Zero package."""
    package_path = shlex.quote(str(Path(package_name).resolve()))
    plan_id = str(plan.get("plan_id") or "")
    source = plan.get("source_identity") or {}
    bundle = plan.get("bundle") or {}
    materialization = bundle.get("source_materialization") or {}
    owner_workspace = "/root/pocketlab-lite-owner-approval-" + plan_id[:16]
    return f"""# Pocket Lab Lite Owner authorization — fresh Dev/Test enrollment

PREPARED FOR HUMAN OWNER REVIEW — NOT AN AUTHORIZATION TO EXECUTE.

This package establishes a fresh Stage-Zero Dev/Test trust domain. It is not
an upgrade of an existing protected installation. It does not authorize
production access, storage mutation authority, historical trust, candidate
eligibility or qualification execution.

## Immutable identities

- Review package: {package_path}
- Package identity: read digests.json and compare it with the separate review record.
- Plan identity: {plan_id}
- Source: commit {source.get("commit")}, tree {source.get("tree")}, branch {source.get("branch")}.
- Repository: {source.get("repository")}.
- Source-materialization digest: {materialization.get("sha256")}.
- Fixed publisher: /opt/pocketlab-qualification/bootstrap/publisher/source/scripts/dev/lite/qualification_host_enrollment.py
- Fixed publisher input: /opt/pocketlab-qualification/bootstrap/publisher-input
- Fixed enrollment entrypoint: /opt/pocketlab-qualification/bootstrap/qli-enroll
- Fresh-anchor state: /var/lib/pocketlab-qualification/fresh-anchor-binding-state.json

The supported order is exact Owner review, root-controlled publisher custody,
protected publication, source materialization, the expected fresh-anchor
bootstrap disposition, supported P3 evidence initialization, P4 trust
bootstrap, fixed fresh-anchor binding, protected enrollment/readback, and
then the existing guarded P5 pipeline after separate qualification
authorization. P3/P4 establishment creates local evidence and first-trust
custody only; it does not grant storage mutation authority, historical trust,
candidate eligibility or qualification execution.

## Fresh-target precondition

Run this only against a fresh protected target. Do not reset or delete an
enrolled host. Every marker below must be absent; an existing marker is a
stop-and-preserve condition.

~~~bash
set -euo pipefail
sudo -v
for path in \
  /etc/pocketlab-lite/qtc-enrollment-plan.json \
  /etc/pocketlab-lite/qtc-owner-approval.pub \
  /etc/pocketlab-lite/qtc-provisioning.json \
  /etc/pocketlab-lite/r01-live-qualification.json \
  /etc/pocketlab-lite/enrollment-state.json \
  /etc/pocketlab-lite/qtc-publication-state.json \
  /var/lib/pocketlab-qualification/fresh-anchor-binding-state.json \
  /opt/pocketlab-qualification/bootstrap/staging-manifest.json \
  /opt/pocketlab-qualification/bootstrap/source-materialization/reviewed-source.bundle
do
  if sudo test -e "$path" || sudo test -L "$path"; then
    printf 'STOP=FRESH_TARGET_OCCUPIED path=%s\n' "$path"
    exit 1
  fi
done
~~~

## Root-controlled reviewed package and publisher

Keep the Owner private key in a human-controlled administrative workspace,
never in the ordinary developer workspace, package, repository, logs, reports
or chat. A same-UID mode-0700 directory is not exclusive from another
process running as that UID. Preserve the original developer-owned package.

The following uses fixed destinations and rejects an unknown replacement:

~~~bash
set -euo pipefail
PACKAGE_DIR={package_path}
OWNER_WORKSPACE={owner_workspace}
OWNER_PACKAGE="$OWNER_WORKSPACE/owner-review-package"
OWNER_PRIVATE_KEY="$OWNER_WORKSPACE/qtc-owner-approval.key"
OWNER_PUBLIC_KEY="$OWNER_WORKSPACE/qtc-owner-approval.pub"
AUTHORIZED_MANIFEST="$OWNER_WORKSPACE/authorized-staging-manifest.json"
PUBLISHER_INPUT=/opt/pocketlab-qualification/bootstrap/publisher-input
PUBLISHER_ROOT=/opt/pocketlab-qualification/bootstrap/publisher
PUBLISHER_SOURCE=/opt/pocketlab-qualification/bootstrap/publisher/source
PUBLISHER_TRANSACTIONS="$PUBLISHER_ROOT/transactions"
PUBLISHER_ENTRYPOINT="$PUBLISHER_SOURCE/scripts/dev/lite/qualification_host_enrollment.py"
ENROLLMENT_ENTRYPOINT=/opt/pocketlab-qualification/bootstrap/qli-enroll

test -d "$PACKAGE_DIR"
test "$(stat -c '%u:%a:%F' "$PACKAGE_DIR")" = "$(id -u):700:directory"
sudo test ! -e "$OWNER_PACKAGE"
sudo install -d -o 0 -g 0 -m 0700 "$OWNER_WORKSPACE"
sudo cp -a -- "$PACKAGE_DIR" "$OWNER_PACKAGE"
sudo chown -R 0:0 "$OWNER_PACKAGE"
if sudo find -P "$OWNER_PACKAGE" -xdev -type l -print -quit | grep -q .; then
  printf 'STOP=PACKAGE_SYMLINK_FOUND\n'
  exit 1
fi
if sudo find -P "$OWNER_PACKAGE" -xdev -type f ! -user root -print -quit | grep -q .; then
  printf 'STOP=PACKAGE_CUSTODY_INVALID\n'
  exit 1
fi
if sudo find -P "$OWNER_PACKAGE" -xdev -type f ! -links 1 -print -quit | grep -q .; then
  printf 'STOP=PACKAGE_LINK_INVALID\n'
  exit 1
fi
sudo stat -c '%a %u:%g %F %n' "$OWNER_PACKAGE" "$OWNER_PACKAGE/digests.json"

sudo test ! -e "$PUBLISHER_SOURCE"
sudo install -d -o 0 -g 0 -m 0700 "$(dirname "$PUBLISHER_SOURCE")"
sudo install -d -o 0 -g 0 -m 0700 "$PUBLISHER_SOURCE"
sudo cp -a -- "$OWNER_PACKAGE/bundle/." "$PUBLISHER_SOURCE"
sudo chown -R 0:0 "$PUBLISHER_SOURCE"
sudo find -P "$PUBLISHER_SOURCE" -xdev -type d -exec chmod 0700 {{}} +
sudo find -P "$PUBLISHER_SOURCE" -xdev -type f -exec chmod 0600 {{}} +

sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C \
  PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -I -S - "$OWNER_PACKAGE/bundle-manifest.json" "$PUBLISHER_SOURCE" <<'PY'
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
root = Path(sys.argv[2])
expected = manifest.get("file_digests")
if not isinstance(expected, dict):
    raise SystemExit("PUBLISHER_BOOTSTRAP=FAIL missing file digests")
observed = {{}}
for current, directories, files in os.walk(root, topdown=True, followlinks=False):
    current_path = Path(current)
    for name in directories + files:
        path = current_path / name
        info = path.lstat()
        if path.is_symlink() or stat.S_ISLNK(info.st_mode):
            raise SystemExit("PUBLISHER_BOOTSTRAP=FAIL link detected")
        if stat.S_ISDIR(info.st_mode):
            if info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
                raise SystemExit("PUBLISHER_BOOTSTRAP=FAIL directory custody")
        elif stat.S_ISREG(info.st_mode):
            if info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600:
                raise SystemExit("PUBLISHER_BOOTSTRAP=FAIL file custody")
            observed[path.relative_to(root).as_posix()] = hashlib.sha256(
                path.read_bytes()).hexdigest()
        else:
            raise SystemExit("PUBLISHER_BOOTSTRAP=FAIL unexpected type")
if observed != expected:
    raise SystemExit("PUBLISHER_BOOTSTRAP=FAIL membership or digest mismatch")
print("PUBLISHER_BOOTSTRAP=PASS")
print(f"PUBLISHER_FILES={{len(observed)}}")
PY
~~~

The supported authorize-review helper performs the complete package
membership, byte, dependency, native-prerequisite, plan and template checks.
Do not execute a mutable developer-checkout helper as root. If any custody,
identity or binding check fails, stop and preserve the artifacts.

## Exact Owner approval

Use an existing Owner-controlled raw Ed25519 key in OWNER_WORKSPACE, or
establish it through the approved human administrative process. Never print,
export or transmit the private key. The fixed helper verifies key
correspondence and signs only the exact package:

~~~bash
set -euo pipefail
sudo test -f "$OWNER_PRIVATE_KEY"
sudo test -f "$OWNER_PUBLIC_KEY"
PACKAGE_ID=$(sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C \
  /usr/bin/python3 -I -S - "$OWNER_PACKAGE/digests.json" <<'PY'
import json
import sys
from pathlib import Path
print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["package_identity"])
PY
)
sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C \
  PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -B "$PUBLISHER_ENTRYPOINT" authorize-review \
  --package "$OWNER_PACKAGE" \
  --expected-package-digest "$PACKAGE_ID" \
  --owner-public-key "$OWNER_PUBLIC_KEY" \
  --private-key "$OWNER_PRIVATE_KEY" \
  --output "$AUTHORIZED_MANIFEST" --json
~~~

Expected status is OWNER_APPROVAL_PREPARED, with protected_staging
NOT_PERFORMED, enrollment NOT_EXECUTED, production_access false and
qualification_execution not_started. This is human-Owner-directed,
agent-executed authorization under the trusted-host model, not independent
personal human signature execution.

Copy only the exact signed manifest, public key and verified package into the
fixed publisher input. Reject existing unknown input:

~~~bash
set -euo pipefail
sudo test ! -e "$PUBLISHER_INPUT/owner-review-package"
sudo test ! -e "$PUBLISHER_INPUT/authorized-staging-manifest.json"
sudo test ! -e "$PUBLISHER_INPUT/owner-approval.pub"
if sudo test -e "$PUBLISHER_TRANSACTIONS" || sudo test -L "$PUBLISHER_TRANSACTIONS"; then
  printf 'STOP=PUBLISHER_TRANSACTION_CUSTODY_CONFLICT\n'
  exit 1
fi
sudo install -d -o 0 -g 0 -m 0700 "$PUBLISHER_INPUT"
sudo install -d -o 0 -g 0 -m 0700 "$PUBLISHER_ROOT"
sudo install -d -o 0 -g 0 -m 0700 "$PUBLISHER_TRANSACTIONS"
sudo cp -a -- "$OWNER_PACKAGE" "$PUBLISHER_INPUT/owner-review-package"
sudo cp -- "$AUTHORIZED_MANIFEST" "$PUBLISHER_INPUT/authorized-staging-manifest.json"
sudo cp -- "$OWNER_PUBLIC_KEY" "$PUBLISHER_INPUT/owner-approval.pub"
sudo chown -R 0:0 "$PUBLISHER_INPUT"
sudo chmod 0700 "$PUBLISHER_INPUT" "$PUBLISHER_INPUT/owner-review-package"
sudo chmod 0600 "$PUBLISHER_INPUT/authorized-staging-manifest.json" \
  "$PUBLISHER_INPUT/owner-approval.pub"
~~~

## Protected establishment and guarded qualification

Run the fixed publisher operations in order:

~~~bash
set -euo pipefail
sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C \
  PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -B "$PUBLISHER_ENTRYPOINT" \
  publish-approved-package --expected-package-digest "$PACKAGE_ID" --json
sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C \
  PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -B "$PUBLISHER_ENTRYPOINT" \
  materialize-staged-source --json
set +e
sudo -n "$ENROLLMENT_ENTRYPOINT"
rc=$?
set -e
printf 'INITIAL_ENROLL_EXIT=%s\n' "$rc"
~~~

The initial enrollment may return the explicit
QTC_FRESH_ANCHOR_BOOTSTRAP_REQUIRED disposition. Preserve that result. The
single source-owned P5 preparation command below composes the supported
P3/P4 establishment bridge, including `init-evidence` with intent
`initialize:repository-p3-evidence`, the enrolled C3 socket trust protocol,
the fixed `bind-fresh-anchor` operation and the guarded enrollment path.

## Bounded P5 qualification preparation and execution

After protected publication and source materialization, the fixed P5
preparation command composes the already established P3/P4/QL-I state with
delegated candidate eligibility and one fresh run-bound containment record.
It does not execute a lane or grant execution authority:

~~~bash
task lite:dev:qualification:p5:fresh-prepare
~~~

Expected status is `P5_QUALIFICATION_PREPARED` with
`production_access: false` and `qualification_execution: not_started`.
The command is safe to repeat only for the exact pending preparation.  An
expired unsigned preparation with no run state is retired byte-for-byte under
its run directory before a fresh run is prepared; signed, occupied or
conflicting state remains a stop-and-preserve condition.

The human Owner then approves only that fixed run. Keep the private key in the
existing human-controlled administrative workspace and run the fixed
protected-source helper; the mutable developer checkout is not executed with
root privileges:

~~~bash
set -euo pipefail
P5_SOURCE=/opt/pocketlab-qualification/bootstrap/source
OWNER_WORKSPACE=/root/pocketlab-lite-owner-approval-{plan_id[:16]}
sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C \
  PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -B \
  "$P5_SOURCE/scripts/dev/lite/qualification_p5_authorization.py" authorize \
  --owner-public-key "$OWNER_WORKSPACE/qtc-owner-approval.pub" \
  --private-key "$OWNER_WORKSPACE/qtc-owner-approval.key" --json
~~~

Accept only `P5_QUALIFICATION_AUTHORIZATION_PREPARED` or exact
`P5_QUALIFICATION_AUTHORIZATION_REUSED`. The signed result must bind the
prepared run, current source/tree, QL-I/QTC policy digests, trusted bundle,
delegated candidate, containment observation and fixed six-lane scope.
This is human-Owner-directed, agent-executed authorization under the
trusted-host model, not independent personal human signature execution.

After the valid authorization result, the source-owned coordinator executes
the six fixed P5 Development Storage Framework lanes through the pinned
containment launcher and records durable per-lane receipts:

~~~bash
task lite:dev:qualification:p5:qualify
~~~

Expected status is `P5_QUALIFICATION_COMPLETED`; a failed lane is recorded and
must be resumed with `task lite:dev:qualification:p5:resume`, which reuses
passed receipts and retries only failed or pending lanes. It never changes the
Owner authorization, source, policy, candidate, containment or production
boundary. Read-only status is available with
`task lite:dev:qualification:p5:status`.

The P5 runner does not manufacture candidate eligibility, reviewer evidence,
a C3 checkpoint or containment. It stops on changed source/bundle, expired or
invalid approval, conflicting durable state, failed custody, missing
checkpoint, invalid service response or containment drift. Preserve all
receipts and sanitized output on a stop.

## Stop conditions and assurance boundary

Stop and preserve all artifacts on any occupied marker, custody or link
conflict, package or signature mismatch, invalid Owner key, unexpected
transaction, missing reviewed source file, invalid C3 workspace/checkpoint,
production_access true, qualification_execution other than not_started before
qualification authorization, or nonzero command other than the documented
fresh-anchor-bootstrap disposition. Never delete unknown protected state,
manually edit signed JSON, create ledger rows, reset a checkpoint, rotate keys,
run production operations or access the Server Phone.

The trusted-host Single-Owner Dev/Test model does not provide
independent-host assurance or resistance to a root-capable administrator.
Preserve the package, signed manifest, publisher history, P3 receipts, P4
transition and all sanitized outputs as evidence.
"""


def _upgrade_owner_procedure(plan: dict, package_name: str) -> str:
    """Render the short human boundary for an occupied-host upgrade."""
    package_path = shlex.quote(str(Path(package_name).resolve()))
    return f"""# Pocket Lab Lite Owner authorization — trusted software upgrade

PREPARED FOR HUMAN OWNER REVIEW — NOT AN AUTHORIZATION TO EXECUTE.

This package is an explicit upgrade of an existing protected Dev/Test
installation. It is not fresh enrollment and it does not authorize production
access or qualification execution.

## Immutable package and existing installation

- Review package: `{package_path}`
- Replacement plan identity: `{plan.get('plan_id')}`; verify the exact replacement package identity from `digests.json` before approval.
- Replacement source: commit `{plan['source_identity']['commit']}`, tree `{plan['source_identity']['tree']}`, branch `{plan['source_identity']['branch']}`.
- Repository: `{plan['source_identity']['repository']}`.
- Upgrade contract: `bundle/contracts/dev-storage/qtc-upgrade-contract.schema.json` and `upgrade-contract.json`.
- Fixed upgrade publisher: `/opt/pocketlab-qualification/bootstrap/publisher-upgrade/publisher/source/scripts/dev/lite/qualification_host_enrollment.py`.
- Fixed upgrade input: `/opt/pocketlab-qualification/bootstrap/publisher-upgrade/input`.
- Fixed transaction state: `/etc/pocketlab-lite/qtc-upgrade-state.json`.
- Existing Owner public-key pin: `/etc/pocketlab-lite/qtc-owner-approval.pub`.

The existing package, plan, source bundle, materialized source, enrollment state,
service identities, signer/C3/credential ledgers and authority epochs are
preserved by the transaction. The only permitted software transition is the
replacement package bound to this exact plan, bundle, source commit/tree and
upgrade contract. Rollback may restore the one preserved approved software
version only; it never rewinds security ledgers or keys.

If the fixed state is already `RECONCILIATION_REQUIRED`, the package must use
one of the explicit recovery bindings in the upgrade contract. The earlier
`QTC_POLICY_SIGNATURE_INVALID` checkpoint uses the forward-recovery binding.
The later `P4_ANCHOR_UNAVAILABLE` checkpoint is accepted only when the earlier
recovery lineage is present and the current effective package, plan, source,
policies, enrollment phases, authority and delegation bindings are read back
and included in the new authorization. A `QTC_SERVICE_START_FAILED` checkpoint
is accepted only when it is bound to the immediately preceding administrative
readback recovery and the fixed C3 ledger identity is read back as the exact
workspace continuity anchor. A later fixed-unit or readiness failure may be
recorded as mutable operational metadata only when that service-start lineage,
the effective package and preserved ledgers still match; it never replaces the
immutable recovery record and does not authorize an unknown retry. Other
failure codes, packages or states are rejected; the observed legacy
`'delegated_authority'` protocol-contract failure has its own one-time binding
that requires the current published/materialized transaction, completed
enrollment phases, current QL-I/QTC policies, preserved recovery checkpoint and
C3 workspace continuity. An old signed approval is never overwritten or reused.

The trusted-host model remains single-owner Dev/Test. It does not provide
strong independent-host assurance or protect against a malicious administrator.

## Human Owner action — one exact package-bound approval

The administrative publisher custody and its independent bootstrap readback
must already have been prepared by the supported administrative procedure. Do
not copy or execute Python from the mutable developer checkout. Do not place a
private key in the ordinary UID-1000 workspace, package, Git repository, logs,
reports or chat. A same-UID mode-0700 directory is not exclusive protection
from another process running as that UID.

For the known interrupted-upgrade checkpoint, the administrator first places
the exact reviewed package at the fixed pending path from the upgrade contract
and establishes the fixed candidate publisher source from that package using
the independently verified root-controlled bootstrap procedure. The candidate
entrypoint is fixed by the contract and is not caller-selectable. The
candidate then runs the protected `refresh-upgrade-bootstrap` command. That command
verifies the pending package, preserves the failed package, signed manifest
and publisher under the fixed history root, then installs the new publisher
source. It has no caller-selected destination and does not sign or publish.
Expected status: `UPGRADE_BOOTSTRAP_REFRESHED` (or exact reuse). Any
`QTC_UPGRADE_BOOTSTRAP_RECONCILIATION_REQUIRED` or custody conflict is a
stop-and-preserve condition.

Run the following block personally through the existing administrative
authentication context. It prints only sanitized pass/fail labels:

```bash
set -euo pipefail

PACKAGE_DIR={package_path}
OWNER_WORKSPACE=/root/pocketlab-lite-owner-approval-7943a802
OWNER_PRIVATE_KEY="$OWNER_WORKSPACE/qtc-owner-approval.key"
OWNER_PUBLIC_KEY="$OWNER_WORKSPACE/qtc-owner-approval.pub"
OWNER_PIN=/etc/pocketlab-lite/qtc-owner-approval.pub
UPGRADE_ENTRYPOINT=/opt/pocketlab-qualification/bootstrap/publisher-upgrade/publisher/source/scripts/dev/lite/qualification_host_enrollment.py
PACKAGE_ID=$(/usr/bin/python3 -I -S - "$PACKAGE_DIR/digests.json" <<'PY'
import json
import sys
from pathlib import Path
value = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
print(value["package_identity"])
PY
)

sudo -v
sudo test -f "$OWNER_PRIVATE_KEY"
sudo test -f "$OWNER_PUBLIC_KEY"
sudo test -f "$UPGRADE_ENTRYPOINT"
sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -I "$OWNER_PRIVATE_KEY" "$OWNER_PUBLIC_KEY" "$OWNER_PIN" <<'PY'
from pathlib import Path
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
private_path, public_path, pin_path = map(Path, sys.argv[1:])
private = private_path.read_bytes()
public = public_path.read_text(encoding="ascii").strip()
pinned = pin_path.read_text(encoding="ascii").strip()
derived = Ed25519PrivateKey.from_private_bytes(private).public_key().public_bytes(
    Encoding.Raw, PublicFormat.Raw).hex()
if derived != public or public != pinned:
    raise SystemExit("OWNER_KEY_CORRESPONDENCE=FAIL")
print("OWNER_KEY_CORRESPONDENCE=PASS")
PY

sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 "$UPGRADE_ENTRYPOINT" authorize-upgrade \
  --expected-package-digest "$PACKAGE_ID" \
  --owner-public-key "$OWNER_PUBLIC_KEY" \
  --private-key "$OWNER_PRIVATE_KEY" --json
```

Expected result: JSON `status` is `OWNER_UPGRADE_AUTHORIZATION_PREPARED` on a
new authorization, or `OWNER_UPGRADE_AUTHORIZATION_REUSED` when the exact
signed manifest is already present and validates for this continuation,
`protected_publication` is `NOT_PERFORMED`, `enrollment` is `NOT_EXECUTED`,
`production_access` is `false`, and `qualification_execution` is `not_started`.
The signed manifest is written only to the fixed root-owned upgrade input path.

If the command exits nonzero, reports an expiry, key-continuity failure,
package-identity failure, custody failure or any `QTC_*` error, stop. Preserve
the package, key, manifest and protected state; do not edit JSON, generate a new
key, retry with a different package, or remove a transaction.

## Administrative continuation after the valid Owner result

After the exact `OWNER_UPGRADE_AUTHORIZATION_PREPARED` result is available, the
authorized administrator may run these fixed, no-caller-input operations in
order:

```bash
set -euo pipefail
UPGRADE_ENTRYPOINT=/opt/pocketlab-qualification/bootstrap/publisher-upgrade/publisher/source/scripts/dev/lite/qualification_host_enrollment.py
PACKAGE_ID=<the-package-identity-printed-above>

sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 "$UPGRADE_ENTRYPOINT" upgrade-approved-package \
  --expected-package-digest "$PACKAGE_ID" --json

sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 "$UPGRADE_ENTRYPOINT" materialize-staged-source --json

sudo /opt/pocketlab-qualification/bootstrap/qli-enroll

sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 "$UPGRADE_ENTRYPOINT" status --json
```

Expected statuses are, in order, `UPGRADE_PUBLICATION_PUBLISHED` (or exact
`UPGRADE_PUBLICATION_REUSED`), `SOURCE_MATERIALIZED` (or exact reuse), then
sanitized `ENROLLED` with the replacement plan id. The readback must retain
`production_access: false` and `qualification_execution: not_started`.

Stop immediately on `QTC_UPGRADE_RECONCILIATION_REQUIRED`,
`QTC_ACTIVE_TRANSACTION`, `QTC_PUBLICATION_NOT_READY`, a mixed-state readback,
an unexpected source commit/tree, or any nonzero command. Preserve all durable
artifacts and provide the complete sanitized JSON and exit status to Codex.
Do not run `rollback-upgrade` after enrollment reconciliation has started; use
the supported reconciliation path. Before materialization or enrollment, an
administrator may use the fixed transaction id with `rollback-upgrade` only
when the upgrade state explicitly permits the preserved-version rollback.

## Bounded P5 qualification after upgrade convergence

After the replacement is enrolled and protected status is `ENROLLED`,
qualification remains a separate authorization boundary. Run the fixed
preparation command as the executor; it reuses the current enrolled source,
policies and trusted bundle, obtains delegated candidate eligibility and
creates one fresh run-bound containment observation:

~~~bash
task lite:dev:qualification:p5:prepare
~~~

Expected status is `P5_QUALIFICATION_PREPARED` with
`production_access: false` and `qualification_execution: not_started`.
Then have the human Owner approve that exact pending run using the protected
source helper, never mutable developer Python as root:

~~~bash
set -euo pipefail
P5_SOURCE=/opt/pocketlab-qualification/bootstrap/source
OWNER_WORKSPACE=/root/pocketlab-lite-owner-approval-{str(plan.get('plan_id') or '')[:16]}
sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C \
  PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -B \
  "$P5_SOURCE/scripts/dev/lite/qualification_p5_authorization.py" authorize \
  --owner-public-key "$OWNER_WORKSPACE/qtc-owner-approval.pub" \
  --private-key "$OWNER_WORKSPACE/qtc-owner-approval.key" --json
~~~

Accept only `P5_QUALIFICATION_AUTHORIZATION_PREPARED` or exact
`P5_QUALIFICATION_AUTHORIZATION_REUSED`. After that exact authorization,
execute `task lite:dev:qualification:p5:qualify`. A failed lane is preserved
as a receipt and may be resumed only with
`task lite:dev:qualification:p5:resume`; passed lanes are reused. The fixed
runner never changes the enrolled source, trust policy, C3 checkpoint,
candidate record or production boundary.
"""


def _owner_procedure(plan: dict, package_name: str) -> str:
    """Render the procedure matching the package's actual lifecycle intent."""
    purpose = (plan.get("scope") or {}).get("purpose")
    if purpose == "qtc-stage-zero-enrollment":
        return _fresh_owner_procedure(plan, package_name)
    return _upgrade_owner_procedure(plan, package_name)


def prepare_review_package(root: Path, destination: Path,
                           *, existing_host_upgrade: bool = False) -> dict:
    """Generate the complete unprivileged Owner-review artifact set."""
    root = root.expanduser().resolve(strict=True)
    _safe_workspace(root)
    if existing_host_upgrade and os.geteuid() != PUBLISHER_OWNER:
        raise EnrollmentError("QTC_UPGRADE_PACKAGE_ADMINISTRATOR_REQUIRED")
    target = _review_destination(root, destination)
    target.mkdir(mode=0o700)
    bundle_root = target / "bundle"
    bundle_root.mkdir(mode=0o700)
    source_bundle = target / SOURCE_MATERIALIZATION_RELATIVE
    source_bundle.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    plan = (_upgrade_plan_body(root, source_materialization_output=source_bundle)
            if existing_host_upgrade
            else _plan_body(root, source_materialization_output=source_bundle))
    staging = _staging_manifest(plan)
    for relative in qtc.REQUIRED_BUNDLE_FILES:
        source = root / relative
        if source.is_symlink() or not source.is_file():
            raise EnrollmentError("QTC_REVIEW_PACKAGE_SOURCE_INVALID:" + relative)
        output = bundle_root / relative
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(source, output, follow_symlinks=False)
        os.chmod(output, 0o600)
    materialization = plan["bundle"]["source_materialization"]
    if not source_bundle.exists() and not source_bundle.is_symlink():
        actual_materialization = _git_bundle(root, source_bundle)
        if actual_materialization != materialization:
            raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_CHANGED")
    try:
        info = source_bundle.lstat()
    except OSError as exc:
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_INVALID") from exc
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_size != materialization["size"]
            or _file_digest(source_bundle) != materialization["sha256"]):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_CHANGED")
    bundle_manifest = {
        "schema_version": "pocketlab-lite.qtc-review-bundle/v1",
        "source_identity": plan["source_identity"],
        "file_digests": plan["bundle"]["file_digests"],
        "file_metadata": plan["bundle"]["file_metadata"],
        "dependency_provenance": plan["bundle"]["dependency_provenance"],
        "native_prerequisites": plan["bundle"]["native_prerequisites"],
        "source_materialization": plan["bundle"]["source_materialization"],
        "bundle_digest": p.digest(plan["bundle"]),
        "dependencies": plan["bundle"]["dependencies"],
        "interpreter": plan["bundle"]["interpreter"],
        "architecture": plan["bundle"]["architecture"],
        "entrypoints": plan["bundle"]["entrypoints"],
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }
    package_manifest = {
        "schema_version": "pocketlab-lite.qtc-review-package/v1",
        "review_status": "PREPARED FOR INDEPENDENT REVIEW — NOT AN AUTHORIZATION TO EXECUTE",
        "plan_id": plan["plan_id"],
        "plan_digest": _plan_digest(plan),
        "source_identity": plan["source_identity"],
        "bundle_digest": p.digest(plan["bundle"]),
        "staging_manifest_digest": p.digest(staging),
        "required_bundle_files": list(qtc.REQUIRED_BUNDLE_FILES),
        "file_digests": plan["bundle"]["file_digests"],
        "dependencies": plan["bundle"]["dependencies"],
        "dependency_provenance": plan["bundle"]["dependency_provenance"],
        "native_prerequisites": plan["bundle"]["native_prerequisites"],
        "source_materialization": plan["bundle"]["source_materialization"],
        "file_metadata": plan["bundle"]["file_metadata"],
        "interpreter": plan["bundle"]["interpreter"],
        "architecture": plan["bundle"]["architecture"],
        "protected_destinations": staging["protected_destinations"],
        "publication_contract": staging["publication_contract"],
        "upgrade_contract": _upgrade_contract(),
        "invocation": OWNER_INVOCATION,
        "permitted_effects": staging["permitted_effects"],
        "denied_effects": staging["denied_effects"],
        "rollback": staging["rollback"],
        "owner_authorization": staging["owner_approval"],
        "private_material": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }
    dependency_inventory = {
        "schema_version": "pocketlab-lite.qtc-dependency-inventory/v1",
        "dependencies": plan["bundle"]["dependencies"],
        "dependency_provenance": plan["bundle"]["dependency_provenance"],
        "native_prerequisites": plan["bundle"]["native_prerequisites"],
        "source_materialization": plan["bundle"]["source_materialization"],
        "file_metadata": plan["bundle"]["file_metadata"],
        "interpreter": plan["bundle"]["interpreter"],
        "architecture": plan["bundle"]["architecture"],
        "bundle_supply": "the exact files under bundle/ are supplied by this reviewed package",
        "operating_system_supply": [
            "/usr/bin/python3 and its standard library",
            "native Git, systemd, nftables and cgroup v2 facilities required by protected Owner staging",
        ],
        "production_access": False,
        "sanitized": True,
    }
    _write_json(target / "proposed-plan.json", plan, owner=os.geteuid(), mode=0o600)
    _write_json(target / "proposed-staging-manifest.json", staging,
                owner=os.geteuid(), mode=0o600)
    _write_json(target / "owner-approval-template.json", staging["owner_approval"],
                owner=os.geteuid(), mode=0o600)
    _write_json(target / "bundle-manifest.json", bundle_manifest,
                owner=os.geteuid(), mode=0o600)
    _write_json(target / "dependency-inventory.json", dependency_inventory,
                owner=os.geteuid(), mode=0o600)
    _write_json(target / "package-manifest.json", package_manifest,
                owner=os.geteuid(), mode=0o600)
    _write_json(target / "upgrade-contract.json", _upgrade_contract(),
                owner=os.geteuid(), mode=0o600)
    _write_bytes(target / "owner-procedure.md",
                 _owner_procedure(plan, str(target)).encode("utf-8"))
    artifact_paths = list(REVIEW_ARTIFACTS)
    artifact_digests = {relative: _file_digest(target / relative) for relative in artifact_paths}
    package_ancestor_owners = ()
    if existing_host_upgrade:
        package_ancestor_owners = (plan["first_enrollment"]["executor_uid"],)
    package_identity = _review_package_identity(
        target, ancestor_owners=package_ancestor_owners)
    artifact_digests.update({
        "package_identity": package_identity,
        "plan_digest": _plan_digest(plan),
        "bundle_digest": p.digest(plan["bundle"]),
        "staging_manifest_digest": p.digest(staging),
        "manifest_digest": staging["owner_approval"]["manifest_digest"],
    })
    _write_json(target / "digests.json", {
        "schema_version": "pocketlab-lite.qtc-review-digests/v1",
        "artifacts": artifact_digests,
        "package_identity": package_identity,
        "package_identity_schema": REVIEW_PACKAGE_DIGEST_VERSION,
        "bundle_files": plan["bundle"]["file_digests"],
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }, owner=os.geteuid(), mode=0o600)
    return with_guidance({
        "status": "REVIEW_PACKAGE_PREPARED",
        "package_path": str(target),
        "plan_id": plan["plan_id"],
        "plan_digest": _plan_digest(plan),
        "bundle_digest": p.digest(plan["bundle"]),
        "staging_manifest_digest": p.digest(staging),
        "package_identity": package_identity,
        "owner_authorization": "OWNER_AUTHORIZATION_REQUIRED",
        "production_access": False,
        "qualification_execution": "not_started",
        "reason_codes": ["INDEPENDENT_REVIEW_REQUIRED", "OWNER_AUTHORIZATION_REQUIRED"],
        "sanitized": True,
    })


def prepare_upgrade_review_package(root: Path, destination: Path) -> dict:
    """Generate one source-owned package for an occupied protected host."""
    return prepare_review_package(root, destination, existing_host_upgrade=True)


def _historical_admin_upgrade_contract() -> dict:
    """Return the exact contract used by the prior approved package."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["trigger_reason_codes"] = [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
    ]
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] in {
            UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
            UPGRADE_RECOVERY_ADMIN_READ_MODE,
        }
    ]
    contract["recovery"] = recovery
    return contract


def _historical_service_start_upgrade_contract() -> dict:
    """Return the exact contract used before operational retry metadata."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["trigger_reason_codes"] = [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
        "QTC_SERVICE_START_FAILED",
    ]
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] in {
            UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
            UPGRADE_RECOVERY_ADMIN_READ_MODE,
            UPGRADE_RECOVERY_SERVICE_START_MODE,
        }
    ]
    recovery["required_bindings"] = [
        item for item in recovery["required_bindings"]
        if item not in {"operational_failure", "attempt_history"}
    ]
    contract["recovery"] = recovery
    return contract


def _historical_operational_upgrade_contract() -> dict:
    """Return the prior contract before P4 operational retry admission."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["trigger_reason_codes"] = [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
        "QTC_SERVICE_START_FAILED",
    ]
    historical_modes = []
    for item in recovery["supported_modes"]:
        if item["mode"] == UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE:
            continue
        if item["mode"] != UPGRADE_RECOVERY_OPERATIONAL_MODE:
            historical_modes.append(item)
            continue
        historical_item = dict(item)
        historical_item["trigger_reason_codes"] = [
            "QTC_SERVICE_NOT_ACTIVE:<fixed-unit>",
            "QTC_SERVICE_ENDPOINT_NOT_READY:<fixed-role>",
            "QTC_SERVICE_PROTOCOL_READBACK_UNPROVED",
        ]
        historical_modes.append(historical_item)
    recovery["supported_modes"] = historical_modes
    contract["recovery"] = recovery
    return contract


def _historical_pre_sleep_operational_upgrade_contract() -> dict:
    """Return the contract issued before the sleep-readiness recovery addition."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["trigger_reason_codes"] = [
        reason for reason in recovery["trigger_reason_codes"]
        if reason != "QTC_SLEEP_UNAVAILABLE"
    ]
    supported_modes = []
    for item in recovery["supported_modes"]:
        historical_item = dict(item)
        if item["mode"] == UPGRADE_RECOVERY_OPERATIONAL_MODE:
            historical_item["trigger_reason_codes"] = [
                reason for reason in item["trigger_reason_codes"]
                if reason != "QTC_SLEEP_UNAVAILABLE"
            ]
        supported_modes.append(historical_item)
    recovery["supported_modes"] = supported_modes
    contract["recovery"] = recovery
    return contract


def _historical_pre_source_contract_upgrade_contract() -> dict:
    """Return the contract preserved by the source-contract predecessor."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["trigger_reason_codes"] = [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
        "QTC_SERVICE_START_FAILED",
    ]
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] != UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
    ]
    contract["recovery"] = recovery
    return contract


def _historical_unit_transition_upgrade_contract() -> dict:
    """Return the contract preserved before legacy unit-transition recovery."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] != UPGRADE_RECOVERY_UNIT_TRANSITION_MODE
    ]
    contract["recovery"] = recovery
    return contract


def _historical_pre_checkout_conflict_upgrade_contract() -> dict:
    """Return the contract issued before checkout-conflict recovery existed."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] != UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE
    ]
    contract["recovery"] = recovery
    return contract


def _historical_pre_containment_invocation_upgrade_contract() -> dict:
    """Return the contract issued before containment-invocation recovery existed."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["trigger_reason_codes"] = [
        reason for reason in recovery["trigger_reason_codes"]
        if reason not in {
            CONTAINMENT_INVOCATION_FAILURE_CODE,
            CONTAINMENT_BINDING_FAILURE_CODE,
        }
    ]
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] not in {
            UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
            UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
        }
    ]
    contract["recovery"] = recovery
    return contract


def _historical_pre_containment_binding_upgrade_contract() -> dict:
    """Return the contract preserved before cgroup-binding recovery existed."""
    contract = _upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["trigger_reason_codes"] = [
        reason for reason in recovery["trigger_reason_codes"]
        if reason != CONTAINMENT_BINDING_FAILURE_CODE
    ]
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] != UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE
    ]
    recovery["required_bindings"] = [
        item for item in recovery["required_bindings"]
        if item not in {
            "effective_cgroup_identity", "observed_cgroup_identity", "cgroup_path",
        }
    ]
    contract["recovery"] = recovery
    return contract


def _legacy_upgrade_contract() -> dict:
    """Return the exact pre-admin-readback contract for preserved history."""
    contract = _historical_admin_upgrade_contract()
    recovery = dict(contract["recovery"])
    recovery["required_bindings"] = [
        "failed_transaction_id", "failed_package_identity", "failed_plan_id",
        "failed_plan_digest", "failed_bundle_digest", "failed_source_commit",
        "failed_source_tree", "failed_reason_codes", "completed_effects",
        "effective_publication_transaction_id", "effective_qli_policy_digest",
        "effective_qtc_policy_digest", "enrollment_status",
    ]
    recovery["trigger_reason_codes"] = ["QTC_POLICY_SIGNATURE_INVALID"]
    recovery.pop("supported_modes", None)
    contract["recovery"] = recovery
    return contract


def _without_containment_invocation_recovery(contract: dict) -> dict:
    """Normalize a historical contract before the bounded recovery was added."""
    normalized = p.decode(p.canonical(contract))
    recovery = normalized.get("recovery")
    if not isinstance(recovery, dict):
        return normalized
    recovery["trigger_reason_codes"] = [
        reason for reason in recovery.get("trigger_reason_codes", [])
        if reason != CONTAINMENT_INVOCATION_FAILURE_CODE
    ]
    recovery["supported_modes"] = [
        item for item in recovery.get("supported_modes", [])
        if item.get("mode") != UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE
    ]
    normalized["recovery"] = recovery
    return normalized


def _upgrade_contract_compatible(value: object, *, allow_historical: bool) -> bool:
    """Accept current contracts, or one exact contract from preserved history."""
    if value == _upgrade_contract():
        return True
    if not allow_historical:
        return False
    historical = (
        _historical_pre_source_contract_upgrade_contract(),
        _historical_operational_upgrade_contract(),
        _historical_pre_sleep_operational_upgrade_contract(),
        _historical_service_start_upgrade_contract(),
        _historical_admin_upgrade_contract(), _legacy_upgrade_contract(),
        _historical_unit_transition_upgrade_contract(),
        _historical_pre_checkout_conflict_upgrade_contract(),
        _historical_pre_containment_invocation_upgrade_contract(),
        _historical_pre_containment_binding_upgrade_contract(),
    )
    return value in historical or (
        isinstance(value, dict)
        and _without_containment_invocation_recovery(value)
        in tuple(_without_containment_invocation_recovery(item)
                 for item in historical)
    )


def _load_review_package(
    package: Path,
    *,
    snapshot: dict[str, _VerifiedFile] | None = None,
    allow_historical_upgrade_contract: bool = False,
) -> dict:
    snapshot = (_review_package_snapshot(package, require_digest=True)
                if snapshot is None else snapshot)

    def load_file(relative: str) -> dict:
        try:
            raw = snapshot[relative].data
            if raw is None:
                raise ValueError("large JSON artifact")
            value = p.decode(raw)
        except (KeyError, ValueError, TypeError) as exc:
            raise EnrollmentError("QTC_REVIEW_PACKAGE_INVALID:" + relative) from exc
        if not isinstance(value, dict):
            raise EnrollmentError("QTC_REVIEW_PACKAGE_INVALID:" + relative)
        return value

    plan = load_file("proposed-plan.json")
    bundle = plan.get("bundle") if isinstance(plan, dict) else None
    native_prerequisites = (bundle.get("native_prerequisites")
                            if isinstance(bundle, dict) else None)
    _require_current_native_prerequisites(native_prerequisites)
    template = load_file("proposed-staging-manifest.json")
    package_manifest = load_file("package-manifest.json")
    bundle_manifest = load_file("bundle-manifest.json")
    dependency_inventory = load_file("dependency-inventory.json")
    upgrade_contract = load_file("upgrade-contract.json")
    digests = load_file("digests.json")
    package_identity = _package_identity_from_snapshot(snapshot)
    expected_artifacts = {
        relative: snapshot[relative].sha256
        for relative in REVIEW_ARTIFACTS
    }
    expected_artifacts.update({
        "package_identity": package_identity,
        "plan_digest": _plan_digest(plan),
        "bundle_digest": p.digest(plan["bundle"]),
        "staging_manifest_digest": p.digest(template),
        "manifest_digest": (template.get("owner_approval") or {}).get("manifest_digest"),
    })
    if (package_manifest.get("plan_digest") != _plan_digest(plan)
            or package_manifest.get("staging_manifest_digest") != p.digest(template)
            or package_manifest.get("bundle_digest") != p.digest(plan.get("bundle"))
            or bundle_manifest.get("bundle_digest") != p.digest(plan.get("bundle"))
            or bundle_manifest.get("file_digests") != plan.get("bundle", {}).get("file_digests")
            or bundle_manifest.get("file_metadata") != plan.get("bundle", {}).get("file_metadata")
            or bundle_manifest.get("dependencies") != plan.get("bundle", {}).get("dependencies")
            or bundle_manifest.get("dependency_provenance") != plan.get("bundle", {}).get("dependency_provenance")
            or bundle_manifest.get("native_prerequisites") != plan.get("bundle", {}).get("native_prerequisites")
            or bundle_manifest.get("source_materialization") != plan.get("bundle", {}).get("source_materialization")
            or bundle_manifest.get("interpreter") != plan.get("bundle", {}).get("interpreter")
            or bundle_manifest.get("architecture") != plan.get("bundle", {}).get("architecture")
            or dependency_inventory.get("dependencies") != plan.get("bundle", {}).get("dependencies")
            or dependency_inventory.get("dependency_provenance") != plan.get("bundle", {}).get("dependency_provenance")
            or dependency_inventory.get("native_prerequisites") != plan.get("bundle", {}).get("native_prerequisites")
            or dependency_inventory.get("source_materialization") != plan.get("bundle", {}).get("source_materialization")
            or dependency_inventory.get("file_metadata") != plan.get("bundle", {}).get("file_metadata")
            or dependency_inventory.get("interpreter") != plan.get("bundle", {}).get("interpreter")
            or dependency_inventory.get("architecture") != plan.get("bundle", {}).get("architecture")
            or package_manifest.get("file_digests") != plan.get("bundle", {}).get("file_digests")
            or package_manifest.get("file_metadata") != plan.get("bundle", {}).get("file_metadata")
            or package_manifest.get("dependency_provenance") != plan.get("bundle", {}).get("dependency_provenance")
            or package_manifest.get("native_prerequisites") != plan.get("bundle", {}).get("native_prerequisites")
            or package_manifest.get("source_materialization") != plan.get("bundle", {}).get("source_materialization")
            or package_manifest.get("publication_contract") != template.get("publication_contract")
            or package_manifest.get("upgrade_contract") != upgrade_contract
            or not _upgrade_contract_compatible(
                upgrade_contract, allow_historical=allow_historical_upgrade_contract)
            or set(digests) != {
                "schema_version", "artifacts", "package_identity",
                "package_identity_schema", "bundle_files", "production_access",
                "qualification_execution", "sanitized",
            }
            or digests.get("schema_version") != "pocketlab-lite.qtc-review-digests/v1"
            or digests.get("artifacts") != expected_artifacts
            or digests.get("package_identity") != package_identity
            or digests.get("package_identity_schema") != REVIEW_PACKAGE_DIGEST_VERSION
            or digests.get("bundle_files") != plan.get("bundle", {}).get("file_digests")
            or digests.get("production_access") is not False
            or digests.get("qualification_execution") != "not_started"
            or digests.get("sanitized") is not True):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_BINDING_INVALID")
    for relative, expected in plan.get("bundle", {}).get("file_digests", {}).items():
        observed = snapshot.get("bundle/" + relative)
        if observed is None or observed.sha256 != expected:
            raise EnrollmentError("QTC_REVIEW_PACKAGE_BUNDLE_INVALID:" + relative)
    materialization = snapshot.get(SOURCE_MATERIALIZATION_RELATIVE)
    expected_materialization = plan.get("bundle", {}).get("source_materialization")
    if (not isinstance(expected_materialization, dict) or materialization is None
            or materialization.size != expected_materialization.get("size")
            or materialization.sha256 != expected_materialization.get("sha256")):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_SOURCE_MATERIALIZATION_INVALID")
    return {"plan": plan, "template": template,
            "package_manifest": package_manifest, "upgrade_contract": upgrade_contract}


def _require_current_native_prerequisites(value: object) -> None:
    try:
        qtc._validate_native_prerequisites(value, require_verified=True)
    except qtc.QTCError as exc:
        raise EnrollmentError(str(exc)) from exc
    if value != qtc._native_prerequisites():
        raise EnrollmentError("QTC_NATIVE_PREREQUISITE_CHANGED")


def authorize_review(package: Path, expected_package_digest: str,
                     owner_public_key: Path, private_key: Path, output: Path) -> dict:
    """Sign one exact review template without staging or touching protected state."""
    package = package.expanduser()
    if not package.is_absolute() or package.is_symlink() or not package.is_dir():
        raise EnrollmentError("QTC_REVIEW_PACKAGE_INVALID")
    _check_ancestor_custody(package, os.geteuid())
    snapshot = _review_package_snapshot(package, require_digest=True)
    output = output.expanduser()
    if (not output.is_absolute() or output.exists() or output.is_symlink()
            or not output.parent.is_dir() or output.parent.is_symlink()):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_DESTINATION_INVALID")
    _check_ancestor_custody(output.parent, os.geteuid())
    parent = output.parent
    output = parent / output.name
    if any(output == path or output.is_relative_to(path)
           for path in (qtc.TRUST_ROOT, qtc.STATE_ROOT, Path("/etc/pocketlab-lite"),
                        Path("/var/lib/pocketlab-qualification"), Path("/run/pocketlab-qualification"))):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_DESTINATION_INVALID")
    if (not isinstance(expected_package_digest, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", expected_package_digest)
            or expected_package_digest != _package_identity_from_snapshot(snapshot)):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    package_values = _load_review_package(package, snapshot=snapshot)
    template = package_values["template"]
    if (not isinstance(template, dict) or template.get("owner_reviewed") is not False
            or not isinstance(template.get("owner_approval"), dict)):
        raise EnrollmentError("QTC_OWNER_APPROVAL_TEMPLATE_INVALID")
    approval = dict(template["owner_approval"])
    unsigned = {key: value for key, value in template.items() if key != "owner_approval"}
    unsigned["owner_reviewed"] = False
    if (approval.get("status") != "OWNER_AUTHORIZATION_REQUIRED"
            or approval.get("manifest_digest") != p.digest(unsigned)
            or approval.get("plan_id") != template.get("plan_id")
            or approval.get("transaction_id") != template.get("plan_id")
            or approval.get("review_package_identity") != ""):
        raise EnrollmentError("QTC_OWNER_APPROVAL_TEMPLATE_INVALID")
    try:
        public_path = owner_public_key.expanduser()
        private_path = private_key.expanduser()
        if (not public_path.is_absolute() or public_path.is_symlink()
                or not public_path.is_file() or not private_path.is_absolute()
                or private_path.is_symlink() or not private_path.is_file()
                or public_path == private_path):
            raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
        _check_ancestor_custody(public_path.parent, os.geteuid())
        _check_ancestor_custody(private_path.parent, os.geteuid())
        public_info = public_path.lstat()
        private_info = private_path.lstat()
        for path, info in ((public_path, public_info), (private_path, private_info)):
            if (info.st_uid != os.geteuid() or not stat.S_ISREG(info.st_mode)
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
                raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
        if stat.S_IMODE(private_info.st_mode) != 0o600:
            raise EnrollmentError("QTC_OWNER_APPROVAL_PRIVATE_KEY_CUSTODY_INVALID")
        public_snapshot = _read_verified_file(
            public_path, owner=os.geteuid(), code="QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
        private_snapshot = _read_verified_file(
            private_path, owner=os.geteuid(), private=True,
            code="QTC_OWNER_APPROVAL_PRIVATE_KEY_CUSTODY_INVALID")
        if public_snapshot.data is None or private_snapshot.data is None:
            raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
        public_key = public_snapshot.data.decode("ascii").strip()
        raw = private_snapshot.data
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        key = Ed25519PrivateKey.from_private_bytes(raw)
        derived = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    except EnrollmentError:
        raise
    except (OSError, UnicodeError, ImportError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_OWNER_APPROVAL_PRIVATE_KEY_INVALID") from exc
    if not qtc._hex(public_key, 64) or derived != public_key:
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_MISMATCH")
    now = datetime.now(timezone.utc)
    expires = now + timedelta(seconds=OWNER_APPROVAL_MAX_LIFETIME_SECONDS)
    approval.update({"status": "OWNER_APPROVED", "approved_at": _utc(now),
                     "expires_at": _utc(expires), "public_key": public_key,
                     "review_package_identity": expected_package_digest,
                     "signature": ""})
    approval["signature"] = base64.urlsafe_b64encode(
        key.sign(p.canonical(qtc._signed_body(approval)))).decode("ascii").rstrip("=")
    authorized = dict(unsigned)
    authorized["owner_reviewed"] = True
    authorized["owner_approval"] = approval
    _write_json_exclusive(output, authorized, owner=os.geteuid(), mode=0o600)
    return with_guidance({
        "status": "OWNER_APPROVAL_PREPARED",
        "output_path": str(output),
        "plan_id": template["plan_id"],
        "package_identity": expected_package_digest,
        "manifest_digest": approval["manifest_digest"],
        "expires_at": approval["expires_at"],
        "protected_staging": "NOT_PERFORMED",
        "enrollment": "NOT_EXECUTED",
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    })


def _read_owner_signing_key(public_path: Path, private_path: Path, *, owner: int):
    public_path = public_path.expanduser()
    private_path = private_path.expanduser()
    if (not public_path.is_absolute() or public_path.is_symlink()
            or not private_path.is_absolute() or private_path.is_symlink()
            or public_path == private_path):
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
    for path in (public_path, private_path):
        if not path.is_file():
            raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
        _check_ancestor_custody(path.parent, owner)
        info = path.lstat()
        if (info.st_uid != owner or not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
            raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
    if stat.S_IMODE(private_path.stat().st_mode) != 0o600:
        raise EnrollmentError("QTC_OWNER_APPROVAL_PRIVATE_KEY_CUSTODY_INVALID")
    try:
        public_key = public_path.read_text(encoding="ascii").strip()
        raw = private_path.read_bytes()
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        key = Ed25519PrivateKey.from_private_bytes(raw)
        derived = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    except (OSError, UnicodeError, ImportError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_OWNER_APPROVAL_PRIVATE_KEY_INVALID") from exc
    if not qtc._hex(public_key, 64) or derived != public_key:
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_MISMATCH")
    return key, public_key


def _read_owner_public_key(public_path: Path, *, owner: int) -> str:
    """Read only the public half when an existing approval is being reused."""
    public_path = public_path.expanduser()
    if (not public_path.is_absolute() or public_path.is_symlink()
            or not public_path.is_file()):
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
    _check_ancestor_custody(public_path.parent, owner)
    info = public_path.lstat()
    if (info.st_uid != owner or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
    try:
        public_key = public_path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError) as exc:
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID") from exc
    if not qtc._hex(public_key, 64):
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_INVALID")
    return public_key


def _upgrade_replacement_binding(plan: dict, package_identity: str,
                                 contract: dict) -> dict:
    source = plan["source_identity"]
    materialization = plan["bundle"]["source_materialization"]
    return {
        "package_identity": package_identity,
        "plan_id": plan["plan_id"],
        "plan_digest": _plan_digest(plan),
        "bundle_digest": p.digest(plan["bundle"]),
        "source_bundle_digest": materialization["sha256"],
        "source_commit": source["commit"],
        "source_tree": source["tree"],
        "entrypoint_digest": plan["bundle"]["file_digests"].get(
            "scripts/dev/lite/qli-enroll"),
        "upgrade_contract_digest": p.digest(contract),
    }


def _upgrade_authorization_descriptor(plan: dict, package_identity: str,
                                      previous: dict, contract: dict,
                                      recovery: dict | None = None) -> dict:
    authorization_mode = ("protected-software-upgrade-recovery"
                          if recovery is not None else "protected-software-upgrade")
    return {
        "schema_version": UPGRADE_APPROVAL_SCHEMA,
        "authorization_mode": authorization_mode,
        "transaction_id": plan["plan_id"],
        "status": "OWNER_APPROVED",
        "package_identity": package_identity,
        "previous": previous,
        "replacement": _upgrade_replacement_binding(plan, package_identity, contract),
        "recovery": recovery,
        "upgrade_contract_digest": p.digest(contract),
        "permitted_effects": contract["permitted_effects"],
        "denied_effects": contract["denied_effects"],
        "rollback": contract["rollback"],
        "owner_key_id": OWNER_APPROVAL_KEY_ID,
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }


def _validate_upgrade_authorization(value: object, *, plan: dict,
                                    package_identity: str, previous: dict,
                                    contract: dict, public_key: str,
                                    recovery: dict | None = None) -> dict:
    keys = {
        "schema_version", "authorization_mode", "transaction_id", "status",
        "package_identity", "previous", "replacement", "upgrade_contract_digest",
        "recovery",
        "permitted_effects", "denied_effects", "rollback", "owner_key_id",
        "production_access", "qualification_execution", "sanitized",
    }
    if not isinstance(value, dict) or set(value) != keys:
        raise EnrollmentError("QTC_UPGRADE_AUTHORIZATION_INVALID")
    expected_replacement = _upgrade_replacement_binding(plan, package_identity, contract)
    authorization_mode = ("protected-software-upgrade-recovery"
                          if recovery is not None else "protected-software-upgrade")
    if (
        value["schema_version"] != UPGRADE_APPROVAL_SCHEMA
        or value["authorization_mode"] != authorization_mode
        or value["transaction_id"] != plan["plan_id"]
        or value["status"] != "OWNER_APPROVED"
        or value["package_identity"] != package_identity
        or value["previous"] != previous
        or value["replacement"] != expected_replacement
        or value["recovery"] != recovery
        or value["upgrade_contract_digest"] != p.digest(contract)
        or value["permitted_effects"] != contract["permitted_effects"]
        or value["denied_effects"] != contract["denied_effects"]
        or value["rollback"] != contract["rollback"]
        or value["owner_key_id"] != OWNER_APPROVAL_KEY_ID
        or value["production_access"] is not False
        or value["qualification_execution"] != "not_started"
        or value["sanitized"] is not True
    ):
        raise EnrollmentError("QTC_UPGRADE_AUTHORIZATION_BINDING_INVALID")
    return value


def authorize_upgrade(expected_package_digest: str, owner_public_key: Path,
                      private_key: Path) -> dict:
    """Create the one explicit signature that authorizes an occupied-host upgrade."""
    _require_upgrade_publisher_context()
    if os.geteuid() != PUBLISHER_OWNER:
        raise EnrollmentError("QTC_OWNER_ADMINISTRATOR_REQUIRED")
    if (not isinstance(expected_package_digest, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", expected_package_digest)):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    _fixed_directory(UPGRADE_INPUT_ROOT)
    snapshot = _review_package_snapshot(UPGRADE_INPUT_PACKAGE, require_digest=True,
                                        owner=PUBLISHER_OWNER)
    if _package_identity_from_snapshot(snapshot) != expected_package_digest:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    package_values = _load_review_package(UPGRADE_INPUT_PACKAGE, snapshot=snapshot)
    contract = package_values["upgrade_contract"]
    upgrade_state = _upgrade_state_read()
    same_package_replay = (
        isinstance(upgrade_state, dict)
        and upgrade_state.get("status") == "RECONCILIATION_REQUIRED"
        and upgrade_state.get("replacement", {}).get("package_identity")
        == expected_package_digest
        and upgrade_state.get("replacement", {}).get("plan_id")
        == package_values["plan"].get("plan_id")
    )
    if (package_values["plan"].get("scope", {}).get("purpose")
            == FRESH_ENROLLMENT_PURPOSE and not same_package_replay):
        raise EnrollmentError("QTC_UPGRADE_PACKAGE_PURPOSE_INVALID")
    if (upgrade_state is not None
            and upgrade_state.get("status") == "RECONCILIATION_REQUIRED"):
        checkpoint_kind = None if same_package_replay else _recovery_checkpoint_kind(upgrade_state)
        if same_package_replay:
            previous, _details = _historical_upgrade_binding_for_retry(
                package_values["plan"], expected_package_digest, upgrade_state)
            _details["recovery"] = upgrade_state.get("recovery")
        elif checkpoint_kind == UPGRADE_RECOVERY_ADMIN_READ_MODE:
            previous, _details = _administrative_readback_recovery_binding(
                package_values["plan"], expected_package_digest, upgrade_state)
        elif checkpoint_kind in {
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
        }:
            if (checkpoint_kind == UPGRADE_RECOVERY_OPERATIONAL_MODE
                    and _legacy_qtc_sleep_retry_state_is_bound(upgrade_state)):
                previous, _details = _qtc_sleep_recovery_binding(
                    package_values["plan"], expected_package_digest, upgrade_state)
            else:
                previous, _details = _service_start_recovery_binding(
                    package_values["plan"], expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE:
            previous, _details = _source_contract_recovery_binding(
                package_values["plan"], expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_UNIT_TRANSITION_MODE:
            previous, _details = _unit_transition_recovery_binding(
                package_values["plan"], expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE:
            previous, _details = _checkout_conflict_recovery_binding(
                package_values["plan"], expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE:
            previous, _details = _containment_invocation_recovery_binding(
                package_values["plan"], expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE:
            previous, _details = _containment_binding_recovery_binding(
                package_values["plan"], expected_package_digest, upgrade_state)
        elif (isinstance(upgrade_state.get("recovery"), dict)
              and upgrade_state["recovery"].get("mode")
              == UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE):
            previous, _details = _historical_upgrade_binding_for_retry(
                package_values["plan"], expected_package_digest, upgrade_state)
            _details["recovery"] = upgrade_state["recovery"]
        elif checkpoint_kind == UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE:
            previous, _details = _forward_recovery_binding(
                package_values["plan"], expected_package_digest, upgrade_state)
        else:
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    else:
        previous, _details = _historical_installation_binding()
    if package_values["plan"].get("scope", {}).get("purpose") == EXISTING_HOST_UPGRADE_PURPOSE:
        _require_upgrade_plan_target(package_values["plan"], previous)
    recovery = _details.get("recovery")
    if UPGRADE_INPUT_MANIFEST.exists() or UPGRADE_INPUT_MANIFEST.is_symlink():
        # An approval already present in protected custody is immutable.  Read
        # and validate it using only the public key; never reopen the private
        # key or create a second signature on an exact continuation.
        public_key = _read_owner_public_key(owner_public_key, owner=os.geteuid())
        try:
            _fixed_regular(UPGRADE_INPUT_PUBLIC_KEY, mode=0o600,
                           code="QTC_UPGRADE_PUBLIC_KEY_CUSTODY_INVALID")
            protected_public_key = UPGRADE_INPUT_PUBLIC_KEY.read_text(
                encoding="ascii").strip()
        except (EnrollmentError, OSError, UnicodeError) as exc:
            if isinstance(exc, EnrollmentError):
                raise
            raise EnrollmentError("QTC_UPGRADE_PUBLIC_KEY_CUSTODY_INVALID") from exc
        if (not isinstance(protected_public_key, str)
                or protected_public_key != public_key
                or protected_public_key != previous["owner_public_key"]
                or not qtc._hex(protected_public_key, 64)):
            raise EnrollmentError("QTC_UPGRADE_OWNER_KEY_CONTINUITY_INVALID")
        manifest_value = _read_fixed_json(
            UPGRADE_INPUT_MANIFEST, mode=0o600,
            code="QTC_UPGRADE_AUTHORIZATION_CUSTODY_INVALID")
        owner_approval = _validate_staging_manifest(
            package_values["plan"], manifest_value, public_key,
            allow_upgrade=True)
        if owner_approval["review_package_identity"] != expected_package_digest:
            raise EnrollmentError("QTC_UPGRADE_PACKAGE_BINDING_INVALID")
        _validate_upgrade_authorization(
            manifest_value["upgrade_authorization"],
            plan=package_values["plan"], package_identity=expected_package_digest,
            previous=previous, contract=contract, public_key=public_key,
            recovery=recovery)
        return with_guidance({
            "status": "OWNER_UPGRADE_AUTHORIZATION_REUSED",
            "authorization_reused": True,
            "output_path": str(UPGRADE_INPUT_MANIFEST),
            "package_identity": expected_package_digest,
            "replacement_plan_id": package_values["plan"]["plan_id"],
            "previous_package_identity": previous["package_identity"],
            "previous_plan_id": previous["plan_id"],
            "recovery_transaction_id": (recovery or {}).get("failed_transaction_id"),
            "manifest_digest": owner_approval["manifest_digest"],
            "expires_at": owner_approval["expires_at"],
            "protected_publication": "NOT_PERFORMED",
            "enrollment": "NOT_EXECUTED",
            "production_access": False,
            "qualification_execution": "not_started",
            "sanitized": True,
        })
    key, public_key = _read_owner_signing_key(owner_public_key, private_key,
                                              owner=os.geteuid())
    if public_key != previous["owner_public_key"]:
        raise EnrollmentError("QTC_UPGRADE_OWNER_KEY_CONTINUITY_INVALID")
    template = package_values["template"]
    if (not isinstance(template, dict) or template.get("owner_reviewed") is not False
            or not isinstance(template.get("owner_approval"), dict)):
        raise EnrollmentError("QTC_OWNER_APPROVAL_TEMPLATE_INVALID")
    descriptor = _upgrade_authorization_descriptor(
        package_values["plan"], expected_package_digest, previous, contract,
        recovery=recovery)
    unsigned = {key: value for key, value in template.items() if key != "owner_approval"}
    unsigned["owner_reviewed"] = False
    unsigned["upgrade_authorization"] = descriptor
    approval = dict(template["owner_approval"])
    if (approval.get("status") != "OWNER_AUTHORIZATION_REQUIRED"
            or approval.get("transaction_id") != package_values["plan"]["plan_id"]):
        raise EnrollmentError("QTC_OWNER_APPROVAL_TEMPLATE_INVALID")
    now = datetime.now(timezone.utc)
    approval.update({"status": "OWNER_APPROVED", "approved_at": _utc(now),
                     "expires_at": _utc(now + timedelta(seconds=OWNER_APPROVAL_MAX_LIFETIME_SECONDS)),
                     "public_key": public_key, "review_package_identity": expected_package_digest,
                     "manifest_digest": p.digest(unsigned), "signature": ""})
    approval["signature"] = base64.urlsafe_b64encode(
        key.sign(p.canonical(qtc._signed_body(approval)))).decode("ascii").rstrip("=")
    body = dict(unsigned)
    body["owner_reviewed"] = True
    body["owner_approval"] = approval
    _write_json_exclusive(UPGRADE_INPUT_MANIFEST, body, owner=PUBLISHER_OWNER, mode=0o600)
    return with_guidance({
        "status": "OWNER_UPGRADE_AUTHORIZATION_PREPARED",
        "output_path": str(UPGRADE_INPUT_MANIFEST),
        "package_identity": expected_package_digest,
        "replacement_plan_id": package_values["plan"]["plan_id"],
        "previous_package_identity": previous["package_identity"],
        "previous_plan_id": previous["plan_id"],
        "recovery_transaction_id": (recovery or {}).get("failed_transaction_id"),
        "manifest_digest": approval["manifest_digest"],
        "expires_at": approval["expires_at"],
        "protected_publication": "NOT_PERFORMED",
        "enrollment": "NOT_EXECUTED",
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    })


def _read_upgrade_inputs(expected_package_digest: str) -> tuple[dict, dict, dict, str, Path, dict, dict]:
    """Validate the fixed package, signed upgrade authorization and old binding."""
    if (not isinstance(expected_package_digest, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", expected_package_digest)):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    for directory in (UPGRADE_INPUT_ROOT, UPGRADE_PUBLISHER_ROOT,
                      UPGRADE_PUBLISHER_SOURCE_ROOT, UPGRADE_TRANSACTION_ROOT):
        _fixed_directory(directory)
    snapshot = _review_package_snapshot(UPGRADE_INPUT_PACKAGE, require_digest=True,
                                        owner=PUBLISHER_OWNER)
    if _package_identity_from_snapshot(snapshot) != expected_package_digest:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    package_values = _load_review_package(UPGRADE_INPUT_PACKAGE, snapshot=snapshot)
    plan = package_values["plan"]
    try:
        resolved_interpreter, interpreter_digest = qtc._trusted_interpreter()
        qtc._validate_dependency_provenance({
            "dependencies": plan["bundle"]["dependencies"],
            "dependency_provenance": plan["bundle"]["dependency_provenance"],
        })
    except qtc.QTCError as exc:
        raise EnrollmentError(str(exc)) from exc
    interpreter = plan["bundle"].get("interpreter")
    if (not isinstance(interpreter, dict)
            or interpreter.get("path") != str(qtc.INTERPRETER_PATH)
            or interpreter.get("resolved_path") != str(resolved_interpreter)
            or interpreter.get("sha256") != interpreter_digest
            or plan["bundle"].get("architecture") != qtc._architecture()):
        raise EnrollmentError("QTC_INTERPRETER_OR_ARCHITECTURE_CHANGED")
    upgrade_state = _upgrade_state_read()
    same_package_replay = (
        isinstance(upgrade_state, dict)
        and upgrade_state.get("status") == "RECONCILIATION_REQUIRED"
        and upgrade_state.get("replacement", {}).get("package_identity")
        == expected_package_digest
        and upgrade_state.get("replacement", {}).get("plan_id")
        == plan.get("plan_id")
    )
    if (plan.get("scope", {}).get("purpose") == FRESH_ENROLLMENT_PURPOSE
            and not same_package_replay):
        raise EnrollmentError("QTC_UPGRADE_PACKAGE_PURPOSE_INVALID")
    if (upgrade_state is not None
            and upgrade_state.get("status") in {
                "HISTORICAL_PRESERVED", "PUBLISHED", "SOURCE_MATERIALIZED",
                "ENROLLMENT_RECONCILIATION", "COMPLETED"}):
        if upgrade_state.get("status") == "COMPLETED" and not same_package_replay:
            previous, details = _historical_installation_binding()
        else:
            previous, details = _historical_upgrade_binding_for_retry(
                plan, expected_package_digest, upgrade_state)
    elif (upgrade_state is not None
          and upgrade_state.get("status") == "RECONCILIATION_REQUIRED"):
        checkpoint_kind = None if same_package_replay else _recovery_checkpoint_kind(upgrade_state)
        if same_package_replay:
            previous, details = _historical_upgrade_binding_for_retry(
                plan, expected_package_digest, upgrade_state)
            details["recovery"] = upgrade_state.get("recovery")
        elif checkpoint_kind == UPGRADE_RECOVERY_ADMIN_READ_MODE:
            previous, details = _administrative_readback_recovery_binding(
                plan, expected_package_digest, upgrade_state)
        elif checkpoint_kind in {
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
        }:
            if (checkpoint_kind == UPGRADE_RECOVERY_OPERATIONAL_MODE
                    and _legacy_qtc_sleep_retry_state_is_bound(upgrade_state)):
                previous, details = _qtc_sleep_recovery_binding(
                    plan, expected_package_digest, upgrade_state)
            else:
                previous, details = _service_start_recovery_binding(
                    plan, expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE:
            previous, details = _source_contract_recovery_binding(
                plan, expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_UNIT_TRANSITION_MODE:
            previous, details = _unit_transition_recovery_binding(
                plan, expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE:
            previous, details = _checkout_conflict_recovery_binding(
                plan, expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE:
            previous, details = _containment_invocation_recovery_binding(
                plan, expected_package_digest, upgrade_state)
        elif checkpoint_kind == UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE:
            previous, details = _containment_binding_recovery_binding(
                plan, expected_package_digest, upgrade_state)
        elif (isinstance(upgrade_state.get("recovery"), dict)
              and upgrade_state["recovery"].get("mode")
              == UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE):
            previous, details = _historical_upgrade_binding_for_retry(
                plan, expected_package_digest, upgrade_state)
            details["recovery"] = upgrade_state["recovery"]
        elif checkpoint_kind == UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE:
            previous, details = _forward_recovery_binding(
                plan, expected_package_digest, upgrade_state)
        else:
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    else:
        previous, details = _historical_installation_binding()
    if plan.get("scope", {}).get("purpose") == EXISTING_HOST_UPGRADE_PURPOSE:
        _require_upgrade_plan_target(plan, previous)
    if (isinstance(details.get("enrollment"), dict)
            and details["enrollment"].get("status") == "ENROLLMENT_IN_PROGRESS"):
        raise EnrollmentError("QTC_ACTIVE_TRANSACTION")
    try:
        manifest_value = _read_fixed_json(UPGRADE_INPUT_MANIFEST, mode=0o600,
                                          code="QTC_UPGRADE_AUTHORIZATION_CUSTODY_INVALID")
        public_key = UPGRADE_INPUT_PUBLIC_KEY.read_text(encoding="ascii").strip()
        _fixed_regular(UPGRADE_INPUT_PUBLIC_KEY, mode=0o600,
                       code="QTC_UPGRADE_PUBLIC_KEY_CUSTODY_INVALID")
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_AUTHORIZATION_INPUT_INVALID") from exc
    if public_key != details["public_key"] or not qtc._hex(public_key, 64):
        raise EnrollmentError("QTC_UPGRADE_OWNER_KEY_CONTINUITY_INVALID")
    owner_approval = _validate_staging_manifest(
        plan, manifest_value, public_key, allow_upgrade=True)
    if owner_approval["review_package_identity"] != expected_package_digest:
        raise EnrollmentError("QTC_UPGRADE_PACKAGE_BINDING_INVALID")
    _validate_upgrade_authorization(
        manifest_value["upgrade_authorization"], plan=plan,
        package_identity=expected_package_digest, previous=previous,
        contract=package_values["upgrade_contract"], public_key=public_key,
        recovery=details.get("recovery"))
    _verify_publisher_source(plan, source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
    source_bundle = UPGRADE_INPUT_PACKAGE / SOURCE_MATERIALIZATION_RELATIVE
    materialization = plan["bundle"]["source_materialization"]
    source_snapshot = snapshot[SOURCE_MATERIALIZATION_RELATIVE]
    if (source_snapshot.size != materialization["size"]
            or source_snapshot.sha256 != materialization["sha256"]):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_INVALID")
    return (plan, _derive_approved_plan(plan), manifest_value, public_key,
            source_bundle, previous, details)


def _protected_entrypoint() -> None:
    if os.geteuid() != 0:
        raise EnrollmentError("QTC_OWNER_ADMINISTRATOR_REQUIRED")
    raw = Path(__file__)
    current = raw.resolve()
    if (raw.is_symlink() or not current.is_relative_to(PROTECTED_BOOTSTRAP_ROOT)
            or current.is_relative_to(Path.home())):
        raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_REQUIRED")
    if os.environ.get("PYTHONPATH") or os.environ.get("PYTHONUSERBASE") \
            or os.environ.get("PYTHONHOME") or os.environ.get("PYTHONNOUSERSITE") != "1":
        raise EnrollmentError("QTC_TRUSTED_ENVIRONMENT_REQUIRED")
    try:
        expected_interpreter, _ = qtc._trusted_interpreter()
        actual_interpreter = Path(sys.executable).resolve(strict=True)
    except (OSError, ValueError, qtc.QTCError) as exc:
        raise EnrollmentError("QTC_TRUSTED_INTERPRETER_REQUIRED") from exc
    if actual_interpreter != expected_interpreter:
        raise EnrollmentError("QTC_TRUSTED_INTERPRETER_REQUIRED")
    info = current.stat()
    if info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022:
        raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
    parent = current.parent
    while True:
        if parent.is_symlink():
            raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
        parent_info = parent.stat()
        if (not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
                or parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022):
            raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
        if parent == PROTECTED_BOOTSTRAP_ROOT:
            break
        if not parent.is_relative_to(PROTECTED_BOOTSTRAP_ROOT) or parent == parent.parent:
            raise EnrollmentError("QTC_TRUSTED_ENTRYPOINT_CUSTODY_INVALID")
        parent = parent.parent


def _protected_plan() -> dict:
    parent = PROTECTED_PLAN.parent
    if (parent.is_symlink() or not parent.is_dir() or parent.stat().st_uid != 0
            or not stat.S_ISDIR(parent.stat().st_mode) or parent.stat().st_nlink < 2
            or stat.S_IMODE(parent.stat().st_mode) & 0o022
            or PROTECTED_PLAN.is_symlink() or not PROTECTED_PLAN.is_file()):
        raise EnrollmentError("QTC_ENROLLMENT_PLAN_REQUIRED")
    info = PROTECTED_PLAN.stat()
    if info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077:
        raise EnrollmentError("QTC_ENROLLMENT_PLAN_CUSTODY_INVALID")
    value = p.decode(PROTECTED_PLAN.read_bytes())
    if not isinstance(value, dict) or set(value) != PLAN_KEYS or value["schema_version"] != PLAN_VERSION:
        raise EnrollmentError("QTC_ENROLLMENT_PLAN_INVALID")
    bundle = value.get("bundle")
    _require_current_native_prerequisites(
        bundle.get("native_prerequisites") if isinstance(bundle, dict) else None)
    paths = value.get("paths")
    if (not isinstance(paths, dict)
            or paths.get("publisher_root") != str(PUBLISHER_ROOT)
            or paths.get("publisher_source") != str(PUBLISHER_SOURCE_ROOT)
            or paths.get("publisher_input") != str(PUBLISHER_INPUT_ROOT)
            or paths.get("publication_state") != str(PUBLICATION_STATE)):
        raise EnrollmentError("QTC_PUBLICATION_PLAN_BINDING_INVALID")
    owner_authorization = value.get("owner_authorization")
    if (not isinstance(owner_authorization, dict)
            or set(owner_authorization) != {
                "required", "mode", "status", "credential_handling",
                "approval_key_path", "approval_key_id"}
            or owner_authorization["required"] is not True
            or owner_authorization["mode"] != "one-consolidated-owner-authorization"
            or owner_authorization["status"] != "OWNER_APPROVED"
            or owner_authorization["credential_handling"] != "Codex must not receive or relay credentials"
            or owner_authorization["approval_key_path"] != str(OWNER_APPROVAL_PUBLIC_KEY_PATH)
            or owner_authorization["approval_key_id"] != OWNER_APPROVAL_KEY_ID
            or value["plan_id"] != _plan_identity(value)
            or value["production_access"] is not False
            or value["qualification_execution"] != "not_started"):
        raise EnrollmentError("QTC_ENROLLMENT_OWNER_APPROVAL_INVALID")
    first = value.get("first_enrollment")
    if (not isinstance(first, dict) or set(first) != FIRST_ENROLLMENT_KEYS
            or first["schema_version"] != "pocketlab-lite.qtc-first-enrollment/v1"
            or first["executor_uid"] <= 0
            or first["source_commit"] != value["source_identity"]["commit"]
            or first["source_tree"] != value["source_identity"]["tree"]
            or first["network_namespace_path"] != str(qtc.CONTAINMENT_NETNS_PATH)
            or first["cgroup_parent"] != "/sys/fs/cgroup/pocketlab-qualification"
            or first["trusted_invocation"] != OWNER_INVOCATION
            or first["production_access"] is not False
            or first["qualification_execution"] != "not_started"
            or first["sanitized"] is not True):
        raise EnrollmentError("QTC_FIRST_ENROLLMENT_PLAN_INVALID")
    return value


def _enrollment_state() -> dict | None:
    if not ENROLLMENT_STATE.exists():
        return None
    if ENROLLMENT_STATE.is_symlink() or not ENROLLMENT_STATE.is_file():
        raise EnrollmentError("QTC_ENROLLMENT_STATE_INVALID")
    info = ENROLLMENT_STATE.stat()
    if (info.st_uid != 0 or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) not in {0o600, 0o644}):
        raise EnrollmentError("QTC_ENROLLMENT_STATE_CUSTODY_INVALID")
    value = p.decode(ENROLLMENT_STATE.read_bytes())
    if not isinstance(value, dict) or value.get("schema_version") != VERSION:
        raise EnrollmentError("QTC_ENROLLMENT_STATE_INVALID")
    return value


def _protected_git_env() -> dict[str, str]:
    return {
        "PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0",
    }


def _protected_git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args], check=True, timeout=20,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            env=_protected_git_env())
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_OBSERVATION_INVALID") from exc
    return result.stdout.strip()


def _materialize_git_bundle(bundle: Path, destination: Path, plan: dict,
                            *, owner: int) -> dict:
    """Materialize one exact Git bundle with fixed safe Git configuration."""
    bundle = bundle.expanduser()
    destination = destination.expanduser()
    materialization = plan["bundle"]["source_materialization"]
    if (not bundle.is_absolute() or bundle.is_symlink() or not bundle.is_file()
            or bundle.stat().st_size != materialization["size"]
            or _file_digest(bundle) != materialization["sha256"]):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_INVALID")
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_DESTINATION_INVALID")
    source = plan["source_identity"]
    expected_commit = source["commit"]
    expected_branch = source["branch"]
    temporary = Path(tempfile.mkdtemp(prefix=".qtc-source-", dir=str(destination.parent)))
    try:
        subprocess.run(["git", "-C", str(temporary), "init", "--quiet"], check=True,
                       timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=_git_environment())
        subprocess.run(["git", "-C", str(temporary), "bundle", "verify", str(bundle)],
                       check=True, timeout=60,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=_git_environment())
        heads = subprocess.run(["git", "bundle", "list-heads", str(bundle)], check=True,
                               timeout=60, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               text=True, env=_git_environment()).stdout
        if not any(line.split() and line.split()[0] == expected_commit
                   for line in heads.splitlines()):
            raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_HEAD_INVALID")
        subprocess.run(["git", "-C", str(temporary), "config", "--local",
                        "core.hooksPath", "/dev/null"], check=True, timeout=10,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=_git_environment())
        subprocess.run(["git", "-C", str(temporary), "fetch", "--no-tags",
                        str(bundle), expected_commit], check=True, timeout=120,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=_git_environment())
        subprocess.run(["git", "-C", str(temporary), "checkout", "--quiet", "-b",
                        expected_branch, expected_commit], check=True, timeout=30,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=_git_environment())
        subprocess.run(["git", "-C", str(temporary), "remote", "add", "origin",
                        "https://github.com/" + qtc.REPOSITORY], check=True, timeout=10,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=_git_environment())
        # Make the checked-out Git configuration explicit and harmless.
        subprocess.run(["git", "-C", str(temporary), "config", "--local",
                        "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*"],
                       check=True, timeout=10, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, env=_git_environment())
        if owner != os.geteuid():
            os.chown(temporary, owner, -1)
        for current, directories, files in os.walk(temporary, topdown=True, followlinks=False):
            current_path = Path(current)
            for name in [*directories, *files]:
                path = current_path / name
                info = path.lstat()
                if path.is_symlink() or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                    raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_TREE_INVALID")
                os.chown(path, owner, -1)
                if stat.S_ISDIR(info.st_mode):
                    os.chmod(path, 0o750)
                elif str(path).startswith(str(temporary / ".git")):
                    os.chmod(path, 0o640)
                else:
                    mode = _git_file_mode(temporary, str(path.relative_to(temporary)))
                    os.chmod(path, 0o755 if mode == "100755" else 0o644)
            os.chown(current_path, owner, -1)
            os.chmod(current_path, 0o750)
        _verify_protected_git_source(plan, root=temporary, owner=owner)
        os.replace(temporary, destination)
        return {"status": "SOURCE_MATERIALIZED", "source": qtc.source_identity(destination),
                "path": str(destination), "production_access": False,
                "qualification_execution": "not_started", "sanitized": True}
    except EnrollmentError:
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_FAILED") from exc
    finally:
        if temporary.exists() or temporary.is_symlink():
            shutil.rmtree(temporary, ignore_errors=True)


def _verify_protected_git_source(plan: dict, *, root: Path | None = None,
                                 owner: int = 0) -> None:
    """Verify a complete protected checkout before any trusted copy or import."""
    root = PROTECTED_STAGED_SOURCE if root is None else Path(root)
    git_root = root / ".git"
    try:
        root_info = root.lstat()
        git_info = git_root.lstat()
    except OSError as exc:
        raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_METADATA_REQUIRED") from exc
    if (root.is_symlink() or not root.is_dir() or root_info.st_uid != owner
            or stat.S_IMODE(root_info.st_mode) & 0o022
            or git_root.is_symlink() or not git_root.is_dir()
            or git_info.st_uid != owner):
        raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_METADATA_REQUIRED")
    for current, directories, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        for name in [*directories, *files]:
            path = current_path / name
            info = path.lstat()
            if path.is_symlink() or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_TREE_INVALID")
            if info.st_uid != owner or info.st_nlink < (2 if stat.S_ISDIR(info.st_mode) else 1) \
                    or stat.S_IMODE(info.st_mode) & 0o022:
                raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
    config = _protected_git(root, "config", "--local", "--null", "--get-regexp", ".*")
    # ``git config --null --get-regexp`` terminates each ``key\nvalue``
    # record with NUL; it does not place a NUL between the key and value.
    pairs = []
    for record in config.split("\0") if config else []:
        if not record:
            continue
        key, separator, value = record.partition("\n")
        if not separator:
            raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_CONFIG_INVALID")
        pairs.append((key, value))
    remote_values = []
    for key, value in pairs:
        lowered = key.casefold()
        if (lowered.startswith("include") or lowered.startswith("filter.")
                or lowered in {"core.sshcommand", "core.fsmonitor"}
                or lowered.endswith(".uploadpack") or lowered.endswith(".receivepack")):
            raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_CONFIG_UNSAFE")
        if lowered == "core.hookspath" and value != "/dev/null":
            raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_CONFIG_UNSAFE")
        if lowered == "remote.origin.url":
            remote_values.append(value)
            normalized = value.removesuffix(".git")
            if normalized == "git@github.com:" + qtc.REPOSITORY:
                normalized = "https://github.com/" + qtc.REPOSITORY
            if normalized != "https://github.com/" + qtc.REPOSITORY:
                raise EnrollmentError("QTC_TRUSTED_STAGING_REPOSITORY_INVALID")
    if len(remote_values) != 1:
        raise EnrollmentError("QTC_TRUSTED_STAGING_REPOSITORY_INVALID")
    expected = plan["source_identity"]
    observed = {
        "repository": "https://github.com/" + qtc.REPOSITORY,
        "branch": _protected_git(root, "symbolic-ref", "--short", "HEAD"),
        "commit": _protected_git(root, "rev-parse", "HEAD"),
        "tree": _protected_git(root, "rev-parse", "HEAD^{tree}"),
        "dirty": bool(_protected_git(root, "status", "--porcelain", "--untracked-files=all")),
    }
    if observed != {key: expected[key] for key in observed}:
        raise EnrollmentError("QTC_TRUSTED_STAGING_SOURCE_MISMATCH")


def _validate_staging_manifest(plan: dict, manifest_value: object,
                               public_key: str, *, check_expiry: bool = True,
                               allow_upgrade: bool = False) -> dict:
    """Validate the signed staging contract before or after publication."""
    expected_manifest_keys = {
        "schema_version", "plan_id", "source_identity", "file_digests", "file_metadata", "plan_digest",
        "bundle_digest", "dependencies", "dependency_provenance", "native_prerequisites",
        "source_materialization", "interpreter", "architecture", "protected_destinations", "invocation",
        "rollback", "permitted_effects", "denied_effects", "owner_reviewed", "production_access",
        "qualification_execution", "private_material", "sanitized", "publication_contract", "owner_approval",
    }
    approval_keys = {
        "schema_version", "transaction_id", "plan_id", "plan_digest", "bundle_digest",
        "manifest_digest", "status", "approved_at", "expires_at",
        "authorization_lifetime_seconds", "rollback_scope", "owner_key_id", "public_key",
        "review_package_identity", "signature", "production_access", "qualification_execution", "sanitized",
    }
    if allow_upgrade:
        expected_manifest_keys.add("upgrade_authorization")
    if not isinstance(manifest_value, dict) or set(manifest_value) != expected_manifest_keys:
        raise EnrollmentError("QTC_TRUSTED_STAGING_MANIFEST_INVALID")
    owner_approval = manifest_value.get("owner_approval")
    if not isinstance(owner_approval, dict) or set(owner_approval) != approval_keys:
        raise EnrollmentError("QTC_TRUSTED_STAGING_MANIFEST_INVALID")
    approval_body = {key: value for key, value in manifest_value.items()
                     if key != "owner_approval"}
    # The signed digest is over the proposed, unsigned staging content.  Only
    # the explicit review marker and owner approval record change after review.
    approval_body["owner_reviewed"] = False
    if (
        manifest_value["schema_version"] != "pocketlab-lite.qtc-enrollment-staging/v1"
        or manifest_value["plan_id"] != plan["plan_id"]
        or manifest_value["source_identity"] != plan["source_identity"]
        or manifest_value["file_digests"] != plan["bundle"]["file_digests"]
        or manifest_value["file_metadata"] != plan["bundle"]["file_metadata"]
        or manifest_value["dependency_provenance"] != plan["bundle"]["dependency_provenance"]
        or manifest_value["native_prerequisites"] != plan["bundle"]["native_prerequisites"]
        or manifest_value["source_materialization"] != plan["bundle"]["source_materialization"]
        or manifest_value["plan_digest"] != _plan_digest(plan)
        or manifest_value["bundle_digest"] != p.digest(plan["bundle"])
        or manifest_value["dependencies"] != plan["bundle"]["dependencies"]
        or manifest_value["interpreter"] != plan["bundle"]["interpreter"]
        or manifest_value["architecture"] != plan["bundle"]["architecture"]
        or manifest_value["protected_destinations"] != _protected_destinations()
        or manifest_value["publication_contract"] != _publication_contract()
        or manifest_value["invocation"] != OWNER_INVOCATION
        or manifest_value["rollback"] != {
            "software": "restore one independently approved bundle version",
            "state": "preserve trust keys, ledgers, evidence and uncertain transaction records",
        }
        or manifest_value["permitted_effects"] != plan["required_operations"]
        or manifest_value["denied_effects"] != plan["denied_capabilities"]
        or manifest_value["owner_reviewed"] is not True
        or owner_approval["schema_version"] != "pocketlab-lite.qtc-owner-approval/v1"
        or owner_approval["transaction_id"] != plan["plan_id"]
        or owner_approval["plan_id"] != plan["plan_id"]
        or owner_approval["plan_digest"] != _plan_digest(plan)
        or owner_approval["bundle_digest"] != p.digest(plan["bundle"])
        or owner_approval["manifest_digest"] != p.digest(approval_body)
        or owner_approval["status"] != "OWNER_APPROVED"
        or owner_approval["authorization_lifetime_seconds"] != OWNER_APPROVAL_MAX_LIFETIME_SECONDS
        or not qtc._hex(owner_approval["review_package_identity"], 64)
        or owner_approval["rollback_scope"] != manifest_value["rollback"]
        or owner_approval["owner_key_id"] != OWNER_APPROVAL_KEY_ID
        or owner_approval["public_key"] != public_key
        or owner_approval["production_access"] is not False
        or owner_approval["qualification_execution"] != "not_started"
        or owner_approval["sanitized"] is not True
        or manifest_value["production_access"] is not False
        or manifest_value["qualification_execution"] != "not_started"
        or manifest_value["private_material"] is not False
        or manifest_value["sanitized"] is not True
    ):
        raise EnrollmentError("QTC_TRUSTED_STAGING_MANIFEST_INVALID")
    if allow_upgrade:
        upgrade_authorization = manifest_value.get("upgrade_authorization")
        if (not isinstance(upgrade_authorization, dict)
                or upgrade_authorization.get("schema_version") != UPGRADE_APPROVAL_SCHEMA):
            raise EnrollmentError("QTC_UPGRADE_AUTHORIZATION_INVALID")
    try:
        qtc._verify_signature(owner_approval, public_key,
                              code="QTC_OWNER_APPROVAL_SIGNATURE_INVALID")
        approved_at = qtc._instant(owner_approval["approved_at"])
        expires_at = qtc._instant(owner_approval["expires_at"])
        current = datetime.now(timezone.utc)
        if approved_at > current + timedelta(seconds=5):
            raise EnrollmentError("QTC_OWNER_APPROVAL_TIMESTAMP_INVALID")
        if expires_at <= approved_at:
            raise EnrollmentError("QTC_OWNER_APPROVAL_LIFETIME_INVALID")
        if check_expiry and expires_at <= current:
            raise EnrollmentError("QTC_OWNER_APPROVAL_EXPIRED")
        if expires_at - approved_at > timedelta(seconds=OWNER_APPROVAL_MAX_LIFETIME_SECONDS):
            raise EnrollmentError("QTC_OWNER_APPROVAL_LIFETIME_INVALID")
    except EnrollmentError:
        raise
    except (qtc.QTCError, ValueError, TypeError) as exc:
        raise EnrollmentError(str(exc) or "QTC_OWNER_APPROVAL_INVALID") from exc
    return owner_approval


def _derive_approved_plan(plan: dict) -> dict:
    """Advance only the explicitly authorized status marker."""
    if (not isinstance(plan, dict) or set(plan) != PLAN_KEYS
            or plan.get("owner_authorization", {}).get("status") != "OWNER_AUTHORIZATION_REQUIRED"
            or plan.get("plan_id") != _plan_identity(plan)):
        raise EnrollmentError("QTC_APPROVED_PLAN_BINDING_INVALID")
    approved = p.decode(p.canonical(plan))
    authorization = dict(approved["owner_authorization"])
    authorization["status"] = "OWNER_APPROVED"
    approved["owner_authorization"] = authorization
    if (set(authorization) != set(plan["owner_authorization"])
            or any(authorization[key] != plan["owner_authorization"][key]
                   for key in authorization if key != "status")
            or approved["plan_id"] != plan["plan_id"]
            or _plan_identity(approved) != plan["plan_id"]
            or _plan_digest(approved) != _plan_digest(plan)):
        raise EnrollmentError("QTC_APPROVED_PLAN_BINDING_INVALID")
    return approved


def _fixed_directory(path: Path, *, mode: int = 0o700,
                     code: str = "QTC_PUBLISHER_CUSTODY_INVALID") -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise EnrollmentError(code) from exc
    if (path.is_symlink() or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != PUBLISHER_OWNER or info.st_nlink < 2
            or stat.S_IMODE(info.st_mode) != mode):
        raise EnrollmentError(code)
    _check_ancestor_custody(path, PUBLISHER_OWNER)


def _ensure_private_directory_tree(root: Path, relative: Path, *,
                                   code: str) -> Path:
    """Create one new private directory tree without umask-created parents."""
    if relative.is_absolute() or any(part in {"", ".", ".."}
                                     for part in relative.parts):
        raise EnrollmentError(code)
    current = root
    for part in relative.parts:
        current = current / part
        if current.exists() or current.is_symlink():
            _fixed_directory(current, code=code)
        else:
            try:
                current.mkdir(mode=0o700)
            except OSError as exc:
                raise EnrollmentError(code) from exc
            _fixed_directory(current, code=code)
    return current


def _fixed_regular(path: Path, *, mode: int,
                   code: str = "QTC_PUBLISHER_CUSTODY_INVALID") -> os.stat_result:
    try:
        info = path.lstat()
    except OSError as exc:
        raise EnrollmentError(code) from exc
    if (path.is_symlink() or not stat.S_ISREG(info.st_mode)
            or info.st_uid != PUBLISHER_OWNER or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) != mode):
        raise EnrollmentError(code)
    _check_ancestor_custody(path.parent, PUBLISHER_OWNER)
    return info


def _require_publisher_context_at(source_root: Path, entrypoint: Path) -> None:
    """Require one fixed root-owned publisher and a sanitized interpreter."""
    if os.geteuid() != PUBLISHER_OWNER:
        raise EnrollmentError("QTC_OWNER_ADMINISTRATOR_REQUIRED")
    raw = Path(__file__)
    try:
        current = raw.resolve(strict=True)
    except OSError as exc:
        raise EnrollmentError("QTC_PUBLISHER_ENTRYPOINT_REQUIRED") from exc
    if raw.is_symlink() or current != entrypoint:
        raise EnrollmentError("QTC_PUBLISHER_ENTRYPOINT_REQUIRED")
    if (os.environ.get("PYTHONPATH") or os.environ.get("PYTHONUSERBASE")
            or os.environ.get("PYTHONHOME")
            or os.environ.get("PYTHONNOUSERSITE") != "1"
            or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"):
        raise EnrollmentError("QTC_TRUSTED_ENVIRONMENT_REQUIRED")
    try:
        expected_interpreter, _ = qtc._trusted_interpreter()
        actual_interpreter = Path(sys.executable).resolve(strict=True)
    except (OSError, ValueError, qtc.QTCError) as exc:
        raise EnrollmentError("QTC_TRUSTED_INTERPRETER_REQUIRED") from exc
    if actual_interpreter != expected_interpreter:
        raise EnrollmentError("QTC_TRUSTED_INTERPRETER_REQUIRED")
    _fixed_regular(entrypoint, mode=0o600,
                   code="QTC_PUBLISHER_ENTRYPOINT_CUSTODY_INVALID")
    _fixed_directory(source_root,
                     code="QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")


def _require_publisher_context() -> None:
    """Require the original fixed root-owned publisher and a sanitized interpreter."""
    _require_publisher_context_at(PUBLISHER_SOURCE_ROOT, PUBLISHER_ENTRYPOINT)


def _require_upgrade_publisher_context() -> None:
    """Require the separately staged, fixed upgrade publisher."""
    _require_publisher_context_at(UPGRADE_PUBLISHER_SOURCE_ROOT,
                                  UPGRADE_PUBLISHER_ENTRYPOINT)


UPGRADE_BOOTSTRAP_STATE_VERSION = "pocketlab-lite.qtc-upgrade-bootstrap/v1"


def _upgrade_bootstrap_state_read() -> dict | None:
    if not UPGRADE_BOOTSTRAP_STATE.exists():
        return None
    _fixed_regular(UPGRADE_BOOTSTRAP_STATE, mode=0o600,
                   code="QTC_UPGRADE_BOOTSTRAP_STATE_CUSTODY_INVALID")
    try:
        value = p.decode(UPGRADE_BOOTSTRAP_STATE.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STATE_INVALID") from exc
    required = {
        "schema_version", "status", "failed_transaction_id",
        "previous_package_identity", "replacement_package_identity",
        "previous_publisher_source_digest", "replacement_publisher_source_digest",
        "archived_paths", "production_access", "qualification_execution", "sanitized",
    }
    allowed = required | {"transition_mode", "base_transaction_id"}
    if (not isinstance(value, dict)
            or not required.issubset(set(value))
            or not set(value).issubset(allowed)
            or value["schema_version"] != UPGRADE_BOOTSTRAP_STATE_VERSION
            or value["status"] not in {"REFRESHING", "REFRESHED"}
            or not isinstance(value["failed_transaction_id"], str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", value["failed_transaction_id"])
            or not qtc._hex(value["previous_package_identity"], 64)
            or not qtc._hex(value["replacement_package_identity"], 64)
            or not qtc._hex(value["previous_publisher_source_digest"], 64)
            or not qtc._hex(value["replacement_publisher_source_digest"], 64)
            or not isinstance(value["archived_paths"], list)
            or value["production_access"] is not False
            or value["qualification_execution"] != "not_started"
            or value["sanitized"] is not True):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STATE_INVALID")
    if "transition_mode" in value:
        if value["transition_mode"] not in {"recovery", "existing-host-upgrade"}:
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STATE_INVALID")
        if (not isinstance(value.get("base_transaction_id"), str)
                or not __import__("re").fullmatch(r"[a-f0-9]{64}",
                                                   value["base_transaction_id"])):
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STATE_INVALID")
    return value


def _publisher_source_digest(source_root: Path,
                             required_files: set[str] | None = None) -> str:
    _fixed_directory(source_root, code="QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")
    values = {}
    for relative in (qtc.REQUIRED_BUNDLE_FILES if required_files is None
                     else sorted(required_files)):
        path = source_root / relative
        _fixed_regular(path, mode=0o600,
                       code="QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")
        values[relative] = _file_digest(path)
    return p.digest(values)


def _require_upgrade_bootstrap_context() -> bool:
    """Accept only the fixed publisher or the fixed root-owned candidate."""
    raw = Path(__file__)
    try:
        current = raw.resolve(strict=True)
    except OSError as exc:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_ENTRYPOINT_INVALID") from exc
    if raw.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_ENTRYPOINT_INVALID")
    if current == UPGRADE_PUBLISHER_ENTRYPOINT:
        _require_upgrade_publisher_context()
        return False
    if current != UPGRADE_CANDIDATE_ENTRYPOINT:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_ENTRYPOINT_INVALID")
    _fixed_directory(UPGRADE_PUBLISHER_ROOT,
                     code="QTC_UPGRADE_BOOTSTRAP_CUSTODY_INVALID")
    _fixed_directory(UPGRADE_CANDIDATE_ROOT,
                     code="QTC_UPGRADE_BOOTSTRAP_CANDIDATE_CUSTODY_INVALID")
    _require_publisher_context_at(
        UPGRADE_CANDIDATE_SOURCE_ROOT, UPGRADE_CANDIDATE_ENTRYPOINT)
    _fixed_directory(UPGRADE_PUBLISHER_SOURCE_ROOT,
                     code="QTC_UPGRADE_BOOTSTRAP_CUSTODY_INVALID")
    return True


def _remove_verified_bootstrap_candidate(plan: dict, state: dict) -> None:
    """Remove only the exact candidate left by a completed refresh."""
    if not UPGRADE_CANDIDATE_ROOT.exists() and not UPGRADE_CANDIDATE_ROOT.is_symlink():
        return
    _fixed_directory(UPGRADE_CANDIDATE_ROOT,
                     code="QTC_UPGRADE_BOOTSTRAP_CANDIDATE_CUSTODY_INVALID")
    _verify_publisher_source(plan, source_root=UPGRADE_CANDIDATE_SOURCE_ROOT)
    observed = _publisher_source_digest(UPGRADE_CANDIDATE_SOURCE_ROOT)
    if observed != state["replacement_publisher_source_digest"]:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CANDIDATE_CONFLICT")
    shutil.rmtree(UPGRADE_CANDIDATE_ROOT)
    _fsync_directory(UPGRADE_PUBLISHER_ROOT)


def _validate_reusable_bootstrap_archive(
        archive_root: Path, *, package_identity: str, plan: dict,
        publisher_source_digest: str, owner_public_key: bytes) -> None:
    """Prove that an existing history revision preserves the active bootstrap."""
    _fixed_directory(archive_root,
                     code="QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    archived_package = archive_root / "owner-review-package"
    archived_source = archive_root / "publisher-source"
    archived_public_key = archive_root / "owner-approval.pub"
    snapshot = _review_package_snapshot(
        archived_package, require_digest=True, owner=PUBLISHER_OWNER)
    if _package_identity_from_snapshot(snapshot) != package_identity:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    archived_values = _load_review_package(
        archived_package, snapshot=snapshot,
        allow_historical_upgrade_contract=True)
    archived_plan = archived_values.get("plan")
    if (not isinstance(archived_plan, dict)
            or _plan_digest(archived_plan) != _plan_digest(plan)):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    expected_files = set(plan.get("bundle", {}).get("file_digests") or {})
    try:
        _verify_publisher_source(plan, source_root=archived_source)
    except EnrollmentError as exc:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT") from exc
    if (_publisher_source_digest(archived_source, required_files=expected_files)
            != publisher_source_digest):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    _fixed_regular(archived_public_key, mode=0o600,
                   code="QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    if archived_public_key.read_bytes() != owner_public_key:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")


def _resume_partial_bootstrap_archive(
        archive_root: Path, *, bootstrap_state_digest: str) -> bool:
    """Recognize only the durable checkpoint of an interrupted archive move."""
    _fixed_directory(archive_root,
                     code="QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    if {path.name for path in archive_root.iterdir()} != {
            "previous-bootstrap-state.json"}:
        return False
    partial_state = archive_root / "previous-bootstrap-state.json"
    _fixed_regular(partial_state, mode=0o600,
                   code="QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    if _file_digest(partial_state) != bootstrap_state_digest:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
    return True


def _stable_upgrade_bootstrap_base(current_package_identity: str,
                                   current_snapshot: dict[str, _VerifiedFile]) -> dict | None:
    """Return the current installed package when a new upgrade may start.

    A completed upgrade is a stable predecessor, not a failed transaction that
    must be replayed.  This read-only binding is deliberately based on the
    protected publication and the current publisher bytes, so a stale input
    package cannot open a new transition.
    """
    current_upgrade = _upgrade_state_read()
    if not isinstance(current_upgrade, dict) or current_upgrade.get("status") != "COMPLETED":
        return None
    publication = _publication_state_read()
    if not isinstance(publication, dict) or publication.get("status") != "PUBLISHED":
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STABLE_PUBLICATION_INVALID")
    if (publication.get("transaction_id") != current_upgrade.get("transaction_id")
            or publication.get("package_identity") != current_package_identity):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STABLE_BINDING_INVALID")
    previous, details = _historical_installation_binding()
    if previous.get("package_identity") != current_package_identity:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STABLE_BINDING_INVALID")
    values = _load_review_package(
        UPGRADE_INPUT_PACKAGE, snapshot=current_snapshot,
        allow_historical_upgrade_contract=True,
    )
    current_plan = values["plan"]
    if (current_plan.get("plan_id") != previous.get("plan_id")
            or _plan_digest(current_plan) != previous.get("plan_digest")
            or p.digest(current_plan["bundle"]) != previous.get("bundle_digest")):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STABLE_BINDING_INVALID")
    _verify_publisher_source(current_plan, source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
    if _publisher_source_digest(
            UPGRADE_PUBLISHER_SOURCE_ROOT,
            required_files=set(current_plan["bundle"]["file_digests"])) != \
            p.digest(current_plan["bundle"]["file_digests"]):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_STABLE_PUBLISHER_INVALID")
    if _file_digest(UPGRADE_INPUT_PUBLIC_KEY) != _file_digest(OWNER_APPROVAL_PUBLIC_KEY_PATH):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_CONFLICT")
    return {
        "transaction_id": current_upgrade["transaction_id"],
        "package_identity": current_package_identity,
        "plan": current_plan,
        "previous": previous,
        "details": details,
    }


def _rolled_back_upgrade_bootstrap_base(
        current_package_identity: str,
        current_snapshot: dict[str, _VerifiedFile],
        bootstrap_state: dict,
        current_upgrade: dict) -> dict:
    """Bind one new bootstrap to an installation restored by safe rollback."""
    if (current_upgrade.get("status") != "ROLLED_BACK"
            or current_upgrade.get("production_access") is not False
            or current_upgrade.get("qualification_execution") != "not_started"
            or "approved_previous_publication_restored"
            not in set(current_upgrade.get("effects") or [])
            or "enrollment_reconciliation_started"
            in set(current_upgrade.get("effects") or [])
            or bootstrap_state.get("failed_transaction_id")
            != bootstrap_state.get("base_transaction_id")
            or not isinstance(current_upgrade.get("replacement"), dict)
            or bootstrap_state.get("base_transaction_id")
            != current_upgrade.get("previous", {}).get(
                "publication_transaction_id")):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    replacement = current_upgrade["replacement"]
    successor_bootstrap = (
        current_package_identity
        == bootstrap_state.get("replacement_package_identity")
        and bootstrap_state.get("previous_package_identity")
        == replacement.get("package_identity")
        and bootstrap_state.get("transition_mode") == "existing-host-upgrade"
        and current_upgrade.get("previous", {}).get("publication_transaction_id")
        == bootstrap_state.get("base_transaction_id")
    )
    publication = _publication_state_read()
    previous, _details = _historical_installation_binding()
    if (not isinstance(publication, dict)
            or publication.get("status") != "PUBLISHED"
            or publication.get("transaction_id")
            != previous.get("publication_transaction_id")
            or publication.get("package_identity")
            != previous.get("package_identity")
            or current_upgrade.get("previous") != previous
            or (bootstrap_state.get("previous_package_identity")
                != previous.get("package_identity")
                and not successor_bootstrap)):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    current_values = _load_review_package(
        UPGRADE_INPUT_PACKAGE, snapshot=current_snapshot,
        allow_historical_upgrade_contract=True)
    current_plan = current_values["plan"]
    direct_rollback_bootstrap = (
        current_package_identity == replacement.get("package_identity")
        and current_plan.get("plan_id") == replacement.get("plan_id")
        and _plan_digest(current_plan) == replacement.get("plan_digest")
        and p.digest(current_plan.get("bundle", {}))
        == replacement.get("bundle_digest")
    )
    if not (direct_rollback_bootstrap or successor_bootstrap):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    _require_upgrade_plan_target(current_plan, previous)
    _verify_publisher_source(current_plan, source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
    if (_publisher_source_digest(
            UPGRADE_PUBLISHER_SOURCE_ROOT,
            required_files=set(current_plan["bundle"]["file_digests"]))
            != bootstrap_state["replacement_publisher_source_digest"]):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
    _fixed_regular(UPGRADE_INPUT_PUBLIC_KEY, mode=0o600,
                   code="QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_INVALID")
    public_key = UPGRADE_INPUT_PUBLIC_KEY.read_text(encoding="ascii").strip()
    if (_file_digest(UPGRADE_INPUT_PUBLIC_KEY) != _file_digest(
            OWNER_APPROVAL_PUBLIC_KEY_PATH)
            or not qtc._hex(public_key, 64)):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_CONFLICT")
    if UPGRADE_INPUT_MANIFEST.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_AUTHORIZATION_INVALID")
    if UPGRADE_INPUT_MANIFEST.exists():
        manifest = _read_fixed_json(
            UPGRADE_INPUT_MANIFEST, mode=0o600,
            code="QTC_UPGRADE_BOOTSTRAP_AUTHORIZATION_INVALID")
        owner_approval = _validate_staging_manifest(
            current_plan, manifest, public_key, check_expiry=False,
            allow_upgrade=True)
        if owner_approval.get("review_package_identity") != current_package_identity:
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
    return {
        "transaction_id": bootstrap_state["base_transaction_id"],
        "package_identity": current_package_identity,
        "plan": current_plan,
        "previous": previous,
        "interrupted_upgrade": None,
    }


def _unactivated_upgrade_bootstrap_base(
        current_package_identity: str,
        current_snapshot: dict[str, _VerifiedFile],
        bootstrap_state: dict) -> dict | None:
    """Bind a previously refreshed but unsigned package for safe replacement.

    A bootstrap refresh may complete before Owner authorization.  If a source
    correction is then required, the protected installation still points at
    the failed transaction while the fixed input path points at that unsigned
    bootstrap package.  Permit one more fixed-path rollover only when that
    package and the protected failed state are exactly the same checkpoint.
    """
    if (bootstrap_state.get("status") != "REFRESHED"
            or bootstrap_state.get("replacement_package_identity")
            != current_package_identity):
        return None
    current_upgrade = _upgrade_state_read()
    if not isinstance(current_upgrade, dict):
        return None
    if (UPGRADE_INPUT_MANIFEST.exists() or UPGRADE_INPUT_MANIFEST.is_symlink()) \
            and current_upgrade.get("status") != "ROLLED_BACK":
        return None
    transaction_id = current_upgrade.get("transaction_id")
    replacement = current_upgrade.get("replacement")
    previous = current_upgrade.get("previous")
    if not isinstance(replacement, dict) or not isinstance(previous, dict):
        return None
    if current_upgrade.get("status") == "ROLLED_BACK":
        return _rolled_back_upgrade_bootstrap_base(
            current_package_identity, current_snapshot, bootstrap_state,
            current_upgrade)
    if (transaction_id != bootstrap_state.get("failed_transaction_id")
            or transaction_id != bootstrap_state.get("base_transaction_id")):
        active_replacement_bootstrap = (
            current_upgrade.get("status") == "RECONCILIATION_REQUIRED"
            and current_package_identity
            == bootstrap_state.get("replacement_package_identity")
            == replacement.get("package_identity")
            and bootstrap_state.get("failed_transaction_id")
            == bootstrap_state.get("base_transaction_id")
            and previous.get("publication_transaction_id")
            == bootstrap_state.get("base_transaction_id")
            and previous.get("package_identity")
            == bootstrap_state.get("previous_package_identity")
            and {"replacement_publication_verified",
                 "replacement_source_materialized",
                 "enrollment_reconciliation_started"}.issubset(
                     set(current_upgrade.get("effects") or []))
            and _recovery_checkpoint_kind(current_upgrade)
            in {
                UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
            }
        )
        if not active_replacement_bootstrap:
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
        return None

    current_status = current_upgrade.get("status")
    if current_status == "RECONCILIATION_REQUIRED":
        if _recovery_checkpoint_kind(current_upgrade) not in {
                UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
                UPGRADE_RECOVERY_ADMIN_READ_MODE,
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
                UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
        }:
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
        if replacement.get("package_identity") == current_package_identity:
            return None
        if not {"replacement_publication_verified", "replacement_source_materialized",
                "enrollment_reconciliation_started"}.issubset(
                    set(current_upgrade.get("effects") or [])):
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    elif current_status == "COMPLETED":
        # A previous unsigned bootstrap may be refreshed again before it is
        # authorized.  Bind that rollover to the still-effective publication;
        # never treat the unactivated package as installed software.
        publication = _publication_state_read()
        effective_previous, _details = _historical_installation_binding()
        if (not isinstance(publication, dict)
                or publication.get("status") != "PUBLISHED"
                or publication.get("transaction_id") != transaction_id
                or publication.get("package_identity")
                != effective_previous.get("package_identity")
                or bootstrap_state.get("previous_package_identity")
                != effective_previous.get("package_identity")
                or replacement.get("package_identity")
                != effective_previous.get("package_identity")
                or not {"replacement_publication_verified",
                        "replacement_source_materialized",
                        "trusted_software_upgrade_completed"}.issubset(
                    set(current_upgrade.get("effects") or []))):
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    else:
        return None

    current_values = _load_review_package(
        UPGRADE_INPUT_PACKAGE, snapshot=current_snapshot,
        allow_historical_upgrade_contract=True)
    current_plan = current_values["plan"]
    effective_previous, _details = _historical_installation_binding()
    _require_upgrade_plan_target(current_plan, effective_previous)
    interrupted_upgrade = None
    if current_status == "RECONCILIATION_REQUIRED":
        interrupted_upgrade = (current_plan.get("scope") or {}).get(
            "interrupted_upgrade")
        expected_interrupted_upgrade = {
            "failed_transaction_id": transaction_id,
            "failed_package_identity": replacement.get("package_identity"),
            "failed_plan_id": replacement.get("plan_id"),
            "failed_reason_codes": list(current_upgrade.get("reason_codes") or []),
            "failed_phase": "07_readiness",
            "failed_state_digest": p.digest(current_upgrade),
        }
        if interrupted_upgrade != expected_interrupted_upgrade:
            legacy_checkpoint = (
                _unit_transition_retry_state_is_bound(current_upgrade)
                and interrupted_upgrade is None
                and current_package_identity == replacement.get("package_identity")
                and current_plan.get("plan_id") == transaction_id
                and _plan_digest(current_plan) == replacement.get("plan_digest")
                and p.digest(current_plan["bundle"]) == replacement.get("bundle_digest")
                and current_plan.get("scope", {}).get("purpose")
                == EXISTING_HOST_UPGRADE_PURPOSE
            )
            if not legacy_checkpoint:
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
            interrupted_upgrade = expected_interrupted_upgrade
    _verify_publisher_source(
        current_plan, source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
    if (_publisher_source_digest(
            UPGRADE_PUBLISHER_SOURCE_ROOT,
            required_files=set(current_plan["bundle"]["file_digests"]))
            != bootstrap_state["replacement_publisher_source_digest"]):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
    _fixed_regular(UPGRADE_INPUT_PUBLIC_KEY, mode=0o600,
                   code="QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_INVALID")
    if _file_digest(UPGRADE_INPUT_PUBLIC_KEY) != _file_digest(
            OWNER_APPROVAL_PUBLIC_KEY_PATH):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_CONFLICT")
    return {
        "transaction_id": transaction_id,
        "package_identity": current_package_identity,
        "plan": current_plan,
        "previous": effective_previous,
        "interrupted_upgrade": interrupted_upgrade,
    }


def _signed_failed_upgrade_bootstrap_base(
        current_package_identity: str,
        current_snapshot: dict[str, _VerifiedFile],
        bootstrap_state: dict) -> dict | None:
    """Bind a new bootstrap to a signed package that failed before enrollment.

    The normal pre-activation rollover intentionally refuses an input package
    with an existing signed manifest.  This exception is narrower: the
    signed package is the exact published replacement recorded in the
    ``QTC_SLEEP_UNAVAILABLE`` checkpoint, and every old artifact is archived
    before the corrected package is installed into the fixed input path.
    """
    if (bootstrap_state.get("status") != "REFRESHED"
            or bootstrap_state.get("replacement_package_identity")
            != current_package_identity
            or not UPGRADE_INPUT_MANIFEST.exists()
            or UPGRADE_INPUT_MANIFEST.is_symlink()):
        return None
    current_upgrade = _upgrade_state_read()
    if not _legacy_qtc_sleep_retry_state_is_bound(current_upgrade):
        return None
    replacement = current_upgrade["replacement"]
    transaction_id = current_upgrade["transaction_id"]
    if (replacement.get("package_identity") != current_package_identity
            or bootstrap_state.get("base_transaction_id")
            != current_upgrade.get("previous", {}).get("publication_transaction_id")
            or bootstrap_state.get("failed_transaction_id")
            != bootstrap_state.get("base_transaction_id")):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    current_values = _load_review_package(
        UPGRADE_INPUT_PACKAGE, snapshot=current_snapshot,
        allow_historical_upgrade_contract=True)
    current_plan = current_values["plan"]
    if (current_plan.get("plan_id") != transaction_id
            or _plan_digest(current_plan) != replacement.get("plan_digest")
            or p.digest(current_plan.get("bundle", {}))
            != replacement.get("bundle_digest")):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    effective_previous, details = _historical_installation_binding()
    historical_plan = details.get("plan")
    if (effective_previous != current_upgrade.get("previous")
            or not isinstance(historical_plan, dict)
            or historical_plan.get("plan_id") != current_plan.get("plan_id")
            or _plan_digest(historical_plan) != _plan_digest(current_plan)):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    _require_upgrade_plan_target(current_plan, effective_previous)
    _verify_publisher_source(current_plan, source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
    if (_publisher_source_digest(
            UPGRADE_PUBLISHER_SOURCE_ROOT,
            required_files=set(current_plan["bundle"]["file_digests"]))
            != bootstrap_state.get("replacement_publisher_source_digest")):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
    _fixed_regular(UPGRADE_INPUT_PUBLIC_KEY, mode=0o600,
                   code="QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_INVALID")
    public_key = UPGRADE_INPUT_PUBLIC_KEY.read_text(encoding="ascii").strip()
    if public_key != effective_previous.get("owner_public_key"):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_CONFLICT")
    manifest = _read_fixed_json(
        UPGRADE_INPUT_MANIFEST, mode=0o600,
        code="QTC_UPGRADE_BOOTSTRAP_AUTHORIZATION_INVALID")
    owner_approval = _validate_staging_manifest(
        current_plan, manifest, public_key, allow_upgrade=True)
    if owner_approval.get("review_package_identity") != current_package_identity:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
    source_materialization = current_plan["bundle"]["source_materialization"]
    _verify_published_artifacts(
        current_plan, manifest, public_key,
        source_bundle_digest=source_materialization["sha256"],
        source_bundle_size=source_materialization["size"],
        check_expiry=False)
    expected_interrupted_upgrade = {
        "failed_transaction_id": transaction_id,
        "failed_package_identity": replacement["package_identity"],
        "failed_plan_id": replacement["plan_id"],
        "failed_reason_codes": ["QTC_SLEEP_UNAVAILABLE"],
        "failed_phase": "07_readiness",
        "failed_state_digest": p.digest(current_upgrade),
    }
    return {
        "transaction_id": transaction_id,
        "package_identity": current_package_identity,
        "plan": current_plan,
        "previous": effective_previous,
        "interrupted_upgrade": expected_interrupted_upgrade,
    }


def refresh_upgrade_bootstrap(expected_package_digest: str) -> dict:
    """Refresh fixed upgrade custody while preserving the failed publisher."""
    candidate_context = _require_upgrade_bootstrap_context()
    if os.geteuid() != PUBLISHER_OWNER:
        raise EnrollmentError("QTC_OWNER_ADMINISTRATOR_REQUIRED")
    if (not isinstance(expected_package_digest, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", expected_package_digest)):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    _fixed_directory(UPGRADE_INPUT_ROOT)
    _fixed_directory(UPGRADE_PENDING_ROOT)
    _fixed_directory(UPGRADE_HISTORY_ROOT) if UPGRADE_HISTORY_ROOT.exists() else None
    bootstrap_state = _upgrade_bootstrap_state_read()
    bootstrap_state_digest = (_file_digest(UPGRADE_BOOTSTRAP_STATE)
                              if bootstrap_state is not None else None)
    bootstrap_rollover = False
    transition_mode = "recovery"
    stable_base = None
    preactivation_base = None
    base_transaction_id = None
    base_package_identity = None
    base_plan = None
    previous_source_digest = None
    archive_reused = False
    replay_root = None
    if bootstrap_state is None:
        initial_upgrade_state = _upgrade_state_read()
        if (not isinstance(initial_upgrade_state, dict)
                or (initial_upgrade_state.get("status") != "COMPLETED"
                    and _recovery_checkpoint_kind(initial_upgrade_state) is None)):
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_REQUIRED")
    if bootstrap_state is not None:
        if bootstrap_state["status"] == "REFRESHING":
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_RECONCILIATION_REQUIRED")
        snapshot = _upgrade_bootstrap_input_snapshot()
        current_input_identity = _package_identity_from_snapshot(snapshot)
        if current_input_identity == expected_package_digest:
            if bootstrap_state["replacement_package_identity"] != expected_package_digest:
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
            values = _load_review_package(UPGRADE_INPUT_PACKAGE, snapshot=snapshot)
            _verify_publisher_source(values["plan"], source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
            _remove_verified_bootstrap_candidate(values["plan"], bootstrap_state)
            if _file_digest(UPGRADE_INPUT_PUBLIC_KEY) != _file_digest(OWNER_APPROVAL_PUBLIC_KEY_PATH):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_CONFLICT")
            return {"status": "UPGRADE_BOOTSTRAP_REFRESHED_REUSED",
                    "package_identity": expected_package_digest,
                    "bootstrap_state": str(UPGRADE_BOOTSTRAP_STATE),
                    "production_access": False, "qualification_execution": "not_started",
                    "sanitized": True}
        preactivation_base = _unactivated_upgrade_bootstrap_base(
            current_input_identity, snapshot, bootstrap_state)
        if preactivation_base is None:
            preactivation_base = _signed_failed_upgrade_bootstrap_base(
                current_input_identity, snapshot, bootstrap_state)
        stable_base = (preactivation_base if preactivation_base is not None
                       else _stable_upgrade_bootstrap_base(
                           current_input_identity, snapshot))
        if stable_base is not None:
            transition_mode = (bootstrap_state.get("transition_mode", "recovery")
                               if preactivation_base is not None
                               else "existing-host-upgrade")
            bootstrap_rollover = True

    current_snapshot = _upgrade_bootstrap_input_snapshot()
    current_package_identity = _package_identity_from_snapshot(current_snapshot)
    if stable_base is None:
        current_upgrade = _upgrade_state_read()
        if (isinstance(current_upgrade, dict)
                and current_upgrade.get("status") == "COMPLETED"
                and bootstrap_state is None):
            stable_base = _stable_upgrade_bootstrap_base(
                current_package_identity, current_snapshot)
            if stable_base is not None:
                transition_mode = "existing-host-upgrade"
        if stable_base is None:
            if (_recovery_checkpoint_kind(current_upgrade) not in {
                    UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
                    UPGRADE_RECOVERY_ADMIN_READ_MODE,
                    UPGRADE_RECOVERY_SERVICE_START_MODE,
                    UPGRADE_RECOVERY_OPERATIONAL_MODE,
                    UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                    UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                    UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                    UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                    UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
            }
                    or (bootstrap_state is not None
                        and bootstrap_state["replacement_package_identity"]
                        != current_package_identity)
                    or current_upgrade.get("replacement", {}).get("package_identity")
                    != current_package_identity):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
            current_values = _load_review_package(
                UPGRADE_INPUT_PACKAGE,
                snapshot=current_snapshot,
                allow_historical_upgrade_contract=True,
            )
            _verify_publisher_source(
                current_values["plan"], source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
            if (bootstrap_state is not None
                    and _publisher_source_digest(
                        UPGRADE_PUBLISHER_SOURCE_ROOT,
                        required_files=set(current_values["plan"]["bundle"][
                            "file_digests"]))
                    != bootstrap_state["replacement_publisher_source_digest"]):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PACKAGE_CONFLICT")
            if (bootstrap_state is not None
                    and _file_digest(UPGRADE_INPUT_PUBLIC_KEY)
                    != _file_digest(OWNER_APPROVAL_PUBLIC_KEY_PATH)):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_CONFLICT")
            if not {"replacement_publication_verified", "replacement_source_materialized",
                    "enrollment_reconciliation_started"}.issubset(
                    set(current_upgrade.get("effects") or [])):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
            base_transaction_id = current_upgrade["transaction_id"]
            base_package_identity = current_package_identity
            transaction = UPGRADE_TRANSACTION_ROOT / base_transaction_id
            base_plan = _read_fixed_json(
                transaction / "replacement" / "plan.json", mode=0o600,
                code="QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
            if (base_plan.get("plan_id")
                    != current_upgrade["replacement"].get("plan_id")
                    or _plan_digest(base_plan)
                    != current_upgrade["replacement"].get("plan_digest")):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
            if base_plan.get("plan_id") != current_values["plan"].get("plan_id"):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_INVALID")
            previous_source_digest = _publisher_source_digest(
                UPGRADE_PUBLISHER_SOURCE_ROOT,
                required_files=set(current_values["plan"]["bundle"]["file_digests"]))
            bootstrap_rollover = bootstrap_state is not None
        else:
            current_package_identity = stable_base["package_identity"]

    if stable_base is not None:
        if preactivation_base is None:
            transition_mode = "existing-host-upgrade"
        base_transaction_id = stable_base["transaction_id"]
        base_package_identity = stable_base["package_identity"]
        base_plan = stable_base["plan"]
        previous_source_digest = _publisher_source_digest(
            UPGRADE_PUBLISHER_SOURCE_ROOT,
            required_files=set(base_plan["bundle"]["file_digests"]))

    if not qtc._hex(base_transaction_id, 64) or not qtc._hex(base_package_identity, 64):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_INVALID")

    pending_snapshot = _review_package_snapshot(
        UPGRADE_PENDING_PACKAGE, require_digest=True, owner=PUBLISHER_OWNER)
    pending_identity = _package_identity_from_snapshot(pending_snapshot)
    if pending_identity != expected_package_digest:
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PENDING_IDENTITY_INVALID")
    pending_values = _load_review_package(UPGRADE_PENDING_PACKAGE, snapshot=pending_snapshot)
    replacement_plan = pending_values["plan"]
    if (replacement_plan.get("plan_id") == base_plan.get("plan_id")
            or pending_values["upgrade_contract"] != _upgrade_contract()):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_REPLACEMENT_INVALID")
    if transition_mode == "existing-host-upgrade" or preactivation_base is not None:
        _require_upgrade_plan_target(replacement_plan, stable_base["previous"])
    if (preactivation_base is not None
            and replacement_plan.get("scope", {}).get("interrupted_upgrade")
            != preactivation_base["interrupted_upgrade"]):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_INVALID")
    _fixed_regular(OWNER_APPROVAL_PUBLIC_KEY_PATH, mode=0o644,
                   code="QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_INVALID")
    owner_public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_bytes()
    try:
        if not qtc._hex(owner_public_key.decode("ascii").strip(), 64):
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_INVALID")
    except (UnicodeError, EnrollmentError) as exc:
        if isinstance(exc, EnrollmentError):
            raise
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_INVALID") from exc

    input_children = {path.name for path in UPGRADE_INPUT_ROOT.iterdir()}
    allowed_children = {"owner-review-package", "authorized-upgrade-manifest.json", "owner-approval.pub"}
    if not input_children.issubset(allowed_children):
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_INPUT_CONFLICT")
    if UPGRADE_PENDING_ROOT != UPGRADE_INPUT_ROOT:
        pending_children = {path.name for path in UPGRADE_PENDING_ROOT.iterdir()}
        if pending_children != {"owner-review-package"}:
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_PENDING_CONFLICT")

    archive_root = None
    if preactivation_base is not None:
        if not UPGRADE_HISTORY_ROOT.exists():
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_INVALID")
        _fixed_directory(UPGRADE_HISTORY_ROOT)
        history = UPGRADE_HISTORY_ROOT / base_transaction_id
        if history.is_symlink():
            raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_INVALID")
        if history.exists():
            _fixed_directory(history)
        else:
            history.mkdir(mode=0o700)
            _fixed_directory(history)
        revisions = history / "bootstrap-revisions"
        if revisions.exists() or revisions.is_symlink():
            _fixed_directory(revisions)
        else:
            revisions.mkdir(mode=0o700)
            _fixed_directory(revisions)
        archive_root = revisions / base_package_identity
        if archive_root.exists() or archive_root.is_symlink():
            if not _resume_partial_bootstrap_archive(
                    archive_root, bootstrap_state_digest=bootstrap_state_digest):
                _validate_reusable_bootstrap_archive(
                    archive_root, package_identity=base_package_identity,
                    plan=base_plan, publisher_source_digest=previous_source_digest,
                    owner_public_key=owner_public_key)
                archive_reused = True
                replay_root = revisions / (
                    base_package_identity + "-replay-" + bootstrap_state_digest)
                if replay_root.exists() or replay_root.is_symlink():
                    raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
                replay_root.mkdir(mode=0o700)
                _fixed_directory(replay_root)
                archived_bootstrap_state = replay_root / "previous-bootstrap-state.json"
                _copy_preserved_file(
                    UPGRADE_BOOTSTRAP_STATE, archived_bootstrap_state, mode=0o600,
                    expected_digest=bootstrap_state_digest)
            else:
                archived_bootstrap_state = archive_root / "previous-bootstrap-state.json"
        else:
            archive_root.mkdir(mode=0o700)
            _fixed_directory(archive_root)
            archived_bootstrap_state = archive_root / "previous-bootstrap-state.json"
            _copy_preserved_file(
                UPGRADE_BOOTSTRAP_STATE, archived_bootstrap_state, mode=0o600,
                expected_digest=bootstrap_state_digest)
    elif UPGRADE_HISTORY_ROOT.exists():
        _fixed_directory(UPGRADE_HISTORY_ROOT)
        history = UPGRADE_HISTORY_ROOT / base_transaction_id
        if history.exists() or history.is_symlink():
            _fixed_directory(history)
            history_children = {path.name for path in history.iterdir()}
            archived_bootstrap_state = history / "previous-bootstrap-state.json"
            if (not bootstrap_rollover
                    or history_children != {"previous-bootstrap-state.json"}
                    or not archived_bootstrap_state.is_file()
                    or archived_bootstrap_state.is_symlink()
                    or _file_digest(archived_bootstrap_state) != bootstrap_state_digest):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
            _fixed_regular(archived_bootstrap_state, mode=0o600,
                           code="QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
        else:
            history.mkdir(mode=0o700)
            _fixed_directory(history)
            archived_bootstrap_state = None
    else:
        UPGRADE_HISTORY_ROOT.mkdir(mode=0o700)
        _fixed_directory(UPGRADE_HISTORY_ROOT)
        history = UPGRADE_HISTORY_ROOT / base_transaction_id
        history.mkdir(mode=0o700)
        _fixed_directory(history)
        archived_bootstrap_state = None
    if archive_root is None:
        archive_root = history
    if bootstrap_rollover and preactivation_base is None:
        archived_bootstrap_state = history / "previous-bootstrap-state.json"
        if not archived_bootstrap_state.exists():
            _copy_preserved_file(
                UPGRADE_BOOTSTRAP_STATE, archived_bootstrap_state, mode=0o600,
                expected_digest=bootstrap_state_digest)
    staged_source = UPGRADE_PUBLISHER_ROOT / (".source-refresh-" + expected_package_digest)
    if staged_source.exists() or staged_source.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_TEMP_CONFLICT")
    staged_source.mkdir(mode=0o700)
    try:
        for relative, digest in replacement_plan["bundle"]["file_digests"].items():
            source = UPGRADE_PENDING_PACKAGE / "bundle" / relative
            destination = staged_source / relative
            _ensure_private_directory_tree(
                staged_source, Path(relative).parent,
                code="QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")
            _copy_preserved_file(source, destination, mode=0o600, expected_digest=digest)
        _verify_publisher_source(replacement_plan, source_root=staged_source)
        replacement_source_digest = _publisher_source_digest(staged_source)
        refresh_state = {
            "schema_version": UPGRADE_BOOTSTRAP_STATE_VERSION,
            "status": "REFRESHING",
            "failed_transaction_id": base_transaction_id,
            "previous_package_identity": base_package_identity,
            "replacement_package_identity": expected_package_digest,
            "previous_publisher_source_digest": previous_source_digest,
            "replacement_publisher_source_digest": replacement_source_digest,
            "archived_paths": ([str(archived_bootstrap_state)]
                               if archived_bootstrap_state is not None else []),
            "production_access": False,
            "qualification_execution": "not_started", "sanitized": True,
            "transition_mode": transition_mode,
            "base_transaction_id": base_transaction_id,
        }
        if bootstrap_rollover:
            if _file_digest(UPGRADE_BOOTSTRAP_STATE) != bootstrap_state_digest:
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_RECONCILIATION_REQUIRED")
            _write_json(UPGRADE_BOOTSTRAP_STATE, refresh_state,
                        owner=PUBLISHER_OWNER, mode=0o600)
        else:
            _write_json_exclusive(UPGRADE_BOOTSTRAP_STATE, refresh_state,
                                  owner=PUBLISHER_OWNER, mode=0o600)
        if archive_reused:
            moves = (
                (UPGRADE_INPUT_PACKAGE, replay_root / "active-owner-review-package"),
                (UPGRADE_INPUT_MANIFEST,
                 replay_root / "active-authorized-upgrade-manifest.json"),
                (UPGRADE_INPUT_PUBLIC_KEY, replay_root / "active-owner-approval.pub"),
                (UPGRADE_PUBLISHER_SOURCE_ROOT, replay_root / "active-publisher-source"),
                (UPGRADE_PENDING_PACKAGE, UPGRADE_INPUT_PACKAGE),
            )
        else:
            moves = (
                (UPGRADE_INPUT_PACKAGE, archive_root / "owner-review-package"),
                (UPGRADE_INPUT_MANIFEST, archive_root / "authorized-upgrade-manifest.json"),
                (UPGRADE_INPUT_PUBLIC_KEY, archive_root / "owner-approval.pub"),
                (UPGRADE_PUBLISHER_SOURCE_ROOT, archive_root / "publisher-source"),
                (UPGRADE_PENDING_PACKAGE, UPGRADE_INPUT_PACKAGE),
            )
        for source, destination in moves:
            if not source.exists() and not source.is_symlink():
                if source == UPGRADE_INPUT_MANIFEST:
                    continue
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_INPUT_CHANGED")
            if destination.exists() or destination.is_symlink():
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT")
            os.replace(source, destination)
            _fsync_directory(destination.parent)
            refresh_state["archived_paths"].append(str(destination))
            _write_json(UPGRADE_BOOTSTRAP_STATE, refresh_state,
                        owner=PUBLISHER_OWNER, mode=0o600)
        _write_bytes(UPGRADE_INPUT_PUBLIC_KEY, owner_public_key, mode=0o600)
        _fixed_regular(UPGRADE_INPUT_PUBLIC_KEY, mode=0o600,
                       code="QTC_UPGRADE_BOOTSTRAP_OWNER_KEY_INVALID")
        os.replace(staged_source, UPGRADE_PUBLISHER_SOURCE_ROOT)
        _fsync_directory(UPGRADE_PUBLISHER_ROOT)
        _fixed_directory(UPGRADE_PUBLISHER_SOURCE_ROOT)
        _verify_publisher_source(replacement_plan, source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
        refresh_state.update(status="REFRESHED")
        _write_json(UPGRADE_BOOTSTRAP_STATE, refresh_state,
                    owner=PUBLISHER_OWNER, mode=0o600)
        if candidate_context:
            _remove_verified_bootstrap_candidate(replacement_plan, refresh_state)
    finally:
        if staged_source.exists() or staged_source.is_symlink():
            shutil.rmtree(staged_source, ignore_errors=False)
    return {"status": "UPGRADE_BOOTSTRAP_REFRESHED",
            "package_identity": expected_package_digest,
            "failed_transaction_id": base_transaction_id,
            "transition_mode": transition_mode,
            "bootstrap_state": str(UPGRADE_BOOTSTRAP_STATE),
            "historical_root": str(history),
            "production_access": False, "qualification_execution": "not_started",
            "sanitized": True}


def _verify_publisher_source(plan: dict, *, source_root: Path | None = None) -> None:
    """Verify the complete root-owned helper/import closure before effects."""
    source_root = PUBLISHER_SOURCE_ROOT if source_root is None else Path(source_root)
    publisher_root = source_root.parent
    _fixed_directory(publisher_root, code="QTC_PUBLISHER_ROOT_CUSTODY_INVALID")
    _fixed_directory(source_root, code="QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")
    expected_digests = plan.get("bundle", {}).get("file_digests")
    if not isinstance(expected_digests, dict) or not expected_digests:
        raise EnrollmentError("QTC_PUBLISHER_SOURCE_BINDING_INVALID")
    expected = set(expected_digests)
    observed: set[str] = set()
    for current, directories, files in os.walk(source_root, topdown=True,
                                               followlinks=False):
        current_path = Path(current)
        for name in [*directories, *files]:
            path = current_path / name
            if path.is_symlink():
                raise EnrollmentError("QTC_PUBLISHER_SOURCE_LINK_INVALID")
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                if (info.st_uid != PUBLISHER_OWNER or info.st_nlink < 2
                        or stat.S_IMODE(info.st_mode) != 0o700):
                    raise EnrollmentError("QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")
            elif stat.S_ISREG(info.st_mode):
                relative = path.relative_to(source_root).as_posix()
                observed.add(relative)
                if (relative not in expected or info.st_uid != PUBLISHER_OWNER
                        or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
                    raise EnrollmentError("QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")
            else:
                raise EnrollmentError("QTC_PUBLISHER_SOURCE_TYPE_INVALID")
    if observed != expected:
        raise EnrollmentError("QTC_PUBLISHER_SOURCE_MEMBERSHIP_INVALID")
    if set(expected_digests) != expected:
        raise EnrollmentError("QTC_PUBLISHER_SOURCE_BINDING_INVALID")
    for relative, expected_digest in expected_digests.items():
        path = source_root / relative
        if _file_digest(path) != expected_digest:
            raise EnrollmentError("QTC_PUBLISHER_SOURCE_DIGEST_MISMATCH:" + relative)


def _read_publisher_inputs(expected_package_digest: str) -> tuple[dict, dict, dict, bytes, str, Path]:
    """Read only fixed root-owned inputs and validate the complete approval."""
    if (not isinstance(expected_package_digest, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", expected_package_digest)):
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    for directory in (PUBLISHER_INPUT_ROOT, PUBLISHER_ROOT, PUBLISHER_SOURCE_ROOT,
                      PUBLISHER_TRANSACTION_ROOT):
        _fixed_directory(directory)
    _check_ancestor_custody(PUBLISHER_INPUT_PACKAGE, PUBLISHER_OWNER)
    snapshot = _review_package_snapshot(PUBLISHER_INPUT_PACKAGE,
                                        require_digest=True, owner=PUBLISHER_OWNER)
    package_identity = _package_identity_from_snapshot(snapshot)
    if package_identity != expected_package_digest:
        raise EnrollmentError("QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID")
    package_values = _load_review_package(PUBLISHER_INPUT_PACKAGE, snapshot=snapshot)
    plan = package_values["plan"]
    try:
        qtc._validate_dependency_provenance({
            "dependencies": plan["bundle"]["dependencies"],
            "dependency_provenance": plan["bundle"]["dependency_provenance"],
        })
        resolved_interpreter, interpreter_digest = qtc._trusted_interpreter()
    except qtc.QTCError as exc:
        raise EnrollmentError(str(exc)) from exc
    interpreter = plan["bundle"].get("interpreter")
    if (not isinstance(interpreter, dict)
            or interpreter.get("path") != str(qtc.INTERPRETER_PATH)
            or interpreter.get("resolved_path") != str(resolved_interpreter)
            or interpreter.get("sha256") != interpreter_digest):
        raise EnrollmentError("QTC_INTERPRETER_CHANGED")
    if plan["bundle"].get("architecture") != qtc._architecture():
        raise EnrollmentError("QTC_ARCHITECTURE_CHANGED")
    template = package_values["template"]
    try:
        manifest_snapshot = _read_verified_file(
            PUBLISHER_INPUT_MANIFEST, owner=PUBLISHER_OWNER, private=True,
            code="QTC_OWNER_APPROVAL_MANIFEST_CUSTODY_INVALID")
        public_snapshot = _read_verified_file(
            PUBLISHER_INPUT_PUBLIC_KEY, owner=PUBLISHER_OWNER, private=True,
            code="QTC_OWNER_APPROVAL_KEY_CUSTODY_INVALID")
        manifest_value = p.decode(manifest_snapshot.data or b"")
        public_key = (public_snapshot.data or b"").decode("ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_OWNER_APPROVAL_INPUT_INVALID") from exc
    if not qtc._hex(public_key, 64):
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_INVALID")
    if (not isinstance(template, dict) or template.get("owner_reviewed") is not False
            or not isinstance(template.get("owner_approval"), dict)
            or not isinstance(manifest_value, dict)):
        raise EnrollmentError("QTC_OWNER_APPROVAL_TEMPLATE_INVALID")
    for key, value in template.items():
        if key not in {"owner_reviewed", "owner_approval"} \
                and manifest_value.get(key) != value:
            raise EnrollmentError("QTC_OWNER_APPROVAL_TEMPLATE_INVALID")
    if (manifest_value.get("owner_reviewed") is not True
            or manifest_value.get("owner_approval", {}).get("manifest_digest")
            != template["owner_approval"].get("manifest_digest")):
        raise EnrollmentError("QTC_OWNER_APPROVAL_TEMPLATE_INVALID")
    owner_approval = _validate_staging_manifest(
        plan, manifest_value, public_key,
        allow_upgrade=isinstance(manifest_value, dict)
        and "upgrade_authorization" in manifest_value)
    if owner_approval["review_package_identity"] != expected_package_digest:
        raise EnrollmentError("QTC_OWNER_APPROVAL_PACKAGE_BINDING_INVALID")
    approved_plan = _derive_approved_plan(plan)
    _verify_publisher_source(plan)
    source_bundle = PUBLISHER_INPUT_PACKAGE / SOURCE_MATERIALIZATION_RELATIVE
    source_snapshot = snapshot[SOURCE_MATERIALIZATION_RELATIVE]
    if (source_snapshot.size != plan["bundle"]["source_materialization"]["size"]
            or source_snapshot.sha256 != plan["bundle"]["source_materialization"]["sha256"]):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_INVALID")
    return (plan, approved_plan, manifest_value,
            manifest_snapshot.data or b"", public_key, source_bundle)


def _publication_state_read() -> dict | None:
    if not PUBLICATION_STATE.exists():
        return None
    info = _fixed_regular(PUBLICATION_STATE, mode=0o600,
                          code="QTC_PUBLICATION_STATE_CUSTODY_INVALID")
    try:
        value = p.decode(PUBLICATION_STATE.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_PUBLICATION_STATE_INVALID") from exc
    required = {"schema_version", "status", "transaction_id", "plan_id", "package_identity",
                "plan_digest", "bundle_digest", "source_bundle_digest", "manifest_digest",
                "published_artifacts", "production_access", "qualification_execution",
                "sanitized", "reason_codes"}
    allowed = required | {"upgrade_transaction_id"}
    if (not isinstance(value, dict) or set(value) not in (required, allowed)
            or value["schema_version"] != PUBLICATION_STATE_VERSION
            or value["status"] not in {"PUBLISHING", "PUBLISHED", "RECONCILIATION_REQUIRED"}
            or not isinstance(value["published_artifacts"], list)
            or value["production_access"] is not False
            or value["qualification_execution"] != "not_started"
            or value["sanitized"] is not True
            or not isinstance(value["reason_codes"], list)):
        raise EnrollmentError("QTC_PUBLICATION_STATE_INVALID")
    if "upgrade_transaction_id" in value and (
            not isinstance(value["upgrade_transaction_id"], str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", value["upgrade_transaction_id"])):
        raise EnrollmentError("QTC_PUBLICATION_STATE_INVALID")
    return value


def _publication_state_write(value: dict, *, exclusive: bool = False) -> None:
    if exclusive:
        _write_json_exclusive(PUBLICATION_STATE, value, owner=PUBLISHER_OWNER, mode=0o600)
        _fsync_directory(PUBLICATION_STATE.parent)
        return
    _fixed_regular(PUBLICATION_STATE, mode=0o600,
                   code="QTC_PUBLICATION_STATE_CUSTODY_INVALID")
    _write_json(PUBLICATION_STATE, value, owner=PUBLISHER_OWNER, mode=0o600)
    _fsync_directory(PUBLICATION_STATE.parent)


UPGRADE_STATE_VERSION = "pocketlab-lite.qtc-upgrade-state/v1"


def _operational_failure_code(value: object) -> str | None:
    """Return the latest bounded service failure without changing lineage."""
    if isinstance(value, dict):
        code = value.get("code")
        if isinstance(code, str) and code:
            return code
    if isinstance(value, dict):
        reasons = value.get("reason_codes")
        if isinstance(reasons, list) and len(reasons) == 1 and isinstance(reasons[0], str):
            return reasons[0]
    return None


def _is_repairable_operational_failure(code: object) -> bool:
    return (isinstance(code, str)
            and (code == "QTC_SERVICE_START_FAILED"
                 or any(code.startswith(prefix)
                        for prefix in REPAIRABLE_OPERATIONAL_FAILURE_PREFIXES)))


def _latest_operational_failure(upgrade_state: dict) -> str | None:
    failure = upgrade_state.get("operational_failure")
    code = _operational_failure_code(failure)
    if code is not None:
        return code
    return _operational_failure_code(upgrade_state)


def _legacy_qtc_sleep_retry_state_is_bound(upgrade_state: dict | None) -> bool:
    """Recognize the one pre-repair QTC sleep checkpoint safely.

    The first corrected retry failed before the enrollment state file could be
    created.  The upgrade writer therefore persisted only the immutable
    replacement/effect lineage and a non-resumable operational reason.  Do
    not generalize that shape: require the exact reason, exact effects,
    development-only boundary and complete predecessor/replacement bindings.
    """
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("phase") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("reason_codes") != ["QTC_SLEEP_UNAVAILABLE"]
            or upgrade_state.get("resumable") is not False
            or "recovery" in upgrade_state
            or "operational_failure" in upgrade_state
            or "attempt_history" in upgrade_state
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        return False
    transaction_id = upgrade_state.get("transaction_id")
    replacement = upgrade_state.get("replacement")
    previous = upgrade_state.get("previous")
    if (not isinstance(transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)
            or not isinstance(replacement, dict)
            or replacement.get("plan_id") != transaction_id
            or not isinstance(replacement.get("package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["package_identity"])
            or not isinstance(previous, dict)):
        return False
    required_replacement = {
        "plan_digest", "bundle_digest", "source_bundle_digest",
        "source_commit", "source_tree", "upgrade_contract_digest",
    }
    if (not required_replacement.issubset(replacement)
            or not all(isinstance(replacement[key], str) and replacement[key]
                       for key in required_replacement)):
        return False
    required_previous = {
        "package_identity", "plan_id", "plan_digest", "bundle_digest",
        "source_bundle_digest", "source_commit", "source_tree",
        "publication_transaction_id", "qli_policy_digest",
        "qtc_policy_revision", "owner_public_key",
    }
    if (not required_previous.issubset(previous)
            or not all(isinstance(previous[key], str) and previous[key]
                       for key in required_previous)):
        return False
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    return required_effects.issubset(set(upgrade_state.get("effects") or []))


def _normal_operational_retry_state_is_bound(upgrade_state: dict | None) -> bool:
    """Recognize a normal upgrade paused only by a bounded phase-07 failure.

    A normal existing-host upgrade is signed before enrollment runs, so its
    immutable authorization has no recovery object.  The mutable upgrade
    state may still become retryable after a repairable operational failure,
    but only after the complete publication/materialization effects,
    transaction binding and failure record are present.  This is deliberately
    narrower than accepting a reason code or ``resumable`` flag alone.
    """
    if _legacy_qtc_sleep_retry_state_is_bound(upgrade_state):
        return True
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("phase") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"
            or upgrade_state.get("resumable") is not True
            or "recovery" in upgrade_state
            or "operational_failure" not in upgrade_state):
        return False
    reasons = upgrade_state.get("reason_codes")
    failure = upgrade_state.get("operational_failure")
    replacement = upgrade_state.get("replacement")
    previous = upgrade_state.get("previous")
    transaction_id = upgrade_state.get("transaction_id")
    if (not isinstance(reasons, list) or len(reasons) != 1
            or not _is_repairable_operational_failure(reasons[0])
            or not isinstance(failure, dict)
            or failure.get("code") != reasons[0]
            or failure.get("phase") != "07_readiness"
            or not isinstance(failure.get("attempt"), int)
            or failure["attempt"] < 1
            or not isinstance(upgrade_state.get("attempt_history"), list)
            or not upgrade_state["attempt_history"]
            or upgrade_state["attempt_history"][-1] != failure
            or not isinstance(transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)
            or not isinstance(replacement, dict)
            or replacement.get("plan_id") != transaction_id
            or not isinstance(replacement.get("package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["package_identity"])
            or not isinstance(replacement.get("plan_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["plan_id"])):
        return False
    required_previous = {
        "package_identity", "plan_id", "plan_digest", "bundle_digest",
        "source_bundle_digest", "source_commit", "source_tree",
        "publication_transaction_id",
    }
    if (not isinstance(previous, dict)
            or not required_previous.issubset(previous)
            or not all(isinstance(previous[key], str) and previous[key]
                       for key in required_previous)):
        return False
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    return required_effects.issubset(set(upgrade_state.get("effects") or []))


def _legacy_service_unit_transition_is_bound() -> bool:
    """Recognize the one valid v1 transition record lacking bounded history."""
    path = qtc.SERVICE_UNIT_TRANSITION_STATE
    try:
        record = qtc._read_record(path, owner=PUBLISHER_OWNER)
        target_bundle = record.get("target_bundle")
        target_root = qtc.TRUST_ROOT / "versions" / target_bundle
        qtc._directory(target_root, owner=PUBLISHER_OWNER)
    except (OSError, TypeError, ValueError, qtc.QTCError):
        return False
    summary = record.get("summary")
    return (
        record.get("schema_version") == "pocketlab-lite.qtc-service-unit-transition/v1"
        and "history" not in record
        and record.get("status") == "PUBLISHED"
        and isinstance(target_bundle, str)
        and target_root.name == target_bundle
        and isinstance(summary, dict)
        and isinstance(summary.get("replaced"), list)
        and isinstance(summary.get("created"), list)
        and record.get("production_access") is False
        and record.get("qualification_execution") == "not_started"
        and record.get("sanitized") is True
    )


def _unit_transition_retry_state_is_bound(upgrade_state: dict | None) -> bool:
    """Admit only the observed legacy unit-transition compatibility checkpoint."""
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("phase") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("reason_codes") != [UNIT_TRANSITION_FAILURE_CODE]
            or upgrade_state.get("resumable") is not False
            or "recovery" in upgrade_state
            or "operational_failure" in upgrade_state
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        return False
    transaction_id = upgrade_state.get("transaction_id")
    replacement = upgrade_state.get("replacement")
    previous = upgrade_state.get("previous")
    if (not isinstance(transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)
            or not isinstance(replacement, dict)
            or replacement.get("plan_id") != transaction_id
            or not isinstance(replacement.get("package_identity"), str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", replacement["package_identity"])
            or not isinstance(previous, dict)):
        return False
    required_previous = {
        "package_identity", "plan_id", "plan_digest", "bundle_digest",
        "source_bundle_digest", "source_commit", "source_tree",
        "publication_transaction_id",
    }
    if (not required_previous.issubset(previous)
            or not all(isinstance(previous[key], str) and previous[key]
                       for key in required_previous)):
        return False
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    return (required_effects.issubset(set(upgrade_state.get("effects") or []))
            and _legacy_service_unit_transition_is_bound())


def _operational_retry_state_is_bound(upgrade_state: dict | None) -> bool:
    """Require durable lineage/effect predicates before an operational retry.

    The reason code is only the latest observation.  Retry admission also
    requires the preserved replacement, completed publication/materialization
    effects and the development-only execution boundary.  A normal upgrade
    without a recovery object is admitted only through the stricter
    ``_normal_operational_retry_state_is_bound`` predicate below; recovery
    transactions continue through the historical recovery-object checks.
    """
    if _normal_operational_retry_state_is_bound(upgrade_state):
        return True
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("phase") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        return False
    reasons = upgrade_state.get("reason_codes")
    if (not isinstance(reasons, list) or len(reasons) != 1
            or not _is_repairable_operational_failure(reasons[0])):
        return False
    recovery = upgrade_state.get("recovery")
    if (not isinstance(recovery, dict)
            or recovery.get("mode") not in {
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
                UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
            }
            or not isinstance(recovery.get("failed_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_transaction_id"])
            or not isinstance(recovery.get("failed_package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_package_identity"])
            or not isinstance(recovery.get("failed_plan_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_plan_id"])
            or not isinstance(recovery.get("failed_reason_codes"), list)
            or len(recovery["failed_reason_codes"]) != 1
            or (recovery.get("mode") == UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
                and recovery["failed_reason_codes"]
                != [SOURCE_CONTRACT_FAILURE_CODE])
            or (recovery.get("mode") == UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE
                and recovery["failed_reason_codes"]
                != ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"])
            or (recovery.get("mode") not in {
                    UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                    UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                }
                and not _is_repairable_operational_failure(
                    recovery["failed_reason_codes"][0]))):
        return False
    replacement = upgrade_state.get("replacement")
    if (not isinstance(replacement, dict)
            or not isinstance(upgrade_state.get("transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", upgrade_state["transaction_id"])
            or not isinstance(replacement.get("package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["package_identity"])
            or not isinstance(replacement.get("plan_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["plan_id"])):
        return False
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        return False
    for failure in (upgrade_state.get("operational_failure"),
                    recovery.get("operational_failure")):
        if failure is None:
            continue
        if (not isinstance(failure, dict)
                or not _is_repairable_operational_failure(failure.get("code"))
                or failure.get("phase") != "07_readiness"):
            return False
        for key in ("transaction_id", "plan_id", "enrollment_plan_id"):
            if (key in failure and failure[key] not in {
                    upgrade_state.get("transaction_id"), replacement.get("plan_id"),
                    recovery.get("failed_transaction_id"), recovery.get("failed_plan_id")
            }):
                return False
    return True


def _source_contract_retry_state_is_bound(upgrade_state: dict | None) -> bool:
    """Recognize only the observed, lineage-bound protocol contract failure.

    The failed enrollment stored the Python ``KeyError`` text produced by the
    old protocol observer.  That text is not an authorization by itself.  It
    is admitted as a recovery checkpoint only with the complete replacement,
    publication/materialization effects, preserved prior recovery object and
    development-only boundary that were present on the affected host.
    """
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("phase") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("reason_codes")
            != [LEGACY_SOURCE_CONTRACT_FAILURE_CODE]
            or upgrade_state.get("resumable") is not False
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"
            or "operational_failure" in upgrade_state):
        return False
    transaction_id = upgrade_state.get("transaction_id")
    replacement = upgrade_state.get("replacement")
    if (not isinstance(transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)
            or not isinstance(replacement, dict)
            or not isinstance(replacement.get("package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["package_identity"])
            or not isinstance(replacement.get("plan_id"), str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", replacement["plan_id"])):
        return False
    required_effects = {
        "failed_upgrade_preserved", "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        return False
    recovery = upgrade_state.get("recovery")
    if (not isinstance(recovery, dict)
            or recovery.get("mode") != UPGRADE_RECOVERY_OPERATIONAL_MODE
            or recovery.get("failed_transaction_id") == transaction_id
            or not isinstance(recovery.get("failed_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_transaction_id"])
            or not isinstance(recovery.get("failed_package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_package_identity"])
            or not isinstance(recovery.get("failed_plan_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_plan_id"])
            or not isinstance(recovery.get("failed_reason_codes"), list)
            or len(recovery["failed_reason_codes"]) != 1
            or not _is_repairable_operational_failure(
                recovery["failed_reason_codes"][0])
            or not isinstance(recovery.get("prior_recovery_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["prior_recovery_transaction_id"])
            or not isinstance(recovery.get("prior_recovery_digest"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["prior_recovery_digest"])):
        return False
    return True


def _upgrade_state_read() -> dict | None:
    if not UPGRADE_STATE.exists():
        return None
    _fixed_regular(UPGRADE_STATE, mode=0o600,
                   code="QTC_UPGRADE_STATE_CUSTODY_INVALID")
    try:
        value = p.decode(UPGRADE_STATE.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_STATE_INVALID") from exc
    required = {"schema_version", "transaction_id", "status", "phase", "previous",
                "replacement", "preserved_paths", "effects", "reason_codes",
                "production_access", "qualification_execution", "sanitized"}
    allowed = required | {"recovery", "operational_failure", "attempt_history", "resumable"}
    if (not isinstance(value, dict) or not required.issubset(set(value))
            or not set(value).issubset(allowed)
            or value["schema_version"] != UPGRADE_STATE_VERSION
            or value["status"] not in {"PREPARED", "HISTORICAL_PRESERVED", "PUBLISHED",
                                       "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION",
                                       "COMPLETED", "ROLLED_BACK", "ROLLING_BACK",
                                       "RECONCILIATION_REQUIRED"}
            or not isinstance(value["phase"], str)
            or not isinstance(value["previous"], dict)
            or not isinstance(value["replacement"], dict)
            or not isinstance(value["preserved_paths"], list)
            or not isinstance(value["effects"], list)
            or not isinstance(value["reason_codes"], list)
            or value["production_access"] is not False
            or value["qualification_execution"] != "not_started"
            or value["sanitized"] is not True):
        raise EnrollmentError("QTC_UPGRADE_STATE_INVALID")
    if "recovery" in value:
        recovery = value["recovery"]
        if (not isinstance(recovery, dict)
                or recovery.get("mode") not in {
                    UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
                    UPGRADE_RECOVERY_ADMIN_READ_MODE,
                    UPGRADE_RECOVERY_SERVICE_START_MODE,
                    UPGRADE_RECOVERY_OPERATIONAL_MODE,
                    UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                    UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                    UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                    UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                    UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
                }
                or not isinstance(recovery.get("failed_transaction_id"), str)
                or not __import__("re").fullmatch(r"[a-f0-9]{64}", recovery["failed_transaction_id"])
                or not isinstance(recovery.get("failed_reason_codes"), list)
                or (recovery.get("mode") not in {
                        UPGRADE_RECOVERY_OPERATIONAL_MODE,
                        UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                    }
                    and recovery.get("failed_reason_codes") != (
                        ["QTC_POLICY_SIGNATURE_INVALID"]
                        if recovery.get("mode") == UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE
                        else ["P4_ANCHOR_UNAVAILABLE"]
                        if recovery.get("mode") == UPGRADE_RECOVERY_ADMIN_READ_MODE
                        else ["QTC_SERVICE_START_FAILED"]
                        if recovery.get("mode") == UPGRADE_RECOVERY_SERVICE_START_MODE
                        else [UNIT_TRANSITION_FAILURE_CODE]
                        if recovery.get("mode") == UPGRADE_RECOVERY_UNIT_TRANSITION_MODE
                        else [CONTAINMENT_INVOCATION_FAILURE_CODE]
                        if recovery.get("mode")
                        == UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE
                        else [CONTAINMENT_BINDING_FAILURE_CODE]
                        if recovery.get("mode")
                        == UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE
                        else ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"]
                    ))
                or (recovery.get("mode") == UPGRADE_RECOVERY_OPERATIONAL_MODE
                    and (not isinstance(recovery.get("failed_reason_codes"), list)
                         or len(recovery["failed_reason_codes"]) != 1
                         or not _is_repairable_operational_failure(
                             recovery["failed_reason_codes"][0])))
                or (recovery.get("mode") == UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
                    and recovery.get("failed_reason_codes")
                    != [SOURCE_CONTRACT_FAILURE_CODE])
                or (recovery.get("mode") == UPGRADE_RECOVERY_UNIT_TRANSITION_MODE
                    and recovery.get("failed_reason_codes")
                    != [UNIT_TRANSITION_FAILURE_CODE])
                or (recovery.get("mode") == UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE
                    and recovery.get("failed_reason_codes")
                    != ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"])
                or (recovery.get("mode")
                    == UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE
                    and recovery.get("failed_reason_codes")
                    != [CONTAINMENT_INVOCATION_FAILURE_CODE])
                or (recovery.get("mode")
                    == UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE
                    and recovery.get("failed_reason_codes")
                    != [CONTAINMENT_BINDING_FAILURE_CODE])
                or (recovery.get("mode") in {
                        UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                        UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                    }
                    and (not isinstance(recovery.get("intermediate_source_commit"), str)
                         or not __import__("re").fullmatch(
                             r"[0-9a-f]{40}", recovery["intermediate_source_commit"])
                         or not isinstance(recovery.get("intermediate_source_tree"), str)
                         or not __import__("re").fullmatch(
                             r"[0-9a-f]{40}", recovery["intermediate_source_tree"])))):
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_BINDING_INVALID")
    if "operational_failure" in value:
        failure = value["operational_failure"]
        if (not isinstance(failure, dict)
                or not isinstance(failure.get("code"), str)
                or not _is_repairable_operational_failure(failure["code"])
                or not isinstance(failure.get("phase"), str)
                or not isinstance(failure.get("attempt"), int)
                or failure["attempt"] < 1):
            raise EnrollmentError("QTC_UPGRADE_OPERATIONAL_FAILURE_INVALID")
    if "attempt_history" in value and (
            not isinstance(value["attempt_history"], list)
            or any(not isinstance(item, dict) for item in value["attempt_history"])):
        raise EnrollmentError("QTC_UPGRADE_OPERATIONAL_FAILURE_INVALID")
    if "resumable" in value and not isinstance(value["resumable"], bool):
        raise EnrollmentError("QTC_UPGRADE_OPERATIONAL_FAILURE_INVALID")
    return value


def _recovery_checkpoint_kind(upgrade_state: dict | None) -> str | None:
    """Return a checkpoint from immutable lineage plus a bounded latest failure.

    ``reason_codes`` is an operational readback, not the recovery lineage.  A
    service can fail again after the protected recovery record has already been
    preserved; that must not erase the binding to the earlier transaction.
    """
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"):
        return None
    reasons = upgrade_state.get("reason_codes")
    recovery = upgrade_state.get("recovery")
    if reasons == ["QTC_POLICY_SIGNATURE_INVALID"] and recovery is None:
        return UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE
    if (reasons == ["P4_ANCHOR_UNAVAILABLE"]
            and isinstance(recovery, dict)
            and recovery.get("mode") == UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE):
        return UPGRADE_RECOVERY_ADMIN_READ_MODE
    if (reasons == ["QTC_SERVICE_START_FAILED"]
            and isinstance(recovery, dict)
            and recovery.get("mode") == UPGRADE_RECOVERY_ADMIN_READ_MODE):
        return UPGRADE_RECOVERY_SERVICE_START_MODE
    if _containment_binding_retry_state_is_bound(upgrade_state):
        return UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE
    if _checkout_conflict_state_is_bound(upgrade_state):
        return UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE
    if _containment_invocation_retry_state_is_bound(upgrade_state):
        return UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE
    if _unit_transition_retry_state_is_bound(upgrade_state):
        return UPGRADE_RECOVERY_UNIT_TRANSITION_MODE
    if _normal_operational_retry_state_is_bound(upgrade_state):
        return UPGRADE_RECOVERY_OPERATIONAL_MODE
    if _source_contract_retry_state_is_bound(upgrade_state):
        return UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
    if (_operational_retry_state_is_bound(upgrade_state)
            and isinstance(recovery, dict)
            and recovery.get("mode") in {
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
                UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
            }):
        return UPGRADE_RECOVERY_OPERATIONAL_MODE
    return None


def _reconciliation_recovery_mode(upgrade_state: dict | None) -> str | None:
    """Return a supported mode for materialization of a preserved transaction."""
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"):
        return None
    recovery = upgrade_state.get("recovery")
    if not isinstance(recovery, dict):
        if _normal_operational_retry_state_is_bound(upgrade_state):
            return UPGRADE_RECOVERY_OPERATIONAL_MODE
        if _unit_transition_retry_state_is_bound(upgrade_state):
            return UPGRADE_RECOVERY_UNIT_TRANSITION_MODE
        return None
    mode = recovery.get("mode")
    if mode == UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE:
        if _recovery_checkpoint_kind(upgrade_state) == mode:
            return mode
        return (UPGRADE_RECOVERY_OPERATIONAL_MODE
                if _operational_retry_state_is_bound(upgrade_state) else None)
    if mode == UPGRADE_RECOVERY_OPERATIONAL_MODE:
        return mode if _operational_retry_state_is_bound(upgrade_state) else None
    if mode == UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE:
        return mode if (
            _checkout_conflict_state_is_bound(upgrade_state)
            or _operational_retry_state_is_bound(upgrade_state)
        ) else None
    if mode == UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE:
        return mode if _containment_invocation_retry_state_is_bound(upgrade_state) else None
    if mode == UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE:
        return mode if _containment_binding_retry_state_is_bound(upgrade_state) else None
    return mode if _recovery_checkpoint_kind(upgrade_state) == mode else None


def _upgrade_state_write(value: dict) -> None:
    if UPGRADE_STATE.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_STATE_CUSTODY_INVALID")
    if UPGRADE_STATE.exists():
        _fixed_regular(UPGRADE_STATE, mode=0o600,
                       code="QTC_UPGRADE_STATE_CUSTODY_INVALID")
    else:
        _check_ancestor_custody(UPGRADE_STATE.parent, PUBLISHER_OWNER)
    _write_json(UPGRADE_STATE, value, owner=PUBLISHER_OWNER, mode=0o600)
    _fsync_directory(UPGRADE_STATE.parent)


def _upgrade_state_new(transaction_id: str, previous: dict, replacement: dict,
                       recovery: dict | None = None) -> dict:
    value = {
        "schema_version": UPGRADE_STATE_VERSION,
        "transaction_id": transaction_id,
        "status": "PREPARED",
        "phase": "PREPARED",
        "previous": previous,
        "replacement": replacement,
        "preserved_paths": [],
        "effects": [],
        "reason_codes": [],
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }
    if recovery is not None:
        value["recovery"] = recovery
    return value


def _upgrade_state_advance(state: dict, status: str, phase: str,
                           *, effect: str | None = None) -> dict:
    state = dict(state)
    state["status"] = status
    state["phase"] = phase
    if effect:
        state["effects"] = sorted(set([*(state.get("effects") or []), effect]))
    _upgrade_state_write(state)
    return state


def _record_upgrade_failure(state: dict, code: str, *, phase: str) -> dict:
    """Persist a mutable operational failure while retaining recovery lineage."""
    if not _is_repairable_operational_failure(code):
        raise EnrollmentError("QTC_UPGRADE_OPERATIONAL_FAILURE_UNSUPPORTED")
    state = dict(state)
    history = list(state.get("attempt_history") or [])
    attempt = len(history) + 1
    failure = {"code": code, "phase": phase, "attempt": attempt,
               "recorded_at": _utc(), "resumable": True}
    history.append(failure)
    state["operational_failure"] = failure
    state["attempt_history"] = history[-16:]
    state["resumable"] = True
    state["reason_codes"] = [code]
    state["status"] = "RECONCILIATION_REQUIRED"
    state["phase"] = "RECONCILIATION_REQUIRED"
    _upgrade_state_write(state)
    return state


def _read_fixed_json(path: Path, *, mode: int, code: str) -> dict:
    _fixed_regular(path, mode=mode, code=code)
    try:
        value = p.decode(path.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise EnrollmentError(code) from exc
    if not isinstance(value, dict):
        raise EnrollmentError(code)
    return value


def _historical_installation_binding() -> tuple[dict, dict]:
    """Read and validate the currently effective installation before upgrade."""
    publication = _publication_state_read()
    if publication is None or publication["status"] != "PUBLISHED":
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_PUBLICATION_REQUIRED")
    plan = _protected_plan()
    try:
        manifest = _read_fixed_json(PROTECTED_STAGING_MANIFEST, mode=0o600,
                                    code="QTC_UPGRADE_PREVIOUS_MANIFEST_INVALID")
        public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_ARTIFACT_INVALID") from exc
    if not qtc._hex(public_key, 64):
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_KEY_INVALID")
    source_materialization = plan["bundle"]["source_materialization"]
    _verify_published_artifacts(
        plan, manifest, public_key,
        source_bundle_digest=source_materialization["sha256"],
        source_bundle_size=source_materialization["size"],
        check_expiry=False)
    if (publication["plan_id"] != plan["plan_id"]
            or publication["plan_digest"] != _plan_digest(plan)
            or publication["bundle_digest"] != p.digest(plan["bundle"])
            or publication["source_bundle_digest"] != source_materialization["sha256"]
            or publication["manifest_digest"] != p.digest(manifest)):
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_PUBLICATION_BINDING_INVALID")
    upgrade_state = _upgrade_state_read()
    legacy_sleep_checkpoint = _legacy_qtc_sleep_retry_state_is_bound(upgrade_state)
    enrollment = _enrollment_state()
    qli_digest = None
    qli_policy = None
    qtc_policy = None
    historical_previous = None
    if QLI_POLICY_PATH.exists() or QLI_POLICY_PATH.is_symlink():
        qli_policy, qli_digest = load()
        require_complete_qli_policy(qli_policy)
        if (qli_policy["source_head"] != plan["source_identity"]["commit"]
                or qli_policy["source_tree"] != plan["source_identity"]["tree"]):
            raise EnrollmentError("QTC_UPGRADE_PREVIOUS_QLI_BINDING_INVALID")
        if qtc.POLICY_PATH.exists() or qtc.POLICY_PATH.is_symlink():
            try:
                if legacy_sleep_checkpoint:
                    transaction_id = upgrade_state["transaction_id"]
                    previous_root = UPGRADE_TRANSACTION_ROOT / transaction_id / "previous"
                    preserved_binding = _read_fixed_json(
                        previous_root / "binding.json", mode=0o600,
                        code="QTC_UPGRADE_PREVIOUS_BINDING_INVALID")
                    if preserved_binding != upgrade_state.get("previous"):
                        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_BINDING_INVALID")
                    preserved_qli = _read_fixed_json(
                        previous_root / "qli-policy.json", mode=0o644,
                        code="QTC_UPGRADE_PREVIOUS_QLI_INVALID")
                    preserved_qli_digest = p.digest(preserved_qli)
                    require_complete_qli_policy(preserved_qli)
                    preserved_qtc = _read_fixed_json(
                        previous_root / "qtc-provisioning.json", mode=0o644,
                        code="QTC_UPGRADE_PREVIOUS_QTC_INVALID")
                    current_qtc = _read_fixed_json(
                        qtc.POLICY_PATH, mode=0o644,
                        code="QTC_UPGRADE_PREVIOUS_QTC_POLICY_INVALID")
                    if p.canonical(current_qtc) != p.canonical(preserved_qtc):
                        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_QTC_POLICY_CHANGED")
                    qtc.load_provisioning_policy(
                        preserved_qli, preserved_qli_digest,
                        allow_administrator=True)
                    if (preserved_binding.get("qli_policy_digest")
                            != preserved_qli_digest
                            or preserved_binding.get("qtc_policy_revision")
                            != preserved_qtc.get("policy_revision")
                            or preserved_binding.get("qtc_authority_epoch")
                            != preserved_qtc.get("authority_epoch")
                            or preserved_binding.get("qtc_delegation_revision")
                            != preserved_qtc.get("delegation_revision")
                            or preserved_binding.get("owner_public_key") != public_key):
                        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_POLICY_BINDING_INVALID")
                    preserved_enrollment_path = previous_root / "enrollment-state.json"
                    if preserved_enrollment_path.exists():
                        enrollment = _read_fixed_json(
                            preserved_enrollment_path, mode=0o644,
                            code="QTC_UPGRADE_PREVIOUS_ENROLLMENT_INVALID")
                    else:
                        enrollment = None
                    qli_policy, qli_digest = preserved_qli, preserved_qli_digest
                    qtc_policy = preserved_qtc
                    historical_previous = dict(preserved_binding)
                else:
                    qtc_policy, _qtc_digest, _checked = qtc.load_provisioning_policy(
                        qli_policy, qli_digest, allow_administrator=True)
            except EnrollmentError:
                raise
            except (OSError, ValueError, TypeError, KeyError, qtc.QTCError) as exc:
                raise EnrollmentError("QTC_UPGRADE_PREVIOUS_QTC_POLICY_INVALID") from exc
    previous = historical_previous or {
        "package_identity": publication["package_identity"],
        "plan_id": plan["plan_id"],
        "plan_digest": _plan_digest(plan),
        "bundle_digest": p.digest(plan["bundle"]),
        "source_bundle_digest": source_materialization["sha256"],
        "source_commit": plan["source_identity"]["commit"],
        "source_tree": plan["source_identity"]["tree"],
        "publication_transaction_id": publication["transaction_id"],
        "publication_manifest_digest": p.digest(manifest),
        "enrollment_plan_id": enrollment.get("plan_id") if enrollment else None,
        "enrollment_status": enrollment.get("status") if enrollment else "NOT_ESTABLISHED",
        "qli_policy_digest": qli_digest,
        "qli_policy_revision": qli_policy.get("policy_revision") if qli_policy else None,
        "authority_epoch": qli_policy.get("authority_epoch") if qli_policy else None,
        "delegation_revision": qli_policy.get("delegation_revision") if qli_policy else None,
        "qtc_policy_revision": qtc_policy.get("policy_revision") if qtc_policy else None,
        "qtc_authority_epoch": qtc_policy.get("authority_epoch") if qtc_policy else None,
        "qtc_delegation_revision": qtc_policy.get("delegation_revision") if qtc_policy else None,
        "owner_key_id": OWNER_APPROVAL_KEY_ID,
        "owner_public_key": public_key,
    }
    return previous, {"publication": publication, "plan": plan, "manifest": manifest,
                      "public_key": public_key, "enrollment": enrollment,
                      "qli_policy": qli_policy, "qli_digest": qli_digest,
                      "qtc_policy": qtc_policy,
                      "qtc_digest": (p.digest(qtc_policy)
                                     if isinstance(qtc_policy, dict) else None)}


def _forward_recovery_binding(plan: dict, package_identity: str,
                              upgrade_state: dict) -> tuple[dict, dict]:
    """Bind one new package to the one known failed enrollment checkpoint.

    This is intentionally narrower than ordinary upgrade retry.  It accepts
    only the recorded policy-signature failure after replacement publication
    and source materialization.  The effective failed installation is read
    back from protected state and the prior valid QTC policy is checked using
    its preserved QL-I policy, rather than silently treating the current
    mixed policy context as valid.
    """
    if upgrade_state.get("status") != "RECONCILIATION_REQUIRED":
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_STATUS_INVALID")
    reason_codes = upgrade_state.get("reason_codes")
    if reason_codes != ["QTC_POLICY_SIGNATURE_INVALID"]:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REASON_INVALID")
    failed = upgrade_state.get("replacement")
    if not isinstance(failed, dict):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_BINDING_INVALID")
    failed_transaction_id = upgrade_state.get("transaction_id")
    if (not isinstance(failed_transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", failed_transaction_id)
            or not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REPLACEMENT_INVALID")
    if (upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_BOUNDARY_INVALID")
    required_effects = {
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTS_INVALID")

    transaction = UPGRADE_TRANSACTION_ROOT / failed_transaction_id
    previous_root = transaction / "previous"
    if (transaction.is_symlink() or not transaction.is_dir()
            or previous_root.is_symlink() or not previous_root.is_dir()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    old_state_binding = _read_fixed_json(
        previous_root / "binding.json", mode=0o600,
        code="QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    if old_state_binding != upgrade_state.get("previous"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")

    publication = _publication_state_read()
    if publication is None or publication.get("status") != "PUBLISHED":
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_INVALID")
    replacement_fields = {
        "transaction_id": publication.get("transaction_id"),
        "package_identity": publication.get("package_identity"),
        "plan_id": publication.get("plan_id"),
        "plan_digest": publication.get("plan_digest"),
        "bundle_digest": publication.get("bundle_digest"),
        "source_bundle_digest": publication.get("source_bundle_digest"),
    }
    if any(replacement_fields[key] != expected for key, expected in (
            ("transaction_id", failed_transaction_id),
            ("package_identity", failed.get("package_identity")),
            ("plan_id", failed.get("plan_id")),
            ("plan_digest", failed.get("plan_digest")),
            ("bundle_digest", failed.get("bundle_digest")),
            ("source_bundle_digest", failed.get("source_bundle_digest")))):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")

    current_plan = _protected_plan()
    if (current_plan.get("plan_id") != failed.get("plan_id")
            or _plan_digest(current_plan) != failed.get("plan_digest")
            or p.digest(current_plan["bundle"]) != failed.get("bundle_digest")
            or current_plan["source_identity"].get("commit") != failed.get("source_commit")
            or current_plan["source_identity"].get("tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PLAN_BINDING_INVALID")
    try:
        manifest = _read_fixed_json(
            PROTECTED_STAGING_MANIFEST, mode=0o600,
            code="QTC_UPGRADE_RECOVERY_MANIFEST_INVALID")
        public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ARTIFACT_INVALID") from exc
    if not qtc._hex(public_key, 64):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_KEY_INVALID")
    if upgrade_state.get("previous", {}).get("owner_public_key") != public_key:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_OWNER_KEY_INVALID")
    source_materialization = current_plan["bundle"]["source_materialization"]
    _verify_published_artifacts(
        current_plan, manifest, public_key,
        source_bundle_digest=source_materialization["sha256"],
        source_bundle_size=source_materialization["size"],
        check_expiry=False)
    if (p.digest(manifest) != publication.get("manifest_digest")
            or source_materialization["sha256"] != failed.get("source_bundle_digest")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")

    enrollment = _enrollment_state()
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != failed_transaction_id
            or enrollment.get("reason_codes") != ["QTC_POLICY_SIGNATURE_INVALID"]
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")

    try:
        qli_policy, qli_digest = load()
        require_complete_qli_policy(qli_policy)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_POLICY_INVALID") from exc
    if (qli_policy.get("source_head") != failed.get("source_commit")
            or qli_policy.get("source_tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_BINDING_INVALID")
    if (not PROTECTED_STAGED_SOURCE.is_dir()
            or PROTECTED_STAGED_SOURCE.is_symlink()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_REQUIRED")
    observed_source = qtc.source_identity(PROTECTED_STAGED_SOURCE, allow_non_owner=True)
    if {key: observed_source.get(key) for key in ("repository", "branch", "commit", "tree", "dirty")} != {
            key: current_plan["source_identity"].get(key)
            for key in ("repository", "branch", "commit", "tree", "dirty")}:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_BINDING_INVALID")
    _verify_protected_git_source(current_plan, root=PROTECTED_STAGED_SOURCE,
                                 owner=PUBLISHER_OWNER)

    previous_qtc_path = previous_root / "qtc-provisioning.json"
    previous_qli_path = previous_root / "qli-policy.json"
    try:
        preserved_qli = _read_fixed_json(
            previous_qli_path, mode=0o644,
            code="QTC_UPGRADE_RECOVERY_PREVIOUS_QLI_INVALID")
        preserved_qli_digest = p.digest(preserved_qli)
        require_complete_qli_policy(preserved_qli)
        preserved_qtc = _read_fixed_json(
            previous_qtc_path, mode=0o644,
            code="QTC_UPGRADE_RECOVERY_PREVIOUS_QTC_INVALID")
        _fixed_regular(qtc.POLICY_PATH, mode=0o644,
                       code="QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
        current_qtc = _read_fixed_json(
            qtc.POLICY_PATH, mode=0o644,
            code="QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
        if p.canonical(current_qtc) != p.canonical(preserved_qtc):
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_QTC_POLICY_CHANGED")
        qtc.load_provisioning_policy(
            preserved_qli, preserved_qli_digest, allow_administrator=True)
    except EnrollmentError:
        raise
    except (OSError, ValueError, TypeError, KeyError, qtc.QTCError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PREVIOUS_QTC_INVALID") from exc

    previous = {
        "package_identity": publication["package_identity"],
        "plan_id": current_plan["plan_id"],
        "plan_digest": _plan_digest(current_plan),
        "bundle_digest": p.digest(current_plan["bundle"]),
        "source_bundle_digest": source_materialization["sha256"],
        "source_commit": current_plan["source_identity"]["commit"],
        "source_tree": current_plan["source_identity"]["tree"],
        "publication_transaction_id": publication["transaction_id"],
        "publication_manifest_digest": p.digest(manifest),
        "enrollment_plan_id": enrollment["plan_id"],
        "enrollment_status": enrollment["status"],
        "qli_policy_digest": qli_digest,
        "qli_policy_revision": qli_policy.get("policy_revision"),
        "authority_epoch": qli_policy.get("authority_epoch"),
        "delegation_revision": qli_policy.get("delegation_revision"),
        "qtc_policy_revision": current_qtc.get("policy_revision"),
        "qtc_authority_epoch": current_qtc.get("authority_epoch"),
        "qtc_delegation_revision": current_qtc.get("delegation_revision"),
        "owner_key_id": OWNER_APPROVAL_KEY_ID,
        "owner_public_key": public_key,
    }
    recovery = {
        "mode": "forward-recovery-after-reconciliation-required",
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": ["QTC_POLICY_SIGNATURE_INVALID"],
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": publication["transaction_id"],
        "effective_qli_policy_digest": qli_digest,
        "effective_qtc_policy_digest": _file_digest(qtc.POLICY_PATH),
        "enrollment_status": enrollment["status"],
    }
    details = {
        "publication": publication, "plan": current_plan, "manifest": manifest,
        "public_key": public_key, "enrollment": enrollment,
        "qli_policy": qli_policy, "qli_digest": qli_digest,
        "qtc_policy": current_qtc, "recovery": recovery,
    }
    return previous, details


def _checkout_conflict_state_is_bound(upgrade_state: dict | None) -> bool:
    """Recognize the one preserved-intermediate-checkout checkpoint."""
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("reason_codes")
            != ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"]
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        return False
    failed = upgrade_state.get("replacement")
    recovery = upgrade_state.get("recovery")
    transaction_id = upgrade_state.get("transaction_id")
    required_effects = {
        "failed_upgrade_preserved", "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    return (
        isinstance(failed, dict)
        and isinstance(recovery, dict)
        and recovery.get("mode") in {
            UPGRADE_RECOVERY_SERVICE_START_MODE,
            UPGRADE_RECOVERY_OPERATIONAL_MODE,
        }
        and isinstance(transaction_id, str)
        and __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)
        and isinstance(recovery.get("failed_transaction_id"), str)
        and __import__("re").fullmatch(
            r"[a-f0-9]{64}", recovery["failed_transaction_id"])
        and isinstance(recovery.get("effective_source_commit"), str)
        and __import__("re").fullmatch(
            r"[0-9a-f]{40}", recovery["effective_source_commit"])
        and isinstance(recovery.get("effective_source_tree"), str)
        and __import__("re").fullmatch(
            r"[0-9a-f]{40}", recovery["effective_source_tree"])
        and recovery.get("failed_transaction_id") != transaction_id
        and isinstance(upgrade_state.get("previous"), dict)
        and required_effects.issubset(set(upgrade_state.get("effects") or []))
        and (UPGRADE_TRANSACTION_ROOT / transaction_id).is_dir()
        and not (UPGRADE_TRANSACTION_ROOT / transaction_id).is_symlink()
    )


def _containment_invocation_retry_state_is_bound(upgrade_state: dict | None) -> bool:
    """Recognize the one failed enrollment caused by the old stream contract.

    The old protected publisher persisted the Python subprocess exception after
    QL-I had transitioned but before the replacement QTC policy was built.  A
    raw exception string is never sufficient for recovery admission; this
    predicate additionally requires the complete preserved transaction lineage
    and all publication/materialization effects.
    """
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("phase") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("reason_codes") not in (
                [LEGACY_CONTAINMENT_INVOCATION_FAILURE],
                [CONTAINMENT_INVOCATION_FAILURE_CODE],
            )
            or upgrade_state.get("resumable") is not False
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        return False
    transaction_id = upgrade_state.get("transaction_id")
    replacement = upgrade_state.get("replacement")
    previous = upgrade_state.get("previous")
    recovery = upgrade_state.get("recovery")
    if (not isinstance(transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)
            or not isinstance(replacement, dict)
            or replacement.get("plan_id") != transaction_id
            or not isinstance(replacement.get("package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["package_identity"])
            or not isinstance(replacement.get("source_commit"), str)
            or not __import__("re").fullmatch(
                r"[0-9a-f]{40}", replacement["source_commit"])
            or not isinstance(replacement.get("source_tree"), str)
            or not __import__("re").fullmatch(
                r"[0-9a-f]{40}", replacement["source_tree"])
            or not isinstance(previous, dict)
            or not isinstance(recovery, dict)
            or recovery.get("mode") != UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE
            or recovery.get("failed_transaction_id") == transaction_id
            or not isinstance(recovery.get("failed_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_transaction_id"])
            or not isinstance(recovery.get("prior_recovery_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["prior_recovery_transaction_id"])):
        return False
    required_effects = {
        "failed_upgrade_preserved", "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        return False
    return all(
        (UPGRADE_TRANSACTION_ROOT / transaction).is_dir()
        and not (UPGRADE_TRANSACTION_ROOT / transaction).is_symlink()
        for transaction in (
            transaction_id,
            recovery["failed_transaction_id"],
            recovery["prior_recovery_transaction_id"],
        )
    )


def _containment_binding_retry_state_is_bound(upgrade_state: dict | None) -> bool:
    """Recognize the one observed fixed-cgroup recreation checkpoint.

    The preceding recovery published and materialized its replacement, then
    enrollment rejected the newly observed cgroup inode.  This predicate is
    intentionally narrower than a repairable operational failure: it requires
    the exact reason, the predecessor recovery mode, complete effects and all
    transaction directories before a new Owner-authorized package may bind it.
    """
    if (not isinstance(upgrade_state, dict)
            or upgrade_state.get("status") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("phase") != "RECONCILIATION_REQUIRED"
            or upgrade_state.get("reason_codes") != [CONTAINMENT_BINDING_FAILURE_CODE]
            or upgrade_state.get("resumable") is not False
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        return False
    transaction_id = upgrade_state.get("transaction_id")
    replacement = upgrade_state.get("replacement")
    previous = upgrade_state.get("previous")
    recovery = upgrade_state.get("recovery")
    if (not isinstance(transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)
            or not isinstance(replacement, dict)
            or replacement.get("plan_id") != transaction_id
            or not isinstance(replacement.get("package_identity"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", replacement["package_identity"])
            or not isinstance(replacement.get("source_commit"), str)
            or not __import__("re").fullmatch(
                r"[0-9a-f]{40}", replacement["source_commit"])
            or not isinstance(replacement.get("source_tree"), str)
            or not __import__("re").fullmatch(
                r"[0-9a-f]{40}", replacement["source_tree"])
            or not isinstance(previous, dict)
            or not isinstance(recovery, dict)
            or recovery.get("mode") != UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE
            or recovery.get("failed_reason_codes")
            != [CONTAINMENT_INVOCATION_FAILURE_CODE]
            or recovery.get("failed_transaction_id") == transaction_id
            or not isinstance(recovery.get("failed_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["failed_transaction_id"])
            or not isinstance(recovery.get("prior_recovery_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", recovery["prior_recovery_transaction_id"])):
        return False
    required_effects = {
        "failed_upgrade_preserved", "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        return False
    return all(
        (UPGRADE_TRANSACTION_ROOT / transaction).is_dir()
        and not (UPGRADE_TRANSACTION_ROOT / transaction).is_symlink()
        for transaction in (
            transaction_id,
            recovery["failed_transaction_id"],
            recovery["prior_recovery_transaction_id"],
        )
    )


def _historical_qli_for_current_qtc(
        upgrade_state: dict, current_qtc: dict) -> tuple[dict, str, str]:
    """Find the preserved QL-I policy that legitimately signed current QTC."""
    transaction_ids: list[str] = []
    pending = [upgrade_state["transaction_id"]]
    recovery = upgrade_state.get("recovery")
    if isinstance(recovery, dict):
        pending.extend([
            recovery.get("failed_transaction_id"),
            recovery.get("prior_recovery_transaction_id"),
        ])
    while pending and len(transaction_ids) < 16:
        transaction = pending.pop(0)
        if (not isinstance(transaction, str)
                or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction)
                or transaction in transaction_ids):
            continue
        transaction_ids.append(transaction)
        checkpoint = (UPGRADE_TRANSACTION_ROOT / transaction / "previous"
                      / "recovery-checkpoint.json")
        if checkpoint.is_file() and not checkpoint.is_symlink():
            try:
                value = _read_fixed_json(
                    checkpoint, mode=0o600,
                    code="QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
            except EnrollmentError:
                raise
            next_id = value.get("prior_recovery_transaction_id")
            if isinstance(next_id, str):
                pending.append(next_id)
    matched_qtc = None
    matched_transaction = None
    for transaction in transaction_ids:
        path = UPGRADE_TRANSACTION_ROOT / transaction / "previous" / "qtc-provisioning.json"
        if not path.is_file() or path.is_symlink():
            continue
        candidate_qtc = _read_fixed_json(
            path, mode=0o644, code="QTC_UPGRADE_RECOVERY_PREVIOUS_QTC_INVALID")
        if p.canonical(candidate_qtc) == p.canonical(current_qtc):
            matched_qtc = candidate_qtc
            matched_transaction = transaction
            break
    if matched_qtc is None or matched_transaction is None:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PREVIOUS_QTC_INVALID")
    for transaction in transaction_ids:
        path = UPGRADE_TRANSACTION_ROOT / transaction / "previous" / "qli-policy.json"
        if not path.is_file() or path.is_symlink():
            continue
        candidate_qli = _read_fixed_json(
            path, mode=0o644, code="QTC_UPGRADE_RECOVERY_PREVIOUS_QLI_INVALID")
        try:
            require_complete_qli_policy(candidate_qli)
            candidate_digest = p.digest(candidate_qli)
            if candidate_digest != current_qtc.get("qli_policy_digest"):
                continue
            qtc.load_provisioning_policy(
                candidate_qli, candidate_digest, allow_administrator=True)
        except (OSError, ValueError, TypeError, KeyError, qtc.QTCError):
            continue
        if transaction == matched_transaction or candidate_digest == current_qtc.get("qli_policy_digest"):
            return candidate_qli, candidate_digest, transaction
    raise EnrollmentError("QTC_UPGRADE_PREVIOUS_QTC_POLICY_INVALID")


def _containment_invocation_effective_binding(
        upgrade_state: dict) -> tuple[dict, dict]:
    """Bind a replacement to the observed pre-policy containment failure."""
    if not _containment_invocation_retry_state_is_bound(upgrade_state):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    failed = upgrade_state["replacement"]
    transaction_id = upgrade_state["transaction_id"]
    recovery_before = upgrade_state["recovery"]
    publication = _publication_state_read()
    if (not isinstance(publication, dict)
            or publication.get("status") != "PUBLISHED"
            or publication.get("transaction_id") != transaction_id
            or any(publication.get(key) != failed.get(key) for key in (
                "package_identity", "plan_id", "plan_digest", "bundle_digest",
                "source_bundle_digest"))):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")
    current_plan = _protected_plan()
    if (current_plan.get("plan_id") != failed.get("plan_id")
            or _plan_digest(current_plan) != failed.get("plan_digest")
            or p.digest(current_plan["bundle"]) != failed.get("bundle_digest")
            or current_plan["source_identity"].get("commit") != failed.get("source_commit")
            or current_plan["source_identity"].get("tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PLAN_BINDING_INVALID")
    try:
        manifest = _read_fixed_json(
            PROTECTED_STAGING_MANIFEST, mode=0o600,
            code="QTC_UPGRADE_RECOVERY_MANIFEST_INVALID")
        public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ARTIFACT_INVALID") from exc
    if upgrade_state["previous"].get("owner_public_key") != public_key:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_OWNER_KEY_INVALID")
    source_materialization = current_plan["bundle"]["source_materialization"]
    _verify_published_artifacts(
        current_plan, manifest, public_key,
        source_bundle_digest=source_materialization["sha256"],
        source_bundle_size=source_materialization["size"], check_expiry=False)
    if (p.digest(manifest) != publication.get("manifest_digest")
            or source_materialization["sha256"] != failed.get("source_bundle_digest")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")
    enrollment = _enrollment_state()
    legacy_reason = LEGACY_CONTAINMENT_INVOCATION_FAILURE
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != transaction_id
            or enrollment.get("reason_codes") not in ([legacy_reason], [CONTAINMENT_INVOCATION_FAILURE_CODE])
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")
    phases = enrollment.get("phases")
    if not isinstance(phases, dict):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    for phase in ("01_trust", "02_qli_policy", "03_containment",
                  "04_identities", "05_custody", "06_delegation"):
        value = phases.get(phase)
        if (not isinstance(value, dict)
                or value.get("status") not in {"CREATED", "REUSED", "TRANSITIONED"}):
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    readiness = phases.get("07_readiness")
    if (not isinstance(readiness, dict)
            or readiness.get("status") != "BLOCKED"
            or readiness.get("reason_codes") != enrollment.get("reason_codes")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    try:
        current_qli, current_qli_digest = load()
        require_complete_qli_policy(current_qli)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_POLICY_INVALID") from exc
    if (current_qli.get("source_head") != failed.get("source_commit")
            or current_qli.get("source_tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_BINDING_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(current_qli)
    if (current_qli.get("workspace") != ledger_workspace
            or current_qli.get("c3", {}).get("workspace") != ledger_workspace
            or current_qli.get("anchor", {}).get("workspace") != ledger_workspace):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID")
    if not PROTECTED_STAGED_SOURCE.is_dir() or PROTECTED_STAGED_SOURCE.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_REQUIRED")
    observed_source = qtc.source_identity(PROTECTED_STAGED_SOURCE, allow_non_owner=True)
    expected_source = current_plan["source_identity"]
    if {key: observed_source.get(key) for key in
            ("repository", "branch", "commit", "tree", "dirty")} != {
                key: expected_source.get(key) for key in
                ("repository", "branch", "commit", "tree", "dirty")}:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_BINDING_INVALID")
    _verify_protected_git_source(current_plan, root=PROTECTED_STAGED_SOURCE,
                                 owner=PUBLISHER_OWNER)
    current_qtc = _read_fixed_json(
        qtc.POLICY_PATH, mode=0o644,
        code="QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
    current_qtc_digest = _file_digest(qtc.POLICY_PATH)
    if current_qtc_digest != recovery_before.get("effective_qtc_policy_digest"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
    preserved_qli, preserved_qli_digest, preserved_transaction = \
        _historical_qli_for_current_qtc(upgrade_state, current_qtc)
    previous = upgrade_state["previous"]
    preserved_binding = _read_fixed_json(
        UPGRADE_TRANSACTION_ROOT / transaction_id / "previous" / "binding.json",
        mode=0o600, code="QTC_UPGRADE_RECOVERY_PREVIOUS_BINDING_INVALID")
    if preserved_binding != previous:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PREVIOUS_BINDING_INVALID")
    if (preserved_qli_digest != previous.get("qli_policy_digest")
            or preserved_qli.get("source_head") != previous.get("source_commit")
            or preserved_qli.get("source_tree") != previous.get("source_tree")
            or current_qtc.get("policy_revision") != previous.get("qtc_policy_revision")
            or current_qtc.get("authority_epoch") != previous.get("qtc_authority_epoch")
            or current_qtc.get("delegation_revision") != previous.get("qtc_delegation_revision")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PREVIOUS_POLICY_BINDING_INVALID")
    for lineage_transaction in (
            recovery_before.get("failed_transaction_id"),
            recovery_before.get("prior_recovery_transaction_id")):
        if (not isinstance(lineage_transaction, str)
                or not (UPGRADE_TRANSACTION_ROOT / lineage_transaction).is_dir()
                or (UPGRADE_TRANSACTION_ROOT / lineage_transaction).is_symlink()):
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_LINEAGE_INVALID")
    observed_failure = {
        "code": CONTAINMENT_INVOCATION_FAILURE_CODE,
        "legacy_reason_code": legacy_reason,
        "phase": "03_containment",
        "transaction_id": transaction_id,
        "plan_id": failed["plan_id"],
        "enrollment_plan_id": enrollment["plan_id"],
        "policy_workspace": current_qli["workspace"],
        "c3_ledger_workspace": ledger_workspace,
        "cause": "the predecessor protected helper passed both stdin and input to subprocess.run",
    }
    interrupted_upgrade = {
        "failed_transaction_id": transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_reason_codes": [CONTAINMENT_INVOCATION_FAILURE_CODE],
        "legacy_reason_code": legacy_reason,
        "failed_phase": "03_containment",
        "failed_state_digest": p.digest(upgrade_state),
        "intermediate_source_commit": current_qli["source_head"],
        "intermediate_source_tree": current_qli["source_tree"],
    }
    recovery = {
        "mode": UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
        "failed_transaction_id": transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": [CONTAINMENT_INVOCATION_FAILURE_CODE],
        "legacy_reason_code": legacy_reason,
        "lineage_reason_codes": list(recovery_before.get("failed_reason_codes") or []),
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": publication["transaction_id"],
        "effective_qli_policy_digest": current_qli_digest,
        "effective_qtc_policy_digest": current_qtc_digest,
        "enrollment_status": enrollment["status"],
        "effective_source_commit": current_plan["source_identity"]["commit"],
        "effective_source_tree": current_plan["source_identity"]["tree"],
        "intermediate_source_commit": current_qli["source_head"],
        "intermediate_source_tree": current_qli["source_tree"],
        "authority_epoch": current_qli.get("authority_epoch"),
        "delegation_revision": current_qli.get("delegation_revision"),
        "enrollment_phase_digest": p.digest(phases),
        "observed_failure": observed_failure,
        "effective_c3_ledger_workspace": ledger_workspace,
        "preserved_policy_transaction_id": preserved_transaction,
        "prior_recovery_transaction_id": recovery_before["failed_transaction_id"],
        "prior_recovery_digest": p.digest(recovery_before),
        "operational_failure": observed_failure,
        "attempt_history": [observed_failure],
    }
    return previous, {
        "publication": publication, "plan": current_plan, "manifest": manifest,
        "public_key": public_key, "enrollment": enrollment,
        "qli_policy": current_qli, "qli_digest": current_qli_digest,
        "qtc_policy": current_qtc, "qtc_digest": current_qtc_digest,
        "recovery": recovery, "interrupted_upgrade": interrupted_upgrade,
    }


def _containment_invocation_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict,
) -> tuple[dict, dict]:
    """Bind a changed package to the exact containment-invocation checkpoint."""
    previous, details = _containment_invocation_effective_binding(upgrade_state)
    failed = upgrade_state["replacement"]
    if (not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")
            or (plan.get("scope") or {}).get("interrupted_upgrade")
            != details.get("interrupted_upgrade")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    return previous, details


def _containment_binding_effective_binding(
        upgrade_state: dict,
) -> tuple[dict, dict]:
    """Read the mixed transaction caused by one recreated fixed cgroup.

    The live QL-I policy already names the replacement source while QTC still
    names the preserved predecessor policy.  That is an expected interrupted
    upgrade shape, not a stable installation.  Validate both sides from the
    transaction history and bind the observed empty fixed cgroup as the only
    permitted correction.
    """
    if not _containment_binding_retry_state_is_bound(upgrade_state):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    failed = upgrade_state["replacement"]
    transaction_id = upgrade_state["transaction_id"]
    recovery_before = upgrade_state["recovery"]
    publication = _publication_state_read()
    if (not isinstance(publication, dict)
            or publication.get("status") != "PUBLISHED"
            or publication.get("transaction_id") != transaction_id
            or any(publication.get(key) != failed.get(key) for key in (
                "package_identity", "plan_id", "plan_digest", "bundle_digest",
                "source_bundle_digest"))):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")
    current_plan = _protected_plan()
    if (current_plan.get("plan_id") != failed.get("plan_id")
            or _plan_digest(current_plan) != failed.get("plan_digest")
            or p.digest(current_plan["bundle"]) != failed.get("bundle_digest")
            or current_plan["source_identity"].get("commit") != failed.get("source_commit")
            or current_plan["source_identity"].get("tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PLAN_BINDING_INVALID")
    try:
        manifest = _read_fixed_json(
            PROTECTED_STAGING_MANIFEST, mode=0o600,
            code="QTC_UPGRADE_RECOVERY_MANIFEST_INVALID")
        public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ARTIFACT_INVALID") from exc
    if (not qtc._hex(public_key, 64)
            or upgrade_state["previous"].get("owner_public_key") != public_key):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_OWNER_KEY_INVALID")
    source_materialization = current_plan["bundle"]["source_materialization"]
    _verify_published_artifacts(
        current_plan, manifest, public_key,
        source_bundle_digest=source_materialization["sha256"],
        source_bundle_size=source_materialization["size"], check_expiry=False)
    if (p.digest(manifest) != publication.get("manifest_digest")
            or source_materialization["sha256"] != failed.get("source_bundle_digest")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")

    enrollment = _enrollment_state()
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != transaction_id
            or enrollment.get("reason_codes") != [CONTAINMENT_BINDING_FAILURE_CODE]
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")
    phases = enrollment.get("phases")
    if not isinstance(phases, dict):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    for phase in ("01_trust", "02_qli_policy", "03_containment",
                  "04_identities", "05_custody", "06_delegation"):
        value = phases.get(phase)
        if (not isinstance(value, dict)
                or value.get("status") not in {"CREATED", "REUSED", "TRANSITIONED"}):
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    readiness = phases.get("07_readiness")
    if (not isinstance(readiness, dict)
            or readiness.get("status") != "BLOCKED"
            or readiness.get("reason_codes") != enrollment.get("reason_codes")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")

    try:
        current_qli, current_qli_digest = load()
        require_complete_qli_policy(current_qli)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_POLICY_INVALID") from exc
    if (current_qli.get("source_head") != failed.get("source_commit")
            or current_qli.get("source_tree") != failed.get("source_tree")
            or current_qli.get("egress", {}).get("cgroup_identity")
            != current_qli.get("cgroup_identity")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_BINDING_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(current_qli)
    if (current_qli.get("workspace") != ledger_workspace
            or current_qli.get("c3", {}).get("workspace") != ledger_workspace
            or current_qli.get("anchor", {}).get("workspace") != ledger_workspace):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID")
    if not PROTECTED_STAGED_SOURCE.is_dir() or PROTECTED_STAGED_SOURCE.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_REQUIRED")
    observed_source = qtc.source_identity(PROTECTED_STAGED_SOURCE, allow_non_owner=True)
    expected_source = current_plan["source_identity"]
    if {key: observed_source.get(key) for key in
            ("repository", "branch", "commit", "tree", "dirty")} != {
                key: expected_source.get(key) for key in
                ("repository", "branch", "commit", "tree", "dirty")}:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_BINDING_INVALID")
    _verify_protected_git_source(current_plan, root=PROTECTED_STAGED_SOURCE,
                                 owner=PUBLISHER_OWNER)

    current_qtc = _read_fixed_json(
        qtc.POLICY_PATH, mode=0o644,
        code="QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
    current_qtc_digest = _file_digest(qtc.POLICY_PATH)
    if current_qtc_digest != recovery_before.get("effective_qtc_policy_digest"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
    preserved_qli, preserved_qli_digest, preserved_transaction = \
        _historical_qli_for_current_qtc(upgrade_state, current_qtc)
    previous = upgrade_state["previous"]
    preserved_binding = _read_fixed_json(
        UPGRADE_TRANSACTION_ROOT / transaction_id / "previous" / "binding.json",
        mode=0o600, code="QTC_UPGRADE_RECOVERY_PREVIOUS_BINDING_INVALID")
    if preserved_binding != previous:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PREVIOUS_BINDING_INVALID")
    if (preserved_qli_digest != previous.get("qli_policy_digest")
            or preserved_qli.get("source_head") != previous.get("source_commit")
            or preserved_qli.get("source_tree") != previous.get("source_tree")
            or current_qtc.get("policy_revision") != previous.get("qtc_policy_revision")
            or current_qtc.get("authority_epoch") != previous.get("qtc_authority_epoch")
            or current_qtc.get("delegation_revision") != previous.get("qtc_delegation_revision")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PREVIOUS_POLICY_BINDING_INVALID")
    for lineage_transaction in (
            recovery_before.get("failed_transaction_id"),
            recovery_before.get("prior_recovery_transaction_id")):
        if (not isinstance(lineage_transaction, str)
                or not (UPGRADE_TRANSACTION_ROOT / lineage_transaction).is_dir()
                or (UPGRADE_TRANSACTION_ROOT / lineage_transaction).is_symlink()):
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_LINEAGE_INVALID")

    import qualification_containment_enforcement as enforcement_module
    cgroup_path = Path(current_qli.get("cgroup_parent", ""))
    if cgroup_path != enforcement_module.CGROUP_PARENT or cgroup_path.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CONTAINMENT_BINDING_INVALID")
    try:
        cgroup_info = cgroup_path.stat()
        populated = (cgroup_path / "cgroup.events").read_text(encoding="ascii").strip()
        expected_limits = {
            "memory.max": current_plan["first_enrollment"]["resource_scope"]["memory_bytes"],
            "memory.swap.max": 0,
            "pids.max": current_plan["first_enrollment"]["resource_scope"]["processes"],
            "cpu.max": current_plan["first_enrollment"]["resource_scope"]["cpu_max"],
        }
        actual_limits = {
            name: (cgroup_path / name).read_text(encoding="ascii").strip()
            for name in expected_limits
        }
        namespace = enforcement_module.namespace_identity()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CONTAINMENT_BINDING_INVALID") from exc
    if (not stat.S_ISDIR(cgroup_info.st_mode) or cgroup_info.st_nlink < 2
            or cgroup_info.st_uid not in {0, current_qli["executor_uid"]}
            or stat.S_IMODE(cgroup_info.st_mode) & 0o022
            or "populated 1" in populated.splitlines()
            or any(str(actual_limits[name]) != str(value)
                   for name, value in expected_limits.items())
            or namespace != current_qli.get("network_namespace")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CONTAINMENT_BINDING_INVALID")
    observed_cgroup_identity = p.digest({
        "device": cgroup_info.st_dev, "inode": cgroup_info.st_ino,
        "mode": stat.S_IMODE(cgroup_info.st_mode), "path": str(cgroup_path),
    })
    if observed_cgroup_identity == current_qli.get("cgroup_identity"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CONTAINMENT_BINDING_INVALID")

    observed_failure = {
        "code": CONTAINMENT_BINDING_FAILURE_CODE,
        "phase": "07_readiness", "transaction_id": transaction_id,
        "plan_id": failed["plan_id"], "enrollment_plan_id": enrollment["plan_id"],
        "policy_workspace": current_qli["workspace"],
        "c3_ledger_workspace": ledger_workspace,
        "cgroup_path": str(cgroup_path),
        "effective_cgroup_identity": current_qli["cgroup_identity"],
        "observed_cgroup_identity": observed_cgroup_identity,
        "cause": "the fixed empty cgroup was recreated and retained its controlled path and limits",
    }
    interrupted_upgrade = {
        "failed_transaction_id": transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_reason_codes": [CONTAINMENT_BINDING_FAILURE_CODE],
        "failed_phase": "07_readiness", "failed_state_digest": p.digest(upgrade_state),
        "intermediate_source_commit": current_qli["source_head"],
        "intermediate_source_tree": current_qli["source_tree"],
        "effective_cgroup_identity": current_qli["cgroup_identity"],
        "observed_cgroup_identity": observed_cgroup_identity,
        "cgroup_path": str(cgroup_path),
    }
    recovery = {
        "mode": UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
        "failed_transaction_id": transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": [CONTAINMENT_BINDING_FAILURE_CODE],
        "lineage_reason_codes": list(recovery_before.get("failed_reason_codes") or [])
        + [CONTAINMENT_BINDING_FAILURE_CODE],
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": publication["transaction_id"],
        "effective_qli_policy_digest": current_qli_digest,
        "effective_qtc_policy_digest": current_qtc_digest,
        "enrollment_status": enrollment["status"],
        "effective_source_commit": current_plan["source_identity"]["commit"],
        "effective_source_tree": current_plan["source_identity"]["tree"],
        "intermediate_source_commit": current_qli["source_head"],
        "intermediate_source_tree": current_qli["source_tree"],
        "authority_epoch": current_qli.get("authority_epoch"),
        "delegation_revision": current_qli.get("delegation_revision"),
        "enrollment_phase_digest": p.digest(phases),
        "observed_failure": observed_failure,
        "effective_c3_ledger_workspace": ledger_workspace,
        "preserved_policy_transaction_id": preserved_transaction,
        "effective_cgroup_identity": current_qli["cgroup_identity"],
        "observed_cgroup_identity": observed_cgroup_identity,
        "cgroup_path": str(cgroup_path),
        "prior_recovery_transaction_id": recovery_before["failed_transaction_id"],
        "prior_recovery_digest": p.digest(recovery_before),
        "operational_failure": observed_failure,
        "attempt_history": list(recovery_before.get("attempt_history") or [])
        + [observed_failure],
    }
    return previous, {
        "publication": publication, "plan": current_plan, "manifest": manifest,
        "public_key": public_key, "enrollment": enrollment,
        "qli_policy": current_qli, "qli_digest": current_qli_digest,
        "qtc_policy": current_qtc, "qtc_digest": current_qtc_digest,
        "recovery": recovery, "interrupted_upgrade": interrupted_upgrade,
    }


def _containment_binding_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict,
) -> tuple[dict, dict]:
    """Bind one new package to the exact recreated-cgroup checkpoint."""
    previous, details = _containment_binding_effective_binding(upgrade_state)
    failed = upgrade_state["replacement"]
    if (not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")
            or (plan.get("scope") or {}).get("interrupted_upgrade")
            != details["interrupted_upgrade"]):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    return previous, details


def _checkout_conflict_effective_binding(upgrade_state: dict) -> tuple[dict, dict]:
    """Read the mixed failed transaction without treating it as a stable install."""
    if not _checkout_conflict_state_is_bound(upgrade_state):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    failed = upgrade_state["replacement"]
    transaction_id = upgrade_state["transaction_id"]
    publication = _publication_state_read()
    if (not isinstance(publication, dict)
            or publication.get("status") != "PUBLISHED"
            or publication.get("transaction_id") != transaction_id
            or any(publication.get(key) != failed.get(key) for key in (
                "package_identity", "plan_id", "plan_digest", "bundle_digest",
                "source_bundle_digest"))):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")
    current_plan = _protected_plan()
    if (current_plan.get("plan_id") != failed.get("plan_id")
            or _plan_digest(current_plan) != failed.get("plan_digest")
            or p.digest(current_plan["bundle"]) != failed.get("bundle_digest")
            or current_plan["source_identity"].get("commit")
            != failed.get("source_commit")
            or current_plan["source_identity"].get("tree")
            != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PLAN_BINDING_INVALID")
    try:
        manifest = _read_fixed_json(
            PROTECTED_STAGING_MANIFEST, mode=0o600,
            code="QTC_UPGRADE_RECOVERY_MANIFEST_INVALID")
        public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ARTIFACT_INVALID") from exc
    if (not qtc._hex(public_key, 64)
            or upgrade_state["previous"].get("owner_public_key") != public_key):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_OWNER_KEY_INVALID")
    source_materialization = current_plan["bundle"]["source_materialization"]
    _verify_published_artifacts(
        current_plan, manifest, public_key,
        source_bundle_digest=source_materialization["sha256"],
        source_bundle_size=source_materialization["size"], check_expiry=False)
    if (p.digest(manifest) != publication.get("manifest_digest")
            or source_materialization["sha256"]
            != failed.get("source_bundle_digest")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PUBLICATION_BINDING_INVALID")
    try:
        qli_policy, qli_digest = load()
        require_complete_qli_policy(qli_policy)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_POLICY_INVALID") from exc
    recovery = upgrade_state["recovery"]
    if (qli_policy.get("source_head") != recovery.get("effective_source_commit")
            or qli_policy.get("source_tree")
            != recovery.get("effective_source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_INTERMEDIATE_SOURCE_INVALID")
    checkout = Path(qli_policy.get("checkout", ""))
    if checkout != QUALIFICATION_CHECKOUT or not checkout.is_dir() or checkout.is_symlink():
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKOUT_CUSTODY_INVALID")
    observed_checkout = qtc.source_identity(checkout, allow_non_owner=True)
    expected_checkout = {
        "repository": "https://github.com/" + qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "commit": qli_policy["source_head"],
        "tree": qli_policy["source_tree"],
        "dirty": False,
    }
    if {key: observed_checkout.get(key) for key in expected_checkout} != expected_checkout:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_INTERMEDIATE_SOURCE_INVALID")
    checkout_info = checkout.stat()
    if (checkout_info.st_uid != qli_policy.get("executor_uid")
            or stat.S_IMODE(checkout_info.st_mode) & 0o022):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKOUT_CUSTODY_INVALID")
    if (not PROTECTED_STAGED_SOURCE.is_dir()
            or PROTECTED_STAGED_SOURCE.is_symlink()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_REQUIRED")
    observed_source = qtc.source_identity(PROTECTED_STAGED_SOURCE, allow_non_owner=True)
    expected_source = current_plan["source_identity"]
    if {key: observed_source.get(key) for key in expected_source} != expected_source:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_BINDING_INVALID")
    _verify_protected_git_source(current_plan, root=PROTECTED_STAGED_SOURCE,
                                 owner=PUBLISHER_OWNER)
    enrollment = _enrollment_state()
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != transaction_id
            or enrollment.get("reason_codes")
            != ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"]
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(qli_policy)
    if (qli_policy.get("workspace") != ledger_workspace
            or qli_policy.get("c3", {}).get("workspace") != ledger_workspace
            or qli_policy.get("anchor", {}).get("workspace") != ledger_workspace):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID")
    previous_root = UPGRADE_TRANSACTION_ROOT / transaction_id / "previous"
    preserved_binding = _read_fixed_json(
        previous_root / "binding.json", mode=0o600,
        code="QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    if preserved_binding != upgrade_state["previous"]:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    previous_recovery = recovery.get("failed_transaction_id")
    if (not isinstance(previous_recovery, str)
            or previous_recovery == transaction_id
            or not (UPGRADE_TRANSACTION_ROOT / previous_recovery).is_dir()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_LINEAGE_INVALID")
    interrupted_upgrade = {
        "failed_transaction_id": transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_reason_codes": ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"],
        "failed_phase": "02_qli_policy",
        "failed_state_digest": p.digest(upgrade_state),
        "intermediate_source_commit": qli_policy["source_head"],
        "intermediate_source_tree": qli_policy["source_tree"],
    }
    if p.digest(qli_policy) != recovery.get("effective_qli_policy_digest"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_POLICY_INVALID")
    prior_root = (UPGRADE_TRANSACTION_ROOT
                  / recovery["failed_transaction_id"] / "previous")
    preserved_binding = _read_fixed_json(
        prior_root / "binding.json", mode=0o600,
        code="QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    if preserved_binding != upgrade_state["previous"]:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    preserved_qli = _read_fixed_json(
        prior_root / "qli-policy.json", mode=0o644,
        code="QTC_UPGRADE_RECOVERY_PREVIOUS_QLI_INVALID")
    preserved_qtc = _read_fixed_json(
        prior_root / "qtc-provisioning.json", mode=0o644,
        code="QTC_UPGRADE_RECOVERY_PREVIOUS_QTC_INVALID")
    require_complete_qli_policy(preserved_qli)
    current_qtc = _read_fixed_json(
        qtc.POLICY_PATH, mode=0o644,
        code="QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
    if (p.canonical(current_qtc) != p.canonical(preserved_qtc)
            or _file_digest(qtc.POLICY_PATH)
            != recovery.get("effective_qtc_policy_digest")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID")
    try:
        qtc.load_provisioning_policy(
            preserved_qli, p.digest(preserved_qli), allow_administrator=True)
    except qtc.QTCError as exc:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QTC_POLICY_INVALID") from exc
    qtc_policy = current_qtc
    details = {
        "publication": publication, "plan": current_plan, "manifest": manifest,
        "public_key": public_key, "enrollment": enrollment,
        "qli_policy": qli_policy, "qli_digest": qli_digest,
        "qtc_policy": qtc_policy, "qtc_digest": p.digest(qtc_policy),
        "interrupted_upgrade": interrupted_upgrade,
    }
    return upgrade_state["previous"], details


def _checkout_conflict_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict,
) -> tuple[dict, dict]:
    """Bind one exact package to the preserved intermediate checkout failure."""
    previous, details = _checkout_conflict_effective_binding(upgrade_state)
    failed = upgrade_state["replacement"]
    if (not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")
            or (plan.get("scope") or {}).get("interrupted_upgrade")
            != details["interrupted_upgrade"]):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    old_recovery = upgrade_state["recovery"]
    observed_failure = {
        "code": "QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT",
        "phase": "02_qli_policy",
        "transaction_id": upgrade_state["transaction_id"],
        "plan_id": failed["plan_id"],
        "cause": "the protected executor checkout remained at the previous failed recovery source",
    }
    recovery = {
        "mode": UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
        "failed_transaction_id": upgrade_state["transaction_id"],
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"],
        "lineage_reason_codes": list(old_recovery.get("failed_reason_codes") or []),
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": details["publication"]["transaction_id"],
        "effective_qli_policy_digest": details["qli_digest"],
        "effective_qtc_policy_digest": _file_digest(qtc.POLICY_PATH),
        "enrollment_status": details["enrollment"]["status"],
        "effective_source_commit": failed["source_commit"],
        "effective_source_tree": failed["source_tree"],
        "intermediate_source_commit": details["qli_policy"]["source_head"],
        "intermediate_source_tree": details["qli_policy"]["source_tree"],
        "authority_epoch": details["qli_policy"].get("authority_epoch"),
        "delegation_revision": details["qli_policy"].get("delegation_revision"),
        "enrollment_phase_digest": p.digest(details["enrollment"].get("phases") or {}),
        "observed_failure": observed_failure,
        "effective_c3_ledger_workspace": details["qli_policy"]["workspace"],
        "prior_recovery_transaction_id": old_recovery["failed_transaction_id"],
        "prior_recovery_digest": p.digest(old_recovery),
        "operational_failure": observed_failure,
        "attempt_history": list(upgrade_state.get("attempt_history") or [])
        + [observed_failure],
    }
    details["recovery"] = recovery
    return previous, details


def _unit_transition_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict) -> tuple[dict, dict]:
    """Bind a replacement to the observed legacy unit-transition checkpoint.

    The failed transaction already published and materialized its replacement.
    The only supported next step is a new, explicitly authorized package whose
    predecessor is re-read from protected state and whose admission is tied to
    the one legacy v1 service-unit record that lacked ``history``.  No generic
    recovery is opened by this compatibility path.
    """
    if _recovery_checkpoint_kind(upgrade_state) != UPGRADE_RECOVERY_UNIT_TRANSITION_MODE:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    failed = upgrade_state.get("replacement")
    failed_transaction_id = upgrade_state.get("transaction_id")
    if (not isinstance(failed, dict)
            or not isinstance(failed_transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", failed_transaction_id)
            or not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REPLACEMENT_INVALID")
    if (upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_BOUNDARY_INVALID")
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTS_INVALID")
    transaction = UPGRADE_TRANSACTION_ROOT / failed_transaction_id
    previous_root = transaction / "previous"
    if (transaction.is_symlink() or not transaction.is_dir()
            or previous_root.is_symlink() or not previous_root.is_dir()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    old_state_binding = _read_fixed_json(
        previous_root / "binding.json", mode=0o600,
        code="QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    if old_state_binding != upgrade_state.get("previous"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    if not _legacy_service_unit_transition_is_bound():
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_UNIT_TRANSITION_INVALID")

    previous, details = _historical_installation_binding()
    publication = details["publication"]
    current_plan = details["plan"]
    enrollment = details.get("enrollment")
    qli_policy = details.get("qli_policy")
    qli_digest = details.get("qli_digest")
    qtc_policy = details.get("qtc_policy")
    if (previous.get("publication_transaction_id") != failed_transaction_id
            or previous.get("package_identity") != failed.get("package_identity")
            or previous.get("plan_id") != failed.get("plan_id")
            or previous.get("plan_digest") != failed.get("plan_digest")
            or previous.get("bundle_digest") != failed.get("bundle_digest")
            or previous.get("source_bundle_digest") != failed.get("source_bundle_digest")
            or previous.get("source_commit") != failed.get("source_commit")
            or previous.get("source_tree") != failed.get("source_tree")
            or publication.get("transaction_id") != failed_transaction_id
            or publication.get("package_identity") != failed.get("package_identity")
            or publication.get("plan_id") != failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTIVE_BINDING_INVALID")
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != failed_transaction_id
            or enrollment.get("reason_codes") != [UNIT_TRANSITION_FAILURE_CODE]
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")
    phases = enrollment.get("phases")
    readiness = phases.get("07_readiness") if isinstance(phases, dict) else None
    if (not isinstance(phases, dict) or not isinstance(readiness, dict)
            or readiness.get("status") != "BLOCKED"
            or readiness.get("reason_codes") != [UNIT_TRANSITION_FAILURE_CODE]):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    if (not isinstance(qli_policy, dict) or not isinstance(qli_digest, str)
            or not isinstance(qtc_policy, dict)
            or qli_policy.get("source_head") != failed.get("source_commit")
            or qli_policy.get("source_tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_POLICY_BINDING_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(qli_policy)
    if (qli_policy.get("workspace") != ledger_workspace
            or qli_policy.get("c3", {}).get("workspace") != ledger_workspace
            or qli_policy.get("anchor", {}).get("workspace") != ledger_workspace):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID")

    phase_digest = p.digest(phases)
    transition_digest = _file_digest(qtc.SERVICE_UNIT_TRANSITION_STATE)
    observed_failure = {
        "code": UNIT_TRANSITION_FAILURE_CODE,
        "phase": "07_readiness",
        "transaction_id": failed_transaction_id,
        "plan_id": failed.get("plan_id"),
        "enrollment_plan_id": enrollment.get("plan_id"),
        "service_unit_transition_digest": transition_digest,
    }
    recovery = {
        "mode": UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": [UNIT_TRANSITION_FAILURE_CODE],
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": publication["transaction_id"],
        "effective_qli_policy_digest": qli_digest,
        "effective_qtc_policy_digest": _file_digest(qtc.POLICY_PATH),
        "enrollment_status": enrollment["status"],
        "effective_source_commit": current_plan["source_identity"]["commit"],
        "effective_source_tree": current_plan["source_identity"]["tree"],
        "authority_epoch": qli_policy.get("authority_epoch"),
        "delegation_revision": qli_policy.get("delegation_revision"),
        "enrollment_phase_digest": phase_digest,
        "observed_failure": observed_failure,
        "effective_c3_ledger_workspace": ledger_workspace,
        "prior_recovery_transaction_id": failed_transaction_id,
        "prior_recovery_digest": p.digest(upgrade_state),
    }
    details["recovery"] = recovery
    return previous, details


def _administrative_readback_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict) -> tuple[dict, dict]:
    """Bind a replacement to the later, explicitly supported P4 checkpoint.

    The earlier recovery transaction has already become the effective
    installation.  This path therefore validates that live installation and
    its enrollment phases first, then records it as the immediate predecessor
    of a new recovery transaction.  It is deliberately separate from the
    policy-signature recovery path and cannot admit an arbitrary blocked state.
    """
    if _recovery_checkpoint_kind(upgrade_state) != UPGRADE_RECOVERY_ADMIN_READ_MODE:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    failed = upgrade_state.get("replacement")
    old_recovery = upgrade_state.get("recovery")
    failed_transaction_id = upgrade_state.get("transaction_id")
    if (not isinstance(failed, dict) or not isinstance(old_recovery, dict)
            or old_recovery.get("mode") != UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE
            or old_recovery.get("failed_reason_codes") != ["QTC_POLICY_SIGNATURE_INVALID"]
            or not isinstance(failed_transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", failed_transaction_id)
            or not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REPLACEMENT_INVALID")
    if (upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_BOUNDARY_INVALID")
    required_effects = {
        "failed_upgrade_preserved", "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTS_INVALID")
    prior_transaction_id = old_recovery.get("failed_transaction_id")
    prior_transaction = UPGRADE_TRANSACTION_ROOT / str(prior_transaction_id)
    if (not isinstance(prior_transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", prior_transaction_id)
            or prior_transaction_id == failed_transaction_id
            or prior_transaction.is_symlink() or not prior_transaction.is_dir()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_LINEAGE_INVALID")

    previous, details = _historical_installation_binding()
    publication = details["publication"]
    current_plan = details["plan"]
    enrollment = details.get("enrollment")
    qli_policy = details.get("qli_policy")
    qli_digest = details.get("qli_digest")
    qtc_policy = details.get("qtc_policy")
    if (previous.get("publication_transaction_id") != failed_transaction_id
            or previous.get("package_identity") != failed.get("package_identity")
            or previous.get("plan_id") != failed.get("plan_id")
            or previous.get("plan_digest") != failed.get("plan_digest")
            or previous.get("bundle_digest") != failed.get("bundle_digest")
            or previous.get("source_bundle_digest") != failed.get("source_bundle_digest")
            or previous.get("source_commit") != failed.get("source_commit")
            or previous.get("source_tree") != failed.get("source_tree")
            or publication.get("transaction_id") != failed_transaction_id
            or publication.get("package_identity") != failed.get("package_identity")
            or publication.get("plan_id") != failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTIVE_BINDING_INVALID")
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != failed_transaction_id
            or enrollment.get("reason_codes") != ["P4_ANCHOR_UNAVAILABLE"]
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")
    phases = enrollment.get("phases")
    readiness = phases.get("07_readiness") if isinstance(phases, dict) else None
    if (not isinstance(phases, dict) or not isinstance(readiness, dict)
            or readiness.get("status") != "BLOCKED"
            or readiness.get("reason_codes") != ["P4_ANCHOR_UNAVAILABLE"]):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    if (not isinstance(qli_policy, dict) or not isinstance(qli_digest, str)
            or not isinstance(qtc_policy, dict)
            or qli_policy.get("source_head") != failed.get("source_commit")
            or qli_policy.get("source_tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_POLICY_BINDING_INVALID")

    phase_digest = p.digest(phases)
    observed_failure = {
        "code": "P4_ANCHOR_UNAVAILABLE",
        "phase": "07_readiness",
        "transaction_id": failed_transaction_id,
        "plan_id": failed.get("plan_id"),
        "enrollment_plan_id": enrollment.get("plan_id"),
    }
    recovery = {
        "mode": UPGRADE_RECOVERY_ADMIN_READ_MODE,
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": publication["transaction_id"],
        "effective_qli_policy_digest": qli_digest,
        "effective_qtc_policy_digest": _file_digest(qtc.POLICY_PATH),
        "enrollment_status": enrollment["status"],
        "effective_source_commit": current_plan["source_identity"]["commit"],
        "effective_source_tree": current_plan["source_identity"]["tree"],
        "authority_epoch": qli_policy.get("authority_epoch"),
        "delegation_revision": qli_policy.get("delegation_revision"),
        "enrollment_phase_digest": phase_digest,
        "observed_failure": observed_failure,
        "prior_recovery_transaction_id": prior_transaction_id,
        "prior_recovery_digest": p.digest(old_recovery),
    }
    details["recovery"] = recovery
    return previous, details


def _source_contract_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict) -> tuple[dict, dict]:
    """Bind a replacement to the observed complete-policy readback defect.

    This is a one-checkpoint migration for the enrollment that failed after
    the package was already published and materialized.  The old recovery
    object, current publication, current policies, completed phases and C3
    workspace are all re-read before a new package can be authorized.  The
    legacy ``KeyError`` text is accepted only as this fully bound checkpoint;
    it is never a general retry reason.
    """
    if _recovery_checkpoint_kind(upgrade_state) != UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    failed = upgrade_state.get("replacement")
    old_recovery = upgrade_state.get("recovery")
    failed_transaction_id = upgrade_state.get("transaction_id")
    if (not isinstance(failed, dict) or not isinstance(old_recovery, dict)
            or old_recovery.get("mode") != UPGRADE_RECOVERY_OPERATIONAL_MODE
            or not isinstance(failed_transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", failed_transaction_id)
            or not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REPLACEMENT_INVALID")
    if (upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_BOUNDARY_INVALID")
    required_effects = {
        "failed_upgrade_preserved", "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTS_INVALID")

    previous_transaction = UPGRADE_TRANSACTION_ROOT / old_recovery.get(
        "failed_transaction_id", "")
    if (old_recovery.get("failed_transaction_id") == failed_transaction_id
            or not isinstance(old_recovery.get("failed_transaction_id"), str)
            or not __import__("re").fullmatch(
                r"[a-f0-9]{64}", old_recovery["failed_transaction_id"])
            or previous_transaction.is_symlink()
            or not previous_transaction.is_dir()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_LINEAGE_INVALID")
    current_transaction = UPGRADE_TRANSACTION_ROOT / failed_transaction_id
    previous_root = current_transaction / "previous"
    if (current_transaction.is_symlink() or not current_transaction.is_dir()
            or previous_root.is_symlink() or not previous_root.is_dir()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    preserved_recovery = _read_fixed_json(
        previous_root / "recovery-checkpoint.json", mode=0o600,
        code="QTC_UPGRADE_RECOVERY_HISTORY_INVALID")
    if preserved_recovery != old_recovery:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_HISTORY_INVALID")

    previous, details = _historical_installation_binding()
    publication = details["publication"]
    current_plan = details["plan"]
    enrollment = details.get("enrollment")
    qli_policy = details.get("qli_policy")
    qli_digest = details.get("qli_digest")
    qtc_policy = details.get("qtc_policy")
    binding_fields = (
        "package_identity", "plan_id", "plan_digest", "bundle_digest",
        "source_bundle_digest", "source_commit", "source_tree",
    )
    if any(previous.get(key) != failed.get(key) for key in binding_fields):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTIVE_BINDING_INVALID")
    if (publication.get("transaction_id") != failed_transaction_id
            or publication.get("package_identity") != failed.get("package_identity")
            or publication.get("plan_id") != failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTIVE_BINDING_INVALID")
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != failed_transaction_id
            or enrollment.get("reason_codes")
            != [LEGACY_SOURCE_CONTRACT_FAILURE_CODE]
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")
    phases = enrollment.get("phases")
    if not isinstance(phases, dict):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    for phase in ("01_trust", "02_qli_policy", "03_containment",
                  "04_identities", "05_custody", "06_delegation"):
        value = phases.get(phase)
        if (not isinstance(value, dict)
                or value.get("status") not in {"CREATED", "REUSED", "TRANSITIONED"}):
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    readiness = phases.get("07_readiness")
    if (not isinstance(readiness, dict)
            or readiness.get("status") != "BLOCKED"
            or readiness.get("reason_codes")
            != [LEGACY_SOURCE_CONTRACT_FAILURE_CODE]):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    if (not isinstance(qli_policy, dict) or not isinstance(qli_digest, str)
            or not isinstance(qtc_policy, dict)
            or qli_policy.get("source_head") != failed.get("source_commit")
            or qli_policy.get("source_tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_POLICY_BINDING_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(qli_policy)
    if (qli_policy.get("workspace") != ledger_workspace
            or qli_policy.get("c3", {}).get("workspace") != qli_policy.get("workspace")
            or qli_policy.get("anchor", {}).get("workspace") != qli_policy.get("workspace")
            or old_recovery.get("effective_c3_ledger_workspace") != ledger_workspace):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID")
    if (not PROTECTED_STAGED_SOURCE.is_dir()
            or PROTECTED_STAGED_SOURCE.is_symlink()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_REQUIRED")
    observed_source = qtc.source_identity(PROTECTED_STAGED_SOURCE, allow_non_owner=True)
    expected_source = current_plan["source_identity"]
    if {key: observed_source.get(key) for key in
            ("repository", "branch", "commit", "tree", "dirty")} != {
                key: expected_source.get(key) for key in
                ("repository", "branch", "commit", "tree", "dirty")}:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_SOURCE_BINDING_INVALID")
    _verify_protected_git_source(current_plan, root=PROTECTED_STAGED_SOURCE,
                                 owner=PUBLISHER_OWNER)

    phase_digest = p.digest(phases)
    observed_failure = {
        "code": SOURCE_CONTRACT_FAILURE_CODE,
        "legacy_reason_code": LEGACY_SOURCE_CONTRACT_FAILURE_CODE,
        "phase": "07_readiness",
        "transaction_id": failed_transaction_id,
        "plan_id": failed.get("plan_id"),
        "enrollment_plan_id": enrollment.get("plan_id"),
        "policy_workspace": qli_policy["workspace"],
        "c3_ledger_workspace": ledger_workspace,
        "cause": "protocol observer used QL-I policy for QTC-only service pins",
    }
    recovery = {
        "mode": UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": [SOURCE_CONTRACT_FAILURE_CODE],
        "lineage_reason_codes": list(old_recovery.get("failed_reason_codes") or []),
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": publication["transaction_id"],
        "effective_qli_policy_digest": qli_digest,
        "effective_qtc_policy_digest": _file_digest(qtc.POLICY_PATH),
        "enrollment_status": enrollment["status"],
        "effective_source_commit": current_plan["source_identity"]["commit"],
        "effective_source_tree": current_plan["source_identity"]["tree"],
        "authority_epoch": qli_policy.get("authority_epoch"),
        "delegation_revision": qli_policy.get("delegation_revision"),
        "enrollment_phase_digest": phase_digest,
        "observed_failure": observed_failure,
        "effective_c3_ledger_workspace": ledger_workspace,
        "prior_recovery_transaction_id": old_recovery["failed_transaction_id"],
        "prior_recovery_digest": p.digest(old_recovery),
        "attempt_history": list(old_recovery.get("attempt_history") or [])
        + [observed_failure],
    }
    details["recovery"] = recovery
    return previous, details


def _service_start_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict) -> tuple[dict, dict]:
    """Bind a service-start or bounded operational recovery checkpoint."""
    checkpoint_kind = _recovery_checkpoint_kind(upgrade_state)
    if checkpoint_kind not in {
            UPGRADE_RECOVERY_SERVICE_START_MODE,
            UPGRADE_RECOVERY_OPERATIONAL_MODE,
    }:
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    operational_transition = checkpoint_kind == UPGRADE_RECOVERY_OPERATIONAL_MODE
    current_failure = (_latest_operational_failure(upgrade_state)
                       if operational_transition else "QTC_SERVICE_START_FAILED")
    if not _is_repairable_operational_failure(current_failure):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REASON_INVALID")
    failed = upgrade_state.get("replacement")
    old_recovery = upgrade_state.get("recovery")
    failed_transaction_id = upgrade_state.get("transaction_id")
    expected_old_mode = (None if operational_transition
                         else UPGRADE_RECOVERY_ADMIN_READ_MODE)
    if expected_old_mode is None:
        old_mode_valid = (
            isinstance(old_recovery, dict)
            and old_recovery.get("mode") in {
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
            }
            and isinstance(old_recovery.get("failed_reason_codes"), list)
            and len(old_recovery["failed_reason_codes"]) == 1
            and _is_repairable_operational_failure(
                old_recovery["failed_reason_codes"][0]))
        if old_recovery is None and _normal_operational_retry_state_is_bound(upgrade_state):
            old_mode_valid = True
    else:
        old_mode_valid = (
            isinstance(old_recovery, dict)
            and old_recovery.get("mode") == expected_old_mode
            and old_recovery.get("failed_reason_codes")
            == ["P4_ANCHOR_UNAVAILABLE"])
    if (not isinstance(failed, dict) or not old_mode_valid
            or not isinstance(failed_transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", failed_transaction_id)
            or not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REPLACEMENT_INVALID")
    if (upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_BOUNDARY_INVALID")
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if old_recovery is not None:
        required_effects.add("failed_upgrade_preserved")
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTS_INVALID")
    if old_recovery is None:
        interrupted_upgrade = (plan.get("scope") or {}).get("interrupted_upgrade")
        expected_interrupted_upgrade = {
            "failed_transaction_id": failed_transaction_id,
            "failed_package_identity": failed["package_identity"],
            "failed_plan_id": failed["plan_id"],
            "failed_reason_codes": [current_failure],
            "failed_phase": "07_readiness",
            "failed_state_digest": p.digest(upgrade_state),
        }
        if interrupted_upgrade != expected_interrupted_upgrade:
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
        prior_transaction_id = failed_transaction_id
        prior_recovery_digest = p.digest(upgrade_state)
    else:
        prior_transaction_id = old_recovery.get("failed_transaction_id")
        prior_recovery_digest = p.digest(old_recovery)
    prior_transaction = UPGRADE_TRANSACTION_ROOT / str(prior_transaction_id)
    if (not isinstance(prior_transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", prior_transaction_id)
            or (old_recovery is not None
                and prior_transaction_id == failed_transaction_id)
            or prior_transaction.is_symlink() or not prior_transaction.is_dir()):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_LINEAGE_INVALID")

    previous, details = _historical_installation_binding()
    publication = details["publication"]
    current_plan = details["plan"]
    enrollment = details.get("enrollment")
    qli_policy = details.get("qli_policy")
    qli_digest = details.get("qli_digest")
    qtc_policy = details.get("qtc_policy")
    if (previous.get("publication_transaction_id") != failed_transaction_id
            or previous.get("package_identity") != failed.get("package_identity")
            or previous.get("plan_id") != failed.get("plan_id")
            or previous.get("plan_digest") != failed.get("plan_digest")
            or previous.get("bundle_digest") != failed.get("bundle_digest")
            or previous.get("source_bundle_digest") != failed.get("source_bundle_digest")
            or previous.get("source_commit") != failed.get("source_commit")
            or previous.get("source_tree") != failed.get("source_tree")
            or publication.get("transaction_id") != failed_transaction_id
            or publication.get("package_identity") != failed.get("package_identity")
            or publication.get("plan_id") != failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTIVE_BINDING_INVALID")
    if (not isinstance(enrollment, dict)
            or enrollment.get("status") != "ENROLLMENT_RECONCILIATION_REQUIRED"
            or enrollment.get("plan_id") != failed.get("plan_id")
            or enrollment.get("upgrade_transaction_id") != failed_transaction_id
            or enrollment.get("reason_codes") != [current_failure]
            or enrollment.get("production_access") is not False
            or enrollment.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_ENROLLMENT_INVALID")
    phases = enrollment.get("phases")
    readiness = phases.get("07_readiness") if isinstance(phases, dict) else None
    if (not isinstance(phases, dict) or not isinstance(readiness, dict)
            or readiness.get("status") != "BLOCKED"
            or readiness.get("reason_codes") != [current_failure]):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_PHASE_INVALID")
    if (not isinstance(qli_policy, dict) or not isinstance(qli_digest, str)
            or not isinstance(qtc_policy, dict)
            or qli_policy.get("source_head") != failed.get("source_commit")
            or qli_policy.get("source_tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_POLICY_BINDING_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(qli_policy)
    if (qli_policy.get("workspace") != ledger_workspace
            or qli_policy.get("c3", {}).get("workspace") != qli_policy.get("workspace")
            or qli_policy.get("anchor", {}).get("workspace") != qli_policy.get("workspace")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID")

    phase_digest = p.digest(phases)
    observed_failure = {
        "code": current_failure,
        "phase": "07_readiness",
        "transaction_id": failed_transaction_id,
        "plan_id": failed.get("plan_id"),
        "enrollment_plan_id": enrollment.get("plan_id"),
        "policy_workspace": qli_policy["workspace"],
        "c3_ledger_workspace": ledger_workspace,
        "cause": (old_recovery.get("observed_failure", {}).get("cause")
                  if (isinstance(old_recovery, dict)
                      and isinstance(old_recovery.get("observed_failure"), dict))
                  else ("normal-existing-host-upgrade-operational-failure"
                        if old_recovery is None else None)),
    }
    recovery = {
        "mode": (UPGRADE_RECOVERY_OPERATIONAL_MODE
                 if operational_transition else UPGRADE_RECOVERY_SERVICE_START_MODE),
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": [current_failure],
        "lineage_reason_codes": (list(old_recovery.get("failed_reason_codes") or [])
                                  if old_recovery is not None else []),
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": publication["transaction_id"],
        "effective_qli_policy_digest": qli_digest,
        "effective_qtc_policy_digest": _file_digest(qtc.POLICY_PATH),
        "enrollment_status": enrollment["status"],
        "effective_source_commit": current_plan["source_identity"]["commit"],
        "effective_source_tree": current_plan["source_identity"]["tree"],
        "authority_epoch": qli_policy.get("authority_epoch"),
        "delegation_revision": qli_policy.get("delegation_revision"),
        "enrollment_phase_digest": phase_digest,
        "observed_failure": observed_failure,
        "effective_c3_ledger_workspace": ledger_workspace,
        "prior_recovery_transaction_id": prior_transaction_id,
        "prior_recovery_digest": prior_recovery_digest,
        "operational_failure": observed_failure,
        "attempt_history": list(upgrade_state.get("attempt_history") or [])
        + [observed_failure],
    }
    details["recovery"] = recovery
    return previous, details


def _qtc_sleep_recovery_binding(
        plan: dict, package_identity: str, upgrade_state: dict) -> tuple[dict, dict]:
    """Bind a corrected package to the pre-enrollment sleep checkpoint.

    This is the narrowly observed case where the replacement publication and
    QL-I transition completed, but the first readiness attempt failed before
    ``enrollment-state.json`` existed.  The preserved predecessor QTC policy
    is validated against its preserved QL-I policy; the live replacement QL-I
    is separately required to match the failed replacement source.
    """
    if not _legacy_qtc_sleep_retry_state_is_bound(upgrade_state):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    failed = upgrade_state["replacement"]
    failed_transaction_id = upgrade_state["transaction_id"]
    if (not isinstance(package_identity, str)
            or package_identity == failed.get("package_identity")
            or plan.get("plan_id") == failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_REPLACEMENT_INVALID")
    expected_interrupted_upgrade = {
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_reason_codes": ["QTC_SLEEP_UNAVAILABLE"],
        "failed_phase": "07_readiness",
        "failed_state_digest": p.digest(upgrade_state),
    }
    if ((plan.get("scope") or {}).get("interrupted_upgrade")
            != expected_interrupted_upgrade):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID")
    if (upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_BOUNDARY_INVALID")
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTS_INVALID")

    previous, details = _historical_installation_binding()
    if (previous != upgrade_state.get("previous")
            or details["publication"].get("transaction_id") != failed_transaction_id
            or details["publication"].get("package_identity")
            != failed.get("package_identity")
            or details["publication"].get("plan_id") != failed.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_EFFECTIVE_BINDING_INVALID")
    current_qli, current_qli_digest = load()
    require_complete_qli_policy(current_qli)
    if (current_qli.get("source_head") != failed.get("source_commit")
            or current_qli.get("source_tree") != failed.get("source_tree")):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_QLI_BINDING_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(current_qli)
    if (current_qli.get("workspace") != ledger_workspace
            or current_qli.get("c3", {}).get("workspace") != ledger_workspace
            or current_qli.get("anchor", {}).get("workspace") != ledger_workspace):
        raise EnrollmentError("QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID")

    observed_failure = {
        "code": "QTC_SLEEP_UNAVAILABLE",
        "phase": "07_readiness",
        "transaction_id": failed_transaction_id,
        "plan_id": failed.get("plan_id"),
        "policy_workspace": current_qli["workspace"],
        "c3_ledger_workspace": ledger_workspace,
        "cause": "trusted WSL Coreutils sleep binary was rejected by the pre-repair hard-link custody predicate",
    }
    recovery = {
        "mode": UPGRADE_RECOVERY_OPERATIONAL_MODE,
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed["package_identity"],
        "failed_plan_id": failed["plan_id"],
        "failed_plan_digest": failed["plan_digest"],
        "failed_bundle_digest": failed["bundle_digest"],
        "failed_source_bundle_digest": failed["source_bundle_digest"],
        "failed_source_commit": failed["source_commit"],
        "failed_source_tree": failed["source_tree"],
        "failed_reason_codes": ["QTC_SLEEP_UNAVAILABLE"],
        "lineage_reason_codes": ["QTC_SLEEP_UNAVAILABLE"],
        "completed_effects": sorted(upgrade_state.get("effects") or []),
        "preserved_paths": sorted(upgrade_state.get("preserved_paths") or []),
        "effective_publication_transaction_id": details["publication"]["transaction_id"],
        "effective_qli_policy_digest": current_qli_digest,
        "effective_qtc_policy_digest": _file_digest(qtc.POLICY_PATH),
        "enrollment_status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "effective_source_commit": failed["source_commit"],
        "effective_source_tree": failed["source_tree"],
        "authority_epoch": current_qli.get("authority_epoch"),
        "delegation_revision": current_qli.get("delegation_revision"),
        "enrollment_phase_digest": p.digest({
            "status": "BLOCKED", "reason_codes": ["QTC_SLEEP_UNAVAILABLE"]}),
        "observed_failure": observed_failure,
        "effective_c3_ledger_workspace": ledger_workspace,
        "prior_recovery_transaction_id": failed_transaction_id,
        "prior_recovery_digest": p.digest(upgrade_state),
        "operational_failure": observed_failure,
        "attempt_history": [observed_failure],
    }
    details["recovery"] = recovery
    return previous, details


def _historical_upgrade_binding_for_retry(plan: dict, package_identity: str,
                                          upgrade_state: dict) -> tuple[dict, dict]:
    """Re-read the preserved old installation after an interrupted switch.

    Once replacement writes begin, the live publication record intentionally
    becomes PUBLISHING and may contain a mixed-but-not-ready set of files.  A
    retry must therefore bind to the durable historical copies, never infer
    the previous version from that mixed live view.
    """
    recovery_retry = (
        upgrade_state.get("status") == "RECONCILIATION_REQUIRED"
        and (isinstance(upgrade_state.get("recovery"), dict)
             or _normal_operational_retry_state_is_bound(upgrade_state))
    )
    if (upgrade_state.get("status") not in {
            "HISTORICAL_PRESERVED", "PUBLISHED", "SOURCE_MATERIALIZED",
            "ENROLLMENT_RECONCILIATION", "COMPLETED"}
            and not recovery_retry
            or upgrade_state.get("replacement", {}).get("package_identity") != package_identity
            or upgrade_state.get("replacement", {}).get("plan_id") != plan.get("plan_id")):
        raise EnrollmentError("QTC_UPGRADE_RECONCILIATION_REQUIRED")
    previous_root = (UPGRADE_TRANSACTION_ROOT / upgrade_state["transaction_id"] / "previous")
    previous = _read_fixed_json(
        previous_root / "binding.json", mode=0o600,
        code="QTC_UPGRADE_PREVIOUS_BINDING_INVALID")
    old_plan = _read_fixed_json(
        previous_root / "plan.json", mode=0o600,
        code="QTC_UPGRADE_PREVIOUS_PLAN_INVALID")
    old_manifest = _read_fixed_json(
        previous_root / "staging-manifest.json", mode=0o600,
        code="QTC_UPGRADE_PREVIOUS_MANIFEST_INVALID")
    old_key_path = previous_root / "owner-approval.pub"
    _fixed_regular(old_key_path, mode=0o644, code="QTC_UPGRADE_PREVIOUS_KEY_INVALID")
    old_key = old_key_path.read_text(encoding="ascii").strip()
    old_publication = _read_fixed_json(
        previous_root / "publication-state.json", mode=0o600,
        code="QTC_UPGRADE_PREVIOUS_PUBLICATION_INVALID")
    if (old_publication.get("status") != "PUBLISHED"
            or old_publication.get("package_identity") != previous.get("package_identity")
            or old_publication.get("plan_id") != old_plan.get("plan_id")
            or old_publication.get("plan_digest") != _plan_digest(old_plan)
            or old_publication.get("bundle_digest") != p.digest(old_plan["bundle"])
            or old_publication.get("manifest_digest") != p.digest(old_manifest)):
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_PUBLICATION_BINDING_INVALID")
    _validate_staging_manifest(
        old_plan, old_manifest, old_key, check_expiry=False,
        allow_upgrade=isinstance(old_manifest, dict)
        and "upgrade_authorization" in old_manifest)
    old_bundle = previous_root / "reviewed-source.bundle"
    materialization = old_plan["bundle"]["source_materialization"]
    old_info = _fixed_regular(old_bundle, mode=0o600,
                              code="QTC_UPGRADE_PREVIOUS_SOURCE_BUNDLE_INVALID")
    if (old_info.st_size != materialization["size"]
            or _file_digest(old_bundle) != materialization["sha256"]):
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_SOURCE_BUNDLE_INVALID")
    if (previous.get("plan_id") != old_plan.get("plan_id")
            or previous.get("plan_digest") != _plan_digest(old_plan)
            or previous.get("bundle_digest") != p.digest(old_plan["bundle"])
            or previous.get("source_bundle_digest") != materialization["sha256"]
            or previous.get("owner_public_key") != old_key):
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_BINDING_INVALID")
    return previous, {"plan": old_plan, "manifest": old_manifest,
                      "public_key": old_key, "enrollment": _enrollment_state(),
                      "qli_policy": None, "qli_digest": previous.get("qli_policy_digest")}


def _fsync_directory(path: Path) -> None:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except OSError as exc:
        raise EnrollmentError("QTC_PUBLICATION_DURABILITY_FAILED") from exc
    try:
        os.fsync(fd)
    except OSError as exc:
        raise EnrollmentError("QTC_PUBLICATION_DURABILITY_FAILED") from exc
    finally:
        os.close(fd)


def _publish_payload(destination: Path, payload: bytes, *, mode: int,
                     transaction_id: str, expected_digest: str) -> None:
    """Publish one regular file without replacing an existing destination."""
    if destination.exists() or destination.is_symlink():
        raise EnrollmentError("QTC_PUBLICATION_DESTINATION_CONFLICT")
    _check_ancestor_custody(destination.parent, PUBLISHER_OWNER)
    temporary = destination.parent / (".qtc-publish-" + transaction_id + "-" + destination.name)
    fd = -1
    created = False
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600)
        created = True
        os.fchmod(fd, mode)
        if PUBLISHER_OWNER != os.geteuid():
            os.fchown(fd, PUBLISHER_OWNER, -1)
        offset = 0
        while offset < len(payload):
            written = os.write(fd, payload[offset:])
            if written <= 0:
                raise OSError("short publication write")
            offset += written
        os.fsync(fd)
        os.close(fd)
        fd = -1
        if _file_digest(temporary) != expected_digest:
            raise EnrollmentError("QTC_PUBLICATION_DIGEST_MISMATCH")
        try:
            os.link(temporary, destination, follow_symlinks=False)
        except FileExistsError as exc:
            raise EnrollmentError("QTC_PUBLICATION_DESTINATION_CONFLICT") from exc
        temporary.unlink()
        created = False
        _fsync_directory(destination.parent)
        _fixed_regular(destination, mode=mode,
                       code="QTC_PUBLICATION_CUSTODY_INVALID")
    except EnrollmentError:
        raise
    except OSError as exc:
        raise EnrollmentError("QTC_PUBLICATION_WRITE_FAILED") from exc
    finally:
        if fd >= 0:
            os.close(fd)
        if created:
            temporary.unlink(missing_ok=True)


def _publish_file(source: Path, destination: Path, *, mode: int,
                  transaction_id: str, expected_digest: str, expected_size: int,
                  source_mode: int = 0o600) -> None:
    """Stream one verified source file without a second in-memory package copy."""
    if destination.exists() or destination.is_symlink():
        raise EnrollmentError("QTC_PUBLICATION_DESTINATION_CONFLICT")
    _check_ancestor_custody(destination.parent, PUBLISHER_OWNER)
    source_info = _fixed_regular(source, mode=source_mode,
                                code="QTC_PUBLICATION_SOURCE_CUSTODY_INVALID")
    if source_info.st_size != expected_size:
        raise EnrollmentError("QTC_PUBLICATION_SOURCE_CHANGED")
    temporary = destination.parent / (".qtc-publish-" + transaction_id + "-" + destination.name)
    source_fd = target_fd = -1
    created = False
    try:
        source_fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        before = os.fstat(source_fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != \
                (source_info.st_dev, source_info.st_ino, source_info.st_size, source_info.st_mtime_ns):
            raise EnrollmentError("QTC_PUBLICATION_SOURCE_CHANGED")
        target_fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                            0o600)
        created = True
        os.fchmod(target_fd, mode)
        if PUBLISHER_OWNER != os.geteuid():
            os.fchown(target_fd, PUBLISHER_OWNER, -1)
        digest = hashlib.sha256()
        remaining = expected_size
        while remaining:
            chunk = os.read(source_fd, min(128 * 1024, remaining))
            if not chunk:
                raise EnrollmentError("QTC_PUBLICATION_SOURCE_READ_FAILED")
            digest.update(chunk)
            offset = 0
            while offset < len(chunk):
                written = os.write(target_fd, chunk[offset:])
                if written <= 0:
                    raise OSError("short publication write")
                offset += written
            remaining -= len(chunk)
        after = os.fstat(source_fd)
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                or digest.hexdigest() != expected_digest):
            raise EnrollmentError("QTC_PUBLICATION_SOURCE_CHANGED")
        os.fsync(target_fd)
        os.close(target_fd)
        target_fd = -1
        os.close(source_fd)
        source_fd = -1
        try:
            os.link(temporary, destination, follow_symlinks=False)
        except FileExistsError as exc:
            raise EnrollmentError("QTC_PUBLICATION_DESTINATION_CONFLICT") from exc
        temporary.unlink()
        created = False
        _fsync_directory(destination.parent)
        _fixed_regular(destination, mode=mode, code="QTC_PUBLICATION_CUSTODY_INVALID")
    except EnrollmentError:
        raise
    except OSError as exc:
        raise EnrollmentError("QTC_PUBLICATION_WRITE_FAILED") from exc
    finally:
        if source_fd >= 0:
            os.close(source_fd)
        if target_fd >= 0:
            os.close(target_fd)
        if created:
            temporary.unlink(missing_ok=True)


def _verify_published_artifacts(plan: dict, manifest_value: dict, public_key: str,
                                *, source_bundle_digest: str, source_bundle_size: int,
                                check_expiry: bool = True) -> None:
    owner_authorization = plan.get("owner_authorization", {})
    if owner_authorization.get("status") == "OWNER_AUTHORIZATION_REQUIRED":
        expected_plan = _derive_approved_plan(plan)
    elif owner_authorization.get("status") == "OWNER_APPROVED":
        expected_plan = plan
    else:
        raise EnrollmentError("QTC_PUBLICATION_PLAN_BINDING_INVALID")
    _fixed_regular(PROTECTED_PLAN, mode=0o600, code="QTC_PUBLICATION_PLAN_CUSTODY_INVALID")
    _fixed_regular(OWNER_APPROVAL_PUBLIC_KEY_PATH, mode=0o644,
                   code="QTC_PUBLICATION_KEY_CUSTODY_INVALID")
    _fixed_regular(PROTECTED_STAGING_MANIFEST, mode=0o600,
                   code="QTC_PUBLICATION_MANIFEST_CUSTODY_INVALID")
    _fixed_regular(PROTECTED_SOURCE_MATERIALIZATION, mode=0o600,
                   code="QTC_PUBLICATION_SOURCE_CUSTODY_INVALID")
    try:
        observed_plan = p.decode(PROTECTED_PLAN.read_bytes())
        observed_manifest = p.decode(PROTECTED_STAGING_MANIFEST.read_bytes())
        observed_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_PUBLICATION_READBACK_INVALID") from exc
    if observed_plan != expected_plan or observed_key != public_key:
        raise EnrollmentError("QTC_PUBLICATION_READBACK_MISMATCH")
    _validate_staging_manifest(
        plan, observed_manifest, observed_key, check_expiry=check_expiry,
        allow_upgrade=isinstance(observed_manifest, dict)
        and "upgrade_authorization" in observed_manifest)
    if p.canonical(observed_manifest) != p.canonical(manifest_value):
        raise EnrollmentError("QTC_PUBLICATION_READBACK_MISMATCH")
    source_info = PROTECTED_SOURCE_MATERIALIZATION.stat()
    if (source_info.st_size != source_bundle_size
            or _file_digest(PROTECTED_SOURCE_MATERIALIZATION) != source_bundle_digest):
        raise EnrollmentError("QTC_PUBLICATION_SOURCE_MISMATCH")


def _require_publication_ready(plan: dict) -> dict:
    state = _publication_state_read()
    if state is None or state["status"] != "PUBLISHED":
        raise EnrollmentError("QTC_PUBLICATION_NOT_READY")
    if (state["plan_id"] != plan["plan_id"]
            or state["plan_digest"] != _plan_digest(plan)
            or state["bundle_digest"] != p.digest(plan["bundle"])):
        raise EnrollmentError("QTC_PUBLICATION_PLAN_MISMATCH")
    try:
        manifest_value = p.decode(PROTECTED_STAGING_MANIFEST.read_bytes())
        public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_PUBLICATION_READBACK_INVALID") from exc
    source_materialization = plan["bundle"]["source_materialization"]
    if state["manifest_digest"] != p.digest(manifest_value):
        raise EnrollmentError("QTC_PUBLICATION_MANIFEST_MISMATCH")
    _verify_published_artifacts(
        plan, manifest_value, public_key,
        source_bundle_digest=source_materialization["sha256"],
        source_bundle_size=source_materialization["size"])
    return state


def _ensure_fixed_enrollment_entrypoint(plan: dict) -> None:
    source = PROTECTED_STAGED_SOURCE / "scripts/dev/lite/qli-enroll"
    expected = plan["bundle"]["file_digests"].get("scripts/dev/lite/qli-enroll")
    if not isinstance(expected, str):
        raise EnrollmentError("QTC_ENROLLMENT_ENTRYPOINT_BINDING_INVALID")
    if ENROLLMENT_ENTRYPOINT.exists() or ENROLLMENT_ENTRYPOINT.is_symlink():
        _fixed_regular(ENROLLMENT_ENTRYPOINT, mode=0o755,
                       code="QTC_ENROLLMENT_ENTRYPOINT_CUSTODY_INVALID")
        if _file_digest(ENROLLMENT_ENTRYPOINT) != expected:
            raise EnrollmentError("QTC_ENROLLMENT_ENTRYPOINT_CONFLICT")
        return
    _publish_file(source, ENROLLMENT_ENTRYPOINT, mode=0o755,
                  transaction_id=plan["plan_id"], expected_digest=expected,
                  expected_size=source.stat().st_size, source_mode=0o755)


def _ensure_upgrade_enrollment_entrypoint(plan: dict, upgrade_state: dict) -> None:
    """Replace the old wrapper only after its historical copy is preserved."""
    source = PROTECTED_STAGED_SOURCE / "scripts/dev/lite/qli-enroll"
    expected = plan["bundle"]["file_digests"].get("scripts/dev/lite/qli-enroll")
    if not isinstance(expected, str) or not source.is_file() or source.is_symlink():
        raise EnrollmentError("QTC_ENROLLMENT_ENTRYPOINT_BINDING_INVALID")
    if ENROLLMENT_ENTRYPOINT.exists() or ENROLLMENT_ENTRYPOINT.is_symlink():
        _fixed_regular(ENROLLMENT_ENTRYPOINT, mode=0o755,
                       code="QTC_ENROLLMENT_ENTRYPOINT_CUSTODY_INVALID")
        if _file_digest(ENROLLMENT_ENTRYPOINT) == expected:
            return
        previous = (UPGRADE_TRANSACTION_ROOT / upgrade_state["transaction_id"]
                    / "previous" / "qli-enroll")
        if not previous.exists() or previous.is_symlink():
            raise EnrollmentError("QTC_UPGRADE_ENTRYPOINT_CONFLICT")
        old_digest = _file_digest(previous)
        _replace_protected_file(
            source, ENROLLMENT_ENTRYPOINT, mode=0o755,
            old_digest=old_digest, new_digest=expected,
            source_size=source.stat().st_size, transaction_id=upgrade_state["transaction_id"],
            source_mode=0o755)
        return
    _ensure_fixed_enrollment_entrypoint(plan)


@contextmanager
def _upgrade_transaction():
    """Serialize protected upgrade admission without changing the host lock model."""
    try:
        fd = os.open(UPGRADE_LOCK, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError as exc:
        raise EnrollmentError("QTC_UPGRADE_LOCK_UNAVAILABLE") from exc
    try:
        info = os.fstat(fd)
        if (info.st_uid != PUBLISHER_OWNER or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise EnrollmentError("QTC_UPGRADE_LOCK_CUSTODY_INVALID")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise EnrollmentError("QTC_UPGRADE_CONCURRENT") from exc
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _copy_preserved_file(source: Path, destination: Path, *, mode: int,
                         expected_digest: str) -> None:
    """Copy a historical regular artifact into a root-owned transaction record."""
    source_info = _fixed_regular(source, mode=mode,
                                 code="QTC_UPGRADE_PREVIOUS_ARTIFACT_INVALID")
    if _file_digest(source) != expected_digest:
        raise EnrollmentError("QTC_UPGRADE_PREVIOUS_ARTIFACT_CHANGED")
    if destination.exists() or destination.is_symlink():
        _fixed_regular(destination, mode=mode,
                       code="QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
        if _file_digest(destination) != expected_digest:
            raise EnrollmentError("QTC_UPGRADE_TRANSACTION_ARTIFACT_CHANGED")
        return
    _check_ancestor_custody(destination.parent, PUBLISHER_OWNER)
    temporary = destination.parent / (".qtc-preserve-" + secrets.token_hex(8))
    try:
        with source.open("rb") as source_stream, temporary.open("xb") as target_stream:
            shutil.copyfileobj(source_stream, target_stream, length=128 * 1024)
            target_stream.flush()
            os.fsync(target_stream.fileno())
        os.chmod(temporary, mode)
        if PUBLISHER_OWNER != os.geteuid():
            os.chown(temporary, PUBLISHER_OWNER, -1)
        if _file_digest(temporary) != expected_digest:
            raise EnrollmentError("QTC_UPGRADE_TRANSACTION_DIGEST_MISMATCH")
        os.replace(temporary, destination)
        _fsync_directory(destination.parent)
        _fixed_regular(destination, mode=mode,
                       code="QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
    except EnrollmentError:
        raise
    except OSError as exc:
        raise EnrollmentError("QTC_UPGRADE_TRANSACTION_PRESERVATION_FAILED") from exc
    finally:
        temporary.unlink(missing_ok=True)


def _replace_protected_file(source: Path, destination: Path, *, mode: int,
                            old_digest: str, new_digest: str,
                            source_size: int, transaction_id: str,
                            source_mode: int = 0o600) -> None:
    """Replace one known protected file only after proving its old identity."""
    destination_info = _fixed_regular(destination, mode=mode,
                                     code="QTC_UPGRADE_PROTECTED_CUSTODY_INVALID")
    source_info = _fixed_regular(source, mode=source_mode,
                                 code="QTC_UPGRADE_REPLACEMENT_CUSTODY_INVALID")
    if source_info.st_size != source_size or _file_digest(source) != new_digest:
        raise EnrollmentError("QTC_UPGRADE_REPLACEMENT_CHANGED")
    current_digest = _file_digest(destination)
    # A crash after the rename but before the following durable phase leaves
    # the exact replacement in place.  Treat that one state as an idempotent
    # retry; any other unexpected bytes remain a hard conflict.
    if current_digest == new_digest:
        return
    if current_digest != old_digest:
        raise EnrollmentError("QTC_UPGRADE_PROTECTED_STATE_CHANGED")
    temporary = destination.parent / (".qtc-upgrade-" + transaction_id + "-" + destination.name)
    try:
        with source.open("rb") as source_stream, temporary.open("xb") as target_stream:
            shutil.copyfileobj(source_stream, target_stream, length=128 * 1024)
            target_stream.flush()
            os.fsync(target_stream.fileno())
        os.chmod(temporary, mode)
        if PUBLISHER_OWNER != os.geteuid():
            os.chown(temporary, PUBLISHER_OWNER, -1)
        if _file_digest(temporary) != new_digest:
            raise EnrollmentError("QTC_UPGRADE_REPLACEMENT_DIGEST_MISMATCH")
        current_info = destination.lstat()
        if ((current_info.st_dev, current_info.st_ino, current_info.st_mtime_ns)
                != (destination_info.st_dev, destination_info.st_ino, destination_info.st_mtime_ns)):
            raise EnrollmentError("QTC_UPGRADE_PROTECTED_STATE_CHANGED")
        os.replace(temporary, destination)
        _fsync_directory(destination.parent)
        _fixed_regular(destination, mode=mode,
                       code="QTC_UPGRADE_PROTECTED_CUSTODY_INVALID")
    except EnrollmentError:
        raise
    except OSError as exc:
        raise EnrollmentError("QTC_UPGRADE_PROTECTED_WRITE_FAILED") from exc
    finally:
        temporary.unlink(missing_ok=True)


def _upgrade_publication_state(plan: dict, package_identity: str,
                               manifest_value: dict, source_digest: str,
                               transaction_id: str, status: str) -> dict:
    state = {
        "schema_version": PUBLICATION_STATE_VERSION, "status": status,
        "transaction_id": transaction_id, "plan_id": plan["plan_id"],
        "package_identity": package_identity, "plan_digest": _plan_digest(plan),
        "bundle_digest": p.digest(plan["bundle"]), "source_bundle_digest": source_digest,
        "manifest_digest": p.digest(manifest_value), "published_artifacts": [
            "plan", "owner_approval_public_key", "staging_manifest", "source_materialization"],
        "upgrade_transaction_id": transaction_id, "production_access": False,
        "qualification_execution": "not_started", "sanitized": True, "reason_codes": [],
    }
    return state


def _safe_rolled_back_upgrade_replacement(
        upgrade_state: dict, previous: dict, expected_package_identity: str,
        transaction_id: str) -> bool:
    """Allow a new upgrade only after a verified pre-enrollment rollback."""
    if (upgrade_state.get("status") != "ROLLED_BACK"
            or upgrade_state.get("transaction_id") == transaction_id
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"
            or isinstance(upgrade_state.get("recovery"), dict)
            or upgrade_state.get("previous") != previous
            or "approved_previous_publication_restored"
            not in set(upgrade_state.get("effects") or [])
            or "historical_installation_preserved"
            not in set(upgrade_state.get("effects") or [])
            or "replacement_publication_verified"
            not in set(upgrade_state.get("effects") or [])
            or "replacement_source_materialized"
            not in set(upgrade_state.get("effects") or [])
            or "enrollment_reconciliation_started"
            in set(upgrade_state.get("effects") or [])
            or upgrade_state.get("replacement", {}).get("package_identity")
            == expected_package_identity):
        return False
    publication = _publication_state_read()
    return bool(
        isinstance(publication, dict)
        and publication.get("status") == "PUBLISHED"
        and publication.get("transaction_id")
        == previous.get("publication_transaction_id")
        and publication.get("package_identity") == previous.get("package_identity")
        and publication.get("plan_id") == previous.get("plan_id")
        and publication.get("plan_digest") == previous.get("plan_digest")
        and publication.get("bundle_digest") == previous.get("bundle_digest")
    )


def upgrade_approved_package(expected_package_digest: str) -> dict:
    """Stage one explicitly Owner-authorized replacement beside the old install."""
    _require_upgrade_publisher_context()
    if os.geteuid() != PUBLISHER_OWNER:
        raise EnrollmentError("QTC_OWNER_ADMINISTRATOR_REQUIRED")
    plan, approved_plan, manifest_value, public_key, source_bundle, previous, details = \
        _read_upgrade_inputs(expected_package_digest)
    source_materialization = plan["bundle"]["source_materialization"]
    transaction_id = plan["plan_id"]
    recovery = details.get("recovery")
    with _upgrade_transaction():
        existing_upgrade = _upgrade_state_read()
        recovery_creates_new_transaction = False
        prior_terminal_state = None
        prior_terminal_state_name = None
        if recovery is not None and existing_upgrade is not None:
            if existing_upgrade["transaction_id"] == transaction_id:
                if (existing_upgrade["replacement"].get("package_identity")
                        != expected_package_digest):
                    raise EnrollmentError("QTC_UPGRADE_RECOVERY_PACKAGE_CHANGED")
                if existing_upgrade["status"] in {
                        "PUBLISHED", "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION", "COMPLETED"}:
                    return {"status": "UPGRADE_PUBLICATION_REUSED",
                            "transaction_id": transaction_id,
                            "package_identity": expected_package_digest,
                            "upgrade_state": str(UPGRADE_STATE),
                            "publication_state": str(PUBLICATION_STATE),
                            "production_access": False,
                            "qualification_execution": "not_started", "sanitized": True}
                if (existing_upgrade["status"] == "RECONCILIATION_REQUIRED"
                        and _publication_state_read() is not None
                        and _publication_state_read().get("status") == "PUBLISHED"):
                    return {"status": "UPGRADE_PUBLICATION_REUSED",
                            "transaction_id": transaction_id,
                            "package_identity": expected_package_digest,
                            "upgrade_state": str(UPGRADE_STATE),
                            "publication_state": str(PUBLICATION_STATE),
                            "production_access": False,
                            "qualification_execution": "not_started", "sanitized": True}
                if existing_upgrade["status"] not in {"PREPARED", "HISTORICAL_PRESERVED"}:
                    raise EnrollmentError("QTC_UPGRADE_RECONCILIATION_REQUIRED")
            else:
                existing_recovery = existing_upgrade.get("recovery")
                same_failed_checkpoint = (
                    existing_upgrade.get("status") == "RECONCILIATION_REQUIRED"
                    and existing_upgrade.get("transaction_id")
                    == recovery.get("failed_transaction_id")
                    and existing_upgrade.get("replacement", {}).get("package_identity")
                    == recovery.get("failed_package_identity")
                    and existing_upgrade.get("replacement", {}).get("plan_id")
                    == recovery.get("failed_plan_id")
                )
                chained_admin_recovery = (
                    same_failed_checkpoint
                    and existing_upgrade.get("reason_codes") == ["P4_ANCHOR_UNAVAILABLE"]
                    and isinstance(existing_recovery, dict)
                    and existing_recovery.get("mode") == UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE
                    and recovery.get("mode") == UPGRADE_RECOVERY_ADMIN_READ_MODE
                    and recovery.get("prior_recovery_transaction_id")
                    == existing_recovery.get("failed_transaction_id")
                    and recovery.get("prior_recovery_digest")
                    == p.digest(existing_recovery)
                )
                chained_service_recovery = (
                    same_failed_checkpoint
                    and existing_upgrade.get("reason_codes") == ["QTC_SERVICE_START_FAILED"]
                    and isinstance(existing_recovery, dict)
                    and existing_recovery.get("mode") == UPGRADE_RECOVERY_ADMIN_READ_MODE
                    and recovery.get("mode") == UPGRADE_RECOVERY_SERVICE_START_MODE
                    and recovery.get("prior_recovery_transaction_id")
                    == existing_recovery.get("failed_transaction_id")
                    and recovery.get("prior_recovery_digest")
                    == p.digest(existing_recovery)
                )
                chained_operational_recovery = (
                    same_failed_checkpoint
                    and isinstance(existing_recovery, dict)
                    and existing_recovery.get("mode") in {
                        UPGRADE_RECOVERY_SERVICE_START_MODE,
                        UPGRADE_RECOVERY_OPERATIONAL_MODE,
                    }
                    and recovery.get("mode") == UPGRADE_RECOVERY_OPERATIONAL_MODE
                    and recovery.get("prior_recovery_transaction_id")
                    == existing_recovery.get("failed_transaction_id")
                    and recovery.get("prior_recovery_digest")
                    == p.digest(existing_recovery)
                    and _is_repairable_operational_failure(
                        _latest_operational_failure(existing_upgrade))
                )
                chained_source_contract_recovery = (
                    same_failed_checkpoint
                    and existing_upgrade.get("reason_codes")
                    == [LEGACY_SOURCE_CONTRACT_FAILURE_CODE]
                    and isinstance(existing_recovery, dict)
                    and existing_recovery.get("mode")
                    == UPGRADE_RECOVERY_OPERATIONAL_MODE
                    and recovery.get("mode")
                    == UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
                    and recovery.get("prior_recovery_transaction_id")
                    == existing_recovery.get("failed_transaction_id")
                    and recovery.get("prior_recovery_digest")
                    == p.digest(existing_recovery)
                )
                chained_checkout_conflict_recovery = (
                    same_failed_checkpoint
                    and existing_upgrade.get("reason_codes")
                    == ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"]
                    and isinstance(existing_recovery, dict)
                    and existing_recovery.get("mode") in {
                        UPGRADE_RECOVERY_SERVICE_START_MODE,
                        UPGRADE_RECOVERY_OPERATIONAL_MODE,
                    }
                    and recovery.get("mode")
                    == UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE
                    and recovery.get("prior_recovery_transaction_id")
                    == existing_recovery.get("failed_transaction_id")
                    and recovery.get("prior_recovery_digest")
                    == p.digest(existing_recovery)
                )
                chained_containment_invocation_recovery = (
                    same_failed_checkpoint
                    and existing_upgrade.get("reason_codes") in (
                        [LEGACY_CONTAINMENT_INVOCATION_FAILURE],
                        [CONTAINMENT_INVOCATION_FAILURE_CODE],
                    )
                    and isinstance(existing_recovery, dict)
                    and existing_recovery.get("mode")
                    == UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE
                    and recovery.get("mode")
                    == UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE
                    and recovery.get("prior_recovery_transaction_id")
                    == existing_recovery.get("failed_transaction_id")
                    and recovery.get("prior_recovery_digest")
                    == p.digest(existing_recovery)
                )
                chained_containment_binding_recovery = (
                    same_failed_checkpoint
                    and existing_upgrade.get("reason_codes")
                    == [CONTAINMENT_BINDING_FAILURE_CODE]
                    and isinstance(existing_recovery, dict)
                    and existing_recovery.get("mode")
                    == UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE
                    and recovery.get("mode")
                    == UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE
                    and recovery.get("prior_recovery_transaction_id")
                    == existing_recovery.get("failed_transaction_id")
                    and recovery.get("prior_recovery_digest")
                    == p.digest(existing_recovery)
                )
                if (not same_failed_checkpoint
                        or (isinstance(existing_recovery, dict)
                            and not (chained_admin_recovery or chained_service_recovery
                                     or chained_operational_recovery
                                     or chained_source_contract_recovery
                                     or chained_checkout_conflict_recovery
                                     or chained_containment_invocation_recovery
                                     or chained_containment_binding_recovery))):
                    raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_CONFLICT")
                recovery_creates_new_transaction = True
        elif recovery is not None:
            raise EnrollmentError("QTC_UPGRADE_RECOVERY_CHECKPOINT_MISSING")
        elif existing_upgrade is not None:
            if (existing_upgrade["status"] == "COMPLETED"
                    and (existing_upgrade["transaction_id"] != transaction_id
                         or existing_upgrade["replacement"].get("package_identity")
                         != expected_package_digest)):
                # A completed transaction is historical evidence, not an
                # admission fence for the next exact replacement.  The new
                # transaction preserves this state before replacing the
                # mutable current-state record.
                prior_terminal_state = p.decode(p.canonical(existing_upgrade))
                prior_terminal_state_name = "prior-completed-upgrade-state.json"
                existing_upgrade = None
            elif (existing_upgrade["status"] == "ROLLED_BACK"
                  and _safe_rolled_back_upgrade_replacement(
                      existing_upgrade, previous, expected_package_digest,
                      transaction_id)):
                prior_terminal_state = p.decode(p.canonical(existing_upgrade))
                prior_terminal_state_name = "prior-rolled-back-upgrade-state.json"
                existing_upgrade = None
            else:
                if (existing_upgrade["transaction_id"] != transaction_id
                        or existing_upgrade["replacement"].get("package_identity")
                        != expected_package_digest):
                    raise EnrollmentError("QTC_UPGRADE_RECONCILIATION_REQUIRED")
                if existing_upgrade["status"] in {"PUBLISHED", "SOURCE_MATERIALIZED",
                                                   "ENROLLMENT_RECONCILIATION", "COMPLETED"}:
                    return {"status": "UPGRADE_PUBLICATION_REUSED",
                            "transaction_id": transaction_id,
                            "package_identity": expected_package_digest,
                            "upgrade_state": str(UPGRADE_STATE),
                            "publication_state": str(PUBLICATION_STATE),
                            "production_access": False,
                            "qualification_execution": "not_started", "sanitized": True}
                if (existing_upgrade["status"] == "RECONCILIATION_REQUIRED"
                        and _normal_operational_retry_state_is_bound(existing_upgrade)
                        and (_publication_state_read() or {}).get("status") == "PUBLISHED"):
                    return {"status": "UPGRADE_PUBLICATION_REUSED",
                            "transaction_id": transaction_id,
                            "package_identity": expected_package_digest,
                            "upgrade_state": str(UPGRADE_STATE),
                            "publication_state": str(PUBLICATION_STATE),
                            "production_access": False,
                            "qualification_execution": "not_started", "sanitized": True}
                if existing_upgrade["status"] not in {"PREPARED", "HISTORICAL_PRESERVED"}:
                    raise EnrollmentError("QTC_UPGRADE_RECONCILIATION_REQUIRED")
        transaction = UPGRADE_TRANSACTION_ROOT / transaction_id
        previous_root = transaction / "previous"
        replacement_root = transaction / "replacement"
        if transaction.exists() or transaction.is_symlink():
            if (existing_upgrade is None
                    or existing_upgrade.get("transaction_id") != transaction_id):
                raise EnrollmentError("QTC_UPGRADE_RECONCILIATION_REQUIRED")
        else:
            transaction.mkdir(mode=0o700)
            previous_root.mkdir(mode=0o700)
            replacement_root.mkdir(mode=0o700)
            _fixed_directory(transaction)
            _fixed_directory(previous_root)
            _fixed_directory(replacement_root)
        replacement = _upgrade_replacement_binding(
            plan, expected_package_digest, _load_review_package(UPGRADE_INPUT_PACKAGE)["upgrade_contract"])
        state = (existing_upgrade if existing_upgrade is not None
                 and existing_upgrade["transaction_id"] == transaction_id
                 else _upgrade_state_new(transaction_id, previous, replacement,
                                         recovery=recovery))
        if recovery_creates_new_transaction:
            state["effects"] = ["failed_upgrade_preserved"]
        if state["previous"] != previous or state["replacement"] != replacement:
            raise EnrollmentError("QTC_UPGRADE_BINDING_CHANGED")
        if state["status"] == "PREPARED":
            if prior_terminal_state is not None:
                prior_state_destination = previous_root / prior_terminal_state_name
                _write_json(prior_state_destination, prior_terminal_state,
                            owner=PUBLISHER_OWNER, mode=0o600)
                state["preserved_paths"].append(str(prior_state_destination))
            if recovery_creates_new_transaction:
                failed_state_destination = previous_root / "failed-upgrade-state.json"
                _copy_preserved_file(
                    UPGRADE_STATE, failed_state_destination, mode=0o600,
                    expected_digest=_file_digest(UPGRADE_STATE))
                state["preserved_paths"].append(str(failed_state_destination))
                if ENROLLMENT_STATE.exists() or ENROLLMENT_STATE.is_symlink():
                    failed_enrollment_destination = previous_root / "failed-enrollment-state.json"
                    _copy_preserved_file(
                        ENROLLMENT_STATE, failed_enrollment_destination, mode=0o644,
                        expected_digest=_file_digest(ENROLLMENT_STATE))
                    state["preserved_paths"].append(str(failed_enrollment_destination))
                _write_json(previous_root / "recovery-checkpoint.json", recovery,
                            owner=PUBLISHER_OWNER, mode=0o600)
                state["preserved_paths"].append(str(previous_root / "recovery-checkpoint.json"))
            _write_json(previous_root / "binding.json", previous, owner=PUBLISHER_OWNER, mode=0o600)
            _copy_preserved_file(PUBLICATION_STATE, previous_root / "publication-state.json",
                                 mode=0o600, expected_digest=_file_digest(PUBLICATION_STATE))
            _copy_preserved_file(PROTECTED_PLAN, previous_root / "plan.json", mode=0o600,
                                 expected_digest=_file_digest(PROTECTED_PLAN))
            _copy_preserved_file(PROTECTED_STAGING_MANIFEST, previous_root / "staging-manifest.json",
                                 mode=0o600, expected_digest=_file_digest(PROTECTED_STAGING_MANIFEST))
            _copy_preserved_file(OWNER_APPROVAL_PUBLIC_KEY_PATH, previous_root / "owner-approval.pub",
                                 mode=0o644, expected_digest=_file_digest(OWNER_APPROVAL_PUBLIC_KEY_PATH))
            _copy_preserved_file(PROTECTED_SOURCE_MATERIALIZATION,
                                 previous_root / "reviewed-source.bundle", mode=0o600,
                                 expected_digest=_file_digest(PROTECTED_SOURCE_MATERIALIZATION))
            if qtc.POLICY_PATH.exists() or qtc.POLICY_PATH.is_symlink():
                _copy_preserved_file(qtc.POLICY_PATH, previous_root / "qtc-provisioning.json",
                                     mode=0o644, expected_digest=_file_digest(qtc.POLICY_PATH))
            if QLI_POLICY_PATH.exists() or QLI_POLICY_PATH.is_symlink():
                _copy_preserved_file(QLI_POLICY_PATH, previous_root / "qli-policy.json",
                                     mode=0o644, expected_digest=_file_digest(QLI_POLICY_PATH))
            if ENROLLMENT_ENTRYPOINT.exists() or ENROLLMENT_ENTRYPOINT.is_symlink():
                _copy_preserved_file(ENROLLMENT_ENTRYPOINT, previous_root / "qli-enroll",
                                     mode=0o755, expected_digest=_file_digest(ENROLLMENT_ENTRYPOINT))
            if PROTECTED_STAGED_SOURCE.exists() or PROTECTED_STAGED_SOURCE.is_symlink():
                if PROTECTED_STAGED_SOURCE.is_symlink() or not PROTECTED_STAGED_SOURCE.is_dir():
                    raise EnrollmentError("QTC_UPGRADE_PREVIOUS_SOURCE_CUSTODY_INVALID")
                _verify_protected_git_source(details["plan"], root=PROTECTED_STAGED_SOURCE,
                                             owner=PUBLISHER_OWNER)
                preserved_source = previous_root / "protected-source"
                if preserved_source.exists() or preserved_source.is_symlink():
                    raise EnrollmentError("QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
                os.replace(PROTECTED_STAGED_SOURCE, preserved_source)
                _fsync_directory(previous_root)
                state["preserved_paths"].append(str(preserved_source))
            state["preserved_paths"].extend([
                str(previous_root / name) for name in
                ("publication-state.json", "plan.json", "staging-manifest.json",
                 "owner-approval.pub", "reviewed-source.bundle")])
            state = _upgrade_state_advance(state, "HISTORICAL_PRESERVED",
                                           "HISTORICAL_PRESERVED",
                                           effect="historical_installation_preserved")
        if state["status"] == "HISTORICAL_PRESERVED":
            publication_state = _upgrade_publication_state(
                plan, expected_package_digest, manifest_value,
                source_materialization["sha256"], transaction_id, "PUBLISHING")
            _publication_state_write(publication_state)
            replacement_plan = replacement_root / "plan.json"
            replacement_manifest = replacement_root / "staging-manifest.json"
            replacement_key = replacement_root / "owner-approval.pub"
            replacement_bundle = replacement_root / "reviewed-source.bundle"
            _write_json(replacement_plan, approved_plan, owner=PUBLISHER_OWNER, mode=0o600)
            _write_json(replacement_manifest, manifest_value, owner=PUBLISHER_OWNER, mode=0o600)
            _copy_preserved_file(UPGRADE_INPUT_PUBLIC_KEY, replacement_key, mode=0o600,
                                 expected_digest=_file_digest(UPGRADE_INPUT_PUBLIC_KEY))
            _copy_preserved_file(source_bundle, replacement_bundle, mode=0o600,
                                 expected_digest=source_materialization["sha256"])
            _replace_protected_file(replacement_plan, PROTECTED_PLAN, mode=0o600,
                                    old_digest=_file_digest(previous_root / "plan.json"),
                                    new_digest=_file_digest(replacement_plan),
                                    source_size=replacement_plan.stat().st_size,
                                    transaction_id=transaction_id)
            _replace_protected_file(replacement_key, OWNER_APPROVAL_PUBLIC_KEY_PATH, mode=0o644,
                                    old_digest=_file_digest(previous_root / "owner-approval.pub"),
                                    new_digest=_file_digest(replacement_key),
                                    source_size=replacement_key.stat().st_size,
                                    transaction_id=transaction_id)
            _replace_protected_file(replacement_manifest, PROTECTED_STAGING_MANIFEST, mode=0o600,
                                    old_digest=_file_digest(previous_root / "staging-manifest.json"),
                                    new_digest=_file_digest(replacement_manifest),
                                    source_size=replacement_manifest.stat().st_size,
                                    transaction_id=transaction_id)
            _replace_protected_file(replacement_bundle, PROTECTED_SOURCE_MATERIALIZATION, mode=0o600,
                                    old_digest=_file_digest(previous_root / "reviewed-source.bundle"),
                                    new_digest=_file_digest(replacement_bundle),
                                    source_size=replacement_bundle.stat().st_size,
                                    transaction_id=transaction_id)
            _verify_published_artifacts(
                plan, manifest_value, public_key,
                source_bundle_digest=source_materialization["sha256"],
                source_bundle_size=source_materialization["size"])
            publication_state = _upgrade_publication_state(
                plan, expected_package_digest, manifest_value,
                source_materialization["sha256"], transaction_id, "PUBLISHED")
            _publication_state_write(publication_state)
            state = _upgrade_state_advance(state, "PUBLISHED", "PUBLISHED",
                                           effect="replacement_publication_verified")
        return {"status": "UPGRADE_PUBLICATION_PUBLISHED", "transaction_id": transaction_id,
                "package_identity": expected_package_digest, "previous_package_identity": previous["package_identity"],
                "publication_state": str(PUBLICATION_STATE), "upgrade_state": str(UPGRADE_STATE),
                "materialization": "PENDING", "enrollment": "NOT_EXECUTED",
                "production_access": False, "qualification_execution": "not_started", "sanitized": True}


def rollback_upgrade(transaction_id: str) -> dict:
    """Restore one preserved publication before enrollment transition effects begin."""
    _require_upgrade_publisher_context()
    if os.geteuid() != PUBLISHER_OWNER:
        raise EnrollmentError("QTC_OWNER_ADMINISTRATOR_REQUIRED")
    if (not isinstance(transaction_id, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", transaction_id)):
        raise EnrollmentError("QTC_UPGRADE_TRANSACTION_ID_INVALID")
    with _upgrade_transaction():
        state = _upgrade_state_read()
        if state is None or state["transaction_id"] != transaction_id:
            raise EnrollmentError("QTC_UPGRADE_TRANSACTION_REQUIRED")
        if state["status"] == "ROLLED_BACK":
            return {"status": "UPGRADE_ROLLBACK_REUSED", "transaction_id": transaction_id,
                    "publication_state": str(PUBLICATION_STATE),
                    "production_access": False, "qualification_execution": "not_started",
                    "sanitized": True}
        if state["status"] not in {"PUBLISHED", "SOURCE_MATERIALIZED"}:
            raise EnrollmentError("QTC_UPGRADE_ROLLBACK_REQUIRES_RECONCILIATION")
        current_enrollment = _enrollment_state()
        if (current_enrollment is not None
                and current_enrollment.get("plan_id") == state["replacement"].get("plan_id")):
            raise EnrollmentError("QTC_UPGRADE_ROLLBACK_AFTER_ENROLLMENT_UNSUPPORTED")
        transaction = UPGRADE_TRANSACTION_ROOT / transaction_id
        previous_root = transaction / "previous"
        replacement_root = transaction / "replacement"
        if (transaction.is_symlink() or not transaction.is_dir()
                or previous_root.is_symlink() or not previous_root.is_dir()
                or replacement_root.is_symlink() or not replacement_root.is_dir()):
            raise EnrollmentError("QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
        state = _upgrade_state_advance(state, "ROLLING_BACK", "ROLLING_BACK")
        try:
            current_plan = _read_fixed_json(PROTECTED_PLAN, mode=0o600,
                                            code="QTC_UPGRADE_CURRENT_STATE_INVALID")
            if current_plan["plan_id"] != state["replacement"]["plan_id"]:
                raise EnrollmentError("QTC_UPGRADE_CURRENT_STATE_INVALID")
            current_state = _publication_state_read()
            if (current_state is None
                    or current_state["plan_id"] != state["replacement"]["plan_id"]
                    or current_state["package_identity"] != state["replacement"]["package_identity"]):
                raise EnrollmentError("QTC_UPGRADE_CURRENT_STATE_INVALID")
            restore_specs = (
                ("plan.json", PROTECTED_PLAN, 0o600),
                ("staging-manifest.json", PROTECTED_STAGING_MANIFEST, 0o600),
                ("owner-approval.pub", OWNER_APPROVAL_PUBLIC_KEY_PATH, 0o644),
                ("reviewed-source.bundle", PROTECTED_SOURCE_MATERIALIZATION, 0o600),
            )
            for name, destination, mode in restore_specs:
                source = previous_root / name
                _replace_protected_file(
                    source, destination, mode=mode,
                    old_digest=_file_digest(destination), new_digest=_file_digest(source),
                    source_size=source.stat().st_size, transaction_id=transaction_id,
                    source_mode=mode)
            preserved_source = previous_root / "protected-source"
            replacement_source = replacement_root / "protected-source"
            if PROTECTED_STAGED_SOURCE.exists() or PROTECTED_STAGED_SOURCE.is_symlink():
                if PROTECTED_STAGED_SOURCE.is_symlink() or not PROTECTED_STAGED_SOURCE.is_dir():
                    raise EnrollmentError("QTC_UPGRADE_CURRENT_SOURCE_CUSTODY_INVALID")
                if qtc.source_identity(PROTECTED_STAGED_SOURCE, allow_non_owner=True)["commit"] != \
                        state["replacement"]["source_commit"]:
                    raise EnrollmentError("QTC_UPGRADE_CURRENT_SOURCE_CHANGED")
                if replacement_source.exists() or replacement_source.is_symlink():
                    raise EnrollmentError("QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
                os.replace(PROTECTED_STAGED_SOURCE, replacement_source)
                _fsync_directory(replacement_root)
            if preserved_source.exists() or preserved_source.is_symlink():
                if preserved_source.is_symlink() or not preserved_source.is_dir():
                    raise EnrollmentError("QTC_UPGRADE_PREVIOUS_SOURCE_CUSTODY_INVALID")
                os.replace(preserved_source, PROTECTED_STAGED_SOURCE)
                _fsync_directory(PROTECTED_STAGED_SOURCE.parent)
            previous_entrypoint = previous_root / "qli-enroll"
            if ENROLLMENT_ENTRYPOINT.exists() or ENROLLMENT_ENTRYPOINT.is_symlink():
                _fixed_regular(ENROLLMENT_ENTRYPOINT, mode=0o755,
                               code="QTC_UPGRADE_ENTRYPOINT_CUSTODY_INVALID")
                replacement_entrypoint = replacement_root / "qli-enroll"
                replacement_digest = state["replacement"].get("entrypoint_digest")
                if not isinstance(replacement_digest, str) or not qtc._hex(replacement_digest, 64):
                    raise EnrollmentError("QTC_UPGRADE_ENTRYPOINT_BINDING_INVALID")
                current_digest = _file_digest(ENROLLMENT_ENTRYPOINT)
                if previous_entrypoint.exists():
                    _fixed_regular(previous_entrypoint, mode=0o755,
                                   code="QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
                    previous_digest = _file_digest(previous_entrypoint)
                    if current_digest == replacement_digest:
                        if replacement_entrypoint.exists() or replacement_entrypoint.is_symlink():
                            _fixed_regular(replacement_entrypoint, mode=0o755,
                                           code="QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
                            if _file_digest(replacement_entrypoint) != replacement_digest:
                                raise EnrollmentError("QTC_UPGRADE_TRANSACTION_ARTIFACT_CHANGED")
                        else:
                            os.replace(ENROLLMENT_ENTRYPOINT, replacement_entrypoint)
                            _fsync_directory(replacement_root)
                    elif current_digest != previous_digest:
                        raise EnrollmentError("QTC_UPGRADE_CURRENT_ENTRYPOINT_CHANGED")
                else:
                    if current_digest != replacement_digest:
                        raise EnrollmentError("QTC_UPGRADE_CURRENT_ENTRYPOINT_CHANGED")
                    if replacement_entrypoint.exists() or replacement_entrypoint.is_symlink():
                        _fixed_regular(replacement_entrypoint, mode=0o755,
                                       code="QTC_UPGRADE_TRANSACTION_CUSTODY_INVALID")
                        if _file_digest(replacement_entrypoint) != replacement_digest:
                            raise EnrollmentError("QTC_UPGRADE_TRANSACTION_ARTIFACT_CHANGED")
                    else:
                        os.replace(ENROLLMENT_ENTRYPOINT, replacement_entrypoint)
                        _fsync_directory(replacement_root)
            if previous_entrypoint.exists():
                if ENROLLMENT_ENTRYPOINT.exists():
                    _fixed_regular(ENROLLMENT_ENTRYPOINT, mode=0o755,
                                   code="QTC_UPGRADE_ENTRYPOINT_CUSTODY_INVALID")
                    if _file_digest(ENROLLMENT_ENTRYPOINT) != _file_digest(previous_entrypoint):
                        raise EnrollmentError("QTC_UPGRADE_CURRENT_ENTRYPOINT_CHANGED")
                else:
                    os.replace(previous_entrypoint, ENROLLMENT_ENTRYPOINT)
                    _fsync_directory(ENROLLMENT_ENTRYPOINT.parent)
            previous_publication = previous_root / "publication-state.json"
            _replace_protected_file(
                previous_publication, PUBLICATION_STATE, mode=0o600,
                old_digest=_file_digest(PUBLICATION_STATE), new_digest=_file_digest(previous_publication),
                source_size=previous_publication.stat().st_size, transaction_id=transaction_id)
            state = _upgrade_state_advance(state, "ROLLED_BACK", "ROLLED_BACK",
                                           effect="approved_previous_publication_restored")
            return {"status": "UPGRADE_ROLLED_BACK", "transaction_id": transaction_id,
                    "publication_state": str(PUBLICATION_STATE), "upgrade_state": str(UPGRADE_STATE),
                    "preserved_replacement": str(replacement_root),
                    "production_access": False, "qualification_execution": "not_started",
                    "sanitized": True}
        except Exception as exc:
            state["reason_codes"] = [str(exc) or "QTC_UPGRADE_ROLLBACK_RECONCILIATION_REQUIRED"]
            _upgrade_state_advance(state, "RECONCILIATION_REQUIRED", "RECONCILIATION_REQUIRED")
            raise


def publish_approved_package(expected_package_digest: str) -> dict:
    """Publish one signed package through the fixed administrative boundary."""
    _require_publisher_context()
    plan, approved_plan, manifest_value, manifest_bytes, public_key, source_bundle = \
        _read_publisher_inputs(expected_package_digest)
    source_materialization = plan["bundle"]["source_materialization"]
    source_digest = source_materialization["sha256"]
    source_size = source_materialization["size"]
    existing = _publication_state_read()
    if existing is not None:
        if (existing["status"] == "PUBLISHED"
                and existing["package_identity"] == expected_package_digest
                and existing["plan_id"] == plan["plan_id"]
                and existing["bundle_digest"] == p.digest(plan["bundle"])):
            _verify_published_artifacts(plan, manifest_value, public_key,
                                        source_bundle_digest=source_digest,
                                        source_bundle_size=source_size)
            return {"status": "PUBLISH_APPROVED_PACKAGE_REUSED",
                    "plan_id": plan["plan_id"], "package_identity": expected_package_digest,
                    "publication_state": str(PUBLICATION_STATE), "protected_staging": "PUBLISHED",
                    "production_access": False, "qualification_execution": "not_started",
                    "sanitized": True}
        raise EnrollmentError("QTC_PUBLICATION_RECONCILIATION_REQUIRED")
    final_paths = (PROTECTED_PLAN, OWNER_APPROVAL_PUBLIC_KEY_PATH,
                   PROTECTED_STAGING_MANIFEST, PROTECTED_SOURCE_MATERIALIZATION,
                   PROTECTED_STAGED_SOURCE, ENROLLMENT_ENTRYPOINT)
    if any(path.exists() or path.is_symlink() for path in final_paths):
        raise EnrollmentError("QTC_PUBLICATION_PROTECTED_STATE_CONFLICT")
    transaction_id = plan["plan_id"]
    transaction = PUBLISHER_TRANSACTION_ROOT / transaction_id
    if transaction.exists() or transaction.is_symlink():
        raise EnrollmentError("QTC_PUBLICATION_RECONCILIATION_REQUIRED")
    try:
        transaction.mkdir(mode=0o700)
        _fixed_directory(transaction)
        state = {
            "schema_version": PUBLICATION_STATE_VERSION, "status": "PUBLISHING",
            "transaction_id": transaction_id, "plan_id": plan["plan_id"],
            "package_identity": expected_package_digest,
            "plan_digest": _plan_digest(plan), "bundle_digest": p.digest(plan["bundle"]),
            "source_bundle_digest": source_digest, "manifest_digest": p.digest(manifest_value),
            "published_artifacts": [], "production_access": False,
            "qualification_execution": "not_started", "sanitized": True, "reason_codes": [],
        }
        _publication_state_write(state, exclusive=True)
        artifacts = (
            ("plan", p.canonical(approved_plan), PROTECTED_PLAN, 0o600),
            ("owner_approval_public_key", public_key.encode("ascii") + b"\n",
             OWNER_APPROVAL_PUBLIC_KEY_PATH, 0o644),
            ("staging_manifest", manifest_bytes, PROTECTED_STAGING_MANIFEST, 0o600),
        )
        for name, payload, destination, mode in artifacts:
            _publish_payload(destination, payload, mode=mode, transaction_id=transaction_id,
                             expected_digest=hashlib.sha256(payload).hexdigest())
            state["published_artifacts"].append(name)
            _publication_state_write(state)
        _publish_file(source_bundle, PROTECTED_SOURCE_MATERIALIZATION, mode=0o600,
                      transaction_id=transaction_id, expected_digest=source_digest,
                      expected_size=source_size)
        state["published_artifacts"].append("source_materialization")
        _publication_state_write(state)
        _verify_published_artifacts(plan, manifest_value, public_key,
                                    source_bundle_digest=source_digest,
                                    source_bundle_size=source_size)
        state.update(status="PUBLISHED")
        _publication_state_write(state)
    except (EnrollmentError, OSError, ValueError, TypeError) as exc:
        if PUBLICATION_STATE.exists() and not PUBLICATION_STATE.is_symlink():
            try:
                state = _publication_state_read()
                if state is not None and state["status"] == "PUBLISHING":
                    state.update(status="RECONCILIATION_REQUIRED",
                                 reason_codes=[str(exc) or "QTC_PUBLICATION_RECONCILIATION_REQUIRED"])
                    _publication_state_write(state)
            except (EnrollmentError, OSError, ValueError, TypeError):
                pass
        raise
    return {"status": "PUBLISH_APPROVED_PACKAGE_PUBLISHED", "plan_id": plan["plan_id"],
            "package_identity": expected_package_digest, "publication_state": str(PUBLICATION_STATE),
            "protected_staging": "PUBLISHED", "materialization": "PENDING",
            "enrollment": "NOT_EXECUTED", "production_access": False,
            "qualification_execution": "not_started", "sanitized": True}


def _upgrade_staging_state_is_admissible(plan: dict,
                                         upgrade_state: dict | None) -> bool:
    """Admit only a bound upgrade state at the protected staging boundary.

    A repairable operational failure can leave a fully published and
    materialized transaction in ``RECONCILIATION_REQUIRED``.  That state is
    retryable only when the durable lineage/effect predicates have already
    been verified; a status or reason code alone must remain insufficient.
    """
    if not isinstance(plan, dict) or not isinstance(upgrade_state, dict):
        return False
    replacement = upgrade_state.get("replacement")
    if (not isinstance(replacement, dict)
            or replacement.get("plan_id") != plan.get("plan_id")):
        return False
    if upgrade_state.get("status") in {
            "PUBLISHED", "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION",
            "COMPLETED"}:
        return True
    return (upgrade_state.get("status") == "RECONCILIATION_REQUIRED"
            and _operational_retry_state_is_bound(upgrade_state))


def _protected_staging(plan: dict) -> None:
    for path in (PROTECTED_BOOTSTRAP_ROOT, PROTECTED_STAGED_SOURCE):
        if path.is_symlink() or not path.is_dir():
            raise EnrollmentError("QTC_TRUSTED_STAGING_REQUIRED")
        info = path.stat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_nlink < 2
                or info.st_uid != 0 or stat.S_IMODE(info.st_mode) & 0o022):
            raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
    git_root = PROTECTED_STAGED_SOURCE / ".git"
    if git_root.is_symlink() or not git_root.is_dir():
        raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_METADATA_REQUIRED")
    git_info = git_root.stat()
    if not stat.S_ISDIR(git_info.st_mode) or git_info.st_nlink < 2:
        raise EnrollmentError("QTC_TRUSTED_STAGING_GIT_METADATA_REQUIRED")
    manifest = PROTECTED_STAGING_MANIFEST
    if (manifest.is_symlink() or not manifest.is_file()):
        raise EnrollmentError("QTC_TRUSTED_STAGING_MANIFEST_REQUIRED")
    manifest_info = manifest.stat()
    if (manifest_info.st_uid != 0 or manifest_info.st_nlink != 1
            or stat.S_IMODE(manifest_info.st_mode) != 0o600):
        raise EnrollmentError("QTC_TRUSTED_STAGING_MANIFEST_CUSTODY_INVALID")
    try:
        manifest_value = p.decode(manifest.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_TRUSTED_STAGING_MANIFEST_INVALID") from exc
    try:
        qtc._regular(OWNER_APPROVAL_PUBLIC_KEY_PATH, owner=0,
                     code="QTC_OWNER_APPROVAL_KEY_REQUIRED")
        public_key = OWNER_APPROVAL_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, qtc.QTCError) as exc:
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_REQUIRED") from exc
    if not qtc._hex(public_key, 64):
        raise EnrollmentError("QTC_OWNER_APPROVAL_KEY_INVALID")
    allow_upgrade = isinstance(manifest_value, dict) and "upgrade_authorization" in manifest_value
    owner_approval = _validate_staging_manifest(
        plan, manifest_value, public_key, allow_upgrade=allow_upgrade)
    if allow_upgrade:
        upgrade_state = _upgrade_state_read()
        if not _upgrade_staging_state_is_admissible(plan, upgrade_state):
            raise EnrollmentError("QTC_UPGRADE_RECONCILIATION_REQUIRED")
    materialization = manifest_value["source_materialization"]
    if (materialization.get("relative_path") != SOURCE_MATERIALIZATION_RELATIVE
            or materialization.get("protected_destination") not in {None, str(PROTECTED_SOURCE_MATERIALIZATION)}):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_INVALID")
    source_bundle = PROTECTED_SOURCE_MATERIALIZATION
    source_parent = source_bundle.parent
    if (source_parent.is_symlink() or not source_parent.is_dir()
            or source_parent.stat().st_uid != 0
            or stat.S_IMODE(source_parent.stat().st_mode) & 0o022):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_PARENT_INVALID")
    if (source_bundle.is_symlink() or not source_bundle.is_file()):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_REQUIRED")
    source_info = source_bundle.stat()
    if (source_info.st_uid != 0 or source_info.st_nlink != 1
            or stat.S_IMODE(source_info.st_mode) != 0o600
            or source_info.st_size != materialization.get("size")
            or _file_digest(source_bundle) != materialization.get("sha256")):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_INVALID")
    for relative in qtc.REQUIRED_BUNDLE_FILES:
        path = PROTECTED_STAGED_SOURCE / relative
        if (not path.is_relative_to(PROTECTED_STAGED_SOURCE) or path.is_symlink()
                or not path.is_file()):
            raise EnrollmentError("QTC_TRUSTED_STAGING_FILE_INVALID")
        info = path.stat()
        metadata = plan["bundle"]["file_metadata"].get(relative)
        if (not isinstance(metadata, dict)
                or set(metadata) != {"file_type", "git_mode", "installed_owner", "installed_group",
                                     "installed_mode", "protected_destination", "entrypoint", "sha256"}
                or metadata["file_type"] != "regular"
                or metadata["git_mode"] not in {"100644", "100755"}
                or metadata["installed_owner"] != 0
                or metadata["installed_group"] != "root"
                or metadata["protected_destination"] != str(path)
                or metadata["entrypoint"] != (relative == "scripts/dev/lite/qli-enroll")
                or metadata["sha256"] != plan["bundle"]["file_digests"].get(relative)
                or metadata["installed_mode"] not in {"0644", "0755"}
                or (metadata["git_mode"] == "100755" and metadata["installed_mode"] != "0755")
                or (metadata["git_mode"] == "100644" and metadata["installed_mode"] != "0644")
                or info.st_uid != metadata["installed_owner"] or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != int(metadata["installed_mode"], 8)):
            raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
        if _file_digest(path) != plan["bundle"]["file_digests"].get(relative):
            raise EnrollmentError("QTC_TRUSTED_STAGING_FILE_DIGEST_MISMATCH")
        parent = path.parent
        while True:
            if parent.is_symlink() or not parent.is_dir():
                raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
            parent_info = parent.stat()
            if (not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
                    or parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022):
                raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
            if parent == PROTECTED_STAGED_SOURCE:
                break
            if not parent.is_relative_to(PROTECTED_STAGED_SOURCE) or parent == parent.parent:
                raise EnrollmentError("QTC_TRUSTED_STAGING_CUSTODY_INVALID")
            parent = parent.parent
    try:
        qtc._verify_bundle_dependency_closure(
            PROTECTED_STAGED_SOURCE, plan["bundle"]["file_digests"])
    except qtc.QTCError as exc:
        raise EnrollmentError(str(exc)) from exc
    _verify_protected_git_source(plan)


def _materialize_upgrade_staged_source(plan: dict) -> dict:
    state = _upgrade_state_read()
    if state is None or state["replacement"].get("plan_id") != plan["plan_id"]:
        raise EnrollmentError("QTC_UPGRADE_PUBLICATION_REQUIRED")
    if (state["status"] not in {"PUBLISHED", "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION",
                                 "COMPLETED"}
            and _reconciliation_recovery_mode(state) not in {
                UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
                UPGRADE_RECOVERY_ADMIN_READ_MODE,
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
                UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
            }):
        raise EnrollmentError("QTC_UPGRADE_RECONCILIATION_REQUIRED")
    _require_publication_ready(plan)
    _verify_publisher_source(plan, source_root=UPGRADE_PUBLISHER_SOURCE_ROOT)
    if PROTECTED_STAGED_SOURCE.exists() or PROTECTED_STAGED_SOURCE.is_symlink():
        if PROTECTED_STAGED_SOURCE.is_symlink() or not PROTECTED_STAGED_SOURCE.is_dir():
            raise EnrollmentError("QTC_UPGRADE_SOURCE_CUSTODY_INVALID")
        observed = qtc.source_identity(PROTECTED_STAGED_SOURCE, allow_non_owner=True)
        expected = plan["source_identity"]
        if {key: observed.get(key) for key in ("repository", "branch", "commit", "tree", "dirty")} != expected:
            raise EnrollmentError("QTC_UPGRADE_SOURCE_CONFLICT")
        _verify_protected_git_source(plan, owner=PUBLISHER_OWNER)
        _ensure_upgrade_enrollment_entrypoint(plan, state)
        if state["status"] in {"PUBLISHED", "RECONCILIATION_REQUIRED"}:
            state = _upgrade_state_advance(state, "SOURCE_MATERIALIZED", "SOURCE_MATERIALIZED",
                                           effect="replacement_source_verified")
        return {"status": "SOURCE_MATERIALIZATION_REUSED",
                "source": observed, "upgrade_state": str(UPGRADE_STATE),
                "production_access": False, "qualification_execution": "not_started",
                "sanitized": True}
    parent = PROTECTED_SOURCE_MATERIALIZATION.parent
    if (parent.is_symlink() or not parent.is_dir() or parent.stat().st_uid != PUBLISHER_OWNER
            or stat.S_IMODE(parent.stat().st_mode) & 0o022):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_PARENT_INVALID")
    result = _materialize_git_bundle(PROTECTED_SOURCE_MATERIALIZATION,
                                     PROTECTED_STAGED_SOURCE, plan,
                                     owner=PUBLISHER_OWNER)
    _ensure_upgrade_enrollment_entrypoint(plan, state)
    state = _upgrade_state_advance(state, "SOURCE_MATERIALIZED", "SOURCE_MATERIALIZED",
                                   effect="replacement_source_materialized")
    result["upgrade_state"] = str(UPGRADE_STATE)
    result["enrollment_entrypoint"] = str(ENROLLMENT_ENTRYPOINT)
    return result


def materialize_staged_source() -> dict:
    """Materialize the fixed approved source bundle before qli-enroll."""
    upgrade_context = False
    try:
        upgrade_context = Path(__file__).resolve(strict=True) == UPGRADE_PUBLISHER_ENTRYPOINT
    except OSError:
        pass
    if upgrade_context:
        _require_upgrade_publisher_context()
    else:
        _require_publisher_context()
    publication = _publication_state_read()
    if publication is None or publication["status"] != "PUBLISHED":
        raise EnrollmentError("QTC_PUBLICATION_NOT_READY")
    plan = _protected_plan()
    upgrade_state = _upgrade_state_read()
    if upgrade_context or (upgrade_state is not None
                           and upgrade_state.get("status") != "ROLLED_BACK"):
        return _materialize_upgrade_staged_source(plan)
    _verify_publisher_source(plan)
    _require_publication_ready(plan)
    if PROTECTED_STAGED_SOURCE.exists() or PROTECTED_STAGED_SOURCE.is_symlink():
        _verify_protected_git_source(plan)
        _ensure_fixed_enrollment_entrypoint(plan)
        return {"status": "SOURCE_MATERIALIZATION_REUSED",
                "source": qtc.source_identity(PROTECTED_STAGED_SOURCE),
                "production_access": False, "qualification_execution": "not_started",
                "sanitized": True}
    parent = PROTECTED_SOURCE_MATERIALIZATION.parent
    if (parent.is_symlink() or not parent.is_dir() or parent.stat().st_uid != 0
            or stat.S_IMODE(parent.stat().st_mode) & 0o022):
        raise EnrollmentError("QTC_SOURCE_MATERIALIZATION_PARENT_INVALID")
    result = _materialize_git_bundle(PROTECTED_SOURCE_MATERIALIZATION,
                                     PROTECTED_STAGED_SOURCE, plan, owner=0)
    _ensure_fixed_enrollment_entrypoint(plan)
    result["enrollment_entrypoint"] = str(ENROLLMENT_ENTRYPOINT)
    return result


def _private_key(path: Path, owner: int):
    allowed_parents = {qtc.STATE_ROOT / "keys", qtc.STATE_ROOT / "keys" / "credentials"}
    if path.parent not in allowed_parents or path.parent.is_symlink() or not path.parent.is_dir():
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_CUSTODY_INVALID")
    parent_info = path.parent.stat()
    if (not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
            or parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022):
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


def _fresh_trust_state() -> bool:
    """Return true only for a genuinely empty protected enrollment root."""
    if any(path.exists() or path.is_symlink() for path in (
            Path("/etc/pocketlab-lite/r01-live-qualification.json"),
            qtc.POLICY_PATH, ENROLLMENT_STATE, ROOT_KEY_PATH)):
        return False
    if qtc.STATE_ROOT.exists() or qtc.STATE_ROOT.is_symlink():
        if qtc.STATE_ROOT.is_symlink() or not qtc.STATE_ROOT.is_dir():
            return False
        try:
            if any(item.name != ENROLLMENT_LOCK.name for item in qtc.STATE_ROOT.iterdir()):
                return False
        except OSError as exc:
            raise EnrollmentError("QTC_ENROLLMENT_STATE_UNAVAILABLE") from exc
    return True


def _generate_private_key(path: Path, owner: int, *, root: bool = False):
    if path.is_symlink() or path.exists() or path.parent.is_symlink() or not path.parent.is_dir():
        raise EnrollmentError("QTC_KEY_DESTINATION_CONFLICT")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
        key = Ed25519PrivateKey.generate()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        os.chown(path, owner, -1)
        os.chmod(path, 0o600)
        return key
    except (ImportError, OSError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_KEY_ESTABLISHMENT_FAILED") from exc


def _ensure_root_key(*, fresh: bool | None = None) -> tuple[object, str, str]:
    fresh = _fresh_trust_state() if fresh is None else fresh
    if ROOT_KEY_PATH.exists() or ROOT_KEY_PATH.is_symlink():
        key = _private_key(ROOT_KEY_PATH, 0)
        return key, _public_hex(key), "REUSED"
    if not fresh:
        raise EnrollmentError("QTC_ADMINISTRATOR_ROOT_REQUIRED_FOR_EXISTING_STATE")
    ROOT_KEY_PATH.parent.mkdir(mode=0o711, parents=True, exist_ok=True)
    qtc._directory(ROOT_KEY_PATH.parent, owner=0, code="QTC_ADMINISTRATOR_ROOT_CUSTODY_INVALID")
    key = _generate_private_key(ROOT_KEY_PATH, 0, root=True)
    return key, _public_hex(key), "CREATED"


@contextmanager
def _enrollment_transaction():
    """Serialize enrollment and preserve an uncertain marker across crashes."""
    try:
        fd = os.open(ENROLLMENT_LOCK, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError as exc:
        raise EnrollmentError("QTC_ENROLLMENT_LOCK_UNAVAILABLE") from exc
    try:
        info = os.fstat(fd)
        if info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600:
            raise EnrollmentError("QTC_ENROLLMENT_LOCK_CUSTODY_INVALID")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise EnrollmentError("QTC_ENROLLMENT_CONCURRENT") from exc
        try:
            qtc.STATE_ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)
            qtc._directory(qtc.STATE_ROOT, owner=0, code="QTC_STATE_CUSTODY_INVALID")
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _validate_fresh_anchor_checkpoint(qli_policy: dict, current: dict) -> dict:
    """Validate the exact first-trust checkpoint shape before policy binding."""
    if not isinstance(current, dict):
        raise EnrollmentError("QTC_FRESH_ANCHOR_CHECKPOINT_INVALID")
    current_state = current.get("state")
    trust = current_state.get("trust") if isinstance(current_state, dict) else None
    if (not isinstance(current_state, dict) or not isinstance(trust, dict)
            or not isinstance(trust.get("head"), str)):
        raise EnrollmentError("QTC_FRESH_ANCHOR_CHECKPOINT_INVALID")
    expected_state = {
        "workspace": qli_policy["workspace"],
        "trust": {"generation": 1, "head": trust["head"]},
        "scopes": {},
    }
    state = current_state
    if (current.get("workspace") != qli_policy["workspace"]
            or current.get("sequence") != 1
            or current.get("previous") is not None
            or current.get("previous_record") is not None
            or current.get("scope") != "trust"
            or current.get("transition") != "bootstrap"
            or current.get("activation_generation") != 0
            or current.get("trust_generation") != 1
            or current.get("revoked") is not False
            or state.get("workspace") != qli_policy["workspace"]
            or state.get("trust", {}).get("generation") != 1
            or state.get("scopes") != {}
            or state != expected_state
            or current.get("state_digest") != p.digest(state)):
        raise EnrollmentError("QTC_FRESH_ANCHOR_CHECKPOINT_INVALID")
    return current


def _fresh_anchor_checkpoint(qli_policy: dict) -> dict:
    """Read and validate the one allowed first-trust C3 checkpoint."""
    try:
        from qualification_anchor import read_transition_view
        view = read_transition_view(qli_policy, Path(qli_policy["checkout"]))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise EnrollmentError("QTC_FRESH_ANCHOR_READBACK_INVALID") from exc
    if (not isinstance(view, dict) or view.get("pending") is not None
            or view.get("migration_origin") is not None):
        raise EnrollmentError("QTC_FRESH_ANCHOR_CHECKPOINT_INVALID")
    return _validate_fresh_anchor_checkpoint(qli_policy, view.get("current"))


def _fresh_anchor_policy_pair(qli_policy: dict, qtc_policy: dict,
                              checkpoint: dict, root_key) -> tuple[dict, dict, bool]:
    """Bind the actual bootstrap checkpoint into both protected policies."""
    _validate_fresh_anchor_checkpoint(qli_policy, checkpoint)
    actual_digest = p.digest(checkpoint)
    anchor = qli_policy.get("anchor")
    if not isinstance(anchor, dict):
        raise EnrollmentError("QTC_FRESH_ANCHOR_POLICY_INVALID")
    empty_digest = p.digest({"workspace": qli_policy["workspace"],
                             "sequence": 0, "state": "empty"})
    if anchor.get("sequence") != 1 or anchor.get("checkpoint_digest") not in {
            empty_digest, actual_digest}:
        raise EnrollmentError("QTC_FRESH_ANCHOR_POLICY_CONFLICT")
    old_qli_digest = p.digest(qli_policy)
    qtc._validate_policy(qtc_policy, qli_policy, old_qli_digest)
    if qtc_policy.get("qli_policy_digest") != old_qli_digest:
        raise EnrollmentError("QTC_FRESH_ANCHOR_QTC_POLICY_CONFLICT")
    if anchor["checkpoint_digest"] == actual_digest:
        return (p.decode(p.canonical(qli_policy)),
                p.decode(p.canonical(qtc_policy)), True)
    next_qli = p.decode(p.canonical(qli_policy))
    next_qli["anchor"]["checkpoint_digest"] = actual_digest
    try:
        from dev_storage_r01_live_policy import parse
        parse(p.canonical(next_qli))
        require_complete_qli_policy(next_qli)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise EnrollmentError("QTC_FRESH_ANCHOR_QLI_POLICY_INVALID") from exc
    next_qli_digest = p.digest(next_qli)
    next_qtc = p.decode(p.canonical(qtc_policy))
    next_qtc["qli_policy_digest"] = next_qli_digest
    if isinstance(next_qtc.get("resource_scope"), dict):
        next_qtc["resource_scope"]["qli_policy_digest"] = next_qli_digest
    next_qtc["signature"] = ""
    next_qtc = _sign_qtc_policy(next_qtc, root_key, previous=qtc_policy)
    try:
        qtc._validate_policy(next_qtc, next_qli, next_qli_digest)
    except (OSError, ValueError, TypeError, KeyError, qtc.QTCError) as exc:
        raise EnrollmentError("QTC_FRESH_ANCHOR_QTC_POLICY_INVALID") from exc
    return next_qli, next_qtc, False


def _fresh_anchor_binding_state() -> dict | None:
    if not (FRESH_ANCHOR_BINDING_STATE.exists()
            or FRESH_ANCHOR_BINDING_STATE.is_symlink()):
        return None
    value = _read_fixed_json(FRESH_ANCHOR_BINDING_STATE, mode=0o644,
                             code="QTC_FRESH_ANCHOR_BINDING_STATE_INVALID")
    try:
        p.validate_schema("qtc-fresh-anchor-binding-state", value)
    except (OSError, ValueError, TypeError, KeyError, p.PolicyError) as exc:
        raise EnrollmentError("QTC_FRESH_ANCHOR_BINDING_STATE_INVALID") from exc
    required = {"schema_version", "status", "checkpoint_digest",
                "old_qli_digest", "new_qli_digest", "old_qtc_digest",
                "new_qtc_digest", "production_access",
                "qualification_execution", "sanitized"}
    if (set(value) != required
            or value["schema_version"] != FRESH_ANCHOR_BINDING_VERSION
            or value["status"] not in {"PREPARED", "COMMITTED"}
            or any(not isinstance(value[key], str) for key in (
                "checkpoint_digest", "old_qli_digest", "new_qli_digest",
                "old_qtc_digest", "new_qtc_digest"))
            or value["production_access"] is not False
            or value["qualification_execution"] != "not_started"
            or value["sanitized"] is not True):
        raise EnrollmentError("QTC_FRESH_ANCHOR_BINDING_STATE_INVALID")
    return value


def _stage_fresh_anchor_policy(path: Path, value: dict) -> None:
    expected = p.digest(value)
    if path.exists() or path.is_symlink():
        _fixed_regular(path, mode=0o644,
                       code="QTC_FRESH_ANCHOR_STAGE_CUSTODY_INVALID")
        if _file_digest(path) != expected:
            raise EnrollmentError("QTC_FRESH_ANCHOR_STAGE_CHANGED")
        return
    _write_json(path, value, owner=0, mode=0o644)
    if _file_digest(path) != expected:
        raise EnrollmentError("QTC_FRESH_ANCHOR_STAGE_DIGEST_INVALID")


def _replace_fresh_anchor_file(source: Path, destination: Path, *, old_digest: str,
                               new_digest: str, transaction_id: str) -> None:
    _fixed_regular(source, mode=0o644, code="QTC_FRESH_ANCHOR_STAGE_CUSTODY_INVALID")
    _replace_protected_file(
        source, destination, mode=0o644, old_digest=old_digest,
        new_digest=new_digest, source_size=source.stat().st_size,
        transaction_id="fresh-anchor-" + transaction_id, source_mode=0o644)


def bind_fresh_anchor() -> dict:
    """Bind a committed P4 trust bootstrap into QL-I/QTC atomically enough to recover.

    The two policy files cannot be renamed as one filesystem object.  A fixed
    durable PREPARED record and root-owned staged copies make a crash or process
    interruption recoverable without treating a mixed pair as ready.
    """
    _protected_entrypoint()
    if not ENROLLMENT_STATE.exists():
        raise EnrollmentError("QTC_FRESH_ANCHOR_ENROLLMENT_REQUIRED")
    enrollment = _enrollment_state()
    if enrollment is None or enrollment.get("status") not in {
            "ENROLLED", "ENROLLMENT_RECONCILIATION_REQUIRED"}:
        raise EnrollmentError("QTC_FRESH_ANCHOR_ENROLLMENT_REQUIRED")
    with _enrollment_transaction():
        state = _fresh_anchor_binding_state()
        binding_reused = False
        if state is None:
            qli_policy, old_qli_digest = load()
            require_complete_qli_policy(qli_policy)
            checkpoint = _fresh_anchor_checkpoint(qli_policy)
            qtc_policy, old_qtc_digest, _ = qtc.load_provisioning_policy(
                qli_policy, old_qli_digest, Path(qli_policy["checkout"]),
                allow_administrator=True)
            root_key = _private_key(ROOT_KEY_PATH, 0)
            next_qli, next_qtc, reused = _fresh_anchor_policy_pair(
                qli_policy, qtc_policy, checkpoint, root_key)
            new_qli_digest = p.digest(next_qli)
            new_qtc_digest = p.digest(next_qtc)
            if reused:
                binding_reused = True
                FRESH_ANCHOR_BINDING_STAGE_ROOT.mkdir(mode=0o751, parents=True, exist_ok=True)
                qtc._directory(FRESH_ANCHOR_BINDING_STAGE_ROOT, owner=0,
                               code="QTC_FRESH_ANCHOR_STAGE_CUSTODY_INVALID")
                _stage_fresh_anchor_policy(FRESH_ANCHOR_BINDING_STAGE_QLI, next_qli)
                _stage_fresh_anchor_policy(FRESH_ANCHOR_BINDING_STAGE_QTC, next_qtc)
                state = {
                    "schema_version": FRESH_ANCHOR_BINDING_VERSION,
                    "status": "COMMITTED", "checkpoint_digest": p.digest(checkpoint),
                    "old_qli_digest": old_qli_digest, "new_qli_digest": new_qli_digest,
                    "old_qtc_digest": old_qtc_digest, "new_qtc_digest": new_qtc_digest,
                    "production_access": False, "qualification_execution": "not_started",
                    "sanitized": True,
                }
                _write_json(FRESH_ANCHOR_BINDING_STATE, state, owner=0, mode=0o644)
            else:
                FRESH_ANCHOR_BINDING_STAGE_ROOT.mkdir(mode=0o751, parents=True, exist_ok=True)
                qtc._directory(FRESH_ANCHOR_BINDING_STAGE_ROOT, owner=0,
                               code="QTC_FRESH_ANCHOR_STAGE_CUSTODY_INVALID")
                _stage_fresh_anchor_policy(FRESH_ANCHOR_BINDING_STAGE_QLI, next_qli)
                _stage_fresh_anchor_policy(FRESH_ANCHOR_BINDING_STAGE_QTC, next_qtc)
                state = {
                    "schema_version": FRESH_ANCHOR_BINDING_VERSION,
                    "status": "PREPARED", "checkpoint_digest": p.digest(checkpoint),
                    "old_qli_digest": old_qli_digest, "new_qli_digest": new_qli_digest,
                    "old_qtc_digest": old_qtc_digest, "new_qtc_digest": new_qtc_digest,
                    "production_access": False, "qualification_execution": "not_started",
                    "sanitized": True,
                }
                _write_json(FRESH_ANCHOR_BINDING_STATE, state, owner=0, mode=0o644)
        else:
            qli_policy, _ = load()
            require_complete_qli_policy(qli_policy)
            checkpoint = _fresh_anchor_checkpoint(qli_policy)
            if p.digest(checkpoint) != state["checkpoint_digest"]:
                raise EnrollmentError("QTC_FRESH_ANCHOR_CHECKPOINT_CHANGED")
            _fixed_regular(FRESH_ANCHOR_BINDING_STAGE_QLI, mode=0o644,
                           code="QTC_FRESH_ANCHOR_STAGE_CUSTODY_INVALID")
            _fixed_regular(FRESH_ANCHOR_BINDING_STAGE_QTC, mode=0o644,
                           code="QTC_FRESH_ANCHOR_STAGE_CUSTODY_INVALID")
            next_qli = _read_fixed_json(FRESH_ANCHOR_BINDING_STAGE_QLI, mode=0o644,
                                        code="QTC_FRESH_ANCHOR_STAGE_INVALID")
            next_qtc = _read_fixed_json(FRESH_ANCHOR_BINDING_STAGE_QTC, mode=0o644,
                                        code="QTC_FRESH_ANCHOR_STAGE_INVALID")
            if (p.digest(next_qli) != state["new_qli_digest"]
                    or p.digest(next_qtc) != state["new_qtc_digest"]):
                raise EnrollmentError("QTC_FRESH_ANCHOR_STAGE_CHANGED")

        qli_current = _file_digest(QLI_POLICY_PATH)
        qtc_current = _file_digest(qtc.POLICY_PATH)
        for current, old, new in ((qli_current, state["old_qli_digest"], state["new_qli_digest"]),
                                  (qtc_current, state["old_qtc_digest"], state["new_qtc_digest"])):
            if current not in {old, new}:
                raise EnrollmentError("QTC_FRESH_ANCHOR_POLICY_CONFLICT")
        if qli_current != state["new_qli_digest"]:
            _replace_fresh_anchor_file(
                FRESH_ANCHOR_BINDING_STAGE_QLI, QLI_POLICY_PATH,
                old_digest=state["old_qli_digest"], new_digest=state["new_qli_digest"],
                transaction_id=state["checkpoint_digest"][:32])
        if qtc_current != state["new_qtc_digest"]:
            _replace_fresh_anchor_file(
                FRESH_ANCHOR_BINDING_STAGE_QTC, qtc.POLICY_PATH,
                old_digest=state["old_qtc_digest"], new_digest=state["new_qtc_digest"],
                transaction_id=state["checkpoint_digest"][:32])
        binding_reused = binding_reused or (
            qli_current == state["new_qli_digest"]
            and qtc_current == state["new_qtc_digest"])
        state = {**state, "status": "COMMITTED"}
        _write_json(FRESH_ANCHOR_BINDING_STATE, state, owner=0, mode=0o644)
        qli_policy, qli_digest = load()
        require_complete_qli_policy(qli_policy)
        qtc_policy, qtc_digest, _ = qtc.load_provisioning_policy(
            qli_policy, qli_digest, Path(qli_policy["checkout"]),
            allow_administrator=True)
        if qtc_digest != state["new_qtc_digest"]:
            raise EnrollmentError("QTC_FRESH_ANCHOR_POLICY_CONFLICT")
        qtc._validate_policy(qtc_policy, qli_policy, qli_digest)
        result = qtc.reconcile(qli_policy, qli_digest, apply=True,
                               restart_services=True)
        _start_administrator_service(qli_policy, qli_digest, restart_existing=True)
        updated = p.decode(p.canonical(enrollment))
        effects = set(updated.get("effects") or [])
        effects.add("fresh_p4_trust_checkpoint_bound")
        updated["effects"] = sorted(effects)
        updated["qli_policy_digest"] = qli_digest
        updated["c3_checkpoint_digest"] = state["checkpoint_digest"]
        updated["status"] = "ENROLLED"
        updated["reason_codes"] = []
        _mark_phase(updated, "07_readiness", "READY",
                    effects=["fresh_anchor_bound", "services_reconciled",
                             "qualification_not_started"])
        _write_json(ENROLLMENT_STATE, updated, owner=0, mode=0o644)
    return {"status": "FRESH_ANCHOR_REUSED" if binding_reused else "FRESH_ANCHOR_BOUND",
            "checkpoint_digest": state["checkpoint_digest"],
            "qli_policy_digest": qli_digest, "qtc_policy_digest": qtc_digest,
            "effects": result.get("effects", []), "production_access": False,
            "qualification_execution": "not_started", "binding_reused": binding_reused,
            "sanitized": True}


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


def _new_service_key(path: Path, owner: int, *, allow_create: bool = True):
    if path.parent not in {qtc.STATE_ROOT / "keys", qtc.STATE_ROOT / "keys" / "credentials"}:
        raise EnrollmentError("QTC_SERVICE_KEY_CUSTODY_INVALID")
    path.parent.mkdir(mode=0o711, parents=True, exist_ok=True)
    parent_info = path.parent.stat()
    if (not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
            or parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022):
        raise EnrollmentError("QTC_SERVICE_KEY_CUSTODY_INVALID")
    if path.exists() or path.is_symlink():
        return _private_key(path, owner)
    if not allow_create:
        raise EnrollmentError("QTC_SERVICE_KEY_REQUIRED_FOR_EXISTING_STATE")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        key = Ed25519PrivateKey.generate()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
            stream.write(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
            stream.flush()
            os.fsync(stream.fileno())
        os.chown(path, owner, -1)
        return key
    except (ImportError, OSError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_SERVICE_KEY_ESTABLISHMENT_FAILED") from exc


def _ensure_owned_directory(path: Path, owner: int, mode: int = 0o700) -> None:
    if path.exists() or path.is_symlink():
        qtc._directory(path, owner=owner, code="QTC_ENROLLMENT_DIRECTORY_CUSTODY_INVALID")
        return
    if path.parent.is_symlink() or not path.parent.is_dir():
        raise EnrollmentError("QTC_ENROLLMENT_DIRECTORY_PARENT_INVALID")
    path.mkdir(mode=mode)
    os.chown(path, owner, -1)
    os.chmod(path, mode)


def _chown_checkout_tree(root: Path, owner: int) -> None:
    """Close custody on a freshly cloned, source-approved checkout."""
    for current, directories, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        for name in [*directories, *files]:
            path = current_path / name
            info = path.lstat()
            if (path.is_symlink()
                    or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode))
                    or (stat.S_ISDIR(info.st_mode) and info.st_nlink < 2)
                    or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1)):
                raise EnrollmentError("QTC_ENROLLMENT_CHECKOUT_CUSTODY_INVALID")
            os.chown(path, owner, -1)
            os.chmod(path, 0o700 if stat.S_ISDIR(info.st_mode)
                     else (0o700 if info.st_mode & stat.S_IXUSR else 0o600))
        info = current_path.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_nlink < 2
                or info.st_uid != owner):
            os.chown(current_path, owner, -1)
        os.chmod(current_path, 0o700)


def _materialize_checkout(plan: dict, source: dict) -> tuple[Path, str]:
    checkout = QUALIFICATION_CHECKOUT
    executor_uid = plan["first_enrollment"]["executor_uid"]
    if checkout.exists() or checkout.is_symlink():
        if checkout.is_symlink() or not checkout.is_dir():
            raise EnrollmentError("QTC_ENROLLMENT_CHECKOUT_CUSTODY_INVALID")
        observed = qtc.source_identity(checkout, allow_non_owner=True)
        if ({key: observed.get(key) for key in ("repository", "branch", "commit", "tree", "dirty")}
                != {"repository": "https://github.com/" + qtc.REPOSITORY,
                   "branch": qtc.BRANCH, "commit": source["commit"],
                   "tree": source["tree"], "dirty": False}):
            raise EnrollmentError("QTC_ENROLLMENT_CHECKOUT_SOURCE_MISMATCH")
        info = checkout.stat()
        if info.st_uid != executor_uid or stat.S_IMODE(info.st_mode) & 0o022:
            raise EnrollmentError("QTC_ENROLLMENT_CHECKOUT_CUSTODY_INVALID")
    else:
        parent = checkout.parent
        qtc._directory(parent, owner=0, code="QTC_ENROLLMENT_CHECKOUT_PARENT_INVALID")
        temporary = parent / (checkout.name + ".installing")
        if temporary.exists() or temporary.is_symlink():
            raise EnrollmentError("QTC_ENROLLMENT_RECONCILIATION_REQUIRED")
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        try:
            subprocess.run([
                "git", "clone", "--no-local", "--no-hardlinks", "--branch", qtc.BRANCH,
                str(PROTECTED_STAGED_SOURCE), str(temporary),
            ], check=True, timeout=120, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, env=env)
            subprocess.run(["git", "-C", str(temporary), "remote", "set-url", "origin",
                            "https://github.com/" + qtc.REPOSITORY], check=True,
                           timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env=env)
            observed = qtc.source_identity(temporary, allow_non_owner=True)
            if (observed.get("repository") != "https://github.com/" + qtc.REPOSITORY
                    or observed.get("branch") != qtc.BRANCH
                    or observed.get("commit") != source["commit"]
                    or observed.get("tree") != source["tree"]
                    or observed.get("dirty") is not False):
                raise EnrollmentError("QTC_ENROLLMENT_CHECKOUT_SOURCE_MISMATCH")
            _chown_checkout_tree(temporary, executor_uid)
            os.replace(temporary, checkout)
        except EnrollmentError:
            raise
        except (OSError, subprocess.SubprocessError) as exc:
            raise EnrollmentError("QTC_ENROLLMENT_CHECKOUT_ESTABLISHMENT_FAILED") from exc
    _ensure_owned_directory(QUALIFICATION_EVIDENCE, executor_uid)
    _ensure_owned_directory(QUALIFICATION_RUNTIME, executor_uid)
    try:
        from dev_storage_authority import workspace_identity
        descriptor = os.open(checkout, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            workspace = workspace_identity(checkout, descriptor)
        finally:
            os.close(descriptor)
    except (OSError, ValueError, TypeError) as exc:
        raise EnrollmentError("QTC_ENROLLMENT_WORKSPACE_IDENTITY_UNAVAILABLE") from exc
    return checkout, workspace


def _read_c3_ledger_workspace(qli_policy: dict) -> str:
    """Read the preserved C3 identity without opening the ledger for writes."""
    c3 = qli_policy.get("c3") if isinstance(qli_policy, dict) else None
    if not isinstance(c3, dict):
        raise EnrollmentError("QTC_UPGRADE_C3_LEDGER_BINDING_INVALID")
    try:
        service_uid = int(c3["service_uid"])
        ledger_path = Path(c3["ledger_path"])
    except (KeyError, TypeError, ValueError) as exc:
        raise EnrollmentError("QTC_UPGRADE_C3_LEDGER_BINDING_INVALID") from exc
    expected_path = qtc.STATE_ROOT / "c3" / "anchor.sqlite3"
    if ledger_path != expected_path:
        raise EnrollmentError("QTC_UPGRADE_C3_LEDGER_BINDING_INVALID")
    try:
        qtc._directory(ledger_path.parent, owner=service_uid,
                       code="QTC_UPGRADE_C3_LEDGER_CUSTODY_INVALID")
        qtc._regular(ledger_path, owner=service_uid, private=True,
                     code="QTC_UPGRADE_C3_LEDGER_CUSTODY_INVALID")
        connection = sqlite3.connect(
            "file:" + str(ledger_path) + "?mode=ro", uri=True, timeout=3)
        try:
            row = connection.execute(
                "SELECT workspace FROM identity").fetchone()
        finally:
            connection.close()
    except (OSError, sqlite3.Error, qtc.QTCError) as exc:
        raise EnrollmentError("QTC_UPGRADE_C3_LEDGER_BINDING_INVALID") from exc
    workspace = row[0] if row is not None else None
    if (not isinstance(workspace, str)
            or not __import__("re").fullmatch(r"[a-f0-9]{64}", workspace)):
        raise EnrollmentError("QTC_UPGRADE_C3_LEDGER_BINDING_INVALID")
    return workspace


def _upgrade_checkout(plan: dict, source: dict, old_qli: dict,
                      upgrade_state: dict) -> tuple[Path, str]:
    """Preserve the old executor checkout and establish the replacement checkout."""
    checkout = Path(old_qli["checkout"])
    if checkout != QUALIFICATION_CHECKOUT:
        raise EnrollmentError("QTC_UPGRADE_CHECKOUT_PATH_INVALID")
    ledger_workspace = _read_c3_ledger_workspace(old_qli)
    policy_workspace = old_qli.get("workspace")
    if policy_workspace != ledger_workspace:
        recovery = upgrade_state.get("recovery")
        if (upgrade_state.get("status") not in {
                "PUBLISHED", "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION",
                "RECONCILIATION_REQUIRED",
        } or not isinstance(recovery, dict)
                or recovery.get("mode") not in {
                    UPGRADE_RECOVERY_SERVICE_START_MODE,
                    UPGRADE_RECOVERY_OPERATIONAL_MODE,
                    UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                    UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                    UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                    UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                    UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
                }):
            raise EnrollmentError("QTC_UPGRADE_WORKSPACE_BINDING_INVALID")
    expected_old = {
        "repository": "https://github.com/" + qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "commit": upgrade_state["previous"]["source_commit"],
        "tree": upgrade_state["previous"]["source_tree"],
        "dirty": False,
    }
    expected_new = {
        "repository": "https://github.com/" + qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "commit": source["commit"], "tree": source["tree"], "dirty": False,
    }
    # A chained, Owner-authorized recovery can leave the executor checkout at
    # the exact source of the immediately preceding failed transaction.  That
    # source is neither the original installed revision nor this replacement,
    # but it is safe to preserve only when the durable recovery record binds it
    # to a different failed transaction and its already-published source.
    recovery = upgrade_state.get("recovery")
    expected_recovery = None
    if isinstance(recovery, dict):
        failed_transaction_id = recovery.get("failed_transaction_id")
        failed_package_identity = recovery.get("failed_package_identity")
        failed_plan_id = recovery.get("failed_plan_id")
        failed_source_commit = recovery.get("failed_source_commit")
        failed_source_tree = recovery.get("failed_source_tree")
        effective_transaction_id = recovery.get("effective_publication_transaction_id")
        effective_source_commit = recovery.get("effective_source_commit")
        effective_source_tree = recovery.get("effective_source_tree")
        intermediate_source_commit = recovery.get(
            "intermediate_source_commit", failed_source_commit)
        intermediate_source_tree = recovery.get(
            "intermediate_source_tree", failed_source_tree)
        if (
            recovery.get("mode") in {
                UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
                UPGRADE_RECOVERY_ADMIN_READ_MODE,
                UPGRADE_RECOVERY_SERVICE_START_MODE,
                UPGRADE_RECOVERY_OPERATIONAL_MODE,
                UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE,
                UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
                UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
                UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
            }
            and isinstance(failed_transaction_id, str)
            and __import__("re").fullmatch(r"[a-f0-9]{64}", failed_transaction_id)
            and failed_transaction_id != upgrade_state.get("transaction_id")
            and effective_transaction_id == failed_transaction_id
            and isinstance(failed_package_identity, str)
            and __import__("re").fullmatch(r"[a-f0-9]{64}", failed_package_identity)
            and isinstance(failed_plan_id, str)
            and __import__("re").fullmatch(r"[a-f0-9]{64}", failed_plan_id)
            and isinstance(failed_source_commit, str)
            and __import__("re").fullmatch(r"[0-9a-f]{40}", failed_source_commit)
            and isinstance(failed_source_tree, str)
            and __import__("re").fullmatch(r"[0-9a-f]{40}", failed_source_tree)
            and failed_source_commit == effective_source_commit
            and failed_source_tree == effective_source_tree
            and isinstance(intermediate_source_commit, str)
            and __import__("re").fullmatch(
                r"[0-9a-f]{40}", intermediate_source_commit)
            and isinstance(intermediate_source_tree, str)
            and __import__("re").fullmatch(
                r"[0-9a-f]{40}", intermediate_source_tree)
            and recovery.get("enrollment_status") == "ENROLLMENT_RECONCILIATION_REQUIRED"
            and isinstance(recovery.get("failed_reason_codes"), list)
            and recovery["failed_reason_codes"]
            and all(isinstance(reason, str) and reason
                    for reason in recovery["failed_reason_codes"])
            and isinstance(upgrade_state.get("effects"), list)
            and {"replacement_source_materialized",
                 "enrollment_reconciliation_started"}.issubset(
                     set(upgrade_state["effects"]))
            and (UPGRADE_TRANSACTION_ROOT / failed_transaction_id).is_dir()
            and not (UPGRADE_TRANSACTION_ROOT / failed_transaction_id).is_symlink()
        ):
            expected_recovery = {
                "repository": "https://github.com/" + qtc.REPOSITORY,
                "branch": qtc.BRANCH,
                "commit": intermediate_source_commit,
                "tree": intermediate_source_tree,
                "dirty": False,
            }
    if checkout.exists() or checkout.is_symlink():
        if checkout.is_symlink() or not checkout.is_dir():
            raise EnrollmentError("QTC_UPGRADE_CHECKOUT_CUSTODY_INVALID")
        observed = qtc.source_identity(checkout, allow_non_owner=True)
        if {key: observed.get(key) for key in expected_new} == expected_new:
            checkout, _ = _materialize_checkout(plan, source)
            return checkout, ledger_workspace
        if {key: observed.get(key) for key in expected_old} == expected_old:
            preserved_identity = expected_old
        elif (expected_recovery is not None
              and {key: observed.get(key) for key in expected_recovery}
              == expected_recovery):
            preserved_identity = expected_recovery
        else:
            raise EnrollmentError("QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT")
        info = checkout.stat()
        if info.st_uid != old_qli["executor_uid"] or stat.S_IMODE(info.st_mode) & 0o022:
            raise EnrollmentError("QTC_UPGRADE_CHECKOUT_CUSTODY_INVALID")
        backup = checkout.parent / (checkout.name + ".previous-" + upgrade_state["transaction_id"][:16])
        if backup.exists() or backup.is_symlink():
            if backup.is_symlink() or not backup.is_dir():
                raise EnrollmentError("QTC_UPGRADE_CHECKOUT_BACKUP_INVALID")
            if qtc.source_identity(backup, allow_non_owner=True) != preserved_identity:
                raise EnrollmentError("QTC_UPGRADE_CHECKOUT_BACKUP_INVALID")
        else:
            os.replace(checkout, backup)
            _fsync_directory(checkout.parent)
        if str(backup) not in upgrade_state["preserved_paths"]:
            upgrade_state["preserved_paths"].append(str(backup))
            _upgrade_state_advance(upgrade_state, upgrade_state["status"],
                                   "CHECKOUT_PRESERVED", effect="historical_checkout_preserved")
    checkout, _ = _materialize_checkout(plan, source)
    return checkout, ledger_workspace


def _containment_binding_transition_is_bound(
        upgrade_state: dict, qli_policy: dict, containment: dict,
        resource_scope: dict, prior_qli_policy: dict | None = None) -> bool:
    """Allow one controlled empty-cgroup identity update during recovery."""
    recovery = upgrade_state.get("recovery") if isinstance(upgrade_state, dict) else None
    cgroup = containment.get("cgroup") if isinstance(containment, dict) else None
    binding_qli_digest = (p.digest(prior_qli_policy)
                          if isinstance(prior_qli_policy, dict)
                          else p.digest(qli_policy))
    replacement = upgrade_state.get("replacement") if isinstance(upgrade_state, dict) else None
    if (not isinstance(recovery, dict)
            or recovery.get("mode") != UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE
            or recovery.get("failed_reason_codes")
            != [CONTAINMENT_BINDING_FAILURE_CODE]
            or upgrade_state.get("status") not in {
                "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION"
            }
            or upgrade_state.get("production_access") is not False
            or upgrade_state.get("qualification_execution") != "not_started"
            or not isinstance(cgroup, dict)
            or cgroup.get("path") != "/sys/fs/cgroup/pocketlab-qualification"
            or cgroup.get("populated") is not False
            or cgroup.get("resource_scope_digest") != p.digest(resource_scope)
            or not isinstance(cgroup.get("identity"), str)
            or not qtc._hex(cgroup["identity"], 64)
            or cgroup["identity"] == qli_policy.get("cgroup_identity")
            or qli_policy.get("cgroup_parent") != cgroup.get("path")
            or recovery.get("effective_qli_policy_digest") != binding_qli_digest
            or not isinstance(replacement, dict)
            or replacement.get("source_commit") != qli_policy.get("source_head")
            or replacement.get("source_tree") != qli_policy.get("source_tree")
            or (isinstance(prior_qli_policy, dict)
                and (prior_qli_policy.get("source_head")
                     != recovery.get("effective_source_commit")
                     or prior_qli_policy.get("source_tree")
                     != recovery.get("effective_source_tree")))):
        return False
    required_effects = {
        "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    }
    if not required_effects.issubset(set(upgrade_state.get("effects") or [])):
        return False
    failed_transaction = recovery.get("failed_transaction_id")
    return (isinstance(failed_transaction, str)
            and failed_transaction != upgrade_state.get("transaction_id")
            and (UPGRADE_TRANSACTION_ROOT / failed_transaction).is_dir()
            and not (UPGRADE_TRANSACTION_ROOT / failed_transaction).is_symlink())


def _upgrade_qli_policy(plan: dict, source: dict, checkout: Path,
                        workspace: str, old: dict) -> dict:
    """Derive a new QL-I binding while retaining authority and key continuity."""
    if old["runtime"]["baseline_sha"] == source["commit"]:
        raise EnrollmentError("QTC_UPGRADE_BASELINE_BINDING_INVALID")
    value = p.decode(p.canonical(old))
    policy_revision = "qli-upgrade-" + plan["plan_id"][:16]
    contracts = {
        "catalog": _digest_file(checkout, "contracts/dev-storage/p4-qualification-cases.json"),
        "tools": _digest_file(checkout, "contracts/metadata/documentation-security-tools.json"),
        "policy": _digest_file(checkout, "contracts/dev-storage/qtc-provisioning-policy.schema.json"),
    }
    value.update({
        "source_head": source["commit"], "source_tree": source["tree"],
        "workspace": workspace, "contracts_digest": p.digest(contracts),
        "catalog_sha256": contracts["catalog"], "tools_sha256": contracts["tools"],
        "checkout": str(checkout),
        "policy_revision": policy_revision,
        "runtime_identity": p.digest({"source": source,
                                       "baseline": value["runtime"]["baseline_sha"],
                                       "workspace": workspace}),
    })
    runtime = dict(value["runtime"])
    runtime.update({
        "policy_revision": policy_revision,
        "metadata_sha256": contracts["tools"],
        "source_sha256": p.digest(source),
        "frontend_sha256": p.digest({"surface": "development-only", "source": source}),
        "root_sha256": p.digest({"path": str(QUALIFICATION_RUNTIME / "root"), "source": source}),
        "attestation_root_sha256": p.digest({"schema": "qtc-run-bound-observer", "source": source}),
    })
    value["runtime"] = runtime
    authority = dict(value["authority"])
    authority["policy_revision"] = policy_revision
    value["authority"] = authority
    c3 = dict(value["c3"])
    c3["workspace"] = workspace
    value["c3"] = c3
    anchor = dict(value["anchor"])
    anchor["workspace"] = workspace
    value["anchor"] = anchor
    egress = dict(value["egress"])
    egress["launcher_sha256"] = plan["bundle"]["file_digests"][
        "scripts/dev/lite/qualification_containment_launcher.py"]
    egress["policy_digest"] = p.digest({
        "allowed_hosts": egress["allowed_hosts"],
        "destination_bindings": egress["destination_bindings"],
        "launcher_sha256": egress["launcher_sha256"],
    })
    value["egress"] = egress
    return value


def _preserve_qtc_policy_continuity(policy: dict, previous: dict | None) -> dict:
    """Keep administrator and delegated authority epochs across an upgrade."""
    if not previous:
        return policy
    value = p.decode(p.canonical(policy))
    for key in ("authority_epoch", "delegation_revision"):
        if key in previous:
            value[key] = previous[key]
    if isinstance(previous.get("delegated_authority"), dict):
        old_delegated = previous["delegated_authority"]
        delegated = dict(value["delegated_authority"])
        for key in ("key_id", "public_key", "scope_digest", "issued_by", "service_uid", "socket", "unit"):
            if key in old_delegated:
                delegated[key] = old_delegated[key]
        value["delegated_authority"] = delegated
    return value


def _digest_file(root: Path, relative: str) -> str:
    path = root / relative
    return qtc._file_digest(path)


def _key_custody_digest(paths: list[Path], owner: int) -> str:
    return p.digest({"owner": owner, "paths": [str(path) for path in sorted(paths, key=str)],
                     "mode": "0600", "private_material": True})


def _initialize_ledgers(plan: dict, role_uids: dict, materials: dict,
                        workspace: str, qli_digest_seed: str) -> dict:
    """Initialize or verify each durable role ledger without clearing history."""
    signer_dir = qtc.STATE_ROOT / "signer"
    c3_dir = qtc.STATE_ROOT / "c3"
    credential_dir = qtc.STATE_ROOT / "credentials"
    delegated_dir = qtc.STATE_ROOT / "delegated"
    pending_directories = []
    for path, owner in ((signer_dir, role_uids["signer"]),
                        (c3_dir, role_uids["c3"]),
                        (credential_dir, role_uids["credential_custodian"]),
                        (delegated_dir, role_uids["delegated_authority"])):
        if path.exists() or path.is_symlink():
            info = path.stat() if not path.is_symlink() else None
            if (info is not None and info.st_uid == 0
                    and (stat.S_IMODE(info.st_mode) & 0o022) == 0
                    and not any(path.iterdir())):
                # A crash after mkdir and before schema creation leaves a
                # bounded, empty root-owned marker. It is safe to resume only
                # that known empty directory; populated unknown state blocks.
                pending_directories.append((path, owner))
            else:
                qtc._directory(path, owner=owner, code="QTC_LEDGER_DIRECTORY_CUSTODY_INVALID")
        else:
            path.mkdir(mode=0o700)
            pending_directories.append((path, owner))
    signer_ledger = signer_dir / "ledger.sqlite3"
    c3_ledger = c3_dir / "anchor.sqlite3"
    credential_state = credential_dir / "state.json"
    delegated_ledger = delegated_dir / "requests.sqlite3"
    effects = []
    if signer_ledger.exists() or signer_ledger.is_symlink():
        qtc._regular(signer_ledger, owner=role_uids["signer"], private=True,
                     code="QTC_SIGNER_LEDGER_CUSTODY_INVALID")
        effects.append("signer_ledger_reused")
    else:
        from qualification_independent_authority import initialize_ledger_as_administrator
        initialize_ledger_as_administrator(signer_ledger, role_uids["signer"])
        effects.append("signer_ledger_created")
    if (signer_dir, role_uids["signer"]) in pending_directories:
        os.chown(signer_dir, role_uids["signer"], -1)
        os.chmod(signer_dir, 0o700)
    if c3_ledger.exists() or c3_ledger.is_symlink():
        qtc._regular(c3_ledger, owner=role_uids["c3"], private=True,
                     code="QTC_C3_LEDGER_CUSTODY_INVALID")
        effects.append("c3_ledger_reused")
    else:
        from dev_storage_anchor_service import initialize_database_as_administrator
        initialize_database_as_administrator(c3_dir, workspace, role_uids["c3"])
        effects.append("c3_ledger_created")
    if (c3_dir, role_uids["c3"]) in pending_directories:
        os.chown(c3_dir, role_uids["c3"], -1)
        os.chmod(c3_dir, 0o700)
    if credential_state.exists() or credential_state.is_symlink():
        qtc._regular(credential_state, owner=role_uids["credential_custodian"], private=True,
                     code="QTC_CREDENTIAL_STATE_CUSTODY_INVALID")
        effects.append("credential_state_reused")
    else:
        from qualification_credentials import initialize_state_as_administrator
        initialize_state_as_administrator(
            credential_state, role_uids["credential_custodian"],
            {role: _public_hex(materials["credential_keys"][role])
             for role in INITIAL_CREDENTIAL_ROLES}, qli_digest_seed)
        effects.append("credential_state_created")
    if (credential_dir, role_uids["credential_custodian"]) in pending_directories:
        os.chown(credential_dir, role_uids["credential_custodian"], -1)
        os.chmod(credential_dir, 0o700)
    if delegated_ledger.exists() or delegated_ledger.is_symlink():
        qtc._regular(delegated_ledger, owner=role_uids["delegated_authority"], private=True,
                     code="QTC_DELEGATED_STATE_CUSTODY_INVALID")
        effects.append("delegated_ledger_reused")
    else:
        from qualification_delegated_authority import initialize_ledger_as_administrator
        initialize_ledger_as_administrator(delegated_ledger, role_uids["delegated_authority"])
        effects.append("delegated_ledger_created")
    if (delegated_dir, role_uids["delegated_authority"]) in pending_directories:
        os.chown(delegated_dir, role_uids["delegated_authority"], -1)
        os.chmod(delegated_dir, 0o700)
    for path, owner in pending_directories:
        os.chown(path, owner, -1)
        os.chmod(path, 0o700)
    return {"signer": signer_ledger, "c3": c3_ledger, "credentials": credential_state,
            "delegated": delegated_ledger, "effects": effects}


def _initial_qli_policy(plan: dict, source: dict, checkout: Path, workspace: str,
                        role_uids: dict, materials: dict, containment: dict,
                        ledgers: dict) -> dict:
    """Build the complete first QL-I policy before any candidate admission."""
    first = plan["first_enrollment"]
    baseline = first["baseline_commit"]
    policy_revision = "qli-enrolled-" + plan["plan_id"][:16]
    authority_epoch = "qli-root-" + plan["plan_id"][:16]
    delegation_revision = "qli-delegation-" + plan["plan_id"][:16]
    signer_socket = qtc.RUN_ROOT / "signer" / "signer.sock"
    observer_socket = qtc.RUN_ROOT / "runtime-observer" / "observer.sock"
    c3_socket = qtc.RUN_ROOT / "c3" / "c3.sock"
    credential_socket = qtc.RUN_ROOT / "credential-custodian" / "custodian.sock"
    containment_observation = qtc.RUN_ROOT / "containment-observer" / "observation.json"
    egress_attestation = qtc.RUN_ROOT / "containment-observer" / "egress-attestation.json"
    launcher = qtc.TRUST_ROOT / "current" / "scripts/dev/lite/qualification_containment_launcher.py"
    launcher_digest = plan["bundle"]["file_digests"]["scripts/dev/lite/qualification_containment_launcher.py"]
    qli_resource_scope = {
        "github": {"cpu_seconds": 900, "memory_bytes": first["resource_scope"]["memory_bytes"],
                    "processes": first["resource_scope"]["processes"]},
        "pypi": {"cpu_seconds": 900, "memory_bytes": first["resource_scope"]["memory_bytes"],
                  "processes": first["resource_scope"]["processes"]},
        "anchor": {"cpu_seconds": 60, "memory_bytes": 256 * 1024 * 1024,
                    "processes": 32},
        "runtime": {"cpu_seconds": 300, "memory_bytes": first["resource_scope"]["memory_bytes"],
                     "processes": first["resource_scope"]["processes"]},
    }
    key_paths = [
        qtc.STATE_ROOT / "keys" / name for name in
        ("promotion.key", "recovery.key", "evidence.key", "runtime-observer.key",
         "c3.key", "credential-custodian.key", "producer-reviewer.key",
         "containment-observer.key", "delegated-authority.key")
    ] + [qtc.STATE_ROOT / "keys" / "credentials" / (role + ".key")
         for role in INITIAL_CREDENTIAL_ROLES]
    public = {name: _public_hex(key) for name, key in materials["signer_keys"].items()}
    public.update({name: _public_hex(materials[name + "_key"])
                   for name in ("runtime_observer", "c3", "credential_custodian",
                                "producer_reviewer", "containment_observer",
                                "delegated_authority")})
    public["administrator"] = materials["root_public"]
    contracts = {
        "catalog": _digest_file(checkout, "contracts/dev-storage/p4-qualification-cases.json"),
        "tools": _digest_file(checkout, "contracts/metadata/documentation-security-tools.json"),
        "policy": _digest_file(checkout, "contracts/dev-storage/qtc-provisioning-policy.schema.json"),
    }
    runtime = {
        "root_parent": str(QUALIFICATION_RUNTIME / "root"),
        "baseline_sha": baseline,
        "policy_revision": policy_revision,
        "metadata_sha256": contracts["tools"],
        "source_sha256": p.digest(source),
        "frontend_sha256": p.digest({"surface": "development-only", "source": source}),
        "root_sha256": p.digest({"path": str(QUALIFICATION_RUNTIME / "root"), "source": source}),
        "attestation_root_sha256": p.digest({"schema": "qtc-run-bound-observer", "source": source}),
        "promotion_key_sha256": public["promotion"],
        "recovery_key_sha256": public["recovery"],
    }
    egress = {
        "launcher": str(launcher), "launcher_sha256": launcher_digest,
        "policy_digest": p.digest({"allowed_hosts": first["allowed_hosts"],
                                    "destination_bindings": containment["bindings"],
                                    "launcher_sha256": launcher_digest}),
        "network_namespace": containment["namespace"],
        "cgroup_identity": containment["cgroup"]["identity"],
        "allowed_hosts": first["allowed_hosts"],
        "max_response_bytes": first["resource_scope"]["max_response_bytes"],
        "max_retries": 2, "total_seconds": first["resource_scope"]["max_seconds"],
        "attestation_path": str(egress_attestation),
        "attestation_sha256": p.digest({"schema_version": "pocketlab-lite.qli-egress-attestation/v1",
                                         "mode": "qtc-run-bound-observer"}),
        "destination_bindings": containment["bindings"],
        "attestation_mode": "qtc-run-bound-observer",
    }
    authority = {
        "signer_socket": str(signer_socket), "signer_service_uid": role_uids["signer"],
        "client_uid": first["executor_uid"], "promotion_public_key": public["promotion"],
        "recovery_public_key": public["recovery"], "evidence_public_key": public["evidence"],
        "policy_revision": policy_revision, "authority_epoch": authority_epoch,
        "delegation_revision": delegation_revision, "ledger_path": str(ledgers["signer"]),
        "key_custody_digest": _key_custody_digest(key_paths[:3], role_uids["signer"]),
        "ledger_custody_digest": p.digest({"path": str(ledgers["signer"]),
                                            "owner": role_uids["signer"], "mode": "0600"}),
        "runtime_observer_socket": str(observer_socket),
        "runtime_observer_service_uid": role_uids["runtime_observer"],
        "runtime_observer_public_key": public["runtime_observer"],
        "runtime_observer_key_custody_digest": _key_custody_digest(
            [qtc.STATE_ROOT / "keys" / "runtime-observer.key"], role_uids["runtime_observer"]),
    }
    c3 = {
        "socket": str(c3_socket), "service_uid": role_uids["c3"],
        "client_uid": first["executor_uid"], "public_key": public["c3"],
        "workspace": workspace, "ledger_path": str(ledgers["c3"]),
        "reviewer_public_key": public["producer_reviewer"],
        "administrator_public_key": materials["root_public"],
        "key_custody_digest": _key_custody_digest(
            [qtc.STATE_ROOT / "keys" / "c3.key"], role_uids["c3"]),
    }
    credentials = {
        "socket": str(credential_socket), "roles": list(INITIAL_CREDENTIAL_ROLES),
        "service_uid": role_uids["credential_custodian"], "client_uid": first["executor_uid"],
        "reviewer_public_key": public["credential_custodian"],
    }
    anchor = {
        "socket": str(c3_socket), "service_uid": role_uids["c3"],
        "public_key": public["c3"], "workspace": workspace,
        "checkpoint_digest": p.digest({"workspace": workspace, "sequence": 0, "state": "empty"}),
        "sequence": 1,
    }
    policy = {
        "schema_version": "pocketlab-lite.r01-live-policy/v1",
        "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
        "source_head": source["commit"], "source_tree": source["tree"],
        "executor_uid": first["executor_uid"], "workspace": workspace,
        "contracts_digest": p.digest(contracts), "catalog_sha256": contracts["catalog"],
        "tools_sha256": contracts["tools"], "checkout": str(checkout),
        "evidence_root": str(QUALIFICATION_EVIDENCE),
        "reviewer_public_key": public["producer_reviewer"],
        "cgroup_parent": first["cgroup_parent"], "cgroup_identity": containment["cgroup"]["identity"],
        "network_namespace": containment["namespace"], "anchor": anchor,
        "operations": ["Q4-005", "Q4-006", "anchor-current-read", "runtime-release-preparation"],
        "environment": "qualification", "production_access": False,
        "runtime": runtime, "policy_revision": policy_revision,
        "authority_epoch": authority_epoch, "delegation_revision": delegation_revision,
        "runtime_identity": p.digest({"source": source, "baseline": baseline, "workspace": workspace}),
        "target_identity": p.digest({"host": qtc._host_identity(), "environment": "development-only"}),
        "resource_scope": qli_resource_scope,
        "trusted_key_pins": public, "authority": authority, "egress": egress,
        "c3": c3, "credentials": credentials,
    }
    return policy


def _service_material(plan: dict, qli_policy: dict | None = None,
                      *, fresh: bool | None = None) -> tuple[dict, dict, dict]:
    """Resolve fixed service UIDs and create/reuse role-specific key custody."""
    fresh = _fresh_trust_state() if fresh is None else fresh
    if qli_policy is not None:
        authority = qli_policy["authority"]
        c3 = qli_policy["c3"]
        credentials = qli_policy["credentials"]
        role_uids = {
            "signer": authority["signer_service_uid"],
            "runtime_observer": authority["runtime_observer_service_uid"],
            "c3": c3["service_uid"],
            "credential_custodian": credentials["service_uid"],
        }
        for name in ("producer_reviewer", "containment_observer", "delegated_authority"):
            role_uids[name] = _ensure_account(qtc.SERVICE_ACCOUNTS[name])
    else:
        role_uids = {name: _ensure_account(qtc.SERVICE_ACCOUNTS[name])
                     for name in NEW_SERVICE_ROLES}
    keys = qtc.STATE_ROOT / "keys"
    keys.mkdir(mode=0o711, parents=True, exist_ok=True)
    qtc._directory(keys, owner=0, code="QTC_KEY_DIRECTORY_CUSTODY_INVALID")
    credential_keys_dir = keys / "credentials"
    credential_keys_dir.mkdir(mode=0o711, exist_ok=True)
    qtc._directory(credential_keys_dir, owner=0, code="QTC_CREDENTIAL_KEY_DIRECTORY_CUSTODY_INVALID")
    signer_keys = {
        purpose: _new_service_key(keys / (purpose + ".key"), role_uids["signer"],
                                  allow_create=fresh)
        for purpose in ("promotion", "recovery", "evidence")
    }
    materials = {
        "signer_keys": signer_keys,
        "runtime_observer_key": _new_service_key(keys / "runtime-observer.key",
                                                   role_uids["runtime_observer"], allow_create=fresh),
        "c3_key": _new_service_key(keys / "c3.key", role_uids["c3"], allow_create=fresh),
        "credential_custodian_key": _new_service_key(
            keys / "credential-custodian.key", role_uids["credential_custodian"], allow_create=fresh),
        "producer_reviewer_key": _new_service_key(
            keys / "producer-reviewer.key", role_uids["producer_reviewer"], allow_create=fresh),
        "containment_observer_key": _new_service_key(
            keys / "containment-observer.key", role_uids["containment_observer"], allow_create=fresh),
        "delegated_authority_key": _new_service_key(
            keys / "delegated-authority.key", role_uids["delegated_authority"], allow_create=fresh),
    }
    materials["credential_keys"] = {
        role: _new_service_key(credential_keys_dir / (role + ".key"),
                               role_uids["credential_custodian"], allow_create=fresh)
        for role in INITIAL_CREDENTIAL_ROLES
    }
    return role_uids, materials, {"fresh": fresh, "keys": keys}


def _signed(value: dict, key) -> dict:
    value = dict(value)
    value["signature"] = base64.urlsafe_b64encode(
        key.sign(p.canonical(qtc._signed_body(value)))).decode("ascii").rstrip("=")
    return value


def _sign_qtc_policy(body: dict, root_key, previous: dict | None = None) -> dict:
    """Finalize upgrade continuity before signing the protected QTC policy."""
    if previous:
        body = _preserve_qtc_policy_continuity(body, previous)
    return _signed(body, root_key)


def _initial_policy(qli: dict, qli_digest: str, plan: dict, root_key, role_keys: dict,
                    role_uids: dict, previous: dict | None = None) -> dict:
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
    containment_resource_scope = {
        "memory_bytes": 1024 * 1024 * 1024,
        "processes": 128,
        "cpu_max": "90000 100000",
    }
    import qualification_containment_enforcement as enforcement_module
    namespace_path = qtc.CONTAINMENT_NETNS_PATH
    namespace = enforcement_module.namespace_identity(namespace_path)
    if namespace != egress.get("network_namespace"):
        raise EnrollmentError("QTC_CONTAINMENT_NAMESPACE_MISMATCH")
    enforcement = enforcement_module.readback(
        allowed_hosts=egress["allowed_hosts"], namespace_path=namespace_path,
        expected_bindings=egress["destination_bindings"])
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
                  "containment_record": str(qtc.RUN_ROOT / "containment-observer" / "observation.json"),
                  "credential_state": str(qtc.STATE_ROOT / "credentials" / "state.json"),
                  "delegated_state": str(qtc.STATE_ROOT / "delegated"),
                  "approved_bundle_root": str(qtc.APPROVED_BUNDLE_ROOT)},
        "services": services,
        "allowed_actions": ["ensure_directories", "ensure_service_identities", "install_approved_bundle",
                            "publish_service_units", "enable_approved_services", "start_approved_services",
                            "establish_containment", "refresh_containment_observation"],
        "candidate_eligibility": {"approval_record": str(qtc.CANDIDATE_RECORD_PATH),
                                   "baseline_commit": qli["runtime"]["baseline_sha"], "require_clean": True,
                                   "environment": "development-only", "production_access": False,
                                   "qualification_execution": "not_started",
                                   "artifact_manifest": str(qtc.ARTIFACT_MANIFEST_PATH)},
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
                         "destination_bindings": egress["destination_bindings"],
                         "resource_scope_digest": p.digest(containment_resource_scope)},
        "resource_scope": {"qli_policy_digest": qli_digest,
                            "resource_scope_digest": p.digest(qli.get("resource_scope", {})),
                            **containment_resource_scope, "environment": "development-only"},
        "production_access": False, "qualification_execution": "not_started", "signature": "", "sanitized": True,
    }
    return _sign_qtc_policy(body, root_key, previous)


def _start_administrator_service(qli_policy: dict | None = None,
                                 qli_digest: str | None = None,
                                 *, restart_existing: bool = False) -> None:
    try:
        if qli_policy is None or qli_digest is None:
            qli_policy, qli_digest = load()
        policy, _, checked = qtc.load_provisioning_policy(
            qli_policy, qli_digest, Path(qli_policy["checkout"]),
            allow_administrator=True)
        if restart_existing:
            # Stop before inspecting the fixed endpoint.  A live administrator
            # socket can otherwise survive a systemd restart long enough for
            # the replacement process to observe QTC_ADMIN_ENDPOINT_EXISTS.
            # systemd waits for the old process to exit; the custody-checked
            # helper below then removes only the resulting provably stale
            # socket before starting the approved service again.
            subprocess.run(["systemctl", "stop", qtc.SERVICE_UNITS["administrator"]],
                           check=True, timeout=20, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                           env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
        qtc._prepare_service_endpoint_for_start("administrator", checked)
        subprocess.run(["systemctl", "start",
                        qtc.SERVICE_UNITS["administrator"]],
                       check=True, timeout=20, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,
                       env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnrollmentError("QTC_ADMINISTRATOR_SERVICE_START_FAILED") from exc
    try:
        qtc._wait_for_service_readiness(
            policy, checked, include_administrator=True,
            protocol_policy=qli_policy)
    except (OSError, ValueError, TypeError, KeyError, qtc.QTCError) as exc:
        raise EnrollmentError("QTC_SERVICE_READINESS_UNPROVED") from exc


def _mark_phase(state: dict, phase: str, status: str, *, effects: list[str] | None = None,
                reason: str | None = None) -> None:
    phases = state.setdefault("phases", {})
    phases[phase] = {"status": status, "effects": sorted(set(effects or [])),
                     "reason_codes": [reason] if reason else []}


def _protected_parent(path: Path) -> None:
    parent = path.parent
    if parent.is_symlink() or not parent.is_dir():
        raise EnrollmentError("QTC_PROTECTED_CONFIGURATION_REQUIRED")
    qtc._directory(parent, owner=0, code="QTC_PROTECTED_CONFIGURATION_CUSTODY_INVALID")


def _reverify_existing_enrollment(plan: dict, existing: dict) -> dict:
    """Re-read the protected installation before reusing an enrolled state."""
    if not (QLI_POLICY_PATH.exists() or QLI_POLICY_PATH.is_symlink()):
        raise EnrollmentError("QTC_QLI_POLICY_REQUIRED_FOR_REENROLLMENT")
    qli_policy, qli_digest = load()
    require_complete_qli_policy(qli_policy)
    source = plan["source_identity"]
    if (qli_policy["source_head"] != source["commit"]
            or qli_policy["source_tree"] != source["tree"]):
        raise EnrollmentError("QTC_QLI_SOURCE_BINDING_INVALID")
    policy, _, checked = qtc.load_provisioning_policy(
        qli_policy, qli_digest, Path(qli_policy["checkout"]),
        allow_administrator=True)
    if existing.get("policy_revision") != policy["policy_revision"]:
        raise EnrollmentError("QTC_ENROLLMENT_POLICY_REVISION_CHANGED")
    qtc.verify_trusted_bundle(policy, checked)
    readiness = qtc._service_readiness(policy, checked, include_administrator=True,
                                       protocol_policy=qli_policy)
    if not isinstance(readiness, dict) or readiness.get("status") != "READY":
        raise EnrollmentError("QTC_SERVICE_READINESS_UNPROVED")
    return {"status": "READY", "policy_revision": policy["policy_revision"],
            "units": readiness.get("units", {}),
            "endpoints": readiness.get("endpoints", []),
            "protocol": readiness.get("protocol", {}),
            "execution_authorization": False, "production_access": False,
            "qualification_execution": "not_started", "sanitized": True}


def enroll() -> dict:
    _protected_entrypoint()
    plan = _protected_plan()
    _require_publication_ready(plan)
    _protected_staging(plan)
    source = plan["source_identity"]
    state = None
    try:
        with _enrollment_transaction():
            # Discovery, fresh-state classification, and the first durable
            # IN_PROGRESS publication all occur after the exclusive lock.
            existing = _enrollment_state()
            upgrade_state = _upgrade_state_read()
            upgrade_transition = bool(
                upgrade_state is not None
                and upgrade_state.get("replacement", {}).get("plan_id") == plan["plan_id"]
                and upgrade_state.get("status") in {
                    "PUBLISHED", "SOURCE_MATERIALIZED", "ENROLLMENT_RECONCILIATION",
                    "RECONCILIATION_REQUIRED"})
            initial_fresh = _fresh_trust_state() if existing is None else False
            if existing is not None:
                if existing.get("plan_id") != plan["plan_id"]:
                    if not upgrade_transition or upgrade_state["status"] == "PUBLISHED":
                        raise EnrollmentError("QTC_ENROLLMENT_PLAN_CHANGED")
                if existing.get("status") == "ENROLLED" and not upgrade_transition:
                    state = existing
                    readiness = _reverify_existing_enrollment(plan, existing)
                    return with_guidance({"status": "ENROLLED", "plan_id": plan["plan_id"],
                                          "policy_revision": existing.get("policy_revision"),
                                          "effects": ["enrollment_reused", "readiness_reverified"],
                                          "infrastructure_readiness": readiness["status"],
                                          "production_access": False, "qualification_execution": "not_started",
                                          "reason_codes": ["QTC_ENROLLMENT_ALREADY_COMPLETE"], "sanitized": True})
                if existing.get("status") not in {"ENROLLMENT_IN_PROGRESS", "ENROLLMENT_RECONCILIATION_REQUIRED"}:
                    if not (upgrade_transition and existing.get("status") == "ENROLLED"):
                        raise EnrollmentError("QTC_ACTIVE_TRANSACTION")
            staged = qtc.source_identity(PROTECTED_STAGED_SOURCE)
            if {key: staged.get(key) for key in ("repository", "commit", "tree")} != {
                    key: source.get(key) for key in ("repository", "commit", "tree")}:
                raise EnrollmentError("QTC_TRUSTED_STAGING_SOURCE_MISMATCH")
            qtc.STATE_ROOT.mkdir(mode=0o751, parents=True, exist_ok=True)
            qtc._directory(qtc.STATE_ROOT, owner=0, code="QTC_STATE_CUSTODY_INVALID")
            if upgrade_transition and existing is not None and existing.get("plan_id") != plan["plan_id"]:
                transaction_previous = UPGRADE_TRANSACTION_ROOT / upgrade_state["transaction_id"] / "previous"
                preserved_enrollment = transaction_previous / "enrollment-state.json"
                _copy_preserved_file(ENROLLMENT_STATE, preserved_enrollment, mode=0o644,
                                     expected_digest=_file_digest(ENROLLMENT_STATE))
                state = p.decode(p.canonical(existing))
                state.update(plan_id=plan["plan_id"],
                             upgrade_transaction_id=upgrade_state["transaction_id"],
                             previous_plan_id=existing.get("plan_id"),
                             effects=sorted(set([*(existing.get("effects") or []),
                                                  "trusted_software_upgrade_started"])))
                upgrade_state = _upgrade_state_advance(
                    upgrade_state, "ENROLLMENT_RECONCILIATION", "ENROLLMENT_RECONCILIATION",
                    effect="enrollment_reconciliation_started")
            else:
                state = existing or {
                "schema_version": VERSION, "status": "ENROLLMENT_IN_PROGRESS", "plan_id": plan["plan_id"],
                "policy_revision": "pending-" + plan["plan_id"][:16], "effects": [], "phases": {},
                "production_access": False, "qualification_execution": "not_started", "sanitized": True,
                }
            state.update(status="ENROLLMENT_IN_PROGRESS", reason_codes=[])
            for phase in ("01_trust", "02_qli_policy", "03_containment", "04_identities",
                          "05_custody", "06_delegation", "07_readiness"):
                state.setdefault("phases", {}).setdefault(phase, {"status": "PENDING", "effects": [], "reason_codes": []})
            _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o644)
            fresh = initial_fresh
            root_key, root_public, root_status = _ensure_root_key(fresh=fresh)
            state["effects"] = sorted(set([*(state.get("effects") or []),
                                            "administrator_root_" + root_status.lower()]))
            _mark_phase(state, "01_trust", root_status, effects=["protected_root_pin"])
            _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o644)

            qli_policy = None
            prior_qli_for_containment = None
            upgrade_prior_qtc = None
            if upgrade_transition:
                prior_policy_path = (UPGRADE_TRANSACTION_ROOT / upgrade_state["transaction_id"]
                                     / "previous" / "qtc-provisioning.json")
                if prior_policy_path.exists():
                    upgrade_prior_qtc = _read_fixed_json(
                        prior_policy_path, mode=0o644,
                        code="QTC_UPGRADE_PREVIOUS_QTC_POLICY_INVALID")
            if QLI_POLICY_PATH.exists() or QLI_POLICY_PATH.is_symlink():
                qli_policy, qli_digest = load()
                require_complete_qli_policy(qli_policy)
                old_qli_policy = qli_policy
                old_qli_digest = qli_digest
                if (qli_policy["source_head"] != source["commit"]
                        or qli_policy["source_tree"] != source["tree"]):
                    if not upgrade_transition:
                        raise EnrollmentError("QTC_QLI_SOURCE_BINDING_INVALID")
                    checkout, workspace = _upgrade_checkout(
                        plan, source, old_qli_policy, upgrade_state)
                    prior_qli_for_containment = p.decode(p.canonical(old_qli_policy))
                    qli_policy = _upgrade_qli_policy(
                        plan, source, checkout, workspace, old_qli_policy)
                    from dev_storage_r01_live_policy import parse
                    parse(p.canonical(qli_policy))
                    require_complete_qli_policy(qli_policy)
                    qli_digest = p.digest(qli_policy)
                    _protected_parent(QLI_POLICY_PATH)
                    _write_json(QLI_POLICY_PATH, qli_policy, owner=0, mode=0o644)
                    state["effects"] = sorted(set([*(state.get("effects") or []),
                                                    "qli_source_binding_reconciled"]))
                    _mark_phase(state, "02_qli_policy", "TRANSITIONED",
                                effects=["qli_source_binding_reconciled"])
            role_uids, materials, _ = _service_material(plan, qli_policy, fresh=fresh)
            materials["root_public"] = root_public
            role_keys = {name: materials[name + "_key"] for name in (
                "producer_reviewer", "containment_observer", "delegated_authority")}
            state["effects"] = sorted(set([*(state.get("effects") or []), "service_identities_reconciled"]))
            _mark_phase(state, "04_identities", "CREATED" if fresh else "REUSED",
                        effects=["service_identities_reconciled"])

            first = plan["first_enrollment"]
            import qualification_containment_enforcement as enforcement_module
            if qli_policy is None:
                checkout, workspace = _materialize_checkout(plan, source)
                _ensure_owned_directory(QUALIFICATION_RUNTIME / "root", first["executor_uid"])
                containment = enforcement_module.establish(
                    allowed_hosts=first["allowed_hosts"], dns_servers=first["dns_servers"],
                    executor_uid=first["executor_uid"], resource_scope=first["resource_scope"])
                containment = {"namespace": containment["namespace"], "cgroup": containment["cgroup"],
                               "bindings": containment["bindings"]}
                _mark_phase(state, "03_containment", "CREATED", effects=["native_namespace", "delegated_cgroup", "nftables_policy"])
                ledgers = _initialize_ledgers(plan, role_uids, materials, workspace,
                                              p.digest({"plan_id": plan["plan_id"], "purpose": "initial-custody"}))
                qli_policy = _initial_qli_policy(plan, source, checkout, workspace,
                                                 role_uids, materials, containment, ledgers)
                from dev_storage_r01_live_policy import parse
                parse(p.canonical(qli_policy))
                require_complete_qli_policy(qli_policy)
                qli_digest = p.digest(qli_policy)
                _protected_parent(QLI_POLICY_PATH)
                # QL-I policy contains public integrity pins, not private
                # material. Root owns it; authorized non-root observers need
                # read access while the executor still cannot rewrite it.
                _write_json(QLI_POLICY_PATH, qli_policy, owner=0, mode=0o644)
                state["effects"] = sorted(set([*(state.get("effects") or []),
                                                "complete_qli_policy_created", *ledgers["effects"]]))
                _mark_phase(state, "02_qli_policy", "CREATED", effects=["complete_qli_policy_created"])
                _mark_phase(state, "05_custody", "CREATED", effects=ledgers["effects"])
            else:
                checkout = Path(qli_policy["checkout"])
                workspace = qli_policy["workspace"]
                destination = qli_policy["egress"].get("destination_bindings")
                if not isinstance(destination, dict):
                    raise EnrollmentError("QTC_FIRST_ENROLLMENT_DESTINATION_BINDINGS_REQUIRED")
                containment_raw = enforcement_module.establish(
                    allowed_hosts=qli_policy["egress"]["allowed_hosts"],
                    dns_servers=destination["dns_servers"],
                    executor_uid=qli_policy["executor_uid"],
                    resource_scope=first["resource_scope"], expected_bindings=destination)
                if containment_raw["namespace"] != qli_policy["network_namespace"]:
                    raise EnrollmentError("QTC_EXISTING_CONTAINMENT_BINDING_INVALID")
                if containment_raw["cgroup"]["identity"] != qli_policy["cgroup_identity"]:
                    if not _containment_binding_transition_is_bound(
                            upgrade_state, qli_policy, containment_raw,
                            first["resource_scope"], prior_qli_for_containment):
                        raise EnrollmentError("QTC_EXISTING_CONTAINMENT_BINDING_INVALID")
                    qli_policy = p.decode(p.canonical(qli_policy))
                    qli_policy["cgroup_identity"] = containment_raw["cgroup"]["identity"]
                    egress = dict(qli_policy["egress"])
                    egress["cgroup_identity"] = containment_raw["cgroup"]["identity"]
                    qli_policy["egress"] = egress
                    from dev_storage_r01_live_policy import parse
                    parse(p.canonical(qli_policy))
                    require_complete_qli_policy(qli_policy)
                    qli_digest = p.digest(qli_policy)
                    _protected_parent(QLI_POLICY_PATH)
                    _write_json(QLI_POLICY_PATH, qli_policy, owner=0, mode=0o644)
                    state["effects"] = sorted(set([*(state.get("effects") or []),
                                                    "containment_binding_reconciled"]))
                    _mark_phase(state, "02_qli_policy", "TRANSITIONED",
                                effects=["containment_binding_reconciled"])
                containment = {"namespace": containment_raw["namespace"],
                               "cgroup": containment_raw["cgroup"], "bindings": destination}
                ledgers = _initialize_ledgers(plan, role_uids, materials, workspace, qli_digest)
                _mark_phase(state, "02_qli_policy", "REUSED", effects=["complete_qli_policy_reused"])
                _mark_phase(state, "03_containment", "REUSED", effects=["native_boundary_reused"])
                _mark_phase(state, "05_custody", "REUSED", effects=ledgers["effects"])
            _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o644)

            policy = _initial_policy(
                qli_policy, qli_digest, plan, root_key, role_keys, role_uids,
                previous=upgrade_prior_qtc if upgrade_transition else None)
            qtc._validate_policy(policy, qli_policy, qli_digest)
            _protected_parent(qtc.POLICY_PATH)
            _write_json(qtc.POLICY_PATH, policy, owner=0, mode=0o644)
            state.update(policy_revision=policy["policy_revision"])
            _mark_phase(state, "06_delegation", "CREATED", effects=["standing_policy_signed", "delegated_scope_bound"])

            bundle_version = "qtc-" + source["commit"][:16]
            approved = qtc.APPROVED_BUNDLE_ROOT / bundle_version
            approved.mkdir(mode=0o751, parents=True, exist_ok=True)
            qtc._directory(approved, owner=0, code="QTC_APPROVED_BUNDLE_CUSTODY_INVALID")
            for relative, digest in plan["bundle"]["file_digests"].items():
                origin = PROTECTED_STAGED_SOURCE / relative
                destination = approved / relative
                metadata = plan["bundle"]["file_metadata"][relative]
                if destination.exists() or destination.is_symlink():
                    if (destination.is_symlink()
                            or _file_digest(destination) != digest
                            or stat.S_IMODE(destination.stat().st_mode)
                            != int(metadata["installed_mode"], 8)
                            or destination.stat().st_uid != metadata["installed_owner"]):
                        raise EnrollmentError("QTC_APPROVED_BUNDLE_CHANGED")
                    continue
                destination.parent.mkdir(mode=0o751, parents=True, exist_ok=True)
                shutil.copyfile(origin, destination)
                os.chmod(destination, int(metadata["installed_mode"], 8))
                os.chown(destination, int(metadata["installed_owner"]),
                         __import__("pwd").getpwnam(metadata["installed_group"]).pw_gid)
                if _file_digest(destination) != digest:
                    raise EnrollmentError("QTC_APPROVED_BUNDLE_DIGEST_MISMATCH")
            record = {"schema_version": qtc.BUNDLE_VERSION, "bundle_version": bundle_version,
                      "source_identity": {"repository": qtc.REPOSITORY,
                                          "commit": source["commit"], "tree": source["tree"]},
                      "file_digests": plan["bundle"]["file_digests"],
                      "file_metadata": plan["bundle"]["file_metadata"],
                      "dependencies": plan["bundle"]["dependencies"],
                      "dependency_provenance": plan["bundle"]["dependency_provenance"],
                      "native_prerequisites": plan["bundle"]["native_prerequisites"],
                      "source_materialization": plan["bundle"]["source_materialization"],
                      "interpreter": plan["bundle"]["interpreter"], "architecture": plan["bundle"]["architecture"],
                      "entrypoints": plan["bundle"]["entrypoints"], "policy_revision": policy["policy_revision"],
                      "authority_epoch": policy["authority_epoch"], "approved_at": _utc(),
                      "expires_at": policy["expires_at"], "revoked": False,
                      "approver_key_id": policy["administrator"]["key_id"], "approver_public_key": root_public,
                      "independent_approval": True, "production_access": False, "signature": ""}
            record = _signed(record, root_key)
            _write_json(qtc.APPROVAL_RECORD_PATH, record, owner=0, mode=0o644)
            state["effects"] = sorted(set([*(state.get("effects") or []), "trusted_bundle_approved"]))
            result = qtc.reconcile(
                qli_policy, qli_digest, apply=True,
                restart_services=upgrade_transition)
            _start_administrator_service(
                qli_policy, qli_digest, restart_existing=upgrade_transition)
            if fresh:
                # A fresh QTC install has now started the fixed C3 service,
                # but its first externally anchored trust checkpoint is still
                # a separate supported P4 bootstrap operation.  Do not label
                # the host ENROLLED while QL-I still pins the pseudo-empty
                # checkpoint; the fixed bind-fresh-anchor command will resume
                # this exact protected state after P3/P4 bootstrap.
                from qualification_anchor import read_transition_view
                transition_view = read_transition_view(
                    qli_policy, Path(qli_policy["checkout"]))
                if (transition_view.get("current") is None
                        or transition_view.get("pending") is not None):
                    reason = "QTC_FRESH_ANCHOR_BOOTSTRAP_REQUIRED"
                    state.update(status="ENROLLMENT_RECONCILIATION_REQUIRED",
                                 effects=sorted(set([*state["effects"], *(result.get("effects") or [])])),
                                 trusted_bundle=result.get("trusted_bundle", {}),
                                 reason_codes=[reason])
                    _mark_phase(state, "07_readiness", "BLOCKED", reason=reason)
                    _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o644)
                    return with_guidance({
                        "status": "ENROLLMENT_RECONCILIATION_REQUIRED",
                        "plan_id": plan["plan_id"],
                        "policy_revision": state.get("policy_revision"),
                        "effects": state.get("effects", []),
                        "phases": state.get("phases", {}),
                        "reason_codes": [reason],
                        "next_operation": "P3 init-evidence, P4 bootstrap, then bind-fresh-anchor",
                        "production_access": False,
                        "qualification_execution": "not_started", "sanitized": True,
                    })
            state.update(status="ENROLLED", effects=sorted(set([*state["effects"], *(result.get("effects") or [])])),
                         trusted_bundle=result.get("trusted_bundle", {}), reason_codes=[])
            _mark_phase(state, "07_readiness", "READY", effects=["services_reconciled", "qualification_not_started"])
            _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o644)
            if upgrade_transition:
                _upgrade_state_advance(upgrade_state, "COMPLETED", "COMPLETED",
                                       effect="trusted_software_upgrade_completed")
    except Exception as exc:
        if isinstance(state, dict):
            state.update(status="ENROLLMENT_RECONCILIATION_REQUIRED",
                         reason_codes=[str(exc) or "QTC_ENROLLMENT_RECONCILIATION_REQUIRED"])
            _mark_phase(state, "07_readiness", "BLOCKED", reason=str(exc) or "QTC_ENROLLMENT_RECONCILIATION_REQUIRED")
            try:
                _write_json(ENROLLMENT_STATE, state, owner=0, mode=0o644)
            except (OSError, ValueError, TypeError):
                pass
        if 'upgrade_state' in locals() and isinstance(upgrade_state, dict):
            try:
                code = str(exc) or "QTC_UPGRADE_RECONCILIATION_REQUIRED"
                if _is_repairable_operational_failure(code):
                    _record_upgrade_failure(upgrade_state, code, phase="07_readiness")
                else:
                    # Preserve the immutable recovery object even when the
                    # latest failure is not eligible for the bounded
                    # operational-recovery path.  This remains a stop and
                    # preserve disposition, never an implicit retry grant.
                    upgrade_state = dict(upgrade_state)
                    upgrade_state["reason_codes"] = [code]
                    upgrade_state["resumable"] = False
                    _upgrade_state_advance(upgrade_state, "RECONCILIATION_REQUIRED",
                                           "RECONCILIATION_REQUIRED")
            except (OSError, ValueError, TypeError, EnrollmentError):
                pass
        raise
    return with_guidance({"status": "ENROLLED", "plan_id": plan["plan_id"],
                          "policy_revision": state.get("policy_revision"), "effects": state.get("effects", []),
                          "phases": state.get("phases", {}), "production_access": False,
                          "qualification_execution": "not_started", "reason_codes": ["QUALIFICATION_NOT_STARTED"],
                          "sanitized": True})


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
    phases = value.get("phases") or {}
    phase_rows = [
        (f"Phase {name}", details.get("status", "PENDING"))
        for name, details in sorted(phases.items())
        if isinstance(details, dict)
    ]
    source = value.get("source") or value.get("source_identity") or {}
    source_text = (f"{source.get('commit', '-')} / tree {source.get('tree', '-')}"
                   if isinstance(source, dict) else source)
    owner_authorization = value.get("owner_authorization") or "OWNER_AUTHORIZATION_REQUIRED"
    if isinstance(owner_authorization, dict):
        owner_authorization = owner_authorization.get("status", "OWNER_AUTHORIZATION_REQUIRED")
    render_snapshot(value, title="Owner-Authorized Trust Enrollment",
                    subtitle="Qualification Trust Capsule - Stage Zero", rows=(
        ("Status", value.get("status", "ENROLLMENT_BLOCKED")),
        ("Source identity", source_text),
        ("Scope", "development-only / Owner enrollment"),
        ("Review package", value.get("package_path") or value.get("plan_path") or "not prepared"),
        ("Review digest", value.get("plan_digest") or value.get("bundle_digest") or "not prepared"),
        ("Owner authorization", owner_authorization),
        ("Protected staging", value.get("protected_staging", "PENDING")),
        ("Infrastructure readiness", value.get("infrastructure_readiness", "not established")),
        ("Qualification", value.get("qualification_execution", "not started")),
        ("Policy revision", value.get("policy_revision", "not established")),
        *phase_rows,
        ("Effects", ", ".join(value.get("effects") or []) or "none"),
        ("Reason codes", ", ".join(value.get("reason_codes") or []) or "none"),
    ))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "prepare-review-package",
                                             "prepare-upgrade-review-package",
                                             "authorize-review", "authorize-upgrade",
                                             "refresh-upgrade-bootstrap",
                                             "publish-approved-package", "upgrade-approved-package",
                                             "rollback-upgrade",
                                             "materialize-staged-source",
                                             "enroll", "bind-fresh-anchor", "status"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--output")
    parser.add_argument("--package")
    parser.add_argument("--expected-package-digest")
    parser.add_argument("--owner-public-key")
    parser.add_argument("--private-key")
    parser.add_argument("--transaction-id")
    args = parser.parse_args(argv)
    try:
        if args.transaction_id and args.command != "rollback-upgrade":
            raise EnrollmentError("QTC_TRANSACTION_ARGUMENT_INVALID")
        root = Path(__file__).resolve().parents[3]
        if args.command == "publish-approved-package":
            if (not args.expected_package_digest
                    or args.output or args.package or args.owner_public_key or args.private_key):
                raise EnrollmentError("QTC_PUBLICATION_ARGUMENTS_INVALID")
            result = publish_approved_package(args.expected_package_digest)
        elif args.command == "upgrade-approved-package":
            if (not args.expected_package_digest
                    or args.output or args.package or args.owner_public_key or args.private_key):
                raise EnrollmentError("QTC_UPGRADE_ARGUMENTS_INVALID")
            result = upgrade_approved_package(args.expected_package_digest)
        elif args.command == "refresh-upgrade-bootstrap":
            if (not args.expected_package_digest or args.output or args.package
                    or args.owner_public_key or args.private_key):
                raise EnrollmentError("QTC_UPGRADE_BOOTSTRAP_ARGUMENTS_INVALID")
            result = refresh_upgrade_bootstrap(args.expected_package_digest)
        elif args.command == "rollback-upgrade":
            if (not args.transaction_id or args.expected_package_digest or args.output or args.package
                    or args.owner_public_key or args.private_key):
                raise EnrollmentError("QTC_UPGRADE_ROLLBACK_ARGUMENTS_INVALID")
            result = rollback_upgrade(args.transaction_id)
        elif args.command == "prepare":
            result = prepare(root)
        elif args.command == "prepare-review-package":
            if not args.output:
                raise EnrollmentError("QTC_REVIEW_PACKAGE_OUTPUT_REQUIRED")
            result = prepare_review_package(root, Path(args.output))
        elif args.command == "prepare-upgrade-review-package":
            if not args.output:
                raise EnrollmentError("QTC_UPGRADE_REVIEW_PACKAGE_OUTPUT_REQUIRED")
            result = prepare_upgrade_review_package(root, Path(args.output))
        elif args.command == "authorize-review":
            if not all((args.package, args.expected_package_digest, args.owner_public_key,
                        args.private_key, args.output)):
                raise EnrollmentError("QTC_OWNER_APPROVAL_ARGUMENTS_REQUIRED")
            result = authorize_review(Path(args.package), args.expected_package_digest,
                                      Path(args.owner_public_key), Path(args.private_key),
                                      Path(args.output))
        elif args.command == "authorize-upgrade":
            if (not args.expected_package_digest or not args.owner_public_key
                    or not args.private_key or args.output or args.package):
                raise EnrollmentError("QTC_UPGRADE_AUTHORIZATION_ARGUMENTS_REQUIRED")
            result = authorize_upgrade(args.expected_package_digest,
                                       Path(args.owner_public_key), Path(args.private_key))
        elif args.command == "materialize-staged-source":
            if (args.output or args.package or args.expected_package_digest
                    or args.owner_public_key or args.private_key):
                raise EnrollmentError("QTC_MATERIALIZATION_ARGUMENTS_INVALID")
            result = materialize_staged_source()
        elif args.command == "bind-fresh-anchor":
            if (args.output or args.package or args.expected_package_digest
                    or args.owner_public_key or args.private_key or args.transaction_id):
                raise EnrollmentError("QTC_FRESH_ANCHOR_ARGUMENTS_INVALID")
            result = bind_fresh_anchor()
        elif args.command == "status":
            if (args.output or args.package or args.expected_package_digest
                    or args.owner_public_key or args.private_key):
                raise EnrollmentError("QTC_STATUS_ARGUMENTS_INVALID")
            result = status()
        else:
            if (args.output or args.package or args.expected_package_digest
                    or args.owner_public_key or args.private_key):
                raise EnrollmentError("QTC_ENROLLMENT_ARGUMENTS_INVALID")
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
    return 0 if result.get("status") in {
        "ENROLLED", "INFRASTRUCTURE_READY", "REVIEW_PACKAGE_PREPARED",
        "OWNER_APPROVAL_PREPARED",
        "PUBLISH_APPROVED_PACKAGE_PUBLISHED", "PUBLISH_APPROVED_PACKAGE_REUSED",
        "UPGRADE_PUBLICATION_PUBLISHED", "UPGRADE_PUBLICATION_REUSED",
        "UPGRADE_ROLLED_BACK", "UPGRADE_ROLLBACK_REUSED",
        "UPGRADE_BOOTSTRAP_REFRESHED", "UPGRADE_BOOTSTRAP_REFRESHED_REUSED",
        "SOURCE_MATERIALIZED", "SOURCE_MATERIALIZATION_REUSED",
        "OWNER_UPGRADE_AUTHORIZATION_PREPARED", "OWNER_UPGRADE_AUTHORIZATION_REUSED",
        "FRESH_ANCHOR_BOUND", "FRESH_ANCHOR_REUSED",
    } else 2


if __name__ == "__main__":
    raise SystemExit(main())
