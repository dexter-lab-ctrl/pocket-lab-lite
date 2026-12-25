#!/usr/bin/env python3
"""Purpose-limited QL-I authority protocol.

The qualification executor is a client of this protocol.  It never receives
or reads a promotion, recovery, or evidence private key.  The service side is
intended to run under the independently administered signer identity with its
own protected ledger and socket.  A request is accepted only after the
service revalidates the complete source, runtime, policy, grant, checkpoint,
resource, and one-shot binding; it is not a general signing oracle.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import stat
import struct
import sys
import time

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, require_private
from dev_storage_r01_live_policy import load, require_complete_qli_policy


VERSION = "pocketlab-lite.ql-i-independent-authority/v1"
AUTHORIZATION_SCHEMA = "pocketlab.backend-promotion-authorization/v1"
MAX_MESSAGE = 96 * 1024
SOCKET_TIMEOUT = 5
OPERATION_RE = re.compile(r"^[a-f0-9]{32}$")
NONCE_RE = re.compile(r"^[a-f0-9]{64}$")
SHA_RE = re.compile(r"^[a-f0-9]{64}$")
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
PURPOSES = {
    "promotion": "backend-runtime-promotion",
    "recovery": "backend-runtime-recovery",
    "evidence": "qualification-evidence",
}
KEY_ROLES = {"promotion": "promotion_public_key", "recovery": "recovery_public_key",
             "evidence": "evidence_public_key"}
BINDING_KEYS = {
    "repository", "branch", "candidate_commit", "candidate_tree", "baseline_commit",
    "workspace_identity", "runtime_identity", "qualification_run_id", "target_identity",
    "principal_identity", "session_identity", "grant_identity", "capability", "purpose", "artifact_identity",
    "artifact_digest", "policy_digest", "policy_revision", "authority_epoch",
    "delegation_revision", "resource_scope", "trusted_key_pins", "expires_at",
    "operation_id", "revocation_state",
}
PROMOTION_CLAIMS = {
    "candidate_sha", "current_production_sha", "target_device_id", "target_schema",
    "artifact_sha256", "backup_receipt_sha256", "restore_receipt_sha256", "preflight_sha256",
    "checkpoint_sha256", "grant_id", "target_identity", "audit_identity",
}
RECOVERY_CLAIMS = {
    "candidate_sha", "current_production_sha", "target_device_id", "checkpoint_sha256",
    "grant_id", "target_identity", "audit_identity",
}
EVIDENCE_CLAIMS = {
    "case_id", "receipt_digest", "artifact_digest", "source_commit", "source_tree", "run_id",
    "grant_id", "target_identity", "reviewer_attestation", "audit_identity",
}


class AuthorityError(ValueError):
    """Sanitized, fail-closed authority protocol error."""


def _fail(code: str):
    raise AuthorityError(code)


def _hex(value: object, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(value: object) -> bytes:
    if not isinstance(value, str) or len(value) > 512:
        _fail("QLI_AUTHORITY_ENCODING_INVALID")
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, TypeError) as exc:
        raise AuthorityError("QLI_AUTHORITY_ENCODING_INVALID") from exc


def _utc(at: datetime | None = None) -> str:
    return (at or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")


def _expiry(value: str) -> float:
    try:
        return p.instant(value).timestamp()
    except (TypeError, ValueError, OverflowError) as exc:
        raise AuthorityError("QLI_AUTHORITY_EXPIRY_INVALID") from exc


def _safe_name(value: object, code: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:@-]{1,160}", value):
        _fail(code)
    return value


def _safe_repository(value: object, code: str) -> str:
    if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:@-]{1,160}(?:/[A-Za-z0-9_.:@-]{1,160})?", value)
            or ".." in value):
        _fail(code)
    return value


def _safe_branch(value: object, code: str) -> str:
    if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.@-]{1,160}(?:/[A-Za-z0-9_.@-]{1,160})*", value)
            or ".." in value):
        _fail(code)
    return value


def _validate_binding(binding: object) -> dict:
    if not isinstance(binding, dict) or set(binding) != BINDING_KEYS:
        _fail("QLI_AUTHORITY_BINDING_FIELDS_INVALID")
    for key in ("candidate_commit", "baseline_commit"):
        if not _hex(binding[key], 40):
            _fail("QLI_AUTHORITY_SOURCE_BINDING_INVALID")
    if binding["candidate_commit"] == binding["baseline_commit"]:
        _fail("QLI_AUTHORITY_SOURCE_BINDING_INVALID")
    if not _hex(binding["candidate_tree"], 40):
        _fail("QLI_AUTHORITY_SOURCE_BINDING_INVALID")
    for key in ("workspace_identity", "runtime_identity", "target_identity",
                "artifact_digest", "policy_digest"):
        if not _hex(binding[key], 64):
            _fail("QLI_AUTHORITY_IDENTITY_BINDING_INVALID")
    _safe_repository(binding["repository"], "QLI_AUTHORITY_REPOSITORY_INVALID")
    _safe_branch(binding["branch"], "QLI_AUTHORITY_BRANCH_INVALID")
    for key in ("capability", "purpose", "artifact_identity", "policy_revision",
                "authority_epoch", "delegation_revision", "revocation_state"):
        _safe_name(binding[key], "QLI_AUTHORITY_BINDING_VALUE_INVALID")
    if not _hex(binding["qualification_run_id"], 32):
        _fail("QLI_AUTHORITY_IDENTITY_BINDING_INVALID")
    if not _hex(binding["grant_identity"], 32):
        _fail("QLI_AUTHORITY_GRANT_BINDING_INVALID")
    for key in ("principal_identity", "session_identity"):
        _safe_name(binding[key], "QLI_AUTHORITY_IDENTITY_BINDING_INVALID")
    if binding["revocation_state"] != "active":
        _fail("QLI_AUTHORITY_REVOKED")
    if not isinstance(binding["resource_scope"], dict) or not binding["resource_scope"]:
        _fail("QLI_AUTHORITY_RESOURCE_SCOPE_INVALID")
    if not isinstance(binding["trusted_key_pins"], dict) or not binding["trusted_key_pins"]:
        _fail("QLI_AUTHORITY_TRUST_PINS_INVALID")
    expiry = _expiry(binding["expires_at"])
    now = time.time()
    # Producer evidence is generated under the independently approved
    # Enhanced resource envelope and may legitimately outlive the short
    # runtime promotion grant.  It is still bounded by a single run and a
    # purpose-specific maximum; promotion/recovery remain short-lived.
    max_window = 2 * 60 * 60 if binding["purpose"] == PURPOSES["evidence"] else 15 * 60 + 5
    if expiry <= now or expiry > now + max_window:
        _fail("QLI_AUTHORITY_EXPIRED")
    if not OPERATION_RE.fullmatch(binding["operation_id"]):
        _fail("QLI_AUTHORITY_OPERATION_INVALID")
    return binding


def _claims(claims: object, purpose: str, *, binding: dict | None = None) -> dict:
    expected = {"promotion": PROMOTION_CLAIMS, "recovery": RECOVERY_CLAIMS,
                "evidence": EVIDENCE_CLAIMS}.get(purpose)
    if expected is None or not isinstance(claims, dict) or set(claims) != expected:
        _fail("QLI_AUTHORITY_CLAIMS_INVALID")
    if purpose in {"promotion", "recovery"}:
        for key in ("candidate_sha", "current_production_sha"):
            if not _hex(claims[key], 40):
                _fail("QLI_AUTHORITY_CLAIMS_INVALID")
        _safe_name(claims["target_device_id"], "QLI_AUTHORITY_TARGET_INVALID")
        digest_keys = ("artifact_sha256", "backup_receipt_sha256", "restore_receipt_sha256",
                       "preflight_sha256", "checkpoint_sha256") if purpose == "promotion" else ("checkpoint_sha256",)
        if any(not _hex(claims[key], 64) for key in digest_keys):
            _fail("QLI_AUTHORITY_CLAIMS_INVALID")
        if purpose == "promotion" and (type(claims["target_schema"]) is not int
                                        or claims["target_schema"] < 1):
            _fail("QLI_AUTHORITY_CLAIMS_INVALID")
        if not _hex(claims["grant_id"], 32):
            _fail("QLI_AUTHORITY_GRANT_BINDING_INVALID")
    else:
        if (not _safe_name(claims["case_id"], "QLI_AUTHORITY_CASE_INVALID")
                or not _hex(claims["receipt_digest"], 64)
                or not _hex(claims["artifact_digest"], 64)
                or not _hex(claims["source_commit"], 40)
                or not _hex(claims["source_tree"], 40)):
            _fail("QLI_AUTHORITY_EVIDENCE_INVALID")
        if not _hex(claims["run_id"], 32):
            _fail("QLI_AUTHORITY_RUN_INVALID")
        if not _hex(claims["grant_id"], 32):
            _fail("QLI_AUTHORITY_GRANT_BINDING_INVALID")
        if not isinstance(claims["reviewer_attestation"], dict):
            _fail("QLI_AUTHORITY_REVIEWER_OBSERVATION_REQUIRED")
    if not _hex(claims["target_identity"], 64):
        _fail("QLI_AUTHORITY_TARGET_INVALID")
    if binding is not None and claims.get("grant_id") != binding.get("grant_identity"):
        _fail("QLI_AUTHORITY_GRANT_BINDING_INVALID")
    _safe_name(claims["audit_identity"], "QLI_AUTHORITY_AUDIT_IDENTITY_INVALID")
    return claims


def request_document(*, purpose: str, binding: dict, claims: dict,
                     nonce: str | None = None) -> dict:
    if purpose not in PURPOSES:
        _fail("QLI_AUTHORITY_PURPOSE_INVALID")
    binding = _validate_binding(binding)
    _claims(claims, purpose, binding=binding)
    nonce = nonce or secrets.token_hex(32)
    if not NONCE_RE.fullmatch(nonce):
        _fail("QLI_AUTHORITY_NONCE_INVALID")
    if binding["purpose"] != PURPOSES[purpose]:
        _fail("QLI_AUTHORITY_PURPOSE_BINDING_INVALID")
    return {"schema_version": VERSION, "nonce": nonce, "operation_id": binding["operation_id"],
            "purpose": purpose, "binding": binding, "claims": claims}


def _policy_binding(policy: dict, binding: dict, policy_digest: str) -> None:
    """Reconcile every source and authority identity at the signer boundary."""
    runtime = policy.get("runtime")
    if not isinstance(runtime, dict):
        _fail("QLI_ADMINISTRATOR_POLICY_INCOMPLETE")
    expected = {
        "repository": policy.get("repository"),
        "branch": policy.get("branch"),
        "candidate_commit": policy.get("source_head"),
        "candidate_tree": policy.get("source_tree"),
        "workspace_identity": policy.get("workspace"),
        "runtime_identity": policy.get("runtime_identity"),
        "target_identity": policy.get("target_identity"),
        "policy_digest": policy_digest,
        "policy_revision": policy.get("policy_revision"),
        "authority_epoch": policy.get("authority_epoch"),
        "delegation_revision": policy.get("delegation_revision"),
        "resource_scope": policy.get("resource_scope"),
        "trusted_key_pins": policy.get("trusted_key_pins"),
    }
    for key, value in expected.items():
        if binding.get(key) != value:
            _fail("QLI_AUTHORITY_SOURCE_BINDING_CHANGED")
    if binding.get("baseline_commit") != runtime.get("baseline_sha"):
        _fail("QLI_AUTHORITY_BASELINE_BINDING_CHANGED")
    if binding.get("artifact_digest") != runtime.get("source_sha256") and binding.get("purpose") in {
            PURPOSES["promotion"], PURPOSES["recovery"]}:
        _fail("QLI_AUTHORITY_ARTIFACT_BINDING_CHANGED")
    if binding.get("purpose") not in PURPOSES.values():
        _fail("QLI_AUTHORITY_PURPOSE_INVALID")


def _bind_claims_to_source(binding: dict, claims: dict, purpose: str) -> None:
    """Reject claim substitution before the purpose-limited signer is used.

    The independent runtime observer performs the protected checkpoint,
    journal and state readback below; the native runtime owner repeats the
    same binding immediately before any effect.  The signer must first refuse
    a request whose declared artifact or source identities disagree with its
    independently revalidated binding.
    """
    if purpose == "evidence":
        if (claims.get("source_commit") != binding.get("candidate_commit")
                or claims.get("source_tree") != binding.get("candidate_tree")
                or claims.get("artifact_digest") != binding.get("artifact_digest")
                or claims.get("run_id") != binding.get("qualification_run_id")
                or claims.get("grant_id") != binding.get("grant_identity")
                or claims.get("target_identity") != binding.get("target_identity")):
            _fail("QLI_AUTHORITY_EVIDENCE_BINDING_INVALID")
        return
    if (claims.get("candidate_sha") != binding.get("candidate_commit")
            or claims.get("current_production_sha") != binding.get("baseline_commit")
            or claims.get("grant_id") != binding.get("grant_identity")
            or claims.get("target_identity") != binding.get("target_identity")):
        _fail("QLI_AUTHORITY_SOURCE_BINDING_INVALID")
    if purpose == "promotion" and claims.get("artifact_sha256") != binding.get("artifact_digest"):
        _fail("QLI_AUTHORITY_ARTIFACT_BINDING_CHANGED")


def _authorization_body(request: dict, policy_digest: str, key_role: str,
                        *, readback: dict | None = None) -> dict:
    binding = request["binding"]
    claims = request["claims"]
    purpose = request["purpose"]
    body = {
        "schema": AUTHORIZATION_SCHEMA,
        "authority": {
            "promotion": "production-promotion",
            "recovery": "recovery-authorization",
            "evidence": "qualification-evidence",
        }[purpose],
        "purpose": PURPOSES[purpose],
        "single_use": True,
        "issued_at": _utc(),
        "expires_at": binding["expires_at"],
        "qualification_authority": "ql-i-independent-signer",
        "qualification_run_id": binding["qualification_run_id"],
        "operation_id": binding["operation_id"],
        "binding_digest": p.digest(binding),
        "policy_digest": policy_digest,
        "policy_revision": binding["policy_revision"],
        "authority_epoch": binding["authority_epoch"],
        "delegation_revision": binding["delegation_revision"],
        "key_role": key_role,
        **claims,
    }
    if purpose in {"promotion", "recovery"}:
        if not isinstance(readback, dict):
            _fail("QLI_AUTHORITY_RUNTIME_READBACK_REQUIRED")
        for key in ("observation_digest", "journal_digest", "state_digest"):
            if not _hex(readback.get(key), 64):
                _fail("QLI_AUTHORITY_RUNTIME_READBACK_INVALID")
        body.update({
            "runtime_readback_digest": readback["observation_digest"],
            "runtime_journal_digest": readback["journal_digest"],
            "runtime_state_digest": readback["state_digest"],
        })
    return body


def _load_private_key(path: Path, expected_uid: int):
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or path.stat().st_uid != expected_uid or path.stat().st_nlink != 1
            or stat.S_IMODE(path.stat().st_mode) != 0o600):
        _fail("QLI_AUTHORITY_KEY_CUSTODY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(path.read_bytes())
    except (OSError, TypeError, ValueError, ImportError) as exc:
        raise AuthorityError("QLI_AUTHORITY_KEY_INVALID") from exc


def _public_hex(key) -> str:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _socket_exchange(path: Path, request: dict, *, expected_uid: int, root: Path | None = None) -> dict:
    path = path.expanduser()
    if (not path.is_absolute() or ".." in path.parts or len(os.fsencode(path)) >= 104
            or root is not None and path.is_relative_to(root)):
        _fail("QLI_AUTHORITY_SOCKET_INVALID")
    try:
        with absolute_dir(path.parent) as parent:
            parent_info = os.fstat(parent)
            info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != expected_uid
                    or parent_info.st_uid != expected_uid or stat.S_IMODE(parent_info.st_mode) & 0o022):
                _fail("QLI_AUTHORITY_SOCKET_CUSTODY_INVALID")
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
                stream.settimeout(SOCKET_TIMEOUT)
                stream.connect(str(path))
                _, uid, _ = struct.unpack("3i", stream.getsockopt(
                    socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                current = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                if uid != expected_uid or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
                    _fail("QLI_AUTHORITY_SOCKET_CHANGED")
                raw = p.canonical(request)
                if len(raw) > MAX_MESSAGE:
                    _fail("QLI_AUTHORITY_MESSAGE_LIMIT")
                stream.sendall(struct.pack("!I", len(raw)) + raw)
                header = stream.recv(4)
                if len(header) != 4:
                    _fail("QLI_AUTHORITY_TRUNCATED_RESPONSE")
                size = struct.unpack("!I", header)[0]
                if not 0 < size <= MAX_MESSAGE:
                    _fail("QLI_AUTHORITY_MESSAGE_LIMIT")
                data = bytearray()
                while len(data) < size:
                    chunk = stream.recv(size - len(data))
                    if not chunk:
                        _fail("QLI_AUTHORITY_TRUNCATED_RESPONSE")
                    data.extend(chunk)
                value = p.decode(bytes(data))
                if not isinstance(value, dict):
                    _fail("QLI_AUTHORITY_RESPONSE_INVALID")
                return value
    except AuthorityError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        raise AuthorityError("QLI_AUTHORITY_UNAVAILABLE") from exc


def _validate_identity_separation(*, service_uid: int, client_uid: int,
                                  observer_uid: int, caller_uid: int) -> None:
    """Keep service identities separate while permitting root readback.

    The ordinary executor observes the signer as the client UID.  The fixed
    enrollment entrypoint is an administrative operation and therefore runs
    as root; root may perform the same read-only discovery, but it must never
    collapse the executor, signer, or runtime-observer identities.
    """
    if (service_uid in {client_uid, caller_uid}
            or caller_uid != 0 and client_uid != caller_uid):
        _fail("QLI_AUTHORITY_IDENTITY_SEPARATION_INVALID")
    if observer_uid in {caller_uid, client_uid, service_uid}:
        _fail("QLI_AUTHORITY_READBACK_IDENTITY_INVALID")


def discover(policy: dict, root: Path | None = None) -> dict:
    """Observe the independent signer boundary without opening its keys.

    The executor may inspect the socket and ledger custody, but it cannot
    self-declare the service ready and it never receives the service's private
    key material.  Missing infrastructure is reported as a blocked readiness
    result by the host-setup owner.
    """
    require_complete_qli_policy(policy)
    authority = policy["authority"]
    service_uid = int(authority["signer_service_uid"])
    client_uid = int(authority["client_uid"])
    observer_uid = int(authority["runtime_observer_service_uid"])
    _validate_identity_separation(
        service_uid=service_uid, client_uid=client_uid,
        observer_uid=observer_uid, caller_uid=os.geteuid())
    socket_path = Path(authority["signer_socket"])
    observer_socket_path = Path(authority["runtime_observer_socket"])
    ledger_path = Path(authority["ledger_path"])
    if root is not None:
        candidate_root = Path(root).expanduser().resolve(strict=True)
        if (socket_path.is_relative_to(candidate_root)
                or observer_socket_path.is_relative_to(candidate_root)
                or ledger_path.is_relative_to(candidate_root)):
            _fail("QLI_AUTHORITY_SCOPE_INVALID")
    try:
        socket_info = socket_path.lstat()
        socket_parent = socket_path.parent.stat()
        observer_socket_info = observer_socket_path.lstat()
        observer_socket_parent = observer_socket_path.parent.stat()
        ledger_info = ledger_path.lstat()
        ledger_parent = ledger_path.parent.stat()
    except OSError as exc:
        raise AuthorityError("QLI_AUTHORITY_SERVICE_UNAVAILABLE") from exc
    if (not stat.S_ISSOCK(socket_info.st_mode) or socket_info.st_uid != service_uid
            or not stat.S_ISDIR(socket_parent.st_mode) or socket_parent.st_nlink < 2
            or socket_parent.st_uid != service_uid or stat.S_IMODE(socket_parent.st_mode) & 0o022
            or not stat.S_ISSOCK(observer_socket_info.st_mode)
            or observer_socket_info.st_uid != observer_uid
            or not stat.S_ISDIR(observer_socket_parent.st_mode) or observer_socket_parent.st_nlink < 2
            or observer_socket_parent.st_uid != observer_uid
            or stat.S_IMODE(observer_socket_parent.st_mode) & 0o022
            or ledger_path.is_symlink() or not stat.S_ISREG(ledger_info.st_mode)
            or ledger_info.st_uid != service_uid or ledger_info.st_nlink != 1
            or stat.S_IMODE(ledger_info.st_mode) & 0o077
            or not stat.S_ISDIR(ledger_parent.st_mode) or ledger_parent.st_nlink < 2
            or ledger_parent.st_uid != service_uid or stat.S_IMODE(ledger_parent.st_mode) & 0o022):
        _fail("QLI_AUTHORITY_CUSTODY_INVALID")
    return {
        "status": "independent_signer_observed",
        "service_uid": service_uid,
        "client_uid": client_uid,
        "socket": str(socket_path),
        "runtime_observer_socket": str(observer_socket_path),
        "runtime_observer_service_uid": observer_uid,
        "runtime_observer_key_pin": authority["runtime_observer_public_key"],
        "runtime_observer_key_custody_digest": authority["runtime_observer_key_custody_digest"],
        "ledger_path": str(ledger_path),
        "key_custody_digest": authority["key_custody_digest"],
        "ledger_custody_digest": authority["ledger_custody_digest"],
        "promotion_key_pin": authority["promotion_public_key"],
        "recovery_key_pin": authority["recovery_public_key"],
        "evidence_key_pin": authority["evidence_public_key"],
        "execution_authorization": False,
        "production_access": False,
        "sanitized": True,
    }


class SignerClient:
    """Client-side verifier for the independently administered signer."""

    def __init__(self, policy: dict, *, policy_digest: str | None = None,
                 exchange=None, root: Path | None = None):
        authority = policy.get("authority") if isinstance(policy, dict) else None
        if not isinstance(authority, dict):
            _fail("QLI_ADMINISTRATOR_SIGNER_REQUIRED")
        require_complete_qli_policy(policy)
        self.policy = policy
        self.authority = authority
        self.policy_digest = policy_digest or p.digest(policy)
        self.root = root
        self.exchange = exchange or (lambda request: _socket_exchange(
            Path(authority["signer_socket"]), request,
            expected_uid=int(authority["signer_service_uid"]), root=root))

    def request(self, purpose: str, binding: dict, claims: dict, *, nonce: str | None = None) -> dict:
        request = request_document(purpose=purpose, binding=binding, claims=claims, nonce=nonce)
        return self.resume(request)

    def resume(self, request: dict) -> dict:
        """Retry one exact request after response loss without changing its nonce."""
        if not isinstance(request, dict):
            _fail("QLI_AUTHORITY_REQUEST_INVALID")
        response = self.exchange(request)
        verified = verify_response(response, request=request, policy=self.policy,
                                   policy_digest=self.policy_digest)
        return {**verified, "request": request, "response": response}


def verify_response(response: dict, *, request: dict, policy: dict,
                    policy_digest: str | None = None) -> dict:
    """Verify a persisted response without contacting or replaying the signer."""
    authority = policy.get("authority") if isinstance(policy, dict) else None
    if not isinstance(authority, dict):
        _fail("QLI_ADMINISTRATOR_SIGNER_REQUIRED")
    require_complete_qli_policy(policy)
    expected_digest = policy_digest or p.digest(policy)
    purpose = request.get("purpose") if isinstance(request, dict) else None
    binding = request.get("binding") if isinstance(request, dict) else None
    if not isinstance(purpose, str) or not isinstance(binding, dict):
        _fail("QLI_AUTHORITY_REQUEST_INVALID")
    if (request.get("schema_version") != VERSION
            or request.get("operation_id") != binding.get("operation_id")):
        _fail("QLI_AUTHORITY_REQUEST_INVALID")
    request_document(purpose=purpose, binding=binding,
                     claims=request.get("claims"), nonce=request.get("nonce"))
    _policy_binding(policy, binding, expected_digest)
    if (not isinstance(response, dict)
            or set(response) != {"status", "request_nonce", "operation_id", "purpose",
                                 "receipt", "signature", "public_key", "key_role",
                                 "policy_digest", "audit_digest"}):
        _fail("QLI_AUTHORITY_RESPONSE_INVALID")
    if response["status"] != "signed" or response["request_nonce"] != request["nonce"]:
        _fail("QLI_AUTHORITY_REQUEST_REJECTED")
    if response["operation_id"] != binding["operation_id"] or response["purpose"] != purpose:
        _fail("QLI_AUTHORITY_RESPONSE_BINDING_INVALID")
    key_name = KEY_ROLES.get(purpose)
    expected_key = authority.get(key_name)
    if not _hex(expected_key, 64) or _b64u_decode(response["public_key"]).hex() != expected_key:
        _fail("QLI_AUTHORITY_WRONG_SIGNER_KEY")
    if response["policy_digest"] != expected_digest:
        _fail("QLI_AUTHORITY_POLICY_CHANGED")
    if response["key_role"] != KEY_ROLES[purpose]:
        _fail("QLI_AUTHORITY_WRONG_SIGNER_KEY")
    receipt = response["receipt"]
    claims = request["claims"]
    if (not isinstance(receipt, dict) or receipt.get("operation_id") != binding["operation_id"]
            or receipt.get("purpose") != PURPOSES[purpose]
            or receipt.get("single_use") is not True
            or receipt.get("binding_digest") != p.digest(binding)
            or receipt.get("policy_digest") != expected_digest
            or receipt.get("expires_at") != binding["expires_at"]
            or any(receipt.get(key) != value for key, value in claims.items())):
        _fail("QLI_AUTHORITY_RECEIPT_BINDING_INVALID")
    if purpose in {"promotion", "recovery"}:
        if any(not _hex(receipt.get(key), 64) for key in (
                "runtime_readback_digest", "runtime_journal_digest",
                "runtime_state_digest")):
            _fail("QLI_AUTHORITY_RUNTIME_READBACK_INVALID")
    if p.digest(binding) != receipt.get("binding_digest"):
        _fail("QLI_AUTHORITY_RECEIPT_BINDING_INVALID")
    if _expiry(receipt.get("expires_at")) <= time.time():
        _fail("QLI_AUTHORITY_EXPIRED")
    expected_audit = p.digest({"operation_id": binding["operation_id"],
                               "purpose": purpose, "binding": binding})
    if response.get("audit_digest") != expected_audit:
        _fail("QLI_AUTHORITY_AUDIT_BINDING_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(expected_key)).verify(
            _b64u_decode(response["signature"]), p.canonical(receipt))
    except Exception as exc:
        raise AuthorityError("QLI_AUTHORITY_SIGNATURE_INVALID") from exc
    return {"status": "signed", "purpose": purpose, "operation_id": binding["operation_id"],
            "receipt": receipt, "public_key": response["public_key"],
            "key_role": response["key_role"], "audit_digest": response["audit_digest"],
            "sanitized": True}


def _client_promotion(self, binding: dict, claims: dict, nonce: str | None = None) -> dict:
    return self.request("promotion", binding, claims, nonce=nonce)


def _client_recovery(self, binding: dict, claims: dict, nonce: str | None = None) -> dict:
    return self.request("recovery", binding, claims, nonce=nonce)


def _client_evidence(self, binding: dict, claims: dict, nonce: str | None = None) -> dict:
    return self.request("evidence", binding, claims, nonce=nonce)


SignerClient.promotion = _client_promotion
SignerClient.recovery = _client_recovery
SignerClient.evidence = _client_evidence


class _Ledger:
    def __init__(self, path: Path):
        if path.is_symlink() or not path.is_absolute():
            _fail("QLI_AUTHORITY_LEDGER_INVALID")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.exists():
            info = path.stat()
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077):
                _fail("QLI_AUTHORITY_LEDGER_CUSTODY_INVALID")
        else:
            descriptor = os.open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                0o600,
            )
            os.close(descriptor)
        self.db = sqlite3.connect(path, timeout=5)
        os.chmod(path, 0o600)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS qli_signer_operations (operation_id TEXT PRIMARY KEY, nonce TEXT NOT NULL UNIQUE, purpose TEXT NOT NULL, request_digest TEXT NOT NULL, issued_at TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'reserved', response_json TEXT, response_digest TEXT)")
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(qli_signer_operations)")}
        if "state" not in columns:
            self.db.execute("ALTER TABLE qli_signer_operations ADD COLUMN state TEXT NOT NULL DEFAULT 'reserved'")
        if "response_json" not in columns:
            self.db.execute("ALTER TABLE qli_signer_operations ADD COLUMN response_json TEXT")
        if "response_digest" not in columns:
            self.db.execute("ALTER TABLE qli_signer_operations ADD COLUMN response_digest TEXT")
        self.db.commit()

    def reserve(self, operation_id: str, nonce: str, purpose: str, request_digest: str) -> dict | None:
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT nonce,purpose,request_digest,state,response_json,response_digest "
                "FROM qli_signer_operations WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if row is None:
                self.db.execute(
                    "INSERT INTO qli_signer_operations(operation_id,nonce,purpose,request_digest,issued_at,state) "
                    "VALUES(?,?,?,?,?, 'reserved')",
                    (operation_id, nonce, purpose, request_digest, _utc()),
                )
            else:
                if row[0] != nonce or row[1] != purpose or row[2] != request_digest:
                    raise AuthorityError("QLI_AUTHORITY_OPERATION_REPLAYED")
                if row[3] == "completed":
                    if not isinstance(row[4], str) or row[5] != hashlib.sha256(row[4].encode()).hexdigest():
                        raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID")
                    value = p.decode(row[4].encode())
                    if not isinstance(value, dict):
                        raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID")
                    self.db.commit()
                    return value
                if row[3] != "reserved":
                    raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID")
            self.db.commit()
            return None
        except AuthorityError:
            self.db.rollback()
            raise
        except (TypeError, ValueError) as exc:
            self.db.rollback()
            raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID") from exc
        except sqlite3.IntegrityError as exc:
            self.db.rollback()
            raise AuthorityError("QLI_AUTHORITY_OPERATION_REPLAYED") from exc
        except sqlite3.Error as exc:
            self.db.rollback()
            raise AuthorityError("QLI_AUTHORITY_LEDGER_UNAVAILABLE") from exc

    def complete(self, operation_id: str, nonce: str, purpose: str,
                 request_digest: str, response: dict) -> dict:
        raw = p.canonical(response)
        if len(raw) > MAX_MESSAGE:
            _fail("QLI_AUTHORITY_RESPONSE_LIMIT")
        response_digest = hashlib.sha256(raw).hexdigest()
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT nonce,purpose,request_digest,state,response_json,response_digest "
                "FROM qli_signer_operations WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if row is None or row[0] != nonce or row[1] != purpose or row[2] != request_digest:
                raise AuthorityError("QLI_AUTHORITY_OPERATION_REPLAYED")
            if row[3] == "completed":
                if not isinstance(row[4], str) or row[5] != hashlib.sha256(row[4].encode()).hexdigest():
                    raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID")
                existing = p.decode(row[4].encode())
                if not isinstance(existing, dict):
                    raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID")
                self.db.commit()
                return existing
            if row[3] != "reserved":
                raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID")
            self.db.execute(
                "UPDATE qli_signer_operations SET state='completed',response_json=?,response_digest=? "
                "WHERE operation_id=?",
                (raw.decode("utf-8"), response_digest, operation_id),
            )
            self.db.commit()
            return response
        except AuthorityError:
            self.db.rollback()
            raise
        except (TypeError, ValueError) as exc:
            self.db.rollback()
            raise AuthorityError("QLI_AUTHORITY_LEDGER_INVALID") from exc
        except sqlite3.Error as exc:
            self.db.rollback()
            raise AuthorityError("QLI_AUTHORITY_LEDGER_UNAVAILABLE") from exc


def initialize_ledger_as_administrator(path: Path, service_uid: int) -> Path:
    """Create the existing signer ledger under root, then transfer custody."""
    if os.geteuid() != 0 or type(service_uid) is not int or service_uid <= 0:
        _fail("QLI_AUTHORITY_ADMINISTRATOR_INITIALIZATION_REQUIRED")
    path = Path(path)
    if path.is_symlink() or not path.is_absolute() or path.exists():
        _fail("QLI_AUTHORITY_LEDGER_DESTINATION_CONFLICT")
    if not path.parent.is_dir() or path.parent.is_symlink():
        _fail("QLI_AUTHORITY_LEDGER_PARENT_REQUIRED")
    parent = path.parent.stat()
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_nlink < 2
            or parent.st_uid != 0 or stat.S_IMODE(parent.st_mode) & 0o022):
        _fail("QLI_AUTHORITY_LEDGER_PARENT_CUSTODY_INVALID")
    ledger = _Ledger(path)
    ledger.db.close()
    os.chown(path, service_uid, -1)
    os.chmod(path, 0o600)
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(path) + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            if sidecar.is_symlink() or not sidecar.is_file() or sidecar.stat().st_nlink != 1:
                _fail("QLI_AUTHORITY_LEDGER_CUSTODY_INVALID")
            os.chown(sidecar, service_uid, -1)
            os.chmod(sidecar, 0o600)
    return path


def _server_request(request: dict, policy: dict, policy_digest: str, ledger: _Ledger,
                    keys: dict[str, object]) -> dict:
    if (not isinstance(request, dict)
            or set(request) != {"schema_version", "nonce", "operation_id", "purpose", "binding", "claims"}
            or request.get("schema_version") != VERSION):
        _fail("QLI_AUTHORITY_REQUEST_INVALID")
    if not NONCE_RE.fullmatch(str(request["nonce"])) or not OPERATION_RE.fullmatch(str(request["operation_id"])):
        _fail("QLI_AUTHORITY_REQUEST_INVALID")
    purpose = request["purpose"]
    if purpose not in PURPOSES:
        _fail("QLI_AUTHORITY_PURPOSE_INVALID")
    binding = _validate_binding(request["binding"])
    if binding["operation_id"] != request["operation_id"] or binding["purpose"] != PURPOSES[purpose]:
        _fail("QLI_AUTHORITY_REQUEST_BINDING_INVALID")
    _claims(request["claims"], purpose, binding=binding)
    require_complete_qli_policy(policy)
    _policy_binding(policy, binding, policy_digest)
    _bind_claims_to_source(binding, request["claims"], purpose)
    if (request["claims"].get("run_id") is not None
            and request["claims"].get("run_id") != binding["qualification_run_id"]):
        _fail("QLI_AUTHORITY_RUN_BINDING_INVALID")
    if purpose in {"promotion", "recovery"}:
        if (request["claims"].get("candidate_sha") != binding["candidate_commit"]
                or request["claims"].get("current_production_sha") != binding["baseline_commit"]):
            _fail("QLI_AUTHORITY_SOURCE_BINDING_INVALID")
    if purpose == "evidence":
        try:
            from qualification_trust_capsule import verify_reviewer_attestation
            verify_reviewer_attestation(policy, binding, request["claims"])
        except AuthorityError:
            raise
        except Exception as exc:
            raise AuthorityError("QLI_AUTHORITY_REVIEWER_OBSERVATION_INVALID") from exc
        if (request["claims"].get("source_commit") != binding["candidate_commit"]
                or request["claims"].get("source_tree") != binding["candidate_tree"]
                or request["claims"].get("artifact_digest") != binding["artifact_digest"]):
            _fail("QLI_AUTHORITY_EVIDENCE_BINDING_INVALID")
    if binding["policy_digest"] != policy_digest:
        _fail("QLI_AUTHORITY_POLICY_CHANGED")
    authority = policy["authority"]
    if binding["policy_revision"] != authority["policy_revision"] or binding["authority_epoch"] != authority["authority_epoch"] or binding["delegation_revision"] != authority["delegation_revision"]:
        _fail("QLI_AUTHORITY_REVISION_CHANGED")
    key_role = KEY_ROLES[purpose]
    key = keys[purpose]
    request_digest = p.digest(request)
    # Resolve a completed exact request before re-observing volatile runtime
    # state. A dropped response must be able to read back the same durable
    # authority receipt, while a new or merely reserved request still requires
    # a fresh independent observation below.
    previous = ledger.reserve(request["operation_id"], request["nonce"], purpose, request_digest)
    if previous is not None:
        return previous
    runtime_readback = None
    if purpose in {"promotion", "recovery"}:
        try:
            from qualification_runtime_readback import request as readback_request
            runtime_readback = readback_request(policy, binding, request["claims"], purpose)
        except Exception as exc:
            # The signer must never convert an unavailable or changed runtime
            # observation into authority.  Keep the service response
            # deliberately generic so it cannot disclose protected state.
            if isinstance(exc, AuthorityError):
                raise
            raise AuthorityError("QLI_AUTHORITY_RUNTIME_READBACK_UNAVAILABLE") from exc
    body = _authorization_body(request, policy_digest, key_role, readback=runtime_readback)
    signature = _b64u(key.sign(p.canonical(body)))
    response = {"status": "signed", "request_nonce": request["nonce"],
                "operation_id": request["operation_id"], "purpose": purpose,
                "receipt": body, "signature": signature, "public_key": _b64u(_public_key_bytes(key)),
                "key_role": key_role, "policy_digest": policy_digest,
                "audit_digest": p.digest({"operation_id": request["operation_id"], "purpose": purpose, "binding": binding}),}
    # Persist before returning to the socket loop.  A client retry after a
    # dropped response receives the exact signed response; a response is never
    # sent before its one-shot ledger record is durable.
    return ledger.complete(request["operation_id"], request["nonce"], purpose,
                           request_digest, response)


def _public_key_bytes(key) -> bytes:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def serve(policy: dict, policy_digest: str, *, ledger_path: Path, socket_path: Path,
          key_paths: dict[str, Path]) -> None:
    authority = policy["authority"]
    if os.geteuid() != int(authority["signer_service_uid"]):
        _fail("QLI_AUTHORITY_SERVICE_UID_REQUIRED")
    if (ledger_path.expanduser().resolve(strict=False) != Path(authority["ledger_path"])
            or socket_path.expanduser().resolve(strict=False) != Path(authority["signer_socket"])):
        _fail("QLI_AUTHORITY_ENDPOINT_POLICY_MISMATCH")
    keys = {purpose: _load_private_key(path, os.geteuid()) for purpose, path in key_paths.items()}
    for purpose, key in keys.items():
        if _public_hex(key) != authority[KEY_ROLES[purpose]]:
            _fail("QLI_AUTHORITY_KEY_PIN_CHANGED")
    with absolute_dir(ledger_path.parent) as parent:
        require_private(parent)
    ledger = _Ledger(ledger_path)
    if socket_path.exists() or socket_path.is_symlink():
        _fail("QLI_AUTHORITY_SOCKET_EXISTS")
    with absolute_dir(socket_path.parent) as parent:
        if os.fstat(parent).st_uid != os.geteuid() or stat.S_IMODE(os.fstat(parent).st_mode) & 0o022:
            _fail("QLI_AUTHORITY_SOCKET_CUSTODY_INVALID")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(str(socket_path))
            os.chmod(socket_path, 0o660)
            listener.listen(4)
            while True:
                connection, _ = listener.accept()
                with connection:
                    connection.settimeout(SOCKET_TIMEOUT)
                    try:
                        _, uid, _ = struct.unpack("3i", connection.getsockopt(
                            socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                        if uid != int(authority["client_uid"]):
                            continue
                        header = connection.recv(4)
                        if len(header) != 4:
                            continue
                        size = struct.unpack("!I", header)[0]
                        if not 0 < size <= MAX_MESSAGE:
                            continue
                        data = bytearray()
                        while len(data) < size:
                            chunk = connection.recv(size - len(data))
                            if not chunk:
                                raise AuthorityError("QLI_AUTHORITY_TRUNCATED_REQUEST")
                            data.extend(chunk)
                        request = p.decode(bytes(data))
                        # The signer is not allowed to keep an administrator
                        # policy snapshot across requests.  Re-read the
                        # protected file and fence the operation if its bytes
                        # or revision changed while the service was running.
                        current_policy, current_digest = load()
                        if current_digest != policy_digest:
                            raise AuthorityError("QLI_AUTHORITY_POLICY_CHANGED")
                        response = _server_request(
                            request, current_policy, current_digest, ledger, keys)
                        raw = p.canonical(response)
                        connection.sendall(struct.pack("!I", len(raw)) + raw)
                    except (AuthorityError, OSError, TypeError, ValueError, sqlite3.Error):
                        # Do not disclose private policy, keys, or raw request data.
                        continue


def write_receipt(path: Path, receipt: dict, public_key: str) -> None:
    """Persist a signer response without allowing caller-controlled overwrite."""
    path = path.expanduser().resolve(strict=False)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        _fail("QLI_AUTHORITY_RECEIPT_DESTINATION_INVALID")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(p.canonical(receipt) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())
    key_path = path.with_name(path.name + ".pub")
    if key_path.exists() or key_path.is_symlink():
        _fail("QLI_AUTHORITY_RECEIPT_DESTINATION_INVALID")
    descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="ascii") as handle:
        handle.write(public_key + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def write_native_authorization(path: Path, result: dict) -> dict:
    """Materialize the verified signer response for the existing native owner.

    The private key remains in the signer service.  The native promotion owner
    receives only the already verified signed body and its pinned public key.
    Extra QL-I binding fields remain in the signed body and are therefore
    visible to, and covered by, the existing native verifier.
    """
    if (not isinstance(result, dict) or not isinstance(result.get("receipt"), dict)
            or not isinstance(result.get("response"), dict)):
        _fail("QLI_AUTHORITY_NATIVE_RESPONSE_INVALID")
    receipt = dict(result["receipt"])
    raw = result["response"]
    if not isinstance(raw.get("signature"), str) or raw.get("status") != "signed":
        _fail("QLI_AUTHORITY_NATIVE_RESPONSE_INVALID")
    receipt["signature"] = raw["signature"]
    receipt["authorization_digest"] = p.digest(result["receipt"])
    path = path.expanduser().resolve(strict=False)
    authorization_raw = p.canonical(receipt) + b"\n"
    public_raw = (str(result["public_key"]) + "\n").encode("ascii")

    def materialize(destination: Path, raw: bytes) -> None:
        if destination.is_symlink() or not destination.parent.is_dir():
            _fail("QLI_AUTHORITY_RECEIPT_DESTINATION_INVALID")
        if destination.exists():
            info = destination.stat()
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
                _fail("QLI_AUTHORITY_RECEIPT_DESTINATION_INVALID")
            try:
                existing = destination.read_bytes()
            except OSError as exc:
                raise AuthorityError("QLI_AUTHORITY_RECEIPT_DESTINATION_INVALID") from exc
            if existing != raw:
                _fail("QLI_AUTHORITY_RECEIPT_DESTINATION_CHANGED")
            return
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                             | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())

    materialize(path, authorization_raw)
    public_path = path.with_name(path.name + ".pub")
    materialize(public_path, public_raw)
    return {"authorization": str(path), "public_key": str(public_path),
            "authorization_digest": receipt["authorization_digest"],
            "public_key_digest": hashlib.sha256(public_path.read_bytes()).hexdigest(),
            "sanitized": True}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("serve",))
    parser.add_argument("--policy", type=Path, required=False)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--socket", type=Path, required=True)
    parser.add_argument("--promotion-key", type=Path, required=True)
    parser.add_argument("--recovery-key", type=Path, required=True)
    parser.add_argument("--evidence-key", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        policy, policy_digest = load()
        require_complete_qli_policy(policy)
        serve(policy, policy_digest, ledger_path=args.ledger, socket_path=args.socket,
              key_paths={"promotion": args.promotion_key, "recovery": args.recovery_key,
                         "evidence": args.evidence_key})
        return 0
    except (AuthorityError, OSError, ValueError, TypeError, sqlite3.Error, KeyboardInterrupt) as exc:
        print("QL-I independent authority blocked:", str(exc) or type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
