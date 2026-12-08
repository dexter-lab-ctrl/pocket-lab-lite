"""Protected operational trust policy checks for P4 accounting authorities.

This module verifies a policy supplied by an already protected administrator;
it never creates a root, generates a key, or promotes development identities.
Historical evidence may be checked at its original timestamp, while a new
reservation always uses the currently valid, non-revoked authority set.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib

import dev_storage_policy as p


SCHEMA = "p4-accounting-trust-policy"
VERSION = "pocketlab-lite.p4-accounting-trust-policy/v1"
KINDS = ("physical_backing", "service_resource", "qualification")


def _fail(reason):
    raise p.PolicyError("P4_ACCOUNTING_TRUST_" + reason)


def _key_id(public_key):
    try:
        return hashlib.sha256(bytes.fromhex(public_key)).hexdigest()
    except (ValueError, TypeError):
        _fail("KEY_INVALID")


def validate_policy(policy, *, at=None, expected_root_key_id=None):
    if not isinstance(policy, dict):
        _fail("POLICY_INVALID")
    p.validate_schema(SCHEMA, policy)
    if expected_root_key_id is not None and policy["root_key_id"] != expected_root_key_id:
        _fail("ROOT_CHANGED")
    authorities = policy["authorities"]
    ids = set()
    keys = set()
    revoked = {item["key_id"]: p.instant(item["at"]) for item in policy["revocations"]}
    for kind in KINDS:
        value = authorities[kind]
        if value["authority_type"] != kind or value["key_id"] != _key_id(value["public_key"]):
            _fail("IDENTITY_INVALID")
        if value["authority_id"] in ids or value["key_id"] in keys:
            _fail("IDENTITIES_NOT_SEPARATE")
        ids.add(value["authority_id"])
        keys.add(value["key_id"])
        if p.instant(value["valid_until"]) <= p.instant(value["valid_from"]):
            _fail("VALIDITY_INVALID")
    previous = None
    seen = {policy["root_key_id"]}
    known_keys = set(keys)
    for index, rotation in enumerate(policy["rotations"], 1):
        if (rotation["sequence"] != index
                or (previous is None and rotation["old_key_id"] not in known_keys | seen)
                or (previous is not None and rotation["old_key_id"] != previous)
                or rotation["old_key_id"] == rotation["new_key_id"]
                or rotation["new_key_id"] in seen):
            _fail("ROTATION_CHAIN_INVALID")
        previous = rotation["new_key_id"]
        seen.add(rotation["new_key_id"])
    if at is not None:
        p.instant(at)
    return policy


def authority_for(policy, kind, *, at=None, new_operation=False):
    if kind not in KINDS:
        _fail("TYPE_INVALID")
    policy = validate_policy(policy, at=at)
    value = policy["authorities"][kind]
    timestamp = p.instant(at or p.utc(datetime.now(timezone.utc).isoformat()))
    if not p.instant(value["valid_from"]) <= timestamp < p.instant(value["valid_until"]):
        _fail("EXPIRED")
    revoked = {item["key_id"]: p.instant(item["at"])
               for item in policy["revocations"]}
    if value["key_id"] in revoked and timestamp >= revoked[value["key_id"]]:
        _fail("REVOKED")
    if value["development_only"]:
        _fail("DEVELOPMENT_IDENTITY")
    return value


def verify_historical(policy, kind, *, issued_at):
    """Allow historical evidence only at its original, non-future validity point."""
    return authority_for(policy, kind, at=issued_at, new_operation=False)


def operational_metadata(policy, *, bundle_digest, source_head, source_tree):
    """Return a non-authorizing summary suitable for a protected evidence envelope."""
    validate_policy(policy)
    return {"policy_id": policy["policy_id"], "policy_version": policy["policy_version"],
            "policy_digest": p.digest(policy), "root_key_id": policy["root_key_id"],
            "authority_ids": {kind: policy["authorities"][kind]["authority_id"]
                              for kind in KINDS if kind != "qualification"},
            "qualification_key_id": policy["authorities"]["qualification"]["key_id"],
            "bundle_digest": bundle_digest, "source_head": source_head,
            "source_tree": source_tree, "development_only": False,
            "execution_authorization": False}
