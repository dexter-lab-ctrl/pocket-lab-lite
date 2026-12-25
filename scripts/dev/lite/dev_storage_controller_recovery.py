"""Controller-owned pre-cutover terminal replay; no native promotion authority.

The controller is multi-invocation. Its persistent R03 evidence directory is
an exact cooperative invocation lease and immutable owner/terminal binding,
not a new execution journal. Only fresh canonical controller runs opt in.
Native cutover/recovery involvement and root removal are deliberately fenced.
"""
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar
import os
from pathlib import Path
import re

import dev_storage_policy as p
import dev_storage_child_session as children
from dev_storage_authority import workspace_identity, reject_tracked
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private
from dev_storage_receipts import record, atomic_record, lock, exists
from dev_storage_p5_recovery import binding_digest, source_fence, wrapper_active
from dev_storage_runtime_recovery import component_proof
from dev_storage_protected import ROOT_OWNER, require_root_owner
from dev_storage_planning import now_utc

BASE = ".pocketlab-dev/qualification-components/r03-runs"
RUNS = ".pocketlab-dev/qualification-runs"
SOURCES = ".pocketlab-dev/qualification-components/sources"
OWNER = "owner.json"
READY = "p5-recovery-ready.json"
NATIVE = "native-effects-started.json"
CONTEXT = ContextVar("p5_r03_controller_invocation", default=None)


class ControllerOwner:
    READY = READY

    def __init__(self, root):
        self.root = Path(root)

    def capture(self, run, native_root, candidate, baseline, tree, marker):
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
        self.native_root(owner)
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

    @contextmanager
    def invocation(self, run, *, native=False):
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
                if current_run["phase"] == "cleaned" or exists(fd, READY):
                    raise p.PolicyError("P5_R03_CONTROLLER_ALREADY_FINALIZED")
                if native and not exists(fd, NATIVE):
                    atomic_record(fd, NATIVE, {"run_id": run["run_id"], "reservation_id": value["reservation_id"],
                                                "execution_authorization": False})
            token = CONTEXT.set((self.root, fd, value))
            try:
                yield current_run
            finally:
                CONTEXT.reset(token)

    def terminal(self, fd, value):
        manifest = self.manifest(fd, value)
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        if exists(fd, NATIVE):
            # Even a later process exit or cleanup cannot independently
            # resolve a native operation. Keep the original scoped owner.
            raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
        if manifest["phase"] != "cleaned" or manifest["next_action"] != "none":
            raise p.PolicyError("P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED")
        cleanup = manifest["cleanup"]
        components = cleanup["p4_terminal_components"]
        p.validate_schema("p4-component-terminal", components)
        quiescence = cleanup["p4_quiescence"]
        if (cleanup["status"] != "PASS" or not all(cleanup.get(k) is True for k in
                ("run_owned_services_stopped", "candidate_review_services_stopped", "trust_services_stopped",
                 "runtime_services_stopped", "assurance_key_removed"))
                or cleanup["root_removed"] is not False
                or cleanup["qualification_status"] != manifest["status"]
                or cleanup["prior_status"] != manifest["status"]
                or manifest.get("cutover") or manifest.get("recovery")
                or components["run_id"] != owner["run_id"] or components["producer_id"] != value["producer_id"]
                or components["source_commit"] != owner["source_commit"] or components["source_tree"] != owner["source_tree"]
                or components["root_owner_digest"] != owner["root_owner_digest"]
                or components["root_identity"] != owner["native_root_digest"]
                or components["root_state"] != "retained"
                or any(row["disposition"] == "unresolved" for row in components["components"])
                or quiescence["run_id"] != owner["run_id"] or quiescence["root_identity"] != owner["native_root_digest"]
                or quiescence["boot_identity"] != value["recovery"]["boot"]
                or quiescence["same_uid_samples"] != 2 or quiescence["observed_root_references"] is not False):
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
        with absolute_dir(self.root) as repo, relative_dir(repo, SOURCES) as sources:
            source = record(sources, owner["run_id"] + ".json", "p4-controller-cleanup-source")
        if (source["run_id"] != owner["run_id"] or source["source_commit"] != owner["source_commit"]
                or source["baseline_commit"] != owner["baseline_commit"] or source["workspace"] != value["workspace"]
                or source["root_owner_digest"] != owner["root_owner_digest"] or source["cleanup_digest"] != p.digest(cleanup)
                or source["services_stopped"] is not True):
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")
        terminal = {"run_id": owner["run_id"], "cleanup": cleanup}
        return terminal, p.digest([manifest, source]), manifest["status"]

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
        from dev_storage_fs import open_member
        with absolute_dir(self.root / RUNS / value["recovery"]["run_id"]) as native:
            with open_member(native, "qualification-run.json") as manifest_fd:
                os.fsync(manifest_fd)
            os.fsync(native)
        atomic_record(fd, READY, body, schema="p5-r03-controller-ready")

    def authorize_finalizer(self, fd, value, *, normal):
        if not exists(fd, READY):
            if exists(fd, NATIVE):
                raise p.PolicyError("P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED")
            raise p.PolicyError("P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED")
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
        if ready != self.expected_ready(fd, value, ready):
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        terminal, _, self.original_outcome = self.terminal(fd, value)
        if p.digest(terminal) != ready["terminal_digest"]:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        return terminal

    def verify_effects(self, fd, value):
        from dev_storage_run_quiescence import guarded
        owner = record(fd, OWNER, "p5-r03-controller-owner")
        component_proof(self.root, "qualification-controller", owner["run_id"])
        if guarded(self.native_root(owner), owner["run_id"]) is None:
            raise p.PolicyError("P5_R03_CONTROLLER_TERMINAL_UNPROVEN")

    def prove_stopped_incomplete(self, fd, value):
        raise p.PolicyError("P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED")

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


def publish_cleanup_ready(root, run):
    require_invocation(run)
    current = CONTEXT.get()
    if current is None:
        raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
    bound_root, fd, value = current
    if Path(root) != bound_root:
        raise p.PolicyError("P5_R03_CONTROLLER_INVOCATION_REQUIRED")
    ControllerOwner(root).publish_ready(fd, value)
