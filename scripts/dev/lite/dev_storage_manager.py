#!/usr/bin/env python3
"""Pocket Lab Lite P3 developer storage: explicit review before any mutation.

Real producer observations remain read-only pending P4 authority. The
qualification-only executor accepts only private, code-generated fixtures.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import dev_storage_policy as p
import dev_storage_producers as producer_views
import dev_storage_case_evidence as case_evidence
import dev_storage_summary_authority as summaries
from dev_storage_authority import PRODUCER
from dev_storage_archive import nas_observation
import dev_storage_provider as providers
import dev_storage_capacity as capacity
from dev_storage_execution import eligible
from dev_storage_authority import initialize_repository_evidence
from dev_storage_receipts import open_store, lock
from dev_storage_execution import Manager
from dev_storage_fs import absolute_dir, read_bounded
from dev_storage_inventory import NAMESPACES, explain, inventory
from dev_storage_planning import ACTIONS, MUTATIONS, check_id, inventory_plan, now_utc
from dev_storage_receipts import reason


def read_plan(path):
    path = Path(path).absolute()
    with absolute_dir(path.parent) as parent:
        return p.decode(read_bounded(parent, path.name, private=False))


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("inventory", "explain", "plan", "approve", "apply",
                                         "history", "reconcile", "provider", "capacity", "init-evidence",
                                         "provider-qualify", "provider-activate", "provider-revoke", "provider-renew", "producers", "producer-activate", "producer-revoke", "producer-renew", "producer-status", "producer-trust-qualifier", "producer-qualifier-status", "producer-rotate-qualifier", "producer-reference", "producer-hold", "producer-anchor-status", "producer-anchor-reconcile", "producer-anchor-migration-candidate", "producer-anchor-migration-intent", "producer-anchor-history-associate", "producer-package-review", "producer-cache-replacement"))
    cli.add_argument("--producer-id", choices=sorted(summaries.profiles.REAL_PRODUCERS), help="Exact P4 completion-summary producer")
    cli.add_argument("--artifact-class", choices=sorted(summaries.activation.CLASS_PROFILES), help="Exact code-owned P4 artifact class")
    cli.add_argument("--producer-run-id", help="Exact newly produced completion-summary run")
    cli.add_argument("--hold-kind", choices=("pin", "audit", "investigation"), help="Permanent summary protection hold")
    cli.add_argument("--producer-path", help="Lexical producer recognition only; never opens the selected path")
    cli.add_argument("--manifest", action="append", default=[], help="Exact repo-relative P2 metadata path; repeat at most 32 times")
    cli.add_argument("--namespace", action="append", choices=sorted(NAMESPACES), default=[])
    cli.add_argument("--measure", action="store_true", help="Bounded stat-only documentation artifact measurement")
    cli.add_argument("--artifact-id")
    cli.add_argument("--at", help="Explicit timezone-aware observation time; never overrides approval/apply clock")
    cli.add_argument("--action", choices=sorted(ACTIONS))
    cli.add_argument("--plan", type=Path, help="Read the exact reviewed JSON plan")
    cli.add_argument("--digest", help="Exact 64-character plan identity")
    cli.add_argument("--approval", help="Manager-issued approval ID, not caller-supplied approval JSON")
    cli.add_argument("--intent", help="Exact authorize:ACTION:PLAN_ID phrase")
    cli.add_argument("--preview", action="store_true", help="Read-only apply revalidation, never authorizes execution")
    cli.add_argument("--archive-root", type=Path, default=os.environ.get("POCKETLAB_DEV_ARCHIVE_ROOT"))
    cli.add_argument("--provider", choices=("local", "nas"), default="local")
    cli.add_argument("--expected-nas-mount", default=os.environ.get("POCKETLAB_DEV_NAS_MOUNT_IDENTITY"))
    cli.add_argument("--qualification-root", type=Path, help="Explicit private synthetic fixture workspace; never the repository root")
    cli.add_argument("--fixture-id", help="Exact generated qualification run identity; no existing artifact import")
    cli.add_argument("--location", choices=("original", "quarantine"), default="original")
    cli.add_argument("--reference", help="Exact archive/quarantine lineage or unresolved original operation ID for recovery")
    cli.add_argument("--historical-associations", type=Path, help="Independently signed exact historical source associations")
    cli.add_argument("--migration-review", type=Path, help="Exact independently signed historical migration review")
    cli.add_argument("--package-review", type=Path, help="Independent exact-package sensitivity review; not activation or approval")
    cli.add_argument("--qualification-evidence", type=Path, help="Independently signed P4 evidence JSON")
    cli.add_argument("--qualification-case-bundle", type=Path, help="Independent signed case receipts; required for new P4 activation")
    cli.add_argument("--qualification-public-key", help="Pinned independent Ed25519 public key (hex)")
    cli.add_argument("--qualification-digest", help="Digest of separately reviewed NAS infrastructure evidence")
    cli.add_argument("--qualification-id", help="Exact manager-issued NAS qualification record identity")
    cli.add_argument("--activation-id", help="Exact manager-issued activation identity")
    cli.add_argument("--replacement-run-id", help="Exact verified managed cache replacement")
    cli.add_argument("--capability", choices=("archive", "restore", "quarantine", "retire"), help="Independent P4 producer activation scope; recovery is tied to original operation")
    cli.add_argument("--operation-id")
    cli.add_argument("--limit", type=int, default=20)
    cli.add_argument("--cursor")
    cli.add_argument("--outcome", choices=("completed", "blocked", "failed", "interrupted", "recovery_required"))
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--format", choices=("json", "text", "rich"))
    group.add_argument("--json", action="store_const", dest="format", const="json")
    cli.add_argument("--interactive", action="store_true")
    return cli


def output(value, fmt):
    if fmt == "json":
        print(json.dumps(value, indent=2, sort_keys=True))
    elif "decision" in value:
        print("P3 read-only inventory; P2 execution_authorization=false")
        for row in value["decision"]["decisions"]:
            print(row["artifact_id"], row["producer_id"], row["protection"], row["advisory_action"],
                  ", ".join(row["reason_codes"]))
        for note in value["scope_notes"]:
            print("Scope:", note)
    elif "artifact" in value:
        row = value["artifact"]
        print(row["artifact_id"], row["producer_id"], row["protection"], row["advisory_action"])
        print("Missing evidence:", ", ".join(row["missing_evidence"]))
        print("Reasons:", ", ".join(row["reason_codes"] + value["admission_reasons"]))
        if "supported_actions" in value:
            print("Producer capabilities:", ", ".join(value["supported_actions"]))
            print("Advisory eligibility only:", ", ".join(value["advisory_eligible_actions"]))
        print("Execution authorization: false")
    elif "records" in value:
        for row in value["records"]:
            print(row["operation_id"], row["outcome"], ", ".join(row.get("reason_codes", [])))
        print("Next cursor:", value["next_cursor"])
    else:
        # Exact plans, approvals and receipts remain copyable structured JSON.
        print(json.dumps(value, indent=2, sort_keys=True))


def bind_plan_selection(plan, args):
    """An existing plan, not an optional CLI selector, owns the operation identity."""
    if not isinstance(plan, dict):
        raise p.PolicyError("P3_PLAN_BLOCKED")
    producer = args.producer_id or PRODUCER
    if plan.get("producer_id") != producer:
        raise p.PolicyError("P4_PLAN_PRODUCER_MISMATCH")
    if args.producer_id and plan.get("details"):
        selected_profile = summaries.activation.CLASS_PROFILES[args.artifact_class or summaries.activation.SUMMARY_CLASS]
        if (plan["details"].get("profile") or {}).get("profile_id") != selected_profile:
            raise p.PolicyError("P4_PLAN_ARTIFACT_CLASS_MISMATCH")
    selected_run = args.producer_run_id or args.fixture_id
    if args.producer_id and not selected_run:
        raise p.PolicyError("P4_PRODUCER_RUN_REQUIRED")
    if selected_run is not None and plan.get("producer_run_id") != selected_run:
        raise p.PolicyError("P4_PLAN_RUN_MISMATCH")
    if args.action is not None and plan.get("action") != args.action:
        raise p.PolicyError("P4_PLAN_ACTION_MISMATCH")
    if args.reference is not None and (plan.get("destination") or {}).get("reference") != args.reference:
        raise p.PolicyError("P4_PLAN_REFERENCE_MISMATCH")


def main(argv=None):
    import sys
    selected = list(sys.argv[1:] if argv is None else argv)
    if selected and selected[0] == "maintenance":
        from dev_storage_maintenance import main as maintenance_main
        return maintenance_main(selected[1:])
    if selected[:1] == ["console"]:
        from storage_console import main as console
        return console(selected[1:])
    cli = parser()
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        name = selected[1] if len(selected) > 1 else None
        selected, task = task_args(selected, selection=name,
            legacy="text" if name in {"inventory", "explain", "history"} else "json")
    args = cli.parse_args(selected)
    args.storage_task = task
    command = args.command
    view = None
    if (command in {"inventory", "explain", "plan", "history", "capacity", "provider", "producers", "producer-status"}
            and args.format != "json" and (task or args.interactive or args.format)
            and not args.qualification_root):
        from storage_terminal import select
        view = select(args, review=command in {"inventory", "explain", "history"})
    args.format = args.format or "json"
    try:
        if args.producer_id in summaries.profiles.COMPONENTS and args.artifact_class != summaries.profiles.COMPONENTS[args.producer_id][0]:
            raise p.PolicyError("P4_ARTIFACT_CLASS_UNSUPPORTED")
        if args.producer_id == "source-packaging" and args.artifact_class != summaries.profiles.PACKAGE_CLASS:
            raise p.PolicyError("P4_ARTIFACT_CLASS_UNSUPPORTED")
        if args.producer_id == "developer-tool-cache" and args.artifact_class != summaries.profiles.CACHE_CLASS:
            raise p.PolicyError("P4_ARTIFACT_CLASS_UNSUPPORTED")
        if args.replacement_run_id is not None and command != "producer-cache-replacement":
            raise p.PolicyError("P4_PRODUCER_SELECTION_COMMAND_INVALID")
        if args.historical_associations is not None and command != "producer-anchor-history-associate":
            raise p.PolicyError("P4_ANCHOR_SCOPE_INVALID")
        if args.migration_review is not None and command != "producer-anchor-migration-intent":
            raise p.PolicyError("P4_ANCHOR_SCOPE_INVALID")
        if args.package_review is not None and command != "producer-package-review":
            raise p.PolicyError("P4_PRODUCER_SELECTION_COMMAND_INVALID")
        if args.artifact_class and not args.producer_id:
            raise p.PolicyError("P4_PRODUCER_SELECTION_REQUIRED")
        if args.hold_kind is not None and command != "producer-hold":
            raise p.PolicyError("P4_PRODUCER_SELECTION_COMMAND_INVALID")
        if args.capability is not None and command not in {"producer-activate", "producer-renew", "producer-revoke", "producer-status"}:
            raise p.PolicyError("P4_CAPABILITY_SCOPE_INVALID")
        if args.qualification_public_key is not None and command not in {"producer-trust-qualifier", "producer-qualifier-status"}:
            raise p.PolicyError("P4_PRODUCER_SELECTION_COMMAND_INVALID")
        if args.qualification_case_bundle is not None and command not in {"producer-activate", "producer-renew"}:
            raise p.PolicyError("P4_PRODUCER_SELECTION_COMMAND_INVALID")
        if args.qualification_evidence is not None and command not in {"producer-activate", "producer-renew", "producer-rotate-qualifier"}:
            raise p.PolicyError("P4_PRODUCER_SELECTION_COMMAND_INVALID")
        if args.producer_path is not None and command != "producers":
            raise p.PolicyError("P4_PRODUCER_SELECTION_COMMAND_INVALID")
        if command == "producers":
            if args.producer_id or args.producer_run_id or args.qualification_root or args.manifest or args.namespace or args.measure or args.action or args.preview or args.plan or args.approval or args.fixture_id:
                raise p.PolicyError("P4_PRODUCER_OBSERVATION_ONLY")
            result = (producer_views.explain_path(args.producer_path) if args.producer_path is not None
                      else producer_views.producer_catalog())
            if view:
                view.show(command, result)
            else:
                output(result, args.format)
            return 0
        if args.at and command in {"approve", "apply", "history", "reconcile", "provider", "init-evidence",
                                   "provider-qualify", "provider-activate", "provider-revoke", "provider-renew", "producer-activate", "producer-revoke", "producer-renew", "producer-status", "producer-trust-qualifier", "producer-qualifier-status", "producer-rotate-qualifier", "producer-reference", "producer-hold"}:
            raise p.PolicyError("P3_CLOCK_OVERRIDE_FORBIDDEN")
        if args.preview and command != "apply":
            raise p.PolicyError("P3_PREVIEW_COMMAND_INVALID")
        if args.qualification_root and (args.manifest or args.namespace or args.measure):
            raise p.PolicyError("P3_FIXTURE_SCOPE_INVALID")
        if args.fixture_id and not args.qualification_root:
            raise p.PolicyError("P3_QUALIFICATION_ROOT_REQUIRED")
        if args.producer_run_id and not args.producer_id:
            raise p.PolicyError("P4_PRODUCER_SELECTION_REQUIRED")
        if args.producer_id and (args.qualification_root or args.fixture_id or args.manifest or args.namespace or args.measure or args.provider != "local"):
            raise p.PolicyError("P4_PRODUCER_SCOPE_INVALID")
        exact_run = args.producer_run_id or args.fixture_id
        exact = bool(args.qualification_root or args.producer_id)
        root = args.qualification_root.absolute() if args.qualification_root else p.ROOT
        manager = Manager(root, archive_root=args.archive_root, provider=args.provider, expected_mount=args.expected_nas_mount, producer_id=args.producer_id or PRODUCER, artifact_class=args.artifact_class)
        artifact_class = args.artifact_class or "deterministic-completion-summary"
        at = args.at or now_utc()
        if command == "producer-cache-replacement":
            if (args.producer_id != "developer-tool-cache" or not exact_run or not args.replacement_run_id
                    or not args.intent or args.at or args.plan or args.action or args.approval or args.reference
                    or args.operation_id or args.artifact_id or args.preview):
                raise p.PolicyError("P4_CACHE_EXPLICIT_REPLACEMENT_REQUIRED")
            from dev_storage_cache_authority import bind_replacement
            with open_store(root) as store, lock(store.domain):
                result = bind_replacement(store, root, exact_run, args.replacement_run_id, intent=args.intent, at=at)
        elif command == "producer-package-review":
            if (args.producer_id != "source-packaging" or not exact_run or not args.package_review
                    or not args.intent or args.at or args.plan or args.action or args.approval
                    or args.reference or args.operation_id or args.artifact_id or args.preview):
                raise p.PolicyError("P4_PACKAGE_EXPLICIT_REVIEW_REQUIRED")
            path = args.package_review.absolute()
            if path.is_relative_to(root):
                raise p.PolicyError("P4_PACKAGE_INDEPENDENT_REVIEW_REQUIRED")
            with absolute_dir(path.parent) as parent:
                review = p.decode(read_bounded(parent, path.name, 16 * 1024, private=False))
            with open_store(root) as store, lock(store.domain):
                result = manager.authority.publish_classification(store, exact_run, review, args.intent)
        elif command in {"producer-reference", "producer-hold"}:
            if not args.producer_id or not exact_run or args.plan or args.action or args.approval or args.reference or args.operation_id or args.artifact_id or args.preview:
                raise p.PolicyError("P4_PRODUCER_SCOPE_INVALID")
            if command == "producer-hold" and not args.hold_kind:
                raise p.PolicyError("P4_EXPLICIT_HOLD_REQUIRED")
            with open_store(root) as store, lock(store.domain):
                result = manager.authority.reference_status(store, exact_run, kind=args.hold_kind, intent=args.intent, at=at)
        elif command in {"producer-anchor-status", "producer-anchor-reconcile", "producer-anchor-migration-candidate", "producer-anchor-migration-intent", "producer-anchor-history-associate"}:
            if (args.producer_id or args.qualification_root or args.producer_run_id or args.manifest
                    or args.namespace or args.measure or args.plan or args.approval or args.action
                    or args.preview or args.provider != "local" or args.at or args.activation_id
                    or args.qualification_id or args.qualification_digest or args.operation_id
                    or args.reference or args.artifact_id or args.digest
                    or (command in {"producer-anchor-status", "producer-anchor-migration-candidate"} and args.intent)
                    or (command in {"producer-anchor-reconcile", "producer-anchor-migration-intent"} and not args.intent)
                    or (command == "producer-anchor-migration-intent" and not args.migration_review)
                    or (command == "producer-anchor-history-associate" and (not args.intent or not args.historical_associations))):
                raise p.PolicyError("P4_ANCHOR_SCOPE_INVALID")
            with open_store(root) as store, lock(store.domain):
                if command == "producer-anchor-migration-candidate":
                    result = summaries.migration_candidate(root, store)
                elif command in {"producer-anchor-migration-intent", "producer-anchor-history-associate"}:
                    path = (args.migration_review or args.historical_associations).absolute()
                    if path.is_relative_to(root):
                        raise p.PolicyError("P4_ANCHOR_INDEPENDENT_REVIEW_REQUIRED")
                    from dev_storage_archive import assert_disjoint_local
                    with absolute_dir(path.parent) as parent:
                        assert_disjoint_local(parent, path, store.root, root)
                        review = p.decode(read_bounded(parent, path.name, 64 * 1024, private=False))
                    result = (summaries.record_migration_intent(root, store, review, args.intent, now_utc())
                              if command == "producer-anchor-migration-intent" else
                              summaries.record_historical_associations(root, store, review, args.intent, now_utc()))
                else:
                    result = (summaries.anchor_status(root, store) if command == "producer-anchor-status"
                              else summaries.reconcile_anchor(root, store, args.intent))
        elif command in {"producer-activate", "producer-revoke", "producer-renew", "producer-status", "producer-trust-qualifier", "producer-qualifier-status", "producer-rotate-qualifier"}:
            if args.qualification_root or args.producer_run_id or args.manifest or args.namespace or args.measure or args.plan or args.approval or args.action or args.preview or args.provider != "local":
                raise p.PolicyError("P4_PRODUCER_SCOPE_INVALID")
            if command == "producer-trust-qualifier":
                if args.producer_id or not args.qualification_public_key or not args.intent:
                    raise p.PolicyError("P4_EXPLICIT_TRUST_REQUIRED")
                with open_store(root) as store, lock(store.domain):
                    result = summaries.trust_qualifier(root, store, args.qualification_public_key, args.intent)
            elif command in {"producer-qualifier-status", "producer-rotate-qualifier"}:
                if args.producer_id or args.activation_id or args.qualification_digest or args.qualification_id:
                    raise p.PolicyError("P4_QUALIFIER_SCOPE_INVALID")
                with open_store(root) as store, lock(store.domain):
                    if command == "producer-qualifier-status":
                        if args.qualification_evidence or args.intent:
                            raise p.PolicyError("P4_QUALIFIER_SCOPE_INVALID")
                        result = summaries.qualifier_status(root, store, public_key=args.qualification_public_key, at=at)
                    else:
                        if not args.qualification_evidence or not args.intent:
                            raise p.PolicyError("P4_EXPLICIT_TRUST_ROTATION_REQUIRED")
                        path = args.qualification_evidence.absolute()
                        with absolute_dir(path.parent) as parent:
                            event = p.decode(read_bounded(parent, path.name, 32 * 1024, private=False))
                        result = summaries.rotate_qualifier(root, store, event, args.intent, now_utc())
            elif not args.producer_id:
                raise p.PolicyError("P4_PRODUCER_SELECTION_REQUIRED")
            elif command == "producer-status":
                try:
                    with open_store(root) as store, lock(store.domain):
                        result = summaries.activation_status(root, store, args.producer_id, at, capability=args.capability, artifact_class=artifact_class)
                except FileNotFoundError:
                    result = {"producer_id": args.producer_id, "state": "inactive",
                              "reason": "P4_EVIDENCE_DOMAIN_REQUIRED", "execution_authorization": False}
            else:
                if not args.intent:
                    raise p.PolicyError("P4_PRODUCER_SELECTION_REQUIRED")
                with open_store(root) as store, lock(store.domain):
                    if command == "producer-revoke":
                        result = summaries.revoke(root, store, args.producer_id, args.activation_id, args.intent, at, capability=args.capability, artifact_class=artifact_class)
                    else:
                        if args.qualification_digest or not args.qualification_evidence:
                            raise p.PolicyError("P4_SIGNED_QUALIFICATION_REQUIRED")
                        path = args.qualification_evidence.absolute()
                        with absolute_dir(path.parent) as parent:
                            evidence = p.decode(read_bounded(parent, path.name, 32 * 1024, private=False))
                        if not args.qualification_case_bundle:
                            raise p.PolicyError("P4_QUALIFICATION_CASE_RECEIPTS_REQUIRED")
                        bundle_path = args.qualification_case_bundle.absolute()
                        with absolute_dir(bundle_path.parent) as parent:
                            bundle = p.decode(read_bounded(parent, bundle_path.name, case_evidence.MAX_BUNDLE, private=False))
                        if (command == "producer-renew") != bool(args.activation_id):
                            raise p.PolicyError("P4_EXPLICIT_RENEWAL_REQUIRED")
                        result = summaries.activate(root, store, args.producer_id, evidence, args.intent, at,
                            previous=args.activation_id if command == "producer-renew" else None, capability=args.capability, artifact_class=artifact_class, case_bundle=bundle)
        elif command == "init-evidence":
            if args.qualification_root:
                raise p.PolicyError("P3_REPOSITORY_SETUP_ONLY")
            result = initialize_repository_evidence(root, intent=args.intent)
        elif command in {"provider-qualify", "provider-activate", "provider-revoke", "provider-renew"}:
            if args.provider != "nas":
                raise p.PolicyError("P3_PROVIDER_UNSUPPORTED")
            with open_store(root) as store, lock(store.domain):
                store.require_clear()
                if command == "provider-qualify":
                    result = providers.qualify_nas(store, args.archive_root, root, args.expected_nas_mount,
                        args.qualification_digest, args.intent, at)
                else:
                    if command == "provider-activate":
                        result = providers.authorize_nas(store, args.archive_root, root, args.expected_nas_mount,
                            args.qualification_id, args.intent, at)
                    elif command == "provider-revoke":
                        result = providers.revoke_nas(store, args.expected_nas_mount,
                            args.activation_id, args.intent, at)
                    else:
                        result = providers.renew_nas(store, args.archive_root, root,
                            args.expected_nas_mount, args.activation_id, args.qualification_id,
                            args.intent, at)
        elif command == "capacity":
            if not exact:
                result = capacity.workspace_observation(root, at)
            else:
                if not exact_run or args.action not in MUTATIONS:
                    raise p.PolicyError("P3_FIXTURE_SELECTION_REQUIRED")
                result = manager.capacity_explanation(exact_run, args.action, reference=args.reference, at=at)
        elif command == "plan" and args.action == "recover":
            if not exact or not exact_run or not args.reference:
                raise p.PolicyError("P3_RECOVERY_SELECTION_REQUIRED")
            result = manager.plan(exact_run, "recover", reference=args.reference,
                                  at=at, artifact_id=args.artifact_id)
        elif command in {"inventory", "explain", "plan"}:
            if exact:
                if not exact_run:
                    raise p.PolicyError("P3_FIXTURE_ID_REQUIRED")
                result = manager.fixture_inventory(exact_run, at=at, location=args.location)
            else:
                result = inventory(root, at=at, manifests=args.manifest, namespaces=args.namespace,
                                   measure_selected=args.measure)
            if command == "explain":
                result = explain(result, check_id(args.artifact_id))
                if exact:
                    result["operation_supported"] = True
                    result["admission_reasons"] = ["P4_COMPLETION_SUMMARY_ONLY" if args.producer_id else "P3_SYNTHETIC_QUALIFICATION_ONLY", "P3_EXACT_PLAN_AND_APPROVAL_REQUIRED"]
                    result["supported_actions"] = sorted(manager.authority.capabilities)
                    result["advisory_eligible_actions"] = [action for action in ("archive", "quarantine", "retire", "restore") if action in manager.authority.capabilities and eligible(result["artifact"], action)]
            elif command == "plan":
                check_id(args.artifact_id)
                if not args.action:
                    raise p.PolicyError("P3_ACTION_REQUIRED")
                if exact and args.action in MUTATIONS:
                    result = manager.plan(exact_run, args.action, reference=args.reference,
                                          at=at, artifact_id=args.artifact_id)
                else:
                    destination = {"provider": args.provider, "identity": None, "reference": args.reference} if args.action == "archive" else None
                    result = inventory_plan(result, args.artifact_id, args.action, destination=destination)
        elif command in {"approve", "apply"}:
            if not args.plan or not args.digest:
                raise p.PolicyError("P3_PLAN_AND_DIGEST_REQUIRED")
            plan = read_plan(args.plan)
            bind_plan_selection(plan, args)
            if command == "approve":
                if not exact or not args.intent:
                    raise p.PolicyError("P3_EXPLICIT_QUALIFICATION_AUTHORIZATION_REQUIRED")
                result = manager.approve(plan, digest=args.digest, intent=args.intent)
            elif args.preview:
                result = manager.preview(plan, digest=args.digest)
            else:
                if not exact or not args.approval:
                    raise p.PolicyError("P3_EXPLICIT_QUALIFICATION_AUTHORIZATION_REQUIRED")
                result = manager.apply(plan, digest=args.digest, approval_id=args.approval)
        elif command == "history":
            result = manager.reconcile(args.operation_id, selected_run=exact_run) if args.operation_id else manager.history(
                limit=args.limit, cursor=args.cursor, outcome=args.outcome, run=exact_run,
                producer=args.producer_id or (PRODUCER if args.qualification_root else None))
        elif command == "reconcile":
            result = manager.reconcile(check_id(args.operation_id), selected_run=exact_run)
        else:
            if args.provider != "nas":
                result = {"provider": "local", "configured": bool(args.archive_root),
                          "execution_authorization": False, "reason": "P3_EXPLICIT_PLAN_REQUIRED"}
            else:
                try:
                    with open_store(root) as store:
                        result = providers.status(store, args.archive_root, root, args.expected_nas_mount)
                except FileNotFoundError:
                    result = providers.status(None, args.archive_root, root, args.expected_nas_mount)
        if view:
            def selected_artifact(artifact_id):
                return explain(result, check_id(artifact_id))

            def next_page(cursor):
                return manager.history(limit=args.limit, cursor=cursor, outcome=args.outcome,
                    run=exact_run, producer=args.producer_id or (PRODUCER if args.qualification_root else None))

            view.show(command, result,
                      explain=selected_artifact if command == "inventory" else None,
                      more=next_page if command == "history" and not args.operation_id else None)
        else:
            output(result, args.format)
        if result.get("reasons") or result.get("status") == "blocked" or result.get("outcome") in {
                "blocked", "failed", "interrupted", "recovery_required"}:
            return 2
        return 0
    except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
        if view:
            view.show(command, {"status": "interrupted" if isinstance(exc, KeyboardInterrupt) else "blocked",
                                "reason_codes": [reason(exc)]})
        cli.exit(2, "ERROR developer storage: " + reason(exc) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
