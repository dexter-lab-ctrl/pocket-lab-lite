"""Read-only genuine Git history and bounded retained-evidence regressions."""
from pathlib import Path
import sqlite3
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_case_evidence as cases
import dev_storage_c3_retained as retained
import dev_storage_policy as p
from dev_storage_fs import absolute_dir


def test_original_c2_git_objects_and_profile():
    body = {"source_head": retained.SOURCE_HEAD, "source_tree": retained.SOURCE_TREE,
            "binding": {"profile_id": "p4-small-completion-summary/v1"}}
    catalog = cases.historical_contract(ROOT, body, cases.CATALOG)
    cases.validate_historical_schema(ROOT, body, "p4-qualification-case-catalog", catalog)
    assert len(catalog["cases"]) == 59
    reconstructed, profile = cases.historical_implementation_binding(ROOT, body, include_profile=True)
    assert reconstructed["profile_digest"] == p.digest([body["binding"]["profile_id"], profile])
    assert len(reconstructed["integration_digest"]) == 64
    assert len(retained.closure(ROOT)) == 22
    with pytest.raises(p.PolicyError):
        cases.historical_contract(ROOT, {**body, "source_tree": "0" * 40}, cases.CATALOG)
    with pytest.raises(p.PolicyError):
        cases.historical_contract(ROOT, {**body, "source_head": "0" * 40}, cases.CATALOG)


def test_historical_partial_scope_does_not_widen_current_admission():
    body = {"source_head": retained.SOURCE_HEAD, "source_tree": retained.SOURCE_TREE,
            "binding": {"producer_id": "browser-tests",
                        "artifact_class": "deterministic-completion-summary",
                        "capabilities": ["archive", "recover"],
                        "profile_id": "p4-small-completion-summary/v1"}}
    historical = cases.historical_contract(ROOT, body, cases.CATALOG)

    with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE"):
        cases.required_cases(body["binding"], historical)

    required = cases.required_cases(body["binding"], historical, historical=True)
    assert len(required) == 20
    assert "Q8-008" in required


@pytest.mark.parametrize("mutation", [
    {"source_head": "b" * 40},
    {"source_tree": "c" * 40},
    {"qualification_run_id": "d" * 32},
    {"binding": {"workspace": "different"}},
])
def test_historical_supporting_bundle_is_source_and_run_bound(mutation):
    envelope = {"body": {
        "source_head": "a" * 40, "source_tree": "a" * 40,
        "qualification_run_id": "e" * 32,
        "binding": {"workspace": "w" * 64},
    }}
    row = {"source_head": envelope["body"]["source_head"],
           "source_tree": envelope["body"]["source_tree"],
           "qualification_run_id": envelope["body"]["qualification_run_id"],
           "binding": envelope["body"]["binding"]}
    row.update(mutation)
    bundle = {"qualification_run_id": envelope["body"]["qualification_run_id"],
              "receipts": [{"body": row}]}
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORICAL_SUPPORTING_EVIDENCE_CHANGED"):
        cases.require_source_bound_bundle(envelope, bundle)


@pytest.mark.parametrize("name", ["../outside.signed.json", "/outside.signed.json",
                                  "a/../outside.signed.json", "unknown.json"])
def test_retained_path_is_bounded(tmp_path, name):
    with absolute_dir(tmp_path) as fd:
        with pytest.raises(p.PolicyError, match="P4_C3_EVIDENCE_PATH_INVALID"):
            retained.read_relative(fd, name)


def test_retained_symlink_is_not_read(tmp_path):
    target = tmp_path / "target.signed.json"
    target.write_text("{}")
    (tmp_path / "link.signed.json").symlink_to(target)
    with absolute_dir(tmp_path) as fd:
        with pytest.raises((p.PolicyError, OSError)):
            retained.read_relative(fd, "link.signed.json")


def test_retained_review_binding_is_exact():
    body = {
        "case_id": "Q-test", "qualification_run_id": "run-test",
        "executor_id": "e" * 64, "source_head": retained.SOURCE_HEAD,
        "source_tree": retained.SOURCE_TREE,
        "binding": {"repository": "dexter-lab-ctrl/pocket-lab-lite",
                     "workspace": "w" * 64, "producer_id": "browser-tests",
                     "artifact_class": "deterministic-completion-summary",
                     "capabilities": ["archive", "recover"],
                     "profile_id": "p4-small-completion-summary/v1"},
    }
    receipt = {"body": body}
    review = {
        "artifact_class": body["binding"]["artifact_class"],
        "branch": "feat/dev-storage-p4-producer-integration",
        "capabilities": body["binding"]["capabilities"],
        "contracts_digest": "c" * 64, "executor_id": body["executor_id"],
        "producer_id": body["binding"]["producer_id"],
        "profile_id": body["binding"]["profile_id"],
        "qualification_run_id": body["qualification_run_id"],
        "repository": body["binding"]["repository"],
        "source_head": body["source_head"], "source_tree": body["source_tree"],
        "standard_reservation_journal": "/private/standard-reservations.sqlite3",
        "workspace": body["binding"]["workspace"],
    }
    assert retained._review_issues("Q-test", receipt, review) == []
    assert retained._review_issues("Q-test", receipt,
        {**review, "qualification_run_id": "different"}) == ["qualification_run_id"]


def test_journal_snapshots_are_not_merged(tmp_path):
    def make_snapshot(path, reservation_id, case_id):
        connection = sqlite3.connect(path)
        connection.executescript(
            "CREATE TABLE managed_metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE managed_reservations ("
            "reservation_id TEXT PRIMARY KEY, state TEXT NOT NULL, binding_digest TEXT NOT NULL,"
            "binding TEXT NOT NULL, boundaries TEXT NOT NULL, expires_at TEXT NOT NULL,"
            "terminal TEXT, reason TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        identity = {"profile": "standard",
                    "schema_version": "pocketlab-lite.p4-standard-reservation-journal/v1"}
        connection.execute("INSERT INTO managed_metadata VALUES (?, ?)",
                           ("identity", p.canonical(identity).decode()))
        binding = {"case_id": case_id}
        terminal = {"case_id": case_id, "evidence_payload_digest": "a" * 64}
        connection.execute(
            "INSERT INTO managed_reservations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (reservation_id, "released", p.digest(binding), p.canonical(binding).decode(),
             "{}", "2026-12-07T00:00:00Z", p.canonical(terminal).decode(), None,
             "2026-12-07T00:00:00Z", "2026-12-07T00:00:00Z"))
        connection.commit()
        connection.close()

    def receipt(case_id, reservation_id):
        binding = {"workspace": "w" * 64, "producer_id": "browser-tests",
                   "artifact_class": "deterministic-completion-summary",
                   "profile_id": "p4-small-completion-summary/v1"}
        terminal = {"case_id": case_id, "evidence_payload_digest": "a" * 64}
        return {"body": {"case_id": case_id, "qualification_run_id": "run-" + case_id,
                          "executor_id": "e" * 64, "source_head": retained.SOURCE_HEAD,
                          "source_tree": retained.SOURCE_TREE, "evidence_payload_digest": "a" * 64,
                          "binding": binding,
                          "managed_reservation": {"reservation_id": reservation_id,
                              "terminal_digest": p.digest(terminal)}}}

    first = tmp_path / "first.sqlite3"
    second = tmp_path / "second.sqlite3"
    make_snapshot(first, "reservation-one", "Q-one")
    make_snapshot(second, "reservation-two", "Q-two")
    issues = retained.verify_journal_snapshots(
        ROOT, {"Q-one": receipt("Q-one", "reservation-one"),
               "Q-two": receipt("Q-two", "reservation-two")}, [first, second])
    assert ("snapshot-1", "Q-two", "reservation-missing") in issues
    assert ("snapshot-2", "Q-one", "reservation-missing") in issues


def test_journal_snapshot_rejects_unreferenced_reservations(tmp_path):
    path = tmp_path / "snapshot.sqlite3"
    connection = sqlite3.connect(path)
    connection.executescript(
        "CREATE TABLE managed_metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);"
        "CREATE TABLE managed_reservations ("
        "reservation_id TEXT PRIMARY KEY, state TEXT NOT NULL, binding_digest TEXT NOT NULL,"
        "binding TEXT NOT NULL, boundaries TEXT NOT NULL, expires_at TEXT NOT NULL,"
        "terminal TEXT, reason TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
    )
    identity = {"profile": "standard",
                "schema_version": "pocketlab-lite.p4-standard-reservation-journal/v1"}
    connection.execute("INSERT INTO managed_metadata VALUES (?, ?)",
                       ("identity", p.canonical(identity).decode()))
    for reservation_id, case_id in (("reservation-one", "Q-one"),
                                    ("reservation-extra", "Q-extra")):
        binding = {"case_id": case_id}
        terminal = {"case_id": case_id, "evidence_payload_digest": "a" * 64}
        connection.execute(
            "INSERT INTO managed_reservations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (reservation_id, "released", p.digest(binding), p.canonical(binding).decode(),
             "{}", "2026-12-07T00:00:00Z", p.canonical(terminal).decode(), None,
             "2026-12-07T00:00:00Z", "2026-12-07T00:00:00Z"))
    connection.commit()
    connection.close()
    receipt = {"body": {"case_id": "Q-one", "qualification_run_id": "run-Q-one",
                         "executor_id": "e" * 64, "source_head": retained.SOURCE_HEAD,
                         "source_tree": retained.SOURCE_TREE,
                         "evidence_payload_digest": "a" * 64,
                         "binding": {"workspace": "w" * 64, "producer_id": "browser-tests",
                                     "artifact_class": "deterministic-completion-summary",
                                     "profile_id": "p4-small-completion-summary/v1"},
                         "managed_reservation": {"reservation_id": "reservation-one",
                             "terminal_digest": p.digest({
                                 "case_id": "Q-one", "evidence_payload_digest": "a" * 64})}}}
    issues = retained.verify_journal_snapshots(ROOT, {"Q-one": receipt}, [path])
    assert ("snapshot-1", "journal", "unreferenced-reservation") in issues
