"""Canonical P3 plan identity. Planning never grants execution authorization."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

import dev_storage_policy as policy
from dev_storage_inventory import explain

PLAN_VERSION = "pocketlab-lite.dev-storage-plan/v1"
ACTIONS = {"retain", "review", "archive", "quarantine", "retire", "restore", "reconcile", "recover"}
MUTATIONS = {"archive", "quarantine", "retire", "restore", "recover"}
TTL_SECONDS = 1800
HEX = re.compile(r"[a-f0-9]{64}")


def now_utc():
    return policy.utc(datetime.now(timezone.utc).isoformat())


def check_id(value):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise policy.PolicyError("P3_ID_INVALID")
    return value


def restore_target(producer, run, *, version, profile=None):
    """New P4 restore names are producer/run scoped; historical names remain."""
    if version == PLAN_VERSION.replace("/v1", "/v3"):
        key = [producer, run]
        if profile not in {None, "p4-small-completion-summary/v1"}:
            key.append(profile)
        return "p4-" + policy.digest(key) + ".payload"
    return run + ".payload"


def authority_binding(producer, run, activation_id, *, profile=None):
    return {"activation_id": check_id(activation_id),
            "restore_target": restore_target(producer, run, version=PLAN_VERSION.replace("/v1", "/v3"), profile=profile)}


def plan_restore_target(plan):
    return restore_target(plan["producer_id"], plan["producer_run_id"], version=plan["schema_version"],
                          profile=(plan.get("details", {}).get("profile") or {}).get("profile_id"))


def make_plan(*, artifact, source, metadata, observation_id, policy_digest, registry_digest,
              decision_digest, action, destination, created_at, reasons, estimate, details=None):
    if action not in ACTIONS:
        raise policy.PolicyError("P3_ACTION_UNSUPPORTED")
    created = policy.instant(created_at)
    body = {"schema_version": PLAN_VERSION, "repository": "dexter-lab-ctrl/pocket-lab-lite",
            "artifact_id": check_id(artifact["artifact_id"]), "producer_id": artifact["producer_id"],
            "producer_run_id": artifact["producer_run_id"], "logical_path": artifact["logical_path"],
            "source": source, "selected_metadata": metadata, "observation_id": observation_id,
            "policy_digest": policy_digest, "registry_digest": registry_digest,
            "decision_digest": decision_digest, "action": action, "destination": destination,
            "created_at": policy.utc(created_at),
            "expires_at": policy.utc((created + timedelta(seconds=TTL_SECONDS)).isoformat()),
            "reasons": sorted(set(reasons)), "estimate": estimate,
            "execution_authorization": False}
    if details is not None:
        body["schema_version"] = PLAN_VERSION.replace("/v1", "/v3" if "authority" in details else "/v2")
        body["details"] = details
    body["plan_id"] = policy.digest(body)
    admit_plan(body)
    return body


def admit_plan(plan, *, at=None, expected=None):
    policy.validate_schema("p3-plan", plan)
    if not policy.safe_path(plan["logical_path"]) or any(not policy.safe_path(path) for path in plan["selected_metadata"]):
        raise policy.PolicyError("P3_PATH_INVALID")
    # Verify the immutable plan identity before applying semantic checks to
    # detail fields.  A caller-modified but otherwise schema-valid plan must
    # fail as tampering, rather than exposing a detail-specific validation
    # result that could be mistaken for a valid new plan.
    actual = policy.digest({k: v for k, v in plan.items() if k != "plan_id"})
    if actual != plan["plan_id"] or (expected is not None and check_id(expected) != actual):
        raise policy.PolicyError("P3_PLAN_DIGEST_MISMATCH")
    if "details" in plan:
        import dev_storage_tree as tree
        import dev_storage_profiles as profiles
        details = plan["details"]
        if plan["schema_version"] == PLAN_VERSION.replace("/v1", "/v3"):
            if (plan["producer_id"] not in profiles.REAL_PRODUCERS
                    or (plan["action"] not in {"archive", "restore", "recover"}
                        and not (plan["producer_id"] == "developer-tool-cache"
                                 and plan["action"] in {"quarantine", "retire"}))
                    or details["authority"] != authority_binding(plan["producer_id"], plan["producer_run_id"], details["authority"]["activation_id"], profile=profiles.plan_profile(plan))):
                raise policy.PolicyError("P4_PLAN_AUTHORITY_BINDING_INVALID")
        with profiles.scope(profiles.plan_profile(plan)):
            tree.validate_members(details["members"])
        if "profile" in details:
            import dev_storage_profiles as profiles
            profiles.admit(plan["producer_id"], details["members"], details["profile"])
        elif plan["producer_id"] in profiles.REAL_PRODUCERS:
            raise policy.PolicyError("P4_PROFILE_BINDING_REQUIRED")
        if (plan["action"] == "recover") != (details["recovery"] is not None):
            raise policy.PolicyError("P3_RECOVERY_CONTRACT_INVALID")
        if details["recovery"] is not None and (plan["destination"] is None or plan["destination"]["reference"] != details["recovery"]["original_id"]):
            raise policy.PolicyError("P3_RECOVERY_CONTRACT_INVALID")
        with profiles.scope(profiles.plan_profile(plan)):
            if (plan["action"] == "archive" and details["format"] != tree.format_for(details["members"])) or (plan["action"] != "archive" and details["format"] is not None):
                raise policy.PolicyError("P3_ARCHIVE_FORMAT_INVALID")
        if details["member_digest"] != policy.digest(details["members"]):
            raise policy.PolicyError("P3_MEMBER_DIGEST_MISMATCH")
    created, expires = policy.instant(plan["created_at"]), policy.instant(plan["expires_at"])
    if expires - created != timedelta(seconds=TTL_SECONDS):
        raise policy.PolicyError("P3_PLAN_EXPIRY_INVALID")
    if at is not None and not created <= policy.instant(at) < expires:
        raise policy.PolicyError("P3_PLAN_EXPIRED_OR_FUTURE")
    return plan


def inventory_plan(record, artifact_id, action, *, destination=None):
    details = explain(record, check_id(artifact_id))
    row = details["artifact"]
    reasons = [] if action in {"retain", "review", "reconcile"} else details["admission_reasons"]
    if action in MUTATIONS:
        reasons = reasons + row["reason_codes"]
        if destination and destination["provider"] == "nas":
            reasons.append("P3_NAS_AUTHORIZATION_BLOCKED")
    measurement = details["measurement"] or {}
    return make_plan(artifact=row,
        source={"identity": row["source_identity"], "fingerprint": measurement.get("fingerprint")},
        metadata=record["selected_metadata"], observation_id=record["observation_id"],
        policy_digest=record["policy_digest"], registry_digest=record["registry_digest"],
        decision_digest=record["decision_digest"], action=action, destination=destination,
        created_at=record["observed_at"], reasons=reasons,
        estimate={"current_allocation": row["measurement"]["allocated_bytes"],
                  "candidate_allocation": None, "archive_bytes": None,
                  "temporary_bytes": None, "retirement_effect": None, "guaranteed_savings": None})
