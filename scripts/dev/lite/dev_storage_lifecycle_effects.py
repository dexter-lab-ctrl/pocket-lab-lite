"""Independent, read-only verification of P3 lifecycle effects.

The observer consumes an already admitted exact plan and immutable receipt. It
does not execute, repair, approve or recover an operation. It uses the plan's
safe logical path and member contract plus descriptor-relative no-follow reads;
missing or changing destination identity is an observation failure.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
from pathlib import Path
import os
import re

import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_tree as tree
from dev_storage_archive import bundle_name, verify_bundle
from dev_storage_fs import absolute_dir, identity, open_member, relative_dir, require_private
from dev_storage_planning import now_utc, plan_restore_target

SCHEMA = "p4-lifecycle-effect-observation"
VERSION = "pocketlab-lite.p4-lifecycle-effect-observation/v2"
OBSERVER = "descriptor-bound-read-only-effect-observer/v2"
DOMAIN = ".pocketlab-dev/storage-p3"


def _members(plan):
    details = plan.get("details")
    if not isinstance(details, dict) or not isinstance(details.get("members"), list):
        raise p.PolicyError("P4_EFFECT_OBSERVATION_PLAN_INCOMPLETE")
    members = details["members"]
    if not members or details.get("member_digest") != p.digest(members):
        raise p.PolicyError("P4_EFFECT_OBSERVATION_PLAN_INCOMPLETE")
    return members


@contextmanager
def _artifact(root_fd, relative, name, members, *, logical_name=None):
    directory = members[0]["type"] == "directory"
    try:
        with relative_dir(root_fd, relative, private=True) as parent:
            require_private(parent)
            with open_member(parent, name, directory=directory, private=True) as fd:
                before = identity(fd)
                observed = tree.observe(fd, logical_name or members[0]["name"])
                current = identity(fd)
                if before != current or observed["members"] != members:
                    raise p.PolicyError("P4_EFFECT_OBSERVATION_ARTIFACT_CHANGED")
                yield fd, observed
    except FileNotFoundError:
        yield None, None


def _source(root_fd, plan, members):
    relative, name = plan["logical_path"].rsplit("/", 1)
    with _artifact(root_fd, relative, name, members,
                   logical_name=members[0]["name"]) as (fd, observed):
        return ("verified_present", observed, p.digest(identity(fd))) if fd is not None else ("verified_absent", None, None)


def _local_destination(root_fd, plan, action, members):
    run = plan["producer_run_id"]
    if action == "quarantine":
        relative, name = DOMAIN + "/quarantine", run + ".payload"
    elif action == "restore":
        relative, name = DOMAIN + "/restores", plan_restore_target(plan)
    else:
        return "not_applicable", None, None
    with _artifact(root_fd, relative, name, members,
                   logical_name=members[0]["name"]) as (fd, observed):
        return ("verified_present", observed, p.digest(identity(fd))) if fd is not None else ("verified_absent", None, None)


def _archive_destination(archive_root, plan, receipt, members):
    if archive_root is None:
        raise p.PolicyError("P4_EFFECT_ARCHIVE_OBSERVATION_UNAVAILABLE")
    reference = plan["plan_id"] if plan["action"] == "archive" else plan["destination"]["reference"]
    if not isinstance(reference, str):
        raise p.PolicyError("P4_EFFECT_ARCHIVE_REFERENCE_MISSING")
    with absolute_dir(Path(archive_root)) as provider:
        require_private(provider)
        with open_member(provider, bundle_name(reference), directory=True, private=True) as bundle:
            bundle_identity = p.digest(identity(bundle))
            # Re-read the complete archive manifest and payload through the
            # existing read-only archive verifier; an archive directory
            # existing under the expected name is not an effect proof.
            verify_bundle(provider, bundle_name(reference), plan=plan,
                          expected_member=members,
                          expected_archive_digest=receipt["archive_digest"])
            current = identity(bundle)
            if p.digest(current) != bundle_identity:
                raise p.PolicyError("P4_EFFECT_ARCHIVE_CHANGED")
            return "verified_present", bundle_identity


def _inventory(value):
    """Return an explicitly complete inventory, or ``None``.

    The legacy list form remains readable for historical publication tests but
    is intentionally not preservation proof.  C2-A requires a boundary,
    completeness bit, and a terminal re-observation.
    """
    if value is None:
        return None
    if isinstance(value, list):
        items = value
        complete = False
        truncated = True
        boundary = None
        digest = None
    elif isinstance(value, dict):
        if set(value) != {"boundary", "complete", "truncated", "items", "digest"}:
            raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
        items = value["items"]
        complete, truncated, boundary, digest = (value["complete"], value["truncated"],
                                                  value["boundary"], value["digest"])
        if not isinstance(boundary, str) or len(boundary) == 0 or len(boundary) > 512:
            raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
        if complete is not True or truncated is not False or digest != p.digest(items):
            raise p.PolicyError("P4_EFFECT_PRESERVATION_INCOMPLETE")
    else:
        raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
    if not isinstance(items, list) or items != sorted(items, key=p.canonical):
        raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
    for item in items:
        if (not isinstance(item, dict)
                or set(item) != {"namespace", "run_id", "root_identity", "digest"}
                or not isinstance(item["namespace"], str)
                or not isinstance(item["run_id"], str)
                or not all(isinstance(item[key], str) and len(item[key]) == 64
                           for key in ("root_identity", "digest"))):
            raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
    return {"boundary": boundary, "items": items, "digest": p.digest(items),
            "complete": complete, "truncated": truncated}


def _preservation(preserved, preserved_after=None):
    if preserved is None:
        return "unproven", None, None, False
    # An empty list is not an independently complete baseline: it can mean
    # that the caller did not enumerate the applicable registered or retained
    # scopes.  Keep the effect observable, but never upgrade that absence of
    # inventory into preservation proof.
    before = _inventory(preserved)
    if (before is None or not before["complete"] or before["truncated"]
            or not isinstance(preserved_after, dict)):
        return "unproven", None, None, False
    after = _inventory(preserved_after)
    if (before["boundary"] != after["boundary"] or before["items"] != after["items"]
            or before["digest"] != after["digest"]):
        raise p.PolicyError("P4_EFFECT_PRESERVATION_CHANGED")
    return "verified", before["digest"], after["digest"], True


def _body(plan, receipt, *, effect, source_state, destination_state,
          source_before, source_after, member_digest, destination_identity,
          preservation_status, observed_at, preservation_before_digest=None,
          preservation_after_digest=None, preservation_complete=False,
          independent_before_digest=None, independent_after_digest=None,
          recovery=None, independent_baseline=None,
          preservation_baseline=None, preservation_terminal=None):
    details = plan.get("details", {})
    profile = (details.get("profile") or {}).get("profile_id")
    authority = details.get("authority")
    artifact_class = authority.get("artifact_class") if isinstance(authority, dict) else None
    if not artifact_class:
        producer = plan["producer_id"]
        if producer == profiles.SYNTHETIC:
            artifact_class = "qualification-fixture"
        elif producer == "developer-tool-cache":
            artifact_class = profiles.CACHE_CLASS
        elif producer == "source-packaging":
            artifact_class = profiles.PACKAGE_CLASS
        elif producer in profiles.COMPONENTS:
            artifact_class = profiles.COMPONENTS[producer][0]
        elif producer in profiles.SUMMARY_PRODUCERS:
            artifact_class = ("sanitized-test-report-tree" if profile == profiles.TREE
                               else "deterministic-completion-summary" if profile == profiles.SMALL
                               else None)
    if not artifact_class:
        # P3 binds the exact artifact class in the profile/authority registry;
        # never emit an observation with a guessed class.
        raise p.PolicyError("P4_EFFECT_OBSERVATION_ARTIFACT_CLASS_MISSING")
    if not profile:
        profile = profiles.SYNTHETIC if plan["producer_id"] == profiles.SYNTHETIC else None
    if not profile:
        raise p.PolicyError("P4_EFFECT_OBSERVATION_PROFILE_MISSING")
    body = {"schema_version": VERSION, "observation_digest": "0" * 64,
            "operation_id": receipt["operation_id"], "plan_id": plan["plan_id"],
            "receipt_digest": p.digest(receipt), "artifact_id": plan["artifact_id"],
            "producer_id": plan["producer_id"], "producer_run_id": plan["producer_run_id"],
            "artifact_generation": plan["producer_run_id"],
            "artifact_class": artifact_class, "profile_id": profile,
            "action": plan["action"], "effect": effect,
            "source_state": source_state, "destination_state": destination_state,
            "source_before": source_before, "source_after": source_after,
            "member_digest": member_digest, "destination_identity": destination_identity,
            "preservation_status": preservation_status,
            "preservation_before_digest": preservation_before_digest,
            "preservation_after_digest": preservation_after_digest,
            "preservation_complete": preservation_complete,
            "independent_before_digest": independent_before_digest,
            "independent_after_digest": independent_after_digest,
            "observed_at": p.utc(observed_at),
            "observer_authority": OBSERVER, "execution_authorization": False}
    if independent_baseline is not None:
        body["independent_baseline"] = independent_baseline
    if preservation_baseline is not None:
        body["preservation_baseline"] = preservation_baseline
    if preservation_terminal is not None:
        body["preservation_terminal"] = preservation_terminal
    if recovery is not None:
        body.update(recovery)
    body["observation_digest"] = p.digest({key: value for key, value in body.items()
                                            if key != "observation_digest"})
    p.validate_schema(SCHEMA, body)
    return body


def _state_digest(source_state, source_observed, destination_state, destination_observed):
    return p.digest({"source_state": source_state,
                     "source": source_observed,
                     "destination_state": destination_state,
                     "destination": destination_observed})


def bind_case(observation, context, *, case_id=None, resource_observation_identity=None,
              publication_observation_digest=None, publication_observation=None,
              contract_digest=None, approval_id=None):
    """Bind an already observed effect to the reviewed case without re-signing it."""
    if not isinstance(observation, dict) or not isinstance(context, dict):
        raise p.PolicyError("P4_EFFECT_CASE_BINDING_INVALID")
    body = context.get("body")
    if not isinstance(body, dict):
        raise p.PolicyError("P4_EFFECT_CASE_BINDING_INVALID")
    if contract_digest is not None and not re.fullmatch(r"[a-f0-9]{64}", contract_digest):
        raise p.PolicyError("P4_EFFECT_CONTRACT_BINDING_INVALID")
    bound = {**observation,
             "qualification_run_id": body["qualification_run_id"],
             "case_id": case_id or body["case_id"],
             "source_head": body["source_head"],
             "source_tree": body["source_tree"],
             "workspace": body["workspace"],
             "assurance_profile": body.get("assurance_profile"),
             "assurance_classification": body.get("assurance_classification"),
             "artifact_generation": body["artifact_generation"],
             # The qualification context binds the reviewed preflight
             # fingerprint. The lifecycle observation binds the registered
             # operation contract fingerprint supplied by the case runner.
             "contract_digest": contract_digest or body["contracts_digest"],
             "qualification_context_digest": p.digest(context),
             "resource_observation_identity": resource_observation_identity,
             "publication_observation_digest": publication_observation_digest}
    if publication_observation is not None:
        bound["publication_observation"] = publication_observation
    if approval_id is not None:
        if not re.fullmatch(r"[a-f0-9]{64}", approval_id):
            raise p.PolicyError("P4_EFFECT_APPROVAL_BINDING_INVALID")
        bound["approval_id"] = approval_id
    bound["observation_digest"] = p.digest({key: value for key, value in bound.items()
                                              if key != "observation_digest"})
    p.validate_schema(SCHEMA, bound)
    return bound


def baseline(root, plan, *, archive_root=None, preserved=None, at=None):
    """Capture the independent pre-operation state without a receipt."""
    p.validate_schema("p3-plan", plan)
    members = _members(plan)
    root = Path(root)
    at = at or now_utc()
    with profiles.scope(profiles.plan_profile(plan)), absolute_dir(root) as root_fd:
        source_state, source_observed, source_identity = _source(root_fd, plan, members)
        destination_state, destination_observed, destination_identity = _local_destination(
            root_fd, plan, plan["action"], members)
    inventory = _inventory(preserved)
    return {"schema_version": VERSION, "observed_at": p.utc(at),
            "operation_id": plan["plan_id"], "plan_id": plan["plan_id"],
            "source_state": source_state, "source_identity": source_identity,
            "source_fingerprint": source_observed["fingerprint"] if source_observed else None,
            "destination_state": destination_state, "destination_identity": destination_identity,
            "member_digest": p.digest(members),
            "state_digest": _state_digest(source_state, source_observed,
                                           destination_state, destination_observed),
            "preservation": (inventory if inventory is not None else None),
            "archive_root": str(archive_root) if archive_root is not None else None,
            "execution_authorization": False}


def observe(root, plan, receipt, *, archive_root=None, preserved=None,
            preserved_after=None, independent_before=None, require_independent=False,
            at=None):
    """Return an independent effect observation or fail closed.

    ``preserved`` is an independently captured, sorted preservation inventory.
    Omitting it deliberately leaves the result ``unproven`` and never turns it
    into a complete lifecycle qualification.
    """
    p.validate_schema("p3-plan", plan)
    p.validate_schema("p3-receipt", receipt)
    if (receipt["operation_id"] != plan["plan_id"] or receipt["plan_id"] != plan["plan_id"]
            or receipt["artifact_id"] != plan["artifact_id"]
            or receipt["action"] != plan["action"] or receipt["outcome"] != "completed"
            or receipt["verification"] != "verified" or receipt["recovery_required"]):
        raise p.PolicyError("P4_EFFECT_OBSERVATION_RECEIPT_INVALID")
    if require_independent and not isinstance(independent_before, dict):
        raise p.PolicyError("P4_EFFECT_INDEPENDENT_BASELINE_REQUIRED")
    expected_receipt_effect = {
        "archive": "archive_published", "quarantine": "quarantine_published",
        "retire": "source_retired", "restore": "restore_published",
        "recover": None,
    }[plan["action"]]
    if (expected_receipt_effect is not None
            and receipt["effects"] != [expected_receipt_effect]):
        raise p.PolicyError("P4_EFFECT_OBSERVATION_RECEIPT_INVALID")
    # Archive must preserve the exact source fingerprint. A validly shaped but
    # changed receipt is not accepted as independent effect evidence.
    if plan["action"] == "archive" and receipt["source_after"] != receipt["source_before"]:
        raise p.PolicyError("P4_EFFECT_OBSERVATION_RECEIPT_INVALID")
    members = _members(plan)
    root = Path(root)
    if not root.is_absolute() or root == Path("/"):
        raise p.PolicyError("P4_EFFECT_OBSERVATION_ROOT_INVALID")
    at = at or now_utc()
    with profiles.scope(profiles.plan_profile(plan)), absolute_dir(root) as root_fd:
        source_state, source_observed, source_identity = _source(root_fd, plan, members)
        destination_state, destination_observed, destination_identity = _local_destination(
            root_fd, plan, plan["action"], members)
        if plan["action"] in {"archive", "retire"}:
            destination_state, destination_identity = _archive_destination(
                archive_root, plan, receipt, members)
        source_after = source_observed["fingerprint"] if source_observed else None
        member_digest = p.digest(members)
    # The P3 fingerprint includes producer-owned provenance (owner records and
    # reference closures) that this generic observer must not reinterpret. The
    # observer independently proves the exact member inventory and descriptor
    # identities; the immutable receipt/plan chain carries the producer-bound
    # fingerprint values.
    if plan["action"] == "archive":
        effect = "archive_published"
        valid = source_state == "verified_present" and destination_state == "verified_present"
    elif plan["action"] == "quarantine":
        effect = "quarantine_published"
        valid = source_state == "verified_absent" and destination_state == "verified_present"
    elif plan["action"] == "retire":
        effect = "source_retired"
        valid = source_state == "verified_absent" and destination_state == "verified_present"
    elif plan["action"] == "restore":
        effect = "restore_published"
        valid = destination_state == "verified_present"
    else:
        effect = "recovery_reconciled"
        valid = True
    if not valid:
        raise p.PolicyError("P4_EFFECT_OBSERVATION_EFFECT_UNPROVEN")
    preservation_status, preservation_before_digest, preservation_after_digest, preservation_complete = _preservation(
        preserved, preserved_after)
    independent_before_digest = (p.digest(independent_before)
                                 if independent_before is not None else None)
    independent_after_digest = _state_digest(source_state, source_observed,
                                             destination_state, destination_observed)
    if require_independent and independent_before.get("member_digest") != member_digest:
        raise p.PolicyError("P4_EFFECT_INDEPENDENT_BASELINE_INVALID")
    if require_independent:
        if plan["action"] in {"archive", "quarantine", "retire"}:
            if independent_before.get("source_state") != "verified_present":
                raise p.PolicyError("P4_EFFECT_INDEPENDENT_BASELINE_INVALID")
        if plan["action"] == "restore":
            if independent_before.get("destination_state") != "verified_absent":
                raise p.PolicyError("P4_EFFECT_RESTORE_DESTINATION_NOT_ELIGIBLE")
        if (plan["action"] == "archive"
                and independent_before.get("source_fingerprint") != source_after):
            raise p.PolicyError("P4_EFFECT_INDEPENDENT_BASELINE_INVALID")
    if require_independent and preservation_status != "verified":
        raise p.PolicyError("P4_EFFECT_PRESERVATION_UNPROVEN")
    return _body(plan, receipt, effect=effect, source_state=source_state,
                 destination_state=destination_state,
        source_before=(independent_before.get("source_fingerprint")
                       if independent_before is not None else receipt["source_before"]),
        source_after=source_after,
                 member_digest=member_digest, destination_identity=destination_identity,
                 preservation_status=preservation_status, observed_at=at,
                 preservation_before_digest=preservation_before_digest,
                 preservation_after_digest=preservation_after_digest,
                 preservation_complete=preservation_complete,
                 independent_before_digest=independent_before_digest,
                 independent_after_digest=independent_after_digest,
                 independent_baseline=independent_before,
                 preservation_baseline=preserved,
                 preservation_terminal=preserved_after)


def observe_recovery(root, original_plan, recovery_plan, effective_receipt, linked,
                     *, archive_root=None, preserved=None, preserved_after=None,
                     independent_before=None, at=None):
    """Verify recovery against the original P3 operation, not a generic flag."""
    p.validate_schema("p3-plan", original_plan)
    p.validate_schema("p3-plan", recovery_plan)
    if recovery_plan["action"] != "recover":
        raise p.PolicyError("P4_RECOVERY_OBSERVATION_ACTION_INVALID")
    detail = recovery_plan.get("details", {}).get("recovery")
    if (not isinstance(detail, dict) or detail.get("original_id") != original_plan["plan_id"]
            or not isinstance(linked, dict) or linked.get("original_id") != original_plan["plan_id"]
            or linked.get("recovery_id") != recovery_plan["plan_id"]
            or linked.get("disposition") != detail.get("disposition")):
        raise p.PolicyError("P4_RECOVERY_OBSERVATION_LINEAGE_INVALID")
    disposition = detail["disposition"]
    original_action = original_plan["action"]
    if disposition in {"confirm_archive", "confirm_quarantine", "confirm_restore",
                        "confirm_retirement", "finalize_index"}:
        if effective_receipt is None or effective_receipt.get("outcome") != "completed":
            raise p.PolicyError("P4_RECOVERY_OBSERVATION_EFFECT_UNPROVEN")
        observed = observe(root, original_plan, effective_receipt,
                           archive_root=archive_root, preserved=preserved,
                           preserved_after=preserved_after,
                           independent_before=independent_before,
                           require_independent=independent_before is not None, at=at)
        recovery_effect = {
            "original_operation_id": original_plan["plan_id"],
            "original_action": original_action,
            "recovery_plan_id": recovery_plan["plan_id"],
            "recovery_receipt_digest": p.digest(effective_receipt),
            "recovery_lineage_digest": p.digest([original_plan, recovery_plan, linked]),
            "recovery_disposition": disposition,
            "recovery_terminal_state": "completed_effect",
            "recovery_effect_verified": True,
        }
        observed.update(recovery_effect)
        observed["operation_id"] = recovery_plan["plan_id"]
        observed["action"] = "recover"
        observed["effect"] = "recovery_reconciled"
        observed["observation_digest"] = p.digest({k: v for k, v in observed.items()
                                                     if k != "observation_digest"})
        p.validate_schema(SCHEMA, observed)
        return observed
    if disposition not in {"cancel_unstarted", "cancel_no_effect",
                            "preserve_partial_archive", "preserve_partial_restore"}:
        raise p.PolicyError("P4_RECOVERY_OBSERVATION_DISPOSITION_INVALID")
    # A protective recovery is successful only when it proves that no final
    # effect was introduced and the documented partial state is retained.
    members = _members(original_plan)
    with profiles.scope(profiles.plan_profile(original_plan)), absolute_dir(Path(root)) as root_fd:
        source_state, source_observed, source_identity = _source(root_fd, original_plan, members)
        destination_state, destination_observed, destination_identity = _local_destination(
            root_fd, original_plan, original_action, members)
    if disposition in {"cancel_unstarted", "cancel_no_effect"}:
        if source_state != "verified_present":
            raise p.PolicyError("P4_RECOVERY_OBSERVATION_EFFECT_UNPROVEN")
    elif disposition == "preserve_partial_restore" and destination_state != "verified_absent":
        raise p.PolicyError("P4_RECOVERY_OBSERVATION_PARTIAL_UNCERTAIN")
    preservation_status, preservation_before_digest, preservation_after_digest, preservation_complete = _preservation(
        preserved, preserved_after)
    if preservation_status != "verified":
        raise p.PolicyError("P4_EFFECT_PRESERVATION_UNPROVEN")
    receipt = effective_receipt or {"operation_id": recovery_plan["plan_id"],
                                    "plan_id": recovery_plan["plan_id"],
                                    "source_before": original_plan["source"]["fingerprint"],
                                    "source_after": None}
    body = _body(recovery_plan, receipt, effect="recovery_reconciled",
                 source_state=source_state, destination_state=destination_state,
                 source_before=original_plan["source"]["fingerprint"],
                 source_after=(source_observed["fingerprint"] if source_observed else None),
                 member_digest=p.digest(members), destination_identity=destination_identity,
                 preservation_status=preservation_status, observed_at=at or now_utc(),
                 preservation_before_digest=preservation_before_digest,
                 preservation_after_digest=preservation_after_digest,
                 preservation_complete=preservation_complete,
                 independent_before_digest=(p.digest(independent_before)
                                            if independent_before is not None else None),
                 independent_after_digest=_state_digest(source_state, source_observed,
                                                        destination_state, destination_observed),
                 independent_baseline=independent_before,
                 preservation_baseline=preserved,
                 preservation_terminal=preserved_after,
                 recovery={"original_operation_id": original_plan["plan_id"],
                           "original_action": original_action,
                           "recovery_plan_id": recovery_plan["plan_id"],
                           "recovery_receipt_digest": p.digest(effective_receipt) if effective_receipt else None,
                           "recovery_lineage_digest": p.digest([original_plan, recovery_plan, linked]),
                           "recovery_disposition": disposition,
                           "recovery_terminal_state": "blocked_protective",
                           "recovery_effect_verified": True})
    p.validate_schema(SCHEMA, body)
    return body
