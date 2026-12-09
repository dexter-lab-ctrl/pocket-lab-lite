"""Focused Standard-profile admission, reservation and supervision tests."""

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_accounting_enforcement as enforcement
import dev_storage_accounting_journal as journal_module
import dev_storage_assurance as assurance
import dev_storage_activation as activation
import dev_storage_case_evidence as cases
import dev_storage_case_resources as resources
import dev_storage_case_runner as runner
import dev_storage_policy as p


def _private(path):
    path.mkdir(mode=0o700)
    os.chmod(path, 0o700)
    return path


def _expiry(minutes=30):
    return p.utc((datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat())


def _boundary(filesystem="a" * 64, *, free_bytes=10000, free_inodes=1000,
              required_bytes=1000, required_inodes=10):
    return {
        "filesystem_identity": filesystem,
        "free_bytes": free_bytes,
        "free_inodes": free_inodes,
        "protected_free_bytes": 100,
        "protected_free_inodes": 10,
        "required_bytes": required_bytes,
        "required_inodes": required_inodes,
    }


def test_standard_profile_catalog_is_complete_and_enhanced_is_explicit():
    catalog = cases.load_catalog()
    indexed = {}
    for entry in catalog["assurance_profiles"]:
        for case_id in entry["case_ids"]:
            indexed[case_id] = entry["profile"]
    assert len(catalog["cases"]) == 59
    assert len(indexed) == 59
    assert indexed["Q8-004"] == "standard"
    assert indexed["Q8-014"] == "enhanced"
    assert indexed["Q2-001"] == "standard"
    assert indexed["Q8-003"] == "standard"


def test_profile_cannot_be_lowered_by_an_unreviewed_case_argument():
    enhanced = next(row for row in cases.load_catalog()["cases"] if row["case_id"] == "Q8-014")
    assert assurance.for_case({**enhanced, "assurance_profile": "standard"})["profile"] == "enhanced"
    assert assurance.requires_enhanced([enhanced]) is True


def test_report_tree_cases_bind_to_report_tree_recovery_case():
    catalog = {row["case_id"]: row for row in cases.load_catalog()["cases"]}
    assert catalog["Q8-004"]["lifecycle"]["recovery"] == "Q9-002"
    assert catalog["Q8-005"]["lifecycle"]["recovery"] == "Q9-002"
    assert catalog["Q8-006"]["lifecycle"]["recovery"] == "Q9-010"
    assert catalog["Q8-007"]["lifecycle"]["recovery"] == "Q9-010"
    assert catalog["Q8-008"]["lifecycle"]["recovery"] == "Q9-003"
    assert catalog["Q8-009"]["lifecycle"]["recovery"] == "Q9-003"
    assert catalog["Q8-010"]["lifecycle"]["recovery"] == "Q9-011"
    assert catalog["Q8-011"]["lifecycle"]["recovery"] == "Q9-011"


def test_lifecycle_receipt_schema_accepts_profile_and_approval_bindings():
    schema = p.load_json(p.CONTRACT / "p4-qualification-case-receipt.schema.json")
    properties = schema["properties"]["body"]["properties"]["lifecycle_observation"]["properties"]
    artifact_properties = schema["properties"]["body"]["properties"]["fixture_observation"]["properties"]["artifacts"]["items"]["properties"]
    assert properties["approval_id"]["pattern"] == "^[a-f0-9]{64}$"
    assert properties["assurance_profile"]["enum"] == ["standard", "enhanced", None]
    assert "STANDARD_REQUIRED" in properties["assurance_classification"]["enum"]
    assert artifact_properties["dependency_digest"]["pattern"] == "^[a-f0-9]{64}$"


def test_standard_real_publication_uses_reviewed_scope_profile_for_reservation():
    case = next(row for row in cases.load_catalog()["cases"] if row["case_id"] == "Q4-003")
    budget = cases.resource_limits(case, binding={"profile_id": "p4-small-completion-summary/v1"})
    assert budget["managed_reservation_required"] is True
    assert budget["managed_peak_bytes"] > 0
    assert budget["managed_inode_budget"] > 0


def test_standard_activation_branch_rejects_enhanced_substitution():
    case = next(row for row in cases.load_catalog()["cases"] if row["case_id"] == "Q4-001")
    required = {case["case_id"]: case}
    receipt = {"body": {"case_id": case["case_id"],
                         "assurance_profile": "standard",
                         "managed_reservation": {"state": "released"}}}
    assert activation._require_standard_assurance({"receipts": [receipt]}, required) is True
    with pytest.raises(p.PolicyError, match="P4_STANDARD_ENHANCED_SUBSTITUTION"):
        activation._require_standard_assurance(
            {"receipts": [{"body": {**receipt["body"], "assurance_profile": "enhanced"}}]},
            required)


def test_standard_admission_handles_reserve_inode_and_distinct_filesystems():
    result = enforcement.standard_admission(
        [_boundary(), _boundary("b" * 64, free_bytes=20000, free_inodes=2000)],
        required_bytes=1000, required_inodes=10,
        protected_free_bytes=100, protected_free_inodes=10)
    assert result["guarantee"] == "managed_application_reservation_only"
    assert result["kernel_enforced"] is False
    assert len(result["boundaries"]) == 2
    with pytest.raises(p.PolicyError, match="STANDARD_BYTES_INSUFFICIENT"):
        enforcement.standard_admission(
            [_boundary(free_bytes=1050)], required_bytes=1000,
            required_inodes=10, protected_free_bytes=100,
            protected_free_inodes=10)
    with pytest.raises(p.PolicyError, match="STANDARD_INODES_INSUFFICIENT"):
        enforcement.standard_admission(
            [_boundary(free_inodes=19)], required_bytes=1000,
            required_inodes=10, protected_free_bytes=100,
            protected_free_inodes=10)


def test_managed_reservation_journal_is_durable_idempotent_and_conflict_safe(tmp_path):
    root = _private(tmp_path / "journal-owner")
    path = root / "standard.sqlite3"
    binding = {"case_id": "Q8-004", "assurance_profile": "standard",
               "assurance_classification": "STANDARD_REQUIRED",
               "operation": "archive", "source_head": "a" * 40}
    reservation_id = "1" * 32
    boundary = _boundary(required_bytes=5000, required_inodes=100)
    with journal_module.ManagedReservationJournal(path) as journal:
        first = journal.reserve(reservation_id=reservation_id, binding=binding,
                                 boundaries=[boundary], expires_at=_expiry())
        assert first["state"] == "reserved"
        assert journal.reserve(reservation_id=reservation_id, binding=binding,
                               boundaries=[boundary], expires_at=first["expires_at"])["state"] == "reserved"
        with pytest.raises(p.PolicyError, match="MANAGED_RESERVATION_CONFLICT"):
            journal.reserve(reservation_id=reservation_id,
                            binding={**binding, "operation": "restore"},
                            boundaries=[boundary], expires_at=first["expires_at"])
        with pytest.raises(p.PolicyError, match="STANDARD_BYTES_INSUFFICIENT"):
            journal.reserve(reservation_id="2" * 32, binding={**binding, "case_id": "Q8-005"},
                            boundaries=[_boundary(required_bytes=6000, required_inodes=100)],
                            expires_at=_expiry())
        journal.transition(reservation_id, "executing")
        journal.transition(reservation_id, "interrupted", reason="fixture")
        journal.transition(reservation_id, "recovering")
        journal.complete(reservation_id, {"evidence": "e" * 64})
        journal.release(reservation_id)
    with journal_module.ManagedReservationJournal(path) as reopened:
        row = reopened.get(reservation_id)
        assert row["state"] == "released"
        assert row["terminal"] == {"evidence": "e" * 64}


def test_managed_recovery_adopts_exact_interrupted_reservation(tmp_path):
    root = _private(tmp_path / "journal-owner")
    path = root / "standard.sqlite3"
    binding = {
        "case_id": "Q8-004", "qualification_run_id": "1" * 32,
        "executor_id": "2" * 64, "source_head": "a" * 40,
        "source_tree": "b" * 40, "workspace": "3" * 64,
        "producer_id": "pocketlab-lite.docs-playwright",
        "artifact_class": "deterministic-completion-summary",
        "producer_profile": "p4-small-completion-summary/v1",
        "assurance_profile": "standard",
        "assurance_classification": "STANDARD_REQUIRED",
        "operation": "archive", "filesystem_identities": ["a" * 64],
    }
    with journal_module.ManagedReservationJournal(path) as journal:
        journal.reserve(reservation_id="4" * 32, binding=binding,
                        boundaries=[_boundary()], expires_at=_expiry())
        journal.transition("4" * 32, "executing")
        journal.transition("4" * 32, "interrupted", reason="fixture")
        adopted = journal.adopt_recovery(binding)
        assert adopted["state"] == "recovering"
        journal.complete("4" * 32, {"recovery": "r" * 64})
        assert journal.release("4" * 32)["state"] == "released"
        with pytest.raises(p.PolicyError, match="MANAGED_RECOVERY_RESERVATION_NOT_UNIQUE"):
            journal.adopt_recovery(binding)


def test_standard_process_group_supervision_is_sampled_and_fail_closed(tmp_path):
    root = _private(tmp_path / "root")
    output = _private(tmp_path / "output")
    case = next(row for row in cases.load_catalog()["cases"] if row["case_id"] == "Q4-001")
    budget = cases.resource_limits(case, binding={"profile_id": "p4-small-completion-summary/v1"})
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(Path("scripts/dev/lite").resolve())}
    command = [sys.executable, "-c",
               "from pathlib import Path; Path('managed-output.bin').write_bytes(b'x' * 4096)"]
    with resources.standard_scope(root, output, budget, deadline=None) as scope:
        disposition, observed = runner.capture(
            command, cwd=root, env=env, seconds=5, output_limit=65536,
            resource_scope=scope)
    assert disposition == "passed"
    assert (root / "managed-output.bin").stat().st_size == 4096
    assert observed["resources"]["coverage_status"] == "managed_process_group_observed"
    assert observed["resources"]["service_enforcement_status"] == "sampled_process_group_no_kernel_limit"
    assert observed["resources"]["kernel_enforced"] is False
    cases.verify_resources(observed["resources"], budget)
