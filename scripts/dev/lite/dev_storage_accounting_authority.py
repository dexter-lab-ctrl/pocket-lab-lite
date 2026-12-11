"""Verify independently administered physical and service accounting proofs.

The local descriptor-bound observer intentionally cannot claim device backing
allocation or shared-service attribution.  This module is the narrow bridge
for a separately administered authority when one is available.  It verifies
the signed proof and its exact lifecycle binding; it does not measure storage,
create a service, or turn a test key into operational authority.
"""
from __future__ import annotations

import hashlib
import re

import dev_storage_policy as p


CONTRACT = "p4-independent-accounting-proof"
TRUST_CONTRACT = "p4-accounting-authority"
VERSION = "pocketlab-lite.p4-independent-accounting-proof/v1"
AUTHORITY_TYPES = frozenset({"physical_backing", "service_resource"})
HEX64 = re.compile(r"^[a-f0-9]{64}$")


def _verify_signature(public_key, signature, body):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_UNAVAILABLE") from exc
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(
            bytes.fromhex(signature), p.canonical(body))
    except (InvalidSignature, ValueError, TypeError) as exc:
        raise p.PolicyError("P4_ACCOUNTING_PROOF_SIGNATURE_INVALID") from exc


def _nonnegative(value, name):
    if type(value) is not int or value < 0:
        raise p.PolicyError("P4_ACCOUNTING_PROOF_MEASUREMENT_INVALID_" + name.upper())


def _binding(expected):
    keys = (
        "case_id", "qualification_run_id", "executor_id", "source_head", "source_tree",
        "producer_id", "artifact_class", "profile_id", "operation",
        "producer_run_id", "artifact_generation", "workspace",
        "resource_scope_identity", "boundary_identity", "lifecycle_operation_id",
        "lifecycle_receipt_digest", "effect_observation_digest",
    )
    if any(key not in expected for key in keys):
        raise p.PolicyError("P4_ACCOUNTING_PROOF_BINDING_EXPECTED")
    return {key: expected[key] for key in keys}


def validate_trust(trusted):
    """Validate the reviewed identity of a separately administered authority."""
    if not isinstance(trusted, dict):
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_TRUST_INVALID")
    p.validate_schema(TRUST_CONTRACT, trusted)
    try:
        key_id = hashlib.sha256(bytes.fromhex(trusted["public_key"])).hexdigest()
    except ValueError as exc:
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_TRUST_INVALID") from exc
    if key_id != trusted["key_id"]:
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_KEY_INVALID")
    return trusted


def verify(proof, expected, trusted, *, seen=None):
    """Verify one signed proof against an exact reviewed accounting scope."""
    if not isinstance(proof, dict) or not isinstance(trusted, dict):
        raise p.PolicyError("P4_ACCOUNTING_PROOF_REQUIRED")
    p.validate_schema(CONTRACT, proof)
    validate_trust(trusted)
    body = proof["body"]
    authority_type = body["authority_type"]
    if authority_type not in AUTHORITY_TYPES:
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_TYPE_UNSUPPORTED")
    trust_keys = ("authority_id", "authority_type", "key_id", "public_key",
                  "boundary_identity")
    if any(key not in trusted for key in trust_keys):
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_TRUST_INVALID")
    if (body["authority_id"] != trusted["authority_id"]
            or authority_type != trusted["authority_type"]
            or body["authority_public_key"] != trusted["public_key"]
            or body["boundary"]["boundary_identity"] != trusted["boundary_identity"]):
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_BINDING_CHANGED")
    if body["authority_id"] == expected.get("executor_id"):
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_NOT_INDEPENDENT")
    if trusted["key_id"] == expected.get("executor_id"):
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_NOT_INDEPENDENT")
    if body["proof_id"] != p.digest({key: value for key, value in body.items()
                                      if key != "proof_id"}):
        raise p.PolicyError("P4_ACCOUNTING_PROOF_ID_CHANGED")
    if seen is not None and body["proof_id"] in seen:
        raise p.PolicyError("P4_ACCOUNTING_PROOF_REPLAYED")
    if body["case_binding"] != _binding(expected):
        raise p.PolicyError("P4_ACCOUNTING_PROOF_BINDING_CHANGED")
    if body["boundary"]["boundary_identity"] != expected["boundary_identity"]:
        raise p.PolicyError("P4_ACCOUNTING_PROOF_BOUNDARY_CHANGED")
    if body["completeness"] is not True or body["unsupported_conditions"]:
        raise p.PolicyError("P4_ACCOUNTING_PROOF_INCOMPLETE")
    interval = body["interval"]
    started = p.instant(interval["started_at"])
    finished = p.instant(interval["finished_at"])
    if finished < started:
        raise p.PolicyError("P4_ACCOUNTING_PROOF_INTERVAL_INVALID")
    measurement = body["measurement"]
    if authority_type == "physical_backing":
        if body["boundary"]["boundary_kind"] != "dedicated_physical_backing":
            raise p.PolicyError("P4_ACCOUNTING_PHYSICAL_BOUNDARY_INVALID")
        for name in ("initial_allocated_bytes", "final_allocated_bytes",
                     "peak_allocated_bytes", "metadata_allocated_bytes",
                     "journal_allocated_bytes", "minimum_free_bytes",
                     "minimum_free_inodes"):
            _nonnegative(measurement[name], name)
        if measurement["peak_allocated_bytes"] < max(
                measurement["initial_allocated_bytes"], measurement["final_allocated_bytes"]):
            raise p.PolicyError("P4_ACCOUNTING_PROOF_PEAK_INVALID")
    else:
        if body["boundary"]["boundary_kind"] != "dedicated_service_scope":
            raise p.PolicyError("P4_ACCOUNTING_SERVICE_BOUNDARY_INVALID")
        for name in ("service_cpu_usec", "service_memory_peak_bytes",
                     "service_process_peak", "service_storage_allocated_bytes"):
            _nonnegative(measurement[name], name)
    _verify_signature(trusted["public_key"], proof["signature"], body)
    # Rejected or unauthenticated input must never consume a replay slot.
    if seen is not None:
        seen.add(body["proof_id"])
    return {
        "proof_id": body["proof_id"],
        "authority_id": body["authority_id"],
        "authority_type": authority_type,
        "boundary_identity": body["boundary"]["boundary_identity"],
        "measurement": measurement,
    }
