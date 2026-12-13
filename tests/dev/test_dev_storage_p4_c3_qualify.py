from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_c3_qualify as qualify
import dev_storage_policy as policy


def test_autonomous_matrix_uses_the_exact_ten_boundary_contract():
    spec = qualify._make_request_spec(policy, "a" * 64, "2026-12-11T00:00:00Z")
    assert tuple(spec["requests"]) == (
        "read", "prepare", "commit", "reconcile", "unavailable_readback",
        "conflicting_readback", "cross_uid_authentication", "socket_ownership",
        "old_response_rejection", "exact_retry_after_response_loss",
        "authority_restart", "no_secret_logging",
    )
    assert spec["requests"]["exact_retry_after_response_loss"]["mode"] == "prepare-response-loss"


def test_boundary_row_is_source_and_run_bound_and_fail_closed_by_shape():
    row = qualify._boundary_row(
        policy, boundary_id=qualify.BOUNDARY_IDS[0], source_head="a" * 40,
        source_tree="b" * 40, handoff_digest="c" * 64, migration_digest="d" * 64,
        intent_digest="e" * 64, rotation_digest="f" * 64, trust_digest="0" * 64,
        run_id="1" * 32, workspace="2" * 64, executor_id="3" * 64,
        observation={"local_state_digest": "4" * 64,
                     "external_state_digest": "5" * 64},
        restart="restarted", reconcile="reconciled", retry="exact",
    )
    assert row["result"] == "passed"
    assert row["unresolved_state"] is False
    assert row["qualification_run_id"] == "1" * 32
    assert row["handoff_manifest_digest"] == "c" * 64


def test_key_id_is_the_canonical_ed25519_public_key_digest():
    public_key = "ab" * 32
    assert qualify._key_id(public_key) == hashlib.sha256(bytes.fromhex(public_key)).hexdigest()
