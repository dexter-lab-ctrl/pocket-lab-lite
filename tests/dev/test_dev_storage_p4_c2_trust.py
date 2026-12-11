"""Protected trust-policy, rotation and revocation regressions."""
from pathlib import Path
import hashlib
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_accounting_trust as trust
import dev_storage_policy as p


def _authority(kind, token):
    public = (token * 64)[:64]
    return {"authority_id": "c2-" + kind, "authority_type": kind,
            "key_id": hashlib.sha256(bytes.fromhex(public)).hexdigest(),
            "public_key": public, "boundary_identity": (token * 64)[:64],
            "valid_from": "2026-01-01T00:00:00Z",
            "valid_until": "2027-01-01T00:00:00Z", "development_only": False}


def _policy():
    return {"schema_version": trust.VERSION, "policy_id": "c2-operational",
            "policy_version": 1, "root_key_id": "f" * 64,
            "authorities": {"physical_backing": _authority("physical_backing", "1"),
                            "service_resource": _authority("service_resource", "2"),
                            "qualification": _authority("qualification", "3")},
            "revocations": [], "rotations": []}


def test_policy_separates_roles_and_selects_only_current_operational_identity():
    policy = _policy()
    assert trust.validate_policy(policy, expected_root_key_id="f" * 64)["policy_id"] == "c2-operational"
    assert trust.authority_for(policy, "physical_backing", at="2026-12-08T00:00:00Z")["authority_type"] == "physical_backing"
    with pytest.raises(p.PolicyError, match="DEVELOPMENT_IDENTITY"):
        trust.authority_for({**policy, "authorities": {
            **policy["authorities"],
            "physical_backing": {**policy["authorities"]["physical_backing"],
                                  "development_only": True}}},
            "physical_backing", at="2026-12-08T00:00:00Z")


def test_revocation_blocks_new_use_but_preserves_historical_timestamp():
    policy = _policy()
    key_id = policy["authorities"]["service_resource"]["key_id"]
    policy["revocations"] = [{"key_id": key_id, "at": "2026-12-07T00:00:00Z"}]
    with pytest.raises(p.PolicyError, match="REVOKED"):
        trust.authority_for(policy, "service_resource", at="2026-12-08T00:00:00Z")
    assert trust.verify_historical(policy, "service_resource",
                                   issued_at="2026-12-06T00:00:00Z")["key_id"] == key_id


def test_rotation_chain_and_root_substitution_fail_closed():
    policy = _policy()
    key_id = policy["authorities"]["physical_backing"]["key_id"]
    policy["rotations"] = [{"sequence": 1, "old_key_id": "e" * 64,
                             "new_key_id": key_id, "at": "2026-06-01T00:00:00Z"}]
    with pytest.raises(p.PolicyError, match="ROTATION_CHAIN_INVALID"):
        trust.validate_policy(policy)
    with pytest.raises(p.PolicyError, match="ROOT_CHANGED"):
        trust.validate_policy(_policy(), expected_root_key_id="0" * 64)
