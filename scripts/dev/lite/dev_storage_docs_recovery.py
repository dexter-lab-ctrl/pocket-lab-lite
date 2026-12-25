"""Exact documentation owner recovery. Never runs or stops a documentation server.

The P1A manifest is mutable; a private immutable snapshot binds its stable
ownership fields and native scratch custody before launch. Existing terminal
receipt and v2 drain evidence remain authoritative. Recovery never deletes
scratch, replays cleanup or republishes reports. An immutable original cleanup
checkpoint may restore its exact receipt/manifest publication only.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path

import dev_storage_policy as p
import dev_storage_child_session as children
import docs_scratch_lifecycle as lifecycle
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private, open_member
from dev_storage_receipts import record, atomic_record, lock, exists
from dev_storage_p5_recovery import binding_digest

BASE = ".pocketlab-dev/validation/docs-scratch"
OWNER = "p5-r03-docs-owner.json"
READY = "p5-recovery-ready.json"
OWNER_TERMINAL = "p5-owner-terminal.json"
CHECKPOINT = "p5-r03-docs-terminal-checkpoint"
FINAL_FIELDS = ("completed_at", "lifecycle_state", "test_outcome", "cleanup",
                "p4_child_terminal_digest")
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

    def capture_terminal(self, before, manifest, terminal):
        """Called by the original P1A finalizer while its manifest lock is held."""
        run = manifest["run_id"]
        self.scope(manifest, run)
        with absolute_dir(self.root) as repo, relative_dir(repo, BASE + "/runs/" + run, private=True) as fd:
            if not exists(fd, OWNER):
                return
            snapshot = record(fd, OWNER, "p5-r03-docs-owner")
            if (snapshot["run_id"] != run or snapshot["root_digest"] != p.digest(identity(fd))
                    or snapshot["manifest_digest"] != p.digest({k: manifest[k] for k in STABLE})):
                raise p.PolicyError("P5_R03_DOCS_OWNER_SCOPE_INVALID")
            parent, scratch, device = self.scratch_identity(
                manifest, run, removed=terminal["cleanup"]["removed_owned_scratch"])
            if (parent != snapshot["scratch_parent_digest"] or
                    (scratch is not None and (scratch, device) != (snapshot["scratch_digest"], snapshot["filesystem_digest"]))):
                raise p.PolicyError("P5_R03_DOCS_SCRATCH_CHANGED")
            fields = {k: manifest[k] for k in FINAL_FIELDS if k in manifest}
            if {k: v for k, v in manifest.items() if k not in FINAL_FIELDS} != {
                    k: v for k, v in before.items() if k not in FINAL_FIELDS}:
                raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
            body = {"schema_version": "pocketlab-lite.p5-r03-docs-terminal-checkpoint/v1",
                    "run_id": run, "owner_digest": p.digest(snapshot),
                    "before_digest": p.digest(before), "manifest_digest": p.digest(manifest),
                    "fields": fields, "receipt": terminal, "execution_authorization": False}
            atomic_record(fd, OWNER_TERMINAL, body, schema=CHECKPOINT,
                          limit=lifecycle.MAX_MANIFEST_BYTES + lifecycle.MAX_RECEIPT_BYTES)

    def checkpoint(self, fd, value, manifest):
        run = value["recovery"]["run_id"]
        body = record(fd, OWNER_TERMINAL, CHECKPOINT,
                      limit=lifecycle.MAX_MANIFEST_BYTES + lifecycle.MAX_RECEIPT_BYTES)
        snapshot = record(fd, OWNER, "p5-r03-docs-owner")
        if body["run_id"] != run or body["owner_digest"] != p.digest(snapshot):
            raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
        if p.digest(manifest) == body["before_digest"] and manifest["lifecycle_state"] == "running":
            candidate = {**manifest, **body["fields"]}
        elif p.digest(manifest) == body["manifest_digest"]:
            candidate = manifest
        else:
            raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
        if p.digest(candidate) != body["manifest_digest"] or any(
                candidate.get(k) != v for k, v in body["fields"].items()):
            raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
        return candidate, body["receipt"]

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
        if exists(fd, OWNER_TERMINAL):
            manifest, _ = self.checkpoint(fd, value, manifest)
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

    def terminal(self, fd, value, *, allow_checkpoint=False):
        self.validate_owner(fd, value)
        d = value["recovery"]
        run = d["run_id"]
        manifest = self.manifest(run)
        checkpoint = None
        if exists(fd, OWNER_TERMINAL):
            candidate, checkpoint = self.checkpoint(fd, value, manifest)
            if allow_checkpoint:
                manifest = candidate
            elif candidate != manifest:
                raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
        with absolute_dir(self.root) as repo, relative_dir(repo, BASE + "/receipts") as receipts:
            if allow_checkpoint and checkpoint is not None and not exists(receipts, run + ".json"):
                terminal = checkpoint
            else:
                terminal = record(receipts, run + ".json", limit=lifecycle.MAX_RECEIPT_BYTES)
            if checkpoint is not None and terminal != checkpoint:
                raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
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
        if (p.instant(terminal["completed_at"]) < p.instant(manifest["created_at"])
                or start["boot"] != d["boot"] or drained["start_digest"] != p.digest(start)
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
        self.terminal(fd, value, allow_checkpoint=True)

    def finalize_incomplete(self, fd, value, *, root):
        # Only exact original cleanup metadata may be published. The P1A
        # manifest lease is already held by the dispatcher. No scratch
        # deletion, server shutdown, report mutation or inferred result.
        from dev_storage_p5_recovery import wrapper_active
        from dev_storage_artifact_recovery import require_unambiguous_publication
        if Path(root) != self.root or wrapper_active(value):
            raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")
        self.check_locator(root, value, fd)
        require_unambiguous_publication(fd)
        self.terminal(fd, value, allow_checkpoint=True)
        if exists(fd, OWNER_TERMINAL):
            run = value["recovery"]["run_id"]
            current = self.manifest(run)
            candidate, receipt = self.checkpoint(fd, value, current)
            with absolute_dir(root) as repo, relative_dir(repo, BASE + "/receipts") as receipts, relative_dir(
                    repo, BASE + "/manifests") as manifests:
                # Both P1A temporary-file and R03 temporary-file forms are
                # preserved, never guessed or overwritten.
                for directory in (receipts, manifests):
                    with os.scandir(directory) as entries:
                        for index, entry in enumerate(entries):
                            if index >= 4096 or entry.name.startswith(".partial-") or (
                                    entry.name.startswith("." + run + ".json.") and entry.name.endswith(".partial")):
                                raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
                name = run + ".json"
                if not exists(receipts, name):
                    atomic_record(receipts, name, receipt, limit=lifecycle.MAX_RECEIPT_BYTES)
                elif record(receipts, name, limit=lifecycle.MAX_RECEIPT_BYTES) != receipt:
                    raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
                if self.manifest(run) != current:
                    raise p.PolicyError("P5_R03_DOCS_TERMINAL_CONFLICT")
                if current != candidate:
                    lifecycle._write_manifest_locked(root / BASE / "manifests" / name, candidate)
                os.fsync(manifests)
                os.fsync(receipts)
        self.terminal(fd, value)
        self.publish_ready(fd, value)

    def outcome(self, terminal):
        return terminal["test_outcome"]["status"]

    def notify(self, root):
        from dev_storage_admission import notify_many
        notify_many(root, "docs", "docs-summaries", "docs-report-trees")
