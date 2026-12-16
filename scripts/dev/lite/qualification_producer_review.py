#!/usr/bin/env python3
"""Independent QL-I readback for the real Q4 producer receipts.

The case runner owns generation and writes an unsigned draft.  This module is
the reviewer-side boundary: it reopens the exact draft, checks fresh Enhanced
producer evidence and preservation/resource observations, binds the review to
the current run and source, and obtains a purpose-limited signature from the
external authority.  A signature over an executor-selected digest alone is
never accepted.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import secrets

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, require_private
from dev_storage_receipts import atomic_record, record
from qualification_independent_authority import (SignerClient, request_document,
                                                  verify_response)


CASES = {"Q4-005": "cache-github", "Q4-006": "cache-pypi"}
MAX_RECEIPT = 512 * 1024


class ReviewError(ValueError):
    pass


def _fail(code: str):
    raise ReviewError(code)


def _hex(value: object, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def _draft(output: Path, case: str, *, workspace_root: Path | None = None) -> dict:
    with absolute_dir(output) as fd:
        require_private(fd)
        body = record(fd, case + ".draft.json", limit=MAX_RECEIPT)
    if (body.get("case_id") != case or body.get("result") != "passed"
            or body.get("assurance_profile") != "enhanced"
            or body.get("assurance_classification") != "ENHANCED_REQUIRED"
            or body.get("evidence_payload_digest") != p.digest(body.get("evidence_payload"))):
        _fail("QLI_PRODUCER_DRAFT_NOT_FRESH_ENHANCED")
    payload = body.get("evidence_payload")
    if not isinstance(payload, dict):
        _fail("QLI_PRODUCER_EVIDENCE_INVALID")
    fixture = body.get("fixture_observation")
    resources = payload.get("resources")
    if (not isinstance(fixture, dict) or not isinstance(fixture.get("artifacts"), list)
            or not fixture["artifacts"] or not isinstance(fixture.get("preservation"), dict)
            or not isinstance(resources, dict)
            or not isinstance(payload.get("publication_observation"), dict)):
        _fail("QLI_PRODUCER_READBACK_INCOMPLETE")
    preservation = fixture["preservation"]
    if (not isinstance(preservation.get("before"), list)
            or not isinstance(preservation.get("after"), list)
            or preservation.get("before") != preservation.get("after")
            or payload.get("resource_observation") is None):
        _fail("QLI_PRODUCER_PRESERVATION_UNPROVED")
    if any(not isinstance(row, dict) or not _hex(row.get("run_id"), 32)
           or not _hex(row.get("content_digest"), 64)
           for row in fixture["artifacts"]):
        _fail("QLI_PRODUCER_ARTIFACT_IDENTITY_INVALID")
    # Reopen the actual producer namespace through the existing independent
    # P4 readback owner.  A local fixture row or a signature over its digest is
    # not sufficient evidence of a fresh protected artifact.
    try:
        from dev_storage_real_case import namespaces_for, preserved_artifacts, readback
        lane = CASES[case]
        runs = [row["run_id"] for row in fixture["artifacts"]]
        if workspace_root is None:
            _fail("QLI_PRODUCER_INDEPENDENT_READBACK_UNAVAILABLE")
        observed = readback(Path(workspace_root), lane, runs, body["source_head"])
        published = {key: value for key, value in fixture.items() if key != "preservation"}
        run_map = {definition[0]: {run} for definition, run in zip(namespaces_for(lane), runs)}
        if observed != published or preserved_artifacts(Path(workspace_root), lane, run_map) != preservation["before"]:
            _fail("QLI_PRODUCER_INDEPENDENT_READBACK_CHANGED")
        if len(runs) != len(namespaces_for(lane)):
            _fail("QLI_PRODUCER_INDEPENDENT_READBACK_INCOMPLETE")
    except ReviewError:
        raise
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ReviewError("QLI_PRODUCER_INDEPENDENT_READBACK_UNAVAILABLE") from exc
    return body


def claims(policy: dict, run_id: str, case: str, body: dict, *, grant_id: str) -> dict:
    if case not in CASES or not _hex(run_id, 32):
        _fail("QLI_PRODUCER_REVIEW_SCOPE_INVALID")
    payload = body["evidence_payload"]
    artifact_digest = p.digest(body.get("fixture_observation"))
    if (body.get("source_head") is None or body.get("source_tree") is None
            or not _hex(body.get("source_head"), 40)
            or not _hex(body.get("source_tree"), 40)):
        _fail("QLI_PRODUCER_SOURCE_IDENTITY_INVALID")
    if not _hex(grant_id, 32):
        _fail("QLI_PRODUCER_GRANT_BINDING_INVALID")
    return {
        "case_id": case,
        "receipt_digest": p.digest(body),
        "artifact_digest": artifact_digest,
        "source_commit": body.get("source_head"),
        "source_tree": body.get("source_tree"),
        "run_id": run_id,
        "grant_id": grant_id,
        "target_identity": policy["target_identity"],
        "audit_identity": "qli-independent-producer-review",
    }


def review(policy: dict, policy_digest: str, run_id: str, case: str,
           output: Path, binding: dict, *, signer: SignerClient | None = None) -> dict:
    body = _draft(output, case, workspace_root=Path(policy["checkout"]))
    if (body.get("qualification_run_id") != run_id
            or body.get("source_head") != binding.get("candidate_commit")
            or body.get("source_tree") != binding.get("candidate_tree")):
        _fail("QLI_PRODUCER_SOURCE_BINDING_CHANGED")
    artifact_digest = p.digest(body.get("fixture_observation"))
    seed = hashlib.sha256(("pocketlab-lite:qli-producer-evidence:" + run_id
                           + ":" + case + ":" + artifact_digest).encode()).hexdigest()
    expected_binding = {
        **binding,
        "purpose": "qualification-evidence",
        "capability": "producer-review",
        "artifact_identity": case,
        "artifact_digest": artifact_digest,
        "operation_id": seed[:32],
    }
    expected_claims = claims(policy, run_id, case, body,
                             grant_id=str(expected_binding["grant_identity"]))
    expected_nonce = hashlib.sha256((seed + ":nonce").encode()).hexdigest()
    intent_path = output / (case + ".independent-signing-intent.json")
    request = None
    if intent_path.exists() or intent_path.is_symlink():
        with absolute_dir(output) as fd:
            intent = record(fd, case + ".independent-signing-intent.json", limit=MAX_RECEIPT)
        request = intent.get("request") if isinstance(intent, dict) else None
        if (not isinstance(request, dict)
                or intent.get("request_digest") != p.digest(request)
                or request.get("binding") != expected_binding
                or request.get("claims") != expected_claims
                or request.get("operation_id") != expected_binding["operation_id"]
                or request.get("nonce") != expected_nonce):
            _fail("QLI_PRODUCER_SIGNING_INTENT_CHANGED")
    else:
        evidence_binding = expected_binding
        request = request_document(
            purpose="evidence", binding=evidence_binding, claims=expected_claims,
            nonce=expected_nonce)
        with absolute_dir(output) as fd:
            require_private(fd)
            atomic_record(fd, case + ".independent-signing-intent.json",
                          {"schema_version": "pocketlab-lite.qli-producer-signing-intent/v1",
                           "case_id": case, "run_id": run_id, "request": request,
                           "request_digest": p.digest(request), "sanitized": True},
                          limit=MAX_RECEIPT)
    signer = signer or SignerClient(policy, policy_digest=policy_digest)
    result = signer.resume(request)
    evidence_binding = request["binding"]
    evidence_claims = request["claims"]
    receipt = result["receipt"]
    review = {
        "schema_version": "pocketlab-lite.qli-independent-producer-review/v1",
        "case_id": case, "qualification_run_id": run_id,
        "draft_digest": p.digest(body),
        "artifact_digest": receipt["artifact_digest"],
        "source_commit": body["source_head"], "source_tree": body["source_tree"],
        "fresh_generation": True, "enhanced": True,
        "preservation_readback": "independent_payload_readback",
        "resource_observation": "present",
        "resource_reservation": {
            "case_id": case,
            "scope_identity": body["evidence_payload"]["resources"]["scope_identity"],
            "observation_digest": p.digest(body["evidence_payload"]["resources"]),
            "observation": body["evidence_payload"]["resources"],
        },
        "signer_response": result,
        "review_binding": evidence_binding,
        "sanitized": True,
    }
    return review


def write_review(output: Path, value: dict) -> None:
    with absolute_dir(output) as fd:
        require_private(fd)
        atomic_record(fd, value["case_id"] + ".independent-review.json", value,
                      limit=MAX_RECEIPT)


def read_review(policy: dict, policy_digest: str, output: Path, case: str,
                binding: dict, run_id: str) -> dict:
    # Reopen the producer namespace again during recovery.  The stored review
    # is not allowed to stand in for current resource and preservation
    # evidence when a stage was interrupted before its durable checkpoint.
    body = _draft(output, case, workspace_root=Path(policy["checkout"]))
    with absolute_dir(output) as fd:
        require_private(fd)
        value = record(fd, case + ".independent-review.json", limit=MAX_RECEIPT)
    if (value.get("schema_version") != "pocketlab-lite.qli-independent-producer-review/v1"
            or value.get("case_id") != case or value.get("qualification_run_id") != run_id
            or value.get("source_commit") != binding.get("candidate_commit")
            or value.get("source_tree") != binding.get("candidate_tree")
            or value.get("fresh_generation") is not True or value.get("enhanced") is not True
            or value.get("draft_digest") != p.digest(body)
            or value.get("artifact_digest") != p.digest(body.get("fixture_observation"))):
        _fail("QLI_PRODUCER_REVIEW_BINDING_INVALID")
    response = value.get("signer_response")
    request = response.get("request") if isinstance(response, dict) else None
    raw_response = response.get("response") if isinstance(response, dict) else None
    review_binding = value.get("review_binding")
    if not isinstance(request, dict) or not isinstance(raw_response, dict) or not isinstance(review_binding, dict):
        _fail("QLI_PRODUCER_REVIEW_SIGNATURE_BINDING_INVALID")
    if (request.get("binding") != review_binding
            or request.get("claims", {}).get("run_id") != run_id
            or request.get("claims", {}).get("receipt_digest") != p.digest(body)
            or request.get("claims", {}).get("artifact_digest") != p.digest(body.get("fixture_observation"))):
        _fail("QLI_PRODUCER_REVIEW_BINDING_INVALID")
    verify_response(raw_response, request=request, policy=policy, policy_digest=policy_digest)
    if raw_response.get("receipt", {}).get("binding_digest") != p.digest(review_binding):
        _fail("QLI_PRODUCER_REVIEW_SIGNATURE_BINDING_INVALID")
    return {**value, "resource_reservation": {
        "case_id": case,
        "scope_identity": body["evidence_payload"]["resources"]["scope_identity"],
        "observation_digest": p.digest(body["evidence_payload"]["resources"]),
        "observation": body["evidence_payload"]["resources"],
    }}
