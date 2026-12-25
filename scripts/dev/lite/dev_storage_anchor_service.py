#!/usr/bin/env python3
"""Independent P4 trust anchor service. Run as a separately administered UID.

The state directory and signing key must never be in the developer workspace.
There is no reset, delete, truncate or rollback API. A pending transition blocks
new authority until exact local-state reconciliation.
"""
from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path
import re
import socket
import sqlite3
import stat
import struct
import sys

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, read_bounded, require_private
from dev_storage_trust_anchor import receive, send, SOCKET_TIMEOUT, verify_migration_history, migration_steps, MIGRATION_VERSION
from dev_storage_planning import now_utc

DB = "anchor.sqlite3"


class Ledger:
    def __init__(self, connection, workspace, transition_review_context=None):
        self.db = connection
        self.workspace = workspace
        self.transition_review_context = transition_review_context

    @classmethod
    def initialize(cls, connection, workspace):
        connection.executescript("""
            CREATE TABLE identity (workspace TEXT PRIMARY KEY);
            CREATE TABLE checkpoints (sequence INTEGER PRIMARY KEY, digest TEXT NOT NULL UNIQUE,
                                      body BLOB NOT NULL);
            CREATE TABLE pending (id INTEGER PRIMARY KEY CHECK(id = 1), body BLOB NOT NULL);
        """)
        connection.execute("INSERT INTO identity VALUES (?)", (workspace,))
        connection.commit()
        return cls(connection, workspace)

    def configure_transition_review(self, context):
        if not isinstance(context, dict):
            raise p.PolicyError("P4_ANCHOR_REVIEW_CONTEXT_INVALID")
        self.transition_review_context = dict(context)

    def _require_transition_review(self, candidate, review):
        """Verify QL-I's signed operation review at the C3 service boundary."""
        outer_keys = {
            "schema_version", "operation_id", "qualification_run_id", "grant_identity",
            "candidate_commit", "candidate_tree", "policy_digest", "policy_revision",
            "authority_epoch", "delegation_revision", "transition", "scope",
            "predecessor_digest", "checkpoint_digest", "review_binding_digest",
            "reviewer_binding_digest", "receipt_digest", "request", "response",
        }
        context = self.transition_review_context
        if (not isinstance(context, dict) or not isinstance(review, dict)
                or set(review) != outer_keys
                or review["schema_version"] != "pocketlab-lite.qli-c3-transition-review/v1"
                or review["scope"] != "pocketlab-lite:ql-i"
                or review["transition"] != candidate["transition"]
                or review["predecessor_digest"] != candidate["previous"]
                or review["checkpoint_digest"] != p.digest(candidate)
                or review["policy_digest"] != context.get("policy_digest")
                or review["policy_revision"] != context.get("policy_revision")
                or review["authority_epoch"] != context.get("authority_epoch")
                or review["delegation_revision"] != context.get("delegation_revision")
                or review["candidate_commit"] != context.get("candidate_commit")
                or review["candidate_tree"] != context.get("candidate_tree")
                or not re.fullmatch(r"[a-f0-9]{32}", review["operation_id"])
                or not re.fullmatch(r"[a-f0-9]{32}", review["qualification_run_id"])
                or not re.fullmatch(r"[a-f0-9]{32}", review["grant_identity"])
                or not re.fullmatch(r"[a-f0-9]{40}", review["candidate_commit"])
                or not re.fullmatch(r"[a-f0-9]{40}", review["candidate_tree"])
                or not re.fullmatch(r"[a-f0-9]{64}", review["policy_digest"])
                or not re.fullmatch(r"[a-f0-9]{64}", review["predecessor_digest"])
                or not re.fullmatch(r"[a-f0-9]{64}", review["checkpoint_digest"])
                or not re.fullmatch(r"[a-f0-9]{64}", review["review_binding_digest"])
                or not re.fullmatch(r"[a-f0-9]{64}", review["reviewer_binding_digest"])
                or not re.fullmatch(r"[a-f0-9]{64}", review["receipt_digest"])):
            raise p.PolicyError("P4_ANCHOR_REVIEW_BINDING_INVALID")

        request = review["request"]
        request_keys = {"schema_version", "nonce", "operation_id", "purpose", "binding", "claims"}
        binding_keys = {
            "repository", "branch", "candidate_commit", "candidate_tree", "baseline_commit",
            "workspace_identity", "runtime_identity", "qualification_run_id", "target_identity",
            "principal_identity", "session_identity", "grant_identity", "capability", "purpose",
            "artifact_identity", "artifact_digest", "policy_digest", "policy_revision",
            "authority_epoch", "delegation_revision", "resource_scope", "trusted_key_pins",
            "expires_at", "operation_id", "revocation_state",
        }
        claim_keys = {
            "case_id", "receipt_digest", "artifact_digest", "source_commit", "source_tree",
            "run_id", "grant_id", "target_identity", "reviewer_attestation", "audit_identity",
        }
        if (not isinstance(request, dict) or set(request) != request_keys
                or request["schema_version"] != "pocketlab-lite.ql-i-independent-authority/v1"
                or request["operation_id"] != review["operation_id"]
                or request["purpose"] != "evidence"
                or not re.fullmatch(r"[a-f0-9]{64}", request["nonce"])
                or not isinstance(request["binding"], dict)
                or set(request["binding"]) != binding_keys
                or not isinstance(request["claims"], dict)
                or set(request["claims"]) != claim_keys):
            raise p.PolicyError("P4_ANCHOR_REVIEW_REQUEST_INVALID")

        binding = request["binding"]
        for key in ("repository", "branch", "candidate_commit", "candidate_tree",
                    "workspace_identity", "runtime_identity", "target_identity",
                    "policy_digest", "policy_revision", "authority_epoch",
                    "delegation_revision", "resource_scope", "trusted_key_pins",
                    "baseline_commit"):
            if key in context and binding[key] != context[key]:
                raise p.PolicyError("P4_ANCHOR_REVIEW_SOURCE_BINDING_INVALID")
        if (binding["candidate_commit"] != review["candidate_commit"]
                or binding["candidate_tree"] != review["candidate_tree"]
                or binding["qualification_run_id"] != review["qualification_run_id"]
                or binding["grant_identity"] != review["grant_identity"]
                or binding["operation_id"] != review["operation_id"]
                or binding["policy_digest"] != review["policy_digest"]
                or binding["capability"] != "external-anchor-review"
                or binding["purpose"] != "qualification-evidence"
                or binding["artifact_identity"] != "c3-checkpoint"
                or binding["artifact_digest"] != review["predecessor_digest"]
                or binding["revocation_state"] != "active"
                or p.instant(binding["expires_at"]) <= p.instant(now_utc())):
            raise p.PolicyError("P4_ANCHOR_REVIEW_SOURCE_BINDING_INVALID")
        claims = request["claims"]
        expected_claim_receipt = p.digest({
            "qualification_run_id": review["qualification_run_id"],
            "grant_identity": review["grant_identity"],
            "checkpoint_digest": review["predecessor_digest"],
        })
        if (claims["case_id"] != "C3-QLI"
                or claims["receipt_digest"] != expected_claim_receipt
                or claims["artifact_digest"] != review["predecessor_digest"]
                or claims["source_commit"] != review["candidate_commit"]
                or claims["source_tree"] != review["candidate_tree"]
                or claims["run_id"] != review["qualification_run_id"]
                or claims["grant_id"] != review["grant_identity"]
                or claims["target_identity"] != binding["target_identity"]
                or not isinstance(claims["reviewer_attestation"], dict)):
            raise p.PolicyError("P4_ANCHOR_REVIEW_CLAIMS_INVALID")
        reviewer_binding = {"reviewer": "qli-independent-c3-review",
                            "binding_digest": p.digest(binding),
                            "operation_id": review["operation_id"]}
        if (review["review_binding_digest"] != p.digest(binding)
                or review["reviewer_binding_digest"] != p.digest(reviewer_binding)):
            raise p.PolicyError("P4_ANCHOR_REVIEW_BINDING_INVALID")

        response = review["response"]
        response_keys = {"status", "request_nonce", "operation_id", "purpose", "receipt",
                         "signature", "public_key", "key_role", "policy_digest", "audit_digest"}
        expected_key = context.get("reviewer_public_key")
        if (not isinstance(expected_key, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_key)
                or not isinstance(response, dict) or set(response) != response_keys
                or response["status"] != "signed"
                or response["request_nonce"] != request["nonce"]
                or response["operation_id"] != review["operation_id"]
                or response["purpose"] != "evidence"
                or response["policy_digest"] != review["policy_digest"]
                or response["key_role"] != "evidence_public_key"):
            raise p.PolicyError("P4_ANCHOR_REVIEW_RESPONSE_INVALID")
        try:
            from cryptography.exceptions import InvalidSignature
            public_key = base64.urlsafe_b64decode(
                response["public_key"] + "=" * (-len(response["public_key"]) % 4))
            signature = base64.urlsafe_b64decode(
                response["signature"] + "=" * (-len(response["signature"]) % 4))
            if public_key != bytes.fromhex(expected_key):
                raise ValueError("wrong public key")
            if response["audit_digest"] != p.digest({
                    "operation_id": request["operation_id"], "purpose": request["purpose"],
                    "binding": binding}):
                raise ValueError("audit binding")
            receipt = response["receipt"]
            receipt_keys = {
                "schema", "authority", "purpose", "single_use", "issued_at", "expires_at",
                "qualification_authority", "qualification_run_id", "operation_id", "binding_digest",
                "policy_digest", "policy_revision", "authority_epoch", "delegation_revision",
                "key_role", *claim_keys,
            }
            if not isinstance(receipt, dict) or set(receipt) != receipt_keys:
                raise ValueError("receipt fields")
            if (receipt["schema"] != "pocketlab.backend-promotion-authorization/v1"
                    or receipt["authority"] != "qualification-evidence"
                    or receipt["purpose"] != "qualification-evidence"
                    or receipt["single_use"] is not True
                    or receipt["qualification_authority"] != "ql-i-independent-signer"
                    or receipt["qualification_run_id"] != review["qualification_run_id"]
                    or receipt["operation_id"] != review["operation_id"]
                    or receipt["binding_digest"] != p.digest(binding)
                    or receipt["policy_digest"] != review["policy_digest"]
                    or receipt["policy_revision"] != review["policy_revision"]
                    or receipt["authority_epoch"] != review["authority_epoch"]
                    or receipt["delegation_revision"] != review["delegation_revision"]
                    or receipt["key_role"] != "evidence_public_key"
                    or receipt["expires_at"] != binding["expires_at"]
                    or any(receipt[key] != value for key, value in claims.items())
                    or p.instant(receipt["issued_at"]) > p.instant(now_utc())
                    or p.instant(receipt["expires_at"]) <= p.instant(now_utc())):
                raise ValueError("receipt binding")
            Ed25519PublicKey = __import__(
                "cryptography.hazmat.primitives.asymmetric.ed25519",
                fromlist=["Ed25519PublicKey"],).Ed25519PublicKey
            Ed25519PublicKey.from_public_bytes(public_key).verify(
                signature, p.canonical(receipt))
        except (InvalidSignature, ValueError, TypeError, KeyError, OverflowError) as exc:
            raise p.PolicyError("P4_ANCHOR_REVIEW_SIGNATURE_INVALID") from exc
        if review["receipt_digest"] != p.digest(response["receipt"]):
            raise p.PolicyError("P4_ANCHOR_REVIEW_RECEIPT_CHANGED")

    def establish_reviewed_checkpoint(self, review, key, intent):
        """Offline administrator path only; deliberately not exposed by dispatch."""
        from cryptography.exceptions import InvalidSignature
        from datetime import timedelta
        p.validate_schema("p4-anchor-migration-review", review)
        body = review["body"]
        if (intent != "migrate-reviewed-anchor:" + p.digest(review)
                or body["workspace"] != self.workspace or body["state"]["workspace"] != self.workspace
                or body["state_digest"] != p.digest(body["state"])
                or len(body["source_head"]) != len(body["source_tree"])):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
        now = p.instant(now_utc())
        reviewed = p.instant(body["reviewed_at"])
        try:
            key.public_key().verify(bytes.fromhex(review["signature"]), p.canonical(body))
        except (InvalidSignature, ValueError) as exc:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID") from exc
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current, pending, _ = self.state()
            if current is not None or pending is not None:
                if (pending is None and current is not None
                        and current.get("migration_review_digest") == p.digest(review)
                        and current["state"] == body["state"]):
                    self.db.commit()
                    return p.digest(current)
                raise p.PolicyError("P4_ANCHOR_MIGRATION_NONEMPTY")
            if not reviewed <= now or now - reviewed > timedelta(days=1):
                raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_STALE")
            if body["schema_version"] != "pocketlab-lite.p4-anchor-migration-review/v2":
                raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_REQUIRED")
            verify_migration_history(body["history"], body["state"])
            if body["history_digest"] != p.digest(body["history"]):
                raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
            steps = migration_steps(review, p.utc(now.isoformat()))
            self.db.execute("CREATE TABLE migration_review (id INTEGER PRIMARY KEY CHECK(id = 1), body BLOB NOT NULL)")
            self.db.execute("INSERT INTO migration_review VALUES (1, ?)", (p.canonical(review),))
            # A crash before commit exposes no imported prefix; a crash after
            # commit exposes the complete exact reviewed prefix. No partial
            # historical grant can be observed through the service.
            for candidate in steps:
                self.db.execute("INSERT INTO checkpoints VALUES (?, ?, ?)",
                                (candidate["sequence"], p.digest(candidate), p.canonical(candidate)))
            current, pending, _ = self.state()
            if current != steps[-1] or pending is not None:
                raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_INVALID")
            self.db.commit()
            return p.digest(current)
        except BaseException:
            self.db.rollback()
            raise

    def authorize_rotation(self, review, key, intent):
        """Separately administered offline consent for one exact dual-signed event.

        The external key signs the review; the ordinary client cannot write the
        approval table. A prior checkpoint, unrelated successor, expired review
        or stale event never authorizes a different transition.
        """
        import hashlib
        from datetime import timedelta
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        p.validate_schema("p4-anchor-rotation-review", review)
        body = review["body"]
        event = body["event"]
        item = event["body"]
        p.validate_schema("p4-qualifier-rotation", event)
        now = p.instant(now_utc())
        reviewed = p.instant(body["reviewed_at"])
        issued = p.instant(item["at"])
        if (intent != "authorize-reviewed-rotation:" + p.digest(review)
                or body["workspace"] != self.workspace or item["workspace"] != self.workspace
                or not issued <= reviewed <= now or now - issued > timedelta(minutes=5)
                or hashlib.sha256(bytes.fromhex(body["old_public_key"])).hexdigest() != item["old_key_id"]
                or hashlib.sha256(bytes.fromhex(item["new_key"])).hexdigest() != item["new_key_id"]
                or item["old_key_id"] == item["new_key_id"]):
            raise p.PolicyError("P4_ANCHOR_ROTATION_REVIEW_INVALID")
        try:
            key.public_key().verify(bytes.fromhex(review["signature"]), p.canonical(body))
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(body["old_public_key"])).verify(
                bytes.fromhex(event["old_signature"]), p.canonical(item))
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(item["new_key"])).verify(
                bytes.fromhex(event["new_signature"]), p.canonical(item))
        except (InvalidSignature, ValueError) as exc:
            raise p.PolicyError("P4_ANCHOR_ROTATION_REVIEW_INVALID") from exc
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current, pending, _ = self.state()
            if (current is None or pending is not None or body["previous_checkpoint"] != p.digest(current)
                    or current["state"]["trust"]["head"] != item["previous"]
                    or current["state"]["trust"]["generation"] != item["sequence"]):
                raise p.PolicyError("P4_ANCHOR_ROTATION_REVIEW_INVALID")
            self.db.execute("CREATE TABLE IF NOT EXISTS rotation_reviews (event TEXT PRIMARY KEY, body BLOB NOT NULL)")
            event_id = p.digest(event)
            row = self.db.execute("SELECT body FROM rotation_reviews WHERE event=?", (event_id,)).fetchone()
            if row is None:
                self.db.execute("INSERT INTO rotation_reviews VALUES (?, ?)", (event_id, p.canonical(review)))
            elif p.decode(row[0]) != review:
                raise p.PolicyError("P4_ANCHOR_ROTATION_REVIEW_INVALID")
            self.db.commit()
            return p.digest(review)
        except BaseException:
            self.db.rollback()
            raise

    def _rotation_approval(self, current, candidate):
        from datetime import timedelta
        if candidate["transition"] != "rotate":
            return
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rotation_reviews'").fetchone():
            raise p.PolicyError("P4_ANCHOR_ROTATION_REVIEW_REQUIRED")
        event_id = candidate["state"]["trust"]["head"]
        row = self.db.execute("SELECT body FROM rotation_reviews WHERE event=?", (event_id,)).fetchone()
        if row is None:
            raise p.PolicyError("P4_ANCHOR_ROTATION_REVIEW_REQUIRED")
        review = p.decode(row[0])
        p.validate_schema("p4-anchor-rotation-review", review)
        body = review["body"]
        event = body["event"]
        item = event["body"]
        if (p.digest(event) != event_id or body["workspace"] != self.workspace
                or body["previous_checkpoint"] != p.digest(current)
                or item["previous"] != candidate["previous_record"]
                or item["sequence"] + 1 != candidate["trust_generation"]
                or not p.instant(item["at"]) <= p.instant(body["reviewed_at"]) <= p.instant(candidate["at"])
                or p.instant(candidate["at"]) - p.instant(item["at"]) > timedelta(minutes=5)):
            raise p.PolicyError("P4_ANCHOR_ROTATION_REVIEW_INVALID")

    def _migration_review(self):
        # The independently protected ledger binds the entire signed review;
        # an ordinary client cannot create this record or choose a checkpoint.
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='migration_review'").fetchone():
            raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_REQUIRED")
        row = self.db.execute("SELECT body FROM migration_review WHERE id=1").fetchone()
        if row is None:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_REQUIRED")
        review = p.decode(row[0])
        p.validate_schema("p4-anchor-migration-review", review)
        return review

    def _reviewed_migration(self, candidate):
        review = self._migration_review()
        if candidate["schema_version"] == MIGRATION_VERSION:
            if migration_steps(review, candidate["at"])[0] != candidate:
                raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
            return
        body = review["body"]
        if (p.digest(review) != candidate["migration_review_digest"]
                or body["state"] != candidate["state"] or body["state_digest"] != candidate["state_digest"]
                or body["workspace"] != self.workspace
                or p.instant(body["reviewed_at"]) > p.instant(candidate["at"])):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
        if body["schema_version"] == "pocketlab-lite.p4-anchor-migration-review/v2":
            verify_migration_history(body["history"], body["state"])
            if body["history_digest"] != p.digest(body["history"]):
                raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")

    def state(self):
        if self.db.execute("SELECT workspace FROM identity").fetchall() != [(self.workspace,)]:
            raise p.PolicyError("P4_ANCHOR_IDENTITY_CHANGED")
        records = self.db.execute("SELECT sequence,digest,body FROM checkpoints ORDER BY sequence LIMIT 4097").fetchall()
        if len(records) > 4096:
            raise p.PolicyError("P4_ANCHOR_HISTORY_LIMIT")
        previous = None
        generations = {}
        migration = []
        if records:
            first = p.decode(records[0][2])
            if first.get("schema_version") == MIGRATION_VERSION:
                migration = migration_steps(self._migration_review(), first["at"])
                if len(records) < len(migration):
                    raise p.PolicyError("P4_ANCHOR_MIGRATION_PREFIX_INCOMPLETE")
        for index, (sequence, digest, raw) in enumerate(records, 1):
            body = p.decode(raw)
            p.validate_schema("p4-trust-anchor-checkpoint", body)
            if (sequence != index or body["sequence"] != sequence
                    or body["workspace"] != self.workspace or p.digest(body) != digest
                    or body["previous"] != (p.digest(previous) if previous else None)):
                raise p.PolicyError("P4_ANCHOR_HISTORY_CONFLICT")
            if (index <= len(migration) and body != migration[index - 1]
                    or index > len(migration) and body["schema_version"] == MIGRATION_VERSION):
                raise p.PolicyError("P4_ANCHOR_MIGRATION_PREFIX_CHANGED")
            self.check_transition(previous, body, generations)
            if body["scope"] != "trust":
                generations[body["scope"]] = body
            previous = body
        pending = self.db.execute("SELECT body FROM pending WHERE id=1").fetchone()
        candidate = p.decode(pending[0]) if pending else None
        if candidate is not None:
            if candidate.get("schema_version") == MIGRATION_VERSION:
                raise p.PolicyError("P4_ANCHOR_MIGRATION_OFFLINE_ONLY")
            self.check_transition(previous, candidate, generations)
        return previous, candidate, generations

    def check_transition(self, current, candidate, generations):
        p.validate_schema("p4-trust-anchor-checkpoint", candidate)
        if (candidate["workspace"] != self.workspace
                or candidate["sequence"] != (current["sequence"] + 1 if current else 1)
                or candidate["previous"] != (p.digest(current) if current else None)
                or (current and (p.instant(candidate["at"]) < p.instant(current["at"])
                                 or candidate["state_digest"] == current["state_digest"]))):
            raise p.PolicyError("P4_ANCHOR_PREDECESSOR_CONFLICT")
        transition, scope = candidate["transition"], candidate["scope"]
        state = candidate["state"]
        if (state["workspace"] != self.workspace or p.digest(state) != candidate["state_digest"]
                or state["trust"]["generation"] != candidate["trust_generation"]
                or candidate["revoked"] != (transition == "revoked")):
            raise p.PolicyError("P4_ANCHOR_STATE_CONFLICT")
        if current is None and transition == "migrated":
            self._reviewed_migration(candidate)
        elif current is None:
            if (transition != "bootstrap" or scope != "trust" or candidate["trust_generation"] != 1
                    or candidate["activation_generation"] != 0 or state["scopes"]
                    or candidate["previous_record"] is not None):
                raise p.PolicyError("P4_ANCHOR_BOOTSTRAP_REQUIRED")
        elif scope == "trust":
            old = current["state"]["trust"]
            if (transition != "rotate" or candidate["trust_generation"] != old["generation"] + 1
                    or candidate["activation_generation"] != 0
                    or state["scopes"] != current["state"]["scopes"]
                    or candidate["previous_record"] != old["head"] or state["trust"]["head"] == old["head"]):
                raise p.PolicyError("P4_ANCHOR_TRUST_GENERATION_CONFLICT")
        else:
            old_state = current["state"]
            old = old_state["scopes"].get(scope)
            new = state["scopes"].get(scope)
            if (transition not in {"activated", "renewed", "revoked"} or new is None
                    or state["trust"] != old_state["trust"]
                    or {key: value for key, value in state["scopes"].items() if key != scope}
                       != {key: value for key, value in old_state["scopes"].items() if key != scope}
                    or new["generation"] != (old["generation"] + 1 if old else 1)
                    or candidate["activation_generation"] != new["generation"]
                    or new["revoked"] != candidate["revoked"]
                    or candidate["previous_record"] != (old["head"] if old else None)
                    or (old and new["head"] == old["head"])
                    or (old is None) != (transition == "activated")
                    or (transition == "revoked" and old["revoked"])):
                raise p.PolicyError("P4_ANCHOR_ACTIVATION_GENERATION_CONFLICT")

    def dispatch(self, request):
        base_keys = {"workspace", "nonce", "action", "expected", "checkpoint"}
        if (not isinstance(request, dict)
                or set(request) not in (base_keys, base_keys | {"transition_review"})
                or request["workspace"] != self.workspace
                or not isinstance(request["nonce"], str)
                or not re.fullmatch(r"[a-f0-9]{64}", request["nonce"])):
            raise p.PolicyError("P4_ANCHOR_REQUEST_INVALID")
        action, expected, checkpoint = request["action"], request["expected"], request["checkpoint"]
        transition_review = request.get("transition_review")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current, pending, generations = self.state()
            # state() has authenticated the ordered prefix against the retained review.
            # Keep the terminal migration identity visible after ordinary checkpoints.
            origin = None
            if current is not None:
                first = p.decode(self.db.execute("SELECT body FROM checkpoints WHERE sequence=1").fetchone()[0])
                if first["schema_version"] == MIGRATION_VERSION:
                    origin = p.digest(migration_steps(self._migration_review(), first["at"])[-1])
            if action == "read":
                if expected is not None or checkpoint is not None or transition_review is not None:
                    raise p.PolicyError("P4_ANCHOR_REQUEST_INVALID")
            elif action == "prepare":
                if (not isinstance(checkpoint, dict) or checkpoint.get("transition") == "migrated"
                        or checkpoint.get("schema_version") == MIGRATION_VERSION):
                    raise p.PolicyError("P4_ANCHOR_MIGRATION_OFFLINE_ONLY")
                if pending is not None or expected != (p.digest(current) if current else None):
                    raise p.PolicyError("P4_ANCHOR_PREDECESSOR_CONFLICT")
                self.check_transition(current, checkpoint, generations)
                if checkpoint.get("scope") == "pocketlab-lite:ql-i":
                    if transition_review is None:
                        raise p.PolicyError("P4_ANCHOR_REVIEW_REQUIRED")
                    self._require_transition_review(checkpoint, transition_review)
                elif transition_review is not None:
                    raise p.PolicyError("P4_ANCHOR_REVIEW_SCOPE_INVALID")
                self._rotation_approval(current, checkpoint)
                self.db.execute("INSERT INTO pending VALUES (1, ?)", (p.canonical(checkpoint),))
                pending = checkpoint
            elif action == "commit":
                if pending is None:
                    if current is None or checkpoint != current or expected != p.digest(current):
                        raise p.PolicyError("P4_ANCHOR_PREPARE_CONFLICT")
                    if checkpoint.get("scope") == "pocketlab-lite:ql-i":
                        if transition_review is None:
                            raise p.PolicyError("P4_ANCHOR_REVIEW_REQUIRED")
                        self._require_transition_review(checkpoint, transition_review)
                    elif transition_review is not None:
                        raise p.PolicyError("P4_ANCHOR_REVIEW_SCOPE_INVALID")
                    # The exact current commit may be retried after response loss.
                else:
                    if checkpoint != pending or expected != p.digest(pending):
                        raise p.PolicyError("P4_ANCHOR_PREPARE_CONFLICT")
                    if pending.get("scope") == "pocketlab-lite:ql-i":
                        if transition_review is None:
                            raise p.PolicyError("P4_ANCHOR_REVIEW_REQUIRED")
                        self._require_transition_review(pending, transition_review)
                    elif transition_review is not None:
                        raise p.PolicyError("P4_ANCHOR_REVIEW_SCOPE_INVALID")
                    self._rotation_approval(current, pending)
                    self.db.execute("INSERT INTO checkpoints VALUES (?, ?, ?)",
                                    (pending["sequence"], p.digest(pending), p.canonical(pending)))
                    self.db.execute("DELETE FROM pending WHERE id=1")
                    current, pending = pending, None
            else:
                raise p.PolicyError("P4_ANCHOR_REQUEST_INVALID")
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        return {"workspace": self.workspace, "nonce": request["nonce"],
                "current": current, "pending": pending, "migration_origin": origin,
                "status": "ok", "reason": None}


def _blocked_response(ledger, key, request, reason="P4_ANCHOR_REQUEST_BLOCKED"):
    body = {"workspace": ledger.workspace, "nonce": request.get("nonce"),
            "current": None, "pending": None, "migration_origin": None,
            "status": "blocked", "reason": reason}
    return {"body": body, "signature": key.sign(p.canonical(body)).hex()}


def signed_response(ledger, key, request):
    try:
        body = ledger.dispatch(request)
    except (p.PolicyError, sqlite3.Error, TypeError, KeyError):
        return _blocked_response(ledger, key, request)
    return {"body": body, "signature": key.sign(p.canonical(body)).hex()}


def open_database(state_dir, workspace, *, initialize=False):
    with absolute_dir(state_dir) as fd:
        require_private(fd)
        if initialize:
            descriptor = os.open(DB, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
            os.close(descriptor)
            os.fsync(fd)
        info = os.stat(DB, dir_fd=fd, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1 or info.st_mode & 0o077:
            raise p.PolicyError("P4_ANCHOR_STATE_UNSAFE")
        # The independent service owns the private directory, outside the
        # developer UID's mutable trust domain.
        connection = sqlite3.connect(str(state_dir / DB), timeout=3)
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("PRAGMA journal_mode=DELETE")
        if initialize:
            Ledger.initialize(connection, workspace)
        ledger = Ledger(connection, workspace)
        ledger.state()
        return ledger


def initialize_database_as_administrator(state_dir, workspace, service_uid):
    """Create the empty C3 ledger once, then transfer custody to its service.

    This narrow enrollment helper is not a general database initializer: it
    accepts only the fixed administrator transaction, creates the exact
    existing Ledger schema, and never imports a client-supplied checkpoint.
    """
    if os.geteuid() != 0 or type(service_uid) is not int or service_uid <= 0:
        raise p.PolicyError("P4_ANCHOR_ADMINISTRATOR_INITIALIZATION_REQUIRED")
    state_dir = Path(state_dir)
    if state_dir.is_symlink() or not state_dir.is_dir():
        raise p.PolicyError("P4_ANCHOR_STATE_DIRECTORY_INVALID")
    info = state_dir.stat()
    if info.st_uid != 0 or info.st_mode & 0o022:
        raise p.PolicyError("P4_ANCHOR_STATE_DIRECTORY_CUSTODY_INVALID")
    path = state_dir / DB
    if path.exists() or path.is_symlink():
        raise p.PolicyError("P4_ANCHOR_STATE_ALREADY_EXISTS")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    os.close(descriptor)
    connection = None
    try:
        connection = sqlite3.connect(str(path), timeout=3)
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("PRAGMA journal_mode=DELETE")
        Ledger.initialize(connection, workspace)
        connection.close()
        os.chown(path, service_uid, -1)
        os.chmod(path, 0o600)
    except BaseException:
        if connection is not None:
            connection.close()
        raise
    return path


def serve(ledger, key, path, client_uid, *, allow_administrator_read=False):
    if (client_uid == os.geteuid() or not path.is_absolute() or ".." in path.parts
            or type(allow_administrator_read) is not bool):
        raise p.PolicyError("P4_ANCHOR_ENDPOINT_NOT_INDEPENDENT")
    with absolute_dir(path.parent) as fd:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o022:
            raise p.PolicyError("P4_ANCHOR_ENDPOINT_NOT_INDEPENDENT")
        # Never unlink an existing or uncertain endpoint.
        if os.path.lexists(path):
            raise p.PolicyError("P4_ANCHOR_ENDPOINT_EXISTS")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(str(path))
            os.chmod(path, 0o660)
            listener.listen(4)
            while True:
                connection, _ = listener.accept()
                with connection:
                    connection.settimeout(SOCKET_TIMEOUT)
                    try:
                        _, uid, _ = struct.unpack("3i", connection.getsockopt(
                            socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                        administrative_read = (
                            allow_administrator_read and uid == 0
                        )
                        if uid != client_uid and not administrative_read:
                            continue
                        request = receive(connection)
                        if not isinstance(request, dict):
                            continue
                        if administrative_read and request.get("action") != "read":
                            send(connection, _blocked_response(
                                ledger, key, request,
                                "P4_ANCHOR_ADMINISTRATIVE_READ_ONLY"))
                        else:
                            send(connection, signed_response(ledger, key, request))
                    except (OSError, ValueError, TypeError, KeyError):
                        continue


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("initialize", "serve", "migrate", "authorize-rotation"))
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--socket", type=Path)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--client-uid", type=int)
    parser.add_argument("--migration-review", type=Path)
    parser.add_argument("--rotation-review", type=Path)
    parser.add_argument("--intent", required=True)
    args = parser.parse_args()
    try:
        if (not re.fullmatch(r"[a-f0-9]{64}", args.workspace)
                or (args.command not in {"migrate", "authorize-rotation"} and args.intent != args.command + "-anchor:" + args.workspace)
                or not args.state_dir.is_absolute() or args.state_dir.is_relative_to(p.ROOT)):
            raise p.PolicyError("P4_ANCHOR_EXPLICIT_INDEPENDENT_SETUP_REQUIRED")
        ledger = open_database(args.state_dir, args.workspace, initialize=args.command == "initialize")
        if args.command == "initialize":
            ledger.db.close()
            return 0
        if (args.key_file is None or not args.key_file.is_absolute() or args.key_file.is_relative_to(p.ROOT)
                or (args.command == "serve" and (args.socket is None or args.client_uid is None
                                                or args.socket.is_relative_to(p.ROOT)))):
            raise p.PolicyError("P4_ANCHOR_EXPLICIT_INDEPENDENT_SETUP_REQUIRED")
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        with absolute_dir(args.key_file.parent) as parent:
            require_private(parent)
            raw = read_bounded(parent, args.key_file.name, 32)
        if len(raw) != 32:
            raise p.PolicyError("P4_ANCHOR_KEY_INVALID")
        key = Ed25519PrivateKey.from_private_bytes(raw)
        if args.command == "authorize-rotation":
            if (args.socket is not None or args.client_uid is not None or args.migration_review is not None
                    or args.rotation_review is None or not args.rotation_review.is_absolute()
                    or args.rotation_review.is_relative_to(p.ROOT)):
                raise p.PolicyError("P4_ANCHOR_EXPLICIT_INDEPENDENT_SETUP_REQUIRED")
            with absolute_dir(args.rotation_review.parent) as parent:
                require_private(parent)
                review = p.decode(read_bounded(parent, args.rotation_review.name, 64 * 1024))
            approval = ledger.authorize_rotation(review, key, args.intent)
            print(p.canonical({"review_digest": approval, "execution_authorization": False}).decode())
            ledger.db.close()
            return 0
        if args.rotation_review is not None:
            raise p.PolicyError("P4_ANCHOR_ROTATION_OFFLINE_ONLY")
        if args.command == "migrate":
            if (args.socket is not None or args.client_uid is not None or args.migration_review is None
                    or not args.migration_review.is_absolute() or args.migration_review.is_relative_to(p.ROOT)):
                raise p.PolicyError("P4_ANCHOR_EXPLICIT_INDEPENDENT_SETUP_REQUIRED")
            with absolute_dir(args.migration_review.parent) as parent:
                require_private(parent)
                review = p.decode(read_bounded(parent, args.migration_review.name, 64 * 1024))
            checkpoint = ledger.establish_reviewed_checkpoint(review, key, args.intent)
            print(p.canonical({"checkpoint_digest": checkpoint, "execution_authorization": False}).decode())
            ledger.db.close()
            return 0
        if args.migration_review is not None:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_OFFLINE_ONLY")
        serve(ledger, key, args.socket, args.client_uid)
        return 0
    except (OSError, ValueError, TypeError, sqlite3.Error, ImportError, KeyboardInterrupt):
        print("P4 independent anchor stopped or blocked.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
