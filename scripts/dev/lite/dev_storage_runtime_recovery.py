"""R03 coordinated-runtime preflight replay; no runtime operational authority.

The existing P4 provenance survives temporary root removal. The default report
route and an explicitly selected private external report directory participate.
The selected directory is bound to the R03 locator before effects, then
reopened by native identity during recovery. No cutover, restore, process stop
or retry.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import re

import dev_storage_policy as p
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private, read_bounded, open_member, component
from dev_storage_receipts import record, atomic_record, lock, exists
from dev_storage_p5_recovery import binding_digest, wrapper_active, wrapper_authorized
from dev_storage_artifact_recovery import require_unambiguous_publication
import dev_storage_runtime_provenance as provenance

LOCATOR = "p5-r03-runtime-locator.json"
READY = "p5-recovery-ready.json"
OWNER_TERMINAL = "p5-owner-terminal.json"
PREFLIGHT_REPORT = "coordinated-runtime-preflight.json"


def _evidence_path(root, source_head, path):
    """Normalize one supported R03 evidence path without following links."""
    raw = Path(path).expanduser()
    if (not raw.is_absolute() or ".." in raw.parts or str(raw) == "/"
            or not re.fullmatch(r"[a-f0-9]{40}", str(source_head))):
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_INVALID")
    normalized = Path(os.path.abspath(os.fspath(raw)))
    repository = Path(os.path.abspath(os.fspath(root)))
    default = repository / ".pocketlab-dev" / "validation" / ("coordinated-runtime-" + source_head)
    if normalized == default:
        return normalized
    try:
        normalized.relative_to(repository)
    except ValueError:
        pass
    else:
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNSUPPORTED")
    try:
        component(normalized.name)
    except p.PolicyError:
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_INVALID") from None
    return normalized


@contextmanager
def _private_evidence_dir(path, *, create=False):
    """Open one private directory without following any path component."""
    path = Path(path)
    try:
        opened = absolute_dir(path)
        fd = opened.__enter__()
    except FileNotFoundError:
        fd = None
    except p.PolicyError as exc:
        if str(exc) == "P3_PRIVATE_OWNERSHIP_REQUIRED":
            raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNOWNED") from None
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_CUSTODY_INVALID") from None
    except OSError:
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_CUSTODY_INVALID") from None
    if fd is not None:
        try:
            try:
                require_private(fd)
            except p.PolicyError:
                raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNOWNED") from None
            yield fd
        finally:
            opened.__exit__(None, None, None)
        return
    if not create:
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNAVAILABLE") from None

    parent = path.parent
    try:
        with absolute_dir(parent) as parent_fd:
            component(path.name)
            try:
                os.mkdir(path.name, 0o700, dir_fd=parent_fd)
                os.fsync(parent_fd)
            except FileExistsError:
                pass
    except FileNotFoundError:
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNAVAILABLE") from None
    except p.PolicyError as exc:
        if str(exc) == "P3_PRIVATE_OWNERSHIP_REQUIRED":
            raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNOWNED") from None
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_CUSTODY_INVALID") from None
    except OSError:
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_CUSTODY_INVALID") from None
    try:
        with absolute_dir(path) as fd:
            try:
                require_private(fd)
            except p.PolicyError:
                raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNOWNED") from None
            yield fd
    except OSError:
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_CUSTODY_INVALID") from None


def prepare_evidence_dir(root, source_head, path, *, create=True, reject_existing=True):
    """Validate and optionally establish a private R03 evidence directory.

    The repository default may create its managed parent chain. An external
    directory may only create its final leaf below an already existing native
    parent; arbitrary or public paths never reach producer admission.
    """
    normalized = _evidence_path(root, source_head, path)
    repository = Path(os.path.abspath(os.fspath(root)))
    default = repository / ".pocketlab-dev" / "validation" / ("coordinated-runtime-" + source_head)
    if normalized == default and create and not normalized.exists():
        try:
            with absolute_dir(repository) as repo_fd:
                with relative_dir(repo_fd, ".pocketlab-dev/validation", create=True, private=True):
                    pass
        except FileNotFoundError:
            raise p.PolicyError("P5_R03_EVIDENCE_PATH_UNAVAILABLE") from None
        except p.PolicyError:
            raise p.PolicyError("P5_R03_EVIDENCE_PATH_CUSTODY_INVALID") from None
    with _private_evidence_dir(normalized, create=create) as evidence:
        if reject_existing and exists(evidence, PREFLIGHT_REPORT):
            raise p.PolicyError("P5_R03_EVIDENCE_CONFLICT")
    return normalized


@contextmanager
def _bound_evidence_dir(root, value, locator):
    """Reopen the exact evidence directory recorded by the R03 locator."""
    evidence_path = locator.get("evidence_path")
    if evidence_path is None:
        report_dir = ".pocketlab-dev/validation/coordinated-runtime-" + value["source_head"]
        with absolute_dir(root) as repo, relative_dir(repo, report_dir) as evidence:
            yield evidence
        return
    path = _evidence_path(root, value["source_head"], evidence_path)
    if locator.get("evidence_path_digest") != p.digest(str(path)):
        raise p.PolicyError("P5_R03_EVIDENCE_PATH_CHANGED")
    with _private_evidence_dir(path) as evidence:
        if locator.get("evidence_root_digest") != p.digest(identity(evidence)):
            raise p.PolicyError("P5_R03_EVIDENCE_ROOT_CHANGED")
        yield evidence


def component_proof(root, producer, run):
    """Read back the existing sanitized component and publication relationship."""
    import dev_storage_component_authority as components
    import dev_storage_references as references
    import dev_storage_dependency_authority as dependencies
    import dev_storage_profiles as profiles
    base = profiles.COMPONENTS[producer][1]
    with absolute_dir(root) as repo, relative_dir(repo, base) as namespace, lock(namespace, shared=True):
        require_private(namespace)
        with relative_dir(namespace, components.component_id(producer, run), private=True) as fd, lock(fd, shared=True):
            owner = record(fd, "owner.json", "p4-component-owner")
            if (owner != components.expected(repo, root, fd, producer, run)
                    or read_bounded(fd, components.NAME, 4096) != components.payload(owner)
                    or record(fd, references.NAME, "p4-summary-reference-closure") != references.expected(owner)):
                raise p.PolicyError("P5_R03_COMPONENT_PUBLICATION_UNPROVEN")
            relation = dependencies.require_publication(root, owner)
            return p.digest([owner, relation])


def component_exists(root, producer, run):
    """Only the exact producer component locator, not a namespace scan."""
    import dev_storage_component_authority as components
    import dev_storage_profiles as profiles
    with absolute_dir(root) as repo:
        try:
            with relative_dir(repo, profiles.COMPONENTS[producer][1]) as namespace:
                require_private(namespace)
                return exists(namespace, components.component_id(producer, run))
        except FileNotFoundError:
            return False


def resume_component(root, producer, run):
    """Resume absent deterministic publication only; never adopt a partial."""
    import dev_storage_component_authority as components
    if not component_exists(root, producer, run):
        components.publish(root, producer, run)
    return component_proof(root, producer, run)


class RuntimeOwner:
    READY = READY

    def __init__(self, root):
        self.root = Path(root)

    @contextmanager
    def open_run(self, root, value, *, shared=False):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, provenance.NAMESPACE) as namespace, lock(namespace, shared=shared):
                require_private(namespace)
                with relative_dir(namespace, value["recovery"]["run_id"], private=True) as fd, lock(fd, shared=shared):
                    yield fd

    def capture(self, run, runtime_root, *, evidence_dir=None):
        scratch = runtime_root.parent
        if not scratch.is_absolute() or not re.fullmatch(r"pocketlab-coordinated-runtime-[a-z0-9_]{8}", runtime_root.name):
            raise p.PolicyError("P5_R03_RUNTIME_SCOPE_INVALID")
        with absolute_dir(scratch) as parent, relative_dir(parent, runtime_root.name, private=True) as owned:
            with absolute_dir(self.root) as repo, relative_dir(repo, provenance.NAMESPACE + "/" + run, private=True) as fd, lock(fd):
                owner = record(fd, "owner.json", "p4-coordinated-run")
                if owner["root_identity"] != p.digest(identity(owned)):
                    raise p.PolicyError("P5_R03_RUNTIME_SCOPE_INVALID")
                selected_evidence = prepare_evidence_dir(
                    self.root, owner["source_commit"],
                    evidence_dir or (Path(self.root) / ".pocketlab-dev" / "validation"
                                     / ("coordinated-runtime-" + owner["source_commit"])),
                    create=True, reject_existing=True)
                with _private_evidence_dir(selected_evidence) as evidence:
                    evidence_identity = p.digest(identity(evidence))
                locator = {"schema_version": "pocketlab-lite.p5-r03-runtime-locator/v1",
                           "run_id": run, "owner_digest": p.digest(owner),
                           "scratch_path": str(scratch), "scratch_digest": p.digest(str(scratch)),
                           "parent_digest": p.digest(identity(parent)),
                           "leaf": runtime_root.name, "filesystem_digest": p.digest({"device": identity(owned)["device"]}),
                           "evidence_path": str(selected_evidence),
                           "evidence_path_digest": p.digest(str(selected_evidence)),
                           "evidence_root_digest": evidence_identity,
                           "execution_authorization": False}
                atomic_record(fd, LOCATOR, locator, schema="p5-r03-runtime-locator")

    def owner_identity(self, fd, value):
        owner = record(fd, "owner.json", "p4-coordinated-run")
        locator = record(fd, LOCATOR, "p5-r03-runtime-locator")
        run = value["recovery"]["run_id"]
        if (owner["record_type"] != "owner" or owner["run_id"] != run
                or owner["workspace"] != value["workspace"]
                or (owner["source_commit"], owner["source_tree"]) != (value["source_head"], value["source_tree"])
                or locator["run_id"] != run or locator["owner_digest"] != p.digest(owner)
                or locator["filesystem_digest"] not in value["filesystems"]
                or p.instant(owner["created_at"]) < p.instant(value["created_at"])):
            raise p.PolicyError("P5_R03_RUNTIME_SCOPE_INVALID")
        if "evidence_path" in locator:
            with _bound_evidence_dir(self.root, value, locator):
                pass
        return p.digest([owner, locator]), p.digest(identity(fd))

    def validate_owner(self, fd, value):
        d = value["recovery"]
        if self.owner_identity(fd, value) != (d["owner_digest"], d["root_digest"]):
            raise p.PolicyError("P5_R03_OWNER_CHANGED")

    def check_locator(self, root, value, fd):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, provenance.NAMESPACE + "/" + value["recovery"]["run_id"], private=True) as again:
                if identity(again) != identity(fd):
                    raise p.PolicyError("P5_R03_OWNER_ROOT_CHANGED")
        self.validate_owner(fd, value)

    def runtime_root(self, fd, value, *, removed):
        locator = record(fd, LOCATOR, "p5-r03-runtime-locator")
        owner = record(fd, "owner.json", "p4-coordinated-run")
        scratch = Path(locator["scratch_path"])
        if (not scratch.is_absolute() or ".." in scratch.parts
                or p.digest(str(scratch)) != locator["scratch_digest"]):
            raise p.PolicyError("P5_R03_RUNTIME_SCOPE_INVALID")
        with absolute_dir(scratch) as parent:
            if p.digest(identity(parent)) != locator["parent_digest"]:
                raise p.PolicyError("P5_R03_RUNTIME_SCOPE_INVALID")
            try:
                with relative_dir(parent, locator["leaf"], private=True) as owned:
                    if removed or p.digest(identity(owned)) != owner["root_identity"]:
                        raise p.PolicyError("P5_R03_RUNTIME_ROOT_CHANGED")
            except FileNotFoundError:
                if not removed:
                    raise
                return None
        root = scratch / locator["leaf"]
        provenance.require_owned_root(self.root, root, owner["run_id"], p.digest(owner))
        return root

    def report(self, fd, value, *, terminal_name="terminal.json"):
        self.validate_owner(fd, value)
        owner = record(fd, "owner.json", "p4-coordinated-run")
        terminal = record(fd, terminal_name, "p4-coordinated-run")
        if terminal_name == "terminal.json" and exists(fd, OWNER_TERMINAL):
            if record(fd, OWNER_TERMINAL, "p4-coordinated-run") != terminal:
                raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        run = owner["run_id"]
        with _bound_evidence_dir(self.root, value, record(fd, LOCATOR, "p5-r03-runtime-locator")) as evidence:
            report = p.decode(read_bounded(evidence, PREFLIGHT_REPORT, 256 * 1024, private=False))
        cleanup = report["cleanup"]
        components = report["p4_terminal_components"]
        p.validate_schema("p4-component-terminal", components)
        quiescence = report["p4_quiescence"]
        cutover = report["cutover"]
        if (terminal["record_type"] != "terminal" or terminal["run_id"] != run
                or terminal["owner_digest"] != p.digest(owner)
                or terminal["source_commit"] != owner["source_commit"]
                or terminal["keep_root"] != owner["keep_root"]
                or terminal["outcome"] != report["status"] or terminal["report_digest"] != p.digest(report)
                or terminal["cleanup_status"] != "PASS" or terminal["services_stopped"] is not True
                or report["run_id"] != run or report["candidate_sha"] != owner["source_commit"]
                or report.get("p4_storage_owner_digest") != owner["root_owner_digest"]
                or report.get("p4_run_owner_digest") != p.digest(owner)
                or report.get("p4_keep_root") is not owner["keep_root"]
                or cleanup["status"] != "PASS" or cleanup["run_owned_services_stopped"] is not True
                or cleanup["root_removed"] is not terminal["root_removed_at_completion"]
                or (terminal["root_removed_at_completion"] and owner["keep_root"])
                or cutover.get("status") not in {"BLOCKED", "NOT_RUN"}
                or cutover.get("attempted") not in {False, None}
                or cutover.get("production_execution") not in {False, None}
                or (report.get("recovery") or {}).get("status") not in {None, "NOT_RUN"}
                or quiescence["run_id"] != run or quiescence["root_identity"] != owner["root_identity"]
                or quiescence["boot_identity"] != value["recovery"]["boot"]
                or quiescence["same_uid_samples"] != 2 or quiescence["observed_root_references"] is not False
                or components["run_id"] != run or components["producer_id"] != "coordinated-runtime"
                or components["source_commit"] != owner["source_commit"] or components["source_tree"] != owner["source_tree"]
                or components["root_owner_digest"] != owner["root_owner_digest"]
                or components["root_identity"] != owner["root_identity"]
                or components["root_state"] != ("removed" if cleanup["root_removed"] else "retained")
                or any(row["disposition"] != components["root_state"] for row in components["components"])
                or p.instant(terminal["completed_at"]) < p.instant(owner["created_at"])):
            raise p.PolicyError("P5_R03_RUNTIME_TERMINAL_UNPROVEN")
        self.runtime_root(fd, value, removed=cleanup["root_removed"])
        return terminal, report

    def capture_terminal(self, fd, value, terminal):
        self.check_locator(self.root, value, fd)
        if not wrapper_active(value) or not wrapper_authorized(value):
            raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
        if exists(fd, "terminal.json"):
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        # Persist the original native report before its terminal checkpoint.
        with _bound_evidence_dir(self.root, value, record(fd, LOCATOR, "p5-r03-runtime-locator")) as evidence:
            with open_member(evidence, PREFLIGHT_REPORT) as report_fd:
                os.fsync(report_fd)
            os.fsync(evidence)
        atomic_record(fd, OWNER_TERMINAL, terminal, schema="p4-coordinated-run")
        if self.report(fd, value, terminal_name=OWNER_TERMINAL)[0] != terminal:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")

    def expected_ready(self, fd, value):
        terminal, report = self.report(fd, value)
        return {"schema_version": "pocketlab-lite.p5-r03-runtime-ready/v1",
                "reservation_id": value["reservation_id"], "binding_digest": binding_digest(value),
                "terminal_digest": p.digest(terminal),
                "effects_digest": p.digest([report["cleanup"], report["p4_terminal_components"], report["p4_quiescence"]]),
                "outcome": terminal["outcome"], "execution_authorization": False}

    def publish_ready(self, fd, value):
        self.check_locator(self.root, value, fd)
        terminal, _ = self.report(fd, value)
        component_proof(self.root, "coordinated-runtime", terminal["run_id"])
        # The original report writer uses replacement; persist the existing
        # exact report and directory before making it eligible for settlement.
        with _bound_evidence_dir(self.root, value, record(fd, LOCATOR, "p5-r03-runtime-locator")) as evidence:
            with open_member(evidence, PREFLIGHT_REPORT) as report_fd:
                os.fsync(report_fd)
            os.fsync(evidence)
        atomic_record(fd, READY, self.expected_ready(fd, value), schema="p5-r03-runtime-ready")

    def verified_ready(self, fd, value):
        expected = self.expected_ready(fd, value)
        if record(fd, READY, "p5-r03-runtime-ready") != expected:
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        terminal, report = self.report(fd, value)
        if p.digest(terminal) != expected["terminal_digest"]:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        # Preserve the existing callback body, not a rewritten qualification.
        self.original_outcome = terminal["outcome"]
        return {"run_id": terminal["run_id"], "cleanup": report["cleanup"]}

    def verify_effects(self, fd, value):
        terminal, report = self.report(fd, value)
        component_proof(self.root, "coordinated-runtime", terminal["run_id"])
        root = self.runtime_root(fd, value, removed=report["cleanup"]["root_removed"])
        if root is not None:
            from dev_storage_run_quiescence import guarded
            if guarded(root, terminal["run_id"]) is None:
                raise p.PolicyError("P5_R03_RUNTIME_TERMINAL_UNPROVEN")

    def prove_stopped_incomplete(self, fd, value):
        require_unambiguous_publication(fd)
        name = "terminal.json" if exists(fd, "terminal.json") else OWNER_TERMINAL
        try:
            self.report(fd, value, terminal_name=name)
        except FileNotFoundError:
            raise p.PolicyError("P5_R03_RUNTIME_NATIVE_OWNER_REQUIRED") from None

    def finalize_incomplete(self, fd, value, *, root):
        if Path(root) != self.root or wrapper_active(value):
            raise p.PolicyError("P5_R03_RUNTIME_SCOPE_INVALID")
        self.check_locator(root, value, fd)
        self.prove_stopped_incomplete(fd, value)
        if not exists(fd, "terminal.json"):
            terminal, _ = self.report(fd, value, terminal_name=OWNER_TERMINAL)
            atomic_record(fd, "terminal.json", terminal, schema="p4-coordinated-run")
        terminal, report = self.report(fd, value)
        native = self.runtime_root(fd, value, removed=report["cleanup"]["root_removed"])
        if native is not None:
            from dev_storage_run_quiescence import guarded
            if guarded(native, terminal["run_id"]) is None:
                raise p.PolicyError("P5_R03_RUNTIME_TERMINAL_UNPROVEN")
        resume_component(root, "coordinated-runtime", terminal["run_id"])
        self.verify_effects(fd, value)
        self.publish_ready(fd, value)

    def outcome(self, terminal):
        return self.original_outcome

    def notify(self, root):
        from dev_storage_admission import notify_many
        notify_many(root, "coordinated", "coordinated-runs", "runtime-summaries")
