"""P4 external, independently administered Unix-socket trust anchor client.

No local fallback. The independent service key and endpoint are provisioned
outside the mutable evidence domain. Only signed challenge responses are used.
"""
from __future__ import annotations

import hashlib
import base64
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import struct

import dev_storage_policy as p
from dev_storage_fs import absolute_dir

VERSION = "pocketlab-lite.p4-trust-anchor-checkpoint/v1"
MIGRATION_VERSION = "pocketlab-lite.p4-trust-anchor-checkpoint/v3"
MAX_MESSAGE = 32 * 1024
SOCKET_TIMEOUT = 3


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def receive(stream):
    # One length-delimited canonical JSON frame, no arbitrary request streams.
    def exact(n):
        data = bytearray()
        while len(data) < n:
            chunk = stream.recv(n - len(data))
            if not chunk:
                raise p.PolicyError("P4_ANCHOR_TRUNCATED_MESSAGE")
            data.extend(chunk)
        return bytes(data)
    size = struct.unpack("!I", exact(4))[0]
    if not 0 < size <= MAX_MESSAGE:
        raise p.PolicyError("P4_ANCHOR_MESSAGE_LIMIT")
    return p.decode(exact(size))


def send(stream, value):
    raw = p.canonical(value)
    if not 0 < len(raw) <= MAX_MESSAGE:
        raise p.PolicyError("P4_ANCHOR_MESSAGE_LIMIT")
    stream.sendall(struct.pack("!I", len(raw)) + raw)


def _socket_exchange(root, path, request, *, expected_uid=None):
    if (not path.is_absolute() or ".." in path.parts or path.is_relative_to(root)
            or len(os.fsencode(path)) > 100):
        raise p.PolicyError("P4_ANCHOR_ENDPOINT_INVALID")
    try:
        with absolute_dir(path.parent) as parent:
            parent_info = os.fstat(parent)
            info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            if (not stat.S_ISSOCK(info.st_mode) or info.st_uid == os.geteuid()
                    or (expected_uid is not None and info.st_uid != expected_uid)
                    or not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
                    or parent_info.st_uid != info.st_uid or parent_info.st_mode & 0o022):
                raise p.PolicyError("P4_ANCHOR_ENDPOINT_NOT_INDEPENDENT")
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
                stream.settimeout(SOCKET_TIMEOUT)
                stream.connect(str(path))
                _, uid, _ = struct.unpack("3i", stream.getsockopt(
                    socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                current = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                if uid != info.st_uid or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
                    raise p.PolicyError("P4_ANCHOR_ENDPOINT_CHANGED")
                send(stream, request)
                return receive(stream)
    except OSError as exc:
        raise p.PolicyError("P4_ANCHOR_UNAVAILABLE") from exc


def verify_migration_history(history, state):
    """Check canonical review chain against the exact externally anchored state.

    The independent administrator still reviews original signed records and
    Git objects. This structural proof cannot substitute for that review.
    """
    p.validate_schema("p4-migration-history", history)
    if history["workspace"] != state["workspace"]:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
    previous = history["initial_trust_digest"]
    key_id = history["initial_key_id"]
    keys = [(None, key_id)]
    for sequence, event in enumerate(history["rotations"], 1):
        if (event["sequence"] != sequence or event["previous"] != previous
                or event["old_key_id"] != key_id or event["new_key_id"] in {key for _, key in keys}
                or (keys[-1][0] is not None and p.instant(event["at"]) <= keys[-1][0])):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
        previous, key_id = event["digest"], event["new_key_id"]
        keys.append((p.instant(event["at"]), key_id))
    if state["trust"] != {"generation": len(keys), "head": previous}:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
    scopes = {}
    total = 0
    associations = set()
    for item in history["scopes"]:
        scope = item["scope"]
        if scope == "trust" or scope in scopes or (scopes and scope <= next(reversed(scopes))):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
        previous, last_at, revoked = None, None, False
        for sequence, event in enumerate(item["events"], 1):
            total += 1
            timestamp = p.instant(event["at"])
            transition = event["transition"]
            if (total > 64 or event["sequence"] != sequence or event["previous"] != previous
                    or (last_at is not None and timestamp < last_at)
                    or (sequence == 1) != (transition == "activated")
                    or (transition == "revoked" and revoked)):
                raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
            evidence = event["evidence"]
            if transition == "revoked":
                if evidence is not None:
                    raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
            else:
                signer = next(key for at, key in reversed(keys) if at is None or at <= timestamp)
                if evidence is None or evidence["key_id"] != signer or len(evidence["source_head"]) != len(evidence["source_tree"]):
                    raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
                association = evidence.get("association_digest")
                if association is not None:
                    if association in associations:
                        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_SET_INVALID")
                    associations.add(association)
            previous, last_at, revoked = event["digest"], timestamp, transition == "revoked"
        scopes[scope] = {"generation": sequence, "head": previous, "revoked": revoked}
    if scopes != state["scopes"]:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")


def migration_steps(review, at):
    """Deterministic, complete reviewed historical replay, not live activation.

    The external ledger persists the entire prefix in one transaction. All
    checkpoint timestamps are import time; signed historical event times
    remain in the reviewed manifest. Equal-time rotations precede activations,
    and per-scope sequences are preserved.
    """
    p.validate_schema("p4-anchor-migration-review", review)
    body = review["body"]
    if (body["schema_version"] != "pocketlab-lite.p4-anchor-migration-review/v2"
            or body["history_digest"] != p.digest(body["history"])
            or body["state_digest"] != p.digest(body["state"])
            or body["workspace"] != body["state"]["workspace"]
            or p.instant(body["reviewed_at"]) > p.instant(at)):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
    history = body["history"]
    verify_migration_history(history, body["state"])
    events = [(p.instant(event["at"]), 0, "trust", event["sequence"], event)
              for event in history["rotations"]]
    events += [(p.instant(event["at"]), 1, item["scope"], event["sequence"], event)
               for item in history["scopes"] for event in item["events"]]
    if any(timestamp > p.instant(body["reviewed_at"]) for timestamp, *_ in events):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_FUTURE")
    digests = [history["initial_trust_digest"], *[event["digest"] for *_, event in events]]
    if len(digests) != len(set(digests)):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
    state = {"workspace": body["workspace"],
             "trust": {"generation": 1, "head": history["initial_trust_digest"]},
             "scopes": {}}
    steps = []

    def append(scope, transition, generation, previous_record):
        checkpoint = {"schema_version": MIGRATION_VERSION, "workspace": body["workspace"],
            "sequence": len(steps) + 1, "previous": p.digest(steps[-1]) if steps else None,
            "state": state, "state_digest": p.digest(state), "scope": scope,
            "previous_record": previous_record, "trust_generation": state["trust"]["generation"],
            "activation_generation": generation, "revoked": transition == "revoked",
            "transition": transition, "at": p.utc(at),
            "migration_review_digest": p.digest(review),
            "migration_history_digest": body["history_digest"],
            "migration_source_head": body["source_head"], "migration_source_tree": body["source_tree"]}
        p.validate_schema("p4-trust-anchor-checkpoint", checkpoint)
        steps.append(checkpoint)

    append("trust", "migrated", 0, None)
    for _, kind, scope, sequence, event in sorted(events, key=lambda row: row[:4]):
        state = {**state, "scopes": dict(state["scopes"])}
        if kind == 0:
            state["trust"] = {"generation": sequence + 1, "head": event["digest"]}
            append(scope, "rotate", 0, event["previous"])
        else:
            state["scopes"][scope] = {"generation": sequence, "head": event["digest"],
                                     "revoked": event["transition"] == "revoked"}
            append(scope, event["transition"], sequence, event["previous"])
    if state != body["state"]:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
    return steps


class Client:
    def __init__(self, key, exchange):
        if not _hex(key, 64):
            raise p.PolicyError("P4_ANCHOR_KEY_REQUIRED")
        self.key = key
        self.exchange = exchange

    def request(self, workspace, action, *, expected=None, checkpoint=None,
                transition_review=None):
        nonce = secrets.token_hex(32)
        request = {"workspace": workspace, "nonce": nonce, "action": action,
                   "expected": expected, "checkpoint": checkpoint}
        if transition_review is not None:
            request["transition_review"] = transition_review
        response = self.exchange(request)
        try:
            from cryptography.exceptions import InvalidSignature
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        except ImportError as exc:
            raise p.PolicyError("P4_ANCHOR_VERIFIER_UNAVAILABLE") from exc
        try:
            if (set(response) != {"body", "signature"} or not _hex(response["signature"], 128)):
                raise ValueError
            body = response["body"]
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(self.key)).verify(
                bytes.fromhex(response["signature"]), p.canonical(body))
            if (set(body) != {"workspace", "nonce", "current", "pending", "migration_origin", "status", "reason"}
                    or body["nonce"] != nonce or body["workspace"] != workspace):
                raise ValueError
            for value in (body["current"], body["pending"]):
                if value is not None:
                    p.validate_schema("p4-trust-anchor-checkpoint", value)
                    if value["workspace"] != workspace:
                        raise ValueError
            origin, current = body["migration_origin"], body["current"]
            if (origin is not None and (not _hex(origin, 64) or current is None)
                    or current is not None and current["schema_version"] == MIGRATION_VERSION
                    and origin != p.digest(current)):
                raise ValueError
        except (InvalidSignature, ValueError, TypeError, KeyError) as exc:
            raise p.PolicyError("P4_ANCHOR_RESPONSE_INVALID") from exc
        if body["status"] != "ok":
            raise p.PolicyError("P4_ANCHOR_TRANSITION_REJECTED")
        return {"current": body["current"], "pending": body["pending"],
                "migration_origin": body["migration_origin"]}

    def current(self, state, at=None, *, bootstrap=False, with_origin=False):
        view = self.request(state["workspace"], "read")
        if view["pending"] is not None:
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        current = view["current"]
        if current is None:
            if bootstrap and not state["trust"] and not state["scopes"]:
                return (None, None) if with_origin else None
            raise p.PolicyError("P4_ANCHOR_CHECKPOINT_REQUIRED")
        if (current["state_digest"] != p.digest(state)
                or current["state"] != state
                or current["trust_generation"] != (state["trust"]["generation"] if state["trust"] else 0)):
            raise p.PolicyError("P4_ANCHOR_HISTORY_ROLLBACK_OR_CONFLICT")
        if at is not None and p.instant(at) < p.instant(current["at"]):
            raise p.PolicyError("P4_ANCHOR_CLOCK_REGRESSED")
        return (current, view["migration_origin"]) if with_origin else current

    def prepare(self, state, next_state, *, scope, generation, transition, at, previous_record,
                transition_review=None):
        current = self.current(state, at, bootstrap=transition == "bootstrap")
        previous = p.digest(current) if current is not None else None
        candidate = {"schema_version": VERSION, "workspace": state["workspace"],
                     "sequence": 1 if current is None else current["sequence"] + 1,
                     "previous": previous, "state_digest": p.digest(next_state), "state": next_state,
                     "previous_record": previous_record,
                     "trust_generation": next_state["trust"]["generation"], "scope": scope,
                     "activation_generation": generation, "revoked": transition == "revoked",
                     "transition": transition, "at": p.utc(at)}
        p.validate_schema("p4-trust-anchor-checkpoint", candidate)
        view = self.request(state["workspace"], "prepare", expected=previous,
                            checkpoint=candidate, transition_review=transition_review)
        if view["current"] != current or view["pending"] != candidate:
            raise p.PolicyError("P4_ANCHOR_PREPARE_CONFLICT")
        return candidate

    def commit(self, state, candidate, *, transition_review=None):
        if candidate["state_digest"] != p.digest(state) or candidate["state"] != state:
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        view = self.request(state["workspace"], "commit",
                            expected=p.digest(candidate), checkpoint=candidate,
                            transition_review=transition_review)
        if view["pending"] is not None or view["current"] != candidate:
            raise p.PolicyError("P4_ANCHOR_COMMIT_CONFLICT")
        return p.digest(candidate)

    def reconcile(self, state, intent):
        view = self.request(state["workspace"], "read")
        candidate = view["pending"]
        if candidate is None:
            # Lost commit response: only the exact current checkpoint and exact
            # local state may acknowledge completion. Never accept an ancestor.
            current = view["current"]
            if (current is not None and intent == "reconcile-anchor:" + p.digest(current)
                    and current["state_digest"] == p.digest(state) and current["state"] == state):
                return p.digest(current)
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        if (intent != "reconcile-anchor:" + p.digest(candidate)
                or candidate["state_digest"] != p.digest(state) or candidate["state"] != state):
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        # No abort or local rollback path. A missing local transition remains
        # pending for independent administrator review and record restoration.
        return self.commit(state, candidate)


def client_for(root):
    value = os.environ.get("POCKETLAB_P4_ANCHOR_SOCKET")
    key = os.environ.get("POCKETLAB_P4_ANCHOR_PUBLIC_KEY")
    if not value or not key:
        raise p.PolicyError("P4_EXTERNAL_ANCHOR_REQUIRED")
    path = Path(value)
    return Client(key, lambda request: _socket_exchange(Path(root), path, request))
