"""Durable migration lineage regressions for later external checkpoints."""

from pathlib import Path
import os
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_activation as activation
import dev_storage_policy as p
import dev_storage_trust_anchor as anchor
from dev_storage_fs import absolute_dir
from dev_storage_receipts import atomic_record


WORKSPACE = "a" * 64
KEY = "b" * 64


class LocalStore:
    def __init__(self, fd):
        self.domain = fd

    def seal(self, value):
        return {"body": value}

    def unseal(self, value):
        return value["body"]


def _checkpoint(schema, sequence, state_digest, previous, transition):
    return {"schema_version": schema, "workspace": WORKSPACE,
            "sequence": sequence, "state_digest": state_digest,
            "previous": previous, "transition": transition}


def test_later_checkpoint_remains_bound_to_superseded_migration(tmp_path):
    migration = _checkpoint(anchor.MIGRATION_VERSION, 1, "c" * 64, None, "migrated")
    receipt = {"schema_version": "pocketlab-lite.p4-migration-reconciliation/v1",
               "workspace": WORKSPACE, "state_digest": migration["state_digest"],
               "checkpoint_digest": p.digest(migration), "sequence": 1, "previous": None,
               "last_record": "f" * 64, "review_digest": "a" * 64,
               "history_digest": "b" * 64, "source_head": "1" * 40,
               "source_tree": "2" * 40, "disposition": "reconciled",
               "execution_authorization": False}
    later = _checkpoint(anchor.VERSION, 2, "d" * 64, p.digest(migration), "rotate")

    with absolute_dir(tmp_path) as fd:
        store = LocalStore(fd)
        atomic_record(fd, activation.MIGRATION_RECEIPT, store.seal(receipt))
        activation._write_migration_lineage(store, migration, pending=later)

        # The external checkpoint has advanced. Accounting must not promote
        # a pending lineage even if its checkpoint is authentic.
        before = (tmp_path / activation.MIGRATION_LINEAGE).read_bytes()
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED"):
            activation._require_migration_receipt(
                store, {"workspace": WORKSPACE}, later, KEY, origin=p.digest(migration), read_only=True)
        assert (tmp_path / activation.MIGRATION_LINEAGE).read_bytes() == before
        # Explicit lifecycle reconciliation retains the original behavior.
        assert activation._require_migration_receipt(
            store, {"workspace": WORKSPACE}, later, KEY, origin=p.digest(migration)) == receipt

        conflict = {**later, "state_digest": "e" * 64}
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_CONTINUITY"):
            activation._require_migration_receipt(
                store, {"workspace": WORKSPACE}, conflict, KEY, origin=p.digest(migration))

        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_CONTINUITY"):
            activation._require_migration_receipt(store, {"workspace": WORKSPACE}, later, KEY, origin="9" * 64)
        os.unlink(activation.MIGRATION_LINEAGE, dir_fd=fd)
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_CONTINUITY_REQUIRED"):
            activation._require_migration_receipt(
                store, {"workspace": WORKSPACE}, later, KEY, origin=p.digest(migration))
        os.unlink(activation.MIGRATION_RECEIPT, dir_fd=fd)
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED"):
            activation._require_migration_receipt(store, {"workspace": WORKSPACE}, later, KEY, origin=p.digest(migration))


def test_malformed_reconciliation_receipt_fails_closed(tmp_path):
    with absolute_dir(tmp_path) as fd:
        store = LocalStore(fd)
        atomic_record(fd, activation.MIGRATION_RECEIPT,
                      store.seal({"schema_version": "pocketlab-lite.p4-migration-reconciliation/v1"}))
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED"):
            activation._migration_receipt(store)
