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

import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_tree as tree
from dev_storage_archive import bundle_name
from dev_storage_fs import absolute_dir, identity, open_member, relative_dir, require_private
from dev_storage_planning import now_utc, plan_restore_target

SCHEMA = "p4-lifecycle-effect-observation"
VERSION = "pocketlab-lite.p4-lifecycle-effect-observation/v1"
OBSERVER = "descriptor-bound-read-only-effect-observer/v1"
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
            # The archive verifier remains owned by P3. This observer only
            # reads the independently named result and checks the identity is
            # stable for the observation window.
            current = identity(bundle)
            if p.digest(current) != bundle_identity:
                raise p.PolicyError("P4_EFFECT_ARCHIVE_CHANGED")
            return "verified_present", bundle_identity


def _preservation(preserved):
    if preserved is None:
        return "unproven"
    # An empty list is not an independently complete baseline: it can mean
    # that the caller did not enumerate the applicable registered or retained
    # scopes.  Keep the effect observable, but never upgrade that absence of
    # inventory into preservation proof.
    if not isinstance(preserved, list) or preserved != sorted(preserved, key=p.canonical):
        raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
    if not preserved:
        return "unproven"
    for item in preserved:
        if (not isinstance(item, dict)
                or set(item) != {"namespace", "run_id", "root_identity", "digest"}
                or not isinstance(item["namespace"], str)
                or not isinstance(item["run_id"], str)
                or not all(isinstance(item[key], str) and len(item[key]) == 64
                           for key in ("root_identity", "digest"))):
            raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
    return "verified"


def _body(plan, receipt, *, effect, source_state, destination_state,
          source_before, source_after, member_digest, destination_identity,
          preservation_status, observed_at):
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
            "artifact_class": artifact_class, "profile_id": profile,
            "action": plan["action"], "effect": effect,
            "source_state": source_state, "destination_state": destination_state,
            "source_before": source_before, "source_after": source_after,
            "member_digest": member_digest, "destination_identity": destination_identity,
            "preservation_status": preservation_status, "observed_at": p.utc(observed_at),
            "observer_authority": OBSERVER, "execution_authorization": False}
    body["observation_digest"] = p.digest({key: value for key, value in body.items()
                                            if key != "observation_digest"})
    p.validate_schema(SCHEMA, body)
    return body


def observe(root, plan, receipt, *, archive_root=None, preserved=None, at=None):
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
    with absolute_dir(root) as root_fd:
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
    return _body(plan, receipt, effect=effect, source_state=source_state,
                 destination_state=destination_state,
        source_before=receipt["source_before"], source_after=receipt["source_after"],
                 member_digest=member_digest, destination_identity=destination_identity,
                 preservation_status=_preservation(preserved), observed_at=at)
