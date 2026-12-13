"""Explicit P3 recovery; same immutable plan, approval and producer locks.

Only one unresolved original operation may be recovered. Original journal and
receipt are never changed. Recovery dispositions are sealed and no-clobber.
Unknown stage identity or incompatible evidence is preserved and blocked.
"""
from contextlib import ExitStack
import os

import dev_storage_archive as archive
import dev_storage_capacity as capacity
import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_tree as tree
from dev_storage_fs import identity, open_member, rename_noreplace, stat_key, measure
from dev_storage_planning import check_id, make_plan, admit_plan
from dev_storage_receipts import atomic_record, record, exists

VERSION = "pocketlab-lite.dev-storage-recovery/v1"
DISPOSITIONS = {"confirm_archive", "confirm_quarantine", "confirm_restore", "confirm_retirement",
                "preserve_partial_archive", "preserve_partial_restore", "resume_retirement",
                "cancel_unstarted", "cancel_no_effect", "finalize_index"}
EFFECTS = {"archive":"archive_published", "quarantine":"quarantine_published",
           "retire":"source_retired", "restore":"restore_published"}


def checkpoint(store, fd, plan, approval, phase, data):
    if phase not in {"admitted", "stage", "ready", "published", "effect", "capacity_after"}:
        raise p.PolicyError("P3_CHECKPOINT_INVALID")
    body = {"operation_id": plan["plan_id"], "approval_id": approval["approval_id"],
            "phase": phase, "data": data}
    if phase == "admitted" and profiles.plan_profile(plan) == profiles.TREE:
        snapshot = data["source"]
        if snapshot is not None:
            body = {**body, "data": {**data, "source": {**snapshot, "identities": sorted(snapshot["identities"].items())}}}
        atomic_record(fd, "checkpoint-" + phase + ".json", store.seal(body), limit=1024 * 1024)
    else:
        atomic_record(fd, "checkpoint-" + phase + ".json", store.seal(body))


def read_checkpoint(store, fd, plan, approval, phase, *, required=False):
    name = "checkpoint-" + phase + ".json"
    if not exists(fd, name):
        if required:
            raise p.PolicyError("P3_RECOVERY_CHECKPOINT_MISSING")
        return None
    large = phase == "admitted" and profiles.plan_profile(plan) == profiles.TREE
    body = store.unseal(record(fd, name, limit=1024 * 1024) if large else record(fd, name))
    if (set(body) != {"operation_id", "approval_id", "phase", "data"}
            or body["operation_id"] != plan["plan_id"] or body["approval_id"] != approval["approval_id"]
            or body["phase"] != phase or not isinstance(body["data"], dict)):
        raise p.PolicyError("P3_RECOVERY_CHECKPOINT_CONFLICT")
    data = body["data"]
    if large and data.get("source") is not None:
        source = data["source"]
        rows = source.get("identities")
        if not isinstance(rows, list) or len(rows) > 768 or any(not isinstance(row, list) or len(row) != 2 for row in rows):
            raise p.PolicyError("P4_CHECKPOINT_INVENTORY_INVALID")
        identities = dict(rows)
        if len(identities) != len(rows):
            raise p.PolicyError("P4_CHECKPOINT_INVENTORY_INVALID")
        data = {**data, "source": {**source, "identities": identities}}
    return data


def normalized(member):
    return member if isinstance(member, list) else [{**member, "type": "file"}]


def partial_snapshot(fd, expected):
    """Admit only surviving exact objects from the original sealed inventory."""
    observed = tree.observe(fd, expected["members"][0]["name"])
    allowed = {m["name"]: m for m in expected["members"]}
    for member in observed["members"]:
        name = member["name"]
        if allowed.get(name) != member:
            raise p.PolicyError("P3_RECOVERY_UNEXPECTED_MEMBER")
        old, new = expected["identities"][name], observed["identities"][name]
        if old["identity"] != new["identity"]:
            raise p.PolicyError("P3_RECOVERY_MEMBER_REPLACED")
        if member["type"] == "file" and old["stat"] != new["stat"]:
            raise p.PolicyError("P3_RECOVERY_MEMBER_CHANGED")
        if member["type"] == "directory" and old["stat"][2:3] + old["stat"][4:6] != new["stat"][2:3] + new["stat"][4:6]:
            raise p.PolicyError("P3_RECOVERY_MEMBER_CHANGED")
    return observed


def object_at(stack, parent, name, members):
    if not exists(parent, name):
        return None, None
    fd = stack.enter_context(open_member(parent, name, directory=members[0]["type"] == "directory", private=True))
    return fd, tree.observe(fd, members[0]["name"])


def prepare(manager, stack, store, run, original_id, *, at, created_at, mutate=False,
            additional_reasons=()):
    from dev_storage_execution import eligible
    original_id = check_id(original_id)
    active = store.active()
    if active["operation_id"] != original_id or active["run"] != run:
        raise p.PolicyError("P3_RECOVERY_NOT_ACTIVE")
    original_approval, original = store.load_approval(original_id)
    if (original_approval["approval_id"] != active["approval_id"] or original["producer_run_id"] != run
            or original["producer_id"] != manager.authority.producer_id or original["action"] not in EFFECTS
            or "details" not in original):
        raise p.PolicyError("P3_RECOVERY_ORIGINAL_CONFLICT")
    owner = manager._owner(store, run)
    selected = profiles.owner_profile(manager.authority.producer_id, owner)
    if selected != profiles.active() or selected != profiles.plan_profile(original):
        raise p.PolicyError("P4_PROFILE_AUTHORITY_CHANGED")
    member = manager._known_member(owner)
    members = normalized(member)
    if original["details"]["members"] != members:
        raise p.PolicyError("P3_RECOVERY_MEMBER_CHANGED")
    # An absent primary record can only mean the durable fence was written
    # before creation. No executor can mutate before its journal exists.
    repair = None
    if store.operation_exists(original_id):
        try:
            journal = stack.enter_context(store.operation(original_id))
        except (OSError, p.PolicyError):
            repair = store.unstarted_index(original_id)
            journal = None
    else:
        journal = None
    if journal is not None:
        if exists(journal, "recovery.json"):
            raise p.PolicyError("P3_RECOVERY_ALREADY_LINKED")
        states = store.journal(original_id)
        receipt = store.read_receipt(original_id)
        admitted = read_checkpoint(store, journal, original, original_approval, "admitted")
        stage = read_checkpoint(store, journal, original, original_approval, "stage")
        ready = read_checkpoint(store, journal, original, original_approval, "ready")
        effect = read_checkpoint(store, journal, original, original_approval, "effect")
    else:
        journal, states, receipt, admitted, stage, ready, effect = None, [], None, None, None, None, None
    executing = any(row["state"] == "executing" for row in states)
    action = original["action"]
    source = manager._source(stack, store, owner, allow_absent=True)
    dest, destination_identity, source_after, archive_digest, partial_name = None, None, None, None, None
    observed = {"source": source["fingerprint"], "stage": None, "published": None,
                "remaining_member_digest": None, "remaining_count": None,
                "removed_count": None, "remaining_member_ids": [], "partial_fingerprint": None,
                "preserved_partial": False, "index_repair": repair}
    if not executing:
        if stage or ready or effect:
            raise p.PolicyError("P3_RECOVERY_JOURNAL_CONFLICT")
        if receipt and receipt["outcome"] != "blocked":
            raise p.PolicyError("P3_RECOVERY_JOURNAL_CONFLICT")
        disposition = "cancel_unstarted"
    else:
        if (admitted is None or admitted["owner_digest"] != p.digest(owner)
                or admitted["source_fingerprint"] != original["source"]["fingerprint"]
                or admitted["destination"] != original["destination"]):
            raise p.PolicyError("P3_RECOVERY_ADMISSION_MISSING")
        original_snapshot = admitted["source"]
        if action != "retire" and p.digest(identity(source["parent"])) != admitted["source_parent"]:
            raise p.PolicyError("P3_RECOVERY_SOURCE_PARENT_CHANGED")
        if action == "restore" and source["snapshot"] != original_snapshot:
            raise p.PolicyError("P3_RECOVERY_SOURCE_CHANGED")
        if action == "archive":
            manager._source_stable(store, owner, source)
            if source["fingerprint"] != original["source"]["fingerprint"]:
                raise p.PolicyError("P3_RECOVERY_SOURCE_CHANGED")
            dest, destination_identity = manager._provider(stack, store, mutate=mutate, at=at)
            if original["destination"] != {"provider": manager.provider, "identity": destination_identity, "reference": None}:
                raise p.PolicyError("P3_DESTINATION_CHANGED")
            final = archive.bundle_name(original_id)
            partial = ".partial-" + original_id
            retained = ".retained-" + original_id
            present = [name for name in (final, partial, retained) if exists(dest, name)]
            if not present and not (stage or ready or effect):
                disposition = "cancel_no_effect"
            elif len(present) != 1:
                raise p.PolicyError("P3_RECOVERY_EFFECT_UNCERTAIN")
            else:
                name = present[0]
                with open_member(dest, name, directory=True, private=True) as fd:
                    actual = p.digest(identity(fd))
                observed["published" if name == final else "stage"] = actual
                if name == final:
                    if not ready or ready["identity"] != actual:
                        raise p.PolicyError("P3_RECOVERY_PUBLICATION_UNPROVEN")
                    manifest = archive.verify_bundle(dest, final, plan=original, expected_member=member,
                                                     expected_archive_digest=ready["archive_digest"])
                    if p.digest(manifest) != ready["manifest_digest"]:
                        raise p.PolicyError("P3_RECOVERY_ARCHIVE_CHANGED")
                    source_after, archive_digest = source["fingerprint"], manifest["archive_digest"]
                    disposition = "confirm_archive"
                else:
                    if not stage or stage["identity"] != actual:
                        raise p.PolicyError("P3_RECOVERY_STAGE_UNPROVEN")
                    if ready:
                        manifest = archive.verify_bundle(dest, name, plan=original, expected_member=member,
                                                         expected_archive_digest=ready["archive_digest"])
                        if p.digest(manifest) != ready["manifest_digest"]:
                            raise p.PolicyError("P3_RECOVERY_ARCHIVE_CHANGED")
                    measurement = measure(dest, name)
                    if not measurement["complete"]:
                        raise p.PolicyError("P3_RECOVERY_STAGE_UNPROVEN")
                    observed["partial_fingerprint"] = measurement["fingerprint"]
                    partial_name = name
                    observed["preserved_partial"] = name == retained
                    disposition = "preserve_partial_archive"
        elif action == "quarantine":
            if original_snapshot is None:
                raise p.PolicyError("P3_RECOVERY_ADMISSION_MISSING")
            dest = manager._destination(stack, store, "quarantine", mutate=mutate)
            destination_identity = p.digest(identity(dest))
            if destination_identity != original["destination"]["identity"]:
                raise p.PolicyError("P3_DESTINATION_CHANGED")
            if source["fd"] is not None:
                if (source["fingerprint"] != original["source"]["fingerprint"]
                        or exists(dest, run + ".payload") or effect):
                    raise p.PolicyError("P3_RECOVERY_EFFECT_UNCERTAIN")
                disposition = "cancel_no_effect"
            else:
                quarantined = manager._source(stack, store, owner, quarantine=True)
                current = quarantined["snapshot"]
                if (current["members"] != original_snapshot["members"]
                        or any(current["identities"][m["name"]]["identity"] != original_snapshot["identities"][m["name"]]["identity"]
                               for m in members)):
                    raise p.PolicyError("P3_RECOVERY_QUARANTINE_CHANGED")
                source_after = quarantined["fingerprint"]
                observed["published"] = p.digest(identity(quarantined["fd"]))
                disposition = "confirm_quarantine"
        elif action == "restore":
            reference_id = original["destination"]["reference"]
            reference_receipt, reference_plan = manager._reference(store, reference_id, run, {"archive", "quarantine"})
            if reference_plan["action"] == "archive":
                manager._archive_reference(stack, store, owner, reference_id, mutate=mutate, at=at)
                archive_digest = reference_receipt["archive_digest"]
            else:
                quarantine = manager._destination(stack, store, "quarantine", mutate=False)
                quarantined = manager._source(stack, store, owner, quarantine=True)
                if identity(quarantine) != identity(quarantined["parent"]):
                    raise p.PolicyError("P3_SOURCE_PARENT_CHANGED")
                if quarantined["fingerprint"] != reference_receipt["source_after"]:
                    raise p.PolicyError("P3_RECOVERY_SOURCE_CHANGED")
            dest = manager._destination(stack, store, "restores", mutate=mutate)
            destination_identity = p.digest(identity(dest))
            if destination_identity != original["destination"]["identity"]:
                raise p.PolicyError("P3_DESTINATION_CHANGED")
            from dev_storage_planning import plan_restore_target
            final, partial, retained = plan_restore_target(original), ".partial-" + original_id, ".retained-" + original_id
            present = [name for name in (final, partial, retained) if exists(dest, name)]
            if not present and not (stage or ready or effect):
                disposition = "cancel_no_effect"
            elif len(present) != 1:
                raise p.PolicyError("P3_RECOVERY_EFFECT_UNCERTAIN")
            else:
                name = present[0]
                with open_member(dest, name, directory=members[0]["type"] == "directory", private=True) as fd:
                    actual = p.digest(identity(fd))
                    if name == final:
                        if not ready or ready["identity"] != actual or ready["member_digest"] != p.digest(members):
                            raise p.PolicyError("P3_RECOVERY_PUBLICATION_UNPROVEN")
                        snapshot = tree.observe(fd, members[0]["name"])
                        if snapshot["members"] != members:
                            raise p.PolicyError("P3_RECOVERY_RESTORE_CHANGED")
                        source_after = snapshot["fingerprint"]
                        observed["published"] = actual
                        disposition = "confirm_restore"
                    else:
                        if not stage or stage["identity"] != actual:
                            raise p.PolicyError("P3_RECOVERY_STAGE_UNPROVEN")
                        observed["stage"] = actual
                        observed["preserved_partial"] = name == retained
                        measurement = measure(dest, name)
                        if not measurement["complete"]:
                            raise p.PolicyError("P3_RECOVERY_STAGE_UNPROVEN")
                        observed["partial_fingerprint"] = measurement["fingerprint"]
                        partial_name = name
                        disposition = "preserve_partial_restore"
        else:  # retirement: reverify archive, exact remaining subset, no rollback.
            if source["fd"] is not None or original_snapshot is None:
                raise p.PolicyError("P3_RECOVERY_RETIREMENT_SOURCE_CONFLICT")
            ref = manager._archive_reference(stack, store, owner, original["destination"]["reference"], mutate=mutate, at=at)
            archive_digest = ref["receipt"]["archive_digest"]
            dest, destination_identity = ref["fd"], ref["identity"]
            if destination_identity != original["destination"]["identity"]:
                raise p.PolicyError("P3_DESTINATION_CHANGED")
            parent = manager._destination(stack, store, "quarantine", mutate=mutate)
            if p.digest(identity(parent)) != admitted["source_parent"]:
                raise p.PolicyError("P3_RECOVERY_SOURCE_PARENT_CHANGED")
            name = run + ".payload"
            if exists(parent, name):
                fd = stack.enter_context(open_member(parent, name, directory=members[0]["type"] == "directory", private=True))
                remaining = partial_snapshot(fd, original_snapshot)
                source = {"parent": parent, "name": name, "path": original["logical_path"], "fd": fd,
                          "snapshot": remaining, "allocated": remaining["allocated"],
                          "fingerprint": p.digest([p.digest(owner), original["logical_path"], remaining["fingerprint"]])}
                observed["remaining_member_digest"] = remaining["fingerprint"]
                observed["remaining_count"] = len(remaining["members"])
                observed["remaining_member_ids"] = [p.digest(m["name"]) for m in remaining["members"]]
                observed["removed_count"] = len(members) - len(remaining["members"])
                disposition = "resume_retirement"
            else:
                observed["remaining_count"], observed["removed_count"] = 0, len(members)
                disposition = "confirm_retirement"
    # Re-evaluate current P2 with exact authority. Recovery can confirm an
    # observed absence, but no protected object becomes eligible for deletion.
    config, registry, report, decision, material = manager._policy(owner, source, at)
    candidate = eligible(decision, "retire" if disposition == "resume_retirement" else "restore")
    if not candidate and original["action"] in {"archive", "restore"}:
        # A Standard qualification copy may be admitted by the signed
        # test-only context while the ordinary P2 retention predicate remains
        # non-executable.  Recovery must preserve that already-admitted
        # operation; otherwise an interruption after a verified publication
        # cannot be reconciled.  The original plan, approval, checkpoints,
        # policy and exact workspace are still revalidated below.
        from dev_storage_qualification_authority import current as qualification_context
        candidate = qualification_context() is not None and original["reasons"] == []
    if disposition in {"cancel_unstarted", "cancel_no_effect"}:
        candidate = True  # cancellation of intent only; no artifact mutation
    reasons = [] if candidate else ["P3_P2_REVIEW_NOT_ELIGIBLE", *decision["reason_codes"]]
    if disposition not in {"cancel_unstarted", "cancel_no_effect"}:
        reasons.extend(additional_reasons)
    reasons = sorted(set(reasons))
    if receipt and not receipt["recovery_required"] and receipt["outcome"] == "completed":
        if (disposition not in {"confirm_archive", "confirm_quarantine", "confirm_restore", "confirm_retirement"}
                or receipt["source_after"] != source_after or receipt["archive_digest"] != archive_digest):
            raise p.PolicyError("P3_RECOVERY_RECEIPT_CONFLICT")
        disposition = "finalize_index"
    if effect and disposition in {"confirm_archive", "confirm_quarantine", "confirm_restore", "confirm_retirement", "finalize_index"}:
        if effect != {"source_after": source_after, "archive_digest": archive_digest}:
            raise p.PolicyError("P3_RECOVERY_EFFECT_CONFLICT")
    req = capacity.requirements(config, "recover", 0, manager.authority.producer_id == "p3-qualification-fixture")
    resource = capacity.observe(source["parent"], dest, at, req, provider=manager.provider)
    if mutate:
        capacity.admit(resource, at=at)
    dependency_snapshot = manager._dependency_snapshot(owner)
    observation = p.digest([active, original, original_approval, receipt, states,
                            admitted, stage, ready, effect, observed,
                            dependency_snapshot])
    recovery_detail = {"original_id": original_id, "original_approval": original_approval["approval_id"],
                       "original_receipt_digest": p.digest(receipt) if receipt else None,
                       "observation_digest": observation, "disposition": disposition, "observed": observed}
    details = {"members": members, "member_digest": p.digest(members),
               "source_root": p.digest(identity(source["fd"])) if source["fd"] is not None else None,
               "format": None, "sensitivity": decision["sensitivity"], "capacity": req,
               "recovery": recovery_detail}
    selected = profiles.owner_profile(manager.authority.producer_id, owner)
    if selected != profiles.active() or selected != profiles.plan_profile(original):
        raise p.PolicyError("P4_PROFILE_AUTHORITY_CHANGED")
    if selected is not None:
        details["profile"] = profiles.select(manager.authority.producer_id, members, selected)
    if manager.authority.producer_id != "p3-qualification-fixture":
        from dev_storage_planning import authority_binding
        details["authority"] = authority_binding(manager.authority.producer_id, run, owner["activation"], profile=selected)
        if details["authority"] != original.get("details", {}).get("authority"):
            raise p.PolicyError("P4_RECOVERY_ORIGINAL_AUTHORITY_REQUIRED")
    plan = make_plan(artifact=decision, source={"identity": p.digest(owner), "fingerprint": source["fingerprint"]},
                     metadata=manager.authority.metadata(owner), observation_id=observation,
                     policy_digest=report["policy_digest"], registry_digest=p.digest(registry),
                     decision_digest=material, action="recover",
                     destination={"provider": original["destination"]["provider"], "identity": destination_identity,
                                  "reference": original_id},
                     created_at=created_at, reasons=reasons, details=details,
                     estimate={"current_allocation": source["allocated"], "candidate_allocation": None,
                               "archive_bytes": None, "temporary_bytes": None,
                               "retirement_effect": None, "guaranteed_savings": None})
    return plan, {"original": original, "original_approval": original_approval, "original_receipt": receipt,
                  "source": source, "destination_fd": dest, "partial_name": partial_name,
                  "source_after": source_after, "archive_digest": archive_digest,
                  "observed": observed, "capacity": resource, "journal": journal, "index_repair": repair}


def linked_record(store, original_id):
    with store.operation(original_id) as fd:
        if not exists(fd, "recovery.json"):
            return None
        linked = store.unseal(record(fd, "recovery.json"))
        p.validate_schema("p3-recovery", linked)
        original_approval, original = store.load_approval(original_id)
        approval, plan = store.load_approval(linked["recovery_id"])
        original_receipt = store.read_receipt(original_id)
        detail = plan.get("details", {}).get("recovery")
        if (not detail or plan["action"] != "recover" or detail["original_id"] != original_id
                or linked["original_id"] != original_id
                or linked["original_approval"] != original_approval["approval_id"]
                or linked["recovery_approval"] != approval["approval_id"]
                or linked["original_receipt_digest"] != (p.digest(original_receipt) if original_receipt else None)
                or detail["original_receipt_digest"] != linked["original_receipt_digest"]
                or detail["original_approval"] != linked["original_approval"]
                or detail["disposition"] != linked["disposition"]
                or detail["observation_digest"] != linked["observation_digest"]
                or detail["observed"] != linked["observed"]
                or original["producer_id"] != plan["producer_id"]
                or original["producer_run_id"] != plan["producer_run_id"]
                or linked["artifact_id"] != original["artifact_id"]
                or (linked["outcome"] == "completed") != (linked["disposition"] not in {"preserve_partial_archive", "preserve_partial_restore", "cancel_unstarted", "cancel_no_effect"})):

            raise p.PolicyError("P3_RECOVERY_LINK_CONFLICT")
        if not exists(fd, "recovery-intent-" + plan["plan_id"] + ".json"):
            raise p.PolicyError("P3_RECOVERY_INTENT_MISSING")
        intent = store.unseal(record(fd, "recovery-intent-" + plan["plan_id"] + ".json"))
        if intent != {"plan_id": plan["plan_id"], "approval_id": approval["approval_id"],
                       "original_id": original_id, "observation_digest": detail["observation_digest"]}:
            raise p.PolicyError("P3_RECOVERY_INTENT_CONFLICT")
        return linked


def effective_receipt(store, oid):
    original = store.read_receipt(oid)
    linked = linked_record(store, oid)
    if linked is None:
        return original
    approval, plan = store.load_approval(oid)
    if original and not original["recovery_required"] and original["outcome"] == "completed":
        if linked["disposition"] != "finalize_index":
            raise p.PolicyError("P3_RECOVERY_RECEIPT_CONFLICT")
        return original
    completed = linked["outcome"] == "completed"
    return {"schema_version": "pocketlab-lite.dev-storage-receipt/v1", "operation_id": oid,
            "plan_id": oid, "approval_id": approval["approval_id"], "artifact_id": plan["artifact_id"],
            "action": plan["action"], "policy_digest": plan["policy_digest"], "registry_digest": plan["registry_digest"],
            "destination": plan["destination"], "source_before": plan["source"]["fingerprint"],
            "source_after": linked["source_after"], "archive_digest": linked["archive_digest"],
            "outcome": "completed" if completed else "failed",
            "reason_codes": [] if completed else ["P3_PARTIAL_PRESERVED"],
            "effects": [EFFECTS[plan["action"]]] if completed else [],
            "verification": "verified" if completed else "unverified", "recorded_at": linked["recorded_at"],
            "actual_reclaimed_bytes": None, "measurement_complete": False, "recovery_required": False}


def apply(manager, store, plan, approval):
    oid, detail = plan["plan_id"], plan["details"]["recovery"]
    original_id = detail["original_id"]
    if store.operation_exists(original_id):
        try:
            linked = linked_record(store, original_id)
        except (OSError, p.PolicyError):
            store.unstarted_index(original_id)
            linked = None
        if linked:
            if linked["recovery_id"] != oid:
                raise p.PolicyError("P3_RECOVERY_LINK_CONFLICT")
            active = store.active()
            if active["operation_id"] == original_id:
                finish(store, original_id)
            return linked
    admit_plan(plan, at=manager.clock(), expected=oid)
    store.load_approval(oid, at=manager.clock(), approval_id=approval["approval_id"])
    with ExitStack() as stack:
        manager._recovery_scope(stack, store, plan["producer_run_id"], original_id)
        manager.authority.coordinate(stack, store, run=plan["producer_run_id"])
        recovery_owner = manager._owner(store, plan["producer_run_id"])
        current, context = prepare(manager, stack, store, plan["producer_run_id"], original_id,
                                   at=manager.clock(), created_at=plan["created_at"], mutate=True,
                                   additional_reasons=manager._dependency_reasons(recovery_owner))
        if current != plan or plan["reasons"]:
            raise p.PolicyError("P3_REVALIDATION_CHANGED")
        if context["journal"] is None:
            context["journal"] = stack.enter_context(store.repair_unstarted_index(original_id, context["index_repair"]) if context["index_repair"] else store.operation(original_id, create=True))
        journal = context["journal"]
        intent = {"plan_id": oid, "approval_id": approval["approval_id"],
                  "original_id": original_id, "observation_digest": detail["observation_digest"]}
        name = "recovery-intent-" + oid + ".json"
        if exists(journal, "recovery-failure-" + oid + ".json"):
            raise p.PolicyError("P3_RECOVERY_FRESH_PLAN_REQUIRED")
        if exists(journal, name):
            if store.unseal(record(journal, name)) != intent:
                raise p.PolicyError("P3_RECOVERY_INTENT_CONFLICT")
        else:
            atomic_record(journal, name, store.seal(intent))
        store.load_approval(oid, at=manager.clock(), approval_id=approval["approval_id"])
        capacity.admit(context["capacity"], at=manager.clock())
        manager.revalidate_policy_identity(store, plan, approval["approval_id"])
        disposition = detail["disposition"]
        source, dest = context["source"], context["destination_fd"]
        source_after, archive_digest = context["source_after"], context["archive_digest"]
        if disposition in {"preserve_partial_archive", "preserve_partial_restore"}:
            old, retained = context["partial_name"], ".retained-" + original_id
            if old != retained:
                # Root identity is bound to stage checkpoint and current plan.
                directory = disposition == "preserve_partial_archive" or plan["details"]["members"][0]["type"] == "directory"
                with open_member(dest, old, directory=directory, private=True) as fd:
                    measurement = measure(dest, old)
                    if (not measurement["complete"] or measurement["fingerprint"] != context["observed"]["partial_fingerprint"]
                            or p.digest(identity(fd)) != context["observed"]["stage"]):
                        raise p.PolicyError("P3_RECOVERY_STAGE_CHANGED")
                    if disposition == "preserve_partial_archive":
                        archive.provider_stable(dest, manager.archive_root, plan["destination"]["identity"])
                    else:
                        with store.directory("restores") as current:
                            if identity(current) != identity(dest):
                                raise p.PolicyError("P3_DESTINATION_CHANGED")
                    rename_noreplace(dest, old, dest, retained)
                    os.fsync(dest)
                    with open_member(dest, retained, directory=directory, private=True) as moved:
                        if identity(moved) != identity(fd):
                            raise p.PolicyError("P3_RECOVERY_STAGE_CHANGED")
        elif disposition == "resume_retirement":
            # Reverify preservation proof again immediately before the exact
            # remaining subset is retired; never adopt new members.
            original = context["original"]
            owner = manager._owner(store, original["producer_run_id"])
            # Provider lock from prepare is still held.
            _, archived = store.load_approval(original["destination"]["reference"])
            bundle_name = archive.bundle_name(archived["plan_id"])
            fmt = archived["details"]["format"]
            proof = archive.bundle_snapshot(dest, bundle_name, fmt)
            archive.verify_bundle(dest, bundle_name, plan=archived,
                                  expected_member=manager._known_member(owner), expected_archive_digest=archive_digest)
            archive.assert_bundle_snapshot(dest, bundle_name, fmt, proof)
            archive.provider_stable(dest, manager.archive_root, plan["destination"]["identity"])
            def removed(member_id):
                # The operation is already bound by the journal directory and
                # record body. Keep the filename within the component limit;
                # including both 64-character IDs exceeded the 128-character
                # safe component bound and made valid recovery fail closed.
                name = "recovery-removed-" + member_id + ".json"
                atomic_record(journal, name, store.seal({"operation_id": original_id, "recovery_id": oid, "member_id": member_id}))
            def before_member():
                manager.revalidate_policy_identity(store, plan, approval["approval_id"])
                if manager._owner(store, original["producer_run_id"]) != owner:
                    raise p.PolicyError("P3_FIXTURE_PROVENANCE_CHANGED")
                with store.directory("quarantine") as current:
                    if identity(current) != identity(source["parent"]):
                        raise p.PolicyError("P3_SOURCE_PARENT_CHANGED")
                archive.provider_stable(dest, manager.archive_root, plan["destination"]["identity"])
                archive.assert_bundle_snapshot(dest, bundle_name, fmt, proof)
            tree.retire(source["parent"], source["name"], source["fd"], source["snapshot"], record_effect=removed, before_member=before_member)
            if exists(source["parent"], source["name"]):
                raise p.PolicyError("P3_RETIREMENT_UNCERTAIN")
        elif disposition not in DISPOSITIONS:
            raise p.PolicyError("P3_RECOVERY_ACTION_UNSUPPORTED")
        completed = disposition not in {"preserve_partial_archive", "preserve_partial_restore", "cancel_unstarted", "cancel_no_effect"}
        linked = {"schema_version": VERSION, "original_id": original_id, "original_approval": detail["original_approval"],
                  "original_receipt_digest": detail["original_receipt_digest"],
                  "recovery_id": oid, "recovery_approval": approval["approval_id"],
                  "artifact_id": context["original"]["artifact_id"], "disposition": disposition,
                  "observation_digest": detail["observation_digest"], "observed": detail["observed"], "source_after": source_after,
                  "archive_digest": archive_digest, "outcome": "completed" if completed else "preserved",
                  "recorded_at": p.utc(manager.clock()), "recovery_required": False}
        p.validate_schema("p3-recovery", linked)
        atomic_record(journal, "recovery.json", store.seal(linked))
        finish(store, original_id)
        return linked


def finish(store, original_id):
    linked = linked_record(store, original_id)
    if not linked:
        raise p.PolicyError("P3_RECOVERY_LINK_CONFLICT")
    active = store.active()
    if active["operation_id"] != original_id:
        raise p.PolicyError("P3_RECOVERY_NOT_ACTIVE")
    receipt = effective_receipt(store, original_id)
    _, original = store.load_approval(original_id)
    if receipt["outcome"] == "completed" and original["action"] in {"quarantine", "retire", "restore"}:
        store.publish_lineage(original["producer_run_id"], original["action"], original_id, receipt)
    store._write_active(None, None, None)
