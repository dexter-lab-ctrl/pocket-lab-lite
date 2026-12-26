"""General P3 operation admission and execution.

Producer-specific observations are supplied by a trusted execution authority.
Only the isolated qualification producer is registered; historical producers
remain read-only until P4 supplies complete authority.
"""
from __future__ import annotations

from contextlib import ExitStack, nullcontext
import os
from pathlib import Path

import dev_storage_archive as archive
import dev_storage_tree as tree
import dev_storage_capacity as capacity
import dev_storage_provider as providers
import dev_storage_recovery as recovery
import dev_storage_dependency_authority as dependencies
import dev_storage_policy as p
import dev_storage_profiles as profiles
from dev_storage_authority import (registered_authority, initialize_qualification, reject_tracked,
                                   run_id, PRODUCER, EFFECTS)
from dev_storage_fs import (identity, open_member, rename_noreplace, same_mount)
from dev_storage_planning import (MUTATIONS, admit_plan, authority_binding, check_id, make_plan,
                                  now_utc, plan_restore_target, restore_target, PLAN_VERSION)
from dev_storage_receipts import (DOMAIN, atomic_record, exists, lock, open_store, reason, record)



def eligible(decision, action):
    """P2 has no archive-review enum. Retain/review is eligible for archive
    consideration only with complete protection evidence and producer capability.
    Never convert an archive candidate into retirement authorization.
    """
    reasons = set(decision["reason_codes"])
    if (decision["execution_authorization"] is not False or decision["ownership"] != "verified"
            or decision["record_type"] != "exact" or decision["sensitivity"] != "routine"
            or decision["missing_evidence"] or decision["reference_ids"]):
        return False
    disposable = (decision["protection"] == "disposable_candidate"
                  and decision["advisory_action"] == "potential_disposal_review"
                  and reasons <= {"RETENTION_REVIEW_DUE"} and decision["existence"] == "present")
    reviewed = (decision["protection"] == "retain" and decision["advisory_action"] == "review"
                and decision["retention"]["review_due"] and reasons <= {"RETENTION_REVIEW_DUE"}
                and decision["existence"] == "present")
    if action in {"quarantine", "retire"}:
        return disposable
    if action == "archive":
        return disposable or reviewed
    if action == "restore":
        # Caller separately establishes verified archive/quarantine lineage.
        return disposable or reviewed or (
            decision["existence"] == "absent" and decision["protection"] == "retain"
            and reasons <= {"ARTIFACT_ALREADY_ABSENT", "RETENTION_REVIEW_DUE"}
            and decision["retention"]["review_due"])
    return False


class Manager:
    def __init__(self, root, *, archive_root=None, provider="local", expected_mount=None, clock=now_utc, producer_id=PRODUCER, artifact_class=None):
        self.root = Path(root)
        self.archive_root = Path(archive_root) if archive_root else None
        self.provider = provider
        self.expected_mount = expected_mount
        self.clock = clock

        self.authority = registered_authority(self.root, producer_id, artifact_class=artifact_class)
        if producer_id != PRODUCER and provider != "local":
            raise p.PolicyError("P4_LOCAL_DESTINATION_REQUIRED")

    def _check_class(self, plan):
        if self.authority.producer_id != PRODUCER and profiles.plan_profile(plan) != self.authority.profile:
            raise p.PolicyError("P4_PLAN_ARTIFACT_CLASS_MISMATCH")

    def _action_scope(self, action):
        return (nullcontext() if self.authority.producer_id == PRODUCER
                else self.authority.operation(action))

    def _dependency_snapshot(self, owner, *, accounting=False):
        """Return the exact dependency projection bound to an admission."""
        if self.authority.producer_id == PRODUCER:
            return None
        try:
            status = (dependencies.target_status(self.root, owner, accounting=True) if accounting
                      else dependencies.target_status(self.root, owner))
        except p.PolicyError:
            return {"snapshot_digest": p.digest(["unavailable", p.digest(owner)]),
                    "reference_complete": False, "mutation_blocked": True,
                    "execution_authorization": False, "availability": "unavailable"}
        return {"snapshot_digest": status["snapshot_digest"],
                "reference_complete": status["reference_complete"],
                "mutation_blocked": status["mutation_blocked"],
                "execution_authorization": False, "availability": "available"}

    def _dependency_reasons(self, owner, *, status=None):
        """Project current dependency facts into P3 without granting authority."""
        if self.authority.producer_id == PRODUCER:
            return []
        status = status if status is not None else self._dependency_snapshot(owner)
        if status.get("availability") == "unavailable":
            return ["P4_REFERENCE_DEPENDENCY_UNAVAILABLE"]
        reasons = []
        if not status["reference_complete"]:
            reasons.append("P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE")
        if status["mutation_blocked"]:
            reasons.append("P4_REFERENCE_DEPENDENCY_MUTATION_BLOCKED")
        return sorted(set(reasons))

    def _qualification_fault(self, phase):
        """Inject one bounded interruption only in an explicit case runner.

        This hook exists to qualify the existing recovery path at a durable
        P3 checkpoint.  It is unavailable to normal or operational roots and
        is never enabled by a lifecycle caller implicitly.
        """
        fault = os.environ.get("POCKETLAB_P4_QUALIFICATION_FAULT")
        if fault is None:
            return
        if (fault != "interrupt-after-executing" or phase != "after-executing"
                or not self.root.name.startswith("pocketlab-p4-qualification-")
                or not os.environ.get("POCKETLAB_P4_REAL_CASE")
                or not os.environ.get("POCKETLAB_P4_CASE_ID")):
            raise p.PolicyError("P4_QUALIFICATION_FAULT_SCOPE_INVALID")
        raise KeyboardInterrupt

    def _read_coordinate(self, stack, store, action, *, run=None, reference=None):
        stack.enter_context(self._action_scope(action))
        stack.enter_context(lock(store.domain, shared=True))
        if action == "recover":
            self._recovery_scope(stack, store, run, reference)
        self.authority.coordinate(stack, store, run=run, shared=True)

    def _authority(self, store):
        return self.authority.admit(store)

    def _recovery_scope(self, stack, store, run, original_id):
        if self.authority.producer_id != PRODUCER:
            stack.enter_context(self.authority.recovering(store, original_id, run))

    def _owner(self, store, run):
        return self.authority.owner(store, run)

    def _known_member(self, owner):
        return self.authority.members(owner)

    def _source(self, *args, **kwargs):
        return self.authority.source(*args, **kwargs)

    def _source_stable(self, *args, **kwargs):
        return self.authority.stable(*args, **kwargs)

    def _unresolved(self, store, run, *, exclude=None):
        # Single-flight durable fence; no lifetime history enumeration.
        store.require_clear(exclude=exclude)

    def _reference(self, store, ref, run, allowed):
        check_id(ref)
        receipt = store.read_effective_receipt(ref)
        _, plan = store.load_approval(ref)
        if (receipt is None or receipt["outcome"] != "completed" or receipt["verification"] != "verified"
                or receipt["recovery_required"] or receipt["action"] not in allowed
                or receipt["effects"] != [EFFECTS[receipt["action"]]]
                or plan["producer_id"] != self.authority.producer_id or plan["producer_run_id"] != run):
            raise p.PolicyError("P3_REFERENCE_NOT_VERIFIED")
        self._check_class(plan)
        return receipt, plan

    def _archive_reference(self, stack, store, owner, ref, *, mutate, at=None):
        receipt, previous = self._reference(store, ref, owner["run_id"], {"archive"})
        if not receipt["archive_digest"]:
            raise p.PolicyError("P3_ARCHIVE_REFERENCE_MISSING")
        fd, dest_id = self._provider(stack, store, mutate=mutate, at=at)
        if previous["destination"] != {"provider": self.provider, "identity": dest_id, "reference": None}:
            raise p.PolicyError("P3_DESTINATION_CHANGED")
        manifest = archive.verify_bundle(fd, archive.bundle_name(ref), plan=previous,
                    expected_member=self._known_member(owner), expected_archive_digest=receipt["archive_digest"])
        return {"fd": fd, "identity": dest_id, "plan": previous, "receipt": receipt, "manifest": manifest}

    def _provider(self, stack, store, *, mutate, at=None):
        fd, dest_id = stack.enter_context(providers.provider(store, self.archive_root, self.root,
                    self.provider, self.expected_mount, mutate=mutate, at=at, qualification=self.authority.producer_id == PRODUCER))
        reject_tracked(self.archive_root)
        if self.authority.producer_id != PRODUCER:
            archive.assert_disjoint_local(fd, self.archive_root, store.root, self.root)
        return fd, dest_id

    def _exact_virtual_allocation(self):
        """Return whether the already-reviewed Q8-003 mount is in scope."""
        if self.authority.producer_id != PRODUCER:
            return False
        from dev_storage_allocation import allocation_binding_active
        return allocation_binding_active()

    def _destination(self, stack, store, name, *, mutate):
        # Lock order: domain, namespace, artifact(s), external archive provider,
        # quarantine, restores. No internal directory may alias another scope.
        if name not in {"quarantine", "restores"}:
            raise p.PolicyError("P4_DESTINATION_SCOPE_INVALID")
        fd = stack.enter_context(store.directory(name))
        same_mount(fd, store.domain)
        stack.enter_context(lock(fd, shared=not mutate))
        with store.directory(name) as current:
            if identity(current) != identity(fd):
                raise p.PolicyError("P3_DESTINATION_CHANGED")
        return fd

    def _policy(self, owner, source, at):
        config = p.load_json(p.CONTRACT / "policy.json")
        registry = p.load_json(p.CONTRACT / "producer-registry.json")
        row, references = self.authority.facts(owner, source, at)
        facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": [row],
                 "references": references, "capacity": {"physical_host": None, "guest": capacity.observation(source["parent"], at, "linux-filesystem"), "nas": None},
                 "inventory_complete": False, "operation": {"kind": "routine", "estimated_peak_bytes": None}}
        report = p.evaluate(config, registry, facts, at)
        decision = report["decisions"][0]
        if (report["execution_authorization"] is not False or decision["execution_authorization"] is not False):
            raise p.PolicyError("P3_P2_INVARIANT")
        # Remove only volatile observation time and age-in-days. Due/disposition,
        # protection, reference evidence, allocation and all reasons stay bound.
        material = {**decision, "measurement": {k: v for k, v in decision["measurement"].items() if k != "observed_at"},
                    "retention": {k: v for k, v in decision["retention"].items() if k != "age_days"}}
        return config, registry, report, decision, p.digest(material)

    def _prepare(self, stack, store, run, action, reference, *, at, created_at, mutate=False, exclude=None):
        if action not in self.authority.capabilities:
            raise p.PolicyError("P3_ACTION_UNSUPPORTED")
        if action == "recover":
            owner = self._owner(store, run)
            dependency_snapshot = self._dependency_snapshot(owner)
            return recovery.prepare(self, stack, store, run, reference, at=at,
                                    created_at=created_at, mutate=mutate,
                                    additional_reasons=self._dependency_reasons(owner, status=dependency_snapshot))
        if action not in MUTATIONS or action not in self.authority.capabilities:
            raise p.PolicyError("P3_ACTION_UNSUPPORTED")
        owner = self._owner(store, run)
        if profiles.owner_profile(self.authority.producer_id, owner) != profiles.active():
            raise p.PolicyError("P4_PROFILE_AUTHORITY_CHANGED")
        self._unresolved(store, run, exclude=exclude)
        dependency_snapshot = self._dependency_snapshot(owner)
        reasons = self._dependency_reasons(owner, status=dependency_snapshot)
        # Retirement always acts on the previously quarantined exact file;
        # restore does not overwrite the original or restart a producer.
        source = self._source(stack, store, owner, quarantine=(action == "retire"),
                              allow_absent=(action == "restore"))
        config, registry, report, decision, decision_digest = self._policy(owner, source, at)
        candidate = eligible(decision, action)
        from dev_storage_qualification_authority import permits_copy_only
        candidate = candidate or permits_copy_only(decision, action)
        if not candidate:
            reasons.extend(decision["reason_codes"])
            reasons.append("P3_P2_REVIEW_NOT_ELIGIBLE")
        source_identity = p.digest(owner)
        source_fingerprint = source["fingerprint"]
        dest, dest_fd, archive_ref = None, None, None
        member = self._known_member(owner)
        members = member if isinstance(member, list) else [{**member, "type": "file"}]
        peak = tree.validate_members(members) + len(members) * 4096 + 1024 * 1024
        if action == "archive":
            if reference is not None:
                raise p.PolicyError("P3_REFERENCE_UNEXPECTED")
            dest_fd, dest_id = self._provider(stack, store, mutate=mutate, at=at)
            dest = {"provider": self.provider, "identity": dest_id, "reference": None}
        elif action == "quarantine":
            if reference is not None:
                raise p.PolicyError("P3_REFERENCE_UNEXPECTED")
            dest_fd = self._destination(stack, store, "quarantine", mutate=mutate)
            same_mount(dest_fd, source["parent"])
            dest = {"provider": "quarantine", "identity": p.digest(identity(dest_fd)), "reference": None}
            if exists(dest_fd, run + ".payload"):
                reasons.append("P3_DESTINATION_CONFLICT")
        elif action == "retire":
            if not reference:
                raise p.PolicyError("P3_ARCHIVE_REFERENCE_REQUIRED")
            archive_ref = self._archive_reference(stack, store, owner, reference, mutate=mutate, at=at)
            quarantine = self._destination(stack, store, "quarantine", mutate=mutate)
            if identity(quarantine) != identity(source["parent"]):
                raise p.PolicyError("P3_SOURCE_PARENT_CHANGED")
            self._source_stable(store, owner, source)
            # Require exactly one completed quarantine matching the live inode
            # and bytes. A mere file in quarantine is not provenance.
            lineage = store.lineage(run, "quarantine", producer=self.authority.producer_id, profile=profiles.active())
            if (lineage is None or lineage[1]["source_after"] != source_fingerprint
                    or lineage[1]["source_before"] != archive_ref["plan"]["source"]["fingerprint"]):
                raise p.PolicyError("P3_QUARANTINE_REFERENCE_REQUIRED")
            if self.authority.producer_id == "developer-tool-cache":
                from dev_storage_cache_authority import GRACE
                if p.instant(at) < p.instant(lineage[1]["recorded_at"]) + GRACE:
                    raise p.PolicyError("P4_CACHE_QUARANTINE_GRACE_REQUIRED")
            source_identity = p.digest([source_identity, lineage[0], p.digest(archive_ref["receipt"])])
            dest = {"provider": self.provider, "identity": archive_ref["identity"], "reference": reference}
        elif action == "restore":
            if not reference:
                raise p.PolicyError("P3_RESTORE_REFERENCE_REQUIRED")
            receipt, prior = self._reference(store, reference, run, {"archive", "quarantine"})
            if prior["action"] == "archive":
                archive_ref = self._archive_reference(stack, store, owner, reference, mutate=mutate, at=at)
                restore_fingerprint = p.digest([archive_ref["identity"], archive_ref["manifest"], receipt])
            else:
                quarantine = self._destination(stack, store, "quarantine", mutate=False)
                quarantined = self._source(stack, store, owner, quarantine=True)
                if identity(quarantined["parent"]) != identity(quarantine):
                    raise p.PolicyError("P3_SOURCE_PARENT_CHANGED")
                if quarantined["fingerprint"] != receipt["source_after"]:
                    raise p.PolicyError("P3_QUARANTINE_CHANGED")
                restore_fingerprint = quarantined["fingerprint"]
                archive_ref = {"quarantined": quarantined, "receipt": receipt, "plan": prior}
            if source["fd"] is None:
                # Absence must be explained by an immutable completed move or
                # retirement, not merely by a missing path.
                lineage = store.lineage(run, "quarantine", producer=self.authority.producer_id, profile=profiles.active())
                if lineage is None:
                    raise p.PolicyError("P3_ABSENCE_LINEAGE_REQUIRED")
                source_identity = p.digest([source_identity, lineage[0]])
            source_identity = p.digest([source_identity, p.digest(receipt), source_fingerprint])
            source_fingerprint = restore_fingerprint
            dest_fd = self._destination(stack, store, "restores", mutate=mutate)
            dest = {"provider": "restore", "identity": p.digest(identity(dest_fd)), "reference": reference}
            target = restore_target(self.authority.producer_id, run,
                                    version=PLAN_VERSION.replace("/v1", "/v3") if self.authority.producer_id != PRODUCER else PLAN_VERSION, profile=profiles.active())
            if exists(dest_fd, target):
                reasons.append("P3_DESTINATION_CONFLICT")
        exact_virtual = self._exact_virtual_allocation()
        req = capacity.requirements(
            config, action, peak if action in {"archive", "restore"} else 0,
            self.authority.producer_id == PRODUCER,
            exact_virtual_allocation=exact_virtual)
        resource = capacity.observe(source["parent"], dest_fd, at, req, provider=self.provider if action == "archive" else "local")
        if mutate:
            capacity.admit(resource, at=at)
            if action in {"archive", "restore"}:
                archive.require_capacity(
                    dest_fd, peak, config,
                    reserve_bytes=req["destination_required_bytes"],
                    inode_min_free_percent=req["inode_min_free_percent"])
        details = {"members": members, "member_digest": p.digest(members),
                   "source_root": p.digest(identity(source["fd"])) if source["fd"] is not None else None,
                   "format": tree.format_for(members) if action == "archive" else None,
                   "sensitivity": decision["sensitivity"], "capacity": req, "recovery": None}
        selected = profiles.owner_profile(self.authority.producer_id, owner)
        if selected != profiles.active():
            raise p.PolicyError("P4_PROFILE_AUTHORITY_CHANGED")
        if selected is not None:
            details["profile"] = profiles.select(self.authority.producer_id, members, selected)
        if self.authority.producer_id != PRODUCER:
            details["authority"] = authority_binding(self.authority.producer_id, run, owner["activation"], profile=selected)
        # Source fingerprints and destination identity bind the exact plan;
        # the immutable P2 material projection is separately re-evaluated.
        plan = make_plan(artifact=decision, source={"identity": source_identity, "fingerprint": source_fingerprint},
            metadata=self.authority.metadata(owner),
            observation_id=p.digest([source_identity, source_fingerprint, decision_digest,
                                     dest, dependency_snapshot]),
            policy_digest=report["policy_digest"], registry_digest=p.digest(registry),
            decision_digest=decision_digest, action=action, destination=dest, created_at=created_at,
            reasons=reasons, details=details, estimate={"current_allocation": source["allocated"],
                "candidate_allocation": source["allocated"] if candidate else None,
                "archive_bytes": peak if action == "archive" else None, "temporary_bytes": peak if action in {"archive", "restore"} else None,
                "retirement_effect": None, "guaranteed_savings": None})
        return plan, {"owner": owner, "source": source, "destination_fd": dest_fd,
                      "archive_reference": archive_ref, "member": member, "config": config, "capacity": resource,
                      "decision": decision}

    def accounting_observation(self, run, *, at=None, deadline):
        """Exact read-only classification, independent of retention/destination.

        No activation, synthetic qualification context, archive plan, capacity
        reservation or lifecycle effect is created by this observation.
        Dependency facts feed P2 before it decides, rather than overriding
        a P2 protection result after the fact.
        """
        from dev_storage_observation import budget, tick
        from dev_storage_qualification_authority import current
        if self.authority.producer_id == PRODUCER or current() is not None:
            raise p.PolicyError("P5_EXACT_ACCOUNTING_UNSUPPORTED")
        at = at or self.clock()
        with budget(deadline), open_store(self.root) as store, ExitStack() as stack:
            stack.enter_context(lock(store.domain, shared=True))
            store.require_clear()
            owner = self.authority.accounting_owner(stack, store, run, at=at)
            profile = profiles.owner_profile(self.authority.producer_id, owner)
            if (owner["producer_id"] != self.authority.producer_id
                    or owner["run_id"] != run or profile != self.authority.profile
                    or profile != profiles.profile_for_class(
                        self.authority.producer_id, self.authority.artifact_class)
                    or owner.get("artifact_class", self.authority.artifact_class) != self.authority.artifact_class):
                raise p.PolicyError("P5_EXACT_ACCOUNTING_BINDING_CHANGED")
            stack.enter_context(profiles.scope(profile))
            source = self._source(stack, store, owner, allow_absent=False)
            tick()
            snapshot = source["snapshot"]
            profiles.select(self.authority.producer_id, snapshot["members"], profile)
            raw, references = self.authority.facts(owner, source, at)
            if (raw["producer_id"] != owner["producer_id"] or raw["producer_run_id"] != run
                    or raw["logical_path"] != source["path"] or raw["ownership"] != "verified"
                    or raw["measurement"]["allocation_identity"] != p.digest(identity(source["fd"]))
                    or raw["measurement"]["allocated_bytes"] != source["allocated"]):
                raise p.PolicyError("P5_EXACT_ACCOUNTING_BINDING_CHANGED")
            # A missing/unavailable dependency graph can never turn partial
            # reference evidence into managed working storage.
            dependency = self._dependency_snapshot(owner, accounting=True)
            if not dependency["reference_complete"]:
                raw["reference_complete"] = False
                raw["signals"]["reference_incomplete"] = True
            if dependency["mutation_blocked"]:
                raw["signals"]["reference_incomplete"] = True
            raw["evidence_refs"] = sorted(set(raw["evidence_refs"] + [dependency["snapshot_digest"]]))
            policy = p.load_json(p.CONTRACT / "policy.json")
            registry = p.load_json(p.CONTRACT / "producer-registry.json")
            facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1",
                     "artifacts": [raw], "references": references, "inventory_complete": False,
                     "capacity": {"physical_host": None, "guest": None, "nas": None},
                     "operation": {"kind": "routine", "estimated_peak_bytes": None}}
            result = p.evaluate(policy, registry, facts, at)["decisions"][0]
            allocations = []
            root_member = snapshot["members"][0]["name"]
            if (root_member != self.authority.original_name(owner)
                    or set(snapshot["identities"]) != {member["name"] for member in snapshot["members"]}
                    or snapshot["identities"][root_member]["identity"] != identity(source["fd"])):
                raise p.PolicyError("P5_ALLOCATION_PROOF_INVALID")
            for member, item in snapshot["identities"].items():
                tick()
                st = item["stat"]
                if member == root_member:
                    path = source["path"]
                elif member.startswith(root_member + "/"):
                    path = source["path"] + member[len(root_member):]
                else:
                    raise p.PolicyError("P5_ALLOCATION_PROOF_INVALID")
                if not p.safe_path(path):
                    raise p.PolicyError("P5_ALLOCATION_PROOF_INVALID")
                allocations.append([p.digest(item["identity"]), st[-1] * 512, path])
            if (len({item[0] for item in allocations}) != len(allocations)
                    or sum(item[1] for item in allocations) != source["allocated"]
                    or result["execution_authorization"] is not False):
                raise p.PolicyError("P5_ALLOCATION_PROOF_INVALID")
            return result, allocations

    def review_plan(self, run, action, *, reference=None, at=None):
        """One read-only exact snapshot for P5 proposal and accounting."""
        at = at or self.clock()
        if action != "archive" or self.authority.producer_id == PRODUCER:
            raise p.PolicyError("P5_EXACT_REVIEW_UNSUPPORTED")
        with open_store(self.root) as store, ExitStack() as stack:
            self._read_coordinate(stack, store, action, run=run, reference=reference)
            stack.enter_context(profiles.scope(profiles.owner_profile(self.authority.producer_id, self._owner(store, run))))
            plan, context = self._prepare(stack, store, run, action, reference, at=at, created_at=at)
            return plan, context["capacity"], context["decision"]

    def capacity_explanation(self, run, action, *, reference=None, at=None):
        at = at or self.clock()
        with open_store(self.root) as store, ExitStack() as stack:
            self._read_coordinate(stack, store, action, run=run, reference=reference)
            stack.enter_context(profiles.scope(profiles.owner_profile(self.authority.producer_id, self._owner(store, run))))
            plan, context = self._prepare(stack, store, run, action, reference, at=at, created_at=at)
            return {"plan_id": plan["plan_id"], "capacity": context["capacity"],
                    "execution_authorization": False}

    def fixture_inventory(self, run, *, at=None, location="original"):
        at = at or self.clock()
        with open_store(self.root) as store, ExitStack() as stack:
            self._read_coordinate(stack, store, None, run=run)
            owner = self._owner(store, run)
            stack.enter_context(profiles.scope(profiles.owner_profile(self.authority.producer_id, owner)))
            if location not in {"original", "quarantine"}:
                raise p.PolicyError("P3_LOCATION_INVALID")
            source = self._source(stack, store, owner, quarantine=location == "quarantine", allow_absent=True)
            _, registry, report, decision, material = self._policy(owner, source, at)
            member = self._known_member(owner)
            members = member if isinstance(member, list) else [{**member, "type": "file"}]
            result = {"schema_version": "pocketlab-lite.dev-storage-inventory/v2",
                    "observation_id": p.digest([p.digest(owner), source["fingerprint"], material]),
                    "observed_at": p.utc(at), "selected_metadata": self.authority.metadata(owner),
                    "scope_notes": ["P3_SYNTHETIC_QUALIFICATION_ONLY" if self.authority.producer_id == PRODUCER else ("P4_SANITIZED_REPORT_TREE_ONLY" if self.authority.profile == profiles.TREE else "P4_MANAGED_PACKAGE_COPY_ONLY" if self.authority.profile == profiles.PACKAGE else "P4_COMPLETION_SUMMARY_ONLY")], "inventory_complete": False,
                    "registry_digest": p.digest(registry), "policy_digest": report["policy_digest"],
                    "decision_digest": p.digest(report), "decision": report, "measurements": {},
                    "execution_authorization": False,
                    "member_inventory": members if source["fd"] is not None else None,
                    "member_digest": p.digest(members) if source["fd"] is not None else None,
                    "source_root": p.digest(identity(source["fd"])) if source["fd"] is not None else None,
                    "authority": {"producer_id": self.authority.producer_id, "capabilities": sorted(self.authority.capabilities),
                                  "coordination": "producer-lock-required-at-apply"}}
            p.validate_schema("p3-inventory", result)
            return result

    def plan(self, run, action, *, reference=None, at=None, artifact_id=None):
        at = at or self.clock()
        with open_store(self.root) as store, ExitStack() as stack:
            self._read_coordinate(stack, store, action, run=run, reference=reference)
            stack.enter_context(profiles.scope(profiles.owner_profile(self.authority.producer_id, self._owner(store, run))))
            plan, _ = self._prepare(stack, store, run, action, reference, at=at, created_at=at)
            if artifact_id is not None and check_id(artifact_id) != plan["artifact_id"]:
                raise p.PolicyError("P3_ARTIFACT_NOT_SELECTED")
            return plan

    def _readmit(self, stack, store, plan, *, at, mutate=False):
        from dev_storage_qualification_authority import current as qualification_context, require_plan
        if qualification_context() is not None:
            require_plan(plan)
        self._check_class(plan)
        admit_plan(plan, at=at, expected=plan["plan_id"])
        if plan["producer_id"] != self.authority.producer_id or plan["action"] not in MUTATIONS or plan["reasons"]:
            raise p.PolicyError("P3_PLAN_BLOCKED")
        reference = plan["destination"]["reference"] if plan["destination"] else None
        stack.enter_context(self._action_scope(plan["action"]))
        if plan["action"] == "recover":
            self._recovery_scope(stack, store, plan["producer_run_id"], reference)
        self._authority(store)
        self.authority.coordinate(stack, store, run=plan["producer_run_id"], shared=not mutate)
        current, context = self._prepare(stack, store, plan["producer_run_id"], plan["action"], reference,
                       at=at, created_at=plan["created_at"], mutate=mutate, exclude=plan["plan_id"])
        if current != plan:
            raise p.PolicyError("P3_REVALIDATION_CHANGED")
        if plan["action"] == "archive":
            fd = context["destination_fd"]
            if exists(fd, archive.bundle_name(plan["plan_id"])) or exists(fd, ".partial-" + plan["plan_id"]):
                raise p.PolicyError("P3_DESTINATION_CONFLICT")
        return context

    def approve(self, plan, *, digest, intent):
        at = self.clock()
        self._check_class(plan)
        admit_plan(plan, at=at, expected=digest)
        from dev_storage_qualification_authority import current as qualification_context, require_plan
        if qualification_context() is not None:
            require_plan(plan)
        if plan["producer_id"] != self.authority.producer_id or plan["reasons"] or plan["action"] not in self.authority.capabilities:
            raise p.PolicyError("P3_PLAN_BLOCKED")
        with profiles.scope(profiles.plan_profile(plan)), open_store(self.root) as store, lock(store.domain), ExitStack() as stack:
            self._readmit(stack, store, plan, at=at)
            return store.issue_approval(plan, at, intent)

    def revalidate_policy_identity(self, store, plan, approval_id):
        admit_plan(plan, at=self.clock(), expected=plan["plan_id"])
        store.load_approval(plan["plan_id"], at=self.clock(), approval_id=approval_id)
        config = p.load_json(p.CONTRACT / "policy.json")
        registry = p.load_json(p.CONTRACT / "producer-registry.json")
        if p.digest({"policy": config, "registry": registry}) != plan["policy_digest"] or p.digest(registry) != plan["registry_digest"]:
            raise p.PolicyError("P3_REVALIDATION_CHANGED")
        self.authority.admit(store)

    def _effect(self, store, plan, context, *, at):
        action, oid, run = plan["action"], plan["plan_id"], plan["producer_run_id"]
        owner, source, dest = context["owner"], context["source"], context["destination_fd"]
        reference, member = context["archive_reference"], context["member"]

        def stable():
            admit_plan(plan, at=self.clock(), expected=oid)
            if context.get("approval_id"):
                store.load_approval(oid, at=self.clock(), approval_id=context["approval_id"])
            _, registry, report, _, material = self._policy(owner, source, self.clock())
            if (p.digest(registry) != plan["registry_digest"] or report["policy_digest"] != plan["policy_digest"]
                    or material != plan["decision_digest"]):
                raise p.PolicyError("P3_REVALIDATION_CHANGED")
            self._source_stable(store, owner, source)
            if action == "archive":
                archive.provider_stable(dest, self.archive_root, plan["destination"]["identity"])
            elif reference and "fd" in reference:
                archive.provider_stable(reference["fd"], self.archive_root, reference["identity"])
            elif reference and "quarantined" in reference:
                self._source_stable(store, owner, reference["quarantined"])
            if self.authority.producer_id != PRODUCER:
                provider_fd = dest if action == "archive" else (reference.get("fd") if reference else None)
                if provider_fd is not None:
                    archive.assert_disjoint_local(provider_fd, self.archive_root, store.root, self.root)
            if dest is not None and action in {"quarantine", "restore"}:
                with store.directory("quarantine" if action == "quarantine" else "restores") as check:
                    if identity(check) != identity(dest) or p.digest(identity(dest)) != plan["destination"]["identity"]:
                        raise p.PolicyError("P3_DESTINATION_CHANGED")

        def capacity_stable():
            now = self.clock()
            capacity.admit(capacity.observe(source["parent"], dest, now, plan["details"]["capacity"],
                           provider=self.provider if action == "archive" else "local"), at=now)
        stable()
        capacity_stable()
        if action == "archive":
            manifest = archive.publish(dest, source["fd"], plan=plan, member=member, at=at,
                                       revalidate=lambda: (stable(), capacity_stable()),
                                       checkpoint=context["checkpoint"])
            return source["fingerprint"], manifest["archive_digest"]
        if action == "quarantine":
            target = run + ".payload"
            same_mount(source["parent"], dest)
            reject_tracked(self.root / DOMAIN / "quarantine" / target)
            stable()
            rename_noreplace(source["parent"], source["name"], dest, target)
            os.fsync(source["parent"])
            os.fsync(dest)
            if exists(source["parent"], source["name"]):
                raise p.PolicyError("P3_SOURCE_REAPPEARED")
            with ExitStack() as stack:
                after = self._source(stack, store, owner, quarantine=True)
                if identity(after["fd"]) != identity(source["fd"]):
                    raise p.PolicyError("P3_QUARANTINE_CHANGED")
                return after["fingerprint"], None
        if action == "retire":
            # Full content verification followed by exact-object continuity
            # checks before each admitted member removal.
            bundle_name = archive.bundle_name(plan["destination"]["reference"])
            fmt = reference["plan"]["details"]["format"]
            proof = archive.bundle_snapshot(reference["fd"], bundle_name, fmt)
            archive.verify_bundle(reference["fd"], archive.bundle_name(plan["destination"]["reference"]),
                plan=reference["plan"], expected_member=member,
                expected_archive_digest=reference["receipt"]["archive_digest"])
            archive.assert_bundle_snapshot(reference["fd"], bundle_name, fmt, proof)
            reject_tracked(self.root / source["path"])
            stable()
            def before_member():
                self.revalidate_policy_identity(store, plan, context["approval_id"])
                if self._owner(store, run) != owner:
                    raise p.PolicyError("P3_FIXTURE_PROVENANCE_CHANGED")
                with store.directory("quarantine") as current:
                    if identity(current) != identity(source["parent"]):
                        raise p.PolicyError("P3_SOURCE_PARENT_CHANGED")
                archive.provider_stable(reference["fd"], self.archive_root, reference["identity"])
                archive.assert_bundle_snapshot(reference["fd"], bundle_name, fmt, proof)
            tree.retire(source["parent"], source["name"], source["fd"], source["snapshot"],
                        record_effect=context.get("record_retired", lambda _: None), before_member=before_member)
            if exists(source["parent"], source["name"]):
                raise p.PolicyError("P3_RETIREMENT_UNCERTAIN")
            return None, reference["receipt"]["archive_digest"]
        if action == "restore":
            target, staging = plan_restore_target(plan), ".partial-" + oid
            if exists(dest, target) or exists(dest, staging):
                raise p.PolicyError("P3_DESTINATION_CONFLICT")
            reject_tracked(self.root / DOMAIN / "restores" / target)
            stable()
            members = member if isinstance(member, list) else [{**member, "type": "file"}]
            with tree.staging(dest, staging, members) as out:
                context["checkpoint"]("stage", {"identity": p.digest(identity(out))})
                if "fd" in reference:
                    archive.verify_bundle(reference["fd"], archive.bundle_name(plan["destination"]["reference"]),
                        plan=reference["plan"], expected_member=member,
                        expected_archive_digest=reference["receipt"]["archive_digest"], restore_fd=out)
                else:
                    quarantined = reference["quarantined"]
                    self._source_stable(store, owner, quarantined)
                    tree.copy_tree(quarantined["fd"], out, members)
                    self._source_stable(store, owner, quarantined)
                os.fsync(out)
                if tree.observe(out, members[0]["name"])["members"] != members:
                    raise p.PolicyError("P3_RESTORE_VERIFICATION_FAILED")
                context["checkpoint"]("ready", {"identity": p.digest(identity(out)), "member_digest": p.digest(members)})
                stable()
                capacity_stable()
                with open_member(dest, staging, directory=members[0]["type"] == "directory", private=True) as current:
                    if identity(current) != identity(out) or tree.observe(current, members[0]["name"])["members"] != members:
                        raise p.PolicyError("P3_STAGE_CHANGED")
                    rename_noreplace(dest, staging, dest, target)
                os.fsync(dest)
                with open_member(dest, target, directory=members[0]["type"] == "directory", private=True) as published:
                    context["checkpoint"]("published", {"identity": p.digest(identity(published))})
                    snapshot = tree.observe(published, members[0]["name"])
                    if identity(out) != identity(published) or snapshot["members"] != members:
                        raise p.PolicyError("P3_RESTORE_VERIFICATION_FAILED")
                    return snapshot["fingerprint"], (
                        reference["receipt"]["archive_digest"] if "fd" in reference else None)
        raise p.PolicyError("P3_ACTION_UNSUPPORTED")

    def preview(self, plan, *, digest):
        at = self.clock()
        self._check_class(plan)
        admit_plan(plan, at=at, expected=digest)
        if plan["reasons"]:
            return {"plan_id": plan["plan_id"], "status": "blocked", "reason_codes": plan["reasons"],
                    "execution_authorization": False}
        with profiles.scope(profiles.plan_profile(plan)), open_store(self.root) as store, ExitStack() as stack:
            stack.enter_context(lock(store.domain, shared=True))
            self._readmit(stack, store, plan, at=at)
        return {"plan_id": plan["plan_id"], "status": "review_only", "execution_authorization": False,
                "approval_required": True}

    def apply(self, plan, *, digest, approval_id):
        check_id(approval_id)
        self._check_class(plan)
        admit_plan(plan, expected=digest)
        from dev_storage_qualification_authority import current as qualification_context, require_plan
        if qualification_context() is not None:
            require_plan(plan)
        if plan["producer_id"] != self.authority.producer_id or plan["reasons"] or plan["action"] not in self.authority.capabilities:
            raise p.PolicyError("P3_PLAN_BLOCKED")
        oid = plan["plan_id"]
        from dev_storage_reservation import lifecycle_guard
        with lifecycle_guard(self.root, operation_id=oid), self._action_scope(plan["action"]), profiles.scope(profiles.plan_profile(plan)), open_store(self.root) as store, lock(store.domain):
            approval, approved_plan = store.load_approval(oid, approval_id=approval_id)
            if approved_plan != plan:
                raise p.PolicyError("P3_APPROVAL_BINDING_INVALID")
            if plan["action"] == "recover":
                try:
                    return recovery.apply(self, store, plan, approval)
                except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
                    original_id = plan["details"]["recovery"]["original_id"]
                    try:
                        with store.operation(original_id) as journal:
                            intent = "recovery-intent-" + oid + ".json"
                            failure = "recovery-failure-" + oid + ".json"
                            if exists(journal, intent) and not exists(journal, "recovery.json") and not exists(journal, failure):
                                atomic_record(journal, failure, store.seal({"original_id": original_id,
                                    "recovery_id": oid, "approval_id": approval["approval_id"],
                                    "reason": reason(exc), "recorded_at": self.clock()}))
                    except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt):
                        pass
                    return {"operation_id": oid, "original_operation_id": original_id, "outcome": "recovery_required",
                            "reason_codes": [reason(exc)], "recovery_required": True}
            if store.operation_exists(oid):
                receipt = store.read_effective_receipt(oid)
                if receipt is not None:
                    if store.active()["operation_id"] == oid and not receipt["recovery_required"]:
                        return {"operation_id": oid, "outcome": "recovery_required",
                                "reason_codes": ["P3_INDEX_FINALIZATION_PENDING"], "recovery_required": True}
                    return receipt  # immutable outcome; no repeat mutation
                return {"operation_id": oid, "outcome": "recovery_required",
                        "reason_codes": ["P3_FINAL_RECEIPT_MISSING"], "recovery_required": True}
            self._authority(store)
            at = self.clock()
            store.load_approval(oid, at=at, approval_id=approval_id)
            store.begin(plan, approval)
            with store.operation(oid, create=True) as journal:
                store.state(journal, plan, approval, "approved", at)
                store.state(journal, plan, approval, "revalidating", at)
                executing, effects, after, archive_digest = False, [], None, None
                before = plan["source"]["fingerprint"]
                try:
                    with ExitStack() as stack:
                        context = self._readmit(stack, store, plan, at=self.clock(), mutate=True)
                        # Re-admit again after all resource/destination locks.
                        store.load_approval(oid, at=self.clock(), approval_id=approval_id)
                        context["approval_id"] = approval_id
                        def checkpoint(phase, data):
                            recovery.checkpoint(store, journal, plan, approval, phase, data)
                        context["checkpoint"] = checkpoint
                        checkpoint("admitted", {"owner_digest": p.digest(context["owner"]),
                            "source": context["source"]["snapshot"],
                            "source_parent": p.digest(identity(context["source"]["parent"])),
                            "source_fingerprint": plan["source"]["fingerprint"], "destination": plan["destination"]})
                        atomic_record(journal, "capacity.json", context["capacity"], schema="p3-capacity-observation")
                        store.state(journal, plan, approval, "executing", self.clock())
                        executing = True
                        self._qualification_fault("after-executing")
                        context["record_retired"] = lambda member_id: atomic_record(journal, "removed-" + member_id + ".json", store.seal({"member_id": member_id, "operation_id": oid}))
                        after, archive_digest = self._effect(store, plan, context, at=self.clock())
                        post_at = self.clock()
                        post = capacity.observe(context["source"]["parent"], context["destination_fd"], post_at,
                            plan["details"]["capacity"], provider=self.provider if plan["action"] == "archive" else "local")
                        p.validate_schema("p3-capacity-observation", post)
                        checkpoint("capacity_after", post)
                        checkpoint("effect", {"source_after": after, "archive_digest": archive_digest})
                        effects = [EFFECTS[plan["action"]]]
                        stage = {"archive": "archive_verified", "quarantine": "quarantined"}.get(plan["action"], "completed")
                        store.state(journal, plan, approval, stage, self.clock(), effects=effects)
                        receipt = store.receipt(journal, plan, approval, "completed", self.clock(),
                            effects=effects, before=before, after=after, archive_digest=archive_digest, verified=True)
                        try:
                            store.finish(plan, approval, receipt)
                        except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt):
                            return {"operation_id": oid, "outcome": "recovery_required",
                                    "reason_codes": ["P3_INDEX_FINALIZATION_PENDING"], "recovery_required": True}
                        return receipt
                except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
                    code = reason(exc)
                    if exists(journal, "receipt.json"):
                        return {"operation_id": oid, "outcome": "recovery_required", "reason_codes": ["P3_RECEIPT_PUBLICATION_UNCERTAIN", code], "recovery_required": True}
                    outcome = ("interrupted" if isinstance(exc, KeyboardInterrupt) else "recovery_required") if executing else "blocked"
                    try:
                        store.state(journal, plan, approval, outcome, self.clock(), effects=effects, reasons=[code])
                        receipt = store.receipt(journal, plan, approval, outcome, self.clock(), effects=effects,
                            reasons=[code], before=before, after=after, archive_digest=archive_digest)
                        store.finish(plan, approval, receipt)
                        return receipt
                    except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt):
                        return {"operation_id": oid, "outcome": "recovery_required",
                                "reason_codes": ["P3_RECEIPT_PUBLICATION_UNCERTAIN", code],
                                "effects": effects, "recovery_required": True}

    def history(self, **kwargs):
        with ExitStack() as stack:
            try:
                store = stack.enter_context(open_store(self.root))
            except FileNotFoundError:
                return {"records": [], "next_cursor": None, "ordering": "operation_id_ascending",
                        "execution_authorization": False}
            return store.history(**kwargs)

    def reconcile(self, operation_id, *, selected_run=None):
        oid = check_id(operation_id)
        with open_store(self.root) as store, ExitStack() as profile_stack:
            if self.authority.producer_id != PRODUCER:
                profile_stack.enter_context(lock(store.domain))
            approval, plan = store.load_approval(oid)
            self._check_class(plan)
            if plan["producer_id"] != self.authority.producer_id:
                raise p.PolicyError("P4_PLAN_PRODUCER_MISMATCH")
            if selected_run is not None and selected_run != plan["producer_run_id"]:
                raise p.PolicyError("P4_PLAN_RUN_MISMATCH")
            profile_stack.enter_context(profiles.scope(profiles.plan_profile(plan)))
            profile_stack.enter_context(self._action_scope(plan["action"]))
            if plan["action"] == "recover":
                original_id = plan["details"]["recovery"]["original_id"]
                linked = recovery.linked_record(store, original_id) if store.operation_exists(original_id) else None
                return {"operation_id": oid, "original_operation_id": original_id, "plan": plan,
                        "approval": approval, "linked_recovery": linked if linked and linked["recovery_id"] == oid else None,
                        "execution_authorization": False}
            evidence_uncertain = False
            effective, linked = None, None
            try:
                receipt = store.read_receipt(oid)
                effective = store.read_effective_receipt(oid)
                linked = recovery.linked_record(store, oid)
                states = store.journal(oid)
            except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                receipt, states, evidence_uncertain = None, [], True
            run = run_id(plan["producer_run_id"])
            observed = {}
            try:
                if self.authority.producer_id != PRODUCER and store.active()["operation_id"] == oid:
                    self._recovery_scope(profile_stack, store, run, oid)
                if self.authority.producer_id != PRODUCER:
                    self.authority.coordinate(profile_stack, store, run=run, shared=True)
                owner = self._owner(store, run)
            except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                # No active capability is needed to inspect immutable evidence.
                active_pending = store.active()["operation_id"] == oid
                return {"operation_id": oid, "plan": plan, "approval": approval,
                        "journal": states, "receipt": receipt, "effective_receipt": effective,
                        "linked_recovery": linked, "observed": {},
                        "outcome": effective["outcome"] if effective and not active_pending and not evidence_uncertain else "recovery_required",
                        "recovery_required": effective is None or effective["recovery_required"] or active_pending or evidence_uncertain,
                        "evidence_uncertain": evidence_uncertain,
                        "recovery_actions": ["owner_review", "preserve_partial_evidence"],
                        "observation_reason": "P4_SOURCE_AUTHORITY_UNAVAILABLE",
                        "execution_authorization": False}
            member = self._known_member(owner)
            members = member if isinstance(member, list) else [{**member, "type": "file"}]
            def presence(fd, name, *, payload=False):
                try:
                    if not exists(fd, name):
                        return "absent"
                    if payload:
                        with open_member(fd, name, directory=members[0]["type"] == "directory", private=True) as member_fd:
                            return "verified-present" if tree.observe(member_fd, members[0]["name"])["members"] == members else "unknown"
                    return "present"
                except (OSError, p.PolicyError):
                    return "unknown"
            if self.authority.producer_id != PRODUCER:
                try:
                    with ExitStack() as stack:
                        self._source(stack, store, owner)
                    observed["original"] = "verified-present"
                except (OSError, p.PolicyError):
                    observed["original"] = "unknown"
            for key, directory, name in (
                ("original", "fixtures/" + run, self.authority.original_name(owner)),
                ("quarantine", "quarantine", run + ".payload"),
                ("restore", "restores", plan_restore_target(plan)),
                ("restore_partial", "restores", ".partial-" + oid)):
                if key == "original" and self.authority.producer_id != PRODUCER:
                    continue
                try:
                    with store.directory(directory) as fd:
                        observed[key] = presence(fd, name, payload=key != "restore_partial")
                except (OSError, p.PolicyError):
                    observed[key] = "unknown"
            if plan["action"] in {"archive", "retire", "restore"} and self.archive_root:
                reference = oid if plan["action"] == "archive" else plan["destination"]["reference"]
                if reference:
                    try:
                        with providers.provider(store, self.archive_root, self.root, self.provider, self.expected_mount,
                                                at=self.clock()) as (fd, dest_id):
                            observed["archive"] = presence(fd, archive.bundle_name(reference))
                            observed["archive_partial"] = presence(fd, ".partial-" + reference)
                            expected_plan = plan if plan["action"] == "archive" else store.load_approval(reference)[1]
                            if expected_plan["action"] == "archive" and observed["archive"] == "present":
                                owner = self._owner(store, run)
                                if expected_plan["destination"]["identity"] != dest_id:
                                    raise p.PolicyError("P3_DESTINATION_CHANGED")
                                prior = receipt if plan["action"] == "archive" else store.read_receipt(reference)
                                archive.verify_bundle(fd, archive.bundle_name(reference), plan=expected_plan,
                                    expected_member=self._known_member(owner),
                                    expected_archive_digest=prior["archive_digest"] if prior else None)
                                observed["archive_verification"] = ("verified" if prior and prior["archive_digest"]
                                                                    else "verified_without_final_receipt")
                    except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                        observed["archive_verification"] = "unknown"
            # P4 producer effects require a second, read-only observation
            # boundary. The producer authority and P3 receipt remain the
            # execution authorities; this observer cannot approve or mutate.
            if (self.authority.producer_id != PRODUCER and receipt is not None
                    and receipt["outcome"] == "completed"):
                from dev_storage_lifecycle_effects import observe as observe_effect
                try:
                    observed["effect_observation"] = observe_effect(
                        self.root, plan, receipt, archive_root=self.archive_root)
                    if observed["effect_observation"]["preservation_status"] != "verified":
                        evidence_uncertain = True
                except (OSError, p.PolicyError, ValueError, KeyError, TypeError) as exc:
                    observed["effect_observation"] = {
                        "state": "unknown",
                        "reason": str(exc) if isinstance(exc, p.PolicyError)
                        else "P4_EFFECT_OBSERVATION_UNAVAILABLE",
                        "execution_authorization": False,
                    }
                    evidence_uncertain = True
            actions = ["owner_review", "preserve_partial_evidence", "fresh_authorization_required"]
            active_pending = False
            try:
                active_pending = store.active()["operation_id"] == oid
                if active_pending:
                    with ExitStack() as stack:
                        recovery_owner = self._owner(store, run)
                        candidate, _ = recovery.prepare(self, stack, store, run, oid,
                                                       at=self.clock(), created_at=self.clock(),
                                                       additional_reasons=self._dependency_reasons(recovery_owner))
                        if not candidate["reasons"]:
                            actions = [candidate["details"]["recovery"]["disposition"]]
            except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                try:
                    store.active()
                except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                    evidence_uncertain = True
            # Presence is not completion. Do not claim rollback, remove partials,
            # write evidence, or repeat an irreversible action during reconciliation.
            return {"operation_id": oid, "plan": plan, "approval": approval,
                    "journal": states, "receipt": receipt, "observed": observed,
                    "effective_receipt": effective, "linked_recovery": linked,
                    "outcome": effective["outcome"] if effective and not active_pending and not evidence_uncertain else "recovery_required",
                    "recovery_required": effective is None or effective["recovery_required"] or active_pending or evidence_uncertain,
                    "evidence_uncertain": evidence_uncertain,
                    "recovery_actions": actions,
                    "execution_authorization": False}
