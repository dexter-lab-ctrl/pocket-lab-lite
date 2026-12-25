"""Exact documentation owner recovery. Never runs or stops a documentation server.

The P1A manifest is mutable; a private immutable snapshot binds its stable
ownership fields and native scratch custody before launch. Existing terminal
receipt and v2 drain evidence remain authoritative. Recovery never deletes
scratch, rewrites the lifecycle manifest or republishes reports.
"""
from contextlib import contextmanager
import fcntl
from pathlib import Path

import dev_storage_policy as p
import dev_storage_child_session as children
import docs_scratch_lifecycle as lifecycle
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private, open_member
from dev_storage_receipts import record, atomic_record, lock
from dev_storage_p5_recovery import binding_digest

BASE = ".pocketlab-dev/validation/docs-scratch"
OWNER = "p5-r03-docs-owner.json"
READY = "p5-recovery-ready.json"
STABLE = ("schema_version", "producer", "run_id", "created_at", "repository",
          "scratch_root", "owned_scratch_path", "owned_scratch_name",
          "persistent_evidence_path", "persistent_reports_path",
          "persistent_diagnostics_path", "owner_process", "p4_child_session_contract")


class DocsOwner:
    READY = READY

    def __init__(self, root):
        self.root = Path(root)

    def manifest(self, run):
        with absolute_dir(self.root) as repo, relative_dir(repo, BASE + "/manifests") as fd:
            return record(fd, run + ".json", limit=lifecycle.MAX_MANIFEST_BYTES)

    @contextmanager
    def open_run(self, root, value, *, shared=False):
        run = value["recovery"]["run_id"]
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, BASE + "/runs/" + run) as fd, lock(fd, shared=shared):
                require_private(fd)
                # Reuse the existing P1A manifest lock without O_CREAT or
                # indefinite waiting. The wrapper never takes P5 under it.
                with relative_dir(repo, BASE + "/manifests") as manifests, open_member(
                        manifests, run + ".json.lock", private=True) as lease:
                    try:
                        fcntl.flock(lease, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
                    except BlockingIOError as exc:
                        raise p.PolicyError("P5_R03_DOCS_MANIFEST_BUSY") from exc
                    try:
                        yield fd
                    finally:
                        fcntl.flock(lease, fcntl.LOCK_UN)

    def scope(self, manifest, run):
        evidence = self.root / BASE / "runs" / run
        scratch = Path(manifest["scratch_root"])
        owned = scratch / "playwright" / ("docs-" + run[:6])
        if (manifest["run_id"] != run or manifest["producer"] != lifecycle.PRODUCER
                or manifest["schema_version"] != lifecycle.SCHEMA_VERSION
                or manifest["repository"]["repository_root"] != str(self.root)
                or manifest["repository"]["repository"] != lifecycle.REPOSITORY
                or manifest["owned_scratch_name"] != owned.name
                or manifest["owned_scratch_path"] != str(owned)
                or manifest["persistent_evidence_path"] != str(evidence)
                or manifest["persistent_reports_path"] != str(evidence / "reports")
                or manifest["persistent_diagnostics_path"] != str(evidence / "diagnostics")
                or manifest["p4_child_session_contract"] != children.VERSION):
            raise p.PolicyError("P5_R03_DOCS_OWNER_SCOPE_INVALID")
        return owned

    def scratch_identity(self, manifest, run, *, removed=False):
        owned = self.scope(manifest, run)
        with absolute_dir(owned.parent) as parent:
            native_parent = p.digest(identity(parent))
            try:
                with relative_dir(parent, owned.name, private=True) as fd:
                    native = p.digest(identity(fd))
                    device = p.digest({"device": identity(fd)["device"]})
            except FileNotFoundError:
                if not removed:
                    raise
                return native_parent, None, None
            if removed:
                raise p.PolicyError("P5_R03_DOCS_SCRATCH_CHANGED")
            return native_parent, native, device

    def capture_owner(self, run):
        manifest = self.manifest(run)
        parent, scratch, device = self.scratch_identity(manifest, run)
        with absolute_dir(self.root) as repo, relative_dir(repo, BASE + "/runs/" + run) as fd, lock(fd):
            require_private(fd)
            body = {"schema_version": "pocketlab-lite.p5-r03-docs-owner/v1",
                    "run_id": run, "manifest_digest": p.digest({k: manifest[k] for k in STABLE}),
                    "root_digest": p.digest(identity(fd)), "scratch_parent_digest": parent,
                    "scratch_digest": scratch, "filesystem_digest": device,
                    "execution_authorization": False}
            atomic_record(fd, OWNER, body, schema="p5-r03-docs-owner")

    def owner_identity(self, fd, value):
        d = value["recovery"]
        run = d["run_id"]
        manifest = self.manifest(run)
        self.scope(manifest, run)
        snapshot = record(fd, OWNER, "p5-r03-docs-owner")
        process = manifest["owner_process"]
        if (snapshot["run_id"] != run or snapshot["root_digest"] != p.digest(identity(fd))
                or snapshot["manifest_digest"] != p.digest({k: manifest[k] for k in STABLE})
                or snapshot["filesystem_digest"] not in value["filesystems"]
                or manifest["repository"]["head_sha"] != value["source_head"]
                or not process.get("identity_reliable") or process["pid"] != d["pid"]
                or process["start_identity"] != "proc-start:" + str(d["start_ticks"])
                or p.instant(manifest["created_at"]) < p.instant(value["created_at"])):
            raise p.PolicyError("P5_R03_DOCS_OWNER_SCOPE_INVALID")
        removed = manifest.get("cleanup", {}).get("removed_owned_scratch") is True
        parent, scratch, device = self.scratch_identity(manifest, run, removed=removed)
        if (parent != snapshot["scratch_parent_digest"]
                or (not removed and (scratch, device) !=
                    (snapshot["scratch_digest"], snapshot["filesystem_digest"]))):
            raise p.PolicyError("P5_R03_DOCS_SCRATCH_CHANGED")
        return p.digest(snapshot), snapshot["root_digest"]

    def validate_owner(self, fd, value):
        d = value["recovery"]
        if self.owner_identity(fd, value) != (d["owner_digest"], d["root_digest"]):
            raise p.PolicyError("P5_R03_OWNER_CHANGED")

    def check_locator(self, root, value, fd):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, BASE + "/runs/" + value["recovery"]["run_id"]) as again:
                if identity(again) != identity(fd):
                    raise p.PolicyError("P5_R03_OWNER_ROOT_CHANGED")
        self.validate_owner(fd, value)

    def terminal(self, fd, value):
        self.validate_owner(fd, value)
        d = value["recovery"]
        run = d["run_id"]
        manifest = self.manifest(run)
        with absolute_dir(self.root) as repo, relative_dir(repo, BASE + "/receipts") as receipts:
            terminal = record(receipts, run + ".json", limit=lifecycle.MAX_RECEIPT_BYTES)
        if (terminal["producer"] != value["producer_id"] or terminal["run_id"] != run
                or terminal["schema_version"] != lifecycle.SCHEMA_VERSION
                or any(terminal[k] != manifest[k] for k in
                       ("created_at", "completed_at", "lifecycle_state", "test_outcome", "server_ownership"))
                or manifest["active_leases"]
                or manifest["cleanup"]["receipt_path"] != "receipts/" + run + ".json"
                or any(terminal["cleanup"][k] != manifest["cleanup"][k] for k in
                       ("status", "removed_owned_scratch", "inspected_entry_count"))):
            raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
        test = terminal["test_outcome"]
        state, cleanup = terminal["lifecycle_state"], terminal["cleanup"]
        if test["status"] == "success":
            if (state != "completed" or test["exit_code"] != 0 or test["signal"] is not None
                    or cleanup["status"] != "removed-owned-disposable-scratch"
                    or cleanup["removed_owned_scratch"] is not True
                    or terminal["diagnostics_preserved"] is not False):
                raise p.PolicyError("P5_R03_DOCS_CLEANUP_UNPROVEN")
        elif test["status"] in {"failed", "interrupted"}:
            if (state != test["status"] or type(test["exit_code"]) is not int
                    or test["exit_code"] == 0
                    or (test["signal"] is not None if test["status"] == "failed"
                        else type(test["signal"]) is not int or test["signal"] not in {2, 15})
                    or cleanup["status"] != "preserved-diagnostics"
                    or cleanup["removed_owned_scratch"] is not False
                    or terminal["diagnostics_preserved"] is not True):
                raise p.PolicyError("P5_R03_DOCS_CLEANUP_UNPROVEN")
        else:
            raise p.PolicyError("P5_R03_DOCS_CLEANUP_UNPROVEN")
        start = record(fd, children.START, "p4-child-session")
        end = record(fd, children.END, "p4-child-session")
        drained = children.verified_drain(fd, run, p.digest(end))
        code = drained["exit_code"]
        expected_code = 128 + test["signal"] if test["signal"] is not None else (code if code >= 0 else 128 - code)
        if (start["boot"] != d["boot"] or drained["start_digest"] != p.digest(start)
                or p.instant(start["at"]) < p.instant(manifest["created_at"])
                or p.instant(terminal["completed_at"]) < p.instant(drained["at"])
                or test["exit_code"] != expected_code
                or (test["status"] == "success" and manifest.get("p4_child_terminal_digest") != p.digest(end))):
            raise p.PolicyError("P5_R03_DOCS_DRAIN_CONFLICT")
        return terminal, p.digest([manifest, start, drained])

    def expected_ready(self, fd, value):
        terminal, effects = self.terminal(fd, value)
        return {"schema_version": "pocketlab-lite.p5-r03-docs-ready/v1",
                "reservation_id": value["reservation_id"], "binding_digest": binding_digest(value),
                "terminal_digest": p.digest(terminal), "effects_digest": effects,
                "outcome": self.outcome(terminal), "execution_authorization": False}

    def publish_ready(self, fd, value):
        self.check_locator(self.root, value, fd)
        atomic_record(fd, READY, self.expected_ready(fd, value), schema="p5-r03-docs-ready")

    def verified_ready(self, fd, value):
        expected = self.expected_ready(fd, value)
        if record(fd, READY, "p5-r03-docs-ready") != expected:
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        terminal, _ = self.terminal(fd, value)
        if p.digest(terminal) != expected["terminal_digest"]:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        return terminal

    def prove_stopped_incomplete(self, fd, value):
        # No inferred terminal from a dead owner. Require the original cleanup
        # disposition and descendant drain even for this classification.
        self.terminal(fd, value)

    def finalize_incomplete(self, fd, value, *, root):
        # Only original, independently verified P1A cleanup and v2 drain
        # may receive the missing R03 marker, including successful cleanup.
        # No manifest rewrite, external MkDocs stop, cleanup or invented result.
        from dev_storage_p5_recovery import wrapper_active
        if Path(root) != self.root or wrapper_active(value):
            raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")
        self.terminal(fd, value)
        self.publish_ready(fd, value)

    def outcome(self, terminal):
        return terminal["test_outcome"]["status"]

    def notify(self, root):
        from dev_storage_admission import notify_many
        notify_many(root, "docs", "docs-summaries", "docs-report-trees")
