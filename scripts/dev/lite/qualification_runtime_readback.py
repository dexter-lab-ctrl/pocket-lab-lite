#!/usr/bin/env python3
"""Purpose-limited independent runtime readback for the QL-I signer.

This service is an observer, not a signer and not a command runner.  It owns
the read-only view of one protected qualification runtime and returns a short-
lived, signed observation of the exact checkpoint, preflight and promotion
journal state.  The signer asks this service before issuing promotion or
recovery authority; caller-supplied paths and digests are never used to locate
runtime state.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import struct
import time

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
from dev_storage_fs import absolute_dir, require_private


VERSION = "pocketlab-lite.ql-i-runtime-readback/v1"
MAX_MESSAGE = 96 * 1024
MAX_FILE = 512 * 1024
MAX_CHECKPOINT = 16 * 1024 * 1024
SOCKET_TIMEOUT = 5
HEX64 = re.compile(r"^[a-f0-9]{64}$")
HEX40 = re.compile(r"^[a-f0-9]{40}$")
HEX32 = re.compile(r"^[a-f0-9]{32}$")
HEX24 = re.compile(r"^[a-f0-9]{24}$")
NONCE = re.compile(r"^[a-f0-9]{64}$")


class ReadbackError(ValueError):
    """Sanitized fail-closed observer error."""


def _fail(code: str):
    raise ReadbackError(code)


def _utc(at: datetime | None = None) -> str:
    return (at or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode(value: object) -> bytes:
    if not isinstance(value, str) or len(value) > 512:
        _fail("QLI_READBACK_ENCODING_INVALID")
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (TypeError, ValueError) as exc:
        raise ReadbackError("QLI_READBACK_ENCODING_INVALID") from exc


def _key(path: Path, uid: int):
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or path.stat().st_uid != uid or path.stat().st_nlink != 1
            or stat.S_IMODE(path.stat().st_mode) != 0o600):
        _fail("QLI_READBACK_KEY_CUSTODY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(path.read_bytes())
    except (OSError, TypeError, ValueError, ImportError) as exc:
        raise ReadbackError("QLI_READBACK_KEY_INVALID") from exc


def _public_bytes(key) -> bytes:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def _safe_file(root: Path, relative: str, *, required: bool = True) -> Path | None:
    candidate = Path(relative)
    if (not relative or candidate.is_absolute() or ".." in candidate.parts
            or "." in candidate.parts):
        _fail("QLI_READBACK_PATH_INVALID")
    current = root
    for part in candidate.parts:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            if required:
                _fail("QLI_READBACK_STATE_UNAVAILABLE")
            return None
        except OSError as exc:
            raise ReadbackError("QLI_READBACK_STATE_UNAVAILABLE") from exc
        if stat.S_ISLNK(info.st_mode):
            _fail("QLI_READBACK_SYMLINK_REJECTED")
    try:
        info = current.lstat()
    except OSError as exc:
        raise ReadbackError("QLI_READBACK_STATE_UNAVAILABLE") from exc
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        _fail("QLI_READBACK_STATE_INVALID")
    return current


def _stable_read(path: Path, *, maximum: int, size_error: str) -> bytes:
    """Read one regular file through a stable descriptor and recheck its name."""
    flags = os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
        try:
            before = os.fstat(descriptor)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or not 0 < before.st_size <= maximum):
                _fail(size_error)
            with os.fdopen(os.dup(descriptor), "rb") as stream:
                raw = stream.read(maximum + 1)
            after = os.fstat(descriptor)
            named = os.lstat(path)
            stamp = lambda info: (info.st_dev, info.st_ino, info.st_mode,
                                  info.st_uid, info.st_gid, info.st_nlink,
                                  info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            if (len(raw) != before.st_size or stamp(before) != stamp(after)
                    or stamp(after) != stamp(named)):
                _fail("QLI_READBACK_STATE_CHANGED")
            return raw
        finally:
            os.close(descriptor)
    except ReadbackError:
        raise
    except (OSError, ValueError) as exc:
        raise ReadbackError("QLI_READBACK_STATE_UNAVAILABLE") from exc


def _read_json(root: Path, relative: str, *, required: bool = True) -> tuple[dict, str] | tuple[None, str]:
    path = _safe_file(root, relative, required=required)
    if path is None:
        return None, ""
    try:
        raw = _stable_read(path, maximum=MAX_FILE,
                           size_error="QLI_READBACK_STATE_SIZE_INVALID")
        value = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReadbackError("QLI_READBACK_STATE_INVALID") from exc
    if not isinstance(value, dict):
        _fail("QLI_READBACK_STATE_INVALID")
    return value, hashlib.sha256(raw).hexdigest()


def _runtime_root(policy: dict, run_id: str) -> Path:
    if not HEX32.fullmatch(run_id):
        _fail("QLI_READBACK_RUN_INVALID")
    parent = Path(policy["runtime"]["root_parent"])
    if (not parent.is_absolute() or parent == Path("/")
            or parent.is_symlink() or parent.resolve(strict=True) != parent
            or parent.is_relative_to("/mnt") or parent.is_relative_to("/data")
            or parent.is_relative_to("/sdcard")):
        _fail("QLI_READBACK_ROOT_INVALID")
    root = parent / ("pocketlab-coordinated-runtime-" + run_id[:24])
    if (root.is_symlink() or not root.is_dir()
            or root.resolve(strict=True).parent != parent):
        _fail("QLI_READBACK_RUNTIME_UNAVAILABLE")
    return root


def _validate_request(request: object) -> tuple[str, dict, dict]:
    if (not isinstance(request, dict)
            or set(request) != {"schema_version", "nonce", "operation_id", "purpose",
                                "binding", "claims"}
            or request.get("schema_version") != VERSION
            or not NONCE.fullmatch(str(request.get("nonce")))
            or not HEX32.fullmatch(str(request.get("operation_id")))
            or request.get("purpose") not in {"promotion", "recovery"}
            or not isinstance(request.get("binding"), dict)
            or not isinstance(request.get("claims"), dict)):
        _fail("QLI_READBACK_REQUEST_INVALID")
    binding = request["binding"]
    claims = request["claims"]
    expected_binding_purpose = {
        "promotion": "backend-runtime-promotion",
        "recovery": "backend-runtime-recovery",
    }[request["purpose"]]
    if (binding.get("operation_id") != request["operation_id"]
            or binding.get("purpose") != expected_binding_purpose
            or binding.get("revocation_state") != "active"
            or not HEX32.fullmatch(str(binding.get("qualification_run_id")))
            or binding.get("grant_identity") != claims.get("grant_id")
            or binding.get("target_identity") != claims.get("target_identity")
            or binding.get("candidate_commit") != claims.get("candidate_sha")
            or binding.get("baseline_commit") != claims.get("current_production_sha")
            or not HEX40.fullmatch(str(binding.get("candidate_commit")))
            or not HEX40.fullmatch(str(binding.get("baseline_commit")))
            or not HEX32.fullmatch(str(binding.get("grant_identity")))):
        _fail("QLI_READBACK_BINDING_INVALID")
    if not HEX64.fullmatch(str(claims.get("checkpoint_sha256"))):
        _fail("QLI_READBACK_DIGEST_INVALID")
    if "preflight_sha256" in claims and not HEX64.fullmatch(str(claims["preflight_sha256"])):
        _fail("QLI_READBACK_DIGEST_INVALID")
    if request["purpose"] == "promotion":
        if not HEX64.fullmatch(str(claims.get("artifact_sha256"))):
            _fail("QLI_READBACK_ARTIFACT_INVALID")
    return request["purpose"], binding, claims


def _validate_policy_binding(policy: dict, binding: dict) -> None:
    """Revalidate policy identity at the independent observer boundary."""
    runtime = policy.get("runtime") if isinstance(policy, dict) else None
    expected = {
        "repository": policy.get("repository"),
        "branch": policy.get("branch"),
        "candidate_commit": policy.get("source_head"),
        "candidate_tree": policy.get("source_tree"),
        "baseline_commit": runtime.get("baseline_sha") if isinstance(runtime, dict) else None,
        "workspace_identity": policy.get("workspace"),
        "runtime_identity": policy.get("runtime_identity"),
        "target_identity": policy.get("target_identity"),
        "policy_digest": p.digest(policy),
        "policy_revision": policy.get("policy_revision"),
        "authority_epoch": policy.get("authority_epoch"),
        "delegation_revision": policy.get("delegation_revision"),
        "resource_scope": policy.get("resource_scope"),
        "trusted_key_pins": policy.get("trusted_key_pins"),
    }
    if any(binding.get(key) != value for key, value in expected.items()):
        _fail("QLI_READBACK_POLICY_BINDING_CHANGED")


def observe(policy: dict, request: dict) -> dict:
    """Read only the policy-derived run, checkpoint and journal paths."""
    require_complete_qli_policy(policy)
    purpose, binding, claims = _validate_request(request)
    _validate_policy_binding(policy, binding)
    run_root = _runtime_root(policy, binding["qualification_run_id"])
    manifest, manifest_digest = _read_json(run_root, "qualification-run.json")
    machine = manifest.get("machine_authority")
    if (manifest.get("qli_run_id") != binding["qualification_run_id"]
            or manifest.get("candidate_sha") != binding["candidate_commit"]
            or manifest.get("baseline_sha") != binding["baseline_commit"]
            or not isinstance(machine, dict)
            or machine.get("grant_id") != binding["grant_identity"]
            or machine.get("session_id") != binding["session_identity"]
            or machine.get("principal_id") != binding["principal_identity"]):
        _fail("QLI_READBACK_RUNTIME_BINDING_CHANGED")
    phase = manifest.get("phase")
    allowed_phases = {"machine_checkpoint_ready", "machine_authority_started"}
    if purpose == "recovery":
        allowed_phases |= {"machine_cutover_started", "recovery_required",
                           "recovery_authority_started"}
    if phase not in allowed_phases:
        _fail("QLI_READBACK_RUNTIME_PHASE_INVALID")

    grant = binding["grant_identity"]
    preflight, preflight_digest = _read_json(
        run_root, f"coordinated-cutover/{grant}/preflight.json")
    checkpoint_path = _safe_file(run_root, f"coordinated-cutover/{grant}/checkpoint.sqlite3")
    checkpoint_raw = _stable_read(checkpoint_path, maximum=MAX_CHECKPOINT,
                                  size_error="QLI_READBACK_CHECKPOINT_SIZE_INVALID")
    checkpoint_digest = hashlib.sha256(checkpoint_raw).hexdigest()
    expected_checkpoint = str(claims.get("checkpoint_sha256") or machine.get("checkpoint_sha256") or "")
    expected_preflight = str(claims.get("preflight_sha256") or "")
    if (checkpoint_digest != expected_checkpoint
            or preflight.get("checkpoint_sha256") != checkpoint_digest
            or (expected_preflight and preflight_digest != expected_preflight)
            or preflight.get("scope", {}).get("source_commit") != binding["candidate_commit"]
            or preflight.get("scope", {}).get("baseline_commit") != binding["baseline_commit"]):
        _fail("QLI_READBACK_CHECKPOINT_BINDING_CHANGED")
    artifact = str(claims.get("artifact_sha256") or "")
    backend_artifact = preflight.get("backend_artifact")
    if purpose == "promotion" and (
            not isinstance(backend_artifact, dict)
            or backend_artifact.get("artifact_sha256") != artifact):
        _fail("QLI_READBACK_ARTIFACT_BINDING_CHANGED")

    journal, journal_file_digest = _read_json(
        run_root, f"state/backend-runtime/promotions/{grant}/journal.json", required=False)
    if journal is None:
        journal_state = "not_started"
        journal_digest = p.digest({"status": journal_state, "grant_id": grant})
        journal_phase = None
        journal_status = None
    else:
        if (journal.get("schema") != "pocketlab.backend-promotion-journal/v1"
                or journal.get("grant_id") != grant
                or journal.get("candidate_sha") not in {None, binding["candidate_commit"]}
                or journal.get("current_production_sha") not in {None, binding["baseline_commit"]}):
            _fail("QLI_READBACK_JOURNAL_BINDING_CHANGED")
        journal_checkpoint = str(journal.get("checkpoint_sha256") or "")
        if journal_checkpoint and journal_checkpoint != checkpoint_digest:
            _fail("QLI_READBACK_JOURNAL_CHECKPOINT_CHANGED")
        journal_state = "present"
        journal_digest = journal_file_digest
        journal_phase = str(journal.get("phase") or "") or None
        journal_status = str(journal.get("status") or "") or None

    active, active_digest = _read_json(
        run_root, "state/backend-runtime/active.json", required=False)
    active = active if isinstance(active, dict) else None
    state_payload = {
        "manifest_digest": manifest_digest,
        "manifest_phase": manifest.get("phase"),
        "machine_state": machine.get("state"),
        "checkpoint_digest": checkpoint_digest,
        "preflight_digest": preflight_digest,
        "journal_digest": journal_digest,
        "journal_state": journal_state,
        "active_digest": active_digest or None,
        "active_source_commit": active.get("source_commit") if active else None,
        "active_artifact_sha256": active.get("artifact_sha256") if active else None,
    }
    observation = {
        "schema_version": VERSION,
        "operation_id": request["operation_id"],
        "purpose": purpose,
        "qualification_run_id": binding["qualification_run_id"],
        "grant_id": grant,
        "candidate_sha": binding["candidate_commit"],
        "current_production_sha": binding["baseline_commit"],
        "artifact_sha256": artifact or preflight.get("scope", {}).get("source_sha256"),
        "checkpoint_sha256": checkpoint_digest,
        "preflight_sha256": preflight_digest,
        "journal_digest": journal_digest,
        "journal_state": journal_state,
        "journal_phase": journal_phase,
        "journal_status": journal_status,
        "state_digest": p.digest(state_payload),
        "observed_at": _utc(),
        "sanitized": True,
    }
    return observation


def _sign_observation(policy: dict, request: dict, observation: dict, key) -> dict:
    body = {
        "schema": VERSION,
        "status": "observed",
        "request_nonce": request["nonce"],
        "operation_id": request["operation_id"],
        "purpose": request["purpose"],
        "binding_digest": p.digest(request["binding"]),
        "observation": observation,
        "issued_at": _utc(),
        "expires_at": _utc(datetime.now(timezone.utc) + timedelta(seconds=30)),
    }
    return {**body, "signature": _b64(key.sign(p.canonical(body))),
            "public_key": _b64(_public_bytes(key)), "sanitized": True}


def verify_response(response: dict, *, request: dict, policy: dict) -> dict:
    require_complete_qli_policy(policy)
    purpose, binding, claims = _validate_request(request)
    _validate_policy_binding(policy, binding)
    authority = policy["authority"]
    expected_key = authority["runtime_observer_public_key"]
    if (not isinstance(response, dict)
            or set(response) != {"schema", "status", "request_nonce", "operation_id",
                                 "purpose", "binding_digest", "observation", "issued_at",
                                 "expires_at", "signature", "public_key", "sanitized"}
            or response.get("schema") != VERSION
            or response.get("status") != "observed"
            or response.get("request_nonce") != request["nonce"]
            or response.get("operation_id") != request["operation_id"]
            or response.get("purpose") != purpose
            or response.get("binding_digest") != p.digest(binding)
            or response.get("sanitized") is not True
            or not HEX64.fullmatch(str(expected_key))
            or _decode(response.get("public_key")).hex() != expected_key):
        _fail("QLI_READBACK_RESPONSE_INVALID")
    try:
        expiry = datetime.fromisoformat(str(response["expires_at"]).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError, OverflowError) as exc:
        raise ReadbackError("QLI_READBACK_EXPIRY_INVALID") from exc
    if expiry <= time.time() or expiry > time.time() + 60:
        _fail("QLI_READBACK_EXPIRED")
    observation = response.get("observation")
    if (not isinstance(observation, dict)
            or observation.get("operation_id") != request["operation_id"]
            or observation.get("purpose") != purpose
            or observation.get("qualification_run_id") != binding["qualification_run_id"]
            or observation.get("grant_id") != binding["grant_identity"]
            or observation.get("candidate_sha") != claims["candidate_sha"]
            or observation.get("current_production_sha") != claims["current_production_sha"]
            or observation.get("checkpoint_sha256") != claims.get("checkpoint_sha256")
            or (claims.get("preflight_sha256") is not None
                and observation.get("preflight_sha256") != claims["preflight_sha256"])
            or (purpose == "promotion" and observation.get("artifact_sha256") != claims.get("artifact_sha256"))):
        _fail("QLI_READBACK_RESPONSE_BINDING_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(expected_key)).verify(
            _decode(response["signature"]),
            p.canonical({key: value for key, value in response.items()
                         if key not in {"signature", "public_key", "sanitized"}}))
    except Exception as exc:
        raise ReadbackError("QLI_READBACK_SIGNATURE_INVALID") from exc
    return observation


def _exchange(path: Path, request: dict, *, expected_uid: int) -> dict:
    if not path.is_absolute() or path.is_symlink():
        _fail("QLI_READBACK_SOCKET_INVALID")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
            stream.settimeout(SOCKET_TIMEOUT)
            stream.connect(str(path))
            _, uid, _ = struct.unpack("3i", stream.getsockopt(
                socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
            if uid != expected_uid:
                _fail("QLI_READBACK_PEER_INVALID")
            raw = p.canonical(request)
            if len(raw) > MAX_MESSAGE:
                _fail("QLI_READBACK_MESSAGE_LIMIT")
            stream.sendall(struct.pack("!I", len(raw)) + raw)
            header = stream.recv(4)
            if len(header) != 4:
                _fail("QLI_READBACK_TRUNCATED_RESPONSE")
            size = struct.unpack("!I", header)[0]
            if not 0 < size <= MAX_MESSAGE:
                _fail("QLI_READBACK_MESSAGE_LIMIT")
            data = bytearray()
            while len(data) < size:
                chunk = stream.recv(size - len(data))
                if not chunk:
                    _fail("QLI_READBACK_TRUNCATED_RESPONSE")
                data.extend(chunk)
            value = p.decode(bytes(data))
            if not isinstance(value, dict):
                _fail("QLI_READBACK_RESPONSE_INVALID")
            return value
    except ReadbackError:
        raise
    except (OSError, TypeError, ValueError) as exc:
        raise ReadbackError("QLI_READBACK_UNAVAILABLE") from exc


def request(policy: dict, binding: dict, claims: dict, purpose: str) -> dict:
    authority = policy["authority"]
    nonce = __import__("secrets").token_hex(32)
    document = {"schema_version": VERSION, "nonce": nonce,
                "operation_id": binding["operation_id"], "purpose": purpose,
                "binding": binding, "claims": claims}
    _validate_request(document)
    response = _exchange(Path(authority["runtime_observer_socket"]), document,
                         expected_uid=int(authority["runtime_observer_service_uid"]))
    observation = verify_response(response, request=document, policy=policy)
    return {"observation": observation, "response": response,
            "observation_digest": p.digest(observation),
            "journal_digest": observation["journal_digest"],
            "state_digest": observation["state_digest"],
            "sanitized": True}


def serve(policy: dict, policy_digest: str, *, socket_path: Path, key_path: Path) -> None:
    require_complete_qli_policy(policy)
    authority = policy["authority"]
    if os.geteuid() != int(authority["runtime_observer_service_uid"]):
        _fail("QLI_READBACK_SERVICE_UID_REQUIRED")
    if socket_path.expanduser().resolve(strict=False) != Path(authority["runtime_observer_socket"]):
        _fail("QLI_READBACK_ENDPOINT_POLICY_MISMATCH")
    key = _key(key_path, os.geteuid())
    if _public_bytes(key).hex() != authority["runtime_observer_public_key"]:
        _fail("QLI_READBACK_KEY_PIN_CHANGED")
    with absolute_dir(socket_path.parent) as parent:
        if os.fstat(parent).st_uid != os.geteuid() or stat.S_IMODE(os.fstat(parent).st_mode) & 0o022:
            _fail("QLI_READBACK_SOCKET_CUSTODY_INVALID")
    if socket_path.exists() or socket_path.is_symlink():
        _fail("QLI_READBACK_SOCKET_EXISTS")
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
                    if uid != int(authority["signer_service_uid"]):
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
                            raise ReadbackError("QLI_READBACK_TRUNCATED_REQUEST")
                        data.extend(chunk)
                    request_document = p.decode(bytes(data))
                    current_policy, current_digest = load()
                    if current_digest != policy_digest:
                        raise ReadbackError("QLI_READBACK_POLICY_CHANGED")
                    observation = observe(current_policy, request_document)
                    raw = p.canonical(_sign_observation(
                        current_policy, request_document, observation, key))
                    connection.sendall(struct.pack("!I", len(raw)) + raw)
                except (ReadbackError, OSError, TypeError, ValueError, KeyError):
                    continue


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("serve",))
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--socket", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        policy, policy_digest = load()
        serve(policy, policy_digest, socket_path=args.socket, key_path=args.key)
        return 0
    except (ReadbackError, OSError, ValueError, TypeError, KeyError, KeyboardInterrupt) as exc:
        print("QL-I runtime readback blocked:", str(exc) or type(exc).__name__)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
