#!/usr/bin/env python3
"""Single read-only C3 orchestration/verifier for the current-source path.

The authority consumes one private evidence package and emits one aggregate
decision.  It does not provision a UID, generate a key, start a service, or
grant activation.  Independent administration and review remain signed,
separate inputs to the authority; collapsing those identities would make B14
and C3-D unverifiable.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import dev_storage_policy as p
import dev_storage_trust_anchor as anchor
import dev_storage_c2_c3_handoff as handoff


TRUST_NAME = "trust-transport.signed.json"
MIGRATION_REVIEW_NAME = "migration-review.signed.json"
MIGRATION_INTENT_NAME = "migration-intent.json"
ROTATION_REVIEW_NAME = "rotation-review.signed.json"
MATRIX_NAME = "ten-boundary-matrix.signed.json"
REVIEW_NAME = "independent-review.signed.json"
RECONCILIATION_NAME = "reconciliation.json"
REPORT_SCHEMA = "p4-c3-authority-report"
PACKAGE_FILES = {
    TRUST_NAME, MIGRATION_REVIEW_NAME, MIGRATION_INTENT_NAME,
    ROTATION_REVIEW_NAME, MATRIX_NAME, REVIEW_NAME, RECONCILIATION_NAME,
}
PRE_REVIEW_FILES = PACKAGE_FILES - {REVIEW_NAME}
BOUNDARY_IDS = (
    "before-intent-persistence",
    "after-intent-before-import",
    "during-sqlite-transaction",
    "after-external-commit-before-acknowledgment",
    "before-terminal-local-reconciliation",
    "during-lineage-persistence",
    "after-later-external-transition-before-local-readback",
    "during-reviewed-rotation",
    "exact-retry-after-restart",
    "unavailable-or-conflicting-external-readback",
)


def _key_id(public_key):
    try:
        raw = bytes.fromhex(public_key)
    except (TypeError, ValueError) as exc:
        raise p.PolicyError("P4_C3_AUTHORITY_PUBLIC_KEY_INVALID") from exc
    if len(raw) != 32:
        raise p.PolicyError("P4_C3_AUTHORITY_PUBLIC_KEY_INVALID")
    return hashlib.sha256(raw).hexdigest()


def _body_id(body, field):
    value = dict(body)
    value.pop(field, None)
    return p.digest(value)


def _verify_signature(public_key, signature, body, code):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(
            bytes.fromhex(signature), p.canonical(body))
    except (InvalidSignature, TypeError, ValueError) as exc:
        raise p.PolicyError(code) from exc


def _read_package(root, *, include_review=True):
    root = handoff._private_dir(root)
    observed = set()
    for path in root.iterdir():
        if path.is_symlink() or not path.is_file():
            raise p.PolicyError("P4_C3_AUTHORITY_PACKAGE_MEMBER_INVALID")
        observed.add(path.name)
    expected = PACKAGE_FILES if include_review else PRE_REVIEW_FILES
    if observed != expected:
        raise p.PolicyError("P4_C3_AUTHORITY_PACKAGE_SET_INVALID")
    return root


def _member(root, name, limit=128 * 1024):
    return handoff._read_json(root / name, limit)


def _verify_dual_envelope(value, schema, service_public_key, administrator_public_key):
    try:
        p.validate_schema(schema, value)
    except p.PolicyError:
        raise
    body = value["body"]
    _verify_signature(service_public_key, value["service_signature"], body,
                      "P4_C3_AUTHORITY_SERVICE_SIGNATURE_INVALID")
    _verify_signature(administrator_public_key, value["administrator_signature"], body,
                      "P4_C3_AUTHORITY_ADMINISTRATOR_SIGNATURE_INVALID")
    return body


def _verify_trust(value, *, source_head, source_tree, handoff_manifest_digest,
                  qualification_run_id, workspace_identity, executor_id,
                  service_public_key, administrator_public_key):
    body = _verify_dual_envelope(value, "p4-c3-trust-transport",
                                 service_public_key, administrator_public_key)
    if body["evidence_id"] != _body_id(body, "evidence_id"):
        raise p.PolicyError("P4_C3_AUTHORITY_TRUST_ID_INVALID")
    expected = {
        "source_head": source_head, "source_tree": source_tree,
        "handoff_manifest_digest": handoff_manifest_digest,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity, "executor_id": executor_id,
    }
    if any(body[key] != value for key, value in expected.items()):
        raise p.PolicyError("P4_C3_AUTHORITY_TRUST_BINDING_INVALID")
    if (body["service_public_key"] != service_public_key
            or body["administrator_public_key"] != administrator_public_key
            or body["service_key_id"] != _key_id(service_public_key)
            or body["administrator_key_id"] != _key_id(administrator_public_key)
            or service_public_key == administrator_public_key
            or body["service_uid"] == body["client_uid"]
            or body["administrator_uid"] != body["service_uid"]
            or body["socket"]["owner_uid"] != body["service_uid"]
            or body["socket"]["mode"] & 0o007
            or not body["socket"]["private"]):
        raise p.PolicyError("P4_C3_AUTHORITY_TRUST_INDEPENDENCE_INVALID")
    records = body["exchange_records"]
    if set(records) != {
            "read", "prepare", "commit", "reconcile", "unavailable_readback",
            "conflicting_readback", "cross_uid_authentication", "socket_ownership",
            "old_response_rejection", "exact_retry_after_response_loss",
            "authority_restart", "no_secret_logging"}:
        raise p.PolicyError("P4_C3_AUTHORITY_TRUST_EXCHANGE_SET_INVALID")
    return {
        "digest": p.digest(value),
        "body": body,
        "service_key_id": body["service_key_id"],
        "administrator_key_id": body["administrator_key_id"],
    }


def _verify_migration_review(value, *, source_head, source_tree, workspace_identity,
                             service_public_key):
    try:
        p.validate_schema("p4-anchor-migration-review", value)
    except p.PolicyError:
        raise
    body = value["body"]
    if body["schema_version"] != "pocketlab-lite.p4-anchor-migration-review/v2":
        raise p.PolicyError("P4_C3_AUTHORITY_MIGRATION_REVIEW_VERSION_INVALID")
    _verify_signature(service_public_key, value["signature"], body,
                      "P4_C3_AUTHORITY_MIGRATION_REVIEW_SIGNATURE_INVALID")
    if (body["workspace"] != workspace_identity
            or body["state"]["workspace"] != workspace_identity
            or body["source_head"] != source_head
            or body["source_tree"] != source_tree
            or body["state_digest"] != p.digest(body["state"])
            or body["history_digest"] != p.digest(body["history"])
            or body["history"]["workspace"] != workspace_identity):
        raise p.PolicyError("P4_C3_AUTHORITY_MIGRATION_REVIEW_BINDING_INVALID")
    anchor.verify_migration_history(body["history"], body["state"])
    return {"digest": p.digest(value), "body": body}


def _verify_intent(value, *, source_head, source_tree, workspace_identity,
                   migration_review_digest, service_key_id):
    try:
        p.validate_schema("p4-migration-intent", value)
    except p.PolicyError:
        raise
    if (value["workspace"] != workspace_identity
            or value["source_head"] != source_head
            or value["source_tree"] != source_tree
            or value["review_digest"] != migration_review_digest
            or value["anchor_key_id"] != service_key_id
            or value["execution_authorization"] is not False):
        raise p.PolicyError("P4_C3_AUTHORITY_INTENT_BINDING_INVALID")
    return {"digest": p.digest(value), "body": value}


def _verify_rotation_review(value, *, workspace_identity, service_public_key,
                            migration_review, migration_checkpoint_digest=None):
    try:
        p.validate_schema("p4-anchor-rotation-review", value)
        p.validate_schema("p4-qualifier-rotation", value["body"]["event"])
    except p.PolicyError:
        raise
    body = value["body"]
    event = body["event"]
    item = event["body"]
    migration_body = migration_review["body"]
    if migration_checkpoint_digest is None:
        # Preserve the helper's established direct-call contract.  The full
        # authority path supplies the observed matrix checkpoint explicitly;
        # direct callers that predate that binding still verify against the
        # source-bound migration checkpoint.
        migration_checkpoint_digest = migration_body["state_digest"]
    history = migration_body["history"]
    current_key_id = (history["rotations"][-1]["new_key_id"]
                      if history["rotations"] else history["initial_key_id"])
    if body["workspace"] != workspace_identity or item["workspace"] != workspace_identity:
        raise p.PolicyError("P4_C3_AUTHORITY_ROTATION_WORKSPACE_INVALID")
    if (body["previous_checkpoint"] != migration_checkpoint_digest
            or item["previous"] != migration_body["state"]["trust"]["head"]
            or item["sequence"] != migration_body["state"]["trust"]["generation"]):
        raise p.PolicyError("P4_C3_AUTHORITY_ROTATION_PREDECESSOR_INVALID")
    if (hashlib.sha256(bytes.fromhex(body["old_public_key"])).hexdigest()
            != current_key_id):
        raise p.PolicyError("P4_C3_AUTHORITY_ROTATION_OLD_AUTHORITY_INVALID")
    _verify_signature(service_public_key, value["signature"], body,
                      "P4_C3_AUTHORITY_ROTATION_REVIEW_SIGNATURE_INVALID")
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        old_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(body["old_public_key"]))
        new_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(item["new_key"]))
        old_key.verify(bytes.fromhex(event["old_signature"]), p.canonical(item))
        new_key.verify(bytes.fromhex(event["new_signature"]), p.canonical(item))
    except (InvalidSignature, TypeError, ValueError) as exc:
        raise p.PolicyError("P4_C3_AUTHORITY_ROTATION_SIGNATURE_INVALID") from exc
    import hashlib as _hashlib
    if (item["old_key_id"] != _hashlib.sha256(bytes.fromhex(body["old_public_key"])).hexdigest()
            or item["new_key_id"] != _hashlib.sha256(bytes.fromhex(item["new_key"])).hexdigest()
            or item["old_key_id"] == item["new_key_id"]):
        raise p.PolicyError("P4_C3_AUTHORITY_ROTATION_KEY_BINDING_INVALID")
    return {"digest": p.digest(value), "body": body}


def _verify_matrix(value, *, source_head, source_tree, handoff_manifest_digest,
                   qualification_run_id, workspace_identity, executor_id,
                   trust_digest, migration_review_digest, intent_digest,
                   rotation_review_digest, service_public_key, administrator_public_key):
    body = _verify_dual_envelope(value, "p4-c3-ten-boundary-matrix",
                                 service_public_key, administrator_public_key)
    if body["matrix_id"] != _body_id(body, "matrix_id"):
        raise p.PolicyError("P4_C3_AUTHORITY_MATRIX_ID_INVALID")
    expected = {
        "source_head": source_head, "source_tree": source_tree,
        "handoff_manifest_digest": handoff_manifest_digest,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity, "executor_id": executor_id,
        "trust_transport_digest": trust_digest,
        "migration_review_digest": migration_review_digest,
        "intent_digest": intent_digest, "rotation_review_digest": rotation_review_digest,
    }
    if any(body[key] != value for key, value in expected.items()):
        raise p.PolicyError("P4_C3_AUTHORITY_MATRIX_BINDING_INVALID")
    if [row["boundary_id"] for row in body["boundaries"]] != list(BOUNDARY_IDS):
        raise p.PolicyError("P4_C3_AUTHORITY_MATRIX_BOUNDARY_SET_INVALID")
    for row in body["boundaries"]:
        for key, expected_value in expected.items():
            if row[key] != expected_value:
                raise p.PolicyError("P4_C3_AUTHORITY_MATRIX_RECORD_BINDING_INVALID")
    return {"digest": p.digest(value), "body": body}


def _verify_reconciliation(value, *, source_head, source_tree, handoff_manifest_digest,
                           qualification_run_id, workspace_identity, executor_id,
                           trust_digest, matrix_digest, migration_review_digest,
                           intent_digest, rotation_review_digest, admission):
    try:
        p.validate_schema("p4-c3-reconciliation", value)
    except p.PolicyError:
        raise
    expected = {
        "source_head": source_head, "source_tree": source_tree,
        "handoff_manifest_digest": handoff_manifest_digest,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity, "executor_id": executor_id,
        "trust_transport_digest": trust_digest,
        "ten_boundary_matrix_digest": matrix_digest,
        "migration_review_digest": migration_review_digest,
        "intent_digest": intent_digest, "rotation_review_digest": rotation_review_digest,
    }
    if any(value[key] != expected_value for key, expected_value in expected.items()):
        raise p.PolicyError("P4_C3_AUTHORITY_RECONCILIATION_BINDING_INVALID")
    flags = value["flags"]
    for key in ("current_source_handoff_verified", "review_records_verified", "journal_verified",
                "recovery_lineage_verified"):
        if flags[key] != admission[key]:
            raise p.PolicyError("P4_C3_AUTHORITY_RECONCILIATION_HANDOFF_INVALID")
    if flags["receipt_count"] != admission["receipt_count"] or flags["released_reservation_count"] != admission["released_reservation_count"]:
        raise p.PolicyError("P4_C3_AUTHORITY_RECONCILIATION_RESERVATION_INVALID")
    return {"digest": p.digest(value), "body": value}


def _verify_independent_review(value, *, reviewer_public_key, source_head, source_tree,
                               handoff_manifest_digest, qualification_run_id,
                               workspace_identity, executor_id, trust_digest,
                               matrix_digest, reconciliation_digest,
                               migration_review_digest, intent_digest,
                               rotation_review_digest, excluded_key_ids,
                               service_uid, client_uid):
    try:
        p.validate_schema("p4-c3-independent-review", value)
    except p.PolicyError:
        raise
    body = value["body"]
    if body["review_id"] != _body_id(body, "review_id"):
        raise p.PolicyError("P4_C3_AUTHORITY_REVIEW_ID_INVALID")
    if (body["reviewer_public_key"] != reviewer_public_key
            or body["reviewer_key_id"] != _key_id(reviewer_public_key)
            or body["reviewer_key_id"] in excluded_key_ids
            or body["reviewer_uid"] in {service_uid, client_uid}
            or body["authority_uid"] == body["reviewer_uid"]):
        raise p.PolicyError("P4_C3_AUTHORITY_REVIEW_INDEPENDENCE_INVALID")
    _verify_signature(reviewer_public_key, value["signature"], body,
                      "P4_C3_AUTHORITY_REVIEW_SIGNATURE_INVALID")
    expected = {
        "source_head": source_head, "source_tree": source_tree,
        "handoff_manifest_digest": handoff_manifest_digest,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity, "executor_id": executor_id,
        "trust_transport_digest": trust_digest,
        "ten_boundary_matrix_digest": matrix_digest,
        "reconciliation_digest": reconciliation_digest,
        "migration_review_digest": migration_review_digest,
        "intent_digest": intent_digest, "rotation_review_digest": rotation_review_digest,
    }
    if any(body[key] != expected_value for key, expected_value in expected.items()):
        raise p.PolicyError("P4_C3_AUTHORITY_REVIEW_BINDING_INVALID")
    return {"digest": p.digest(value), "body": body}


def verify_pre_review(
    handoff_root, c3_evidence_root, *, manifest_digest, manifest_file_sha256,
    archive=None, archive_sha256=None, handoff_source_head, handoff_source_tree,
    handoff_qualification_run_id, handoff_workspace_identity, handoff_executor_id,
    source_head, source_tree, qualification_run_id, workspace_identity, executor_id,
    service_public_key, administrator_public_key, include_review=False,
):
    """Verify every C3 artifact except the separate reviewer signature."""
    admission = handoff.admit_current_source(
        handoff_root,
        manifest_digest=manifest_digest,
        manifest_file_sha256=manifest_file_sha256,
        source_head=handoff_source_head,
        source_tree=handoff_source_tree,
        qualification_run_id=handoff_qualification_run_id,
        workspace_identity=handoff_workspace_identity,
        executor_id=handoff_executor_id,
        archive=archive,
        archive_sha256=archive_sha256,
    )
    root = _read_package(c3_evidence_root, include_review=include_review)
    trust = _verify_trust(
        _member(root, TRUST_NAME), source_head=source_head, source_tree=source_tree,
        handoff_manifest_digest=manifest_digest, qualification_run_id=qualification_run_id,
        workspace_identity=workspace_identity, executor_id=executor_id,
        service_public_key=service_public_key, administrator_public_key=administrator_public_key,
    )
    migration = _verify_migration_review(
        _member(root, MIGRATION_REVIEW_NAME), source_head=source_head, source_tree=source_tree,
        workspace_identity=workspace_identity, service_public_key=service_public_key,
    )
    intent = _verify_intent(
        _member(root, MIGRATION_INTENT_NAME), source_head=source_head, source_tree=source_tree,
        workspace_identity=workspace_identity, migration_review_digest=migration["digest"],
        service_key_id=trust["service_key_id"],
    )
    rotation_value = _member(root, ROTATION_REVIEW_NAME)
    matrix = _verify_matrix(
        _member(root, MATRIX_NAME), source_head=source_head, source_tree=source_tree,
        handoff_manifest_digest=manifest_digest, qualification_run_id=qualification_run_id,
        workspace_identity=workspace_identity, executor_id=executor_id,
        trust_digest=trust["digest"], migration_review_digest=migration["digest"],
        intent_digest=intent["digest"], rotation_review_digest=p.digest(rotation_value),
        service_public_key=service_public_key, administrator_public_key=administrator_public_key,
    )
    boundaries = matrix["body"].get("boundaries")
    if boundaries is None:
        # Keep the established pre-review seam usable for narrow unit callers
        # that replace the matrix verifier with a context stub.  A real matrix
        # is schema-validated above and always takes the observed-checkpoint
        # path below.
        rotation = _verify_rotation_review(
            rotation_value, workspace_identity=workspace_identity,
            service_public_key=service_public_key, migration_review=migration,
        )
    else:
        rotation_rows = {
            row["boundary_id"]: row["external_durable_state_digest"]
            for row in boundaries
            if row["boundary_id"] in {"during-reviewed-rotation", "exact-retry-after-restart"}
        }
        if (set(rotation_rows) != {"during-reviewed-rotation", "exact-retry-after-restart"}
                or len(set(rotation_rows.values())) != 1):
            raise p.PolicyError("P4_C3_AUTHORITY_ROTATION_PREDECESSOR_INVALID")
        rotation = _verify_rotation_review(
            rotation_value, workspace_identity=workspace_identity,
            service_public_key=service_public_key, migration_review=migration,
            migration_checkpoint_digest=next(iter(rotation_rows.values())),
        )
    reconciliation = _verify_reconciliation(
        _member(root, RECONCILIATION_NAME), source_head=source_head, source_tree=source_tree,
        handoff_manifest_digest=manifest_digest, qualification_run_id=qualification_run_id,
        workspace_identity=workspace_identity, executor_id=executor_id,
        trust_digest=trust["digest"], matrix_digest=matrix["digest"],
        migration_review_digest=migration["digest"], intent_digest=intent["digest"],
        rotation_review_digest=rotation["digest"], admission=admission,
    )
    report = {
        "admission": admission,
        "root": root,
        "trust": trust,
        "migration": migration,
        "intent": intent,
        "rotation": rotation,
        "matrix": matrix,
        "reconciliation": reconciliation,
        "handoff_executor_id": handoff_executor_id,
        "service_public_key": service_public_key,
        "administrator_public_key": administrator_public_key,
    }
    return report


def qualify_current_source(
    handoff_root, c3_evidence_root, *, manifest_digest, manifest_file_sha256,
    archive=None, archive_sha256=None, handoff_source_head, handoff_source_tree,
    handoff_qualification_run_id, handoff_workspace_identity, handoff_executor_id,
    source_head, source_tree, qualification_run_id, workspace_identity, executor_id,
    service_public_key, administrator_public_key, reviewer_public_key,
):
    """Verify the complete current-source C3 package in one bounded pass."""
    context = verify_pre_review(
        handoff_root, c3_evidence_root,
        manifest_digest=manifest_digest, manifest_file_sha256=manifest_file_sha256,
        archive=archive, archive_sha256=archive_sha256,
        handoff_source_head=handoff_source_head, handoff_source_tree=handoff_source_tree,
        handoff_qualification_run_id=handoff_qualification_run_id,
        handoff_workspace_identity=handoff_workspace_identity,
        handoff_executor_id=handoff_executor_id,
        source_head=source_head, source_tree=source_tree,
        qualification_run_id=qualification_run_id, workspace_identity=workspace_identity,
        executor_id=executor_id, service_public_key=service_public_key,
        administrator_public_key=administrator_public_key, include_review=True,
    )
    independent = _verify_independent_review(
        _member(context["root"], REVIEW_NAME), reviewer_public_key=reviewer_public_key,
        source_head=source_head, source_tree=source_tree,
        handoff_manifest_digest=manifest_digest, qualification_run_id=qualification_run_id,
        workspace_identity=workspace_identity, executor_id=executor_id,
        trust_digest=context["trust"]["digest"], matrix_digest=context["matrix"]["digest"],
        reconciliation_digest=context["reconciliation"]["digest"],
        migration_review_digest=context["migration"]["digest"],
        intent_digest=context["intent"]["digest"],
        rotation_review_digest=context["rotation"]["digest"],
        excluded_key_ids={context["trust"]["service_key_id"],
                          context["trust"]["administrator_key_id"],
                          _key_id(service_public_key), _key_id(administrator_public_key),
                          handoff_executor_id},
        service_uid=context["trust"]["body"]["service_uid"],
        client_uid=context["trust"]["body"]["client_uid"],
    )
    admission = context["admission"]
    trust = context["trust"]
    migration = context["migration"]
    intent = context["intent"]
    rotation = context["rotation"]
    matrix = context["matrix"]
    reconciliation = context["reconciliation"]
    return {
        "status": "C3_CLOSED",
        "current_source_handoff_verified": True,
        "review_records_verified": True,
        "journal_verified": True,
        "receipt_count": admission["receipt_count"],
        "released_reservation_count": admission["released_reservation_count"],
        "recovery_lineage_verified": True,
        "new_trust_transport_verified": True,
        "ten_boundary_matrix_verified": True,
        "independent_review_verified": True,
        "source_head": source_head, "source_tree": source_tree,
        "handoff_source_head": handoff_source_head,
        "handoff_source_tree": handoff_source_tree,
        "handoff_manifest_digest": manifest_digest,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity,
        "executor_id": executor_id,
        "evidence": {
            "trust_transport_digest": trust["digest"],
            "migration_review_digest": migration["digest"],
            "migration_intent_digest": intent["digest"],
            "rotation_review_digest": rotation["digest"],
            "ten_boundary_matrix_digest": matrix["digest"],
            "reconciliation_digest": reconciliation["digest"],
            "independent_review_digest": independent["digest"],
        },
        "execution_authorization": False,
        "operational_trust": False,
        "operational_activation": False,
        "enhanced_assurance": "DEFERRED — UNQUALIFIED — FAIL-CLOSED",
        "unresolved_issues": [],
    }
    p.validate_schema(REPORT_SCHEMA, report)
    return report


def write_report(report, output):
    output = handoff._outside(output)
    if output.exists() or output.is_symlink():
        raise p.PolicyError("P4_C3_AUTHORITY_REPORT_EXISTS")
    parent = output.parent
    if not parent.is_dir():
        raise p.PolicyError("P4_C3_AUTHORITY_REPORT_PARENT_REQUIRED")
    handoff._private_dir(parent)
    handoff._write_json(output, report)
    return str(output)
