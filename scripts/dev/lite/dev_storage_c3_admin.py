#!/usr/bin/env python3
"""Bounded C3 development trust administrator.

This module is an interface for an already-authorized administrator; it is not
an authority escalator.  It refuses to create operating-system identities or
to use the developer UID as both sides of transport.  The administrator must
run under the service owner UID, use an already existing distinct client UID,
and provide a separate disposable administrator key.  The resulting state,
service key and socket directory remain outside the repository.

The client-side observation transcript contains only digests and sanitized
results.  The administrator signs that exact transcript after checking the
real socket exchange.  No private key or raw response is copied into C3
evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import pwd
import stat
import sys

import dev_storage_anchor_service as anchor_service
import dev_storage_c3_authority as authority
import dev_storage_policy as p
import dev_storage_c2_c3_handoff as handoff
import dev_storage_trust_anchor as trust_anchor
from dev_storage_fs import absolute_dir, require_private
from dev_storage_planning import now_utc


CONFIG_VERSION = "pocketlab-lite.p4-c3-admin-provisioning/v1"
OBSERVATION_VERSION = "pocketlab-lite.p4-c3-trust-observation/v1"
PROOF_VERSION = "pocketlab-lite.p4-c3-trust-proof/v1"
OBSERVATION_NAME = "exchange-observations.json"
EXCHANGE_NAMES = (
    "read", "prepare", "commit", "reconcile", "unavailable_readback",
    "conflicting_readback", "cross_uid_authentication", "socket_ownership",
    "old_response_rejection", "exact_retry_after_response_loss",
    "authority_restart", "no_secret_logging",
)


def _hex(value, length):
    return isinstance(value, str) and len(value) == length and all(
        char in "0123456789abcdef" for char in value
    )


def _outside(path):
    return handoff._outside(Path(path))


def _private_existing(path):
    path = _outside(path)
    if path.is_symlink() or not path.is_dir():
        raise p.PolicyError("P4_C3_ADMIN_PRIVATE_DIRECTORY_REQUIRED")
    with absolute_dir(path) as fd:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o027:
            raise p.PolicyError("P4_C3_ADMIN_PRIVATE_DIRECTORY_REQUIRED")
    return path


def _shared_existing(path):
    """Read a service-owned config root from a reviewed client group."""
    path = _outside(path)
    if path.is_symlink() or not path.is_dir():
        raise p.PolicyError("P4_C3_ADMIN_PRIVATE_DIRECTORY_REQUIRED")
    info = path.stat()
    if stat.S_IMODE(info.st_mode) & 0o027:
        raise p.PolicyError("P4_C3_ADMIN_PRIVATE_DIRECTORY_REQUIRED")
    return path


def _new_private_directory(path, mode=0o700):
    path = _outside(path)
    if path.exists() or path.is_symlink():
        raise p.PolicyError("P4_C3_ADMIN_DESTINATION_CONFLICT")
    if not path.parent.is_dir() or path.parent.is_symlink():
        raise p.PolicyError("P4_C3_ADMIN_PARENT_REQUIRED")
    path.mkdir(mode=mode)
    os.chmod(path, mode)
    return path


def _write_new(path, value, mode=0o600):
    path = _outside(path)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise p.PolicyError("P4_C3_ADMIN_DESTINATION_CONFLICT")
    with path.open("xb") as stream:
        stream.write(p.canonical(value))
    os.chmod(path, mode)
    return path


def _read_private_key(path):
    path = _outside(path)
    if path.is_symlink() or not path.is_file():
        raise p.PolicyError("P4_C3_ADMIN_KEY_REQUIRED")
    info = path.stat()
    if (info.st_uid != os.geteuid() or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) & 0o077):
        raise p.PolicyError("P4_C3_ADMIN_KEY_NOT_PRIVATE")
    raw = path.read_bytes()
    if len(raw) != 32:
        raise p.PolicyError("P4_C3_ADMIN_KEY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(raw)
    except (TypeError, ValueError) as exc:
        raise p.PolicyError("P4_C3_ADMIN_KEY_INVALID") from exc


def _public_key(key):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _key_file(path, key):
    path = _outside(path)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise p.PolicyError("P4_C3_ADMIN_DESTINATION_CONFLICT")
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
    raw = key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    if len(raw) != 32:
        raise p.PolicyError("P4_C3_ADMIN_KEY_INVALID")
    with path.open("xb") as stream:
        stream.write(raw)
    os.chmod(path, 0o600)
    return path


def _client_identity(client_uid, service_uid):
    if type(client_uid) is not int or client_uid < 1 or client_uid == service_uid:
        raise p.PolicyError("P4_C3_ADMIN_UIDS_NOT_DISTINCT")
    try:
        client = pwd.getpwuid(client_uid)
    except KeyError as exc:
        raise p.PolicyError("P4_C3_ADMIN_CLIENT_UID_NOT_PROVISIONED") from exc
    try:
        service = pwd.getpwuid(service_uid)
        groups = os.getgrouplist(client.pw_name, client.pw_gid)
    except (KeyError, OSError) as exc:
        raise p.PolicyError("P4_C3_ADMIN_UID_GROUP_UNAVAILABLE") from exc
    if service.pw_gid not in groups:
        raise p.PolicyError("P4_C3_ADMIN_CLIENT_GROUP_REQUIRED")
    return client, service


def _config(root):
    root = _shared_existing(root)
    path = root / "provisioning.json"
    if path.is_symlink() or not path.is_file():
        raise p.PolicyError("P4_C3_ADMIN_PROVISIONING_REQUIRED")
    root_info = root.stat()
    if path.stat().st_uid != root_info.st_uid or stat.S_IMODE(path.stat().st_mode) & 0o007:
        raise p.PolicyError("P4_C3_ADMIN_PROVISIONING_INVALID")
    try:
        value = p.decode(path.read_bytes())
    except (OSError, TypeError, ValueError) as exc:
        raise p.PolicyError("P4_C3_ADMIN_PROVISIONING_INVALID") from exc
    if not isinstance(value, dict) or value.get("schema_version") != CONFIG_VERSION:
        raise p.PolicyError("P4_C3_ADMIN_PROVISIONING_INVALID")
    if value.get("root_digest") != p.digest({
            "workspace": value.get("workspace"),
            "service_uid": value.get("service_uid"),
            "client_uid": value.get("client_uid"),
            "service_key_id": value.get("service_key_id"),
            "administrator_key_id": value.get("administrator_key_id"),
            "socket_path_digest": value.get("socket_path_digest"),
        }):
        raise p.PolicyError("P4_C3_ADMIN_PROVISIONING_CHANGED")
    if value.get("state_dir") != "state" or value.get("key_dir") != "keys":
        raise p.PolicyError("P4_C3_ADMIN_PROVISIONING_INVALID")
    if value.get("service_uid") != root_info.st_uid:
        raise p.PolicyError("P4_C3_ADMIN_PROVISIONING_OWNER_INVALID")
    return root, value


def clone_provisioning(root, source_root, *, socket_path):
    """Create a fresh ledger root while retaining the reviewed service key."""
    source_root, source = _config(source_root)
    if os.geteuid() != source["service_uid"]:
        raise p.PolicyError("P4_C3_ADMIN_SERVICE_UID_NOT_AUTHORIZED")
    root = _outside(root)
    socket_path = _outside(socket_path)
    if (not socket_path.is_absolute() or socket_path.is_relative_to(root)
            or len(os.fsencode(socket_path)) >= 104):
        raise p.PolicyError("P4_C3_ADMIN_SOCKET_PATH_INVALID")
    root = _new_private_directory(root, 0o750)
    state = _new_private_directory(root / "state", 0o700)
    keys = _new_private_directory(root / "keys", 0o700)
    transport = _new_private_directory(root.parent / (root.name + ".transport"), 0o750)
    source_key = source_root / source["key_dir"] / "service.key"
    service_key = _read_private_key(source_key)
    service_key_path = _key_file(keys / "service.key", service_key)
    anchor_service.open_database(state, source["workspace"], initialize=True).db.close()
    body = {**source, "socket_path": str(socket_path),
            "socket_path_digest": hashlib.sha256(os.fsencode(socket_path)).hexdigest(),
            "state_dir": "state", "key_dir": "keys", "created_at": now_utc()}
    body["root_digest"] = p.digest({
        "workspace": body["workspace"], "service_uid": body["service_uid"],
        "client_uid": body["client_uid"], "service_key_id": body["service_key_id"],
        "administrator_key_id": body["administrator_key_id"],
        "socket_path_digest": body["socket_path_digest"],
    })
    _write_new(root / "provisioning.json", body, 0o640)
    return {
        "status": "C3_DEVELOPMENT_TRUST_CLONED", "root": str(root),
        "socket": str(socket_path), "service_key_path": str(service_key_path),
        "service_uid": body["service_uid"], "client_uid": body["client_uid"],
        "service_public_key": body["service_public_key"],
        "administrator_public_key": body["administrator_public_key"],
        "development_only": True, "execution_authorization": False,
        "operational_activation": False,
    }


def provision(root, *, workspace, service_uid, client_uid, administrator_key_file):
    """Provision disposable development state under an external service UID.

    UID creation is deliberately outside the repository.  The command only
    proceeds after an authorized administrator has already provisioned both
    OS identities and the client is a member of the service group.
    """
    if not _hex(workspace, 64):
        raise p.PolicyError("P4_C3_ADMIN_WORKSPACE_INVALID")
    if type(service_uid) is not int or service_uid != os.geteuid() or service_uid < 1:
        raise p.PolicyError("P4_C3_ADMIN_SERVICE_UID_NOT_AUTHORIZED")
    _, service = _client_identity(client_uid, service_uid)
    administrator_key = _read_private_key(administrator_key_file)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    service_key = Ed25519PrivateKey.generate()
    service_public = _public_key(service_key)
    administrator_public = _public_key(administrator_key)
    if service_public == administrator_public:
        raise p.PolicyError("P4_C3_ADMIN_KEY_REUSE")

    root = _new_private_directory(root, 0o750)
    state = _new_private_directory(root / "state", 0o700)
    keys = _new_private_directory(root / "keys", 0o700)
    # The socket endpoint is separate from the private state root so the
    # reviewed client can traverse only the socket directory; the client
    # library also rejects endpoints inside its local state root.
    transport = _new_private_directory(root.parent / (root.name + ".transport"), 0o750)
    service_key_path = _key_file(keys / "service.key", service_key)
    # The administrator key is intentionally not copied into the provisioned
    # root.  It remains an externally administered input to sign-exchanges.
    anchor_service.open_database(state, workspace, initialize=True).db.close()
    socket_path = transport / "anchor.sock"
    body = {
        "schema_version": CONFIG_VERSION,
        "workspace": workspace,
        "service_uid": service_uid,
        "client_uid": client_uid,
        "administrator_uid": service_uid,
        "service_gid": service.pw_gid,
        "service_public_key": service_public,
        "service_key_id": authority._key_id(service_public),
        "administrator_public_key": administrator_public,
        "administrator_key_id": authority._key_id(administrator_public),
        "state_dir": "state",
        "key_dir": "keys",
        "socket_path": str(socket_path),
        "socket_path_digest": hashlib.sha256(os.fsencode(socket_path)).hexdigest(),
        "development_only": True,
        "operational_key": False,
        "execution_authorization": False,
        "operational_activation": False,
        "created_at": now_utc(),
    }
    body["root_digest"] = p.digest({
        "workspace": body["workspace"],
        "service_uid": body["service_uid"],
        "client_uid": body["client_uid"],
        "service_key_id": body["service_key_id"],
        "administrator_key_id": body["administrator_key_id"],
        "socket_path_digest": body["socket_path_digest"],
    })
    _write_new(root / "provisioning.json", body, 0o640)
    return {
        "status": "C3_DEVELOPMENT_TRUST_PROVISIONED",
        "root": str(root),
        "service_uid": service_uid,
        "client_uid": client_uid,
        "administrator_uid": service_uid,
        "service_key_id": body["service_key_id"],
        "administrator_key_id": body["administrator_key_id"],
        "service_public_key": service_public,
        "pinned_public_key": service_public,
        "socket": str(socket_path),
        "socket_parent_mode": 0o750,
        "service_key_path": str(service_key_path),
        "private_state_outside_repository": True,
        "development_only": True,
        "execution_authorization": False,
        "operational_activation": False,
    }


def _observation_from_value(value):
    if not isinstance(value, dict) or value.get("schema_version") != OBSERVATION_VERSION:
        raise p.PolicyError("P4_C3_ADMIN_OBSERVATION_VERSION_INVALID")
    if (set(value) != {"schema_version", "workspace", "service_uid", "client_uid", "socket", "records"}
            or not isinstance(value["records"], dict)
            or not isinstance(value["socket"], dict)):
        raise p.PolicyError("P4_C3_ADMIN_OBSERVATION_SHAPE_INVALID")
    if set(value["records"]) != set(EXCHANGE_NAMES):
        raise p.PolicyError("P4_C3_ADMIN_OBSERVATION_SET_INVALID")
    for record in value["records"].values():
        if (not isinstance(record, dict)
                or set(record) != {"observed", "result", "digest"}
                or record["observed"] is not True or record["result"] != "passed"
                or not _hex(record["digest"], 64)):
            raise p.PolicyError("P4_C3_ADMIN_OBSERVATION_INVALID")
    return value


def _observation(path):
    path = _outside(path)
    if path.is_symlink() or not path.is_file():
        raise p.PolicyError("P4_C3_ADMIN_OBSERVATION_REQUIRED")
    return _observation_from_value(p.load_json(path, 128 * 1024))


def _proof(path, kind, *, service_uid, client_uid):
    if path is None:
        raise p.PolicyError("P4_C3_ADMIN_PROOF_REQUIRED")
    path = _outside(path)
    value = p.load_json(path, 32 * 1024)
    if (not isinstance(value, dict)
            or value.get("schema_version") != PROOF_VERSION
            or value.get("kind") != kind
            or value.get("service_uid") != service_uid
            or value.get("client_uid") != client_uid
            or value.get("observed") is not True
            or value.get("passed") is not True
            or not _hex(value.get("proof_digest"), 64)):
        raise p.PolicyError("P4_C3_ADMIN_PROOF_INVALID")
    return value


def _socket_proof(root, config):
    path = Path(config["socket_path"])
    if (not path.is_absolute() or path.is_relative_to(root)
            or len(os.fsencode(path)) >= 104 or path.is_symlink()):
        raise p.PolicyError("P4_C3_ADMIN_SOCKET_PATH_INVALID")
    try:
        parent = path.parent.stat()
        info = path.lstat()
    except OSError as exc:
        raise p.PolicyError("P4_C3_ADMIN_SOCKET_REQUIRED") from exc
    if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != config["service_uid"]
            or stat.S_IMODE(info.st_mode) & 0o007
            or parent.st_uid != config["service_uid"]
            or stat.S_IMODE(parent.st_mode) & 0o027):
        raise p.PolicyError("P4_C3_ADMIN_SOCKET_OWNERSHIP_INVALID")
    return {
        "owner_uid": info.st_uid,
        "mode": stat.S_IMODE(info.st_mode),
        "owner_verified": True,
        "permissions_verified": True,
        "private": True,
        "path_digest": hashlib.sha256(os.fsencode(path)).hexdigest(),
    }


def _request_specs(path, config):
    path = _outside(path)
    value = p.load_json(path, 128 * 1024)
    if (not isinstance(value, dict)
            or set(value) != {"schema_version", "workspace", "requests"}
            or not isinstance(value.get("requests"), dict)
            or value["schema_version"] != OBSERVATION_VERSION
            or value["workspace"] != config["workspace"]
            or set(value["requests"]) != set(EXCHANGE_NAMES)):
        raise p.PolicyError("P4_C3_ADMIN_REQUEST_SPEC_INVALID")
    specs = {}
    modes = {"normal", "unavailable", "old-response", "response-loss",
             "prepare-response-loss", "proof"}
    for name, item in value["requests"].items():
        if set(item) != {"action", "expected", "checkpoint", "mode", "expected_error"}:
            raise p.PolicyError("P4_C3_ADMIN_REQUEST_SPEC_INVALID")
        if not isinstance(item["action"], str) or item["mode"] not in modes:
            raise p.PolicyError("P4_C3_ADMIN_REQUEST_SPEC_INVALID")
        if item["expected_error"] is not None and not isinstance(item["expected_error"], str):
            raise p.PolicyError("P4_C3_ADMIN_REQUEST_SPEC_INVALID")
        specs[name] = item
    return specs


def capture_exchange_observations(root, request_spec, output, *,
                                  cross_uid_proof=None, no_secret_log_proof=None):
    """Capture a client-UID observation transcript over the real socket.

    The caller supplies the reviewed request plan.  The function does not
    synthesize success: expected blocked responses and response-shape failures
    must be observed from the real transport, and exact retry mode performs a
    second request only after the first response was actually discarded.
    """
    root, config = _config(root)
    if os.geteuid() != config["client_uid"]:
        raise p.PolicyError("P4_C3_ADMIN_CLIENT_UID_REQUIRED")
    socket_proof = _socket_proof(root, config)
    specs = _request_specs(request_spec, config)
    client = trust_anchor.Client(
        config["service_public_key"],
        lambda request: trust_anchor._socket_exchange(
            root, Path(config["socket_path"]), request),
    )
    records = {}
    for name in EXCHANGE_NAMES:
        spec = specs[name]
        if spec["mode"] == "proof":
            kind = "cross_uid_authentication" if name == "cross_uid_authentication" else "no_secret_logging"
            proof = _proof(
                cross_uid_proof if kind == "cross_uid_authentication" else no_secret_log_proof,
                kind, service_uid=config["service_uid"], client_uid=config["client_uid"],
            )
            records[name] = {
                "observed": True, "result": "passed",
                "digest": p.digest({"name": name, "mode": spec["mode"], "proof": proof}),
            }
            continue
        raw = {}
        if spec["mode"] == "prepare-response-loss":
            try:
                prepared = client.request(
                    config["workspace"], "prepare",
                    expected=spec["expected"], checkpoint=spec["checkpoint"],
                )
                raw["prepared"] = prepared
                commit_expected = p.digest(spec["checkpoint"])
                lost = False

                def commit_exchange(request):
                    nonlocal lost
                    response = trust_anchor._socket_exchange(
                        root, Path(config["socket_path"]), request)
                    raw["response"] = response
                    if not lost:
                        lost = True
                        raise OSError("P4_C3_RESPONSE_LOST_AFTER_EXTERNAL_COMMIT")
                    return response

                client.exchange = commit_exchange
                try:
                    client.request(
                        config["workspace"], "commit", expected=commit_expected,
                        checkpoint=spec["checkpoint"],
                    )
                except OSError as exc:
                    if not str(exc).startswith("P4_C3_RESPONSE_LOST"):
                        raise p.PolicyError("P4_C3_ADMIN_EXCHANGE_FAILED") from exc
                    raw["retry"] = client.request(
                        config["workspace"], "commit", expected=commit_expected,
                        checkpoint=spec["checkpoint"],
                    )
                records[name] = {
                    "observed": True, "result": "passed",
                    "digest": p.digest({"name": name, "mode": spec["mode"],
                                        "exchange": raw}),
                }
                continue
            except p.PolicyError:
                raise
            except OSError as exc:
                raise p.PolicyError("P4_C3_ADMIN_EXCHANGE_FAILED") from exc
        lost = False

        def exchange(request):
            nonlocal lost
            endpoint = Path(config["socket_path"])
            if spec["mode"] == "unavailable":
                endpoint = endpoint.with_name(endpoint.name + ".missing")
            response = trust_anchor._socket_exchange(root, endpoint, request)
            raw["response"] = response
            if spec["mode"] == "response-loss" and not lost:
                lost = True
                raise OSError("P4_C3_RESPONSE_LOST_AFTER_EXTERNAL_COMMIT")
            if spec["mode"] == "old-response":
                body = dict(response["body"])
                body.pop("migration_origin", None)
                return {"body": body, "signature": response["signature"]}
            return response

        client.exchange = exchange
        outcome = None
        try:
            outcome = client.request(
                config["workspace"], spec["action"],
                expected=spec["expected"], checkpoint=spec["checkpoint"],
            )
            if spec["expected_error"] is not None:
                raise p.PolicyError("P4_C3_EXPECTED_BLOCK_NOT_OBSERVED")
            if spec["mode"] == "response-loss":
                outcome = client.request(
                    config["workspace"], spec["action"],
                    expected=spec["expected"], checkpoint=spec["checkpoint"],
                )
        except OSError as exc:
            if spec["mode"] != "response-loss" or not str(exc).startswith("P4_C3_RESPONSE_LOST"):
                raise p.PolicyError("P4_C3_ADMIN_EXCHANGE_FAILED") from exc
            outcome = client.request(
                config["workspace"], spec["action"],
                expected=spec["expected"], checkpoint=spec["checkpoint"],
            )
        except p.PolicyError as exc:
            if spec["expected_error"] != str(exc):
                raise p.PolicyError(
                    "P4_C3_ADMIN_EXPECTED_EXCHANGE_MISMATCH:" + name + ":" + str(exc)
                ) from exc
        raw["outcome"] = outcome if outcome is not None else {"expected_error": spec["expected_error"]}
        records[name] = {
            "observed": True,
            "result": "passed",
            "digest": p.digest({"name": name, "mode": spec["mode"], "exchange": raw}),
        }
    value = {
        "schema_version": OBSERVATION_VERSION,
        "workspace": config["workspace"],
        "service_uid": config["service_uid"],
        "client_uid": config["client_uid"],
        "socket": socket_proof,
        "records": records,
    }
    _observation_from_value(value)
    output = _outside(output)
    if output.parent == root or output.parent.is_relative_to(root):
        raise p.PolicyError("P4_C3_ADMIN_EVIDENCE_ROOT_MIXED")
    _private_existing(output.parent)
    _write_new(output, value)
    return {
        "status": "C3_TRUST_OBSERVATIONS_CAPTURED",
        "observation": str(output),
        "observation_digest": p.digest(value),
        "exchange_count": len(EXCHANGE_NAMES),
        "client_uid": config["client_uid"],
        "service_uid": config["service_uid"],
        "development_only": True,
        "execution_authorization": False,
        "operational_activation": False,
    }


def sign_exchange_evidence(
    root, observation, output, *, source_head, source_tree,
    handoff_manifest_digest, qualification_run_id, workspace_identity, executor_id,
    service_key_file, administrator_key_file,
):
    root, config = _config(root)
    if os.geteuid() != config["service_uid"]:
        raise p.PolicyError("P4_C3_ADMIN_SERVICE_UID_NOT_AUTHORIZED")
    if not all(_hex(value, 64) for value in (
            handoff_manifest_digest, workspace_identity, executor_id)) or not _hex(qualification_run_id, 32):
        raise p.PolicyError("P4_C3_ADMIN_BINDING_INVALID")
    observed = _observation(observation)
    if (observed["workspace"] != config["workspace"]
            or observed["service_uid"] != config["service_uid"]
            or observed["client_uid"] != config["client_uid"]):
        raise p.PolicyError("P4_C3_ADMIN_OBSERVATION_BINDING_INVALID")
    if observed["socket"] != _socket_proof(root, config):
        raise p.PolicyError("P4_C3_ADMIN_SOCKET_OBSERVATION_MISMATCH")
    service_key = _read_private_key(service_key_file)
    administrator_key = _read_private_key(administrator_key_file)
    service_public = _public_key(service_key)
    administrator_public = _public_key(administrator_key)
    if (service_public != config["service_public_key"]
            or administrator_public != config["administrator_public_key"]):
        raise p.PolicyError("P4_C3_ADMIN_PINNED_KEY_CHANGED")
    body = {
        "schema_version": "pocketlab-lite.p4-c3-trust-transport/v1",
        "evidence_id": "0" * 64,
        "source_head": source_head,
        "source_tree": source_tree,
        "handoff_manifest_digest": handoff_manifest_digest,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity,
        "executor_id": executor_id,
        "service_public_key": service_public,
        "service_key_id": authority._key_id(service_public),
        "administrator_public_key": administrator_public,
        "administrator_key_id": authority._key_id(administrator_public),
        "service_uid": config["service_uid"],
        "client_uid": config["client_uid"],
        "administrator_uid": config["administrator_uid"],
        "same_uid": False,
        "administrative_independence_attested": True,
        "private_state_outside_repository": True,
        "development_key_bytes": 32,
        "operational_key": False,
        "private_key_retained_outside_evidence": True,
        "socket": observed["socket"],
        "exchange_records": observed["records"],
        "development_only": True,
        "execution_authorization": False,
        "operational_activation": False,
        "created_at": now_utc(),
    }
    body["evidence_id"] = authority._body_id(body, "evidence_id")
    value = {
        "schema_version": "pocketlab-lite.p4-c3-trust-transport/v1",
        "body": body,
        "service_signature": service_key.sign(p.canonical(body)).hex(),
        "administrator_signature": administrator_key.sign(p.canonical(body)).hex(),
    }
    p.validate_schema("p4-c3-trust-transport", value)
    output = _outside(output)
    if output.parent == root or output.parent.is_relative_to(root):
        raise p.PolicyError("P4_C3_ADMIN_EVIDENCE_ROOT_MIXED")
    _private_existing(output.parent)
    _write_new(output, value)
    return {
        "status": "C3_TRUST_TRANSPORT_SIGNED",
        "evidence": str(output),
        "evidence_digest": p.digest(value),
        "service_key_id": body["service_key_id"],
        "administrator_key_id": body["administrator_key_id"],
        "exchange_count": len(EXCHANGE_NAMES),
        "development_only": True,
        "execution_authorization": False,
        "operational_activation": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    provision_parser = sub.add_parser("provision")
    provision_parser.add_argument("--root", type=Path, required=True)
    provision_parser.add_argument("--workspace", required=True)
    provision_parser.add_argument("--service-uid", type=int, required=True)
    provision_parser.add_argument("--client-uid", type=int, required=True)
    provision_parser.add_argument("--administrator-key-file", type=Path, required=True)
    clone_parser = sub.add_parser("clone")
    clone_parser.add_argument("--root", type=Path, required=True)
    clone_parser.add_argument("--source-root", type=Path, required=True)
    clone_parser.add_argument("--socket", type=Path, required=True)
    sign_parser = sub.add_parser("sign-exchanges")
    sign_parser.add_argument("--root", type=Path, required=True)
    sign_parser.add_argument("--observation", type=Path, required=True)
    sign_parser.add_argument("--output", type=Path, required=True)
    for name in ("source-head", "source-tree", "handoff-manifest-digest",
                 "qualification-run-id", "workspace-identity", "executor-id"):
        sign_parser.add_argument("--" + name, required=True)
    sign_parser.add_argument("--service-key-file", type=Path, required=True)
    sign_parser.add_argument("--administrator-key-file", type=Path, required=True)
    capture_parser = sub.add_parser("capture-exchanges")
    capture_parser.add_argument("--root", type=Path, required=True)
    capture_parser.add_argument("--request-spec", type=Path, required=True)
    capture_parser.add_argument("--output", type=Path, required=True)
    capture_parser.add_argument("--cross-uid-proof", type=Path)
    capture_parser.add_argument("--no-secret-log-proof", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "provision":
            result = provision(
                args.root, workspace=args.workspace, service_uid=args.service_uid,
                client_uid=args.client_uid, administrator_key_file=args.administrator_key_file,
            )
        elif args.command == "clone":
            result = clone_provisioning(args.root, args.source_root, socket_path=args.socket)
        elif args.command == "sign-exchanges":
            result = sign_exchange_evidence(
                args.root, args.observation, args.output,
                source_head=args.source_head, source_tree=args.source_tree,
                handoff_manifest_digest=args.handoff_manifest_digest,
                qualification_run_id=args.qualification_run_id,
                workspace_identity=args.workspace_identity, executor_id=args.executor_id,
                service_key_file=args.service_key_file,
                administrator_key_file=args.administrator_key_file,
            )
        else:
            result = capture_exchange_observations(
                args.root, args.request_spec, args.output,
                cross_uid_proof=args.cross_uid_proof,
                no_secret_log_proof=args.no_secret_log_proof,
            )
        print(p.canonical(result).decode())
        return 0
    except (OSError, KeyError, TypeError, ValueError, p.PolicyError) as exc:
        print("P4 C3 administrator blocked:", str(exc) or type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
