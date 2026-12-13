#!/usr/bin/env python3
"""Programmable independent C3 reviewer.

Run this under a separately administered UID with a separately supplied
disposable development key.  The reviewer re-runs the single authority's
pre-review checks, signs only the exact reconciliation it observed, and never
grants activation or modifies the evidence package.
"""
from __future__ import annotations

import os
from pathlib import Path

import dev_storage_c3_authority as authority
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, read_bounded
from dev_storage_planning import now_utc


def _read_private_key(path):
    path = Path(path)
    if (not path.is_absolute() or path.is_relative_to(p.ROOT)
            or path.is_symlink() or not path.is_file()):
        raise p.PolicyError("P4_C3_REVIEWER_KEY_PATH_INVALID")
    with absolute_dir(path.parent) as parent:
        raw = read_bounded(parent, path.name, 32)
    if len(raw) != 32:
        raise p.PolicyError("P4_C3_REVIEWER_KEY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(raw)
    except (TypeError, ValueError) as exc:
        raise p.PolicyError("P4_C3_REVIEWER_KEY_INVALID") from exc


def review_current_source(
    handoff_root, c3_evidence_root, output, reviewer_key_file, *,
    reviewer_uid, authority_uid, manifest_digest, manifest_file_sha256,
    archive=None, archive_sha256=None, handoff_source_head, handoff_source_tree,
    handoff_qualification_run_id, handoff_workspace_identity, handoff_executor_id,
    source_head, source_tree, qualification_run_id, workspace_identity, executor_id,
    service_public_key, administrator_public_key,
):
    if reviewer_uid != os.geteuid() or reviewer_uid == authority_uid:
        raise p.PolicyError("P4_C3_REVIEWER_UID_NOT_INDEPENDENT")
    key = _read_private_key(reviewer_key_file)
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    public_key = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    context = authority.verify_pre_review(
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
        administrator_public_key=administrator_public_key, include_review=False,
    )
    trust_body = context["trust"]["body"]
    reviewer_key_id = authority._key_id(public_key)
    if (reviewer_key_id in {context["trust"]["service_key_id"],
                            context["trust"]["administrator_key_id"],
                            handoff_executor_id}
            or reviewer_uid in {trust_body["service_uid"], trust_body["client_uid"]}):
        raise p.PolicyError("P4_C3_REVIEWER_IDENTITY_REUSED")
    body = {
        "schema_version": "pocketlab-lite.p4-c3-independent-review/v1",
        "review_id": "0" * 64,
        "reviewer_public_key": public_key,
        "reviewer_key_id": reviewer_key_id,
        "source_head": source_head,
        "source_tree": source_tree,
        "handoff_manifest_digest": manifest_digest,
        "trust_transport_digest": context["trust"]["digest"],
        "ten_boundary_matrix_digest": context["matrix"]["digest"],
        "reconciliation_digest": context["reconciliation"]["digest"],
        "migration_review_digest": context["migration"]["digest"],
        "intent_digest": context["intent"]["digest"],
        "rotation_review_digest": context["rotation"]["digest"],
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity,
        "executor_id": executor_id,
        "reviewer_uid": reviewer_uid,
        "authority_uid": authority_uid,
        "service_uid": trust_body["service_uid"],
        "client_uid": trust_body["client_uid"],
        "decision": "approved",
        "reviewer_independent": True,
        "unresolved_issues": [],
        "cleanup_verified": True,
        "reviewed_at": now_utc(),
    }
    body["review_id"] = authority._body_id(body, "review_id")
    envelope = {"schema_version": body["schema_version"],
                "body": body, "signature": key.sign(p.canonical(body)).hex()}
    p.validate_schema("p4-c3-independent-review", envelope)
    output = Path(output)
    if (not output.is_absolute() or output.is_relative_to(p.ROOT)
            or output.exists() or output.is_symlink() or not output.parent.is_dir()):
        raise p.PolicyError("P4_C3_REVIEWER_OUTPUT_INVALID")
    authority.handoff._private_dir(output.parent)
    authority.handoff._write_json(output, envelope)
    return {
        "status": "INDEPENDENT_REVIEW_SIGNED",
        "review_digest": p.digest(envelope),
        "reconciliation_digest": context["reconciliation"]["digest"],
        "reviewer_key_id": reviewer_key_id,
        "reviewer_uid": reviewer_uid,
        "authority_uid": authority_uid,
        "execution_authorization": False,
        "operational_activation": False,
    }
