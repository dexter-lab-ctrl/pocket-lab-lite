#!/usr/bin/env python3
"""Purpose-limited delegated candidate-eligibility authority.

This service is deliberately narrower than the administrator boundary.  It
does not install software, change policy, access independent evidence keys or
accept a candidate-selected path.  It verifies the protected policy and
trusted bundle, compares the requested source with the fixed checkout, and
issues only a short-lived exact-source candidate record.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import os
import pwd
import socket
import sqlite3
import stat
import struct

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
import qualification_trust_capsule as qtc


MAX_MESSAGE = 96 * 1024
SOCKET_TIMEOUT = 5
REQUEST_KEYS = {
    "schema_version", "request_id", "policy_digest", "repository", "branch",
    "candidate_source", "baseline_commit", "artifact_digests",
    "trusted_bundle_digest", "production_access", "qualification_execution",
}


def _private_key(path: Path, owner: int):
    if path.is_symlink() or not path.is_file():
        raise qtc.QTCError("QTC_DELEGATED_KEY_UNAVAILABLE")
    info = path.stat()
    if (info.st_uid != owner or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise qtc.QTCError("QTC_DELEGATED_KEY_CUSTODY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        raw = path.read_bytes()
        if len(raw) != 32:
            raise qtc.QTCError("QTC_DELEGATED_KEY_INVALID")
        return Ed25519PrivateKey.from_private_bytes(raw)
    except qtc.QTCError:
        raise
    except ImportError as exc:
        raise qtc.QTCError("QTC_SIGNATURE_VERIFICATION_UNAVAILABLE") from exc
    except (OSError, TypeError, ValueError) as exc:
        raise qtc.QTCError("QTC_DELEGATED_KEY_INVALID") from exc


def _public_hex(key) -> str:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _read_frame(connection: socket.socket) -> dict:
    header = connection.recv(4)
    if len(header) != 4:
        raise qtc.QTCError("QTC_DELEGATED_REQUEST_INVALID")
    size = struct.unpack("!I", header)[0]
    if not 0 < size <= MAX_MESSAGE:
        raise qtc.QTCError("QTC_DELEGATED_MESSAGE_LIMIT")
    data = bytearray()
    while len(data) < size:
        chunk = connection.recv(size - len(data))
        if not chunk:
            raise qtc.QTCError("QTC_DELEGATED_REQUEST_INVALID")
        data.extend(chunk)
    value = p.decode(bytes(data))
    if not isinstance(value, dict):
        raise qtc.QTCError("QTC_DELEGATED_REQUEST_INVALID")
    return value


def _record(policy: dict, qli_policy: dict, qli_digest: str, checked: dict,
            bundle: dict, request: dict, key) -> dict:
    if (set(request) != REQUEST_KEYS or request["schema_version"] != qtc.DELEGATED_REQUEST_VERSION
            or not qtc._hex(request["request_id"], 32)
            or request["policy_digest"] != p.digest(policy)
            or request["repository"] != qtc.REPOSITORY or request["branch"] != qtc.BRANCH
            or request["production_access"] is not False
            or request["qualification_execution"] != "not_started"
            or request["baseline_commit"] != checked["candidate"]["baseline_commit"]
            or request["trusted_bundle_digest"] != bundle["approval_digest"]):
        raise qtc.QTCError("QTC_DELEGATED_REQUEST_SCOPE_INVALID")
    source = request["candidate_source"]
    # The delegated service is intentionally not granted traversal of the
    # executor-owned checkout.  The signed QTC policy is its authoritative
    # source binding; the executor-side caller has already performed the
    # clean-worktree identity check before delegation.
    actual = {
        "repository": qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "commit": qli_policy["source_head"],
        "tree": qli_policy["source_tree"],
        "dirty": False,
    }
    if (not isinstance(source, dict)
            or set(source) != {"repository", "branch", "commit", "tree", "dirty"}
            or source["repository"] not in {
                qtc.REPOSITORY, "https://github.com/" + qtc.REPOSITORY}
            or source["branch"] != qtc.BRANCH or source["dirty"] is not False
            or source["commit"] != actual["commit"]
            or source["tree"] != actual["tree"]
            or not qtc._hex(source["commit"], 40) or not qtc._hex(source["tree"], 40)):
        raise qtc.QTCError("QTC_DELEGATED_SOURCE_BINDING_INVALID")
    artifacts = request["artifact_digests"]
    if (not isinstance(artifacts, dict) or not artifacts
            or any(not isinstance(name, str) or not qtc._hex(value, 64)
                   for name, value in artifacts.items())):
        raise qtc.QTCError("QTC_DELEGATED_ARTIFACTS_INVALID")
    _, artifact_manifest_digest = qtc.request_artifact_observation(
        qli_policy, qli_digest, policy, checked, source, artifacts, bundle)
    delegated = checked["delegated_authority"]
    now = datetime.now(timezone.utc)
    if delegated["revoked"] is not False or qtc._instant(delegated["expires_at"]) <= now:
        raise qtc.QTCError("QTC_DELEGATION_EXPIRED_OR_REVOKED")
    expires = min(qtc._instant(policy["expires_at"]), qtc._instant(delegated["expires_at"]))
    expires = min(expires, now + timedelta(minutes=15))
    record = {
        "schema_version": "pocketlab-lite.qtc-candidate-eligibility/v1",
        "repository": qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "candidate_commit": source["commit"],
        "candidate_tree": source["tree"],
        "baseline_commit": checked["candidate"]["baseline_commit"],
        "workspace_identity": qli_policy["workspace"],
        "artifact_digests": artifacts,
        "trusted_bundle_digest": bundle["approval_digest"],
        "policy_revision": policy["policy_revision"],
        "authority_epoch": policy["authority_epoch"],
        "delegation_revision": policy["delegation_revision"],
        "environment": "development-only",
        "expires_at": qtc._utc(expires),
        "revoked": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "approver_key_id": delegated["key_id"],
        "delegation_scope_digest": delegated["scope_digest"],
        "artifact_manifest_digest": artifact_manifest_digest,
        "signature": "",
    }
    record["signature"] = base64.urlsafe_b64encode(
        key.sign(p.canonical(qtc._signed_body(record)))).decode("ascii").rstrip("=")
    return record


def initialize_ledger_as_administrator(path: Path, service_uid: int) -> Path:
    """Create the fixed replay ledger before the delegated service starts."""
    if os.geteuid() != 0 or type(service_uid) is not int or service_uid <= 0:
        raise qtc.QTCError("QTC_DELEGATED_ADMINISTRATOR_INITIALIZATION_REQUIRED")
    path = Path(path)
    if path.is_symlink() or not path.is_absolute() or path.exists():
        raise qtc.QTCError("QTC_DELEGATED_STATE_DESTINATION_CONFLICT")
    if not path.parent.is_dir() or path.parent.is_symlink():
        raise qtc.QTCError("QTC_DELEGATED_STATE_PARENT_REQUIRED")
    parent = path.parent.stat()
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_nlink < 2
            or parent.st_uid != 0 or stat.S_IMODE(parent.st_mode) & 0o022):
        raise qtc.QTCError("QTC_DELEGATED_STATE_PARENT_CUSTODY_INVALID")
    with sqlite3.connect(path) as ledger:
        ledger.execute("CREATE TABLE qtc_delegated_requests (request_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, response TEXT NOT NULL)")
        ledger.commit()
    os.chown(path, service_uid, -1)
    os.chmod(path, 0o600)
    return path


def _executor_gid(executor_uid: int) -> int:
    try:
        account = pwd.getpwuid(int(executor_uid))
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise qtc.QTCError("QTC_EXECUTOR_IDENTITY_INVALID") from exc
    if account.pw_uid != int(executor_uid) or account.pw_gid <= 0:
        raise qtc.QTCError("QTC_EXECUTOR_IDENTITY_INVALID")
    return int(account.pw_gid)


def serve() -> None:
    qli_policy, qli_digest = load()
    require_complete_qli_policy(qli_policy)
    policy, policy_digest, checked = qtc.load_provisioning_policy(
        qli_policy, qli_digest, Path(qli_policy["checkout"]))
    service = checked["services"]["delegated_authority"]
    if os.geteuid() != service["uid"]:
        raise qtc.QTCError("QTC_DELEGATED_SERVICE_UID_REQUIRED")
    key_path = checked["paths"]["state_root"] / "keys" / "delegated-authority.key"
    key = _private_key(key_path, service["uid"])
    if _public_hex(key) != checked["delegated_authority"]["public_key"]:
        raise qtc.QTCError("QTC_DELEGATED_KEY_PIN_CHANGED")
    bundle = qtc.verify_trusted_bundle(policy, checked)
    path = Path(service["socket"])
    qtc._directory(path.parent, owner=service["uid"], code="QTC_DELEGATED_ENDPOINT_CUSTODY_INVALID")
    if path.exists() or path.is_symlink():
        raise qtc.QTCError("QTC_DELEGATED_ENDPOINT_EXISTS")
    executor_gid = _executor_gid(qli_policy["executor_uid"])
    ledger_path = checked["paths"]["delegated_state"] / "requests.sqlite3"
    qtc._directory(ledger_path.parent, owner=service["uid"], code="QTC_DELEGATED_STATE_CUSTODY_INVALID")
    with sqlite3.connect(ledger_path) as ledger:
        ledger.execute("CREATE TABLE IF NOT EXISTS qtc_delegated_requests (request_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, response TEXT NOT NULL)")
        columns = {row[1] for row in ledger.execute("PRAGMA table_info(qtc_delegated_requests)")}
        if "request_digest" not in columns:
            ledger.execute("ALTER TABLE qtc_delegated_requests ADD COLUMN request_digest TEXT")
        ledger.commit()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(path))
        # The fixed executor must be able to reach this endpoint.  The unit
        # grants this service only the executor's primary group so it can set
        # this narrow socket ACL; SO_PEERCRED below remains the authoritative
        # request-admission check and rejects every other UID.
        os.chown(path, service["uid"], executor_gid)
        os.chmod(path, 0o660)
        listener.listen(4)
        while True:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(SOCKET_TIMEOUT)
                try:
                    _, uid, _ = struct.unpack("3i", connection.getsockopt(
                        socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                    request = _read_frame(connection)
                    # Reopen both protected policies and the approved bundle
                    # for every admission, including replay readback.  A
                    # long-lived service must not keep stale authority,
                    # delegation, expiry, revocation, or bundle state.
                    live_qli_policy, live_qli_digest = load()
                    require_complete_qli_policy(live_qli_policy)
                    if uid != int(live_qli_policy["executor_uid"]):
                        continue
                    if _executor_gid(live_qli_policy["executor_uid"]) != executor_gid:
                        raise qtc.QTCError("QTC_DELEGATED_EXECUTOR_BINDING_CHANGED")
                    live_policy, live_policy_digest, live_checked = qtc.load_provisioning_policy(
                        live_qli_policy, live_qli_digest,
                        Path(live_qli_policy["checkout"]))
                    if (live_checked["services"]["delegated_authority"]["uid"]
                            != service["uid"]
                            or live_checked["services"]["delegated_authority"]["public_key"]
                            != service["public_key"]):
                        raise qtc.QTCError("QTC_DELEGATED_SERVICE_BINDING_CHANGED")
                    if request.get("policy_digest") != live_policy_digest:
                        raise qtc.QTCError("QTC_DELEGATED_POLICY_CHANGED")
                    live_bundle = qtc.verify_trusted_bundle(live_policy, live_checked)
                    with sqlite3.connect(ledger_path) as database:
                        request_digest = p.digest(request)
                        prior = database.execute(
                            "SELECT request_digest,response FROM qtc_delegated_requests WHERE request_id=?",
                            (request.get("request_id"),)).fetchone()
                        if prior is not None:
                            if prior[0] != request_digest:
                                raise qtc.QTCError("QTC_DELEGATED_REQUEST_REPLAY")
                            response = json.loads(prior[1])
                        else:
                            record = _record(live_policy, live_qli_policy, live_qli_digest,
                                             live_checked, live_bundle, request, key)
                            response = {
                                "schema_version": qtc.DELEGATED_RESPONSE_VERSION,
                                "status": "ELIGIBLE", "request_id": request["request_id"],
                                "policy_digest": live_policy_digest, "record": record,
                                "execution_authorization": False, "production_access": False,
                                "sanitized": True,
                            }
                            database.execute(
                                "INSERT INTO qtc_delegated_requests(request_id,request_digest,response) VALUES(?,?,?)",
                                (request["request_id"], request_digest,
                                 json.dumps(response, sort_keys=True)))
                            database.commit()
                    raw = p.canonical(response)
                    connection.sendall(struct.pack("!I", len(raw)) + raw)
                except (qtc.QTCError, OSError, TypeError, ValueError, KeyError, sqlite3.Error):
                    continue


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("serve",))
    args = parser.parse_args(argv)
    try:
        serve()
    except (qtc.QTCError, OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        print("QTC delegated authority blocked:", str(exc) or "QTC_DELEGATED_BLOCKED")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
