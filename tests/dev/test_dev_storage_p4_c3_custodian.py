"""Bounded external-custody intake regressions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_c3_custodian as custodian
import dev_storage_policy as p


def _private_dir(path):
    path.mkdir()
    path.chmod(0o700)
    return path


def _private_json(path, value):
    path.write_bytes(p.canonical(value))
    path.chmod(0o600)
    return path


@pytest.fixture
def outside_tmp():
    path = Path(tempfile.mkdtemp(prefix="p4-c3-custodian-", dir="/tmp"))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _quiescence(journal):
    data = journal.read_bytes()
    return {
        "schema_version": "pocketlab-lite.p4-c3-journal-quiescence/v1",
        "journal_path": str(journal),
        "journal_sha256": sha256(data).hexdigest(),
        "journal_size": len(data),
        "writer_quiesced": True,
        "observed_at": "2026-12-10T00:00:00Z",
        "observer_uid": os.geteuid(),
        "sidecars": [],
    }


def test_provision_requires_mechanically_distinct_client_uid(outside_tmp):
    state = outside_tmp / "custody"
    with pytest.raises(p.PolicyError, match="P4_C3_CUSTODY_CLIENT_UID_INVALID"):
        custodian.provision(state, os.geteuid())
    assert not state.exists()


def test_provision_records_no_false_administrative_independence(outside_tmp):
    state = custodian.provision(outside_tmp / "custody", os.geteuid() + 1)
    assert state["independent_administration"] == "not_attested"
    marker = json.loads((outside_tmp / "custody" / custodian.MARKER_NAME).read_text())
    assert marker["owner_uid"] == os.geteuid()
    assert marker["client_uid"] != marker["owner_uid"]
    assert marker["administrative_independence"] == "not_attested"


def test_seal_rejects_incomplete_source_before_creating_custody_package(outside_tmp, monkeypatch):
    custody = outside_tmp / "custody"
    custodian.provision(custody, os.geteuid() + 1)
    evidence = _private_dir(outside_tmp / "evidence")
    reviews = _private_dir(outside_tmp / "reviews")
    index = _private_json(outside_tmp / "index.json", {})
    journal = outside_tmp / "journal.sqlite3"
    journal.write_bytes(b"quiesced journal fixture")
    journal.chmod(0o600)
    quiescence = _private_json(outside_tmp / "quiescence.json", _quiescence(journal))
    monkeypatch.setattr(
        custodian.retained,
        "verify_retained",
        lambda *args, **kwargs: {
            "verified_receipts": [],
            "review_records_verified": False,
            "journal_verified": False,
        },
    )
    args = SimpleNamespace(
        custody_root=custody,
        evidence_root=evidence,
        index=index,
        review_root=reviews,
        journal_snapshot=journal,
        quiescence_record=quiescence,
    )
    with pytest.raises(p.PolicyError, match="P4_C3_CUSTODY_SOURCE_INCOMPLETE"):
        custodian.seal(args)
    assert not (custody / "sealed").exists()
    assert not list(custody.glob(".sealed.partial.*"))


def test_quiescence_rejects_changed_journal(outside_tmp):
    journal = outside_tmp / "journal.sqlite3"
    journal.write_bytes(b"original")
    record = _private_json(outside_tmp / "quiescence.json", _quiescence(journal))
    journal.write_bytes(b"changed")
    journal.chmod(0o600)
    with pytest.raises(p.PolicyError, match="P4_C3_JOURNAL_CHANGED_AFTER_QUIESCENCE"):
        custodian._quiescence_record(record, journal)
