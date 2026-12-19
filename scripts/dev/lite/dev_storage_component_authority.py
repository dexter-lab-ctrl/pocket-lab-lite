"""Fixed producer-owned sanitized derivatives; never adopts raw evidence.

Only a newly published deterministic component is considered. The original
validation record, controller root, runtime root and terminal evidence remain
protected. A cleanup observation is not a successful qualification result.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re

import dev_storage_dependency_authority as dependencies
import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_references as references
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
from dev_storage_receipts import atomic_bytes, atomic_record, lock, record, exists
from dev_storage_summary_authority import SummaryAuthority, _repository

VERSION = "pocketlab-lite.p4-component-summary/v1"
CONTROLLER = "pocketlab-lite.p4-controller-cleanup-source/v1"
NAME = "summary.json"


def component_id(producer, upstream):
    if producer not in profiles.COMPONENTS or not isinstance(upstream, str):
        raise p.PolicyError("P4_COMPONENT_SCOPE_INVALID")
    length = 32 if producer == "security-assurance" else 24
    if not re.fullmatch("[a-f0-9]{%d}" % length, upstream):
        raise p.PolicyError("P4_COMPONENT_SCOPE_INVALID")
    return p.digest([producer, upstream])[:32]


def source_path(producer, upstream):
    component_id(producer, upstream)
    base = profiles.COMPONENTS[producer][2]
    return base + "/" + upstream + ("/terminal.json" if producer == "coordinated-runtime" else ".json")


def _source(repo, root, producer, upstream):
    parent, name = source_path(producer, upstream).rsplit("/", 1)
    with relative_dir(repo, parent) as fd:
        require_private(fd)
        if producer == "security-assurance":
            value = record(fd, name, "p4-validation-receipt")
            if value["outcome"] != "success" or value["source_commit"] is None:
                raise p.PolicyError("P4_COMPONENT_SOURCE_UNSUCCESSFUL")
            if p.instant(value["completed_at"]) < p.instant(value["started_at"]):
                raise p.PolicyError("P4_COMPONENT_SOURCE_CHRONOLOGY")
            evidence = p.digest(value)
            outcome = "validation-command-completed"
        elif producer == "qualification-controller":
            value = record(fd, name, "p4-controller-cleanup-source")
            if value["run_id"] != upstream or value["workspace"] != workspace_identity(root, repo):
                raise p.PolicyError("P4_COMPONENT_SOURCE_CHANGED")
            evidence = p.digest(value)
            outcome = "controller-cleanup-observed"
        else:
            owner = record(fd, "owner.json", "p4-coordinated-run")
            value = record(fd, name, "p4-coordinated-run")
            if (owner["record_type"] != "owner" or value["record_type"] != "terminal"
                    or owner["run_id"] != upstream or value["run_id"] != upstream
                    or value["owner_digest"] != p.digest(owner)
                    or owner["source_commit"] != value["source_commit"]
                    or owner["workspace"] != workspace_identity(root, repo)
                    or value["cleanup_status"] != "PASS" or value["services_stopped"] is not True
                    or value["keep_root"] != owner["keep_root"]
                    or p.instant(value["completed_at"]) < p.instant(owner["created_at"])):
                raise p.PolicyError("P4_COMPONENT_SOURCE_CHANGED")
            evidence = p.digest([owner, value])
            outcome = "runtime-cleanup-observed"
    commit = value["source_commit"]
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", str(commit)):
        raise p.PolicyError("P4_COMPONENT_SOURCE_INVALID")
    return p.utc(value["completed_at"]), evidence, commit, outcome


def payload(owner):
    # A fixed field projection only: no source paths, names, reports, credentials,
    # platform identifiers, service logs or command output are reproduced.
    fields = ("schema_version", "producer_id", "artifact_class", "run_id",
              "upstream_run_id", "completed_at", "source_digest", "source_commit", "outcome")
    return p.canonical({**{k: owner[k] for k in fields}, "qualification_granted": False}) + b"\n"


def expected(repo, root, fd, producer, upstream):
    at, digest, commit, outcome = _source(repo, root, producer, upstream)
    owner = {"schema_version": VERSION, "producer_id": producer,
             "artifact_class": profiles.COMPONENTS[producer][0],
             "run_id": component_id(producer, upstream), "upstream_run_id": upstream,
             "completed_at": at, "source_digest": digest, "source_commit": commit,
             "outcome": outcome, "workspace": workspace_identity(root, repo),
             "root_identity": p.digest(identity(fd)), "profile": profiles.SMALL}
    owner["payload_digest"] = hashlib.sha256(payload(owner)).hexdigest()
    return owner


def publish(root, producer, upstream):
    root = Path(root)
    run = component_id(producer, upstream)
    if root != p.ROOT:
        raise p.PolicyError("P4_REPOSITORY_REQUIRED")
    base = profiles.COMPONENTS[producer][1]
    reject_tracked(root / base)
    with absolute_dir(root) as repo, relative_dir(repo, base, create=True) as namespace:
        require_private(namespace)
        with lock(namespace):
            _source(repo, root, producer, upstream)
            os.mkdir(run, 0o700, dir_fd=namespace)
            os.fsync(namespace)
            with relative_dir(namespace, run, private=True) as fd:
                owner = expected(repo, root, fd, producer, upstream)
                atomic_bytes(fd, NAME, payload(owner), limit=4096)
                atomic_record(fd, "owner.json", owner, schema="p4-component-owner")
                references.publish(fd, owner)
                dependencies.record_publication(
                    root, owner, owner["source_digest"], "upstream-component",
                    source_producer=producer, source_run=upstream,
                    source_artifact_class="producer-component-input",
                    source_profile="p4-component-input/v1", at=owner["completed_at"],
                    relation_type="component_ownership")
                with relative_dir(repo, base) as current:
                    require_private(current)
                    if identity(current) != identity(namespace):
                        raise p.PolicyError("P4_COMPONENT_NAMESPACE_CHANGED")
    from dev_storage_admission import notify_many
    notify_many(root, {"security-assurance": "validation-summaries",
                       "qualification-controller": "controller-summaries",
                       "coordinated-runtime": "runtime-summaries"}[producer])
    return run


# These are the fixed producer-declared directory roles, not a directory
# discovery rule. They are never eligible for a lifecycle plan.
CONTROLLER_RETAINED_ROLES = ("baseline", "candidate", "runtime", "state", "base_dir", "evidence")
RUNTIME_RETAINED_ROLES = ("candidate", "base", "runtime", "state", "home",
                          "logs", "run", "locks", "markers", "tmp", "pm2", "destination")


def protected_component_inventory(root, producer, upstream, commit, source_tree,
                                  marker_digest, *, paths, keep_root, quiescent,
                                  baseline_commit=None):
    """Observe only fixed declared directory identities; never adopt payloads.

    The owning producer calls this while its root still exists. Missing,
    aliased, or unresolved directories remain protected, including after
    cleanup. This is not a content census or a reader-closure assertion.
    """
    from dev_storage_protected import require_root_owner
    component_id(producer, upstream)
    roles = (CONTROLLER_RETAINED_ROLES if producer == "qualification-controller"
             else RUNTIME_RETAINED_ROLES if producer == "coordinated-runtime" else ())
    if (not roles or set(paths) != set(roles)
            or not re.fullmatch(r"[a-f0-9]{40,64}", str(source_tree))
            or type(keep_root) is not bool or type(quiescent) is not bool
            or (producer == "qualification-controller" and
                not re.fullmatch(r"[a-f0-9]{40,64}", str(baseline_commit)))):
        raise p.PolicyError("P4_COMPONENT_INVENTORY_INVALID")
    marker = require_root_owner(root, producer, upstream, commit, marker_digest)
    if marker["keep_root"] is not keep_root:
        raise p.PolicyError("P4_COMPONENT_KEEP_ROOT_CHANGED")
    with absolute_dir(root) as fd:
        require_private(fd)
        bound = identity(fd)
        rows = []
        for role in sorted(roles):
            relative = paths[role]
            row = {"component_id": p.digest([producer, upstream, role]),
                   "role": role, "ownership": "unresolved",
                   "classification": "protected", "path_state": "unresolved",
                   "identity_digest": None}
            try:
                with relative_dir(fd, relative) as member:
                    member_identity = identity(member)
                    if member_identity == bound:
                        raise p.PolicyError("P4_COMPONENT_ROOT_ALIAS")
                    with relative_dir(fd, relative) as current:
                        if identity(current) != member_identity:
                            raise p.PolicyError("P4_COMPONENT_ROOT_CHANGED")
                    row.update(ownership="producer-declared",
                               path_state="present",
                               identity_digest=p.digest(member_identity))
            except (OSError, ValueError, TypeError):
                pass
            rows.append(row)
        # Duplicate role identities are ambiguous, not multiple owned artifacts.
        counts = {row["identity_digest"]: sum(
            other["identity_digest"] == row["identity_digest"] for other in rows)
            for row in rows}
        for row in rows:
            if row["identity_digest"] is not None and counts[row["identity_digest"]] != 1:
                row.update(ownership="unresolved", identity_digest=None)
        with absolute_dir(root) as current:
            if identity(current) != bound:
                raise p.PolicyError("P4_COMPONENT_ROOT_CHANGED")
        require_root_owner(root, producer, upstream, commit, marker_digest)
    return {"producer_id": producer, "run_id": upstream, "source_commit": commit,
            "source_tree": source_tree, "baseline_commit": baseline_commit,
            "root_identity": p.digest(bound), "root_owner_digest": marker_digest,
            "keep_root": keep_root, "quiescence_observed": quiescent,
            "components": rows, "reference_complete": False,
            "execution_authorization": False}


def reconcile_terminal_inventory(inventory, *, root_removed,
                                 root_absence_observed=False,
                                 terminal_inventory=None):
    """Bind a terminal component disposition to the producer observation.

    ``protected_component_inventory`` is deliberately a point-in-time
    observation.  This helper makes the terminal boundary explicit: a removed
    root can only report removal when the caller independently observed the
    owned path absent, while a retained root must be observed again and every
    producer-declared identity must remain byte-for-byte bound.  Missing,
    aliased or changed rows remain unresolved; they are never silently adopted
    as new content.
    """
    if not isinstance(inventory, dict) or type(root_removed) is not bool:
        raise p.PolicyError("P4_COMPONENT_TERMINAL_INVALID")
    required = ("producer_id", "run_id", "source_commit", "source_tree",
                "root_identity", "root_owner_digest", "keep_root",
                "components")
    if any(key not in inventory for key in required) or not isinstance(inventory["components"], list):
        raise p.PolicyError("P4_COMPONENT_TERMINAL_INVALID")
    rows = inventory["components"]
    roles = [row.get("role") for row in rows if isinstance(row, dict)]
    if len(roles) != len(set(roles)) or any(not isinstance(role, str) for role in roles):
        raise p.PolicyError("P4_COMPONENT_TERMINAL_INVALID")

    if root_removed:
        if not root_absence_observed or terminal_inventory is not None:
            raise p.PolicyError("P4_COMPONENT_TERMINAL_REMOVAL_UNCONFIRMED")
        terminal_rows = []
        for row in rows:
            if not isinstance(row, dict):
                raise p.PolicyError("P4_COMPONENT_TERMINAL_INVALID")
            # An unresolved pre-cleanup role is still unresolved after the
            # root disappears; only an owned, observed row can be classified
            # as removed.
            state = "removed" if row.get("path_state") == "present" else "unresolved"
            terminal_rows.append({
                "component_id": row.get("component_id"),
                "role": row.get("role"),
                "disposition": state,
                "identity_digest": row.get("identity_digest") if state == "removed" else None,
            })
        terminal_state = "removed"
    else:
        if root_absence_observed or not isinstance(terminal_inventory, dict):
            raise p.PolicyError("P4_COMPONENT_TERMINAL_REOBSERVATION_REQUIRED")
        identity_fields = ("producer_id", "run_id", "source_commit", "source_tree",
                           "root_identity", "root_owner_digest", "keep_root")
        if any(terminal_inventory.get(key) != inventory.get(key) for key in identity_fields):
            raise p.PolicyError("P4_COMPONENT_TERMINAL_PROVENANCE_CHANGED")
        after = {row.get("role"): row for row in terminal_inventory.get("components", [])
                 if isinstance(row, dict)}
        if set(after) != set(roles):
            raise p.PolicyError("P4_COMPONENT_TERMINAL_ROLE_CHANGED")
        terminal_rows = []
        for row in rows:
            current = after[row["role"]]
            before_identity = row.get("identity_digest")
            after_identity = current.get("identity_digest")
            if (row.get("path_state") == "present" and current.get("path_state") == "present"
                    and before_identity != after_identity):
                raise p.PolicyError("P4_COMPONENT_TERMINAL_IDENTITY_CHANGED")
            retained = (row.get("path_state") == "present"
                        and current.get("path_state") == "present"
                        and before_identity == after_identity)
            terminal_rows.append({
                "component_id": row.get("component_id"),
                "role": row.get("role"),
                "disposition": "retained" if retained else "unresolved",
                "identity_digest": before_identity if retained else None,
            })
        terminal_state = "retained"

    result = {
        "schema_version": "pocketlab-lite.p4-component-terminal/v1",
        "producer_id": inventory["producer_id"],
        "run_id": inventory["run_id"],
        "source_commit": inventory["source_commit"],
        "source_tree": inventory["source_tree"],
        "baseline_commit": inventory.get("baseline_commit"),
        "root_owner_digest": inventory["root_owner_digest"],
        "root_identity": inventory["root_identity"],
        "root_state": terminal_state,
        "components": terminal_rows,
        "reference_complete": False,
        "execution_authorization": False,
    }
    p.validate_schema("p4-component-terminal", result)
    return result


def publish_controller_source(root, run):
    """Persist the controller's immutable cleanup observation before projection.

    The controller run root may be removed at the terminal boundary, so the
    source record must live in the repository-owned producer namespace.  It is
    an observation only; it contains no authority or raw run evidence.
    """
    from dev_storage_planning import now_utc

    root = Path(root)
    if root != p.ROOT or not isinstance(run, dict):
        raise p.PolicyError("P4_COMPONENT_SCOPE_INVALID")
    upstream = run["run_id"]
    component_id("qualification-controller", upstream)
    cleanup = run["cleanup"]
    if cleanup.get("status") != "PASS" or cleanup.get("run_owned_services_stopped") is not True:
        raise p.PolicyError("P4_COMPONENT_SOURCE_UNSUCCESSFUL")
    marker = run["p4_storage_owner_digest"]
    source_base = profiles.COMPONENTS["qualification-controller"][2]
    reject_tracked(root / source_base)
    with absolute_dir(root) as repo, relative_dir(repo, source_base, create=True) as namespace:
        require_private(namespace)
        with lock(namespace):
            name = upstream + ".json"
            value = {
                "schema_version": CONTROLLER,
                "run_id": upstream,
                "source_commit": run["candidate_sha"],
                "baseline_commit": run["baseline_sha"],
                "workspace": workspace_identity(root, repo),
                "root_owner_digest": marker,
                "cleanup_digest": p.digest(cleanup),
                "completed_at": now_utc(),
                "services_stopped": True,
                "qualification_granted": False,
                "execution_authorization": False,
            }
            if exists(namespace, name):
                existing = record(namespace, name, "p4-controller-cleanup-source")
                if any(existing.get(key) != value.get(key) for key in (
                        "run_id", "source_commit", "baseline_commit", "workspace",
                        "root_owner_digest", "cleanup_digest", "services_stopped",
                        "qualification_granted", "execution_authorization")):
                    raise p.PolicyError("P4_COMPONENT_SOURCE_CHANGED")
                return existing
            atomic_record(namespace, name, value, schema="p4-controller-cleanup-source")
            with relative_dir(repo, source_base) as current:
                if identity(current) != identity(namespace):
                    raise p.PolicyError("P4_COMPONENT_NAMESPACE_CHANGED")
            return value


def publish_controller(root, run):
    from dev_storage_protected import require_root_owner
    root = Path(root)
    if root != p.ROOT or run.get("production_execution") is not False:
        raise p.PolicyError("P4_COMPONENT_SCOPE_INVALID")
    upstream = run["run_id"]
    component_id("qualification-controller", upstream)
    cleanup = run["cleanup"]
    if cleanup["status"] != "PASS" or not all(cleanup.get(k) is True for k in (
            "run_owned_services_stopped", "candidate_review_services_stopped",
            "trust_services_stopped", "runtime_services_stopped", "assurance_key_removed")):
        raise p.PolicyError("P4_COMPONENT_SOURCE_UNSUCCESSFUL")
    marker = run["p4_storage_owner_digest"]
    cleanup_root_removed = cleanup.get("root_removed") is True
    if cleanup_root_removed:
        terminal = cleanup.get("p4_terminal_components")
        if (not isinstance(terminal, dict)
                or terminal.get("root_state") != "removed"
                or terminal.get("run_id") != upstream
                or terminal.get("root_owner_digest") != marker):
            raise p.PolicyError("P4_COMPONENT_TERMINAL_REMOVAL_UNCONFIRMED")
    else:
        require_root_owner(Path(run["run_root"]), "qualification-controller", upstream,
                           run["candidate_sha"], marker)
    publish_controller_source(root, run)
    return publish(root, "qualification-controller", upstream)


class ComponentAuthority(SummaryAuthority):
    """Reuse the existing descriptor-bound copy-only operation machinery."""

    def __init__(self, root, producer):
        self.root = Path(root)
        self.producer_id = producer
        self.artifact_class, self.base, _ = profiles.COMPONENTS[producer]
        self.profile = profiles.SMALL

    def _verified_owner(self, store, run):
        from dev_storage_authority import run_id
        run_id(run)
        _repository(self.root, store)
        reject_tracked(self.root / self.base / run)
        with relative_dir(store.root, self.base + "/" + run) as fd:
            require_private(fd)
            owner = record(fd, "owner.json", "p4-component-owner")
            if owner["run_id"] != run or owner != expected(
                    store.root, self.root, fd, self.producer_id, owner["upstream_run_id"]):
                raise p.PolicyError("P4_COMPONENT_PROVENANCE_CHANGED")
        return owner

    def members(self, owner):
        raw = payload(owner)
        return [{"name": NAME, "type": "file", "size": len(raw), "sha256": owner["payload_digest"]}]

    def metadata(self, owner):
        result = [self.base + "/" + owner["run_id"] + "/owner.json",
                  self.base + "/" + owner["run_id"] + "/" + references.NAME,
                  source_path(self.producer_id, owner["upstream_run_id"])]
        if self.producer_id == "coordinated-runtime":
            result.append(result[-1].rsplit("/", 1)[0] + "/owner.json")
        return result

    def facts(self, owner, source, at):
        row, refs = super().facts(owner, source, at)
        row["manifest_schema"] = VERSION
        return row, refs
