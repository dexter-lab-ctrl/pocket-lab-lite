"""Stage 2C aggregate-authority tests.

These tests exercise the profile boundary and aggregate receipt contract with
the canonical catalog.  They do not run producers or lifecycle operations.
"""
import hashlib
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_case_evidence as evidence
import dev_storage_capacity as capacity
import dev_storage_policy as p
from dev_storage_assurance import ENHANCED, STANDARD, validate_catalog


def _catalog():
    return evidence.load_catalog()


def _ids():
    catalog = _catalog()
    index = validate_catalog(catalog)
    return (sorted(case_id for case_id, row in index.items()
                   if row["profile"] == STANDARD),
            sorted(case_id for case_id, row in index.items()
                   if row["profile"] == ENHANCED))


def test_standard_catalog_partition_is_exact_and_enhanced_is_excluded():
    standard, enhanced = _ids()
    assert len(standard) == 39
    assert len(enhanced) == 20
    assert not set(standard) & set(enhanced)
    assert {"Q4-001", "Q4-002", "Q4-003", "Q4-004"} <= set(standard)
    assert {"Q4-005", "Q4-006", "Q4-007", "Q4-008"} <= set(enhanced)


def test_standard_aggregate_requires_every_standard_case(monkeypatch):
    standard, _ = _ids()
    with pytest.raises(p.PolicyError, match="P4_STANDARD_CASES_MISSING_OR_DUPLICATE"):
        evidence.verify_standard_aggregate(
            ROOT, [], source_head="a" * 40, source_tree="b" * 40,
            qualification_run_id="c" * 32, contracts_digest="d" * 64,
            executor_id="e" * 64, executor_public_key="00" * 32,
            at="2026-12-11T12:00:00Z", review={},
            reservation_journal=ROOT / "missing-journal", cleanup={"active_processes": 0})


def test_standard_aggregate_accepts_complete_standard_set_without_enhanced(monkeypatch, tmp_path):
    standard, _ = _ids()
    catalog = _catalog()
    binding = {"repository": "dexter-lab-ctrl/pocket-lab-lite",
               "workspace": "1" * 64, "producer_id": "source-packaging",
               "artifact_class": "developer-source-package",
               "capabilities": ["archive", "recover"],
               "profile_id": "p4-managed-compressed-package/v1",
               "profile_digest": "2" * 64, "integration_digest": "3" * 64,
               "policy_digest": "4" * 64, "registry_digest": "5" * 64,
               "contract_digest": "6" * 64}
    receipts = []
    previous = None
    for case_id in standard:
        body = {"case_id": case_id, "binding": binding,
                "previous_receipt": previous, "assurance_profile": STANDARD,
                "assurance_classification": validate_catalog(catalog)[case_id]["classification"],
                "started_at": "2026-12-11T11:00:00Z",
                "completed_at": "2026-12-11T11:00:01Z"}
        receipt = {"body": body, "signature": "0" * 128}
        receipts.append(receipt)
        previous = p.digest(receipt)

    monkeypatch.setattr(evidence, "source_identity", lambda root: ("a" * 40, "b" * 40))
    monkeypatch.setattr(evidence, "_standard_binding", lambda root, value: value)
    monkeypatch.setattr(evidence, "_standard_scope", lambda case, value, catalog: {})
    monkeypatch.setattr(
        evidence, "_verify_standard_receipt",
        lambda root, receipt, case, value, catalog, trust, at: {
            "case_id": case["case_id"], "receipt_digest": p.digest(receipt),
            "binding_digest": p.digest(value), "lifecycle": False, "recovery": False,
            "effects_verified": True, "resources_verified": True,
            "recovery_verified": True})
    preflight = __import__("dev_storage_qualification_preflight")
    monkeypatch.setattr(preflight, "contracts", lambda: {"test": "contracts"})

    class Journal:
        @staticmethod
        def read_only_status(path):
            return {"integrity": "ok", "count": 39, "active": [],
                    "states": {"released": 39}}

    import dev_storage_accounting_journal
    monkeypatch.setattr(dev_storage_accounting_journal, "ManagedReservationJournal", Journal)
    monkeypatch.setattr(evidence, "p", p)
    public = bytes.fromhex("11" * 32)
    executor_id = hashlib.sha256(public).hexdigest()
    contract_digest = p.digest({"test": "contracts"})
    digest_rows = sorted(
        ({"case_id": row["body"]["case_id"], "receipt_digest": p.digest(row)}
         for row in receipts), key=lambda row: row["case_id"])
    review = {
        "schema_version": "pocketlab-lite.p4-stage2c-standard-review/v1",
        "decision": "approved", "reviewer": "automated-development-reviewer",
        "independent_human_review": False, "qualification_run_id": "c" * 32,
        "source": {"head": "a" * 40, "tree": "b" * 40},
        "contract_digest": contract_digest, "catalog_digest": p.digest(catalog),
        "case_ids": standard,
        "receipt_digests": [row["receipt_digest"] for row in digest_rows],
        "binding_digests": [p.digest(binding)],
    }
    review["review_id"] = p.digest(review)
    result = evidence.verify_standard_aggregate(
        ROOT, receipts, source_head="a" * 40, source_tree="b" * 40,
        qualification_run_id="c" * 32, contracts_digest=contract_digest,
        executor_id=executor_id, executor_public_key=public.hex(),
        at="2026-12-11T12:00:00Z", review=review,
        reservation_journal=tmp_path / "journal.sqlite3",
        cleanup={"active_processes": 0, "active_reservations": 0,
                 "fixture_state": "terminal"})
    assert result["status"] == "STANDARD_DEVELOPMENT_QUALIFIED"
    assert result["counts"] == {
        "standard_required": 39, "standard_completed": 39,
        "standard_missing": 0, "standard_failed": 0,
        "enhanced_excluded": 20, "enhanced_executed": 0}
    assert result["authority"] == {
        "execution_authorization": False, "operational_trust": False,
        "qualification_granted": False}


def test_enhanced_case_cannot_enter_standard_aggregate(monkeypatch):
    standard, enhanced = _ids()
    assert enhanced
    receipts = [{"body": {"case_id": enhanced[0]}, "signature": "0" * 128}]
    with pytest.raises(p.PolicyError, match="P4_STANDARD_CASES_MISSING_OR_DUPLICATE"):
        evidence.verify_standard_aggregate(
            ROOT, receipts, source_head="a" * 40, source_tree="b" * 40,
            qualification_run_id="c" * 32, contracts_digest="d" * 64,
            executor_id="e" * 64, executor_public_key="00" * 32,
            at="2026-12-11T12:00:00Z", review={},
            reservation_journal=ROOT / "missing-journal", cleanup={"active_processes": 0})


def test_standard_journal_status_is_read_only(tmp_path):
    from dev_storage_accounting_journal import ManagedReservationJournal

    journal_path = tmp_path / "reservations.sqlite3"
    journal = ManagedReservationJournal(journal_path)
    journal.close()
    before = journal_path.stat().st_mtime_ns
    status = ManagedReservationJournal.read_only_status(journal_path)
    after = journal_path.stat().st_mtime_ns

    assert status["integrity"] == "ok"
    assert status["count"] == 0
    assert status["active"] == []
    assert before == after


def test_execution_record_keeps_bounded_policy_reason_codes(tmp_path):
    import dev_storage_p4_standard_qualify as runner

    record = tmp_path / "execution.json"
    runner._run_command(
        [sys.executable, "-c", "import sys; sys.stderr.write('P4_EXACT_FAILURE\\n')"],
        cwd=ROOT, env=None, timeout=10, record_path=record)

    observed = p.load_json(record)
    assert observed["stderr_reason_codes"] == ["P4_EXACT_FAILURE"]
    assert observed["stderr_summary"] == "P4_EXACT_FAILURE"


def test_cleanup_snapshot_matches_standard_result_contract(tmp_path):
    import dev_storage_p4_standard_qualify as runner

    cleanup = runner._cleanup_snapshot(
        tmp_path / "qualification-checkout",
        tmp_path / "evidence",
        tmp_path / "scratch")

    assert cleanup == {
        "active_processes": 0,
        "active_reservations": 0,
        "fixture_state": "terminal",
    }


def test_q8_checkout_preserves_canonical_isolation_prefix():
    import dev_storage_p4_standard_qualify as runner

    assert runner._q8_checkout_name("a" * 32) == (
        "pocketlab-p4-qualification-q8-003-" + "a" * 32)


def test_q8_allocation_review_has_case_specific_path():
    import dev_storage_p4_standard_qualify as runner

    binding = {"producer_id": "pocketlab-lite.docs-playwright",
               "artifact_class": "deterministic-completion-summary"}
    shared = runner._review_path(Path("/tmp/evidence"), binding)
    q8 = runner._review_path(Path("/tmp/evidence"), binding, case_id="Q8-003")
    assert shared != q8
    assert q8.name.endswith(".Q8-003.json")


def test_recovery_seed_does_not_inherit_reference_or_same_case_receipt_chain(tmp_path):
    import dev_storage_p4_standard_qualify as runner

    base = {"POCKETLAB_P4_LIFECYCLE_REFERENCE": "a" * 64,
            "PATH": "/usr/bin"}
    context = tmp_path / "Q9-002.seed.json"
    env = runner._recovery_seed_environment(base, context)
    assert "POCKETLAB_P4_LIFECYCLE_REFERENCE" not in env
    assert env["POCKETLAB_P4_QUALIFICATION_FAULT"] == "interrupt-after-executing"
    assert env["POCKETLAB_P4_QUALIFICATION_CONTEXT"] == str(context)

    command = runner._recovery_seed_command(
        tmp_path / "checkout", tmp_path / "review.json", "Q8-004",
        tmp_path / "seed", "b" * 32)
    assert "--previous-receipt" not in command
    assert command[-1] == "collect-case:" + "b" * 32 + ":Q8-004"


def test_active_recovery_probe_enters_store_context(tmp_path):
    import os
    from dev_storage_fs import absolute_dir, relative_dir
    from dev_storage_receipts import initialize_domain, open_store
    import dev_storage_p4_standard_qualify as runner

    root = tmp_path / "pocketlab-p4-qualification-probe"
    root.mkdir(mode=0o700)
    scripts_link = root / "scripts" / "dev" / "lite"
    scripts_link.parent.mkdir(mode=0o700, parents=True)
    scripts_link.symlink_to(ROOT / "scripts" / "dev" / "lite", target_is_directory=True)
    with absolute_dir(root) as repo:
        with relative_dir(repo, ".pocketlab-dev", create=True, private=True) as state:
            os.mkdir("storage-p3", 0o700, dir_fd=state)
            with relative_dir(state, "storage-p3", private=True) as domain:
                initialize_domain(domain, qualification=True)
    with open_store(root) as store:
        store._write_active("a" * 64, "b" * 32, "c" * 64)

    assert runner._find_active_operation(root) == "a" * 64


def test_q8_exact_resources_remove_sampled_only_fields_before_v2_validation():
    from jsonschema import Draft202012Validator
    import dev_storage_case_runner as runner

    source = {
        "schema_version": "pocketlab-lite.p4-case-resources/v1",
        "scope_identity": "a" * 64, "cpu_usec": 1,
        "peak_memory_bytes": 2, "peak_processes": 1, "oom_kills": 0,
        "process_limit_events": 0, "population_drained": True,
        "capacity_samples": 2,
        "capacity_before": [{"filesystem_identity": "b" * 64,
                              "free_bytes": 4, "free_inodes": 5}] * 2,
        "capacity_minimum_sampled": [{"filesystem_identity": "b" * 64,
                                       "free_bytes": 4, "free_inodes": 5}] * 2,
        "temporary_peak_bytes": 0, "archive_restore_peak_bytes": 0,
        "filesystem_peak_status": "unavailable_shared_filesystem",
        "memory_limit_bytes": 6, "process_limit": 7,
        "coverage_status": "managed_process_group_observed",
        "service_enforcement_status": "sampled_process_group_no_kernel_limit",
        "kernel_enforced": False,
    }
    resources = runner.exact_resource_payload(
        source, {}, {"temporary": 8, "staging": 9,
                     "archive_restore": 10, "aggregate": 11})
    schema = p.load_json(ROOT / "contracts/dev-storage/p4-qualification-case-receipt.schema.json")
    resource_schema = schema["properties"]["body"]["properties"][
        "evidence_payload"]["properties"]["resources"]
    assert Draft202012Validator(resource_schema).is_valid(resources)
    assert "coverage_status" not in resources
    assert "service_enforcement_status" not in resources
    assert "kernel_enforced" not in resources


def test_internal_case_diagnostics_are_not_signed_into_receipt_payload():
    import dev_storage_case_runner as runner

    value = {"exit_code": 0, "elapsed_ms": 1, "output_bytes": 0,
             "output_digest": "a" * 64, "output_complete": True,
             "reason_codes": ["P4_EXACT_FAILURE"],
             "diagnostic_records": [{"outcome": "blocked"}],
             }
    observed = runner.receipt_evidence_payload(value)
    assert observed == {"exit_code": 0, "elapsed_ms": 1, "output_bytes": 0,
                        "output_digest": "a" * 64, "output_complete": True}
    schema = p.load_json(ROOT / "contracts/dev-storage/p4-qualification-case-receipt.schema.json")
    evidence_schema = schema["properties"]["body"]["properties"]["evidence_payload"]
    from jsonschema import Draft202012Validator
    Draft202012Validator(evidence_schema).validate(observed)


def test_q8_exact_virtual_capacity_uses_signed_allocator_reserve_only():
    config = p.load_json(ROOT / "contracts/dev-storage/policy.json")
    ordinary = capacity.requirements(config, "archive", 1024, True)
    exact = capacity.requirements(config, "archive", 1024, True,
                                  exact_virtual_allocation=True)
    assert ordinary["source_required_bytes"] == config["budgets"]["routine_reserve_bytes"]
    assert exact["source_required_bytes"] == 2 * 1024**3
    assert exact["destination_required_bytes"] == 2 * 1024**3
    assert exact["physical_host_applicable"] is False
    with pytest.raises(p.PolicyError, match="P4_ALLOCATION_EXACT_SCOPE_INVALID"):
        capacity.requirements(config, "archive", 1024, False,
                              exact_virtual_allocation=True)


def test_standard_preflight_requires_and_binds_explicit_syft(monkeypatch, tmp_path):
    import os
    import stat
    import dev_storage_p4_standard_qualify as runner

    syft = tmp_path / "syft"
    syft.write_text(
        "#!/bin/sh\nprintf '%s\\n' '{\"application\":\"syft\",\"version\":\"1.50.0\"}'\n"
    )
    syft.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
    monkeypatch.delenv("POCKETLAB_P2_REAL_SYFT", raising=False)
    monkeypatch.setenv("POCKETLAB_P4_SYFT", str(syft))

    identity = runner._verified_syft()
    assert identity["path"] == str(syft)
    assert identity["version"] == "1.50.0"
    assert len(identity["sha256"]) == 64
    environment = runner._node_environment(tmp_path)
    assert environment["PATH"].split(os.pathsep)[0] == str(syft.parent)


def test_standard_preflight_rejects_ambient_syft_without_explicit_path(monkeypatch):
    import dev_storage_p4_standard_qualify as runner

    monkeypatch.delenv("POCKETLAB_P4_SYFT", raising=False)
    monkeypatch.delenv("POCKETLAB_P2_REAL_SYFT", raising=False)
    assert runner._configured_syft_path() is None
    assert runner._verified_syft() is None
