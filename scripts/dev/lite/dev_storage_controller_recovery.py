"""Controller-owned terminal replay; no native promotion authority.

The persistent R03 evidence directory supplies a cooperative invocation
lease and immutable owner/terminal binding, not an execution journal.
Native effects are verified against the exact original grant journal.
Only fresh canonical controller runs opt in. Removed roots require an exact
pre-removal owner projection and the original P4 cleanup publication.
"""
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar
import fcntl
import os
from pathlib import Path
import re

import dev_storage_policy as p
import dev_storage_child_session as children
from dev_storage_authority import workspace_identity, reject_tracked
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private, open_member
from dev_storage_receipts import record, atomic_record, lock, exists
from dev_storage_p5_recovery import binding_digest, source_fence, wrapper_active
from dev_storage_runtime_recovery import component_proof, component_exists, resume_component
from dev_storage_artifact_recovery import require_unambiguous_publication
from dev_storage_protected import ROOT_OWNER, require_root_owner
from dev_storage_planning import now_utc

BASE = ".pocketlab-dev/qualification-components/r03-runs"
RUNS = ".pocketlab-dev/qualification-runs"
SOURCES = ".pocketlab-dev/qualification-components/sources"
OWNER = "owner.json"
READY = "p5-recovery-ready.json"
OWNER_TERMINAL = "p5-owner-terminal.json"
TERMINAL_SCHEMA = "p5-r03-controller-terminal-checkpoint"
NATIVE = "native-effects-started.json"
ACTIVATION = "native-activation-started.json"
REMOVAL = "pre-removal.json"
REMOVAL_SCHEMA = "p5-r03-controller-removal"
NATIVE_STATE = "candidate-review/state"
NATIVE_SCHEMA = "p5-r03-controller-native-intent"
CONTEXT = ContextVar("p5_r03_controller_invocation", default=None)


def journal_disposition(journal, manifest, intent):
    """Classify only native-owner terminal states; no runtime authority.

    The native journal is the authority for the terminal transition. The
    controller's observed original outcome is a separate consistency check.
    A terminal acknowledgement never upgrades a prior qualification result.
    """
    invalid = "P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED"
    if (journal.get("schema") != "pocketlab.backend-promotion-journal/v1"
            or journal.get("sanitized") is not True
            or journal.get("mode") != "live_isolated_qualification"
            or journal.get("grant_id") != intent["grant_id"]
            or journal.get("candidate_sha") != manifest["candidate_sha"]
            or journal.get("current_production_sha") != manifest["baseline_sha"]
            or type(journal.get("sequence")) is not int or journal["sequence"] < 1
            or journal.get("production_execution") is True
            or any(not isinstance(journal.get(key), str)
                   or not re.fullmatch(r"[a-f0-9]{64}", journal[key])
                   for key in ("handoff_sha256", "authorization_digest",
                               "recovery_authorization_digest"))):
        raise p.PolicyError(invalid)
    pair = journal.get("phase"), journal.get("status")
    recovery = manifest.get("recovery") or {}
    recovery_owner = recovery.get("owner") or {}
    health = journal.get("health") or {}
    healthy = (health.get("healthy") is True
               and type(health.get("consecutive_observations")) is int
               and health["consecutive_observations"] >= 3)
    if pair == ("committed", "committed"):
        cutover = manifest.get("cutover") or {}
        cutover_owner = cutover.get("owner") or {}
        generation = cutover_owner.get("generation") or {}
        if (cutover.get("status") != "PASS" or cutover_owner.get("status") != "committed"
                or generation.get("source_commit") != manifest["candidate_sha"]
                or generation.get("handoff_sha256") != journal["handoff_sha256"]
                or generation.get("runtime_convergence") != "confirmed"
                or journal.get("runtime_convergence") != "confirmed"
                or journal.get("production_execution") is not False
                or journal.get("qualification_execution") is not True
                or journal.get("claim_observed") is not True or not healthy
                or (recovery and not (recovery.get("status") == "NOT_RUN"
                                      and recovery.get("reason_code") == "already_terminal"
                                      and recovery_owner.get("disposition") == "candidate_committed"))):
            raise p.PolicyError(invalid)
        return "candidate_committed"
    if pair == ("rolled_back", "rolled_back"):
        finalization = journal.get("grant_finalization") or {}
        if (recovery.get("status") != "PASS" or recovery_owner.get("status") != "rolled_back"
                or recovery_owner.get("disposition") != "recovery_completed_and_verified"
                or journal.get("recovery_disposition") != "recovery_completed_and_verified"
                or finalization.get("status") != "failed_grant_finalized"
                or finalization.get("grant_id_present") is not True
                or finalization.get("finalization") != "failed"
                or finalization.get("sanitized") is not True or not healthy
                or (recovery.get("newer_writes") or {}).get("state") == "blocked"):
            raise p.PolicyError(invalid)
        return "recovery_completed_and_verified"
    # A journal's abort alone cannot prove a claimed grant was finalized.
    # Keep ambiguous pre-cutover aborts with claims protected.
    if pair == ("aborted_before_checkpoint", "aborted"):
        if (recovery.get("status") == "NOT_RUN"
                and recovery.get("reason_code") == "no_cutover_observed"
                and recovery_owner.get("status") == "aborted"
                and recovery_owner.get("disposition") == "no_cutover_observed"
                and journal.get("recovery_disposition") == "no_cutover_observed"
                and journal.get("claim_observed") is not True
                and journal.get("grant_finalization") is None
                and journal.get("grant_finalization_status") is None):
            return "no_cutover_observed"
    raise p.PolicyError(invalid)


class ControllerOwner:
    READY = READY

    def __init__(self, root):
        self.root = Path(root)

    def capture(self, run, native_root, candidate, baseline, tree, marker, *, assurance_contract_id=None):
        if native_root != self.root / RUNS / run or not re.fullmatch(r"[a-f0-9]{24}", run):
            raise p.PolicyError("P5_R03_CONTROLLER_SCOPE_INVALID")
        require_root_owner(native_root, "qualification-controller", run, candidate, marker)
        reject_tracked(self.root / BASE)
        with absolute_dir(self.root) as repo, relative_dir(repo, RUNS + "/" + run, private=True) as native:
            with relative_dir(repo, BASE, create=True) as namespace, lock(namespace):
                require_private(namespace)
                os.mkdir(run, 0o700, dir_fd=namespace)
                os.fsync(namespace)
                with relative_dir(namespace, run, private=True) as fd:
                    body = {"schema_version": "pocketlab-lite.p5-r03-controller-owner/v1",
                            "run_id": run, "workspace": workspace_identity(self.root, repo),
                            "source_commit": candidate, "source_tree": tree, "baseline_commit": baseline,
                            "native_root_digest": p.digest(identity(native)), "root_owner_digest": marker,
                            "root_digest": p.digest(identity(fd)), "created_at": now_utc(),
                            "execution_authorization": False}
                    if assurance_contract_id is not None:
                        body["assurance_contract_id"] = assurance_contract_id
                    atomic_record(fd, OWNER, body, schema="p5-r03-controller-owner")

    @contextmanager
    def open_run(self, root, value, *, shared=False):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, BASE + "/" + value["recovery"]["run_id"], private=True) as fd:
                # Stage commands can recheck P5 while holding this lease.
                # Never wait for the lease while holding admission: a busy
                # invocation returns immediately, preventing lock cycles.
                with lock(fd, shared=shared, timeout=0):
                    yield fd

    def owner_identity(self, fd, value):
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        if (owner["run_id"] != value["recovery"]["run_id"] or owner["workspace"] != value["workspace"]
                or (owner["source_commit"], owner["source_tree"]) != (value["source_head"], value["source_tree"])
                or owner["root_digest"] != p.digest(identity(fd))
                or p.instant(owner["created_at"]) < p.instant(value["created_at"])):
            raise p.PolicyError("P5_R03_CONTROLLER_SCOPE_INVALID")
        try:
            self.native_root(owner)
        except FileNotFoundError:
            self.removal(fd, value, owner, absent=True)
        return p.digest(owner), owner["root_digest"]

    def native_root(self, owner):
        run = owner["run_id"]
        root = self.root / RUNS / run
        with absolute_dir(self.root) as repo, relative_dir(repo, RUNS + "/" + run, private=True) as fd:
            if p.digest(identity(fd)) != owner["native_root_digest"]:
                raise p.PolicyError("P5_R03_CONTROLLER_ROOT_CHANGED")
        require_root_owner(root, "qualification-controller", run, owner["source_commit"], owner["root_owner_digest"])
        return root

    def validate_owner(self, fd, value):
        d = value["recovery"]
        if self.owner_identity(fd, value) != (d["owner_digest"], d["root_digest"]):
            raise p.PolicyError("P5_R03_OWNER_CHANGED")

    def check_locator(self, root, value, fd):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, BASE + "/" + value["recovery"]["run_id"], private=True) as again:
                if identity(again) != identity(fd):
                    raise p.PolicyError("P5_R03_OWNER_ROOT_CHANGED")
        self.validate_owner(fd, value)

    def manifest(self, fd, value):
        self.validate_owner(fd, value)
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        root = self.native_root(owner)
        with absolute_dir(root) as native:
            # The controller's existing manifest may be mode 644; its
            # enclosing native root is private and bounded. Do not expose it.
            from dev_storage_fs import read_bounded
            manifest = p.decode(read_bounded(native, "qualification-run.json", 512 * 1024, private=False))
        if ("assurance_contract_id" in owner or "assurance" in manifest):
            proof = manifest.get("assurance")
            if (not isinstance(proof, dict) or not owner.get("assurance_contract_id")
                    or proof.get("contract_id") != owner["assurance_contract_id"]
                    or not isinstance(proof.get("proposal"), dict)
                    or proof["proposal"].get("contract_id") != owner["assurance_contract_id"]):
                raise p.PolicyError("P5_R03_CONTROLLER_CONTRACT_CHANGED")
        if (manifest["schema"] != "pocketlab.coordinated-runtime-qualification/v2"
                or manifest["run_id"] != owner["run_id"] or manifest["run_root"] != str(root)
                or manifest["candidate_sha"] != owner["source_commit"] or manifest["baseline_sha"] != owner["baseline_commit"]
                or manifest.get("p4_storage_owner_digest") != owner["root_owner_digest"]
                or manifest.get("p5_reservation_id") != value["reservation_id"]
                or manifest.get("p5_r03") is not True or manifest["production_execution"] is not False
                or manifest["paths"]["evidence"] != "evidence"):
            raise p.PolicyError("P5_R03_CONTROLLER_SCOPE_INVALID")
        return manifest

    def snapshot(self, run):
        """Read the exact manifest under a shared, non-creating lease.

        Status never enters the mutation context or calls native owners.
        """
        from dev_storage_reservation import gate, current, exact
        from dev_storage_p5_recovery import qualification_fence
        qualification_fence()
        with gate(self.root, shared=True) as (admission, workspace):
            value = current(admission, workspace)
            exact(value, "qualification-controller", run["p5_reservation_id"], run["run_id"])
            source_fence(self.root, value)
            wrapper_active(value)  # boot and PID-reuse fence
            with self.open_run(self.root, value, shared=True) as fd:
                return self.manifest(fd, value)

    def _pre_start_terminal(self, fd, manifest, cleanup, native_proof):
        """Recognize only a retained terminal for a never-started run.

        A prepared controller is allowed to retain only the materialized
        preparation roles.  ``base_dir`` and ``runtime`` remain explicit
        unresolved declarations because the controller never started them;
        they must not be synthesized merely to satisfy terminal accounting.
        """
        from dev_storage_component_authority import CONTROLLER_RETAINED_ROLES

        services = manifest.get("services") if isinstance(manifest, dict) else None
        if (native_proof != {"disposition": "not_started"}
                or exists(fd, NATIVE) or exists(fd, ACTIVATION)
                or not isinstance(manifest, dict) or not isinstance(cleanup, dict)
                or manifest.get("phase") != "cleaned"
                or manifest.get("next_action") != "none"
                or manifest.get("status") != "BLOCKED"
                or not isinstance(services, dict) or services.get("started") is not False
                or manifest.get("startup") is not None
                or manifest.get("baseline_identity") is not None
                or manifest.get("cutover") is not None
                or manifest.get("recovery") is not None
                or cleanup.get("status") != "PASS"
                or cleanup.get("root_removed") is not False
                or not all(cleanup.get(key) is True for key in (
                    "run_owned_services_stopped", "candidate_review_services_stopped",
                    "trust_services_stopped", "runtime_services_stopped",
                    "assurance_key_removed"))
                or cleanup.get("prior_status") != manifest.get("status")
                or cleanup.get("qualification_status") != manifest.get("status")):
            return False
        components = cleanup.get("p4_terminal_components")
        if (not isinstance(components, dict)
                or components.get("root_state") != "retained"
                or not isinstance(components.get("components"), list)):
            return False
        rows = components["components"]
        by_role = {row.get("role"): row for row in rows if isinstance(row, dict)}
        if (len(by_role) != len(rows) or set(by_role) != set(CONTROLLER_RETAINED_ROLES)
                or len(rows) != len(CONTROLLER_RETAINED_ROLES)):
            return False
        for role, row in by_role.items():
            expected = "unresolved" if role in {"base_dir", "runtime"} else "retained"
            if row.get("disposition") != expected:
                return False
            if expected == "unresolved" and row.get("identity_digest") is not None:
                return False
            if expected == "retained" and not row.get("identity_digest"):
                return False
        return True

    @contextmanager
    def invocation(self, run, *, allow_pre_start_cleanup=False):
        from dev_storage_reservation import gate, current, exact, fence_p3
        from dev_storage_p5_recovery import qualification_fence
        qualification_fence()
        with ExitStack() as stack:
            with gate(self.root, shared=True) as (admission, workspace):
                value = current(admission, workspace)
                exact(value, "qualification-controller", run["p5_reservation_id"], run["run_id"])
                source_fence(self.root, value)
                # Check boot and reused preparation PID, but absence does
                # not terminate the controller's resumable workflow.
                if wrapper_active(value) and value["recovery"]["pid"] != os.getpid():
                    raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")
                fence_p3(self.root)
                fd = stack.enter_context(self.open_run(self.root, value))
                current_run = self.manifest(fd, value)
                if exists(fd, READY):
                    raise p.PolicyError("P5_R03_CONTROLLER_ALREADY_FINALIZED")
                if current_run["phase"] == "cleaned":
                    cleanup = current_run.get("cleanup")
                    retryable = (
                        current_run.get("status") == "BLOCKED"
                        and isinstance(cleanup, dict)
                        and cleanup.get("status") == "BLOCKED"
                        and cleanup.get("root_removed") is False
                        and cleanup.get("run_owned_services_stopped") is False
                        and current_run.get("cutover") is None
                        and current_run.get("recovery") is None
                        and not exists(fd, OWNER_TERMINAL)
                        and not exists(fd, REMOVAL)
                        and not exists(fd, NATIVE)
                        and not exists(fd, ACTIVATION)
                    )
                    pre_start_retryable = (
                        allow_pre_start_cleanup
                        and self._pre_start_terminal(
                            fd, current_run, cleanup, {"disposition": "not_started"})
                        and not exists(fd, OWNER_TERMINAL)
                        and not exists(fd, REMOVAL)
                    )
                    if not (retryable or pre_start_retryable):
                        raise p.PolicyError("P5_R03_CONTROLLER_ALREADY_FINALIZED")
            token = CONTEXT.set((self.root, fd, value))
            try:
                yield current_run
            finally:
                CONTEXT.reset(token)

    @contextmanager
    def native_state(self, fd, value, manifest):
        if (manifest.get("candidate_review") or {}).get("state") != NATIVE_STATE:
            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        with absolute_dir(self.native_root(owner)) as native, relative_dir(native, NATIVE_STATE) as state:
            info = os.fstat(state)
            if info.st_uid != os.geteuid() or info.st_mode & 0o022:
                raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
            yield state

    def expected_intent(self, fd, value, manifest, grant, stage):
        if not isinstance(grant, str) or not re.fullmatch(r"[a-f0-9]{32}", grant):
            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
        with self.native_state(fd, value, manifest) as state:
            return {"schema_version": "pocketlab-lite.p5-r03-controller-native-intent/v1",
                    "run_id": value["recovery"]["run_id"], "reservation_id": value["reservation_id"],
                    "binding_digest": binding_digest(value), "grant_id": grant,
                    "state_digest": p.digest(identity(state)), "stage": stage,
                    "execution_authorization": False}

    def mark_native(self, fd, value, grant, *, activation=False):
        manifest = self.manifest(fd, value)
        expected = self.expected_intent(fd, value, manifest, grant, "prepare")
        if exists(fd, NATIVE):
            if record(fd, NATIVE, NATIVE_SCHEMA) != expected:
                raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
        elif activation:
            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
        else:
            atomic_record(fd, NATIVE, expected, schema=NATIVE_SCHEMA)
        if activation:
            active = {**expected, "stage": "activation"}
            if exists(fd, ACTIVATION):
                if record(fd, ACTIVATION, NATIVE_SCHEMA) != active:
                    raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
            else:
                atomic_record(fd, ACTIVATION, active, schema=NATIVE_SCHEMA)

    def native_proof(self, fd, value, manifest):
        if not exists(fd, NATIVE):
            if exists(fd, ACTIVATION) or manifest.get("cutover") or manifest.get("recovery"):
                raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
            return {"disposition": "not_started"}
        # Historical marker-only receipts cannot establish operation lineage.
        intent = record(fd, NATIVE)
        expected = self.expected_intent(fd, value, manifest, intent.get("grant_id"), "prepare")
        if intent != expected:
            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
        p.validate_schema(NATIVE_SCHEMA, intent)
        activated = exists(fd, ACTIVATION)
        if activated and record(fd, ACTIVATION, NATIVE_SCHEMA) != {**intent, "stage": "activation"}:
            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
        with self.native_state(fd, value, manifest) as state:
            if p.digest(identity(state)) != intent["state_digest"]:
                raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
            # Read only the exact grant journal, never scan other grants.
            # A native prepare/activation still holding the original lock
            # is not a terminal owner. Never create or truncate that lock.
            journal = None
            grant_directory = False
            try:
                with relative_dir(state, "backend-runtime") as backend, ExitStack() as stack:
                    if exists(backend, "promotion.lock"):
                        lease = stack.enter_context(open_member(backend, "promotion.lock"))
                        info = os.fstat(lease)
                        if info.st_uid != os.geteuid() or info.st_nlink != 1 or info.st_mode & 0o022:
                            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
                        try:
                            fcntl.flock(lease, fcntl.LOCK_SH | fcntl.LOCK_NB)
                        except BlockingIOError as exc:
                            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED") from exc
                    try:
                        with relative_dir(backend, "promotions/" + intent["grant_id"]) as grant:
                            grant_directory = True
                            journal = record(grant, "journal.json")
                    except FileNotFoundError:
                        pass
            except FileNotFoundError:
                pass
            if not activated:
                if grant_directory or journal is not None or manifest.get("recovery"):
                    raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
                return {"disposition": "activation_not_started", "intent_digest": p.digest(intent)}
            if journal is None:
                raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
            disposition = journal_disposition(journal, manifest, intent)
            return {"disposition": disposition, "intent_digest": p.digest(intent),
                    "journal_digest": p.digest(journal)}

    def removal(self, fd, value, owner, *, absent):
        receipt = record(fd, REMOVAL, REMOVAL_SCHEMA)
        if (receipt["binding_digest"] != binding_digest(value)
                or receipt["owner_digest"] != p.digest(owner)
                or receipt["run_id"] != owner["run_id"]):
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
        with absolute_dir(self.root) as repo, relative_dir(repo, RUNS) as parent:
            if p.digest(identity(parent)) != receipt["parent_digest"]:
                raise p.PolicyError("P5_R03_CONTROLLER_ROOT_CHANGED")
            if absent and exists(parent, owner["run_id"]):
                raise p.PolicyError("P5_R03_CONTROLLER_ROOT_CHANGED")
        return receipt

    def capture_removal(self, fd, value, run):
        """Original cleanup owner only; preserve proof before deleting its root."""
        from dev_storage_component_authority import CONTROLLER_RETAINED_ROLES
        if CONTEXT.get() != (self.root, fd, value):
            raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
        self.check_locator(self.root, value, fd)
        manifest = self.manifest(fd, value)
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        cleanup = manifest["cleanup"]
        inventory = cleanup["p4_protected_components"]
        roles = [row["role"] for row in inventory["components"]]
        if (manifest["phase"] != "cleaned" or manifest["next_action"] != "none"
                or cleanup != run["cleanup"] or cleanup["root_removed"] is not False
                or cleanup["status"] != "PASS"
                or not all(cleanup.get(key) is True for key in
                    ("run_owned_services_stopped", "candidate_review_services_stopped",
                     "trust_services_stopped", "runtime_services_stopped", "assurance_key_removed"))
                or cleanup["prior_status"] != manifest["status"]
                or cleanup["qualification_status"] != manifest["status"]
                or inventory["producer_id"] != value["producer_id"]
                or inventory["run_id"] != owner["run_id"]
                or inventory["source_commit"] != owner["source_commit"]
                or inventory["source_tree"] != owner["source_tree"]
                or inventory["baseline_commit"] != owner["baseline_commit"]
                or inventory["root_identity"] != owner["native_root_digest"]
                or inventory["root_owner_digest"] != owner["root_owner_digest"]
                or inventory["keep_root"] is not False
                or inventory["quiescence_observed"] is not True
                or set(roles) != set(CONTROLLER_RETAINED_ROLES) or len(roles) != len(set(roles))
                or any(row["path_state"] != "present" or row["ownership"] != "producer-declared"
                       or not row["identity_digest"] for row in inventory["components"])):
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
        process = children.process(os.getpid())
        if not process or process["zombie"]:
            raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
        native_proof = self.native_proof(fd, value, manifest)
        with absolute_dir(self.root) as repo, relative_dir(repo, RUNS) as parent:
            body = {"schema_version": "pocketlab-lite.p5-r03-controller-removal/v1",
                    "binding_digest": binding_digest(value), "owner_digest": p.digest(owner),
                    "run_id": owner["run_id"], "parent_digest": p.digest(identity(parent)),
                    "cleanup": cleanup, "outcome": manifest["status"], "native_proof": native_proof,
                    "finalizer_pid": os.getpid(), "finalizer_start_ticks": process["start_ticks"],
                    "execution_authorization": False}
            atomic_record(fd, REMOVAL, body, schema=REMOVAL_SCHEMA)
        # A durable projection is not authority to delete; the caller is
        # still the original native cleanup owner.

    def sync_removed_parent(self, fd, value):
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        projection = self.removal(fd, value, owner, absent=True)
        with absolute_dir(self.root) as repo, relative_dir(repo, RUNS) as parent:
            if p.digest(identity(parent)) != projection["parent_digest"] or exists(parent, owner["run_id"]):
                raise p.PolicyError("P5_R03_CONTROLLER_ROOT_CHANGED")
            os.fsync(parent)

    def cleanup_projection(self, fd, value):
        self.validate_owner(fd, value)
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        if exists(fd, REMOVAL):
            from dev_storage_component_authority import reconcile_terminal_inventory
            projection = self.removal(fd, value, owner, absent=True)
            cleanup = dict(projection["cleanup"])
            cleanup["root_removed"] = True
            cleanup["p4_terminal_components"] = reconcile_terminal_inventory(
                cleanup["p4_protected_components"], root_removed=True, root_absence_observed=True)
            outcome = projection["outcome"]
            native_proof = projection["native_proof"]
            evidence = projection
            root_state = "removed"
        else:
            manifest = self.manifest(fd, value)
            native_proof = self.native_proof(fd, value, manifest)
            if manifest["phase"] != "cleaned" or manifest["next_action"] != "none":
                raise p.PolicyError("P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED")
            cleanup = manifest["cleanup"]
            outcome = manifest["status"]
            evidence = manifest
            root_state = "retained"
        components = cleanup["p4_terminal_components"]
        p.validate_schema("p4-component-terminal", components)
        pre_start_terminal = (
            root_state == "retained"
            and self._pre_start_terminal(fd, manifest, cleanup, native_proof)
        ) if root_state == "retained" else False
        quiescence = cleanup["p4_quiescence"]
        if (cleanup["status"] != "PASS" or not all(cleanup.get(k) is True for k in
                ("run_owned_services_stopped", "candidate_review_services_stopped", "trust_services_stopped",
                 "runtime_services_stopped", "assurance_key_removed"))
                or cleanup["root_removed"] is not (root_state == "removed")
                or cleanup["qualification_status"] != outcome
                or cleanup["prior_status"] != outcome
                or components["run_id"] != owner["run_id"] or components["producer_id"] != value["producer_id"]
                or components["source_commit"] != owner["source_commit"] or components["source_tree"] != owner["source_tree"]
                or components["root_owner_digest"] != owner["root_owner_digest"]
                or components["root_identity"] != owner["native_root_digest"]
                or components["root_state"] != root_state
                or components["baseline_commit"] != owner["baseline_commit"]
                or (not pre_start_terminal
                    and any(row["disposition"] != root_state for row in components["components"]))
                or quiescence["run_id"] != owner["run_id"] or quiescence["root_identity"] != owner["native_root_digest"]
                or quiescence["boot_identity"] != value["recovery"]["boot"]
                or quiescence["same_uid_samples"] != 2 or quiescence["observed_root_references"] is not False):
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
        from dev_storage_component_authority import CONTROLLER_RETAINED_ROLES
        roles = [row["role"] for row in components["components"]]
        if set(roles) != set(CONTROLLER_RETAINED_ROLES) or len(roles) != len(set(roles)):
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
        return {"run_id": owner["run_id"], "cleanup": cleanup}, evidence, native_proof, outcome

    def sync_native_manifest(self, fd, value):
        with absolute_dir(self.root / RUNS / value["recovery"]["run_id"]) as native:
            with open_member(native, "qualification-run.json") as manifest_fd:
                os.fsync(manifest_fd)
            os.fsync(native)

    def checkpoint_body(self, fd, value, finalizer):
        terminal, evidence, native_proof, outcome = self.cleanup_projection(fd, value)
        return {"schema_version": "pocketlab-lite.p5-r03-controller-terminal-checkpoint/v1",
                "reservation_id": value["reservation_id"], "binding_digest": binding_digest(value),
                "terminal_digest": p.digest(terminal), "effects_digest": p.digest([evidence, native_proof]),
                "outcome": outcome, "finalizer_pid": finalizer["finalizer_pid"],
                "finalizer_start_ticks": finalizer["finalizer_start_ticks"], "execution_authorization": False}

    def capture_terminal(self, fd, value, run):
        if CONTEXT.get() != (self.root, fd, value):
            raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
        self.check_locator(self.root, value, fd)
        terminal, _, _, _ = self.cleanup_projection(fd, value)
        if run["cleanup"] != terminal["cleanup"]:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        process = children.process(os.getpid())
        if not process or process["zombie"]:
            raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
        finalizer = {"finalizer_pid": os.getpid(), "finalizer_start_ticks": process["start_ticks"]}
        if exists(fd, REMOVAL):
            owner = record(fd, OWNER, "p5-r03-controller-owner")
            removal = self.removal(fd, value, owner, absent=True)
            if any(removal[k] != v for k, v in finalizer.items()):
                raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
            self.sync_removed_parent(fd, value)
        else:
            self.sync_native_manifest(fd, value)
        atomic_record(fd, OWNER_TERMINAL, self.checkpoint_body(fd, value, finalizer), schema=TERMINAL_SCHEMA)

    def terminal_checkpoint(self, fd, value):
        checkpoint = record(fd, OWNER_TERMINAL, TERMINAL_SCHEMA)
        if checkpoint != self.checkpoint_body(fd, value, checkpoint):
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        return checkpoint

    def terminal(self, fd, value):
        terminal, evidence, native_proof, outcome = self.cleanup_projection(fd, value)
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        cleanup = terminal["cleanup"]
        if exists(fd, OWNER_TERMINAL):
            self.terminal_checkpoint(fd, value)
        with absolute_dir(self.root) as repo, relative_dir(repo, SOURCES) as sources:
            source = record(sources, owner["run_id"] + ".json", "p4-controller-cleanup-source")
        if (source["run_id"] != owner["run_id"] or source["source_commit"] != owner["source_commit"]
                or source["baseline_commit"] != owner["baseline_commit"] or source["workspace"] != value["workspace"]
                or source["root_owner_digest"] != owner["root_owner_digest"] or source["cleanup_digest"] != p.digest(cleanup)
                or source["services_stopped"] is not True):
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
        return terminal, p.digest([evidence, source, native_proof]), outcome

    def expected_ready(self, fd, value, finalizer):
        terminal, effects, outcome = self.terminal(fd, value)
        return {"schema_version": "pocketlab-lite.p5-r03-controller-ready/v1",
                "reservation_id": value["reservation_id"], "binding_digest": binding_digest(value),
                "terminal_digest": p.digest(terminal), "effects_digest": effects, "outcome": outcome,
                "finalizer_pid": finalizer["finalizer_pid"], "finalizer_start_ticks": finalizer["finalizer_start_ticks"],
                "execution_authorization": False}

    def publish_ready(self, fd, value):
        current = CONTEXT.get()
        if current is None or current != (self.root, fd, value):
            raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
        process = children.process(os.getpid())
        if not process or process["zombie"]:
            raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
        self.check_locator(self.root, value, fd)
        component_proof(self.root, "qualification-controller", value["recovery"]["run_id"])
        body = self.expected_ready(fd, value, {"finalizer_pid": os.getpid(),
                                               "finalizer_start_ticks": process["start_ticks"]})
        # Existing manifest writer did not fsync its replacement. Persist
        # the exact retained manifest before committing the R03 marker.
        if exists(fd, OWNER_TERMINAL):
            checkpoint = self.terminal_checkpoint(fd, value)
            if (body["finalizer_pid"], body["finalizer_start_ticks"]) != (checkpoint["finalizer_pid"], checkpoint["finalizer_start_ticks"]):
                raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        if exists(fd, REMOVAL):
            self.sync_removed_parent(fd, value)
            owner = record(fd, OWNER, "p5-r03-controller-owner")
            projection = self.removal(fd, value, owner, absent=True)
            if (body["finalizer_pid"], body["finalizer_start_ticks"]) != (projection["finalizer_pid"], projection["finalizer_start_ticks"]):
                raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        else:
            with absolute_dir(self.root / RUNS / value["recovery"]["run_id"]) as native:
                with open_member(native, "qualification-run.json") as manifest_fd:
                    os.fsync(manifest_fd)
                os.fsync(native)
        atomic_record(fd, READY, body, schema="p5-r03-controller-ready")

    def authorize_finalizer(self, fd, value, *, normal, allow_missing=False):
        if not exists(fd, READY):
            if allow_missing and not normal and exists(fd, OWNER_TERMINAL):
                ready = self.terminal_checkpoint(fd, value)
            elif allow_missing and not normal and exists(fd, REMOVAL):
                owner = record(fd, OWNER, "p5-r03-controller-owner")
                ready = self.removal(fd, value, owner, absent=True)
            elif exists(fd, NATIVE):
                raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
            else:
                raise p.PolicyError("P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED")
        else:
            ready = record(fd, READY, "p5-r03-controller-ready")
        process = children.process(ready["finalizer_pid"])
        if process is not None and process["start_ticks"] != ready["finalizer_start_ticks"]:
            raise p.PolicyError("P5_R03_PID_REUSED")
        live = process is not None and not process["zombie"]
        if normal:
            if not live or ready["finalizer_pid"] != os.getpid():
                raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
        elif live:
            raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")

    def verified_ready(self, fd, value):
        ready = record(fd, READY, "p5-r03-controller-ready")
        finalizer = ready
        if exists(fd, OWNER_TERMINAL):
            finalizer = self.terminal_checkpoint(fd, value)
        elif exists(fd, REMOVAL):
            owner = record(fd, OWNER, "p5-r03-controller-owner")
            finalizer = self.removal(fd, value, owner, absent=True)
        if ready != self.expected_ready(fd, value, finalizer):
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        terminal, _, self.original_outcome = self.terminal(fd, value)
        if p.digest(terminal) != ready["terminal_digest"]:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        return terminal

    def verify_effects(self, fd, value):
        from dev_storage_run_quiescence import guarded
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        component_proof(self.root, "qualification-controller", owner["run_id"])
        if exists(fd, REMOVAL):
            self.removal(fd, value, owner, absent=True)
        elif guarded(self.native_root(owner), owner["run_id"]) is None:
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")

    def prove_stopped_incomplete(self, fd, value):
        require_unambiguous_publication(fd)
        if not (exists(fd, OWNER_TERMINAL) or exists(fd, REMOVAL)):
            raise p.PolicyError("P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED")
        self.authorize_finalizer(fd, value, normal=False, allow_missing=True)
        if exists(fd, OWNER_TERMINAL):
            self.terminal_checkpoint(fd, value)
        else:
            # Historical pre-removal-only receipt still requires original
            # post-removal P4 publication. Absence alone is not proof.
            self.terminal(fd, value)

    def finalize_incomplete(self, fd, value, *, root):
        if Path(root) != self.root:
            raise p.PolicyError("P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED")
        self.prove_stopped_incomplete(fd, value)
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        if exists(fd, OWNER_TERMINAL):
            checkpoint = self.terminal_checkpoint(fd, value)
            terminal, _, _, _ = self.cleanup_projection(fd, value)
            if exists(fd, REMOVAL):
                self.sync_removed_parent(fd, value)
            else:
                from dev_storage_run_quiescence import guarded
                if guarded(self.native_root(owner), owner["run_id"]) is None:
                    raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
                self.sync_native_manifest(fd, value)
            # Only an original post-cleanup checkpoint can resume absent P4
            # source publication. An existing component with a missing source
            # is conflicting history, not a repair/adoption opportunity.
            from dev_storage_component_authority import publish_controller_source
            present = component_exists(root, "qualification-controller", owner["run_id"])
            if present:
                self.terminal(fd, value)
            else:
                publish_controller_source(root, {"run_id": owner["run_id"],
                    "candidate_sha": owner["source_commit"], "baseline_sha": owner["baseline_commit"],
                    "p4_storage_owner_digest": owner["root_owner_digest"], "cleanup": terminal["cleanup"]})
            resume_component(root, "qualification-controller", owner["run_id"])
        else:
            checkpoint = self.removal(fd, value, owner, absent=True)
            self.sync_removed_parent(fd, value)
        self.verify_effects(fd, value)
        atomic_record(fd, READY, self.expected_ready(fd, value, checkpoint), schema="p5-r03-controller-ready")

    def outcome(self, terminal):
        return self.original_outcome

    def notify(self, root):
        from dev_storage_admission import notify_many
        notify_many(root, "qualification", "controller-summaries")


def require_invocation(run):
    if run.get("p5_r03"):
        current = CONTEXT.get()
        if current is None:
            raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
        root, _, value = current
        if (value["reservation_id"] != run.get("p5_reservation_id")
                or value["recovery"]["run_id"] != run.get("run_id")
                or value["source_head"] != run.get("candidate_sha")
                or str(root / RUNS / value["recovery"]["run_id"]) != run.get("run_root")):
            raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")


def mark_native_operation(run, grant, *, activation=False):
    if not run.get("p5_r03"):
        return
    require_invocation(run)
    root, fd, value = CONTEXT.get()
    ControllerOwner(root).mark_native(fd, value, grant, activation=activation)


def require_recovery_lineage(run, journal):
    if not run.get("p5_r03"):
        return
    require_invocation(run)
    root, fd, value = CONTEXT.get()
    owner = ControllerOwner(root)
    manifest = owner.manifest(fd, value)
    intent = record(fd, NATIVE, NATIVE_SCHEMA)
    expected = owner.expected_intent(fd, value, manifest, intent["grant_id"], "prepare")
    if (intent != expected
            or record(fd, ACTIVATION, NATIVE_SCHEMA) != {**intent, "stage": "activation"}
            or Path(journal) != root / RUNS / run["run_id"] / NATIVE_STATE /
               "backend-runtime" / "promotions" / intent["grant_id"] / "journal.json"):
        raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")


def require_native_terminal(run):
    if not run.get("p5_r03"):
        return
    require_invocation(run)
    root, fd, value = CONTEXT.get()
    owner = ControllerOwner(root)
    owner.native_proof(fd, value, owner.manifest(fd, value))


def require_candidate_state_replaceable(run):
    if run.get("p5_r03"):
        require_invocation(run)
        _, fd, _ = CONTEXT.get()
        if exists(fd, NATIVE) or exists(fd, ACTIVATION):
            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")


def capture_cleanup_removal(run):
    require_invocation(run)
    root, fd, value = CONTEXT.get()
    ControllerOwner(root).capture_removal(fd, value, run)


def capture_cleanup_terminal(run):
    require_invocation(run)
    root, fd, value = CONTEXT.get()
    ControllerOwner(root).capture_terminal(fd, value, run)


def publish_cleanup_ready(root, run):
    require_invocation(run)
    current = CONTEXT.get()
    if current is None:
        raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
    bound_root, fd, value = current
    if Path(root) != bound_root:
        raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
    ControllerOwner(root).publish_ready(fd, value)
