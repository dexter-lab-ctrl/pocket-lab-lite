#!/usr/bin/env python3
"""Execute one actual-producer lifecycle case through the existing P3 manager.

The module is intentionally a thin qualification adapter.  It does not own a
filesystem mutation primitive: publication is delegated to
``dev_storage_real_case`` and every lifecycle mutation is delegated to
``dev_storage_execution.Manager``.  The signed context must already exist and
is verified as test-only before either operation is admitted.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import re
import sys
import uuid

import dev_storage_lifecycle_effects as effects
import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_dependency_authority as dependencies
from dev_storage_execution import Manager
from dev_storage_real_case import (LANES, namespace_snapshot, namespaces_for,
                                   observe as publish_actual, preserved_artifacts,
                                   readback)
from dev_storage_receipts import (DOMAIN, atomic_record, initialize_domain,
                                  open_store, reason, record)
from dev_storage_fs import absolute_dir, relative_dir, require_private
from dev_storage_qualification_preflight import preflight
import dev_storage_recovery as recovery
import dev_storage_qualification_authority as qualification
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_fs import identity


_OPERATION_ID = re.compile(r"^[a-f0-9]{64}$")


def _ensure_qualification_directories(domain):
    """Add only the P3 support directories absent from a trusted domain.

    Repository evidence setup creates the common P3 journal with the
    non-qualification initializer.  Actual producer restore cases need the
    same private ``restores`` and ``quarantine`` directories as a fresh
    qualification domain.  This is a narrowly scoped forward extension, not
    adoption or repair of an unverified domain.
    """
    for name in ("quarantine", "restores"):
        try:
            os.mkdir(name, 0o700, dir_fd=domain)
            os.fsync(domain)
        except FileExistsError:
            with relative_dir(domain, name, private=True):
                pass


def initialize_case_lifecycle_domain(root, *, reuse=False):
    """Create the empty P3 domain required by an actual producer case.

    Actual-producer qualification workspaces are not synthetic P3 fixtures:
    the producer owns the artifact and its ``owner.json``.  The lifecycle
    authority still needs its private receipt domain, however, so it can
    issue exact plans, approvals and receipts.  Initialize that domain only
    once, without creating a fixture marker or payload, and never adopt an
    existing domain after an interrupted or ambiguous run.
    """
    root = Path(root)
    if (not root.is_absolute() or root.name.startswith(".")
            or root.name in {"", "."}
            or not root.name.startswith("pocketlab-p4-qualification-")):
        raise p.PolicyError("P4_REAL_LIFECYCLE_WORKSPACE_INVALID")
    with absolute_dir(root) as repo:
        require_private(repo)
        reject_tracked(root / DOMAIN)
        with relative_dir(repo, ".pocketlab-dev", create=True, private=True) as state:
            try:
                with relative_dir(state, "storage-p3", private=True) as domain:
                    if not reuse:
                        raise p.PolicyError("P4_REAL_LIFECYCLE_DOMAIN_EXISTS")
                    stored = record(domain, "repository.json")
                    if (not isinstance(stored, dict)
                            or stored.get("schema_version") != "pocketlab-lite.dev-storage-domain/v1"
                            or stored.get("repository") != "dexter-lab-ctrl/pocket-lab-lite"
                            or stored.get("workspace") != workspace_identity(root, repo)
                            or stored.get("domain") != p.digest(identity(domain))):
                        raise p.PolicyError("P4_REAL_LIFECYCLE_DOMAIN_UNCERTAIN")
                    require_private(domain)
                    with open_store(root) as store:
                        store.active()
                    _ensure_qualification_directories(domain)
                    return True
            except FileNotFoundError:
                if reuse:
                    raise p.PolicyError("P4_REAL_LIFECYCLE_DOMAIN_REQUIRED")
                os.mkdir("storage-p3", 0o700, dir_fd=state)
                os.fsync(state)
            with relative_dir(state, "storage-p3", private=True) as domain:
                # qualification=True supplies only the lifecycle support
                # directories needed by archive/restore/recovery.  Unlike
                # initialize_qualification(), it creates no fixture marker,
                # run directory or payload, so this remains an actual-
                # producer case rather than a synthetic artifact.
                initialize_domain(domain, qualification=True)
                atomic_record(domain, "repository.json", {
                    "schema_version": "pocketlab-lite.dev-storage-domain/v1",
                    "repository": "dexter-lab-ctrl/pocket-lab-lite",
                    "workspace": workspace_identity(root, repo),
                    "domain": p.digest(identity(domain))})
    return True


def verify_prepared_reference(root, reference, *, producer, run=None, action):
    """Verify a same-workspace P3 reference before reusing its domain.

    Restore and recovery cases are intentionally dependent on an exact prior
    P3 lineage.  The reference is never accepted merely because a caller
    supplied a 64-character identifier: the plan, approval, terminal receipt
    and active recovery fence are read back from this case-owned domain.
    """
    if not isinstance(reference, str) or not _OPERATION_ID.fullmatch(reference):
        raise p.PolicyError("P4_REAL_LIFECYCLE_REFERENCE_INVALID")
    if action not in {"restore", "recover", "retire"}:
        raise p.PolicyError("P4_REAL_LIFECYCLE_REFERENCE_UNEXPECTED")
    with open_store(root) as store:
        approval, plan = store.load_approval(reference)
        receipt = store.read_effective_receipt(reference)
        if (plan["producer_id"] != producer
                or (run is not None and plan["producer_run_id"] != run)
                or approval["plan_id"] != plan["plan_id"]
                or approval["action"] != plan["action"]):
            raise p.PolicyError("P4_REAL_LIFECYCLE_REFERENCE_BINDING_INVALID")
        if plan["action"] not in {"archive", "quarantine", "retire", "restore"}:
            raise p.PolicyError("P4_REAL_LIFECYCLE_REFERENCE_ACTION_INVALID")
        if action == "restore":
            if (plan["action"] not in {"archive", "quarantine"}
                    or receipt is None or receipt["outcome"] != "completed"
                    or receipt["verification"] != "verified"
                    or receipt["recovery_required"]):
                raise p.PolicyError("P4_REAL_LIFECYCLE_REFERENCE_NOT_VERIFIED")
        else:
            active = store.active()
            if (active["operation_id"] != reference
                    or receipt is None or not receipt["recovery_required"]):
                raise p.PolicyError("P4_REAL_LIFECYCLE_RECOVERY_REFERENCE_INVALID")
        if not _OPERATION_ID.fullmatch(approval["approval_id"]):
            raise p.PolicyError("P4_REAL_LIFECYCLE_REFERENCE_APPROVAL_INVALID")
        return {"approval": approval, "plan": plan, "receipt": receipt}


def preservation_envelope(items, *, boundary):
    if not isinstance(items, list) or items != sorted(items, key=p.canonical):
        raise p.PolicyError("P4_EFFECT_PRESERVATION_INVALID")
    if len(items) > 32:
        raise p.PolicyError("P4_EFFECT_PRESERVATION_LIMIT")
    return {"boundary": boundary, "complete": True, "truncated": False,
            "items": items, "digest": p.digest(items)}


def _preserved_runs(lane, rows):
    expected = {base: set() for base, *_ in namespaces_for(lane)}
    for row in rows:
        if row["namespace"] not in expected:
            raise p.PolicyError("P4_EFFECT_PRESERVATION_SCOPE_CHANGED")
        expected[row["namespace"]].add(row["run_id"])
    return expected


def _artifact(publication, artifact_class, profile_id):
    rows = [row for row in publication["artifacts"]
            if row["artifact_class"] == artifact_class and row["profile_id"] == profile_id]
    if len(rows) != 1:
        raise p.PolicyError("P4_REAL_LIFECYCLE_ARTIFACT_SCOPE_INVALID")
    return rows[0]


def _boundary(lane, artifact):
    return p.digest(["p4-c2a-preservation", lane, artifact["artifact_class"],
                     artifact["profile_id"], artifact["run_id"]])


def _load_context(path, root, *, producer, artifact_class, profile, action, run):
    context = p.load_json(path, limit=32 * 1024)
    qualification.verify(context, root=root, expected={
        "producer_id": producer, "artifact_class": artifact_class,
        "profile_id": profile, "action": action, "producer_run_id": run,
    })
    return context


def _publication(root, lane, run, expected_head):
    """Read back the exact real publication and its bounded preservation set."""
    if not isinstance(run, str):
        raise p.PolicyError("P4_REAL_LIFECYCLE_RUN_INVALID")
    publication = readback(root, lane,
                           [run for _ in namespaces_for(lane)], expected_head)
    runs = {base: set() for base, *_ in namespaces_for(lane)}
    current = namespace_snapshot(root, lane)
    for base, values in current.items():
        runs[base] = set(values) - {run}
    before = preserved_artifacts(root, lane, runs)
    publication["preservation"] = {"before": before}
    return publication


def _owner(root, lane, artifact):
    for base, schema, artifact_class, profile in namespaces_for(lane):
        if (artifact_class, profile) != (artifact["artifact_class"], artifact["profile_id"]):
            continue
        with absolute_dir(root) as repo, relative_dir(
                repo, base + "/" + artifact["run_id"], private=True) as fd:
            name = ("payload-authority.json" if profile == profiles.CACHE
                    else "owner.json")
            return record(fd, name)
    raise p.PolicyError("P4_REAL_LIFECYCLE_ARTIFACT_SCOPE_INVALID")


def execute(root, lane, action, context, *, archive_root, artifact_class,
            profile_id, reference=None, expected_head=None, publish=False,
            case_id=None, resource_observation_identity=None,
            publication_observation_digest=None, publication_observation=None,
            contract_digest=None):
    """Run one exact actual-producer case and return private observation data.

    ``publish`` is opt-in because a reviewed context may bind a producer run
    prepared by a separate case-owned phase.  When enabled, the repository's
    real producer entry point is invoked first; no artifact is manufactured by
    this adapter.
    """
    root = Path(root)
    if lane not in LANES or action not in {"archive", "restore", "quarantine", "retire", "recover"}:
        raise p.PolicyError("P4_REAL_LIFECYCLE_SCOPE_INVALID")
    if (not root.is_absolute() or root.name.startswith(".")
            or root.name in {"", "."}
            or not root.name.startswith("pocketlab-p4-qualification-")):
        raise p.PolicyError("P4_REAL_LIFECYCLE_WORKSPACE_INVALID")
    if Path(archive_root).is_relative_to(root):
        raise p.PolicyError("P4_REAL_LIFECYCLE_ARCHIVE_OVERLAP")
    producer = LANES[lane]
    if isinstance(context, (str, Path)):
        context = p.load_json(context, limit=32 * 1024)
    qualification.verify(context, root=root, expected={"producer_id": producer,
        "artifact_class": artifact_class, "profile_id": profile_id,
        "action": action})
    body = context["body"]
    if expected_head is not None and expected_head != body["source_head"]:
        raise p.PolicyError("P4_REAL_LIFECYCLE_SOURCE_CHANGED")
    preflight(root, body["source_head"], body["branch"],
              expected_tree=body["source_tree"], expected_workspace=body["workspace"],
              expected_contracts=body["contracts_digest"])
    if publish:
        before_snapshot = namespace_snapshot(root, lane)
        before_rows = preserved_artifacts(root, lane, before_snapshot)
        publication = publish_actual(root, lane)
        publication["preservation"] = {"before": before_rows}
    else:
        publication = _publication(root, lane, body["producer_run_id"], body["source_head"])
    if publication_observation is not None:
        if isinstance(publication_observation, (str, Path)):
            publication_observation = p.load_json(publication_observation, limit=64 * 1024)
        if (not isinstance(publication_observation, dict)
                or publication_observation_digest != p.digest(publication_observation)):
            raise p.PolicyError("P4_REAL_LIFECYCLE_PUBLICATION_OBSERVATION_INVALID")
    if publication["producer"] != producer:
        raise p.PolicyError("P4_REAL_LIFECYCLE_PRODUCER_CHANGED")
    artifact = _artifact(publication, artifact_class, profile_id)
    run = artifact["run_id"]
    if publication_observation is not None:
        target = [row for row in publication_observation.get("artifacts", [])
                  if isinstance(row, dict)
                  and row.get("artifact_class") == artifact_class
                  and row.get("profile_id") == profile_id
                  and row.get("run_id") == run]
        if (publication_observation.get("producer") != producer
                or publication_observation.get("workspace") != body["workspace"]
                or publication_observation.get("source_head") != body["source_head"]
                or len(target) != 1):
            raise p.PolicyError("P4_REAL_LIFECYCLE_PUBLICATION_OBSERVATION_INVALID")
    qualification.verify(context, root=root, expected={
        "producer_id": producer, "artifact_class": artifact_class,
        "profile_id": profile_id, "action": action, "producer_run_id": run,
        "artifact_generation": run,
    })
    owner = _owner(root, lane, artifact)
    if reference is not None:
        verify_prepared_reference(root, reference, producer=producer, run=run,
                                  action=action)
    # Producer publication may have initialized the same exact P3 repository
    # domain before this lifecycle phase.  Reuse is allowed only through the
    # function's descriptor, repository, workspace and active-state checks;
    # an unexpected or malformed existing domain still fails closed.
    initialize_case_lifecycle_domain(
        root, reuse=reference is not None or (root / DOMAIN).is_dir())
    dependencies.record_source_reference_coverage(root, owner, uuid.uuid4().hex)
    boundary = _boundary(lane, artifact)
    publication_rows = publication.get("preservation", {}).get("before", [])
    before_preserved = preservation_envelope(publication_rows, boundary=boundary)
    from dev_storage_real_case import preserved_artifacts
    with qualification.scope(context, root, expected={
            "producer_id": producer, "artifact_class": artifact_class,
            "profile_id": profile_id, "action": action,
            "producer_run_id": run}):
        manager = Manager(root, archive_root=archive_root, producer_id=producer,
                          artifact_class=artifact_class)
        plan = manager.plan(run, action, reference=reference)
        qualification.bind_plan(plan)
        before = effects.baseline(root, plan, archive_root=archive_root,
                                  preserved=before_preserved)
        approval = manager.approve(plan, digest=plan["plan_id"],
                                   intent="authorize:" + action + ":" + plan["plan_id"])
        receipt = manager.apply(plan, digest=plan["plan_id"],
                                approval_id=approval["approval_id"])
        if action != "recover":
            after_rows = preserved_artifacts(root, lane, _preserved_runs(lane, publication_rows))
            after_preserved = preservation_envelope(after_rows, boundary=boundary)
            observation = effects.observe(
                root, plan, receipt, archive_root=archive_root,
                preserved=before_preserved, preserved_after=after_preserved,
                independent_before=before, require_independent=True)
        else:
            if not reference:
                raise p.PolicyError("P4_REAL_LIFECYCLE_RECOVERY_REFERENCE_REQUIRED")
            with open_store(root) as store:
                _, original_plan = store.load_approval(reference)
                linked = recovery.linked_record(store, reference)
                effective = recovery.effective_receipt(store, reference)
            after_rows = preserved_artifacts(root, lane, _preserved_runs(lane, publication_rows))
            after_preserved = preservation_envelope(after_rows, boundary=boundary)
            observation = effects.observe_recovery(
                root, original_plan, plan, effective, linked,
                archive_root=archive_root, preserved=before_preserved,
                preserved_after=after_preserved, independent_before=before)
        observation = effects.bind_case(
            observation, context, case_id=case_id,
            resource_observation_identity=resource_observation_identity,
            publication_observation_digest=(publication_observation_digest
                                            or p.digest(publication)),
            publication_observation=publication_observation,
            contract_digest=contract_digest, approval_id=approval["approval_id"])
        qualification.consume()
    return {"producer": producer, "lane": lane, "artifact": artifact,
            "plan": plan, "approval": approval, "receipt": receipt,
            "independent_before": before, "effect_observation": observation,
            "qualification_granted": False, "execution_authorization": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=sorted(LANES))
    parser.add_argument("action", choices=("archive", "restore", "quarantine", "retire", "recover"))
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--artifact-class", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--reference")
    parser.add_argument("--case-id")
    parser.add_argument("--observation-output", type=Path)
    parser.add_argument("--publication-digest")
    parser.add_argument("--publication-observation", type=Path)
    parser.add_argument("--contract-digest")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    try:
        context = p.load_json(args.context, limit=32 * 1024)
        result = execute(p.ROOT, args.lane, args.action, context,
                         archive_root=args.archive_root, artifact_class=args.artifact_class,
                         profile_id=args.profile, reference=args.reference,
                         expected_head=context["body"]["source_head"], publish=args.publish,
                         case_id=args.case_id,
                         resource_observation_identity=None,
                         publication_observation_digest=args.publication_digest,
                         publication_observation=args.publication_observation,
                         contract_digest=args.contract_digest)
        if args.observation_output is not None:
            output = args.observation_output.absolute()
            if output.is_relative_to(p.ROOT):
                raise p.PolicyError("P4_CASE_EVIDENCE_DIRECTORY_REQUIRED")
            with absolute_dir(output.parent) as fd:
                require_private(fd)
                atomic_record(fd, output.name, result["effect_observation"], limit=64 * 1024)
        print(p.canonical(result).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, ImportError, KeyboardInterrupt) as exc:
        print("P4 actual lifecycle qualification blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
