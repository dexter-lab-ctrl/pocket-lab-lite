"""Backend-owned synthetic-principal qualification and maintenance harness.

The harness is deliberately separate from human Identity, the normal service
API-token path, the browser, and the developer MCP. It is a short-lived,
loopback-only admission layer for explicitly enabled qualification runtimes.
The module owns profile resolution and cryptographic verification; callers
never supply roles, capabilities, or Owner authority.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ..db.connection import begin_immediate, connection
from ..db.migrations import apply_migrations

HARNESS_SESSION_HEADER = "x-pocket-lab-harness-session"
HARNESS_BROWSER_BRIDGE_HEADER = "x-pocket-lab-qualification-bridge"
HARNESS_TARGET_SCOPE = "local_server_host_only"
HARNESS_RUNTIME_ENVIRONMENT = "qualification"
HARNESS_AUTH_METHOD = "harness_session"
HARNESS_PROVISIONING_HEADER = "x-pocket-lab-harness-provisioning"
HARNESS_PROVISIONING_TOKEN_HEADER = "x-pocket-lab-harness-provisioning-token"
HARNESS_BOOTSTRAP_APPROVAL_ENV = "POCKETLAB_HARNESS_BOOTSTRAP_APPROVED"
HARNESS_BOOTSTRAP_PRINCIPAL_ENV = "POCKETLAB_HARNESS_BOOTSTRAP_PRINCIPAL_ID"
HARNESS_BOOTSTRAP_FINGERPRINT_ENV = "POCKETLAB_HARNESS_BOOTSTRAP_PUBLIC_KEY_FINGERPRINT"
HARNESS_BOOTSTRAP_PROFILE_ENV = "POCKETLAB_HARNESS_BOOTSTRAP_PROFILE"
HARNESS_BOOTSTRAP_PROFILE = "security-assurance-runner"
HARNESS_BOOTSTRAP_PURPOSE = "security.assurance"
HARNESS_UI_PERFORMANCE_PROFILE = "qualification-owner"
HARNESS_UI_PERFORMANCE_PURPOSE = "ui-performance-60fps"
HARNESS_FLEET_ROLE_PROFILE = "fleet-role-qualifier"
HARNESS_FLEET_ROLE_PURPOSE = "fleet.role_change"
HARNESS_RECOVERY_PROFILE = "recovery-qualifier"
HARNESS_RECOVERY_PURPOSE = "recovery.main_promotion"
HARNESS_RUNTIME_RELEASE_PROFILE = "runtime-qualifier"
HARNESS_RUNTIME_RELEASE_PURPOSE = "lifecycle.release.prepare.qualification"
HARNESS_BOOTSTRAP_PROFILES = frozenset({
    HARNESS_BOOTSTRAP_PROFILE,
    HARNESS_UI_PERFORMANCE_PROFILE,
    HARNESS_FLEET_ROLE_PROFILE,
    HARNESS_RECOVERY_PROFILE,
    HARNESS_RUNTIME_RELEASE_PROFILE,
})
HARNESS_BOOTSTRAP_PURPOSES = MappingProxyType({
    HARNESS_BOOTSTRAP_PROFILE: HARNESS_BOOTSTRAP_PURPOSE,
    HARNESS_UI_PERFORMANCE_PROFILE: HARNESS_UI_PERFORMANCE_PURPOSE,
    HARNESS_FLEET_ROLE_PROFILE: HARNESS_FLEET_ROLE_PURPOSE,
    HARNESS_RECOVERY_PROFILE: HARNESS_RECOVERY_PURPOSE,
    HARNESS_RUNTIME_RELEASE_PROFILE: HARNESS_RUNTIME_RELEASE_PURPOSE,
})
HARNESS_BOOTSTRAP_TTL_SECONDS = 5 * 60
HARNESS_PRINCIPAL_TTL_SECONDS = 12 * 60 * 60
HARNESS_PRINCIPAL_TTL_MIN_SECONDS = 60 * 60
HARNESS_PRINCIPAL_TTL_MAX_SECONDS = 24 * 60 * 60
HARNESS_BOOTSTRAP_STATE_RETENTION_SECONDS = 10 * 60
HARNESS_BOOTSTRAP_MAX_PROOF_ATTEMPTS = 5
HARNESS_RECOVERY_RECEIPT_TTL_SECONDS = 5 * 60

_PRINCIPAL_ID_RE = re.compile(r"^[a-z][a-z0-9._-]{2,79}$")
_PURPOSE_RE = re.compile(r"^[a-z][a-z0-9._:-]{0,79}$")
_TARGET_SCOPE_RE = re.compile(r"^[a-z][a-z0-9._-]{2,63}$")
_TARGET_DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_B64U_RE = re.compile(r"^[A-Za-z0-9_-]+={0,2}$")
_PRODUCTION_ENVIRONMENTS = frozenset({"production", "release", "prod"})
_DESTRUCTIVE_ACTIONS = frozenset({
    "device.remove",
    "restore.apply",
    "backup.location.manage",
    "rules.activate",
    "rules.rollback",
})


class HarnessError(RuntimeError):
    """Sanitized harness failure that is safe to expose as an API reason."""

    def __init__(self, reason_code: str, message: str, *, status_code: int = 403):
        super().__init__(message)
        self.reason_code = str(reason_code or "harness_rejected")[:80]
        self.message = str(message or "The harness request was rejected.")[:240]
        self.status_code = int(status_code)


class HarnessConfigurationError(HarnessError):
    """Fatal startup configuration error."""


@dataclass
class _BootstrapGrant:
    """Process-local, key-bound operator approval.

    This object is intentionally not durable.  A FastAPI restart invalidates
    unconsumed grants, while the normal synthetic principal/session records
    retain their existing hash-only lifecycle after a successful completion.
    """

    grant_id: str
    principal_id: str
    public_key: str
    public_key_fingerprint: str
    profile: str
    purpose: str
    target_scope: str
    runtime_id: str
    revision_sha: str
    target_device_id: str
    issued_at: str
    expires_at: str
    max_uses: int = 1
    consumed_at: str | None = None


@dataclass
class _BootstrapChallenge:
    challenge_id: str
    grant_id: str
    signing_payload: str
    issued_at: str
    expires_at: str
    consumed_at: str | None = None
    failed_attempts: int = 0


@dataclass
class _BrowserBridge:
    token_hash: str
    session_id: str
    principal_id: str
    profile: str
    purpose: str
    target_scope: str
    runtime_id: str
    issued_at: str
    expires_at: str


_BOOTSTRAP_LOCK = threading.RLock()
_BOOTSTRAP_GRANTS: dict[str, _BootstrapGrant] = {}
_BOOTSTRAP_CHALLENGES: dict[str, _BootstrapChallenge] = {}
_BROWSER_BRIDGES: dict[str, _BrowserBridge] = {}


_PROFILE_DATA: dict[str, dict[str, Any]] = {
    "debug-observer": {
        "principal_class": "debug",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": (
            "status.read", "fleet.read", "recovery.read", "security.read",
            "identity.read_sanitized", "rules.read", "diagnostics.read",
            "projection.read", "evidence.read_sanitized",
        ),
        "destructive_capabilities": (),
    },
    "test-runner": {
        "principal_class": "test",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": ("diagnostics.read", "test.safe", "projection.refresh", "health.probe"),
        "destructive_capabilities": (),
    },
    "security-qualifier": {
        "principal_class": "qualification",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": (
            "security.read", "security.scan.quick", "security.scan.full",
            "security.scan.app", "security.evidence.read",
        ),
        "destructive_capabilities": (),
    },
    "security-assurance-runner": {
        "principal_class": "qualification",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": (
            "security.assurance.run", "security.assurance.read",
            "security.assurance.cancel", "security.assurance.passive",
            "security.assurance.sast", "security.assurance.sca",
            "security.assurance.api", "security.assurance.runtime",
            "security.assurance.threat_scenario", "security.assurance.report",
            "security.assurance.baseline", "security.assurance.cleanup",
            "security.assurance.policy_sync", "security.assurance.fault_control",
        ),
        "destructive_capabilities": (),
    },
    "recovery-qualifier": {
        "principal_class": "qualification",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": (
            "recovery.read", "backup.create", "backup.verify", "restore.preview",
            "recovery.authorize",
        ),
        "destructive_capabilities": (),
    },
    "fleet-role-qualifier": {
        "principal_class": "qualification",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": (
            "device.capabilities.read", "device.roles.change", "qualification.device.enroll",
        ),
        "destructive_capabilities": (),
    },
    "release-qualifier": {
        "principal_class": "qualification",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": (
            "release.read", "health.probe", "diagnostics.read", "evidence.read_sanitized",
        ),
        "destructive_capabilities": (),
    },
    "runtime-qualifier": {
        "principal_class": "qualification",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": ("lifecycle.release.prepare", "qualification.runtime.self_revoke"),
        "destructive_capabilities": (),
    },
    "maintenance-runner": {
        "principal_class": "maintenance",
        "environment_scope": "maintenance",
        "availability": "deferred",
        "capabilities": (
            "status.read", "diagnostics.read", "agent.restart", "projection.refresh",
            "backup.verify", "health.probe",
        ),
        "destructive_capabilities": (),
    },
    "qualification-owner": {
        "principal_class": "qualification",
        "environment_scope": HARNESS_RUNTIME_ENVIRONMENT,
        "availability": "qualification-only",
        "capabilities": (
            "qualification.read", "status.read", "fleet.read", "recovery.read",
            "security.read", "diagnostics.read", "evidence.read_sanitized",
            "health.probe", "backup.create", "backup.verify", "backup.location.manage",
            "restore.preview", "restore.apply", "device.remove", "catalog.install",
            "app.credentials.manage",
            "identity.passkey.revoke", "rules.read", "rules.simulate", "rules.draft",
            "rules.activate", "rules.rollback", "qualification.cleanup",
            "system_health.recovery",
        ),
        "destructive_capabilities": ("device.remove", "restore.apply", "backup.location.manage", "rules.activate", "rules.rollback"),
    },
}
PROFILE_DATA: Mapping[str, Mapping[str, Any]] = MappingProxyType({
    name: MappingProxyType({
        **profile,
        "capabilities": tuple(profile["capabilities"]),
        "destructive_capabilities": tuple(profile["destructive_capabilities"]),
    })
    for name, profile in _PROFILE_DATA.items()
})

_ACTION_CAPABILITY: Mapping[str, str] = MappingProxyType({
    "lifecycle.release.prepare": "lifecycle.release.prepare",
    "qualification.runtime.self_revoke": "qualification.runtime.self_revoke",
    "catalog.install": "catalog.install",
    "device.remove": "device.remove",
    "identity.passkey.revoke": "identity.passkey.revoke",
    "security.read": "security.read",
    "security.scan.quick": "security.scan.quick",
    "security.scan.full": "security.scan.full",
    "security.scan.app": "security.scan.app",
    "security.evidence.read": "security.evidence.read",
    "security.assurance.run": "security.assurance.run",
    "security.assurance.read": "security.assurance.read",
    "security.assurance.report": "security.assurance.report",
    "security.assurance.cancel": "security.assurance.cancel",
    "security.assurance.baseline": "security.assurance.baseline",
    "security.assurance.threat_scenario": "security.assurance.threat_scenario",
    "security.assurance.cleanup": "security.assurance.cleanup",
    "security.assurance.policy_sync": "security.assurance.policy_sync",
    "security.assurance.fault_control": "security.assurance.fault_control",
    "qualification.cleanup": "qualification.cleanup",
    "qualification.browser_bridge": "qualification.read",
    "backup.create": "backup.create",
    "backup.verify": "backup.verify",
    "backup.location.manage": "backup.location.manage",
    "app.credentials.manage": "app.credentials.manage",
    "restore.preview": "restore.preview",
    "restore.apply": "restore.apply",
    "system_health.recovery": "system_health.recovery",
    "recovery.authorize": "recovery.authorize",
    "device.capabilities.read": "device.capabilities.read",
    "device.roles.change": "device.roles.change",
    "qualification.device.enroll": "qualification.device.enroll",
    "rules.draft": "rules.draft",
    "rules.activate": "rules.activate",
    "rules.rollback": "rules.rollback",
    "rules.read": "rules.read",
    "rules.simulate": "rules.simulate",
})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None = None) -> str:
    return (value or _now()).isoformat().replace("+00:00", "Z")


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, str(default)).strip()
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = default
    return min(max(value, minimum), maximum)


def _flag(name: str, default: bool = False) -> bool:
    return os.environ.get(name, "1" if default else "0").strip().casefold() in {"1", "true", "yes", "on"}


def environment() -> str:
    return os.environ.get("POCKETLAB_ENVIRONMENT", "development").strip().casefold() or "development"


def harness_enabled() -> bool:
    return _flag("POCKETLAB_HARNESS_ENABLED")


def destructive_enabled() -> bool:
    return _flag("POCKETLAB_HARNESS_DESTRUCTIVE")


def qualification_owner_enabled() -> bool:
    return _flag("POCKETLAB_QUALIFICATION_OWNER")


def _configured_target_device_id(*, required: bool = False) -> str:
    value = os.environ.get("POCKETLAB_HARNESS_TARGET_DEVICE_ID", "").strip()
    if not value:
        if required:
            raise HarnessConfigurationError(
                "harness_target_device_required",
                "The fleet qualification runtime must bind one exact target device.",
                status_code=503,
            )
        return ""
    if not _TARGET_DEVICE_ID_RE.fullmatch(value):
        raise HarnessConfigurationError(
            "harness_target_device_invalid",
            "The configured qualification target device identifier is invalid.",
            status_code=503,
        )
    return value


def _configured_recovery_target() -> tuple[str, int]:
    target_sha = os.environ.get("POCKETLAB_RECOVERY_TARGET_MAIN_SHA", "").strip().casefold()
    target_schema_raw = os.environ.get("POCKETLAB_RECOVERY_TARGET_SCHEMA", "").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", target_sha):
        raise HarnessConfigurationError(
            "recovery_target_revision_invalid",
            "The recovery qualification runtime must bind an exact target main revision.",
            status_code=503,
        )
    try:
        target_schema = int(target_schema_raw)
    except (TypeError, ValueError):
        target_schema = 0
    if not 1 <= target_schema <= 999:
        raise HarnessConfigurationError(
            "recovery_target_schema_invalid",
            "The recovery qualification runtime must bind a valid target schema.",
            status_code=503,
        )
    return target_sha, target_schema


def _bootstrap_profile_flags_match(profile: str, *, destructive: bool, owner: bool, test_bypass: bool) -> bool:
    """Keep each operator-approved bootstrap profile bound to its safe gates."""
    profile_name = str(profile or "").strip().casefold()
    if profile_name not in HARNESS_BOOTSTRAP_PROFILES or destructive or test_bypass:
        return False
    if profile_name == HARNESS_UI_PERFORMANCE_PROFILE:
        return owner
    return not owner


def _bootstrap_profile_purpose(profile: str) -> str:
    profile_name = str(profile or "").strip().casefold()
    purpose = HARNESS_BOOTSTRAP_PURPOSES.get(profile_name)
    if purpose is None:
        raise HarnessError(
            "harness_bootstrap_profile_invalid",
            "The requested key-bound qualification profile is not allowed.",
            status_code=403,
        )
    return purpose


def _runtime_id() -> str:
    configured = os.environ.get("POCKETLAB_HARNESS_RUNTIME_ID", "").strip()
    if configured:
        if not _TARGET_SCOPE_RE.fullmatch(configured):
            raise HarnessConfigurationError(
                "harness_runtime_id_invalid",
                "The configured harness runtime identity is invalid.",
                status_code=503,
            )
        return configured[:64]
    try:
        from .. import deps

        state = str(deps.settings().state_dir.resolve())
    except Exception:
        state = "pocketlab-default-runtime"
    return "runtime-" + hashlib.sha256(state.encode("utf-8")).hexdigest()[:32]


def validate_startup_configuration(*, environment_name: str | None = None) -> dict[str, Any]:
    """Fail closed for unsafe harness flags before normal app startup."""
    env = str(environment_name or environment()).strip().casefold() or "development"
    harness = harness_enabled()
    destructive = destructive_enabled()
    owner = qualification_owner_enabled()
    test_bypass = _flag("POCKETLAB_TEST_AUTH_BYPASS")
    bootstrap_approval = _flag(HARNESS_BOOTSTRAP_APPROVAL_ENV)
    bootstrap_principal = os.environ.get(HARNESS_BOOTSTRAP_PRINCIPAL_ENV, "").strip()
    bootstrap_fingerprint = os.environ.get(HARNESS_BOOTSTRAP_FINGERPRINT_ENV, "").strip().casefold()
    bootstrap_profile = os.environ.get(HARNESS_BOOTSTRAP_PROFILE_ENV, "").strip().casefold()
    target_binding_present = bool(
        os.environ.get("POCKETLAB_HARNESS_TARGET_DEVICE_ID", "").strip()
        or os.environ.get("POCKETLAB_RECOVERY_TARGET_MAIN_SHA", "").strip()
        or os.environ.get("POCKETLAB_RECOVERY_TARGET_SCHEMA", "").strip()
    )
    bootstrap_metadata_present = bool(
        bootstrap_approval
        or bootstrap_principal
        or bootstrap_fingerprint
        or bootstrap_profile
    )
    bootstrap_metadata_valid = bool(
        bootstrap_approval
        and _PRINCIPAL_ID_RE.fullmatch(bootstrap_principal)
        and re.fullmatch(r"sha256:[0-9a-f]{64}", bootstrap_fingerprint)
        and _bootstrap_profile_flags_match(
            bootstrap_profile,
            destructive=destructive,
            owner=owner,
            test_bypass=test_bypass,
        )
    )
    unsafe_flags = harness or destructive or owner or test_bypass or bootstrap_metadata_present or target_binding_present
    if env in _PRODUCTION_ENVIRONMENTS and unsafe_flags:
        raise HarnessConfigurationError(
            "harness_forbidden_in_production",
            "Production runtime refuses synthetic harness, qualification-owner, and test-bypass authority.",
            status_code=503,
        )
    if harness and env != HARNESS_RUNTIME_ENVIRONMENT:
        raise HarnessConfigurationError(
            "harness_environment_required",
            "Synthetic harness authority requires the explicit qualification environment.",
            status_code=503,
        )
    if destructive and not (harness and env == HARNESS_RUNTIME_ENVIRONMENT):
        raise HarnessConfigurationError(
            "destructive_harness_requires_qualification",
            "Destructive harness authority requires an enabled qualification runtime.",
            status_code=503,
        )
    if owner and env != HARNESS_RUNTIME_ENVIRONMENT:
        raise HarnessConfigurationError(
            "qualification_owner_requires_qualification",
            "Qualification Owner authority requires the explicit qualification environment.",
            status_code=503,
        )
    if bootstrap_metadata_present and (
        env != HARNESS_RUNTIME_ENVIRONMENT
        or not harness
        or not bootstrap_metadata_valid
    ):
        raise HarnessConfigurationError(
            "harness_bootstrap_invalid",
            "Key-bound assurance bootstrap requires an explicit safe qualification configuration.",
            status_code=503,
        )
    if bootstrap_profile == HARNESS_FLEET_ROLE_PROFILE:
        try:
            _configured_target_device_id(required=True)
        except HarnessError:
            raise HarnessConfigurationError(
                "harness_bootstrap_target_invalid",
                "Fleet-role bootstrap requires an operator-bound target device.",
                status_code=503,
            ) from None
    if bootstrap_profile == HARNESS_RUNTIME_RELEASE_PROFILE:
        try:
            from . import qualification_host_policy
            qualification_host_policy.approved()
        except (PermissionError, OSError, ValueError):
            raise HarnessConfigurationError(
                "qualification_machine_policy_unproved",
                "The independent runtime qualification policy is not established.",
                status_code=503,
            ) from None
    if bootstrap_profile == HARNESS_RECOVERY_PROFILE:
        try:
            _configured_recovery_target()
        except HarnessError:
            raise HarnessConfigurationError(
                "harness_bootstrap_recovery_target_invalid",
                "Recovery bootstrap requires an exact target main revision and schema.",
                status_code=503,
            ) from None
    return {
        "valid": True,
        "environment": env,
        "enabled": harness and env == HARNESS_RUNTIME_ENVIRONMENT,
        "destructive": destructive and harness and env == HARNESS_RUNTIME_ENVIRONMENT,
        "qualification_owner": owner and env == HARNESS_RUNTIME_ENVIRONMENT,
        "test_bypass": test_bypass and env not in _PRODUCTION_ENVIRONMENTS,
        "bootstrap_approved": bootstrap_metadata_valid,
    }


def _require_enabled() -> None:
    validate_startup_configuration()
    if not (harness_enabled() and environment() == HARNESS_RUNTIME_ENVIRONMENT):
        raise HarnessError(
            "harness_disabled",
            "The synthetic qualification harness is not enabled on this runtime.",
            status_code=401,
        )


def is_direct_local_request(request: Any) -> bool:
    host = str(getattr(getattr(request, "client", None), "host", "") or "").strip().casefold()
    if host not in {"127.0.0.1", "::1", "localhost"}:
        return False
    return not any(
        str(request.headers.get(name, "")).strip()
        for name in (
            "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "forwarded", "via",
        )
    )


def harness_headers_present(request: Any) -> bool:
    return any(str(name).casefold().startswith("x-pocket-lab-harness-") for name in request.headers.keys())


def provisioning_allowed(request: Any) -> bool:
    if not is_direct_local_request(request):
        return False
    if request.headers.get(HARNESS_PROVISIONING_HEADER, "").strip() != "1":
        return False
    configured = os.environ.get("POCKETLAB_HARNESS_PROVISIONING_TOKEN", "").strip()
    supplied = request.headers.get(HARNESS_PROVISIONING_TOKEN_HEADER, "").strip()
    return bool(configured and supplied and hmac.compare_digest(supplied, configured))


def _qualification_snapshot_revision(repository_root: Path) -> str:
    """Verify and resolve the revision of an immutable qualification snapshot."""
    candidate_revision = os.environ.get("POCKETLAB_QUALIFICATION_CANDIDATE_SHA", "").strip().casefold()
    root_raw = os.environ.get("POCKETLAB_QUALIFICATION_ROOT", "").strip()
    manifest_digest = os.environ.get("POCKETLAB_QUALIFICATION_SNAPSHOT_MANIFEST_SHA256", "").strip().casefold()
    if (
        not re.fullmatch(r"[0-9a-f]{40}", candidate_revision)
        or candidate_revision == "0" * 40
        or not re.fullmatch(r"[0-9a-f]{64}", manifest_digest)
        or not root_raw
    ):
        raise HarnessError(
            "harness_revision_unavailable",
            "The qualification runtime revision could not be verified.",
            status_code=503,
        )
    try:
        qualification_root = Path(root_raw).expanduser().resolve(strict=True)
        candidate_root = repository_root.resolve(strict=True)
        if (
            qualification_root.parent.name != ".pocketlab-qualification"
            or not re.fullmatch(r"[0-9a-f]{24}", qualification_root.name)
            or candidate_root != qualification_root / "candidate"
        ):
            raise ValueError("qualification snapshot root binding mismatch")
        manifest_path = qualification_root / "candidate-manifest.json"
        manifest_bytes = manifest_path.read_bytes()
        if hashlib.sha256(manifest_bytes).hexdigest() != manifest_digest:
            raise ValueError("qualification snapshot manifest digest mismatch")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        if not isinstance(manifest, dict) or manifest.get("candidate_sha") != candidate_revision:
            raise ValueError("qualification snapshot candidate mismatch")
        files = manifest.get("files")
        if not isinstance(files, list) or not files:
            raise ValueError("qualification snapshot file inventory is missing")
        seen: set[str] = set()
        for item in files:
            if not isinstance(item, dict):
                raise ValueError("qualification snapshot file entry is invalid")
            relative = str(item.get("path") or "")
            relative_path = Path(relative)
            if (
                not relative
                or relative_path.is_absolute()
                or any(part in {"", ".", ".."} for part in relative_path.parts)
                or relative in seen
            ):
                raise ValueError("qualification snapshot file path is unsafe")
            path = candidate_root / relative_path
            if path.is_symlink() or not path.is_file() or any(parent.is_symlink() for parent in path.parents if parent != candidate_root):
                raise ValueError("qualification snapshot contains an unsafe file")
            resolved = path.resolve(strict=True)
            if resolved != path or not str(resolved).startswith(str(candidate_root) + "/"):
                raise ValueError("qualification snapshot file escaped its root")
            content = path.read_bytes()
            if (
                hashlib.sha256(content).hexdigest() != str(item.get("sha256") or "")
                or len(content) != int(item.get("size") or -1)
            ):
                raise ValueError("qualification snapshot file digest mismatch")
            seen.add(relative)
    except (OSError, TypeError, ValueError, json.JSONDecodeError, UnicodeDecodeError):
        raise HarnessError(
            "harness_revision_unavailable",
            "The qualification runtime revision could not be verified.",
            status_code=503,
        ) from None
    return candidate_revision


def _runtime_revision() -> str:
    """Resolve the exact runtime revision without accepting an unverified caller value."""
    git = shutil.which("git")
    repository_root = Path(__file__).resolve().parents[4]
    if git:
        try:
            result = subprocess.run(
                [str(Path(git).resolve()), "rev-parse", "HEAD"],
                cwd=str(repository_root),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            revision = result.stdout.strip().casefold()
            if result.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", revision):
                return revision
        except (OSError, subprocess.SubprocessError):
            pass
    if environment() == HARNESS_RUNTIME_ENVIRONMENT:
        return _qualification_snapshot_revision(repository_root)
    raise HarnessError(
        "harness_revision_unavailable",
        "The qualification runtime revision could not be verified.",
        status_code=503,
    )


def _bootstrap_approval_configured(
    *, principal_id: str, public_key_fingerprint: str, profile: str = HARNESS_BOOTSTRAP_PROFILE
) -> bool:
    """Check the operator-owned process approval, never a caller bearer token."""
    try:
        configured = validate_startup_configuration()
    except HarnessError:
        return False
    if not configured.get("enabled") or not _flag(HARNESS_BOOTSTRAP_APPROVAL_ENV):
        return False
    profile_name = str(profile or "").strip().casefold()
    if profile_name not in HARNESS_BOOTSTRAP_PROFILES:
        return False
    expected_principal = os.environ.get(HARNESS_BOOTSTRAP_PRINCIPAL_ENV, "").strip().casefold()
    expected_fingerprint = os.environ.get(HARNESS_BOOTSTRAP_FINGERPRINT_ENV, "").strip().casefold()
    return bool(
        expected_principal
        and expected_fingerprint
        and hmac.compare_digest(expected_principal, str(principal_id).casefold())
        and hmac.compare_digest(expected_fingerprint, str(public_key_fingerprint).casefold())
        and str(os.environ.get(HARNESS_BOOTSTRAP_PROFILE_ENV, "")).strip().casefold()
        == profile_name
        and _bootstrap_profile_flags_match(
            profile_name,
            destructive=destructive_enabled(),
            owner=qualification_owner_enabled(),
            test_bypass=_flag("POCKETLAB_TEST_AUTH_BYPASS"),
        )
    )


def bootstrap_approval_allowed(
    request: Any, *, principal_id: str, public_key_fingerprint: str
) -> bool:
    """Require direct loopback plus the process-level operator approval."""
    if not is_direct_local_request(request) or harness_headers_present(request):
        return False
    return _bootstrap_approval_configured(
        principal_id=principal_id,
        public_key_fingerprint=public_key_fingerprint,
    )


def _cleanup_bootstrap_state(now: datetime | None = None) -> None:
    current = now or _now()
    with _BOOTSTRAP_LOCK:
        for grant_id, grant in list(_BOOTSTRAP_GRANTS.items()):
            expires = _parse_iso(grant.expires_at)
            consumed = _parse_iso(grant.consumed_at)
            if (
                (expires and expires + timedelta(seconds=HARNESS_BOOTSTRAP_STATE_RETENTION_SECONDS) <= current)
                or (consumed and consumed + timedelta(seconds=HARNESS_BOOTSTRAP_STATE_RETENTION_SECONDS) <= current)
            ):
                _BOOTSTRAP_GRANTS.pop(grant_id, None)
        for challenge_id, challenge in list(_BOOTSTRAP_CHALLENGES.items()):
            expires = _parse_iso(challenge.expires_at)
            consumed = _parse_iso(challenge.consumed_at)
            if (
                (expires and expires + timedelta(seconds=HARNESS_BOOTSTRAP_STATE_RETENTION_SECONDS) <= current)
                or (consumed and consumed + timedelta(seconds=HARNESS_BOOTSTRAP_STATE_RETENTION_SECONDS) <= current)
            ):
                _BOOTSTRAP_CHALLENGES.pop(challenge_id, None)


def _safe_bootstrap_grant(grant: _BootstrapGrant) -> dict[str, Any]:
    return {
        "grant_id": grant.grant_id,
        "principal_id": grant.principal_id,
        "public_key_fingerprint": grant.public_key_fingerprint,
        "profile": grant.profile,
        "purpose": grant.purpose,
        "target_scope": grant.target_scope,
        "runtime_id": grant.runtime_id,
        "revision_sha": grant.revision_sha,
        "target_device_id": grant.target_device_id,
        "issued_at": grant.issued_at,
        "expires_at": grant.expires_at,
        "max_uses": grant.max_uses,
        "consumed": bool(grant.consumed_at),
        "sanitized": True,
    }


def _safe_bootstrap_challenge(
    challenge: _BootstrapChallenge, grant: _BootstrapGrant
) -> dict[str, Any]:
    return {
        "challenge_id": challenge.challenge_id,
        "grant_id": grant.grant_id,
        "principal_id": grant.principal_id,
        "public_key_fingerprint": grant.public_key_fingerprint,
        "profile": grant.profile,
        "purpose": grant.purpose,
        "target_scope": grant.target_scope,
        "runtime_id": grant.runtime_id,
        "revision_sha": grant.revision_sha,
        "target_device_id": grant.target_device_id,
        "issued_at": challenge.issued_at,
        "expires_at": challenge.expires_at,
        "algorithm": "ed25519",
        "signing_payload": challenge.signing_payload,
        "sanitized": True,
    }


def create_bootstrap_grant(*, principal_id: str, public_key: str) -> dict[str, Any]:
    """Create one ephemeral grant from an explicitly started qualification runtime."""
    _require_enabled()
    bootstrap_profile = os.environ.get(HARNESS_BOOTSTRAP_PROFILE_ENV, "").strip().casefold()
    bootstrap_purpose = _bootstrap_profile_purpose(bootstrap_profile)
    identifier = _safe_principal_id(principal_id)
    if not _bootstrap_approval_configured(
        principal_id=identifier,
        public_key_fingerprint="",
        profile=bootstrap_profile,
    ):
        # The fingerprint is filled after key validation; this early check
        # prevents malformed input from becoming an approval oracle.
        expected_principal = os.environ.get(HARNESS_BOOTSTRAP_PRINCIPAL_ENV, "").strip().casefold()
        if expected_principal != identifier:
            raise HarnessError(
                "bootstrap_approval_required",
                "The operator has not approved this qualification public key.",
                status_code=401,
            )
    try:
        public_bytes = _b64u_decode(public_key, expected_lengths={32})
        Ed25519PublicKey.from_public_bytes(public_bytes)
    except ValueError:
        raise HarnessError(
            "bootstrap_public_key_invalid",
            "The qualification public key is invalid.",
            status_code=422,
        ) from None
    fingerprint = "sha256:" + hashlib.sha256(public_bytes).hexdigest()
    if not _bootstrap_approval_configured(
        principal_id=identifier,
        public_key_fingerprint=fingerprint,
        profile=bootstrap_profile,
    ):
        raise HarnessError(
            "bootstrap_approval_required",
            "The operator has not approved this qualification public key.",
            status_code=401,
        )
    revision = _runtime_revision()
    target_device_id = (
        _configured_target_device_id(required=True)
        if bootstrap_profile == HARNESS_FLEET_ROLE_PROFILE
        else ""
    )
    now = _now()
    expires = now + timedelta(
        seconds=_bounded_int(
            "POCKETLAB_HARNESS_BOOTSTRAP_TTL_SECONDS",
            HARNESS_BOOTSTRAP_TTL_SECONDS,
            60,
            HARNESS_BOOTSTRAP_TTL_SECONDS,
        )
    )
    grant = _BootstrapGrant(
        grant_id="hbg-" + uuid.uuid4().hex,
        principal_id=identifier,
        public_key=_b64u_encode(public_bytes),
        public_key_fingerprint=fingerprint,
        profile=bootstrap_profile,
        purpose=bootstrap_purpose,
        target_scope=HARNESS_TARGET_SCOPE,
        runtime_id=_runtime_id(),
        revision_sha=revision,
        target_device_id=target_device_id,
        issued_at=_iso(now),
        expires_at=_iso(expires),
    )
    apply_migrations()
    with _BOOTSTRAP_LOCK:
        _cleanup_bootstrap_state(now)
        for existing in _BOOTSTRAP_GRANTS.values():
            existing_expiry = _parse_iso(existing.expires_at)
            if (
                existing.principal_id == identifier
                and existing.public_key_fingerprint == fingerprint
                and existing.runtime_id == _runtime_id()
                and existing.revision_sha == revision
                and not existing.consumed_at
                and existing_expiry is not None
                and existing_expiry > now
                and existing.target_device_id == target_device_id
            ):
                # A lost client response must be safe to retry without
                # creating a second grant or forcing a second proof path.
                return {**_safe_bootstrap_grant(existing), "idempotent_reuse": True}
        with connection() as conn, begin_immediate(conn) as tx:
            existing = tx.execute(
                "SELECT 1 FROM synthetic_principals WHERE principal_id=? OR public_key_fingerprint=? LIMIT 1",
                (identifier, fingerprint),
            ).fetchone()
            if existing:
                raise HarnessError(
                    "bootstrap_principal_exists",
                    "The disposable qualification principal already exists.",
                    status_code=409,
                )
            _insert_audit(
                tx,
                event_type="bootstrap_grant_created",
                reason_code="bootstrap_grant_created",
                target_scope=HARNESS_TARGET_SCOPE,
                target_device_id=target_device_id,
                operation_id=grant.grant_id,
                result="accepted",
                summary="An ephemeral key-bound assurance bootstrap grant was created.",
                correlation_id=grant.grant_id,
            )
        _BOOTSTRAP_GRANTS[grant.grant_id] = grant
    return _safe_bootstrap_grant(grant)


def issue_bootstrap_challenge(*, grant_id: str) -> dict[str, Any]:
    """Issue a single short-lived possession-proof challenge for a grant."""
    _require_enabled()
    safe_grant_id = str(grant_id or "").strip()
    if not re.fullmatch(r"^hbg-[0-9a-f]{32}$", safe_grant_id):
        raise HarnessError("bootstrap_grant_invalid", "The bootstrap grant is invalid.", status_code=401)
    now = _now()
    with _BOOTSTRAP_LOCK:
        _cleanup_bootstrap_state(now)
        grant = _BOOTSTRAP_GRANTS.get(safe_grant_id)
        if grant is None:
            raise HarnessError("bootstrap_grant_not_found", "The bootstrap grant is no longer available.", status_code=401)
        if grant.consumed_at:
            raise HarnessError("bootstrap_grant_replayed", "The bootstrap grant has already been consumed.", status_code=401)
        grant_expiry = _parse_iso(grant.expires_at)
        if grant_expiry is None or grant_expiry <= now:
            _bootstrap_rejection_audit("bootstrap_grant_expired", grant)
            raise HarnessError("bootstrap_grant_expired", "The bootstrap grant has expired.", status_code=401)
        if _runtime_id() != grant.runtime_id or _runtime_revision() != grant.revision_sha:
            raise HarnessError("bootstrap_binding_mismatch", "The bootstrap grant is bound to a different runtime revision.", status_code=401)
        configured_target = (
            _configured_target_device_id(required=True)
            if grant.profile == HARNESS_FLEET_ROLE_PROFILE
            else ""
        )
        if configured_target != grant.target_device_id:
            raise HarnessError("bootstrap_target_mismatch", "The bootstrap grant is bound to a different qualification target.", status_code=401)
        if not _bootstrap_approval_configured(
            principal_id=grant.principal_id,
            public_key_fingerprint=grant.public_key_fingerprint,
            profile=grant.profile,
        ):
            raise HarnessError("bootstrap_approval_required", "The qualification bootstrap approval is no longer active.", status_code=401)
        with connection() as conn:
            if conn.execute(
                "SELECT 1 FROM synthetic_principals WHERE principal_id=? OR public_key_fingerprint=? LIMIT 1",
                (grant.principal_id, grant.public_key_fingerprint),
            ).fetchone():
                raise HarnessError("bootstrap_principal_exists", "The disposable qualification principal already exists.", status_code=409)
        for existing in _BOOTSTRAP_CHALLENGES.values():
            existing_expiry = _parse_iso(existing.expires_at)
            if (
                existing.grant_id == grant.grant_id
                and not existing.consumed_at
                and existing_expiry is not None
                and existing_expiry > now
            ):
                return _safe_bootstrap_challenge(existing, grant)
        challenge_id = "hbc-" + uuid.uuid4().hex
        challenge_expires = min(
            grant_expiry,
            now
            + timedelta(
                seconds=_bounded_int(
                    "POCKETLAB_HARNESS_BOOTSTRAP_CHALLENGE_TTL_SECONDS",
                    120,
                    30,
                    300,
                )
            ),
        )
        nonce = _b64u_encode(secrets.token_bytes(32))
        payload = {
            "v": 1,
            "grant_id": grant.grant_id,
            "challenge_id": challenge_id,
            "principal_id": grant.principal_id,
            "public_key_fingerprint": grant.public_key_fingerprint,
            "profile": grant.profile,
            "purpose": grant.purpose,
            "target_scope": grant.target_scope,
            "runtime_id": grant.runtime_id,
            "revision_sha": grant.revision_sha,
            "target_device_id": grant.target_device_id,
            "nonce": nonce,
            "issued_at": _iso(now),
            "expires_at": _iso(challenge_expires),
        }
        signing_payload = _canonical(payload)
        challenge = _BootstrapChallenge(
            challenge_id=challenge_id,
            grant_id=grant.grant_id,
            signing_payload=signing_payload,
            issued_at=payload["issued_at"],
            expires_at=payload["expires_at"],
        )
        _BOOTSTRAP_CHALLENGES[challenge_id] = challenge
    return _safe_bootstrap_challenge(challenge, grant)


def complete_bootstrap(
    *,
    challenge_id: str,
    grant_id: str,
    principal_id: str,
    public_key: str,
    signature: str,
    ttl_seconds: int | None = None,
) -> dict[str, Any]:
    """Atomically turn a signed ephemeral grant into a normal harness session."""
    _require_enabled()
    safe_challenge_id = str(challenge_id or "").strip()
    safe_grant_id = str(grant_id or "").strip()
    identifier = _safe_principal_id(principal_id)
    if not re.fullmatch(r"^hbc-[0-9a-f]{32}$", safe_challenge_id) or not re.fullmatch(r"^hbg-[0-9a-f]{32}$", safe_grant_id):
        raise HarnessError("bootstrap_proof_invalid", "The bootstrap possession proof is invalid.", status_code=401)
    try:
        public_bytes = _b64u_decode(public_key, expected_lengths={32})
        signature_bytes = _b64u_decode(signature, expected_lengths={64})
    except ValueError:
        raise HarnessError("bootstrap_proof_invalid", "The bootstrap possession proof is invalid.", status_code=401) from None
    fingerprint = "sha256:" + hashlib.sha256(public_bytes).hexdigest()
    now = _now()
    with _BOOTSTRAP_LOCK:
        _cleanup_bootstrap_state(now)
        grant = _BOOTSTRAP_GRANTS.get(safe_grant_id)
        challenge = _BOOTSTRAP_CHALLENGES.get(safe_challenge_id)
        if grant is None or challenge is None or challenge.grant_id != safe_grant_id:
            raise HarnessError("bootstrap_proof_invalid", "The bootstrap possession proof is invalid.", status_code=401)
        if grant.consumed_at:
            raise HarnessError("bootstrap_grant_replayed", "The bootstrap grant has already been consumed.", status_code=401)
        if challenge.consumed_at:
            raise HarnessError("bootstrap_challenge_replayed", "The bootstrap challenge has already been consumed.", status_code=401)
        challenge_expiry = _parse_iso(challenge.expires_at)
        grant_expiry = _parse_iso(grant.expires_at)
        if challenge_expiry is None or grant_expiry is None or challenge_expiry <= now or grant_expiry <= now:
            _bootstrap_rejection_audit("bootstrap_grant_expired", grant)
            raise HarnessError("bootstrap_grant_expired", "The bootstrap grant or challenge has expired.", status_code=401)
        if _runtime_id() != grant.runtime_id or _runtime_revision() != grant.revision_sha:
            raise HarnessError("bootstrap_binding_mismatch", "The bootstrap proof is bound to a different runtime revision.", status_code=401)
        configured_target = (
            _configured_target_device_id(required=True)
            if grant.profile == HARNESS_FLEET_ROLE_PROFILE
            else ""
        )
        if configured_target != grant.target_device_id:
            raise HarnessError("bootstrap_target_mismatch", "The bootstrap grant is bound to a different qualification target.", status_code=401)
        if not _bootstrap_approval_configured(
            principal_id=grant.principal_id,
            public_key_fingerprint=grant.public_key_fingerprint,
            profile=grant.profile,
        ):
            raise HarnessError("bootstrap_approval_required", "The qualification bootstrap approval is no longer active.", status_code=401)
        if (
            grant.principal_id != identifier
            or grant.public_key_fingerprint != fingerprint
            or not hmac.compare_digest(grant.public_key, _b64u_encode(public_bytes))
        ):
            challenge.failed_attempts += 1
            exhausted = challenge.failed_attempts >= HARNESS_BOOTSTRAP_MAX_PROOF_ATTEMPTS
            if exhausted:
                challenge.consumed_at = _iso(now)
                grant.consumed_at = _iso(now)
            _bootstrap_rejection_audit("bootstrap_grant_rejected", grant)
            raise HarnessError(
                "bootstrap_attempt_limit" if exhausted else "bootstrap_binding_mismatch",
                "The bootstrap possession proof is invalid.",
                status_code=401,
            ) from None
        try:
            Ed25519PublicKey.from_public_bytes(public_bytes).verify(
                signature_bytes,
                challenge.signing_payload.encode("utf-8"),
            )
        except (InvalidSignature, ValueError, TypeError):
            challenge.failed_attempts += 1
            exhausted = challenge.failed_attempts >= HARNESS_BOOTSTRAP_MAX_PROOF_ATTEMPTS
            if exhausted:
                challenge.consumed_at = _iso(now)
                grant.consumed_at = _iso(now)
            _bootstrap_rejection_audit("bootstrap_grant_rejected", grant)
            raise HarnessError(
                "bootstrap_attempt_limit" if exhausted else "bootstrap_signature_invalid",
                "The bootstrap possession proof is invalid.",
                status_code=401,
            ) from None
        profile_name = str(grant.profile or "").strip().casefold()
        profile = PROFILE_DATA.get(profile_name)
        if profile is None or grant.purpose != _bootstrap_profile_purpose(profile_name):
            raise HarnessError(
                "bootstrap_binding_mismatch",
                "The bootstrap grant is bound to an unsupported qualification profile.",
                status_code=401,
            )
        principal_ttl = _bounded_int(
            "POCKETLAB_HARNESS_PRINCIPAL_TTL_SECONDS",
            HARNESS_PRINCIPAL_TTL_SECONDS,
            HARNESS_PRINCIPAL_TTL_MIN_SECONDS,
            HARNESS_PRINCIPAL_TTL_MAX_SECONDS,
        )
        session_ttl = (
            _bounded_int("POCKETLAB_HARNESS_SESSION_TTL_SECONDS", 20 * 60, 60, 60 * 60)
            if ttl_seconds is None
            else max(60, min(int(ttl_seconds), 60 * 60))
        )
        principal_expires = now + timedelta(seconds=principal_ttl)
        session_expires = now + timedelta(seconds=session_ttl)
        session_token = secrets.token_urlsafe(32)
        session_id = "hs-" + uuid.uuid4().hex
        capabilities = list(profile["capabilities"])
        with connection() as conn, begin_immediate(conn) as tx:
            _cleanup_expired(tx, now=_iso(now))
            if tx.execute(
                "SELECT 1 FROM synthetic_principals WHERE principal_id=? OR public_key_fingerprint=? LIMIT 1",
                (identifier, fingerprint),
            ).fetchone():
                raise HarnessError("bootstrap_principal_exists", "The disposable qualification principal already exists.", status_code=409)
            active_principal = tx.execute(
                "SELECT COUNT(*) AS count FROM harness_sessions WHERE principal_id=? AND status='active'",
                (identifier,),
            ).fetchone()
            active_global = tx.execute("SELECT COUNT(*) AS count FROM harness_sessions WHERE status='active'").fetchone()
            if int(active_principal["count"] or 0) >= 3 or int(active_global["count"] or 0) >= 8:
                raise HarnessError("harness_session_limit", "The qualification runtime has reached its active session limit.", status_code=429)
            tx.execute(
                """INSERT INTO synthetic_principals(
                       principal_id,principal_type,principal_class,display_name,enabled,
                       environment_scope,target_scope,target_device_id,allowed_profiles_json,default_profile,
                       algorithm,public_key,public_key_fingerprint,created_at,expires_at
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    identifier,
                    "synthetic_machine",
                    "qualification",
                    "Ephemeral runtime qualification owner UI runner"
                    if profile_name == HARNESS_UI_PERFORMANCE_PROFILE
                    else "Ephemeral runtime security assurance runner",
                    1,
                    environment(),
                    HARNESS_TARGET_SCOPE,
                    grant.target_device_id,
                    _canonical([profile_name]),
                    profile_name,
                    "ed25519",
                    _b64u_encode(public_bytes),
                    fingerprint,
                    _iso(now),
                    _iso(principal_expires),
                ),
            )
            tx.execute(
                """INSERT INTO harness_sessions(
                       harness_session_id,principal_id,principal_class,purpose,
                       capability_profile,capabilities_json,target_scope,target_device_id,runtime_id,
                       token_hash,started_at,expires_at,last_used_at,destructive_allowed,status
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    session_id,
                    identifier,
                    "qualification",
                    grant.purpose,
                    profile_name,
                    _canonical(capabilities),
                    HARNESS_TARGET_SCOPE,
                    grant.target_device_id,
                    grant.runtime_id,
                    _hash_opaque(session_token),
                    _iso(now),
                    _iso(session_expires),
                    _iso(now),
                    0,
                    "active",
                ),
            )
            tx.execute("UPDATE synthetic_principals SET last_used_at=? WHERE principal_id=?", (_iso(now), identifier))
            _insert_audit(
                tx,
                event_type="bootstrap_principal_created",
                reason_code="bootstrap_principal_created",
                principal_id=identifier,
                principal_class="qualification",
                target_scope=HARNESS_TARGET_SCOPE,
                target_device_id=grant.target_device_id,
                operation_id=grant.grant_id,
                result="accepted",
                summary="A disposable assurance principal was created from a verified machine key.",
                correlation_id=grant.grant_id,
            )
            _insert_audit(
                tx,
                event_type="bootstrap_grant_consumed",
                reason_code="bootstrap_grant_consumed",
                principal_id=identifier,
                principal_class="qualification",
                purpose=grant.purpose,
                capability=profile_name,
                target_scope=HARNESS_TARGET_SCOPE,
                target_device_id=grant.target_device_id,
                operation_id=grant.grant_id,
                result="accepted",
                summary="The one-use assurance bootstrap grant was consumed.",
                correlation_id=grant.grant_id,
            )
            _insert_audit(
                tx,
                event_type="authentication_succeeded",
                reason_code="bootstrap_signature_verified",
                principal_id=identifier,
                principal_class="qualification",
                harness_session_id=session_id,
                purpose=grant.purpose,
                capability=profile_name,
                target_scope=HARNESS_TARGET_SCOPE,
                target_device_id=grant.target_device_id,
                result="accepted",
                summary="The bootstrap machine-key proof was verified.",
                correlation_id=session_id,
            )
            _insert_audit(
                tx,
                event_type="session_created",
                reason_code="session_created",
                principal_id=identifier,
                principal_class="qualification",
                harness_session_id=session_id,
                purpose=grant.purpose,
                capability=profile_name,
                target_scope=HARNESS_TARGET_SCOPE,
                target_device_id=grant.target_device_id,
                result="accepted",
                summary="Short-lived harness session created from the bootstrap proof.",
                correlation_id=session_id,
            )
            row = tx.execute(
                """SELECT s.*,p.display_name FROM harness_sessions s
                   JOIN synthetic_principals p ON p.principal_id=s.principal_id
                   WHERE s.harness_session_id=?""",
                (session_id,),
            ).fetchone()
        grant.consumed_at = _iso(now)
        challenge.consumed_at = _iso(now)
    return {
        "bootstrap": {
            "grant_id": grant.grant_id,
            "consumed": True,
            "consumed_at": grant.consumed_at,
            "profile": grant.profile,
            "purpose": grant.purpose,
            "target_scope": grant.target_scope,
            "runtime_id": grant.runtime_id,
            "revision_sha": grant.revision_sha,
            "target_device_id": grant.target_device_id,
            "sanitized": True,
        },
        "principal": _safe_principal({
            "principal_id": identifier,
            "principal_type": "synthetic_machine",
            "principal_class": "qualification",
            "display_name": "Ephemeral runtime qualification owner UI runner"
            if profile_name == HARNESS_UI_PERFORMANCE_PROFILE
            else "Ephemeral runtime security assurance runner",
            "enabled": 1,
            "environment_scope": environment(),
            "target_scope": HARNESS_TARGET_SCOPE,
            "allowed_profiles_json": _canonical([profile_name]),
            "default_profile": profile_name,
            "algorithm": "ed25519",
            "public_key_fingerprint": fingerprint,
            "created_at": _iso(now),
            "expires_at": _iso(principal_expires),
            "revoked_at": None,
        }),
        "session": _safe_session(dict(row)),
        "session_token": session_token,
        "sanitized": True,
    }


def _bootstrap_rejection_audit(event_type: str, grant: _BootstrapGrant) -> None:
    """Best-effort bounded audit for proof rejection; never stores proof bytes."""
    try:
        apply_migrations()
        with connection() as conn, begin_immediate(conn) as tx:
            principal = tx.execute(
                "SELECT principal_class FROM synthetic_principals WHERE principal_id=?",
                (grant.principal_id,),
            ).fetchone()
            _insert_audit(
                tx,
                event_type=event_type,
                reason_code=event_type,
                principal_id=grant.principal_id if principal else None,
                principal_class=str(principal["principal_class"]) if principal else None,
                purpose=grant.purpose,
                capability=grant.profile,
                target_scope=grant.target_scope,
                operation_id=grant.grant_id,
                result="rejected",
                summary="A bootstrap possession proof was rejected.",
                correlation_id=grant.grant_id,
            )
    except (OSError, sqlite3.Error):
        return


def _safe_principal_id(value: str) -> str:
    result = str(value or "").strip().casefold()
    if not _PRINCIPAL_ID_RE.fullmatch(result):
        raise HarnessError("principal_id_invalid", "The synthetic principal identifier is invalid.", status_code=422)
    return result


def _safe_purpose(value: str) -> str:
    result = str(value or "").strip().casefold()
    if not _PURPOSE_RE.fullmatch(result):
        raise HarnessError("harness_purpose_invalid", "The harness purpose is invalid.", status_code=422)
    return result


def _safe_scope(value: str) -> str:
    result = str(value or "").strip().casefold()
    if result != HARNESS_TARGET_SCOPE or not _TARGET_SCOPE_RE.fullmatch(result):
        raise HarnessError("harness_target_mismatch", "Only the local server-host target scope is supported.", status_code=403)
    return result


def _safe_target_device_id(value: str | None, *, profile: str) -> str:
    requested = str(value or "").strip()
    profile_name = str(profile or "").strip().casefold()
    if profile_name == HARNESS_FLEET_ROLE_PROFILE:
        bound = _configured_target_device_id(required=True)
        if requested and requested != bound:
            raise HarnessError(
                "harness_target_mismatch",
                "The fleet qualification session is bound to a different device.",
                status_code=403,
            )
        return bound
    if requested:
        raise HarnessError(
            "harness_target_mismatch",
            "This qualification profile cannot select a device target.",
            status_code=403,
        )
    return ""


def _b64u_decode(value: str, *, expected_lengths: set[int]) -> bytes:
    raw = str(value or "").strip()
    if len(raw) > 512 or not _B64U_RE.fullmatch(raw):
        raise ValueError("invalid base64url")
    try:
        decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    except (ValueError, base64.binascii.Error):
        raise ValueError("invalid base64url") from None
    if len(decoded) not in expected_lengths:
        raise ValueError("invalid base64url length")
    return decoded


def _b64u_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _hash_opaque(value: str) -> str:
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()


def _profile(name: str) -> Mapping[str, Any]:
    value = PROFILE_DATA.get(str(name or "").strip().casefold())
    if value is None:
        raise HarnessError("harness_profile_unknown", "The requested harness capability profile is not registered.", status_code=403)
    return value


def profile_manifest() -> dict[str, Any]:
    return {
        "version": "1",
        "target_scope": HARNESS_TARGET_SCOPE,
        "profiles": {
            name: {
                "principal_class": str(profile["principal_class"]),
                "environment_scope": str(profile["environment_scope"]),
                "availability": str(profile["availability"]),
                "capabilities": list(profile["capabilities"]),
                "destructive_capabilities": list(profile["destructive_capabilities"]),
            }
            for name, profile in PROFILE_DATA.items()
        },
        "production_maintenance": "deferred",
    }


def _profile_for_runtime(name: str) -> Mapping[str, Any]:
    profile = _profile(name)
    if str(profile["availability"]) == "deferred":
        raise HarnessError(
            "maintenance_activation_deferred",
            "Production maintenance-principal activation remains deferred until its runtime boundary is qualified.",
            status_code=403,
        )
    if str(profile["environment_scope"]) != environment():
        raise HarnessError("harness_environment_mismatch", "The profile is not valid for this runtime environment.", status_code=403)
    if str(name).strip().casefold() == HARNESS_RUNTIME_RELEASE_PROFILE:
        try:
            from . import qualification_host_policy
            qualification_host_policy.approved()
        except (PermissionError, OSError, ValueError):
            raise HarnessError("qualification_machine_policy_unproved",
                "Independent runtime qualification policy is required.", status_code=403) from None
    return profile


def _principal_class(profiles: list[str]) -> str:
    classes = {str(_profile(name)["principal_class"]) for name in profiles}
    if len(classes) != 1:
        raise HarnessError(
            "principal_profiles_incompatible",
            "A synthetic principal may register profiles from one principal class only.",
            status_code=422,
        )
    return next(iter(classes))


def _insert_audit(
    tx: Any,
    *,
    event_type: str,
    reason_code: str,
    principal_id: str | None = None,
    principal_class: str | None = None,
    harness_session_id: str | None = None,
    purpose: str | None = None,
    capability: str | None = None,
    target_scope: str | None = None,
    target_device_id: str | None = None,
    operation_id: str | None = None,
    result: str = "rejected",
    summary: str,
    correlation_id: str | None = None,
) -> None:
    tx.execute(
        """INSERT INTO harness_audit_events(
               occurred_at,event_type,reason_code,principal_id,principal_class,
               harness_session_id,purpose,capability,target_scope,target_device_id,environment,
               operation_id,result,summary,correlation_id
           ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            _iso(), str(event_type)[:80], str(reason_code)[:80],
            str(principal_id or "")[:80] or None, str(principal_class or "")[:40] or None,
            str(harness_session_id or "")[:100] or None, str(purpose or "")[:80] or None,
            str(capability or "")[:120] or None, str(target_scope or "")[:64] or None,
            str(target_device_id or "")[:128],
            environment()[:32], str(operation_id or "")[:100] or None, str(result)[:32],
            str(summary)[:240], str(correlation_id or uuid.uuid4().hex)[:80],
        ),
    )
    retention = _bounded_int("POCKETLAB_HARNESS_AUDIT_RETENTION", 1000, 100, 10000)
    tx.execute(
        "DELETE FROM harness_audit_events WHERE event_id NOT IN (SELECT event_id FROM harness_audit_events ORDER BY event_id DESC LIMIT ?)",
        (retention,),
    )


def _cleanup_expired(tx: Any, *, now: str) -> None:
    parsed_now = _parse_iso(now)
    consumed_cutoff = _iso(parsed_now - timedelta(minutes=10)) if parsed_now else now
    tx.execute(
        "UPDATE harness_sessions SET status='expired' WHERE status='active' AND expires_at<=?",
        (now,),
    )
    tx.execute(
        "DELETE FROM harness_challenges WHERE expires_at<=? OR (consumed_at IS NOT NULL AND consumed_at<=?)",
        (consumed_cutoff, consumed_cutoff),
    )


def _safe_principal(row: Mapping[str, Any]) -> dict[str, Any]:
    try:
        profiles = json.loads(str(row.get("allowed_profiles_json") or "[]"))
    except (TypeError, ValueError):
        profiles = []
    if not isinstance(profiles, list):
        profiles = []
    return {
        "principal_id": str(row.get("principal_id") or "")[:80],
        "principal_type": str(row.get("principal_type") or "synthetic_machine")[:32],
        "principal_class": str(row.get("principal_class") or "")[:40],
        "display_name": str(row.get("display_name") or "")[:120],
        "enabled": bool(row.get("enabled")),
        "environment_scope": str(row.get("environment_scope") or "")[:32],
        "target_scope": str(row.get("target_scope") or "")[:64],
        "target_device_id": str(row.get("target_device_id") or "")[:128],
        "allowed_profiles": [str(item)[:64] for item in profiles[:8]],
        "default_profile": str(row.get("default_profile") or "")[:64],
        "algorithm": str(row.get("algorithm") or "ed25519")[:32],
        "public_key_fingerprint": str(row.get("public_key_fingerprint") or "")[:80],
        "created_at": row.get("created_at"),
        "expires_at": row.get("expires_at"),
        "last_used_at": row.get("last_used_at"),
        "revoked_at": row.get("revoked_at"),
        "revoked": bool(row.get("revoked_at")),
    }


def register_principal(
    *,
    principal_id: str,
    display_name: str,
    public_key: str,
    profiles: list[str],
    algorithm: str = "ed25519",
    expires_in_seconds: int = 24 * 60 * 60,
) -> dict[str, Any]:
    _require_enabled()
    identifier = _safe_principal_id(principal_id)
    display = str(display_name or "").strip()
    if not display or len(display) > 120 or any(ord(char) < 32 for char in display):
        raise HarnessError("principal_display_name_invalid", "The synthetic principal display name is invalid.", status_code=422)
    if str(algorithm or "").strip().casefold() != "ed25519":
        raise HarnessError("principal_algorithm_unsupported", "Only Ed25519 public-key verification is supported.", status_code=422)
    try:
        public_bytes = _b64u_decode(public_key, expected_lengths={32})
        Ed25519PublicKey.from_public_bytes(public_bytes)
    except ValueError:
        raise HarnessError("principal_public_key_invalid", "The synthetic principal public key is invalid.", status_code=422) from None
    names: list[str] = []
    for item in profiles:
        name = str(item or "").strip().casefold()
        if name not in names:
            names.append(name)
    if not 1 <= len(names) <= 7:
        raise HarnessError("principal_profiles_invalid", "Register at least one and no more than seven capability profiles.", status_code=422)
    for name in names:
        _profile_for_runtime(name)
        if name == "qualification-owner" and not qualification_owner_enabled():
            raise HarnessError(
                "qualification_owner_profile_disabled",
                "The exceptional Qualification Owner profile is not enabled.",
                status_code=403,
            )
    if HARNESS_FLEET_ROLE_PROFILE in names and names != [HARNESS_FLEET_ROLE_PROFILE]:
        raise HarnessError(
            "principal_profiles_invalid",
            "Fleet-role qualification must use its own single-purpose principal.",
            status_code=422,
        )
    target_device_id = (
        _configured_target_device_id(required=True)
        if HARNESS_FLEET_ROLE_PROFILE in names
        else ""
    )
    principal_class = _principal_class(names)
    ttl = max(60, min(int(expires_in_seconds), 7 * 24 * 60 * 60))
    now = _now()
    expires = now + timedelta(seconds=ttl)
    fingerprint = "sha256:" + hashlib.sha256(public_bytes).hexdigest()
    allowed_json = _canonical(names)
    with connection() as conn:
        with begin_immediate(conn) as tx:
            if tx.execute("SELECT 1 FROM synthetic_principals WHERE principal_id=?", (identifier,)).fetchone():
                raise HarnessError("principal_exists", "The synthetic principal identifier is already registered.", status_code=409)
            tx.execute(
                """INSERT INTO synthetic_principals(
                       principal_id,principal_type,principal_class,display_name,enabled,
                       environment_scope,target_scope,target_device_id,allowed_profiles_json,default_profile,
                       algorithm,public_key,public_key_fingerprint,created_at,expires_at
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    identifier, "synthetic_machine", principal_class, display, 1,
                    environment(), HARNESS_TARGET_SCOPE, target_device_id, allowed_json, names[0], "ed25519",
                    _b64u_encode(public_bytes), fingerprint, _iso(now), _iso(expires),
                ),
            )
            _insert_audit(
                tx, event_type="principal_registered", reason_code="principal_registered",
                principal_id=identifier, principal_class=principal_class,
                target_scope=HARNESS_TARGET_SCOPE, result="accepted",
                summary="Synthetic machine principal registered.",
            )
            row = tx.execute("SELECT * FROM synthetic_principals WHERE principal_id=?", (identifier,)).fetchone()
    return _safe_principal(dict(row))


def revoke_principal(principal_id: str, *, reason_code: str = "principal_revoked") -> dict[str, Any]:
    _require_enabled()
    identifier = _safe_principal_id(principal_id)
    apply_migrations()
    with connection() as conn:
        with begin_immediate(conn) as tx:
            row = tx.execute("SELECT * FROM synthetic_principals WHERE principal_id=?", (identifier,)).fetchone()
            if not row:
                raise HarnessError("principal_not_found", "The synthetic principal was not found.", status_code=404)
            now = _iso()
            tx.execute(
                "UPDATE synthetic_principals SET enabled=0,revoked_at=?,revoke_reason=? WHERE principal_id=?",
                (now, str(reason_code)[:80], identifier),
            )
            tx.execute(
                "UPDATE harness_sessions SET status='revoked',revoked_at=?,revoke_reason=? WHERE principal_id=? AND status='active'",
                (now, str(reason_code)[:80], identifier),
            )
            cancelled_runs = 0
            try:
                cancelled_runs = int(
                    tx.execute(
                        """UPDATE assurance_runs
                           SET cancel_requested=1,updated_at=?
                         WHERE principal_id=? AND status IN ('QUEUED','RUNNING')
                           AND cancel_requested=0""",
                        (now, identifier),
                    ).rowcount
                    or 0
                )
            except sqlite3.OperationalError:
                # The legacy harness can still be used against a database that
                # predates the optional assurance migration. Principal
                # revocation remains authoritative in that case.
                cancelled_runs = 0
            _insert_audit(
                tx, event_type="principal_revoked", reason_code=str(reason_code),
                principal_id=identifier, principal_class=str(row["principal_class"]),
                target_scope=str(row["target_scope"]), result="accepted",
                summary="Synthetic machine principal revoked.",
                )
            default_profile = str(row["default_profile"] or "").strip().casefold()
            if default_profile in HARNESS_BOOTSTRAP_PROFILES:
                _insert_audit(
                    tx,
                    event_type="bootstrap_principal_revoked",
                    reason_code=str(reason_code),
                    principal_id=identifier,
                    principal_class=str(row["principal_class"]),
                    target_scope=str(row["target_scope"]),
                    result="accepted",
                    summary="Bootstrap-created assurance principal revoked during bounded cleanup.",
                    correlation_id=identifier,
                )
            if cancelled_runs:
                _insert_audit(
                    tx,
                    event_type="assurance_runs_cancel_requested",
                    reason_code="principal_revoked",
                    principal_id=identifier,
                    principal_class=str(row["principal_class"]),
                    purpose=HARNESS_BOOTSTRAP_PURPOSES.get(default_profile, HARNESS_BOOTSTRAP_PURPOSE),
                    capability="security.assurance.cancel",
                    target_scope=str(row["target_scope"]),
                    result="accepted",
                    summary="Active assurance runs were marked for safe cancellation after principal revocation.",
                    correlation_id=identifier,
                )
            result = dict(row)
            result.update({"enabled": 0, "revoked_at": now, "revoke_reason": str(reason_code)[:80]})
    safe_result = _safe_principal(result)
    safe_result["active_assurance_runs_cancelled"] = cancelled_runs
    return safe_result


def revoke_authenticated_principal(
    auth_context: Mapping[str, Any],
    *,
    reason_code: str = "qualification_cleanup",
) -> dict[str, Any]:
    """Revoke only the currently authenticated assurance principal.

    Bootstrap-created principals must be cleanable without reintroducing the
    long-lived provisioning bearer token.  The caller is still required to
    hold the server-issued cleanup capability; this function only enforces the
    identity/profile binding and delegates the authoritative state transition
    to ``revoke_principal``.
    """
    harness = auth_context.get("harness") if isinstance(auth_context, Mapping) else None
    if not isinstance(harness, Mapping):
        raise HarnessError("harness_session_required", "A signed assurance session is required for principal cleanup.", status_code=401)
    profile_name = str(harness.get("profile") or "").strip().casefold()
    if (
        profile_name not in HARNESS_BOOTSTRAP_PROFILES
        or str(harness.get("purpose") or "") != _bootstrap_profile_purpose(profile_name)
        or str(harness.get("principal_class") or "") != "qualification"
        or str(harness.get("target_scope") or "") != HARNESS_TARGET_SCOPE
        or not bool(harness.get("qualification_environment"))
    ):
        raise HarnessError("harness_cleanup_binding_mismatch", "Only the bound assurance principal may perform this cleanup.", status_code=403)
    principal_id = _safe_principal_id(str(harness.get("principal_id") or ""))
    return revoke_principal(principal_id, reason_code=reason_code)


def issue_challenge(*, principal_id: str, purpose: str, profile: str, target_scope: str = HARNESS_TARGET_SCOPE, target_device_id: str | None = None, ttl_seconds: int | None = None) -> dict[str, Any]:
    _require_enabled()
    identifier = _safe_principal_id(principal_id)
    safe_purpose = _safe_purpose(purpose)
    safe_scope = _safe_scope(target_scope)
    profile_name = str(profile or "").strip().casefold()
    _profile_for_runtime(profile_name)
    if profile_name == "qualification-owner" and not qualification_owner_enabled():
        raise HarnessError("qualification_owner_profile_disabled", "The exceptional Qualification Owner profile is not enabled.", status_code=403)
    if profile_name == HARNESS_FLEET_ROLE_PROFILE and safe_purpose != HARNESS_FLEET_ROLE_PURPOSE:
        raise HarnessError("harness_purpose_mismatch", "Fleet-role qualification requires its bound purpose.", status_code=403)
    safe_target_device_id = _safe_target_device_id(target_device_id, profile=profile_name)
    ttl = _bounded_int("POCKETLAB_HARNESS_CHALLENGE_TTL_SECONDS", 120, 30, 300) if ttl_seconds is None else max(30, min(int(ttl_seconds), 300))
    now = _now()
    expires = now + timedelta(seconds=ttl)
    challenge_id = "hch-" + uuid.uuid4().hex
    nonce = _b64u_encode(secrets.token_bytes(32))
    payload = {
        "v": 1,
        "principal_id": identifier,
        "challenge_id": challenge_id,
        "nonce": nonce,
        "issued_at": _iso(now),
        "expires_at": _iso(expires),
        "purpose": safe_purpose,
        "profile": profile_name,
        "target_scope": safe_scope,
        "target_device_id": safe_target_device_id,
        "runtime_id": _runtime_id(),
    }
    signing_payload = _canonical(payload)
    with connection() as conn:
        with begin_immediate(conn) as tx:
            _cleanup_expired(tx, now=_iso(now))
            row = tx.execute("SELECT * FROM synthetic_principals WHERE principal_id=?", (identifier,)).fetchone()
            if not row:
                raise HarnessError("principal_not_found", "The synthetic principal was not found.", status_code=404)
            expires_at = _parse_iso(row["expires_at"])
            if not row["enabled"] or row["revoked_at"]:
                raise HarnessError("principal_revoked", "The synthetic principal is disabled or revoked.", status_code=403)
            if expires_at is None or expires_at <= now:
                raise HarnessError("principal_expired", "The synthetic principal has expired.", status_code=403)
            if (
                str(row["environment_scope"]) != environment()
                or str(row["target_scope"]) != safe_scope
                or str(row["target_device_id"] or "") != safe_target_device_id
            ):
                raise HarnessError("harness_environment_mismatch", "The synthetic principal is scoped to a different runtime.", status_code=403)
            try:
                allowed = json.loads(str(row["allowed_profiles_json"] or "[]"))
            except (TypeError, ValueError):
                allowed = []
            if profile_name not in allowed:
                raise HarnessError("harness_profile_not_allowed", "The requested profile is not allowed for this principal.", status_code=403)
            active = tx.execute(
                "SELECT COUNT(*) AS count FROM harness_challenges WHERE principal_id=? AND consumed_at IS NULL AND expires_at>?",
                (identifier, _iso(now)),
            ).fetchone()
            if int(active["count"] or 0) >= 8:
                raise HarnessError("harness_challenge_limit", "Too many active harness challenges exist for this principal.", status_code=429)
            tx.execute(
                """INSERT INTO harness_challenges(
                       challenge_id,principal_id,nonce_hash,signing_payload_hash,
                       issued_at,expires_at,purpose,requested_profile,target_scope,target_device_id,
                       runtime_id,created_at
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    challenge_id, identifier, _hash_opaque(nonce), _hash_opaque(signing_payload),
                    _iso(now), _iso(expires), safe_purpose, profile_name, safe_scope,
                    safe_target_device_id,
                    payload["runtime_id"], _iso(now),
                ),
            )
            _insert_audit(
                tx, event_type="challenge_issued", reason_code="challenge_issued",
                principal_id=identifier, principal_class=str(row["principal_class"]),
                purpose=safe_purpose, capability=profile_name, target_scope=safe_scope,
                target_device_id=safe_target_device_id,
                result="accepted", summary="Bounded synthetic-principal challenge issued.",
                correlation_id=challenge_id,
            )
    return {
        "challenge_id": challenge_id,
        "principal_id": identifier,
        "profile": profile_name,
        "purpose": safe_purpose,
        "target_scope": safe_scope,
        "target_device_id": safe_target_device_id,
        "runtime_id": payload["runtime_id"],
        "issued_at": payload["issued_at"],
        "expires_at": payload["expires_at"],
        "algorithm": "ed25519",
        "nonce": nonce,
        "signing_payload": signing_payload,
    }


def _session_context(row: Mapping[str, Any]) -> dict[str, Any]:
    try:
        capabilities = json.loads(str(row.get("capabilities_json") or "[]"))
    except (TypeError, ValueError):
        capabilities = []
    if not isinstance(capabilities, list):
        capabilities = []
    profile_name = str(row.get("capability_profile") or "")[:64]
    actor_type = "qualification" if profile_name == "qualification-owner" else (
        "maintenance" if str(row.get("principal_class") or "") == "maintenance" else "synthetic_machine"
    )
    owner = profile_name in {HARNESS_UI_PERFORMANCE_PROFILE, HARNESS_FLEET_ROLE_PROFILE}
    assurance = []
    if owner:
        assurance = [{
            "purpose": "policy.rules.activate",
            "credential_id": "harness-session-step-up",
            "satisfied_at": str(row.get("started_at") or "")[:40],
            "expires_at": str(row.get("expires_at") or "")[:40],
        }]
    harness = {
        "enabled": True,
        "session_id": str(row.get("harness_session_id") or "")[:100],
        "principal_id": str(row.get("principal_id") or "")[:80],
        "principal_class": str(row.get("principal_class") or "")[:40],
        "profile": profile_name,
        "purpose": str(row.get("purpose") or "")[:80],
        "capabilities": [str(item)[:120] for item in capabilities[:64]],
        "target_scope": str(row.get("target_scope") or "")[:64],
        "target_device_id": str(row.get("target_device_id") or "")[:128],
        "runtime_id": str(row.get("runtime_id") or "")[:64],
        "destructive_allowed": bool(row.get("destructive_allowed")),
        "qualification_environment": environment() == HARNESS_RUNTIME_ENVIRONMENT,
    }
    return {
        "actor": {
            "identity_id": str(row.get("principal_id") or "")[:80],
            "type": actor_type,
            "display_name": str(row.get("display_name") or "Synthetic machine")[:120],
        },
        "session": {
            "authenticated": True,
            "auth_method": HARNESS_AUTH_METHOD,
            "harness_session_id": harness["session_id"],
            "assurance": assurance,
        },
        "auth_method": HARNESS_AUTH_METHOD,
        "authorization": {
            "role": "Owner" if owner else None,
            "owner_authority": owner,
            "membership_active": False,
            "identity_class": "synthetic_machine",
            "enterprise_enabled": False,
            "authorization_version": 1,
            "principal_class": harness["principal_class"],
        },
        "harness": harness,
    }


def _cleanup_browser_bridges(now: datetime | None = None) -> None:
    current = now or _now()
    with _BOOTSTRAP_LOCK:
        for token_hash, bridge in list(_BROWSER_BRIDGES.items()):
            expires = _parse_iso(bridge.expires_at)
            if expires is None or expires <= current:
                _BROWSER_BRIDGES.pop(token_hash, None)


def create_browser_bridge(
    auth_context: Mapping[str, Any], *, ttl_seconds: int = 5 * 60
) -> dict[str, Any]:
    """Mint a short-lived browser projection from a verified UI qualification session."""
    harness = auth_context.get("harness") if isinstance(auth_context, Mapping) else None
    if not isinstance(harness, Mapping):
        raise HarnessError(
            "harness_session_required",
            "A signed qualification session is required for the browser bridge.",
            status_code=401,
        )
    profile_name = str(harness.get("profile") or "").strip().casefold()
    if (
        profile_name != HARNESS_UI_PERFORMANCE_PROFILE
        or str(harness.get("purpose") or "") != HARNESS_UI_PERFORMANCE_PURPOSE
        or str(harness.get("target_scope") or "") != HARNESS_TARGET_SCOPE
        or str(harness.get("runtime_id") or "") != _runtime_id()
        or not bool(harness.get("qualification_environment"))
        or bool(harness.get("destructive_allowed"))
    ):
        raise HarnessError(
            "browser_bridge_binding_mismatch",
            "Only the non-destructive UI-performance qualification session may create a browser bridge.",
            status_code=403,
        )
    session_id = str(harness.get("session_id") or "").strip()
    principal_id = _safe_principal_id(str(harness.get("principal_id") or ""))
    now = _now()
    with connection() as conn:
        row = conn.execute(
            "SELECT s.*,p.display_name FROM harness_sessions s JOIN synthetic_principals p ON p.principal_id=s.principal_id WHERE s.harness_session_id=?",
            (session_id,),
        ).fetchone()
    if not row or str(row["principal_id"]) != principal_id or str(row["status"]) != "active":
        raise HarnessError("harness_session_revoked", "The qualification session is no longer active.", status_code=401)
    session_expires = _parse_iso(str(row["expires_at"] or ""))
    if session_expires is None or session_expires <= now:
        raise HarnessError("harness_session_expired", "The qualification session has expired.", status_code=401)
    bridge_expires = min(session_expires, now + timedelta(seconds=max(30, min(int(ttl_seconds), 5 * 60))))
    token = secrets.token_urlsafe(32)
    token_hash = _hash_opaque(token)
    bridge = _BrowserBridge(
        token_hash=token_hash,
        session_id=session_id,
        principal_id=principal_id,
        profile=profile_name,
        purpose=HARNESS_UI_PERFORMANCE_PURPOSE,
        target_scope=HARNESS_TARGET_SCOPE,
        runtime_id=_runtime_id(),
        issued_at=_iso(now),
        expires_at=_iso(bridge_expires),
    )
    with _BOOTSTRAP_LOCK:
        _cleanup_browser_bridges(now)
        _BROWSER_BRIDGES[token_hash] = bridge
    with connection() as conn, begin_immediate(conn) as tx:
        _insert_audit(
            tx,
            event_type="browser_bridge_created",
            reason_code="browser_bridge_created",
            principal_id=principal_id,
            principal_class="qualification",
            harness_session_id=session_id,
            purpose=bridge.purpose,
            capability="qualification.read",
            target_scope=bridge.target_scope,
            result="accepted",
            summary="A short-lived non-destructive browser qualification bridge was created.",
            correlation_id=session_id,
        )
    return {
        "browser_bridge": {
            "profile": bridge.profile,
            "purpose": bridge.purpose,
            "target_scope": bridge.target_scope,
            "runtime_id": bridge.runtime_id,
            "issued_at": bridge.issued_at,
            "expires_at": bridge.expires_at,
            "sanitized": True,
        },
        "browser_bridge_token": token,
        "sanitized": True,
    }


def authenticate_browser_bridge(request: Any) -> dict[str, Any]:
    """Resolve only the backend-issued bridge header for the physical browser."""
    if not harness_enabled() or environment() != HARNESS_RUNTIME_ENVIRONMENT:
        raise HarnessError("harness_disabled", "The synthetic qualification harness is not enabled on this runtime.", status_code=401)
    if request.headers.get("x-role", "").strip() or request.headers.get("authorization", "").strip() or request.headers.get("x-pocket-lab-token", "").strip() or request.headers.get("cookie", "").strip():
        raise HarnessError("browser_bridge_mixed_auth", "The browser qualification bridge cannot be combined with human or service credentials.", status_code=403)
    if harness_headers_present(request):
        raise HarnessError("browser_bridge_mixed_auth", "The browser qualification bridge cannot be combined with a direct harness header.", status_code=403)
    token = str(request.headers.get(HARNESS_BROWSER_BRIDGE_HEADER, "")).strip()
    if len(token) < 32 or len(token) > 128:
        raise HarnessError("browser_bridge_invalid", "The browser qualification bridge is invalid or expired.", status_code=401)
    now = _now()
    token_hash = _hash_opaque(token)
    with _BOOTSTRAP_LOCK:
        _cleanup_browser_bridges(now)
        bridge = _BROWSER_BRIDGES.get(token_hash)
    if bridge is None or bridge.runtime_id != _runtime_id():
        raise HarnessError("browser_bridge_invalid", "The browser qualification bridge is invalid or expired.", status_code=401)
    expires = _parse_iso(bridge.expires_at)
    if expires is None or expires <= now:
        raise HarnessError("browser_bridge_expired", "The browser qualification bridge is expired.", status_code=401)
    with connection() as conn:
        row = conn.execute(
            "SELECT s.*,p.display_name FROM harness_sessions s JOIN synthetic_principals p ON p.principal_id=s.principal_id WHERE s.harness_session_id=?",
            (bridge.session_id,),
        ).fetchone()
    if (
        not row
        or str(row["principal_id"]) != bridge.principal_id
        or str(row["capability_profile"]) != bridge.profile
        or str(row["purpose"]) != bridge.purpose
        or str(row["target_scope"]) != bridge.target_scope
        or str(row["runtime_id"]) != bridge.runtime_id
        or str(row["status"]) != "active"
    ):
        raise HarnessError("browser_bridge_revoked", "The qualification session behind the browser bridge is no longer active.", status_code=401)
    session_expires = _parse_iso(str(row["expires_at"] or ""))
    if session_expires is None or session_expires <= now:
        raise HarnessError("browser_bridge_revoked", "The qualification session behind the browser bridge is no longer active.", status_code=401)
    return _session_context(dict(row))


def _safe_session(row: Mapping[str, Any]) -> dict[str, Any]:
    try:
        capabilities = json.loads(str(row.get("capabilities_json") or "[]"))
    except (TypeError, ValueError):
        capabilities = []
    if not isinstance(capabilities, list):
        capabilities = []
    return {
        "harness_session_id": str(row.get("harness_session_id") or "")[:100],
        "principal_id": str(row.get("principal_id") or "")[:80],
        "principal_class": str(row.get("principal_class") or "")[:40],
        "purpose": str(row.get("purpose") or "")[:80],
        "capability_profile": str(row.get("capability_profile") or "")[:64],
        "capabilities": [str(item)[:120] for item in capabilities[:64]],
        "target_scope": str(row.get("target_scope") or "")[:64],
        "target_device_id": str(row.get("target_device_id") or "")[:128],
        "started_at": row.get("started_at"),
        "expires_at": row.get("expires_at"),
        "last_used_at": row.get("last_used_at"),
        "destructive_allowed": bool(row.get("destructive_allowed")),
        "status": str(row.get("status") or "")[:20],
        "revoked_at": row.get("revoked_at"),
        "revoke_reason": str(row.get("revoke_reason") or "")[:80],
        "correlation_id": str(row.get("harness_session_id") or "")[:100],
    }


def create_session(
    *,
    challenge_id: str,
    signing_payload: str,
    signature: str,
    principal_id: str | None = None,
    profile: str | None = None,
    ttl_seconds: int | None = None,
) -> dict[str, Any]:
    _require_enabled()
    safe_challenge_id = str(challenge_id or "").strip()
    if not re.fullmatch(r"^hch-[0-9a-f]{32}$", safe_challenge_id):
        raise HarnessError("challenge_invalid", "The harness challenge is invalid.", status_code=401)
    raw_payload = str(signing_payload or "")
    if len(raw_payload) > 4096:
        raise HarnessError("challenge_invalid", "The harness challenge is invalid.", status_code=401)
    try:
        parsed = json.loads(raw_payload)
        if not isinstance(parsed, dict) or _canonical(parsed) != raw_payload:
            raise ValueError
        signature_bytes = _b64u_decode(signature, expected_lengths={64})
    except (TypeError, ValueError, json.JSONDecodeError):
        raise HarnessError("signature_invalid", "The synthetic-principal signature could not be verified.", status_code=401) from None
    expected_keys = {
        "v", "principal_id", "challenge_id", "nonce", "issued_at", "expires_at",
        "purpose", "profile", "target_scope", "target_device_id", "runtime_id",
    }
    if set(parsed) != expected_keys or parsed.get("challenge_id") != safe_challenge_id:
        raise HarnessError("challenge_context_mismatch", "The signed challenge context does not match the issued challenge.", status_code=401)
    if principal_id is not None and str(principal_id).strip().casefold() != str(parsed.get("principal_id") or ""):
        raise HarnessError("challenge_principal_mismatch", "The signed challenge belongs to a different principal.", status_code=401)
    if profile is not None and str(profile).strip().casefold() != str(parsed.get("profile") or ""):
        raise HarnessError("challenge_profile_mismatch", "The signed challenge belongs to a different capability profile.", status_code=401)
    identifier = _safe_principal_id(str(parsed.get("principal_id") or ""))
    profile_name = str(parsed.get("profile") or "").strip().casefold()
    safe_purpose = _safe_purpose(str(parsed.get("purpose") or ""))
    safe_scope = _safe_scope(str(parsed.get("target_scope") or ""))
    safe_target_device_id = _safe_target_device_id(
        str(parsed.get("target_device_id") or ""),
        profile=profile_name,
    )
    now = _now()
    try:
        issued = _parse_iso(str(parsed.get("issued_at") or ""))
        expires = _parse_iso(str(parsed.get("expires_at") or ""))
        if issued is None or expires is None or issued > now or expires <= now or expires - issued > timedelta(minutes=5):
            raise ValueError
    except ValueError:
        raise HarnessError("challenge_expired", "The harness challenge is expired or invalid.", status_code=401) from None
    if str(parsed.get("runtime_id") or "") != _runtime_id():
        raise HarnessError("harness_runtime_mismatch", "The harness challenge belongs to a different runtime.", status_code=401)
    _profile_for_runtime(profile_name)
    if profile_name == "qualification-owner" and not qualification_owner_enabled():
        raise HarnessError("qualification_owner_profile_disabled", "The exceptional Qualification Owner profile is not enabled.", status_code=403)
    nonce = str(parsed.get("nonce") or "")
    try:
        _b64u_decode(nonce, expected_lengths={32})
    except ValueError:
        raise HarnessError("challenge_invalid", "The harness challenge is invalid.", status_code=401) from None
    token = secrets.token_urlsafe(32)
    token_hash = _hash_opaque(token)
    session_id = "hs-" + uuid.uuid4().hex
    session_ttl = _bounded_int("POCKETLAB_HARNESS_SESSION_TTL_SECONDS", 20 * 60, 60, 60 * 60) if ttl_seconds is None else max(60, min(int(ttl_seconds), 60 * 60))
    session_expires = min(now + timedelta(seconds=session_ttl), expires + timedelta(seconds=session_ttl))
    profile_data = PROFILE_DATA[profile_name]
    capabilities = list(profile_data["capabilities"])
    destructive_allowed = bool(
        destructive_enabled()
        and profile_data["destructive_capabilities"]
        and environment() == HARNESS_RUNTIME_ENVIRONMENT
    )
    authentication_failure: HarnessError | None = None
    with connection() as conn:
        with begin_immediate(conn) as tx:
            _cleanup_expired(tx, now=_iso(now))
            challenge = tx.execute("SELECT * FROM harness_challenges WHERE challenge_id=?", (safe_challenge_id,)).fetchone()
            principal = tx.execute("SELECT * FROM synthetic_principals WHERE principal_id=?", (identifier,)).fetchone()
            if not challenge or not principal:
                raise HarnessError("challenge_not_found", "The harness challenge is no longer available.", status_code=401)
            if challenge["consumed_at"] is not None:
                raise HarnessError("challenge_replayed", "The harness challenge has already been consumed.", status_code=401)
            if str(challenge["principal_id"]) != identifier or str(challenge["requested_profile"]) != profile_name or str(challenge["purpose"]) != safe_purpose or str(challenge["target_scope"]) != safe_scope or str(challenge["target_device_id"] or "") != safe_target_device_id:
                raise HarnessError("challenge_context_mismatch", "The signed challenge context does not match the issued challenge.", status_code=401)
            if str(challenge["runtime_id"]) != str(parsed.get("runtime_id")) or str(challenge["signing_payload_hash"]) != _hash_opaque(raw_payload) or str(challenge["nonce_hash"]) != _hash_opaque(nonce):
                raise HarnessError("challenge_context_mismatch", "The signed challenge context does not match the issued challenge.", status_code=401)
            challenge_expires = _parse_iso(str(challenge["expires_at"]))
            if challenge_expires is None or challenge_expires <= now:
                raise HarnessError("challenge_expired", "The harness challenge is expired or invalid.", status_code=401)
            principal_expiry = _parse_iso(str(principal["expires_at"]))
            if not principal["enabled"] or principal["revoked_at"]:
                raise HarnessError("principal_revoked", "The synthetic principal is disabled or revoked.", status_code=403)
            if principal_expiry is None or principal_expiry <= now:
                raise HarnessError("principal_expired", "The synthetic principal has expired.", status_code=403)
            try:
                Ed25519PublicKey.from_public_bytes(_b64u_decode(str(principal["public_key"]), expected_lengths={32})).verify(signature_bytes, raw_payload.encode("utf-8"))
            except (InvalidSignature, ValueError, TypeError):
                attempts = int(challenge["failed_attempts"] or 0) + 1
                tx.execute(
                    "UPDATE harness_challenges SET failed_attempts=?,consumed_at=CASE WHEN ? >= 5 THEN ? ELSE consumed_at END WHERE challenge_id=?",
                    (attempts, attempts, _iso(now), safe_challenge_id),
                )
                _insert_audit(
                    tx, event_type="authentication_rejected", reason_code="signature_invalid",
                    principal_id=identifier, principal_class=str(principal["principal_class"]),
                    purpose=safe_purpose, capability=profile_name, target_scope=safe_scope,
                    result="rejected", summary="Synthetic-principal signature rejected.",
                    correlation_id=safe_challenge_id,
                )
                authentication_failure = HarnessError(
                    "signature_invalid",
                    "The synthetic-principal signature could not be verified.",
                    status_code=401,
                )
            if authentication_failure is None:
                active_principal = tx.execute(
                    "SELECT COUNT(*) AS count FROM harness_sessions WHERE principal_id=? AND status='active'",
                    (identifier,),
                ).fetchone()
                if int(active_principal["count"] or 0) >= 3:
                    raise HarnessError("harness_session_limit", "This principal has reached its active harness-session limit.", status_code=429)
                active_global = tx.execute("SELECT COUNT(*) AS count FROM harness_sessions WHERE status='active'").fetchone()
                if int(active_global["count"] or 0) >= 8:
                    raise HarnessError("harness_global_session_limit", "The qualification runtime has reached its active session limit.", status_code=429)
                if destructive_allowed and tx.execute("SELECT 1 FROM harness_sessions WHERE status='active' AND destructive_allowed=1 LIMIT 1").fetchone():
                    raise HarnessError("harness_destructive_session_limit", "Only one destructive qualification session may be active at a time.", status_code=429)
                tx.execute("UPDATE harness_challenges SET consumed_at=? WHERE challenge_id=?", (_iso(now), safe_challenge_id))
                tx.execute(
                    """INSERT INTO harness_sessions(
                           harness_session_id,principal_id,principal_class,purpose,
                           capability_profile,capabilities_json,target_scope,target_device_id,runtime_id,
                           token_hash,started_at,expires_at,last_used_at,destructive_allowed,status
                       ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        session_id, identifier, str(principal["principal_class"]), safe_purpose,
                        profile_name, _canonical(capabilities), safe_scope, safe_target_device_id, str(parsed["runtime_id"]),
                        token_hash, _iso(now), _iso(session_expires), _iso(now),
                        1 if destructive_allowed else 0, "active",
                    ),
                )
                tx.execute("UPDATE synthetic_principals SET last_used_at=? WHERE principal_id=?", (_iso(now), identifier))
                _insert_audit(
                    tx, event_type="authentication_succeeded", reason_code="signature_verified",
                    principal_id=identifier, principal_class=str(principal["principal_class"]),
                    harness_session_id=session_id, purpose=safe_purpose, capability=profile_name,
                    target_scope=safe_scope, target_device_id=safe_target_device_id,
                    result="accepted", summary="Synthetic-principal challenge verified.",
                    correlation_id=session_id,
                )
                _insert_audit(
                    tx, event_type="session_created", reason_code="session_created",
                    principal_id=identifier, principal_class=str(principal["principal_class"]),
                    harness_session_id=session_id, purpose=safe_purpose, capability=profile_name,
                    target_scope=safe_scope, target_device_id=safe_target_device_id,
                    result="accepted", summary="Short-lived harness session created.",
                    correlation_id=session_id,
                )
                row = tx.execute(
                    """SELECT s.*,p.display_name FROM harness_sessions s
                       JOIN synthetic_principals p ON p.principal_id=s.principal_id
                       WHERE s.harness_session_id=?""",
                    (session_id,),
                ).fetchone()
    if authentication_failure is not None:
        raise authentication_failure
    return {"session": _safe_session(dict(row)), "session_token": token}


def _load_session(token: str, *, expected_session_id: str | None = None, mutate_expiry: bool = True) -> Mapping[str, Any]:
    _require_enabled()
    raw = str(token or "").strip()
    if not raw or len(raw) > 512:
        raise HarnessError("harness_session_invalid", "The harness session proof is invalid or expired.", status_code=401)
    token_hash = _hash_opaque(raw)
    apply_migrations()
    expiry_failure: HarnessError | None = None
    result: dict[str, Any] | None = None
    with connection() as conn:
        with begin_immediate(conn) as tx:
            row = tx.execute(
                """SELECT s.*,p.display_name,p.enabled AS principal_enabled,p.revoked_at AS principal_revoked_at,p.expires_at AS principal_expires_at
                   FROM harness_sessions s JOIN synthetic_principals p ON p.principal_id=s.principal_id
                   WHERE s.token_hash=? LIMIT 1""",
                (token_hash,),
            ).fetchone()
            if not row or (expected_session_id and str(row["harness_session_id"]) != str(expected_session_id)):
                raise HarnessError("harness_session_invalid", "The harness session proof is invalid or expired.", status_code=401)
            now = _now()
            if str(row["status"]) != "active":
                raise HarnessError("harness_session_revoked", "The harness session is no longer active.", status_code=401)
            session_expiry = _parse_iso(str(row["expires_at"]))
            if session_expiry is None or session_expiry <= now:
                if mutate_expiry:
                    tx.execute("UPDATE harness_sessions SET status='expired',revoke_reason='session_expired' WHERE harness_session_id=?", (row["harness_session_id"],))
                    _insert_audit(
                        tx, event_type="session_expired", reason_code="session_expired",
                        principal_id=str(row["principal_id"]), principal_class=str(row["principal_class"]),
                        harness_session_id=str(row["harness_session_id"]), purpose=str(row["purpose"]),
                        capability=str(row["capability_profile"]), target_scope=str(row["target_scope"]),
                        result="rejected", summary="Expired harness session rejected.",
                        correlation_id=str(row["harness_session_id"]),
                    )
                expiry_failure = HarnessError("harness_session_expired", "The harness session is expired.", status_code=401)
            else:
                principal_expiry = _parse_iso(str(row["principal_expires_at"]))
                if not row["principal_enabled"] or row["principal_revoked_at"]:
                    raise HarnessError("principal_revoked", "The synthetic principal is disabled or revoked.", status_code=401)
                if principal_expiry is None or principal_expiry <= now:
                    raise HarnessError("principal_expired", "The synthetic principal has expired.", status_code=401)
                if mutate_expiry:
                    tx.execute("UPDATE harness_sessions SET last_used_at=? WHERE harness_session_id=?", (_iso(now), row["harness_session_id"]))
                result = dict(row)
    if expiry_failure is not None:
        raise expiry_failure
    if result is None:
        raise HarnessError("harness_session_invalid", "The harness session proof is invalid or expired.", status_code=401)
    return result


def authenticate_request(request: Any) -> dict[str, Any]:
    if not is_direct_local_request(request):
        raise HarnessError("harness_transport_rejected", "Synthetic harness proof is accepted only over direct loopback transport.", status_code=401)
    if not harness_enabled() or environment() != HARNESS_RUNTIME_ENVIRONMENT:
        raise HarnessError("harness_disabled", "The synthetic qualification harness is not enabled on this runtime.", status_code=401)
    if request.headers.get("x-role", "").strip():
        raise HarnessError("harness_role_field_rejected", "Synthetic harness requests cannot select a human role.", status_code=403)
    allowed = {HARNESS_SESSION_HEADER}
    supplied_harness = {str(name).casefold() for name in request.headers.keys() if str(name).casefold().startswith("x-pocket-lab-harness-")}
    if supplied_harness - allowed:
        raise HarnessError("harness_proof_fields_rejected", "Synthetic harness authority is derived only from its verified session proof.", status_code=403)
    row = _load_session(request.headers.get(HARNESS_SESSION_HEADER, ""))
    return _session_context(row)


def session_status(*, token: str, session_id: str) -> dict[str, Any]:
    return _safe_session(_load_session(token, expected_session_id=session_id))


def revoke_session(*, token: str, session_id: str, reason_code: str = "session_revoked") -> dict[str, Any]:
    _load_session(token, expected_session_id=session_id)
    apply_migrations()
    with connection() as conn:
        with begin_immediate(conn) as tx:
            current = tx.execute("SELECT * FROM harness_sessions WHERE harness_session_id=?", (session_id,)).fetchone()
            if not current:
                raise HarnessError("harness_session_not_found", "The harness session was not found.", status_code=404)
            if str(current["status"]) == "active":
                now = _iso()
                tx.execute(
                    "UPDATE harness_sessions SET status='revoked',revoked_at=?,revoke_reason=? WHERE harness_session_id=?",
                    (now, str(reason_code)[:80], session_id),
                )
                _insert_audit(
                    tx, event_type="session_revoked", reason_code=str(reason_code),
                    principal_id=str(current["principal_id"]), principal_class=str(current["principal_class"]),
                    harness_session_id=session_id, purpose=str(current["purpose"]),
                    capability=str(current["capability_profile"]), target_scope=str(current["target_scope"]),
                    result="accepted", summary="Harness session revoked.", correlation_id=session_id,
                )
            result = dict(current)
            result["status"] = "revoked"
            result["revoke_reason"] = str(reason_code)[:80]
    return _safe_session(result)


def enforce_capability(
    auth_context: Mapping[str, Any],
    *,
    action_id: str,
    target_type: str,
    target_id: str,
    destructive: bool | None = None,
    operation_id: str | None = None,
) -> None:
    harness = auth_context.get("harness") if isinstance(auth_context, Mapping) else None
    if not isinstance(harness, Mapping):
        return
    capability = _ACTION_CAPABILITY.get(str(action_id or "").strip())
    principal_id = str(harness.get("principal_id") or "")[:80]
    session_id = str(harness.get("session_id") or "")[:100]
    target_scope = str(harness.get("target_scope") or "")[:64]
    target_device_id = str(harness.get("target_device_id") or "")[:128]
    profile_name = str(harness.get("profile") or "").strip().casefold()
    denied: tuple[str, str] | None = None
    if not bool(harness.get("qualification_environment")) or not bool(harness.get("enabled")):
        denied = ("harness_disabled", "The synthetic harness is not active for this operation.")
    elif target_scope != HARNESS_TARGET_SCOPE:
        denied = ("harness_target_mismatch", "The synthetic session is not scoped to the local server host.")
    elif capability is None:
        denied = ("harness_action_unregistered", "The requested action has no registered harness capability.")
    elif capability not in set(harness.get("capabilities") or []):
        denied = ("harness_capability_denied", "The synthetic principal is not authorized for this capability.")
    elif str(action_id or "") in {"device.roles.change", "device.capabilities.read", "qualification.device.enroll"}:
        if (
            profile_name != HARNESS_FLEET_ROLE_PROFILE
            or str(target_type or "") != "device"
            or not target_device_id
            or str(target_id or "") in {"server", "server-host", "local-server", "pocketlab-server"}
            or str(target_id or "") != target_device_id
        ):
            denied = ("harness_target_mismatch", "The fleet qualification session is bound to one non-server device target.")
    elif str(target_type or "") == "device" and str(target_id or "") not in {"server", "server-host", "local-server", "pocketlab-server"}:
        denied = ("harness_target_mismatch", "This harness scope does not include secondary device targets.")
    is_destructive = bool(destructive) if destructive is not None else str(action_id or "") in _DESTRUCTIVE_ACTIONS
    if denied is None and is_destructive and not bool(harness.get("destructive_allowed")):
        denied = ("destructive_harness_disabled", "Destructive harness admission requires the independent destructive gate.")
    if denied:
        reason, message = denied
        with connection() as conn:
            with begin_immediate(conn) as tx:
                _insert_audit(
                    tx, event_type="capability_denied", reason_code=reason,
                    principal_id=principal_id, principal_class=str(harness.get("principal_class") or ""),
                    harness_session_id=session_id, purpose=str(harness.get("purpose") or ""),
                    capability=capability or str(action_id or "")[:120], target_scope=target_scope,
                    target_device_id=target_device_id,
                    operation_id=operation_id, result="rejected", summary=message,
                    correlation_id=session_id or None,
                )
        raise HarnessError(reason, message, status_code=403)
    if is_destructive:
        with connection() as conn:
            with begin_immediate(conn) as tx:
                _insert_audit(
                    tx, event_type="destructive_operation_admitted", reason_code="destructive_admitted",
                    principal_id=principal_id, principal_class=str(harness.get("principal_class") or ""),
                    harness_session_id=session_id, purpose=str(harness.get("purpose") or ""),
                    capability=capability, target_scope=target_scope, target_device_id=target_device_id,
                    operation_id=operation_id,
                    result="accepted", summary="Destructive operation passed the harness gate; normal operation safeguards still apply.",
                    correlation_id=session_id or None,
                )


def _safe_recovery_identifier(value: str, *, label: str) -> str:
    result = str(value or "").strip()
    if not re.fullmatch(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,119}$", result):
        raise HarnessError(
            "recovery_binding_invalid",
            f"The recovery {label} is invalid.",
            status_code=422,
        )
    return result


def _safe_recovery_receipt(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "receipt_id": str(row.get("receipt_id") or "")[:120],
        "principal_id": str(row.get("principal_id") or "")[:80],
        "harness_session_id": str(row.get("harness_session_id") or "")[:100],
        "action_id": str(row.get("action_id") or "")[:80],
        "backup_id": str(row.get("backup_id") or "")[:120],
        "preview_id": str(row.get("preview_id") or "")[:120],
        "target_schema": int(row.get("target_schema") or 0),
        "target_runtime_sha": str(row.get("target_runtime_sha") or "")[:40],
        "issued_runtime_id": str(row.get("issued_runtime_id") or "")[:64],
        "issued_runtime_revision": str(row.get("issued_runtime_revision") or "")[:40],
        "issued_at": row.get("issued_at"),
        "expires_at": row.get("expires_at"),
        "consumed_at": row.get("consumed_at"),
        "status": str(row.get("status") or "")[:16],
        "sanitized": True,
    }


def issue_recovery_receipt(
    auth_context: Mapping[str, Any],
    *,
    backup_id: str,
    preview_id: str,
    target_schema: int,
    confirm: bool,
) -> dict[str, Any]:
    """Issue a one-use, runtime- and artifact-bound offline promotion receipt."""
    _require_enabled()
    harness = auth_context.get("harness") if isinstance(auth_context, Mapping) else None
    if not isinstance(harness, Mapping):
        raise HarnessError("harness_session_required", "A signed recovery qualification session is required.", status_code=401)
    if (
        str(harness.get("profile") or "").strip().casefold() != HARNESS_RECOVERY_PROFILE
        or str(harness.get("purpose") or "").strip().casefold() != HARNESS_RECOVERY_PURPOSE
        or str(harness.get("target_scope") or "") != HARNESS_TARGET_SCOPE
        or str(harness.get("target_device_id") or "")
        or str(harness.get("principal_class") or "") != "qualification"
        or not bool(harness.get("qualification_environment"))
        or bool(harness.get("destructive_allowed"))
    ):
        raise HarnessError("recovery_binding_mismatch", "Only the narrow recovery qualification session may issue this receipt.", status_code=403)
    if not confirm:
        raise HarnessError("recovery_confirmation_required", "Explicit recovery receipt confirmation is required.", status_code=400)
    safe_backup_id = _safe_recovery_identifier(backup_id, label="backup id")
    safe_preview_id = _safe_recovery_identifier(preview_id, label="preview id")
    try:
        expected_schema = int(target_schema)
    except (TypeError, ValueError):
        expected_schema = 0
    target_sha, configured_schema = _configured_recovery_target()
    if expected_schema != configured_schema:
        raise HarnessError("recovery_target_schema_mismatch", "The receipt target schema does not match the operator binding.", status_code=403)

    from . import lite_database_recovery

    try:
        backup = lite_database_recovery.verify_database_backup(safe_backup_id)
    except Exception as exc:
        raise HarnessError("recovery_backup_unverified", "The selected recovery backup could not be verified.", status_code=409) from exc
    if str(backup.get("backup_id") or "") != safe_backup_id or str(backup.get("status") or "") != "verified":
        raise HarnessError("recovery_backup_unverified", "The selected recovery backup is not verified.", status_code=409)
    if int(backup.get("schema_version") or 0) > expected_schema:
        raise HarnessError("recovery_backup_newer_than_target", "The selected recovery backup is newer than the target runtime schema.", status_code=409)
    preview = lite_database_recovery.get_database_restore_preview(safe_preview_id)
    if not isinstance(preview, dict) or str(preview.get("backup_id") or "") != safe_backup_id:
        raise HarnessError("recovery_preview_mismatch", "The restore preview is not bound to the selected backup.", status_code=409)
    if preview.get("status") != "ready" or preview.get("restore_allowed") is not True:
        raise HarnessError("recovery_preview_blocked", "The selected restore preview is not ready for the offline handoff.", status_code=409)
    if int(preview.get("schema_version") or 0) != int(backup.get("schema_version") or 0):
        raise HarnessError("recovery_preview_mismatch", "The restore preview schema does not match the verified backup.", status_code=409)

    now = _now()
    expires = now + timedelta(
        seconds=_bounded_int(
            "POCKETLAB_HARNESS_RECOVERY_RECEIPT_TTL_SECONDS",
            HARNESS_RECOVERY_RECEIPT_TTL_SECONDS,
            60,
            10 * 60,
        )
    )
    token = secrets.token_urlsafe(40)
    receipt = {
        "receipt_id": "hrr-" + uuid.uuid4().hex,
        "token_hash": _hash_opaque(token),
        "principal_id": str(harness.get("principal_id") or "")[:80],
        "harness_session_id": str(harness.get("session_id") or "")[:100],
        "action_id": "recovery.authorize",
        "backup_id": safe_backup_id,
        "preview_id": safe_preview_id,
        "target_schema": expected_schema,
        "target_runtime_sha": target_sha,
        "issued_runtime_id": str(harness.get("runtime_id") or "")[:64],
        "issued_runtime_revision": _runtime_revision(),
        "issued_at": _iso(now),
        "expires_at": _iso(expires),
        "status": "issued",
    }
    apply_migrations()
    with connection() as conn, begin_immediate(conn) as tx:
        tx.execute(
            """INSERT INTO harness_recovery_receipts(
                   receipt_id,token_hash,principal_id,harness_session_id,action_id,
                   backup_id,preview_id,target_schema,target_runtime_sha,
                   issued_runtime_id,issued_runtime_revision,issued_at,expires_at
               ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                receipt["receipt_id"],
                receipt["token_hash"],
                receipt["principal_id"],
                receipt["harness_session_id"],
                receipt["action_id"],
                receipt["backup_id"],
                receipt["preview_id"],
                receipt["target_schema"],
                receipt["target_runtime_sha"],
                receipt["issued_runtime_id"],
                receipt["issued_runtime_revision"],
                receipt["issued_at"],
                receipt["expires_at"],
            ),
        )
        _insert_audit(
            tx,
            event_type="recovery_receipt_issued",
            reason_code="recovery_receipt_issued",
            principal_id=receipt["principal_id"],
            principal_class="qualification",
            harness_session_id=receipt["harness_session_id"],
            purpose=HARNESS_RECOVERY_PURPOSE,
            capability="recovery.authorize",
            target_scope=HARNESS_TARGET_SCOPE,
            operation_id=receipt["receipt_id"],
            result="accepted",
            summary="One-use recovery promotion receipt issued for one verified backup and preview.",
            correlation_id=receipt["receipt_id"],
        )
    safe = _safe_recovery_receipt(receipt)
    return {"receipt": safe, "receipt_token": token, "sanitized": True}


def inspect_recovery_receipt(receipt_token: str) -> dict[str, Any]:
    """Read and validate a receipt before the destructive handoff boundary."""
    _require_enabled()
    raw = str(receipt_token or "").strip()
    if not 32 <= len(raw) <= 256:
        raise HarnessError("recovery_receipt_invalid", "The recovery receipt is invalid or expired.", status_code=401)
    apply_migrations()
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM harness_recovery_receipts WHERE token_hash=? LIMIT 1",
            (_hash_opaque(raw),),
        ).fetchone()
    if not row:
        raise HarnessError("recovery_receipt_invalid", "The recovery receipt is invalid or expired.", status_code=401)
    result = dict(row)
    if str(result.get("status") or "") != "issued":
        raise HarnessError("recovery_receipt_replayed", "The recovery receipt has already been consumed or revoked.", status_code=401)
    expiry = _parse_iso(str(result.get("expires_at") or ""))
    if expiry is None or expiry <= _now():
        with connection() as conn, begin_immediate(conn) as tx:
            tx.execute("UPDATE harness_recovery_receipts SET status='expired' WHERE receipt_id=? AND status='issued'", (result["receipt_id"],))
        raise HarnessError("recovery_receipt_expired", "The recovery receipt has expired.", status_code=401)
    target_sha, target_schema = _configured_recovery_target()
    if str(result.get("target_runtime_sha") or "") != target_sha or int(result.get("target_schema") or 0) != target_schema:
        raise HarnessError("recovery_target_mismatch", "The recovery receipt is bound to a different target runtime.", status_code=401)
    if str(result.get("issued_runtime_id") or "") != _runtime_id() or str(result.get("issued_runtime_revision") or "") != _runtime_revision():
        raise HarnessError("recovery_runtime_mismatch", "The recovery receipt belongs to a different qualification runtime.", status_code=401)
    return _safe_recovery_receipt(result)


def consume_recovery_receipt(
    receipt_token: str,
    *,
    expected_target_sha: str | None = None,
    expected_target_schema: int | None = None,
    expected_backup_id: str | None = None,
    expected_preview_id: str | None = None,
) -> dict[str, Any]:
    """Atomically consume the receipt immediately before offline promotion."""
    raw = str(receipt_token or "").strip()
    inspected = inspect_recovery_receipt(raw)
    if expected_target_sha and inspected["target_runtime_sha"] != str(expected_target_sha).strip().casefold():
        raise HarnessError("recovery_target_mismatch", "The recovery receipt target revision does not match.", status_code=401)
    if expected_target_schema is not None and int(inspected["target_schema"]) != int(expected_target_schema):
        raise HarnessError("recovery_target_mismatch", "The recovery receipt target schema does not match.", status_code=401)
    if expected_backup_id and inspected["backup_id"] != str(expected_backup_id):
        raise HarnessError("recovery_binding_mismatch", "The recovery receipt backup does not match.", status_code=401)
    if expected_preview_id and inspected["preview_id"] != str(expected_preview_id):
        raise HarnessError("recovery_binding_mismatch", "The recovery receipt preview does not match.", status_code=401)
    consumed_at = _iso()
    with connection() as conn, begin_immediate(conn) as tx:
        updated = tx.execute(
            "UPDATE harness_recovery_receipts SET status='consumed',consumed_at=? WHERE receipt_id=? AND status='issued'",
            (consumed_at, inspected["receipt_id"]),
        )
        if int(updated.rowcount or 0) != 1:
            raise HarnessError("recovery_receipt_replayed", "The recovery receipt has already been consumed or revoked.", status_code=401)
        _insert_audit(
            tx,
            event_type="recovery_receipt_consumed",
            reason_code="recovery_receipt_consumed",
            principal_id=inspected["principal_id"],
            principal_class="qualification",
            harness_session_id=inspected["harness_session_id"],
            purpose=HARNESS_RECOVERY_PURPOSE,
            capability="recovery.authorize",
            target_scope=HARNESS_TARGET_SCOPE,
            operation_id=inspected["receipt_id"],
            result="accepted",
            summary="One-use recovery promotion receipt consumed at the offline handoff boundary.",
            correlation_id=inspected["receipt_id"],
        )
    return {**inspected, "status": "consumed", "consumed_at": consumed_at}


def status_projection() -> dict[str, Any]:
    configured = validate_startup_configuration()
    result: dict[str, Any] = {
        "status": "enabled" if configured["enabled"] else "disabled",
        "enabled": bool(configured["enabled"]),
        "environment": configured["environment"],
        "target_scope": HARNESS_TARGET_SCOPE,
        "destructive_gate": bool(configured["destructive"]),
        "qualification_owner": bool(configured["qualification_owner"]),
        "test_auth_bypass": bool(configured["test_bypass"]),
        "production_maintenance": "deferred",
        "active_sessions": 0,
        "principal_count": 0,
        "sanitized": True,
        "complete": True,
        "truncated": False,
    }
    if not configured["enabled"]:
        return result
    apply_migrations()
    with connection() as conn:
        result["active_sessions"] = int(conn.execute("SELECT COUNT(*) AS count FROM harness_sessions WHERE status='active' AND expires_at>?", (_iso(),)).fetchone()["count"] or 0)
        result["principal_count"] = int(conn.execute("SELECT COUNT(*) AS count FROM synthetic_principals WHERE enabled=1 AND revoked_at IS NULL AND expires_at>?", (_iso(),)).fetchone()["count"] or 0)
    return result


def verify_harness_disabled() -> dict[str, Any]:
    state = status_projection()
    if state["enabled"] or state["destructive_gate"] or state["qualification_owner"] or state["test_auth_bypass"]:
        raise HarnessConfigurationError(
            "harness_not_disabled",
            "The runtime does not satisfy the default-off harness state.",
            status_code=503,
        )
    return state
