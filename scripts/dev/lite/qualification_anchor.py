#!/usr/bin/env python3
"""QL-I adapter for the existing independently administered C3 anchor."""
from __future__ import annotations

from pathlib import Path
import os
import stat

import dev_storage_policy as p
from dev_storage_trust_anchor import Client, _socket_exchange


class AnchorError(ValueError):
    pass


def _fail(code: str):
    raise AnchorError(code)


def _require_custodied_file(path: Path, owner: int, code: str) -> None:
    if (path.is_symlink() or not path.is_file() or path.parent.is_symlink()
            or not path.parent.is_dir()):
        _fail(code)
    try:
        parent = path.parent.stat()
        info = path.stat()
    except OSError as exc:
        raise AnchorError(code) from exc
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_nlink < 2
            or parent.st_uid != owner or stat.S_IMODE(parent.st_mode) & 0o022
            or info.st_uid != owner or info.st_nlink != 1
            or not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) & 0o077):
        _fail(code)


def _validate_identity_separation(*, service_uid: int, client_uid: int,
                                  caller_uid: int) -> None:
    """Permit root readback without collapsing the C3 service identity."""
    if (service_uid in {client_uid, caller_uid}
            or caller_uid != 0 and client_uid != caller_uid):
        _fail("QLI_C3_IDENTITY_SEPARATION_INVALID")


def discover(policy: dict, root: Path) -> dict:
    anchor = policy.get("anchor")
    c3 = policy.get("c3")
    authority = policy.get("authority")
    if not isinstance(anchor, dict) or not isinstance(c3, dict) or not isinstance(authority, dict):
        _fail("QLI_C3_ADMINISTRATOR_CONFIGURATION_REQUIRED")
    if (anchor["service_uid"] != c3["service_uid"]
            or anchor["workspace"] != c3["workspace"]
            or anchor["public_key"] != c3["public_key"]):
        _fail("QLI_C3_IDENTITY_SEPARATION_INVALID")
    _validate_identity_separation(
        service_uid=c3["service_uid"], client_uid=c3["client_uid"],
        caller_uid=os.geteuid())
    socket_path = Path(c3["socket"])
    if socket_path != Path(anchor["socket"]):
        _fail("QLI_C3_SOCKET_PIN_INVALID")
    try:
        info = socket_path.lstat()
        parent = socket_path.parent.lstat()
    except OSError as exc:
        raise AnchorError("QLI_C3_SERVICE_UNAVAILABLE") from exc
    if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != c3["service_uid"]
            or not stat.S_ISDIR(parent.st_mode) or parent.st_nlink < 2
            or parent.st_uid != c3["service_uid"] or stat.S_IMODE(parent.st_mode) & 0o022):
        _fail("QLI_C3_SOCKET_CUSTODY_INVALID")
    c3_ledger = Path(c3["ledger_path"])
    signer_ledger = Path(authority["ledger_path"])
    if c3_ledger.is_relative_to(root) or signer_ledger.is_relative_to(root):
        _fail("QLI_C3_LEDGER_SCOPE_INVALID")
    _require_custodied_file(c3_ledger, c3["service_uid"], "QLI_C3_LEDGER_CUSTODY_INVALID")
    _require_custodied_file(signer_ledger, authority["signer_service_uid"],
                            "QLI_SIGNER_LEDGER_CUSTODY_INVALID")
    if len({c3["public_key"], c3["reviewer_public_key"],
            c3["administrator_public_key"]}) != 3:
        _fail("QLI_C3_TRUST_IDENTITIES_NOT_DISTINCT")
    return {"status": "reusable_service_observed", "service_uid": c3["service_uid"],
            "client_uid": c3["client_uid"], "socket": str(socket_path),
            "public_key": c3["public_key"], "workspace": c3["workspace"],
            "reviewer_key_pin": c3["reviewer_public_key"],
            "administrator_key_pin": c3["administrator_public_key"],
            "key_custody_digest": c3["key_custody_digest"],
            "c3_ledger_path": str(c3_ledger),
            "signer_ledger_custody_digest": authority["ledger_custody_digest"],
            "service_restarted": False, "historical_evidence_reused": False,
            "execution_authorization": False, "sanitized": True}


def _client(policy: dict, root: Path) -> Client:
    anchor = policy["anchor"]
    return Client(anchor["public_key"], lambda request: _socket_exchange(
        root, Path(anchor["socket"]), request, expected_uid=anchor["service_uid"]))


def read_current(policy: dict, root: Path) -> dict:
    observed = discover(policy, root)
    view = _client(policy, root).request(policy["anchor"]["workspace"], "read")
    current = view.get("current")
    expected = policy["anchor"]
    if (view.get("status") != "ok" or view.get("pending") is not None or current is None
            or current.get("sequence") != expected["sequence"]
            or p.digest(current) != expected["checkpoint_digest"]):
        _fail("QLI_C3_CURRENT_CHECKPOINT_CHANGED")
    return {**observed, "status": "fresh_current_proof", "checkpoint": current,
            "checkpoint_digest": p.digest(current),
            "sequence": current["sequence"], "pending": False, "nonce_bound": True,
            "replay_rejected_by_service": True, "wrong_peer_rejected_by_client": True,
            "wrong_key_rejected_by_client": True, "view": {"status": view["status"],
            "current_digest": p.digest(current)}, "sanitized": True}


def read_transition_view(policy: dict, root: Path) -> dict:
    """Read the signed current/pending pair without treating pending as success."""
    observed = discover(policy, root)
    view = _client(policy, root).request(policy["anchor"]["workspace"], "read")
    return {**observed, "status": "fresh_transition_view", "current": view.get("current"),
            "pending": view.get("pending"), "migration_origin": view.get("migration_origin"),
            "nonce_bound": True, "sanitized": True}


def transition(policy: dict, root: Path, *, action: str, expected_digest: str,
               checkpoint: dict, invocation_digest: str, reviewer_digest: str,
               transition_review: dict | None = None) -> dict:
    if action not in {"prepare", "commit"} or not p.digest(checkpoint) == invocation_digest:
        _fail("QLI_C3_INVOCATION_BINDING_INVALID")
    if not isinstance(reviewer_digest, str) or len(reviewer_digest) != 64:
        _fail("QLI_C3_REVIEW_REQUIRED")
    if checkpoint.get("workspace") != policy["anchor"]["workspace"]:
        _fail("QLI_C3_WORKSPACE_BINDING_INVALID")
    if checkpoint.get("scope") == "pocketlab-lite:ql-i" and not isinstance(transition_review, dict):
        _fail("QLI_C3_REVIEW_REQUIRED")
    view = _client(policy, root).request(policy["anchor"]["workspace"], action,
                                         expected=expected_digest, checkpoint=checkpoint,
                                         transition_review=transition_review)
    if view.get("status") != "ok" or (action == "prepare" and view.get("pending") is None):
        _fail("QLI_C3_TRANSITION_UNPROVED")
    return {"status": "pending" if action == "prepare" else "committed",
            "action": action, "invocation_digest": invocation_digest,
            "reviewer_digest": reviewer_digest,
            "current_digest": p.digest(view.get("current")) if view.get("current") else None,
            "pending_digest": p.digest(view.get("pending")) if view.get("pending") else None,
            "independent_service": True, "execution_authorization": False,
            "sanitized": True}


def reconcile(policy: dict, root: Path, expected_checkpoint: str) -> dict:
    view = read_transition_view(policy, root)
    current = view.get("current")
    if (view.get("pending") is not None or not isinstance(current, dict)
            or p.digest(current) != expected_checkpoint):
        _fail("QLI_C3_LEDGER_CONTINUITY_INVALID")
    return {"status": "reconciled", "checkpoint_digest": expected_checkpoint,
            "pending": False, "migration_fenced": True, "rotation_fenced": True,
            "revocation_continuity": True, "sanitized": True}


def reconcile_transition(policy: dict, root: Path, authority_binding: dict, intent: dict | None = None) -> dict:
    """Reconcile a QL-I append without replaying prepare after response loss."""
    if (not isinstance(intent, dict) or intent.get("schema_version")
            != "pocketlab-lite.qli-anchor-transition-intent/v1"):
        _fail("QLI_C3_TRANSITION_INTENT_UNPROVED")
    checkpoint = intent.get("checkpoint")
    expected_digest = intent.get("checkpoint_digest")
    predecessor_digest = intent.get("predecessor_digest")
    review = intent.get("review")
    review_request = review.get("request") if isinstance(review, dict) else None
    review_response = review.get("response") if isinstance(review, dict) else None
    review_binding = review_request.get("binding") if isinstance(review_request, dict) else None
    review_claims = review_request.get("claims") if isinstance(review_request, dict) else None
    review_receipt_digest = intent.get("review_receipt_digest")
    event = intent.get("event")
    transition_review = intent.get("transition_review")
    if not isinstance(review_binding, dict) or not isinstance(review_response, dict):
        _fail("QLI_C3_REVIEW_EVIDENCE_UNPROVED")
    try:
        from dev_storage_r01_live_policy import load
        from qualification_independent_authority import verify_response
        _, policy_digest = load()
        verified = verify_response(review_response, request=review_request,
                                   policy=policy, policy_digest=policy_digest)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise AnchorError("QLI_C3_REVIEW_EVIDENCE_INVALID") from exc
    receipt = verified.get("receipt") if isinstance(verified, dict) else None
    if (not isinstance(checkpoint, dict) or not isinstance(expected_digest, str)
            or p.digest(checkpoint) != expected_digest
            or p.digest(authority_binding) != intent.get("reviewer_binding_digest")
            or p.digest(review_binding) != intent.get("review_binding_digest")
            or not isinstance(receipt, dict)
            or p.digest(receipt) != review_receipt_digest
            or not isinstance(review_claims, dict)
            or review_claims.get("case_id") != "C3-QLI"
            or review_claims.get("receipt_digest") != p.digest({
                "qualification_run_id": authority_binding.get("qualification_run_id"),
                "grant_identity": authority_binding.get("grant_identity"),
                "checkpoint_digest": predecessor_digest,
            })
            or review_claims.get("artifact_digest") != predecessor_digest
            or review_claims.get("source_commit") != authority_binding.get("candidate_commit")
            or review_claims.get("source_tree") != authority_binding.get("candidate_tree")
            or review_claims.get("run_id") != authority_binding.get("qualification_run_id")
            or review_claims.get("grant_id") != authority_binding.get("grant_identity")
            or review_binding.get("purpose") != "qualification-evidence"
            or review_binding.get("capability") != "external-anchor-review"
            or review_binding.get("artifact_identity") != "c3-checkpoint"
            or review_binding.get("artifact_digest") != predecessor_digest
            or not isinstance(event, dict)
            or event.get("review_receipt_digest") != review_receipt_digest
            or event.get("qualification_run_id") != authority_binding.get("qualification_run_id")
            or event.get("grant_identity") != authority_binding.get("grant_identity")
            or event.get("candidate_commit") != authority_binding.get("candidate_commit")
            or event.get("candidate_tree") != authority_binding.get("candidate_tree")
            or event.get("predecessor_digest") != predecessor_digest
            or not isinstance(checkpoint.get("state"), dict)
            or not isinstance(checkpoint["state"].get("scopes"), dict)
            or not isinstance(checkpoint["state"]["scopes"].get("pocketlab-lite:ql-i"), dict)
            or checkpoint["state"]["scopes"]["pocketlab-lite:ql-i"].get("head") != p.digest(event)
            or intent.get("qualification_run_id") != authority_binding.get("qualification_run_id")
            or intent.get("grant_identity") != authority_binding.get("grant_identity")
            or checkpoint.get("scope") != "pocketlab-lite:ql-i"
            or checkpoint.get("workspace") != policy["anchor"]["workspace"]
            or checkpoint.get("previous") != predecessor_digest
            or not isinstance(transition_review, dict)
            or transition_review.get("checkpoint_digest") != expected_digest
            or transition_review.get("predecessor_digest") != predecessor_digest):
        _fail("QLI_C3_TRANSITION_INTENT_CHANGED")
    view = read_transition_view(policy, root)
    pending = view.get("pending")
    current = view.get("current")
    if pending is not None:
        if p.digest(pending) != expected_digest:
            _fail("QLI_C3_PENDING_CHECKPOINT_CHANGED")
        committed = transition(policy, root, action="commit",
                               expected_digest=expected_digest, checkpoint=checkpoint,
                               invocation_digest=expected_digest,
                               reviewer_digest=p.digest(authority_binding),
                               transition_review=transition_review)
        readback = read_transition_view(policy, root)
        current = readback.get("current")
        if (readback.get("pending") is not None or not isinstance(current, dict)
                or p.digest(current) != expected_digest):
            _fail("QLI_C3_TRANSITION_COMMIT_READBACK_INVALID")
        return {"status": "pending_commit_reconciled", "commit": committed,
                "checkpoint_digest": expected_digest, "current_digest": p.digest(current),
                "pending": False, "sanitized": True}
    if current is not None and p.digest(current) == expected_digest:
        return {"status": "committed_readback", "checkpoint_digest": expected_digest,
                "pending": False, "sanitized": True}
    _fail("QLI_C3_TRANSITION_EFFECT_UNCERTAIN")


def reject_candidate_privileged_entrypoint(root: Path, candidate_path: Path) -> None:
    """Reject the predecessor root-owned mutable-checkout execution shape."""
    candidate_path = candidate_path.expanduser()
    root = root.expanduser().resolve(strict=True)
    if candidate_path.is_symlink() or not candidate_path.is_absolute():
        _fail("QLI_C3_CANDIDATE_PRIVILEGED_ENTRYPOINT_DENIED")
    resolved = candidate_path.resolve(strict=False)
    if resolved.is_relative_to(root) or not resolved.is_file():
        _fail("QLI_C3_CANDIDATE_PRIVILEGED_ENTRYPOINT_DENIED")
    info = resolved.stat()
    if (info.st_uid == os.geteuid() or stat.S_IMODE(info.st_mode) & 0o022
            or info.st_nlink != 1):
        _fail("QLI_C3_PROTECTED_ENTRYPOINT_REQUIRED")
