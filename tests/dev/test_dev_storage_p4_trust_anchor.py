"""Synthetic independent anchor protocol regression sources; not executed."""
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import dev_storage_policy as p
from dev_storage_anchor_service import Ledger, signed_response
from dev_storage_trust_anchor import Client

AT = "2026-12-06T00:00:00Z"
WORKSPACE = "a" * 64


def test_independent_checkpoint_detects_whole_domain_rollback_and_pending():
    key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    client = Client(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                    lambda request: signed_response(ledger, key, request))
    empty = {"workspace": WORKSPACE, "trust": None, "scopes": {}}
    first = {**empty, "trust": {"generation": 1, "head": "b" * 64}}
    pending = client.prepare(empty, first, scope="trust", generation=0,
                             transition="bootstrap", at=AT, previous_record=None)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_OWNER_REVIEW_REQUIRED"):
        client.current(empty, AT, bootstrap=True)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_OWNER_REVIEW_REQUIRED"):
        client.reconcile(empty, "reconcile-anchor:" + p.digest(pending))
    client.reconcile(first, "reconcile-anchor:" + p.digest(pending))
    assert client.current(first, AT)["state"] == first
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORY_ROLLBACK_OR_CONFLICT"):
        client.current(empty, AT, bootstrap=True)
    scope = "browser-tests:deterministic-completion-summary:archive:p4-small-completion-summary/v1"
    second = {**first, "scopes": {scope: {"generation": 1, "head": "c" * 64, "revoked": False}}}
    candidate = client.prepare(first, second, scope=scope, generation=1,
                               transition="activated", at=AT, previous_record=None)
    client.commit(second, candidate)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORY_ROLLBACK_OR_CONFLICT"):
        client.current(first, AT)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_CLOCK_REGRESSED"):
        client.current(second, "2026-12-05T23:59:59Z")
    malicious = {**second, "scopes": {}}
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_TRANSITION_REJECTED"):
        client.prepare(second, malicious, scope=scope, generation=2,
                       transition="revoked", at=AT, previous_record="c" * 64)


def test_anchor_response_is_nonce_bound():
    key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    stale = signed_response(ledger, key, {"workspace": WORKSPACE, "nonce": "0" * 64,
                                        "action": "read", "expected": None, "checkpoint": None})
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_RESPONSE_INVALID"):
        Client(public, lambda request: stale).request(WORKSPACE, "read")
