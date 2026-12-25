"""P4 authority for newly produced, deterministic completion-summary projections.

These are disposable derived summaries, not retained HTML, raw traces, runtime
state or authoritative receipts. Their only consumer is this lifecycle manager.
The producer publishes once; the manager uses the same namespace lock. Existing
runs cannot be adopted. Archive/restore copy only; no source retirement.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
import hashlib
import os
import re
from pathlib import Path

import dev_storage_activation as activation
import dev_storage_qualification_authority as qualification
import dev_storage_child_session as children
import dev_storage_dependency_authority as dependencies
import dev_storage_references as references
import dev_storage_profiles as profiles
import dev_storage_adapters as a
import dev_storage_policy as p
import dev_storage_tree as tree
from dev_storage_authority import reject_tracked, run_id, workspace_identity
from dev_storage_fs import absolute_dir, identity, open_member, relative_dir, read_bounded, require_private
from dev_storage_planning import check_id, now_utc
from dev_storage_receipts import DOMAIN, atomic_bytes, atomic_record, exists, lock, record

VERSION = "pocketlab-lite.p4-completion-summary/v1"
PROFILE = "p4-small-completion-summary/v1"
MAX_SUMMARY = 4096
PRODUCERS = {
    "pocketlab-lite.docs-playwright": ".pocketlab-dev/validation/docs-scratch/p4-summaries",
    "browser-tests": ".pocketlab-dev/browser-summaries",
}
CAPABILITIES = frozenset({"archive", "restore", "recover"})
NAME = "summary.json"
_RECOVERY = ContextVar("p4_summary_recovery", default=None)
_ACTION = ContextVar("p4_summary_action", default=None)
_NAMESPACE = ContextVar("p4_locked_namespace", default=None)


def _source_path(producer, run):
    run_id(run)
    if producer == "pocketlab-lite.docs-playwright":
        return a.DOCS + "/receipts/" + run + ".json"
    if producer == "browser-tests":
        return ".pocketlab-dev/browser-runs/" + run + "/terminal.json"
    raise p.PolicyError("P4_PRODUCER_UNSUPPORTED")


@contextmanager
def _private_docs_run(repo, run):
    """Open one private docs run below shared namespace parents."""
    with relative_dir(repo, a.DOCS + "/runs") as runs:
        with relative_dir(runs, run, private=True) as fd:
            yield fd


def _source_record(repo, producer, run):
    path = _source_path(producer, run)
    parent, name = path.rsplit("/", 1)
    with relative_dir(repo, parent) as fd:
        value = p.decode(read_bounded(fd, name, 16 * 1024, private=False))
    if not isinstance(value, dict) or value.get("run_id") != run:
        raise p.PolicyError("P4_SUMMARY_SOURCE_INVALID")
    if producer == "pocketlab-lite.docs-playwright":
        if (value.get("schema_version") != 2 or value.get("producer") != producer
                or value.get("lifecycle_state") != "completed"
                or (value.get("test_outcome") or {}).get("status") != "success"
                or (value.get("test_outcome") or {}).get("exit_code") != 0
                or (value.get("cleanup") or {}).get("removed_owned_scratch") is not True
                or (value.get("cleanup") or {}).get("status") != "removed-owned-disposable-scratch"):
            raise p.PolicyError("P4_SUMMARY_SOURCE_NOT_SUCCESSFUL")
        # The existing P1A manifest/receipt pairing is also required.
        with relative_dir(repo, a.DOCS + "/manifests") as fd:
            manifest = p.decode(read_bounded(fd, run + ".json", 64 * 1024, private=False))
        if (manifest.get("schema_version") != 2 or manifest.get("p4_summary_contract") != VERSION
                or (manifest.get("repository") or {}).get("repository_root") != str(p.ROOT)
                or (manifest.get("repository") or {}).get("repository") != "dexter-lab-ctrl/pocket-lab-lite"
                or not re.fullmatch(r"[a-f0-9]{40,64}", str((manifest.get("repository") or {}).get("head_sha")))
                or manifest.get("created_at") != value.get("created_at")
                or manifest.get("server_ownership") != value.get("server_ownership")
                or (value.get("test_outcome") or {}).get("signal") is not None
                or manifest.get("run_id") != run or manifest.get("producer") != producer
                or manifest.get("lifecycle_state") != "completed"
                or manifest.get("completed_at") != value.get("completed_at")
                or manifest.get("test_outcome") != value.get("test_outcome")
                or (manifest.get("cleanup") or {}).get("removed_owned_scratch") is not True
                or (manifest.get("cleanup") or {}).get("status") != "removed-owned-disposable-scratch"):
            raise p.PolicyError("P4_SUMMARY_SOURCE_CONFLICT")
        # Historical group-only receipts and reused external web servers
        # cannot establish a new P4 derivative's child-writer closure.
        if (manifest.get("p4_child_session_contract") != children.VERSION
                or manifest.get("server_ownership") != "owned"
                or not manifest.get("p4_child_terminal_digest")):
            raise p.PolicyError("P4_CHILD_SESSION_NOT_QUIESCENT")
        # The lifecycle namespace parents are shared repository-owned
        # directories, while the exact run directory is the protected
        # evidence boundary.  Requiring every parent to be mode 700 rejects
        # valid P1A runs whose namespace was created with its normal 755
        # directory mode.
        with _private_docs_run(repo, run) as fd:
            terminal = children.verified_terminal(fd, run, manifest["p4_child_terminal_digest"])
        evidence = p.digest([manifest, value, terminal])
    else:
        p.validate_schema("p4-browser-run", value)
        with relative_dir(repo, ".pocketlab-dev/browser-runs/" + run) as fd:
            owner = record(fd, "owner.json", "p4-browser-run")
            if (owner.get("child_session_contract") != children.VERSION
                    or not value.get("child_terminal_digest")):
                raise p.PolicyError("P4_CHILD_SESSION_NOT_QUIESCENT")
            children.verified_terminal(fd, run, value["child_terminal_digest"])
        if (value["record_type"] != "terminal" or value["outcome"] != "success"
                or value["exit_code"] != 0 or owner["record_type"] != "owner"
                or owner.get("p4_summary_contract") != VERSION
                or owner["run_id"] != run or value["owner_digest"] != p.digest(owner)
                or owner["workspace_digest"] != workspace_identity(p.ROOT, repo)
                or owner["root_identity_digest"] != _directory_identity(repo, ".pocketlab-dev/browser-runs/" + run)):
            raise p.PolicyError("P4_SUMMARY_SOURCE_CONFLICT")
        evidence = p.digest([owner, value])
    created = manifest["created_at"] if producer == "pocketlab-lite.docs-playwright" else owner["created_at"]
    if p.instant(value["completed_at"]) < p.instant(created):
        raise p.PolicyError("P4_SUMMARY_SOURCE_CHRONOLOGY_INVALID")
    return p.utc(value["completed_at"]), evidence


def _directory_identity(repo, relative):
    with relative_dir(repo, relative) as fd:
        return p.digest(identity(fd))


def _payload(producer, run, completed, source_digest):
    # No paths, output, arbitrary text, credentials or raw evidence.
    return p.canonical({"schema_version": VERSION, "producer_id": producer,
                        "run_id": run, "completed_at": completed,
                        "outcome": "success", "source_digest": source_digest}) + b"\n"


def publish_completion_summary(root, producer, run):
    """Producer call after its successful terminal record; never imports arbitrary bytes."""
    if producer not in PRODUCERS:
        raise p.PolicyError("P4_PRODUCER_UNSUPPORTED")
    run_id(run)
    root = Path(root)
    if root != p.ROOT:
        raise p.PolicyError("P4_REPOSITORY_REQUIRED")
    base = PRODUCERS[producer]
    reject_tracked(root / base)
    with absolute_dir(root) as repo, relative_dir(repo, base, create=True) as namespace:
        require_private(namespace)
        with lock(namespace):
            completed, evidence = _source_record(repo, producer, run)
            os.mkdir(run, 0o700, dir_fd=namespace)  # no adoption or replacement
            os.fsync(namespace)
            with relative_dir(namespace, run, private=True) as owned:
                payload = _payload(producer, run, completed, evidence)
                atomic_bytes(owned, NAME, payload, limit=MAX_SUMMARY)
                owner = {
                    "schema_version": VERSION, "producer_id": producer, "run_id": run,
                    "completed_at": completed, "source_digest": evidence,
                    "workspace": workspace_identity(root, repo),
                    "root_identity": p.digest(identity(owned)),
                    "payload_digest": hashlib.sha256(payload).hexdigest(),
                    "profile": PROFILE,
                }
                atomic_record(owned, "owner.json", owner, schema="p4-summary-owner")
                references.publish(owned, owner)
                # This durable relationship is evidence only; it cannot grant
                # lifecycle execution or establish closure for unknown readers.
                dependencies.record_publication(
                    root, owner, evidence, "producer-terminal",
                    source_producer=producer, source_run=run,
                    source_artifact_class="producer-terminal",
                    source_profile="p4-producer-terminal/v1", at=completed)
    return run


def _integration_digest():
    # Bind activation to implementation and canonical policy/registry, not the
    # mutable branch name. Subsequent implementation changes require review.
    base = Path(__file__).resolve().parent
    names = ("dev_storage_allocation.py", "dev_storage_allocation_fs.py",
             "dev_storage_summary_authority.py", "dev_storage_authority.py",
             "dev_storage_execution.py", "dev_storage_recovery.py", "dev_storage_tree.py", "dev_storage_profiles.py", "docs_scratch_lifecycle.py",
             "dev_storage_archive.py", "dev_storage_manager.py", "dev_storage_planning.py",
             "dev_storage_fs.py", "dev_storage_receipts.py", "dev_storage_capacity.py",
             "dev_storage_provider.py", "run-docs-tests.py", "dev_storage_browser.py",
             "dev_storage_policy.py", "dev_storage_adapters.py", "dev_storage_inventory.py",
             "dev_storage_dependency_authority.py",
             "dev_storage_lifecycle_effects.py",
             "dev_storage_qualification_authority.py",
             "dev_storage_protected.py", "dev_storage_activation.py", "dev_storage_references.py",
             "dev_storage_report_authority.py", "p4-playwright-report.ts",
             "dev_storage_case_evidence.py", "dev_storage_qualification_preflight.py",
             "dev_storage_p4_qualification.py", "dev_storage_consumer_census.py",
             "dev_storage_trust_anchor.py", "dev_storage_anchor_service.py",
             "dev_storage_case_runner.py", "dev_storage_synthetic_case.py", "dev_storage_case_resources.py", "dev_storage_actual_accounting.py", "dev_storage_accounting_authority.py", "dev_storage_child_session.py", "dev_storage_run_quiescence.py",
             "run-coordinated-runtime-qualification.py",
             "dev_storage_retained_reports.py", "dev_storage_component_authority.py",
             "validation_evidence.py", "qualification_controller.py", "dev_storage_runtime_provenance.py",
             "dev_storage_pypi_generation.py", "dev_storage_cache_generation.py", "dev_storage_cache_payload.py", "dev_storage_cache_authority.py",
             "dev_storage_real_case.py", "dev_storage_real_lifecycle_case.py", "dev_storage_controller_case.py", "dev_storage_cache_coordination.py", "documentation_security_tools.py",
             "dev_storage_package_authority.py", "dev_storage_package_producer.py", "dev_storage_package_integrity.py",
             "release_source_package.py", "release_source_sbom.py", "security_assurance_report.py",
             "dev_storage_maintenance.py", "dev_storage_admission.py", "dev_storage_schedule.py",
             "dev_storage_pressure.py", "dev_storage_reservation.py",
             "dev_storage_observation.py", "dev_storage_accounting.py",
             "dev_storage_accounting_sqlite.py", "dev_storage_pagination.py")
    return p.digest([[(n, hashlib.sha256((base / n).read_bytes()).hexdigest()) for n in names],
                     [(n, hashlib.sha256((base.parents[2] / n).read_bytes()).hexdigest()) for n in ("playwright.docs.config.ts", "playwright.managed.config.ts")],
                     p.load_json(p.CONTRACT / "p4-qualification-scenarios.json"),
                     p.load_json(p.CONTRACT / "p4-qualification-cases.json"),
                     p.load_json(p.CONTRACT / "policy.json"),
                     p.load_json(p.CONTRACT / "producer-registry.json"),
                     p.load_json(p.CONTRACT / "p5-maintenance.json"),
                     [(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
                      for path in sorted(p.CONTRACT.glob("*.schema.json"))]])


def _repository(root, store):
    root = Path(root)
    if root != p.ROOT:
        # Actual-producer qualification runs use a clean, case-owned clone.
        # The ordinary production authority remains rooted at p.ROOT; the
        # only additional admission is an already active exact qualification
        # context whose workspace identity matches this private domain.
        from dev_storage_qualification_authority import current_body
        context = current_body()
        if (context is None
                or not root.name.startswith("pocketlab-p4-qualification-")
                or context.get("workspace") != workspace_identity(root, store.root)
                or context.get("production_activation") is not False
                or context.get("execution_authorization") is not False):
            raise p.PolicyError("P4_REPOSITORY_REQUIRED")
    store.stable()
    marker = record(store.domain, "repository.json")
    expected = {"schema_version": "pocketlab-lite.dev-storage-domain/v1",
                "repository": "dexter-lab-ctrl/pocket-lab-lite",
                "workspace": workspace_identity(root, store.root),
                "domain": p.digest(identity(store.domain))}
    if marker != expected or not exists(store.root, ".git"):
        raise p.PolicyError("P4_REPOSITORY_EVIDENCE_INVALID")
    reject_tracked(root / DOMAIN)


def _activation_name(producer):
    if producer not in profiles.REAL_PRODUCERS:
        raise p.PolicyError("P4_PRODUCER_UNSUPPORTED")
    return "p4-activation-" + p.digest(producer)[:24] + ".json"


def _binding(root, store, producer, capability=None, artifact_class=activation.SUMMARY_CLASS):
    _repository(root, store)
    _activation_name(producer)
    activation.scope_label(producer, capability, artifact_class)
    return activation.binding(store, root, producer, _integration_digest(), activation.expected_scope(capability), artifact_class=artifact_class)


def trust_qualifier(root, store, public_key, intent, *, at=None, client=None, workspace=None):
    _repository(root, store)
    return activation.provision_trust(store, root, public_key, intent, at=at,
                                      client=client, workspace=workspace)


def anchor_status(root, store):
    _repository(root, store)
    return activation.anchor_status(store, root)


def migration_candidate(root, store):
    _repository(root, store)
    return activation.migration_candidate(store, root)


def record_historical_associations(root, store, value, intent, at):
    _repository(root, store)
    return activation.record_historical_associations(store, root, value, intent, at)


def record_migration_intent(root, store, review, intent, at):
    _repository(root, store)
    return activation.record_migration_intent(store, root, review, intent, at)


def reconcile_anchor(root, store, intent):
    _repository(root, store)
    return activation.reconcile_anchor(store, root, intent)


def qualifier_status(root, store, *, public_key=None, at=None):
    _repository(root, store)
    if public_key is not None:
        return {"rotation_binding": activation.rotation_binding(store, root, public_key, at),
                "execution_authorization": False}
    return activation.trust_status(store, root)


def rotate_qualifier(root, store, event, intent, at):
    _repository(root, store)
    return activation.rotate_trust(store, root, event, intent, at)


def activate(root, store, producer, evidence, intent, at, *, previous=None, capability=None, artifact_class=activation.SUMMARY_CLASS, case_bundle=None):
    expected = _binding(root, store, producer, capability, artifact_class)
    # The former v1 attested-digest activation is intentionally not admitted.
    # Existing v1 evidence is preserved; v2 requires independently signed evidence.
    if not isinstance(evidence, dict):
        raise p.PolicyError("P4_SIGNED_QUALIFICATION_REQUIRED")
    return activation.activate(store, root, producer, evidence, expected, intent, at, previous=previous, capability=capability, case_bundle=case_bundle)


def revoke(root, store, producer, activation_id, intent, at, *, capability=None, artifact_class=activation.SUMMARY_CLASS):
    _binding(root, store, producer, capability, artifact_class)
    return activation.revoke(store, root, producer, activation_id, intent, at, capability=capability, artifact_class=artifact_class)


def activation_status(root, store, producer, at, *, capability=None, artifact_class=activation.SUMMARY_CLASS):
    expected = _binding(root, store, producer, capability, artifact_class)
    result = activation.status(store, root, producer, expected, at, capability=capability)
    if capability is None:
        result["scoped_mode"] = activation.scoped_mode(store, producer, artifact_class)
        result["capability_status"] = {action: activation_status(root, store, producer, at, capability=action, artifact_class=artifact_class) for action in sorted(activation.scopes_for(artifact_class))}
        if result["scoped_mode"]:
            result["state"] = "scoped"
            result["active_capabilities"] = [action for action, status in result["capability_status"].items() if status["state"] == "active"]
    result["qualification_binding"] = expected
    result["legacy_attestation_present"] = exists(store.domain, _activation_name(producer))
    return result


class SummaryAuthority:
    """Fixed producer contract; no arbitrary roots, manifest permission bits or plugins."""
    capabilities = CAPABILITIES
    artifact_class = activation.SUMMARY_CLASS
    profile = profiles.SMALL

    def __init__(self, root, producer):
        self.root = Path(root)
        self.producer_id = producer
        self.base = PRODUCERS[producer]

    @contextmanager
    def operation(self, action):
        if action is not None and action not in self.capabilities:
            raise p.PolicyError("P4_CAPABILITY_SCOPE_UNSUPPORTED")
        token = _ACTION.set((self.producer_id, self.artifact_class, action))
        try:
            yield
        finally:
            _ACTION.reset(token)

    def _historical(self, store, plan, approval):
        # Select only the immutable generation recorded in the authenticated
        # original plan. A new grant cannot authorize an interrupted operation.
        original_action = plan["action"]
        if qualification.current() is not None:
            # Qualification recovery is bound to the exact case context. It
            # does not manufacture or consult a production activation event;
            # the original P3 plan still supplies the immutable operation and
            # checkpoint lineage.
            return qualification.admit(
                self.root, producer_id=self.producer_id,
                artifact_class=self.artifact_class, action="recover",
                producer_run_id=plan["producer_run_id"],
                profile_id=profiles.plan_profile(plan))
        activation_id = plan["details"]["authority"]["activation_id"]
        approved_at = approval["approved_at"]
        for capability in (original_action, None):
            events = activation._events(store, self.producer_id, capability, self.artifact_class)
            for event in events:
                if p.digest(event) != activation_id or event["evidence"] is None:
                    continue
                current = _binding(self.root, store, self.producer_id, capability, self.artifact_class)
                evidence = event["evidence"]
                expected = current
                if evidence["body"]["schema_version"] == activation.case_evidence.VERSION:
                    # Historical implementation hashes come from the externally
                    # anchored, signed event, not from current source. Preserve
                    # all stable scope fields and the original plan's profile.
                    expected = evidence["body"]["binding"]
                    for key in ("repository", "workspace", "producer_id", "artifact_class", "capabilities", "profile_id", "profile_digest"):
                        if expected[key] != current[key]:
                            raise p.PolicyError("P4_RECOVERY_HISTORICAL_BINDING_CHANGED")
                    activation.case_evidence.historical_plan_binding(self.root, evidence, plan)
                return activation.historical_admission(store, self.root, self.producer_id,
                    expected, activation_id, approved_at, capability=capability)
        raise p.PolicyError("P4_RECOVERY_ACTIVATION_INVALID")

    @contextmanager
    def recovering(self, store, original_id, run):
        """Only the original authenticated, fenced copy-only operation."""
        original_id = check_id(original_id)
        active = store.active()
        approval, plan = store.load_approval(original_id)
        binding = plan.get("details", {}).get("authority")
        if (active["operation_id"] != original_id or active["run"] != run
                or active["approval_id"] != approval["approval_id"]
                or plan["producer_id"] != self.producer_id or plan["producer_run_id"] != run
                or plan["action"] not in self.capabilities - {"recover"}
                or profiles.plan_profile(plan) != self.profile
                or plan["schema_version"] != "pocketlab-lite.dev-storage-plan/v3"
                or not binding):
            raise p.PolicyError("P4_RECOVERY_ORIGINAL_AUTHORITY_REQUIRED")
        self._historical(store, plan, approval)
        token = _RECOVERY.set((self.producer_id, run, original_id, binding["activation_id"], approval["approved_at"], plan["action"], self.artifact_class))
        try:
            yield
        finally:
            _RECOVERY.reset(token)

    def admit(self, store):
        recovery = _RECOVERY.get()
        if qualification.current() is not None:
            selected = _ACTION.get()
            action = "recover" if recovery is not None else (
                selected[2] if selected is not None and selected[:2] ==
                (self.producer_id, self.artifact_class) else None)
            if action is None:
                raise p.PolicyError("P4_QUALIFICATION_CONTEXT_ACTION_REQUIRED")
            qualified = qualification.admit(
                self.root, producer_id=self.producer_id,
                artifact_class=self.artifact_class, action=action,
                producer_run_id=(recovery[1] if recovery is not None else
                                 self._qualification_run(store)),
                profile_id=self.profile)
            # Recovery is authorized by a new, exact test-only context, but
            # the operation's authority identity remains the original
            # context recorded in its authenticated plan.  Returning the new
            # context identity here would change the owner digest after an
            # interruption and make the durable admission checkpoint
            # unrecoverable.  The new context is still fully validated above;
            # only the identity used to re-read the original operation is
            # retained.
            return recovery[3] if recovery is not None else qualified
        if recovery is not None:
            producer, run, oid, activation_id, approved_at, original_action, artifact_class = recovery
            active = store.active()
            if producer != self.producer_id or artifact_class != self.artifact_class or active["operation_id"] != oid or active["run"] != run:
                raise p.PolicyError("P4_RECOVERY_ORIGINAL_AUTHORITY_REQUIRED")
            approval, plan = store.load_approval(oid)
            if (approval["approval_id"] != active["approval_id"] or approval["approved_at"] != approved_at
                    or plan["action"] != original_action or plan["details"]["authority"]["activation_id"] != activation_id
                    or plan["producer_id"] != producer or plan["producer_run_id"] != run):
                raise p.PolicyError("P4_RECOVERY_ORIGINAL_AUTHORITY_REQUIRED")
            return self._historical(store, plan, approval)
        selected = _ACTION.get()
        action = selected[2] if selected is not None and selected[:2] == (self.producer_id, self.artifact_class) else None
        if action == "recover":
            raise p.PolicyError("P4_RECOVERY_ORIGINAL_AUTHORITY_REQUIRED")
        if activation.scoped_mode(store, self.producer_id, self.artifact_class):
            if action is not None:
                return activation.admit(store, self.root, self.producer_id,
                    _binding(self.root, store, self.producer_id, action, self.artifact_class), now_utc(), capability=action)
            # Inventory may observe a source under any live scope, but never
            # supplies a plan or grants an operation under that other scope.
            for capability in sorted(activation.scopes_for(self.artifact_class)):
                try:
                    return activation.admit(store, self.root, self.producer_id,
                        _binding(self.root, store, self.producer_id, capability, self.artifact_class), now_utc(), capability=capability)
                except p.PolicyError:
                    continue
            raise p.PolicyError("P4_PRODUCER_ACTIVATION_REQUIRED")
        return activation.admit(store, self.root, self.producer_id,
            _binding(self.root, store, self.producer_id, artifact_class=self.artifact_class), now_utc())

    def _qualification_run(self, store):
        """Read the run bound by the active case, never caller metadata."""
        body = qualification.current_body()
        if body is None or body["producer_id"] != self.producer_id:
            raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REQUIRED")
        return body["producer_run_id"]

    def coordinate(self, stack, store, *, run=None, shared=False):
        self.admit(store)
        fd = stack.enter_context(relative_dir(store.root, self.base))
        require_private(fd)
        stack.enter_context(lock(fd, shared=shared))
        token = _NAMESPACE.set((self.base, identity(fd)))
        stack.callback(_NAMESPACE.reset, token)
        self._namespace_stable(store)
        if run is not None:
            self.coordinate_artifacts(stack, store, fd, run, shared=shared)
        self.admit(store)

    def accounting_coordinate(self, stack, store, run):
        """Advisory read coordination; never an operation admission."""

        if qualification.current() is not None:
            raise p.PolicyError("P5_TEST_AUTHORITY_FORBIDDEN")
        _repository(self.root, store)
        fd = stack.enter_context(relative_dir(store.root, self.base))
        require_private(fd)
        stack.enter_context(lock(fd, shared=True))
        token = _NAMESPACE.set((self.base, identity(fd)))
        stack.callback(_NAMESPACE.reset, token)
        self._namespace_stable(store)
        self.coordinate_artifacts(stack, store, fd, run, shared=True)
        self._namespace_stable(store)

    def accounting_owner(self, stack, store, run, *, at=None):
        """Exact provenance/reference read without creating an activation."""
        self.accounting_coordinate(stack, store, run)
        owner = self._verified_owner(store, run)
        # The producer namespace may have shared, non-private parents.  The
        # exact run directory is the protected boundary and is checked below.
        with relative_dir(store.root, self.base + "/" + run) as owned:
            require_private(owned)
            closure = references.inspect(store, owned, owner)
        self._namespace_stable(store)
        return {**owner, "reference_closure": closure}

    def coordinate_artifacts(self, stack, store, namespace, run, *, shared):
        fd = stack.enter_context(relative_dir(namespace, run_id(run), private=True))
        stack.enter_context(lock(fd, shared=shared))
        self._namespace_stable(store)
        with relative_dir(namespace, run, private=True) as current:
            if identity(current) != identity(fd):
                raise p.PolicyError("P4_REFERENCE_ROOT_CHANGED")

    def _namespace_stable(self, store):
        selected = _NAMESPACE.get()
        if selected is not None:
            with relative_dir(store.root, self.base) as current:
                if selected != (self.base, identity(current)):
                    raise p.PolicyError("P4_PRODUCER_NAMESPACE_CHANGED")

    def _verified_owner(self, store, run):
        run_id(run)
        _repository(self.root, store)
        reject_tracked(self.root / self.base / run)
        with relative_dir(store.root, self.base + "/" + run) as fd:
            require_private(fd)
            owner = record(fd, "owner.json", "p4-summary-owner")
            completed, evidence = _source_record(store.root, self.producer_id, run)
            payload = _payload(self.producer_id, run, completed, evidence)
            expected = {"schema_version": VERSION, "producer_id": self.producer_id,
                        "run_id": run, "completed_at": completed, "source_digest": evidence,
                        "workspace": workspace_identity(self.root, store.root),
                        "root_identity": p.digest(identity(fd)),
                        "payload_digest": hashlib.sha256(payload).hexdigest(), "profile": PROFILE}
            if owner != expected:
                raise p.PolicyError("P4_SUMMARY_PROVENANCE_CHANGED")
        return owner

    def reference_status(self, store, run, *, kind=None, intent=None, at=None):
        # Caller holds domain lock; namespace lock serializes with publication and apply.
        with relative_dir(store.root, self.base) as namespace, lock(namespace, shared=kind is None):
            require_private(namespace)
            owner = self._verified_owner(store, run)
            with relative_dir(namespace, run, private=True) as fd, lock(fd, shared=kind is None):
                result = (references.inspect(store, fd, owner) if kind is None else
                          references.hold(store, fd, owner, kind, intent, at))
        view = references.shared_view(owner, self.artifact_class,
            profile_reference_digest=result["contract_digest"], holds=result["holds"])
        return {"producer_id": self.producer_id, "run_id": run, **result,
                "shared_reference": view, "execution_authorization": False}

    def owner(self, store, run):
        recovery = _RECOVERY.get()
        if recovery is not None and recovery[1] != run:
            raise p.PolicyError("P4_RECOVERY_ORIGINAL_AUTHORITY_REQUIRED")
        self._namespace_stable(store)
        activation = self.admit(store)
        owner = self._verified_owner(store, run)
        with relative_dir(store.root, self.base + "/" + run) as fd:
            require_private(fd)
            closure = references.inspect(store, fd, owner)
        self._namespace_stable(store)
        return {**owner, "activation": activation, "reference_closure": closure}

    def members(self, owner):
        payload = _payload(self.producer_id, owner["run_id"], owner["completed_at"], owner["source_digest"])
        return [{"name": NAME, "type": "file", "size": len(payload),
                 "sha256": owner["payload_digest"]}]

    def metadata(self, owner):
        return [self.base + "/" + owner["run_id"] + "/owner.json",
                _source_path(self.producer_id, owner["run_id"])]

    def original_name(self, owner):
        return NAME

    def source(self, stack, store, owner, *, quarantine=False, allow_absent=False):
        if quarantine:
            raise p.PolicyError("P4_SUMMARY_QUARANTINE_UNSUPPORTED")
        relative = self.base + "/" + owner["run_id"]
        parent = stack.enter_context(relative_dir(store.root, relative))
        require_private(parent)
        if p.digest(identity(parent)) != owner["root_identity"]:
            raise p.PolicyError("P4_SUMMARY_ROOT_CHANGED")
        fd = stack.enter_context(open_member(parent, NAME, private=True))
        if os.fstat(fd).st_size > MAX_SUMMARY:
            raise p.PolicyError("P4_SUMMARY_SIZE_LIMIT")
        snapshot = tree.observe(fd, NAME)
        if snapshot["members"] != self.members(owner):
            raise p.PolicyError("P4_SUMMARY_PAYLOAD_CHANGED")
        path = relative + "/" + NAME
        return {"parent": parent, "name": NAME, "path": path, "fd": fd,
                "snapshot": snapshot, "allocated": snapshot["allocated"],
                "fingerprint": p.digest([owner, path, snapshot["fingerprint"]])}

    def stable(self, store, owner, source):
        if self.owner(store, owner["run_id"]) != owner:
            raise p.PolicyError("P4_SUMMARY_AUTHORITY_CHANGED")
        with ExitStack() as stack:
            current = self.source(stack, store, owner)
            if (identity(current["parent"]) != identity(source["parent"])
                    or identity(current["fd"]) != identity(source["fd"])
                    or current["snapshot"] != source["snapshot"]):
                raise p.PolicyError("P4_SUMMARY_SOURCE_CHANGED")

    def facts(self, owner, source, at):
        # Scope is the deterministic, isolated derivative only. Its upstream
        # receipt remains protected; no report/trace or runtime data is admitted.
        row = a.facts_row(self.producer_id, owner["run_id"], source["path"],
            "regenerable_scratch", at, schema=VERSION, source=p.digest(owner),
            state="completed", outcome="success", original="completed", existence="present",
            ownership="verified", containment="verified", sensitivity="routine",
            anchor=owner["completed_at"], evidence=[owner["source_digest"], p.digest(owner)],
            signals={**dict.fromkeys(p.SIGNAL_REASONS, False),
                     **{references.HOLDS[kind]: True for kind in owner["reference_closure"]["holds"]}})
        closure = owner["reference_closure"]
        view = references.shared_view(owner, self.artifact_class,
            profile_reference_digest=closure["contract_digest"], holds=closure["holds"])
        row["evidence_refs"] = sorted(set(row["evidence_refs"] + [closure["contract_digest"],
            view["digest"], *closure["holds"].values()]))
        row.update(reference_complete=closure["state"] in {"complete_empty", "complete_with_references"},
                   regeneration_verified=True, storage_tier="local_working")
        row["measurement"].update(apparent_bytes=source["snapshot"]["apparent"],
            allocated_bytes=source["allocated"], measured_scope="exact", measurement_status="current",
            allocation_identity=p.digest(identity(source["fd"])), disjoint=True, reason=None)
        return row, []
