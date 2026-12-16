#!/usr/bin/env python3
"""Role-specific QL-I persistent credential lifecycle client."""
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import re
import stat
import sys

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
from qualification_independent_authority import _socket_exchange


ROLES = {
    "anchor", "reviewer", "publisher", "trusted-time", "promotion", "recovery",
}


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
    return p.digest({key: value[key] for key in (
        "status", "action", "role", "current_public_key", "replacement_public_key",
        "review_digest", "trust_continuity", "request_digest", "policy_digest")})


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
            or parent_info.st_uid != int(config["service_uid"])
            or stat.S_IMODE(parent_info.st_mode) & 0o022
            or int(config["service_uid"]) == os.geteuid()
            or int(config["client_uid"]) != os.geteuid()):
        _fail("QLI_CREDENTIAL_CUSTODY_INVALID")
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


def request(policy: dict, *, action: str, role: str, current_public_key: str,
            replacement_public_key: str | None, review_digest: str) -> dict:
    if action not in {"rotate", "revoke"} or role not in ROLES:
        _fail("QLI_CREDENTIAL_ROLE_UNSUPPORTED")
    if action == "revoke" and replacement_public_key is not None:
        _fail("QLI_CREDENTIAL_REPLACEMENT_UNEXPECTED")
    config = _config(policy)
    if role not in config["roles"]:
        _fail("QLI_CREDENTIAL_ROLE_UNAUTHORIZED")
    if not _hex(current_public_key) or (action == "rotate" and not _hex(replacement_public_key)):
        _fail("QLI_CREDENTIAL_KEY_PIN_INVALID")
    if action == "rotate" and current_public_key == replacement_public_key:
        _fail("QLI_CREDENTIAL_KEY_NOT_REPLACED")
    if not _hex(review_digest):
        _fail("QLI_CREDENTIAL_REVIEW_REQUIRED")
    payload = {"schema_version": "pocketlab-lite.qli-credential-request/v1",
               "action": action, "role": role, "current_public_key": current_public_key,
               "replacement_public_key": replacement_public_key if action == "rotate" else None,
               "review_digest": review_digest, "policy_digest": p.digest(policy),
               "execution_authorization": False}
    payload["request_digest"] = p.digest(payload)
    response = _socket_exchange(Path(config["socket"]), payload,
                                expected_uid=int(config["service_uid"]),
                                root=Path(policy["checkout"]).expanduser().resolve(strict=True))
    if (not isinstance(response, dict)
            or set(response) != {"status", "action", "role", "current_public_key",
                                 "replacement_public_key", "review_digest", "audit_digest",
                                 "trust_continuity", "execution_authorization", "request_digest",
                                 "policy_digest", "signature", "public_key"}
            or response["action"] != action or response["role"] != role
            or response["current_public_key"] != current_public_key
            or response["review_digest"] != review_digest
            or response["request_digest"] != payload["request_digest"]
            or response["policy_digest"] != payload["policy_digest"]
            or response["execution_authorization"] is not False
            or response["trust_continuity"] is not True):
        _fail("QLI_CREDENTIAL_CUSTODIAN_RESPONSE_INVALID")
    if (response["status"] != ("rotated" if action == "rotate" else "revoked")
            or not _hex(response["audit_digest"])
            or response["replacement_public_key"] != (None if action == "revoke" else replacement_public_key)):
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


def render(value: dict) -> None:
    print(p.canonical(value).decode())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("rotate", "revoke"))
    parser.add_argument("--role", required=True, choices=sorted(ROLES))
    parser.add_argument("--current-public-key", required=True)
    parser.add_argument("--replacement-public-key")
    parser.add_argument("--review-digest", required=True)
    args = parser.parse_args(argv)
    try:
        policy, _ = load()
        require_complete_qli_policy(policy)
        result = request(policy, action=args.action, role=args.role,
                         current_public_key=args.current_public_key,
                         replacement_public_key=args.replacement_public_key,
                         review_digest=args.review_digest)
        render(result)
        return 0
    except (CredentialError, OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "blocked", "reason_code": str(exc) or "QLI_CREDENTIAL_OPERATION_BLOCKED",
                          "execution_authorization": False, "sanitized": True}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
