"""Source-only C2 protocol fixtures. No operational authority or real allocation."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_accounting_protocol as protocol
import dev_storage_case_evidence as cases
import dev_storage_policy as p


def test_required_physical_or_service_authority_fails_before_allocation():
    for key in ("physical_backing_required", "service_attribution_required"):
        with pytest.raises(p.PolicyError, match="AUTHORITY_UNAVAILABLE"):
            protocol.require_authorities({key: True})
    protocol.require_authorities({})


def test_standard_lifecycle_catalog_uses_managed_reservation_but_history_does_not():
    catalog = cases.load_catalog()
    case = next(row for row in catalog["cases"] if row["case_id"] == "Q8-012")
    budget = cases.resource_limits(case)
    assert budget["assurance_profile"] == "standard"
    assert budget["accounting_transaction_required"] is False
    assert budget["whole_case_resource_required"] is False
    assert budget["managed_reservation_required"] is True
    assert cases.resource_limits(case, historical=True)["accounting_transaction_required"] is False
    protocol.require_authorities(budget)


def test_enhanced_lifecycle_catalog_retains_fail_closed_authority_requirement():
    catalog = cases.load_catalog()
    case = next(row for row in catalog["cases"] if row["case_id"] == "Q8-014")
    budget = cases.resource_limits(case)
    assert budget["assurance_profile"] == "enhanced"
    assert budget["accounting_transaction_required"] is True
    with pytest.raises(p.PolicyError, match="AUTHORITY_UNAVAILABLE"):
        protocol.require_authorities(budget)


def test_signed_transaction_and_adversarial_terminal_proofs():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    import hashlib
    key = Ed25519PrivateKey.generate()
    from cryptography.hazmat.primitives import serialization
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    digest = lambda value: p.digest(value)
    trust = {"authority_id": "disposable-development-only",
             "authority_type": "physical_backing",
             "key_id": hashlib.sha256(public).hexdigest(),
             "public_key": public.hex(), "boundary_identity": digest("boundary")}
    expected = {"case_id": "Q8-012", "qualification_run_id": "a" * 32,
                "executor_id": digest("executor"), "source_head": "b" * 40,
                "source_tree": "c" * 40, "producer_id": "security-assurance",
                "artifact_class": "sanitized-validation-summary",
                "profile_id": "p4-small-completion-summary/v1",
                "operation": "archive", "workspace": digest("workspace"),
                "contract_digest": digest("contract"),
                "resource_scope_identity": digest("scope"),
                "producer_run_id": "d" * 32, "artifact_generation": "d" * 32}
    boundary = {"boundary_identity": trust["boundary_identity"],
                "storage_identity": digest("storage"), "mount_identity": digest("mount"),
                "source_identity": digest("source"), "destination_identity": digest("dest"),
                "workspace": expected["workspace"], "filesystem_type": "fixture-only",
                "authority_mode": "dedicated", "semantics": "exclusive_physical_categories/v1"}
    budget = {name: 100 for name in protocol.LIMITS}
    budget.update(aggregate_storage_bytes=60, free_bytes_reserve=10,
                  free_inode_reserve=2)
    body = {"schema_version": protocol.VERSION, "phase": "begin", "sequence": 0,
            "previous": None, "transaction_id": digest("transaction"),
            "authority_id": trust["authority_id"], "authority_type": trust["authority_type"],
            "key_id": trust["key_id"], "issued_at": "2026-12-08T00:00:00Z",
            "expires_at": "2026-12-08T01:00:00Z", "binding": expected,
            "boundary": boundary, "limits": budget, "enforcement": "allocation_time",
            "reservation": {"initial_bytes": 20, "capacity_bytes": 100,
                            "reserved_incremental_bytes": 60, "minimum_free_bytes": 10,
                            "minimum_free_inodes": 2},
            "measurement": None}
    def sign(row):
        return {"body": row, "signature": key.sign(p.canonical(row)).hex()}
    begin = sign(body)
    measurement = {"initial_bytes": 20, "final_bytes": 30, "absolute_peak_bytes": 50,
                   "incremental_peak_bytes": 30, "capacity_bytes": 100,
                   "minimum_free_bytes": 50, "minimum_free_inodes": 3,
                   "residual_bytes": 0, "residual_processes": 0,
                   "service_cpu_usec": 10, "service_memory_peak_bytes": 20,
                   "service_process_peak": 1,
                   "category_peaks": {name: 10 for name in protocol.CATEGORIES},
                   "violations": [], "unsupported_conditions": [],
                   **{name: digest(name) for name in ("terminal_state_digest",
                       "lifecycle_receipt_digest", "plan_id", "approval_id",
                       "effect_digest", "preservation_digest")}}
    terminal = {**body, "phase": "finish", "sequence": 1,
                "previous": p.digest(begin), "measurement": measurement}
    terminal_keys = ("terminal_state_digest", "lifecycle_receipt_digest", "plan_id",
                     "approval_id", "effect_digest", "preservation_digest")
    args = dict(expected=expected, boundary=boundary, trust=trust, budget=budget,
                expected_terminal={name: measurement[name] for name in terminal_keys},
                now="2026-12-08T00:30:00Z")
    assert protocol.verify_begin(begin, **{k: v for k, v in args.items()
                                          if k != "expected_terminal"}) == body
    transaction = {"begin": begin, "recovery": [], "finish": sign(terminal)}
    seen = {}
    assert protocol.verify_transaction(transaction, **args, seen=seen)["measurement"] == measurement
    with pytest.raises(p.PolicyError, match="REPLAY"):
        protocol.verify_transaction(transaction, **args, seen=seen)
    for bad in ({"minimum_free_bytes": 1}, {"residual_bytes": 1},
                {"absolute_peak_bytes": 10}, {"incremental_peak_bytes": 99}):
        invalid = {**transaction, "finish": sign({**terminal,
                    "measurement": {**measurement, **bad}})}
        with pytest.raises(p.PolicyError):
            protocol.verify_transaction(invalid, **args)
    with pytest.raises(p.PolicyError, match="BINDING_CHANGED"):
        protocol.verify_transaction(transaction, **{**args,
            "expected": {**expected, "operation": "restore"}})
    with pytest.raises(p.PolicyError, match="STALE"):
        protocol.verify_transaction(transaction, **{**args,
            "now": "2026-12-08T02:00:00Z"})
    conflict = {**transaction, "finish": sign({**terminal,
                    "measurement": {**measurement, "final_bytes": 31}})}
    with pytest.raises(p.PolicyError, match="CONFLICT"):
        protocol.verify_transaction(conflict, **args, seen=seen)

    with pytest.raises(p.PolicyError, match="TERMINAL_BINDING_CHANGED"):
        protocol.verify_transaction(transaction, **{**args, "expected_terminal":
            {**args["expected_terminal"], "approval_id": digest("other approval")}})
    recover = sign({**body, "phase": "recover", "sequence": 1,
                    "previous": p.digest(begin)})
    resumed = {"begin": begin, "recovery": [recover],
               "finish": sign({**terminal, "sequence": 2,
                               "previous": p.digest(recover)})}
    assert protocol.verify_transaction(resumed, **args)["measurement"] == measurement
    with pytest.raises(p.PolicyError, match="BINDING_CHANGED"):
        protocol.verify_transaction({**resumed, "recovery": []}, **args)
    with pytest.raises(p.PolicyError, match="DUAL_AUTHORITY_REQUIRED"):
        protocol.verify_pair({"physical_backing": transaction}, expected=expected,
                             boundaries={}, authorities={}, budgets={},
                             terminal_bindings={}, now=args["now"])
