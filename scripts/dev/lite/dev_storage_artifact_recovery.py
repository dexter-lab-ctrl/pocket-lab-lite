"""Exact package/cache recovery adapters; no producer replay or lifecycle effects.

The original owner writes finalization only after its existing publication
sequence completes. Status reads bounded metadata; explicit replay repeats
native offline readback. Only an original durable terminal checkpoint can
resume missing terminal/publication evidence.
"""
from contextlib import contextmanager
import os
from pathlib import Path

import dev_storage_policy as p
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private
from dev_storage_receipts import record, atomic_record, lock, exists
from dev_storage_p5_recovery import binding_digest, wrapper_active, wrapper_authorized

READY = "p5-recovery-ready.json"
OWNER_TERMINAL = "p5-owner-terminal.json"


def require_unambiguous_publication(fd):
    with os.scandir(fd) as members:
        for index, entry in enumerate(members):
            if index >= 256 or entry.name.startswith(".partial-"):
                raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")


class ArtifactOwner:
    READY = READY

    def __init__(self, root):
        self.root = Path(root)

    @contextmanager
    def open_run(self, root, value, *, shared=False):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, self.namespace) as ns, lock(ns, shared=shared):
                require_private(ns)
                with relative_dir(ns, value["recovery"]["run_id"], private=True) as fd, lock(fd, shared=shared):
                    yield fd

    def owner_identity(self, fd, value):
        owner = record(fd, "owner.json", self.schema)
        d = value["recovery"]
        native = p.digest(identity(fd))
        if (owner["record_type"] != "owner" or owner["run_id"] != d["run_id"]
                or owner["producer_id"] != value["producer_id"]
                or owner["workspace"] != value["workspace"]
                or owner["root_identity"] != native
                or p.instant(owner["created_at"]) < p.instant(value["created_at"])):
            raise p.PolicyError("P5_R03_OWNER_BINDING_INVALID")
        self.check_source(owner, value)
        return p.digest(owner), native

    def validate_owner(self, fd, value):
        d = value["recovery"]
        if self.owner_identity(fd, value) != (d["owner_digest"], d["root_digest"]):
            raise p.PolicyError("P5_R03_OWNER_CHANGED")

    def check_locator(self, root, value, fd):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            # A locator may contain a shared, non-private parent such as
            # `.pocketlab-dev/releases`. Custody applies to the producer
            # namespace and run root, not to every path component.
            with relative_dir(repo, self.namespace) as namespace:
                require_private(namespace)
                with relative_dir(namespace, value["recovery"]["run_id"], private=True) as again:
                    if identity(again) != identity(fd):
                        raise p.PolicyError("P5_R03_OWNER_ROOT_CHANGED")
        self.validate_owner(fd, value)

    def terminal(self, fd, value, *, name="terminal.json"):
        self.validate_owner(fd, value)
        owner = record(fd, "owner.json", self.schema)
        terminal = record(fd, name, self.schema)
        if (terminal["record_type"] != "terminal"
                or terminal["run_id"] != value["recovery"]["run_id"]
                or terminal["producer_id"] != value["producer_id"]
                or terminal["schema_version"] != owner["schema_version"]
                or terminal["owner_digest"] != value["recovery"]["owner_digest"]
                or p.instant(terminal["completed_at"]) < p.instant(owner["created_at"])
                or terminal["outcome"] != self.success):
            raise p.PolicyError("P5_R03_ARTIFACT_TERMINAL_UNPROVEN")
        return terminal

    def ready_record(self, fd, value):
        terminal = self.terminal(fd, value)
        return {"schema_version": "pocketlab-lite.p5-r03-artifact-ready/v1",
                "reservation_id": value["reservation_id"],
                "binding_digest": binding_digest(value), "terminal_digest": p.digest(terminal),
                "effects_digest": p.digest(self.effects(fd, value, terminal)),
                "outcome": terminal["outcome"], "execution_authorization": False}

    def publish_ready(self, fd, value):
        self.check_locator(self.root, value, fd)
        expected = self.ready_record(fd, value)
        if self.terminal(fd, value, name=OWNER_TERMINAL) != self.terminal(fd, value):
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        atomic_record(fd, READY, expected,
                      schema="p5-r03-artifact-ready")

    def verified_ready(self, fd, value):
        expected = self.ready_record(fd, value)
        if record(fd, READY, "p5-r03-artifact-ready") != expected:
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        terminal = self.terminal(fd, value)
        if (p.digest(terminal) != expected["terminal_digest"]
                or (exists(fd, OWNER_TERMINAL) and self.terminal(fd, value, name=OWNER_TERMINAL) != terminal)):
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        return terminal

    def capture_terminal(self, fd, value, terminal):
        """Original live producer only, after its native completion."""
        self.check_locator(self.root, value, fd)
        if not wrapper_active(value) or not wrapper_authorized(value):
            raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
        if terminal["outcome"] != self.success or exists(fd, "terminal.json"):
            raise p.PolicyError("P5_R03_ARTIFACT_TERMINAL_UNPROVEN")
        atomic_record(fd, OWNER_TERMINAL, terminal, schema=self.schema)
        if self.terminal(fd, value, name=OWNER_TERMINAL) != terminal:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")

    def prove_stopped_incomplete(self, fd, value):
        # Do not infer native completion from bytes or a stopped wrapper.
        if not exists(fd, OWNER_TERMINAL):
            raise p.PolicyError("P5_R03_ARTIFACT_OWNER_FINALIZATION_REQUIRED")
        require_unambiguous_publication(fd)
        terminal = self.terminal(fd, value, name=OWNER_TERMINAL)
        if exists(fd, "terminal.json") and self.terminal(fd, value) != terminal:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")

    def finalize_incomplete(self, fd, value, *, root):
        if Path(root) != self.root or wrapper_active(value):
            raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")
        self.check_locator(root, value, fd)
        self.prove_stopped_incomplete(fd, value)
        terminal = self.terminal(fd, value, name=OWNER_TERMINAL)
        if not exists(fd, "terminal.json"):
            atomic_record(fd, "terminal.json", terminal, schema=self.schema)
        self.finish_publication(fd, value)
        self.verify_effects(fd, value)
        self.publish_ready(fd, value)

    def finish_publication(self, fd, value):
        # Cache publication precedes the original successful checkpoint.
        pass

    def outcome(self, terminal):
        return terminal["outcome"]


class PackageOwner(ArtifactOwner):
    namespace = ".pocketlab-dev/releases/p4-developer-packages"
    schema = "p4-developer-package"
    success = "completed"

    def check_source(self, owner, value):
        if (owner["source_commit"], owner["source_tree"]) != (value["source_head"], value["source_tree"]):
            raise p.PolicyError("P5_R03_SOURCE_OR_POLICY_CHANGED")

    def effects(self, fd, value, terminal):
        from dev_storage_package_producer import PROVENANCE
        from dev_storage_references import NAME
        provenance = record(fd, PROVENANCE)
        association = record(fd, "sbom-association.json")
        closure = record(fd, NAME, "p4-summary-reference-closure")
        if (terminal["sbom_association"] != "validated"
                or terminal["provenance_digest"] != p.digest(provenance)
                or terminal["association_digest"] != p.digest(association)
                or terminal["archive_digest"] != provenance["archive_sha256"]
                or terminal["selection_digest"] != provenance["selection"]["selection_sha256"]
                or (provenance["source_commit"], provenance["source_tree"]) !=
                   (value["source_head"], value["source_tree"])
                or closure["run_id"] != terminal["run_id"]):
            raise p.PolicyError("P5_R03_ARTIFACT_EFFECTS_UNPROVEN")
        return [provenance, association, closure]

    def finish_publication(self, fd, value):
        # Resume only original deterministic publication, not a build.
        from dev_storage_package_authority import observe_package
        from dev_storage_package_producer import publish_completed
        with absolute_dir(self.root) as repo:
            observed = observe_package(self.root, repo, fd, value["recovery"]["run_id"])
            publish_completed(self.root, fd, observed)

    def verify_effects(self, fd, value):
        from dev_storage_package_authority import observe_package
        import dev_storage_references as references
        import dev_storage_dependency_authority as dependencies
        with absolute_dir(self.root) as repo:
            observed = observe_package(self.root, repo, fd, value["recovery"]["run_id"])
        if record(fd, references.NAME, "p4-summary-reference-closure") != references.expected(observed):
            raise p.PolicyError("P5_R03_ARTIFACT_EFFECTS_UNPROVEN")
        dependencies.require_publication(self.root, observed)

    def notify(self, root):
        from dev_storage_admission import notify_many
        notify_many(root, "developer-packages")


class CacheOwner(ArtifactOwner):
    namespace = ".pocketlab-dev/tools/p4-cache-generations"
    schema = "p4-cache-generation"
    success = "verified"

    def check_source(self, owner, value):
        from dev_storage_cache_payload import tool_for
        tool_for(owner)

    def effects(self, fd, value, terminal):
        from dev_storage_cache_payload import metadata
        with absolute_dir(self.root) as repo:
            _, current, payload, _ = metadata(self.root, repo, fd, value["recovery"]["run_id"])
        if (current != terminal or (payload["source_commit"], payload["source_tree"]) !=
                (value["source_head"], value["source_tree"])):
            raise p.PolicyError("P5_R03_ARTIFACT_EFFECTS_UNPROVEN")
        return payload

    def verify_effects(self, fd, value):
        from dev_storage_cache_payload import readback
        import dev_storage_dependency_authority as dependencies
        with absolute_dir(self.root) as repo:
            _, _, payload, _ = readback(self.root, repo, fd, value["recovery"]["run_id"])
        if (payload["source_commit"], payload["source_tree"]) != (value["source_head"], value["source_tree"]):
            raise p.PolicyError("P5_R03_ARTIFACT_EFFECTS_UNPROVEN")
        dependencies.require_publication(self.root, payload)

    def notify(self, root):
        from dev_storage_admission import notify_many
        notify_many(root, "cache-generations")
