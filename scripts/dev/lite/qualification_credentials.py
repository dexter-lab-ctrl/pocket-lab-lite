#!/usr/bin/env python3
"""Role-specific QL-I persistent credential lifecycle client."""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import stat
import struct

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
from qualification_independent_authority import _socket_exchange


ROLES = {
    "anchor", "reviewer", "publisher", "trusted-time", "promotion", "recovery",
}
REVIEW_KEYS = {
    "schema_version", "operation_id", "action", "role", "current_public_key",
    "replacement_public_key", "review_digest", "reviewed_at", "reviewer_identity",
    "reviewer_key_id", "production_access", "signature", "sanitized",
}
RENEW_REVIEW_KEYS = REVIEW_KEYS | {"requested_expires_at"}
REVIEW_SCHEMA = "pocketlab-lite.qtc-credential-review/v1"
RENEW_REVIEW_SCHEMA = "pocketlab-lite.qtc-credential-renewal-review/v1"
REQUEST_SCHEMA = "pocketlab-lite.qtc-credential-request/v2"
RENEW_REQUEST_SCHEMA = "pocketlab-lite.qtc-credential-request/v3"
MAX_MESSAGE = 96 * 1024
SOCKET_TIMEOUT = 5


class CredentialError(ValueError):
    pass


def _fail(code: str):
    raise CredentialError(code)


def _hex(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _decode(value: object) -> bytes:
    if not isinstance(value, str) or len(value) > 512:
        _fail("QLI_CREDENTIAL_SIGNATURE_ENCODING_INVALID")
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (TypeError, ValueError) as exc:
        raise CredentialError("QLI_CREDENTIAL_SIGNATURE_ENCODING_INVALID") from exc


def _audit_digest(value: dict) -> str:
    fields = {key: value[key] for key in (
        "status", "action", "role", "current_public_key", "replacement_public_key",
        "review_digest", "trust_continuity", "request_digest", "policy_digest")}
    if "expires_at" in value:
        fields["expires_at"] = value["expires_at"]
    return p.digest(fields)


def _future_expiry(value: object) -> str:
    if not isinstance(value, str):
        _fail("QLI_CREDENTIAL_EXPIRY_INVALID")
    try:
        expiry = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise CredentialError("QLI_CREDENTIAL_EXPIRY_INVALID") from exc
    if expiry.tzinfo is None or expiry.utcoffset() is None:
        _fail("QLI_CREDENTIAL_EXPIRY_INVALID")
    now = datetime.now(timezone.utc)
    if expiry <= now or expiry > now + timedelta(minutes=15):
        _fail("QLI_CREDENTIAL_EXPIRY_INVALID")
    return expiry.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _config(policy: dict) -> dict:
    value = policy.get("credentials")
    if not isinstance(value, dict) or set(value) != {"socket", "roles", "service_uid", "client_uid", "reviewer_public_key"}:
        _fail("QLI_CREDENTIAL_CUSTODIAN_REQUIRED")
    if (not isinstance(value["roles"], list) or not set(value["roles"]).issubset(ROLES)
            or value["client_uid"] != policy.get("executor_uid")
            or value["service_uid"] == value["client_uid"]
            or not _hex(value["reviewer_public_key"])):
        _fail("QLI_CREDENTIAL_CUSTODY_INVALID")
    return value


def _validate_identity_separation(*, service_uid: int, client_uid: int,
                                  caller_uid: int) -> None:
    """Permit root readback without collapsing the custodian identity."""
    if (service_uid in {client_uid, caller_uid}
            or caller_uid != 0 and client_uid != caller_uid):
        _fail("QLI_CREDENTIAL_CUSTODY_INVALID")


def _private_key(path: Path, owner: int):
    if path.is_symlink() or not path.is_file():
        _fail("QLI_CREDENTIAL_CUSTODIAN_KEY_UNAVAILABLE")
    if path.parent.is_symlink() or not path.parent.is_dir():
        _fail("QLI_CREDENTIAL_CUSTODIAN_KEY_CUSTODY_INVALID")
    parent_info = path.parent.lstat()
    # The administrator owns the fixed key directory and transfers custody of
    # each key file to the role-specific custodian.  Accept that root-owned,
    # non-writable parent while still rejecting replacement or writable paths.
    if (not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
            or parent_info.st_uid not in {0, owner}
            or stat.S_IMODE(parent_info.st_mode) & 0o022):
        _fail("QLI_CREDENTIAL_CUSTODIAN_KEY_CUSTODY_INVALID")
    info = path.stat()
    if info.st_uid != owner or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600:
        _fail("QLI_CREDENTIAL_CUSTODIAN_KEY_CUSTODY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(path.read_bytes())
    except (ImportError, OSError, TypeError, ValueError) as exc:
        raise CredentialError("QLI_CREDENTIAL_CUSTODIAN_KEY_INVALID") from exc


def _public_hex(key) -> str:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _verify_review(config: dict, request: dict) -> dict:
    review = request.get("review_attestation")
    renewal = request.get("action") == "renew"
    expected_keys = RENEW_REVIEW_KEYS if renewal else REVIEW_KEYS
    if not isinstance(review, dict) or set(review) != expected_keys:
        _fail("QLI_CREDENTIAL_REVIEW_ATTESTATION_INVALID")
    expected_schema = RENEW_REVIEW_SCHEMA if renewal else REVIEW_SCHEMA
    if review["schema_version"] != expected_schema:
        _fail("QLI_CREDENTIAL_REVIEW_ATTESTATION_BINDING_INVALID")
    if (renewal and review.get("requested_expires_at") != request.get("requested_expires_at")):
        _fail("QLI_CREDENTIAL_REVIEW_ATTESTATION_BINDING_INVALID")
    if (not renewal and review["schema_version"] != REVIEW_SCHEMA):
        _fail("QLI_CREDENTIAL_REVIEW_ATTESTATION_BINDING_INVALID")
    if (review["operation_id"] != request["operation_id"]
            or review["action"] != request["action"]
            or review["role"] != request["role"]
            or review["current_public_key"] != request["current_public_key"]
            or review["replacement_public_key"] != request["replacement_public_key"]
            or review["review_digest"] != request["review_digest"]
            or review["reviewer_identity"] != "qli-credential-reviewer"
            or review["reviewer_key_id"] != "qli-credential-reviewer-v1"
            or review["production_access"] is not False
            or review["sanitized"] is not True
            or not _hex(review["review_digest"])
            or not re.fullmatch(r"[a-f0-9]{32}", str(review["operation_id"]))):
        _fail("QLI_CREDENTIAL_REVIEW_ATTESTATION_BINDING_INVALID")
    try:
        observed = datetime.fromisoformat(review["reviewed_at"].replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise CredentialError("QLI_CREDENTIAL_REVIEW_TIMESTAMP_INVALID") from exc
    if observed.tzinfo is None or observed.utcoffset() is None:
        _fail("QLI_CREDENTIAL_REVIEW_TIMESTAMP_INVALID")
    age = (datetime.now(timezone.utc) - observed.astimezone(timezone.utc)).total_seconds()
    if age < -5 or age > 15 * 60:
        _fail("QLI_CREDENTIAL_REVIEW_STALE")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(config["reviewer_public_key"])).verify(
            _decode(review["signature"]),
            p.canonical({key: value for key, value in review.items() if key != "signature"}),
        )
    except CredentialError:
        raise
    except Exception as exc:
        raise CredentialError("QLI_CREDENTIAL_REVIEW_SIGNATURE_INVALID") from exc
    return review


def _server_request(policy: dict, config: dict, database: sqlite3.Connection, key, request: dict) -> dict:
    common = {"schema_version", "operation_id", "nonce", "action", "role",
                "current_public_key", "replacement_public_key", "review_digest",
                "review_attestation", "policy_digest", "execution_authorization",
                "production_access", "request_digest"}
    if not isinstance(request, dict):
        _fail("QLI_CREDENTIAL_REQUEST_INVALID")
    renewal = request.get("action") == "renew"
    expected = common | ({"requested_expires_at"} if renewal else set())
    if (set(request) != expected
            or request["schema_version"] != (RENEW_REQUEST_SCHEMA if renewal else REQUEST_SCHEMA)
            or not re.fullmatch(r"[a-f0-9]{32}", str(request["operation_id"]))
            or not re.fullmatch(r"[a-f0-9]{64}", str(request["nonce"]))
            or request["action"] not in {"rotate", "revoke", "renew"}
            or request["role"] not in config["roles"]
            or not _hex(request["current_public_key"])
            or (request["action"] == "rotate" and not _hex(request["replacement_public_key"]))
            or (request["action"] == "revoke" and request["replacement_public_key"] is not None)
            or (renewal and request["replacement_public_key"] is not None)
            or (renewal and _future_expiry(request.get("requested_expires_at")) is None)
            or not _hex(request["review_digest"])
            or not _hex(request["request_digest"])
            or request["policy_digest"] != p.digest(policy)
            or request["execution_authorization"] is not False
            or request["production_access"] is not False
            or request["request_digest"] != p.digest(
                {key: value for key, value in request.items() if key != "request_digest"})):
        _fail("QLI_CREDENTIAL_REQUEST_INVALID")
    _verify_review(config, request)
    request_digest = request["request_digest"]
    prior = database.execute(
        "SELECT request_digest, response FROM qtc_credential_operations WHERE operation_id=?",
        (request["operation_id"],),
    ).fetchone()
    if prior is not None:
        if prior[0] != request_digest:
            _fail("QLI_CREDENTIAL_OPERATION_REPLAY")
        return json.loads(prior[1])
    row = database.execute(
        "SELECT public_key, state, generation, expires_at FROM qtc_credential_state WHERE role=?",
        (request["role"],),
    ).fetchone()
    if row is None:
        _fail("QLI_CREDENTIAL_STATE_UNINITIALIZED")
    if row[0] != request["current_public_key"]:
        _fail("QLI_CREDENTIAL_CURRENT_KEY_MISMATCH")
    try:
        current_expiry = datetime.fromisoformat(str(row[3]).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise CredentialError("QLI_CREDENTIAL_STATE_INVALID") from exc
    expired = current_expiry <= datetime.now(timezone.utc)
    if request["action"] == "renew" and (row[1] != "active" or expired):
        _fail("QLI_CREDENTIAL_RENEWAL_AFTER_EXPIRY" if expired else "QLI_CREDENTIAL_RENEWAL_REVOKED")
    if request["action"] == "rotate" and (row[1] != "active" or expired):
        _fail("QLI_CREDENTIAL_EXPIRED" if expired else "QLI_CREDENTIAL_REVOKED")
    if request["action"] == "revoke" and row[1] == "revoked":
        _fail("QLI_CREDENTIAL_ALREADY_REVOKED")
    replacement = request["replacement_public_key"]
    if request["action"] == "rotate" and replacement == row[0]:
        _fail("QLI_CREDENTIAL_KEY_NOT_REPLACED")
    status = {"rotate": "rotated", "revoke": "revoked", "renew": "renewed"}[request["action"]]
    next_key = replacement if status == "rotated" else row[0]
    next_state = "active" if status in {"rotated", "renewed"} else "revoked"
    next_expiry = request.get("requested_expires_at") if request["action"] == "renew" else row[3]
    response = {
        "status": status, "action": request["action"], "role": request["role"],
        "current_public_key": request["current_public_key"],
        "replacement_public_key": replacement,
        "review_digest": request["review_digest"], "operation_id": request["operation_id"],
        "nonce": request["nonce"], "trust_continuity": True,
        "execution_authorization": False, "request_digest": request_digest,
        "policy_digest": request["policy_digest"], "signature": "", "public_key": "",
    }
    if request["action"] == "renew":
        response["expires_at"] = request["requested_expires_at"]
    response["audit_digest"] = _audit_digest(response)
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    public_key = base64.urlsafe_b64encode(
        key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode("ascii").rstrip("=")
    response["public_key"] = public_key
    response["signature"] = base64.urlsafe_b64encode(key.sign(p.canonical({
        item: value for item, value in response.items() if item not in {"signature", "public_key"}
    }))).decode("ascii").rstrip("=")
    database.execute(
        "UPDATE qtc_credential_state SET public_key=?, state=?, generation=?, updated_at=?, review_digest=?, expires_at=? WHERE role=?",
        (next_key, next_state, int(row[2]) + 1, datetime.now(timezone.utc).isoformat(),
         request["review_digest"], next_expiry, request["role"]),
    )
    database.execute(
        "INSERT INTO qtc_credential_operations(operation_id, request_digest, response) VALUES(?,?,?)",
        (request["operation_id"], request_digest, json.dumps(response, sort_keys=True)),
    )
    database.commit()
    return response


def discover(policy: dict, root: Path | None = None) -> dict:
    """Observe the administrator-owned custodian boundary without mutating it."""
    require_complete_qli_policy(policy)
    config = _config(policy)
    socket_path = Path(config["socket"])
    if root is not None:
        candidate_root = Path(root).expanduser().resolve(strict=True)
        if socket_path.is_relative_to(candidate_root):
            _fail("QLI_CREDENTIAL_SOCKET_SCOPE_INVALID")
    try:
        socket_info = socket_path.lstat()
        parent_info = socket_path.parent.stat()
    except OSError as exc:
        raise CredentialError("QLI_CREDENTIAL_CUSTODIAN_UNAVAILABLE") from exc
    if (not stat.S_ISSOCK(socket_info.st_mode)
            or socket_info.st_uid != int(config["service_uid"])
            or not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
            or parent_info.st_uid != int(config["service_uid"])
            or stat.S_IMODE(parent_info.st_mode) & 0o022):
        _fail("QLI_CREDENTIAL_CUSTODY_INVALID")
    _validate_identity_separation(
        service_uid=int(config["service_uid"]),
        client_uid=int(config["client_uid"]), caller_uid=os.geteuid())
    return {
        "status": "credential_custodian_observed",
        "socket": str(socket_path),
        "service_uid": int(config["service_uid"]),
        "client_uid": int(config["client_uid"]),
        "roles": sorted(config["roles"]),
        "reviewer_key_pin": config["reviewer_public_key"],
        "socket_custody": True,
        "mutation": "requires_role_specific_review_and_signed_readback",
        "execution_authorization": False,
        "production_access": False,
        "sanitized": True,
    }


def initialize_state_as_administrator(path: Path, service_uid: int,
                                      role_public_keys: dict[str, str],
                                      review_digest: str) -> Path:
    """Initialize the existing custodian schema without exporting private keys."""
    if os.geteuid() != 0 or type(service_uid) is not int or service_uid <= 0:
        _fail("QLI_CREDENTIAL_ADMINISTRATOR_INITIALIZATION_REQUIRED")
    if not _hex(review_digest) or not isinstance(role_public_keys, dict):
        _fail("QLI_CREDENTIAL_INITIAL_STATE_INVALID")
    if set(role_public_keys) != ROLES or any(not _hex(value) for value in role_public_keys.values()):
        _fail("QLI_CREDENTIAL_INITIAL_STATE_INVALID")
    path = Path(path)
    if path.is_symlink() or not path.is_absolute() or path.exists():
        _fail("QLI_CREDENTIAL_STATE_DESTINATION_CONFLICT")
    if not path.parent.is_dir() or path.parent.is_symlink():
        _fail("QLI_CREDENTIAL_STATE_PARENT_REQUIRED")
    parent = path.parent.stat()
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_nlink < 2
            or parent.st_uid != 0 or stat.S_IMODE(parent.st_mode) & 0o022):
        _fail("QLI_CREDENTIAL_STATE_PARENT_CUSTODY_INVALID")
    with sqlite3.connect(path) as database:
        database.execute("""CREATE TABLE qtc_credential_state (
            role TEXT PRIMARY KEY, public_key TEXT NOT NULL, state TEXT NOT NULL,
            generation INTEGER NOT NULL, updated_at TEXT NOT NULL, review_digest TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )""")
        database.execute("""CREATE TABLE qtc_credential_operations (
            operation_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, response TEXT NOT NULL
        )""")
        now = datetime.now(timezone.utc).isoformat()
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        database.executemany(
            "INSERT INTO qtc_credential_state(role,public_key,state,generation,updated_at,review_digest,expires_at) VALUES(?,?,?,?,?,?,?)",
            [(role, role_public_keys[role], "active", 1, now, review_digest, expires_at) for role in sorted(ROLES)],
        )
        database.commit()
    os.chown(path, service_uid, -1)
    os.chmod(path, 0o600)
    return path


def request(policy: dict, *, action: str, role: str, current_public_key: str,
            replacement_public_key: str | None, review_digest: str,
            review_attestation: dict | None = None,
            requested_expires_at: str | None = None) -> dict:
    if action not in {"rotate", "revoke", "renew"} or role not in ROLES:
        _fail("QLI_CREDENTIAL_ROLE_UNSUPPORTED")
    if action in {"revoke", "renew"} and replacement_public_key is not None:
        _fail("QLI_CREDENTIAL_REPLACEMENT_UNEXPECTED")
    config = _config(policy)
    if role not in config["roles"]:
        _fail("QLI_CREDENTIAL_ROLE_UNAUTHORIZED")
    if not _hex(current_public_key) or (action == "rotate" and not _hex(replacement_public_key)):
        _fail("QLI_CREDENTIAL_KEY_PIN_INVALID")
    if action == "rotate" and current_public_key == replacement_public_key:
        _fail("QLI_CREDENTIAL_KEY_NOT_REPLACED")
    if action == "renew":
        requested_expires_at = _future_expiry(requested_expires_at)
    if not _hex(review_digest):
        _fail("QLI_CREDENTIAL_REVIEW_REQUIRED")
    if not isinstance(review_attestation, dict):
        _fail("QLI_CREDENTIAL_REVIEW_ATTESTATION_REQUIRED")
    payload = {"schema_version": RENEW_REQUEST_SCHEMA if action == "renew" else REQUEST_SCHEMA,
               "operation_id": secrets.token_hex(16),
               "nonce": secrets.token_hex(32),
               "action": action, "role": role, "current_public_key": current_public_key,
               "replacement_public_key": replacement_public_key if action == "rotate" else None,
               "review_digest": review_digest, "review_attestation": review_attestation,
               "policy_digest": p.digest(policy), "execution_authorization": False,
               "production_access": False}
    if action == "renew":
        payload["requested_expires_at"] = requested_expires_at
    payload["request_digest"] = p.digest(payload)
    response = _socket_exchange(Path(config["socket"]), payload,
                                expected_uid=int(config["service_uid"]),
                                root=Path(policy["checkout"]).expanduser().resolve(strict=True))
    expected_response = {"status", "action", "role", "current_public_key",
                                 "replacement_public_key", "review_digest", "audit_digest",
                                 "trust_continuity", "execution_authorization", "request_digest",
                                 "policy_digest", "operation_id", "nonce", "signature", "public_key"}
    if action == "renew":
        expected_response.add("expires_at")
    if (not isinstance(response, dict)
            or set(response) != expected_response
            or response["action"] != action or response["role"] != role
            or response["current_public_key"] != current_public_key
            or response["review_digest"] != review_digest
            or response["request_digest"] != payload["request_digest"]
            or response["policy_digest"] != payload["policy_digest"]
            or response["operation_id"] != payload["operation_id"]
            or response["nonce"] != payload["nonce"]
            or response["execution_authorization"] is not False
            or response["trust_continuity"] is not True):
        _fail("QLI_CREDENTIAL_CUSTODIAN_RESPONSE_INVALID")
    expected_status = {"rotate": "rotated", "revoke": "revoked", "renew": "renewed"}[action]
    if (response["status"] != expected_status
            or not _hex(response["audit_digest"])
            or response["replacement_public_key"] != (None if action in {"revoke", "renew"} else replacement_public_key)
            or (action == "renew" and response["expires_at"] != requested_expires_at)):
        _fail("QLI_CREDENTIAL_CUSTODIAN_RESPONSE_INVALID")
    if action == "rotate" and response["replacement_public_key"] != replacement_public_key:
        _fail("QLI_CREDENTIAL_REPLACEMENT_MISMATCH")
    if response["audit_digest"] != _audit_digest(response):
        _fail("QLI_CREDENTIAL_AUDIT_BINDING_INVALID")
    if not _hex(config["reviewer_public_key"]):
        _fail("QLI_CREDENTIAL_REVIEWER_KEY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(config["reviewer_public_key"])).verify(
            _decode(response["signature"]),
            p.canonical({key: value for key, value in response.items()
                         if key not in {"signature", "public_key"}}))
        if _decode(response["public_key"]).hex() != config["reviewer_public_key"]:
            _fail("QLI_CREDENTIAL_WRONG_REVIEWER_KEY")
    except CredentialError:
        raise
    except Exception as exc:
        raise CredentialError("QLI_CREDENTIAL_SIGNATURE_INVALID") from exc
    return {**response, "sanitized": True}


def serve() -> None:
    """Run the protected role-specific custodian; never export its key."""
    import qualification_trust_capsule as qtc

    policy, policy_digest = load()
    require_complete_qli_policy(policy)
    qtc_policy, _, checked = qtc.load_provisioning_policy(
        policy, policy_digest, Path(policy["checkout"]), allow_administrator=True)
    service = checked["services"]["credential_custodian"]
    if os.geteuid() != int(service["uid"]):
        _fail("QLI_CREDENTIAL_CUSTODIAN_UID_REQUIRED")
    config = _config(policy)
    socket_path = Path(config["socket"])
    if socket_path != Path(service["socket"]):
        _fail("QLI_CREDENTIAL_CUSTODIAN_ENDPOINT_INVALID")
    key = _private_key(checked["paths"]["state_root"] / "keys" / "credential-custodian.key",
                       os.geteuid())
    if _public_hex(key) != service["public_key"]:
        _fail("QLI_CREDENTIAL_CUSTODIAN_KEY_PIN_CHANGED")
    state_path = checked["paths"]["credential_state"]
    parent = state_path.parent
    if (not parent.is_dir() or not stat.S_ISDIR(parent.stat().st_mode)
            or parent.stat().st_nlink < 2 or parent.stat().st_uid != os.geteuid()
            or stat.S_IMODE(parent.stat().st_mode) & 0o022):
        _fail("QLI_CREDENTIAL_STATE_CUSTODY_INVALID")
    if state_path.is_symlink():
        _fail("QLI_CREDENTIAL_STATE_CUSTODY_INVALID")
    if state_path.exists():
        existing = state_path.stat()
        if (not stat.S_ISREG(existing.st_mode) or existing.st_uid != os.geteuid()
                or existing.st_nlink != 1 or stat.S_IMODE(existing.st_mode) & 0o077):
            _fail("QLI_CREDENTIAL_STATE_CUSTODY_INVALID")
    if socket_path.exists() or socket_path.is_symlink():
        _fail("QLI_CREDENTIAL_CUSTODIAN_SOCKET_EXISTS")
    socket_parent = socket_path.parent
    if (not socket_parent.is_dir() or not stat.S_ISDIR(socket_parent.stat().st_mode)
            or socket_parent.stat().st_nlink < 2 or socket_parent.stat().st_uid != os.geteuid()
            or stat.S_IMODE(socket_parent.stat().st_mode) & 0o022):
        _fail("QLI_CREDENTIAL_CUSTODIAN_SOCKET_CUSTODY_INVALID")
    with sqlite3.connect(state_path) as database:
        database.execute("""CREATE TABLE IF NOT EXISTS qtc_credential_state (
            role TEXT PRIMARY KEY, public_key TEXT NOT NULL, state TEXT NOT NULL,
            generation INTEGER NOT NULL, updated_at TEXT NOT NULL, review_digest TEXT NOT NULL,
            expires_at TEXT
        )""")
        database.execute("""CREATE TABLE IF NOT EXISTS qtc_credential_operations (
            operation_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, response TEXT NOT NULL
        )""")
        columns = {row[1] for row in database.execute("PRAGMA table_info(qtc_credential_state)")}
        if "expires_at" not in columns:
            database.execute("ALTER TABLE qtc_credential_state ADD COLUMN expires_at TEXT")
        fallback = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        database.execute("UPDATE qtc_credential_state SET expires_at=? WHERE expires_at IS NULL OR expires_at=''", (fallback,))
        database.commit()
    state_info = state_path.stat()
    if (state_info.st_uid != os.geteuid() or state_info.st_nlink != 1
            or stat.S_IMODE(state_info.st_mode) & 0o077):
        os.chmod(state_path, 0o600)
        state_info = state_path.stat()
    if (state_info.st_uid != os.geteuid() or state_info.st_nlink != 1
            or stat.S_IMODE(state_info.st_mode) & 0o077):
        _fail("QLI_CREDENTIAL_STATE_CUSTODY_INVALID")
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
                    if uid != int(config["client_uid"]):
                        continue
                    header = connection.recv(4)
                    if len(header) != 4:
                        continue
                    size = struct.unpack("!I", header)[0]
                    if not 0 < size <= MAX_MESSAGE:
                        continue
                    raw = bytearray()
                    while len(raw) < size:
                        chunk = connection.recv(size - len(raw))
                        if not chunk:
                            raise CredentialError("QLI_CREDENTIAL_TRUNCATED_REQUEST")
                        raw.extend(chunk)
                    request_value = p.decode(bytes(raw))
                    current_policy, current_digest = load()
                    if current_digest != policy_digest:
                        raise CredentialError("QLI_CREDENTIAL_POLICY_CHANGED")
                    current_config = _config(current_policy)
                    with sqlite3.connect(state_path) as database:
                        response = _server_request(current_policy, current_config, database, key,
                                                   request_value)
                    encoded = p.canonical(response)
                    connection.sendall(struct.pack("!I", len(encoded)) + encoded)
                except (CredentialError, OSError, TypeError, ValueError, KeyError, sqlite3.Error):
                    continue


def render(value: dict) -> None:
    print(p.canonical(value).decode())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("rotate", "revoke", "renew", "serve"))
    parser.add_argument("--role", choices=sorted(ROLES))
    parser.add_argument("--current-public-key")
    parser.add_argument("--replacement-public-key")
    parser.add_argument("--review-digest")
    parser.add_argument("--review-attestation", type=Path)
    parser.add_argument("--expires-at")
    args = parser.parse_args(argv)
    try:
        policy, _ = load()
        require_complete_qli_policy(policy)
        if args.action == "serve":
            serve()
            return 0
        if (args.role is None or args.current_public_key is None
                or args.review_digest is None or args.review_attestation is None):
            raise CredentialError("QLI_CREDENTIAL_REVIEW_ATTESTATION_REQUIRED")
        review_attestation = p.load_json(args.review_attestation)
        result = request(policy, action=args.action, role=args.role,
                         current_public_key=args.current_public_key,
                         replacement_public_key=args.replacement_public_key,
                         review_digest=args.review_digest,
                         review_attestation=review_attestation,
                         requested_expires_at=args.expires_at)
        render(result)
        return 0
    except (CredentialError, OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "blocked", "reason_code": str(exc) or "QLI_CREDENTIAL_OPERATION_BLOCKED",
                          "execution_authorization": False, "sanitized": True}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
