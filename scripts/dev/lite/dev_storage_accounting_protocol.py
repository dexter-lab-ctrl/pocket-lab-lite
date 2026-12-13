"""C2 dedicated accounting authority protocol (source interface, not a service).

A reviewed external allocation authority must enforce all limits at allocation
time, including its own journal and finalization storage. Signed statements
are evidence, never filesystem authority. No local fallback, provisioning,
signing, or production activation is implemented here.
"""
from __future__ import annotations

from datetime import timedelta
import re

import dev_storage_policy as p
from dev_storage_accounting_authority import _verify_signature, validate_trust

VERSION = "pocketlab-lite.p4-accounting-transaction/v1"
CONTRACT = "p4-accounting-transaction"
HEX = re.compile(r"^[a-f0-9]{64}$")
TYPES = ("physical_backing", "service_resource")
CATEGORIES = ("artifact", "temporary", "staging", "archive_restore",
              "quarantine_retirement", "recovery", "evidence",
              "service", "metadata", "journal", "open_unlinked")
LIMITS = ("aggregate_storage_bytes", "temporary_storage_bytes",
          "staging_storage_bytes", "archive_restore_storage_bytes",
          "free_bytes_reserve", "free_inode_reserve", "cpu_usec",
          "memory_bytes", "processes")


def _deny(reason):
    raise p.PolicyError("P4_ACCOUNTING_TRANSACTION_" + reason)


def _hex(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def _integer(value):
    return type(value) is int and value >= 0


def _message(message, trust, expected, boundary, *, phase, previous,
             sequence, now):
    p.validate_schema(CONTRACT, message)
    body = message["body"]
    validate_trust(trust)
    if (body["schema_version"] != VERSION or body["phase"] != phase
            or body["sequence"] != sequence or body["previous"] != previous
            or body["authority_id"] != trust["authority_id"]
            or body["authority_type"] != trust["authority_type"]
            or body["key_id"] != trust["key_id"]
            or body["boundary"] != boundary
            or boundary["boundary_identity"] != trust["boundary_identity"]
            or body["binding"] != expected):
        _deny("BINDING_CHANGED")
    if (expected["executor_id"] in {trust["key_id"], trust["authority_id"]}
            or boundary["source_identity"] == boundary["destination_identity"]
            or boundary["workspace"] != expected["workspace"]):
        _deny("BOUNDARY_NOT_INDEPENDENT")
    issued, expires, current = map(p.instant, (body["issued_at"],
                                                 body["expires_at"], now))
    if not issued <= current < expires or expires - issued > timedelta(hours=2):
        _deny("STALE")
    _verify_signature(trust["public_key"], message["signature"], body)
    return body


def verify_begin(message, *, expected, boundary, trust, budget, now):
    """Authenticate the exact reservation before any allocation is admitted."""
    if not isinstance(trust, dict) or not isinstance(boundary, dict):
        _deny("AUTHORITY_UNAVAILABLE")
    if any(not _integer(budget.get(key)) for key in LIMITS):
        _deny("LIMITS_INVALID")
    begin = _message(message, trust, expected, boundary, phase="begin",
                     previous=None, sequence=0, now=now)
    if begin["limits"] != {key: budget[key] for key in LIMITS}:
        _deny("LIMITS_CHANGED")
    if begin["measurement"] is not None:
        _deny("BEGIN_MEASUREMENT_INVALID")
    expected_semantics = ("exclusive_physical_categories/v1"
                          if trust["authority_type"] == "physical_backing"
                          else "exclusive_service_scope/v1")
    if (begin["enforcement"] != "allocation_time"
            or boundary["authority_mode"] != "dedicated"
            or boundary["semantics"] != expected_semantics
            or boundary["storage_identity"] == boundary["source_identity"]):
        _deny("UNSUPPORTED_BOUNDARY")
    reserve = begin["reservation"]
    if (trust["authority_type"] == "physical_backing" and
            (reserve["reserved_incremental_bytes"] != budget["aggregate_storage_bytes"]
             or reserve["minimum_free_bytes"] != budget["free_bytes_reserve"]
             or reserve["minimum_free_inodes"] != budget["free_inode_reserve"]
             or reserve["initial_bytes"] + reserve["reserved_incremental_bytes"]
                 + reserve["minimum_free_bytes"] > reserve["capacity_bytes"])):
        _deny("RESERVATION_INVALID")
    if (trust["authority_type"] == "service_resource"
            and any(reserve[key] != 0 for key in
                    ("initial_bytes", "reserved_incremental_bytes", "minimum_free_inodes"))):
        _deny("SERVICE_RESERVATION_INVALID")
    return begin


def verify_generation_reservation(message, *, transaction_id,
                                  reservation_id, begin_binding,
                                  expected_binding, trust, now):
    """Verify the signed exact producer-generation finalization record."""
    if not isinstance(message, dict) or set(message) != {"body", "signature"}:
        _deny("GENERATION_RESERVATION_REQUIRED")
    p.validate_schema("p4-generation-reservation", message)
    body = message["body"]
    required = {"schema_version", "transaction_id", "generation_reservation_id",
                "begin_binding_digest", "binding", "authority_id",
                "authority_type", "key_id", "at"}
    if (set(body) != required or body["schema_version"] != "pocketlab-lite.p4-generation-reservation/v1"
            or body["transaction_id"] != transaction_id
            or body["generation_reservation_id"] != reservation_id
            or body["begin_binding_digest"] != p.digest(begin_binding)
            or body["binding"] != expected_binding
            or body["authority_id"] != trust["authority_id"]
            or body["authority_type"] != trust["authority_type"]
            or body["key_id"] != trust["key_id"]):
        _deny("GENERATION_BINDING_CHANGED")
    issued = p.instant(body["at"])
    current = p.instant(now)
    if issued > current or current - issued > timedelta(hours=2):
        _deny("GENERATION_STALE")
    _verify_signature(trust["public_key"], message["signature"], body)
    return body


def verify_transaction(transaction, *, expected, boundary, trust, budget,
                       expected_terminal, now, seen=None, begin_expected=None):
    """Verify begin, optional recovery and terminal receipts.

    The caller must obtain the begin receipt before any producer allocation
    and retain it durably outside the producer's control. The trusted service
    must enforce the reservation itself; this verifier cannot establish that
    an OS or storage service actually implements the claimed controls.
    Re-reading immutable evidence is distinct from accepting a new transaction.
    """
    if (not isinstance(transaction, dict)
            or set(transaction) not in ({"begin", "recovery", "finish"},
                                        {"begin", "generation", "recovery", "finish"})):
        _deny("REQUIRED")
    begin_expected = begin_expected or expected
    begin = verify_begin(transaction["begin"], expected=begin_expected,
                         boundary=boundary, trust=trust, budget=budget, now=now)
    prior = transaction["begin"]
    if "generation" in transaction:
        generation = verify_generation_reservation(
            transaction["generation"], transaction_id=begin["transaction_id"],
            reservation_id=begin.get("generation_reservation_id"),
            begin_binding=begin["binding"], expected_binding=expected,
            trust=trust, now=now)
        prior = transaction["generation"]
    recovery = transaction["recovery"]
    if not isinstance(recovery, list) or len(recovery) > 16:
        _deny("RECOVERY_INVALID")
    recovery_expected = expected if "generation" in transaction else begin_expected
    for index, message in enumerate(recovery, 1):
        recovered = _message(message, trust, recovery_expected, boundary,
                             phase="recover", previous=p.digest(prior),
                             sequence=index + (1 if "generation" in transaction else 0), now=now)
        if (recovered["transaction_id"] != begin["transaction_id"]
                or recovered["limits"] != begin["limits"]
                or recovered["reservation"] != begin["reservation"]
                or recovered["enforcement"] != begin["enforcement"]
                or recovered["measurement"] is not None
                or p.instant(recovered["issued_at"]) < p.instant(prior["body"]["issued_at"])):
            _deny("RECOVERY_CHANGED")
        prior = message
    finish = _message(transaction["finish"], trust, expected, boundary,
                      phase="finish", previous=p.digest(prior),
                      sequence=len(recovery) + 1 + (1 if "generation" in transaction else 0), now=now)
    if (finish["transaction_id"] != begin["transaction_id"]
            or finish["limits"] != begin["limits"]
            or finish["reservation"] != begin["reservation"]
            or finish["enforcement"] != begin["enforcement"]
            or p.instant(finish["issued_at"]) < p.instant(prior["body"]["issued_at"])):
        _deny("FINALIZATION_CHANGED")
    if begin_expected != expected:
        reservation_id = begin.get("generation_reservation_id")
        if (not isinstance(reservation_id, str)
                or not re.fullmatch(r"[a-f0-9]{32}", reservation_id)
                or finish.get("generation_reservation_id") != reservation_id):
            _deny("GENERATION_RESERVATION_REQUIRED")
    m = finish["measurement"]
    if not isinstance(m, dict):
        _deny("MEASUREMENT_REQUIRED")
    terminal_keys = {"terminal_state_digest", "lifecycle_receipt_digest",
                     "plan_id", "approval_id", "effect_digest", "preservation_digest"}
    if (not isinstance(expected_terminal, dict)
            or set(expected_terminal) != terminal_keys
            or any(not _hex(value) or m[key] != value
                   for key, value in expected_terminal.items())):
        _deny("TERMINAL_BINDING_CHANGED")
    initial, terminal, peak = (m[key] for key in
                               ("initial_bytes", "final_bytes", "absolute_peak_bytes"))
    if trust["authority_type"] == "physical_backing":
        physical_invalid = (
            initial != begin["reservation"]["initial_bytes"]
            or m["capacity_bytes"] != begin["reservation"]["capacity_bytes"]
            or peak < max(initial, terminal)
            or m["incremental_peak_bytes"] != peak - initial
            or peak > m["capacity_bytes"]
            or peak - initial > budget["aggregate_storage_bytes"]
            or m["minimum_free_bytes"] < budget["free_bytes_reserve"]
            or m["minimum_free_inodes"] < budget["free_inode_reserve"]
            or peak + m["minimum_free_bytes"] > m["capacity_bytes"])
    else:
        physical_invalid = any(m[key] != 0 for key in
                               ("initial_bytes", "final_bytes", "absolute_peak_bytes",
                                "incremental_peak_bytes", "capacity_bytes",
                                "minimum_free_bytes", "minimum_free_inodes"))
    if (physical_invalid or m["residual_bytes"] != 0
            or m["residual_processes"] != 0
            or m["violations"] or m["unsupported_conditions"]):
        _deny("MEASUREMENT_OR_RESERVE_INVALID")
    categories = m["category_peaks"]
    if (set(categories) != set(CATEGORIES)
            or any(not _integer(v) or v > peak for v in categories.values())
            or (trust["authority_type"] == "physical_backing"
                and categories["temporary"] > budget["temporary_storage_bytes"])
            or categories["staging"] > budget["staging_storage_bytes"]
            or categories["archive_restore"] > budget["archive_restore_storage_bytes"]
            or m["service_cpu_usec"] > budget["cpu_usec"]
            or m["service_memory_peak_bytes"] > budget["memory_bytes"]
            or m["service_process_peak"] > budget["processes"]):
        _deny("CATEGORY_OR_SERVICE_LIMIT")
    # Absolute category peaks need not be simultaneous; do not sum them.
    # The external boundary attests the single exclusive aggregate peak.
    identity = (trust["key_id"], begin["transaction_id"])
    digest = p.digest(transaction["finish"])
    if seen is not None:
        if identity in seen:
            _deny("REPLAY" if seen[identity] == digest else "CONFLICT")
        seen[identity] = digest
    return {"transaction_id": begin["transaction_id"], "terminal_digest": digest,
            "authority_type": trust["authority_type"], "measurement": m}


def require_authorities(budget, *, configured=False):
    """Fail before side effects when a required transport is not configured."""
    if budget.get("assurance_profile") == "standard" and (
            budget.get("physical_backing_required")
            or budget.get("service_attribution_required")
            or budget.get("accounting_transaction_required")):
        _deny("STANDARD_ENHANCED_REQUIREMENT_MISMATCH")
    if (budget.get("physical_backing_required")
            or budget.get("service_attribution_required")
            or budget.get("accounting_transaction_required")) and not configured:
        _deny("AUTHORITY_UNAVAILABLE")


def verify_pair(transactions, *, expected, boundaries, authorities, budgets,
                terminal_bindings, now, seen=None, begin_expected=None):
    """Require both independently trusted dimensions, atomically on acceptance.

    The caller must supply reviewed trust and boundary records, not records
    copied from the evidence envelope. The replay ledger must be held by the
    protected authority across process restarts. This function only stages
    in-memory changes; it does not pretend to supply that durable ledger.
    """
    if any(not isinstance(value, dict) or set(value) != set(TYPES)
           for value in (transactions, boundaries, authorities, budgets,
                         terminal_bindings)):
        _deny("DUAL_AUTHORITY_REQUIRED")
    if any(authorities[kind].get("authority_type") != kind for kind in TYPES):
        _deny("DUAL_AUTHORITY_CHANGED")
    if (len({authorities[kind].get("key_id") for kind in TYPES}) != 2
            or len({authorities[kind].get("authority_id") for kind in TYPES}) != 2):
        _deny("DUAL_AUTHORITY_NOT_INDEPENDENT")
    staged = dict(seen) if seen is not None else None
    results = {}
    for kind in TYPES:
        results[kind] = verify_transaction(
            transactions[kind], expected=expected, boundary=boundaries[kind],
            trust=authorities[kind], budget=budgets[kind],
            expected_terminal=terminal_bindings[kind], now=now, seen=staged,
            begin_expected=(begin_expected[kind] if isinstance(begin_expected, dict)
                            and kind in begin_expected else None))
    if seen is not None:
        seen.update(staged)
    return results
