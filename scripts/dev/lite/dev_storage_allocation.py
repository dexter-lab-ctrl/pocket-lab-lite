"""Separate-UID, exact-scope qualification allocation service and verifier.

No automatic mounting or trust provisioning. The administrator must prepare a
fresh private database directory, empty mountpoint, socket directory and key.
The signed accounting evidence describes virtual allocation, not host blocks.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import stat
import struct
import threading

import dev_storage_policy as p
import dev_storage_allocation_fs as fs
from dev_storage_fs import absolute_dir, identity, read_bounded, require_private
from dev_storage_trust_anchor import _socket_exchange, receive, send

CASE = "Q8-003"
SCOPE_KEYS = {"qualification_run_id", "case_id", "source_head", "source_tree",
              "workspace", "executor_id", "producer_id", "artifact_class",
              "capabilities", "profile_id"}
VERSION = "pocketlab-lite.p4-allocation-proof/v1"
ACTIVE = ContextVar("p4_allocation", default=None)


def scope(review, case_id=CASE):
    result = {key: review[key] for key in SCOPE_KEYS - {"case_id"}}
    result["case_id"] = case_id
    if case_id != CASE:
        raise p.PolicyError("P4_ALLOCATION_CASE_UNSUPPORTED")
    return result


def config(review):
    value = review.get("allocation")
    if (not isinstance(value, dict) or set(value) != {"mount", "socket", "public_key"}
            or not all(isinstance(value[k], str) for k in value)
            or not re.fullmatch(r"[a-f0-9]{64}", value["public_key"])
            or hashlib.sha256(bytes.fromhex(value["public_key"])).hexdigest() == review["executor_id"]
            or any(not Path(value[k]).is_absolute() or ".." in Path(value[k]).parts
                   for k in ("mount", "socket"))):
        raise p.PolicyError("P4_ALLOCATION_INDEPENDENT_REVIEW_REQUIRED")
    return value


def mount_binding(path):
    from dev_storage_archive import mount_details
    with absolute_dir(Path(path)) as fd:
        details = mount_details(fd)
        if (details["filesystem"] != fs.FS_TYPE or details["mount_root"] != Path("/")
                or details["mountpoint"] != Path(path)):
            raise p.PolicyError("P4_ALLOCATION_MOUNT_UNPROVEN")
        return p.digest([identity(fd), details["mount_identity"]])


def verify_signed(public, envelope, expected_scope, action):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    try:
        if set(envelope) != {"body", "signature"}:
            raise ValueError("invalid envelope")
        body = envelope["body"]
        if (set(body) != {"nonce", "scope", "action", "mount_identity", "value"}
                or body["scope"] != expected_scope or body["action"] != action
                or not re.fullmatch(r"[a-f0-9]{64}", body["nonce"])
                or not re.fullmatch(r"[a-f0-9]{64}", body["mount_identity"])):
            raise ValueError("invalid allocation binding")
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public)).verify(
            bytes.fromhex(envelope["signature"]), p.canonical(body))
        return body
    except (InvalidSignature, TypeError, ValueError, KeyError) as exc:
        raise p.PolicyError("P4_ALLOCATION_SIGNATURE_INVALID") from exc


def request(root, cfg, expected_scope, action):
    nonce = secrets.token_hex(32)
    response = _socket_exchange(Path(root), Path(cfg["socket"]),
        {"nonce": nonce, "scope": expected_scope, "action": action})
    body = verify_signed(cfg["public_key"], response, expected_scope, action)
    if body["nonce"] != nonce or body["mount_identity"] != mount_binding(cfg["mount"]):
        raise p.PolicyError("P4_ALLOCATION_RESPONSE_CHANGED")
    return response


def begin(root, review):
    cfg = config(review)
    mount = Path(cfg["mount"])
    if mount.is_relative_to(root) or Path(root).is_relative_to(mount):
        raise p.PolicyError("P4_ALLOCATION_MOUNT_OVERLAP")
    return request(root, cfg, scope(review), "begin")


def finish(root, review, initial):
    cfg = config(review)
    terminal = request(root, cfg, scope(review), "finish")
    proof = {"schema_version": VERSION, "public_key": cfg["public_key"],
             "begin": initial, "finish": terminal}
    verify_proof(proof, scope(review), cfg["public_key"])
    return proof


def verify_proof(proof, expected_scope, public=None):
    p.validate_schema("p4-allocation-proof", proof)
    if (not isinstance(proof, dict) or set(proof) != {"schema_version", "public_key", "begin", "finish"}
            or proof["schema_version"] != VERSION):
        raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
    key = proof["public_key"]
    if (not re.fullmatch(r"[a-f0-9]{64}", key)
            or (public is not None and key != public)
            or hashlib.sha256(bytes.fromhex(key)).hexdigest() == expected_scope["executor_id"]):
        raise p.PolicyError("P4_ALLOCATION_INDEPENDENT_REVIEW_REQUIRED")
    before = verify_signed(key, proof["begin"], expected_scope, "begin")
    after = verify_signed(key, proof["finish"], expected_scope, "finish")
    value = after["value"]
    if (before["mount_identity"] != after["mount_identity"]
            or before["nonce"] == after["nonce"] or before["value"] != value["baseline"]
            or value["schema_version"] != fs.VERSION or value["scope"] != expected_scope
            or value["block_bytes"] != fs.BLOCK or value["limits"] != fs.LIMITS
            or value["disposition"] != "terminal-frozen"
            or value["metric"] != "committed-virtual-filesystem-allocation"
            or value["host_backing_allocation_measured"] is not False
            or type(value["mutations"]) is not int or value["mutations"] <= 0):
        raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
    def integer(n):
        return type(n) is int and n >= 0
    for sample in (value["baseline"], value["final"]):
        roles, groups = sample["roles"], sample["groups"]
        if set(roles) != set(fs.ROLES) or set(groups) != set(fs.GROUPS):
            raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
        for row in roles.values():
            if (set(row) != {"logical_bytes", "data_bytes", "inode_bytes", "inodes", "allocated_bytes"}
                    or not all(integer(n) for n in row.values())
                    or row["inode_bytes"] != row["inodes"] * fs.BLOCK
                    or row["data_bytes"] % fs.BLOCK
                    or row["allocated_bytes"] != row["data_bytes"] + row["inode_bytes"]):
                raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
        if (groups != {g: sum(roles[r]["allocated_bytes"] for r in rs) for g, rs in fs.GROUPS.items()}
                or sample["capacity_bytes"] != fs.CAPACITY or sample["inode_capacity"] != fs.INODES
                or sample["free_bytes"] != fs.CAPACITY - groups["aggregate"]
                or sample["free_inodes"] != fs.INODES - sum(row["inodes"] for row in roles.values())
                or sample["free_bytes"] < 2 * 1024**3 or sample["free_inodes"] < 4096):
            raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
    peaks = value["peaks"]
    if set(peaks) != set(fs.ROLES) | set(fs.GROUPS):
        raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
    for name, peak in peaks.items():
        samples = [s["groups"][name] if name in fs.GROUPS else s["roles"][name]["allocated_bytes"]
                   for s in (value["baseline"], value["final"])]
        if (not integer(peak) or peak % fs.BLOCK or peak < max(samples)
                or peak > peaks["aggregate"] or
                (name in fs.LIMITS and peak - samples[0] > fs.LIMITS[name])):
            raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
    if any(peaks[group] < max(peaks[role] for role in roles) for group, roles in fs.GROUPS.items()):
        raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
    return {name: peaks[name] - value["baseline"]["groups"][name] for name in fs.GROUPS}


@contextmanager
def binding(cfg, expected_scope, initial):
    token = ACTIVE.set((cfg, expected_scope, initial))
    try:
        yield
    finally:
        ACTIVE.reset(token)


def allocation_binding_active():
    """Return whether the explicit Q8-003 allocation boundary is active."""
    return ACTIVE.get() is not None or bool(os.environ.get("POCKETLAB_P4_ALLOCATION_BINDING"))


def require_active_mount(fd):
    """Only the reviewed synthetic fixture path may enter the P3 exception."""
    from dev_storage_archive import mount_details
    value = ACTIVE.get()
    if value is None:
        raw = os.environ.get("POCKETLAB_P4_ALLOCATION_BINDING")
        if not raw:
            raise p.PolicyError("P4_ALLOCATION_INDEPENDENT_REVIEW_REQUIRED")
        value = p.decode(raw.encode())
    cfg, expected_scope, initial = value
    signed = verify_signed(cfg["public_key"], initial, expected_scope, "begin")
    details = mount_details(fd)
    if (expected_scope["case_id"] != CASE or details["mountpoint"] != Path(cfg["mount"])
            or details["filesystem"] != fs.FS_TYPE
            or signed["mount_identity"] != mount_binding(cfg["mount"])):
        raise p.PolicyError("P4_ALLOCATION_MOUNT_UNPROVEN")


def serve(args):
    import pyfuse3
    import trio
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    if os.geteuid() == args.uid or args.uid == 0 or os.geteuid() == 0:
        raise p.PolicyError("P4_ALLOCATION_INDEPENDENT_UID_REQUIRED")
    scope_value = p.decode(Path(args.scope).read_bytes())
    if set(scope_value) != SCOPE_KEYS or scope_value["case_id"] != CASE:
        raise p.PolicyError("P4_ALLOCATION_CASE_UNSUPPORTED")
    state = Path(args.state)
    mount = Path(args.mount)
    endpoint = Path(args.socket)
    for path in (state, mount, endpoint.parent, Path(args.key).parent):
        if not path.is_absolute() or ".." in path.parts:
            raise p.PolicyError("P4_ALLOCATION_PATH_INVALID")
    if any(a == b or a.is_relative_to(b) or b.is_relative_to(a)
           for a, b in ((state, mount), (state, endpoint.parent), (mount, endpoint.parent))):
        raise p.PolicyError("P4_ALLOCATION_PATH_OVERLAP")
    with absolute_dir(state) as fd:
        require_private(fd)
        available = os.fstatvfs(fd)
        if available.f_bavail * available.f_frsize < 4 * 1024**3 or available.f_favail < 4096:
            raise p.PolicyError("P4_ALLOCATION_BACKING_RESERVE")
        if os.listdir(fd):
            raise p.PolicyError("P4_ALLOCATION_FRESH_STATE_REQUIRED")
        dbfd = os.open("allocation.db", os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        os.close(dbfd)
    with absolute_dir(Path(args.key).parent) as fd:
        require_private(fd)
        key = Ed25519PrivateKey.from_private_bytes(read_bounded(fd, Path(args.key).name, 32))
    with absolute_dir(mount) as fd:
        if os.fstat(fd).st_uid != os.geteuid() or os.listdir(fd):
            raise p.PolicyError("P4_ALLOCATION_FRESH_MOUNT_REQUIRED")
    db = sqlite3.connect(state / "allocation.db", check_same_thread=False)
    def backing_reserve():
        with absolute_dir(state) as fd:
            available = os.fstatvfs(fd)
            if available.f_bavail * available.f_frsize < 2 * 1024**3 or available.f_favail < 4096:
                raise OSError(28, "qualification backing reserve")
    allocator = fs.Allocator(db, scope_value, args.uid, args.gid, backing_reserve=backing_reserve)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    with absolute_dir(endpoint.parent) as fd:
        if os.fstat(fd).st_uid != os.geteuid() or os.fstat(fd).st_mode & 0o022:
            raise p.PolicyError("P4_ALLOCATION_ENDPOINT_INVALID")
        listener.bind(str(endpoint))
        os.chmod(endpoint, 0o666)
    listener.listen(2)
    listener.settimeout(0.5)
    stop = threading.Event()

    def control():
        while not stop.is_set():
            try:
                stream, _ = listener.accept()
            except (TimeoutError, OSError):
                continue
            with stream:
                stream.settimeout(5)
                try:
                    _, uid, _ = struct.unpack("3i", stream.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                    if uid != args.uid:
                        continue
                    request_value = receive(stream)
                    if (set(request_value) != {"nonce", "scope", "action"}
                            or request_value["scope"] != scope_value
                            or not re.fullmatch(r"[a-f0-9]{64}", request_value["nonce"])
                            or request_value["action"] not in {"begin", "finish", "read-terminal"}):
                        continue
                    mount_id = mount_binding(mount)
                    action = request_value["action"]
                    with allocator.guard:
                        if action == "begin":
                            value = allocator.begin()
                        elif action == "finish":
                            value = allocator.finish()
                        else:
                            if allocator.state()["status"] != "terminal":
                                continue
                            value = p.decode(allocator.state()["terminal"])
                    body = {**request_value, "mount_identity": mount_id, "value": value}
                    send(stream, {"body": body, "signature": key.sign(p.canonical(body)).hex()})
                except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                    continue
    pyfuse3.init(fs.fuse_operations(allocator), str(mount),
                 set(pyfuse3.default_options) | {"fsname=pocketlab-p4-accounting",
                    "subtype=pocketlab-p4-accounting", "allow_other", "default_permissions"})
    thread = threading.Thread(target=control, daemon=True)
    thread.start()
    try:
        trio.run(pyfuse3.main)
    finally:
        stop.set()
        listener.close()
        pyfuse3.close(unmount=True)
        thread.join(timeout=6)
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("state", "mount", "socket", "key", "scope"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--uid", type=int, required=True)
    parser.add_argument("--gid", type=int, required=True)
    serve(parser.parse_args())
