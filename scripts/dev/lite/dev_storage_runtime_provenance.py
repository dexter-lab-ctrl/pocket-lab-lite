"""Protected per-run provenance for the coordinated Dev-PC runtime producer.

No runtime component mutation authority. Never opens a database, raw report,
environment, credential, or a root path recovered from a record. The producer
passes its newly allocated root; the manager observes only fixed metadata.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re

import dev_storage_policy as p
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
from dev_storage_receipts import atomic_record, lock, record
from dev_storage_protected import ROOT_OWNER, ROOT_VERSION, root_identity, utc_now

NAMESPACE = ".pocketlab-dev/validation/coordinated-runtime/runs"
VERSION = "pocketlab-lite.p4-coordinated-run/v1"


def _run(run):
    if not isinstance(run, str) or not re.fullmatch(r"[a-f0-9]{24}", run):
        raise p.PolicyError("P4_RUNTIME_RUN_INVALID")
    return run


def _root_marker(root, run, candidate, marker_digest, keep_root):
    with absolute_dir(root) as fd:
        require_private(fd)
        marker = record(fd, ROOT_OWNER)
        if (marker.get("schema_version") != ROOT_VERSION
                or marker.get("producer_id") != "coordinated-runtime"
                or marker.get("run_id") != run or marker.get("source_commit") != candidate
                or marker.get("root_identity") != root_identity(os.fstat(fd))
                or marker.get("keep_root") is not keep_root
                or marker.get("reference_complete") is not False
                or marker.get("execution_authorization") is not False
                or p.digest(marker) != marker_digest):
            raise p.PolicyError("P4_RUNTIME_ROOT_PROVENANCE_CHANGED")
        return p.digest(identity(fd))


def publish_start(repo, root, run, candidate, tree, marker_digest, keep_root):
    _run(run)
    root = Path(root)
    repo = Path(repo)
    if root == repo or root in repo.parents or repo in root.parents:
        raise p.PolicyError("P4_RUNTIME_ROOT_SCOPE_INVALID")
    exact = _root_marker(root, run, candidate, marker_digest, keep_root)
    reject_tracked(repo / NAMESPACE)
    with absolute_dir(repo) as repo_fd, relative_dir(repo_fd, NAMESPACE, create=True) as namespace:
        require_private(namespace)
        with lock(namespace):
            os.mkdir(run, 0o700, dir_fd=namespace)
            os.fsync(namespace)
            with relative_dir(namespace, run, private=True) as fd:
                owner = {"schema_version": VERSION, "record_type": "owner", "producer_id": "coordinated-runtime",
                         "run_id": run, "source_commit": candidate, "source_tree": tree,
                         "workspace": workspace_identity(repo, repo_fd), "root_identity": exact,
                         "root_owner_digest": marker_digest, "keep_root": keep_root,
                         "created_at": utc_now(), "reference_complete": False, "execution_authorization": False}
                atomic_record(fd, "owner.json", owner, schema="p4-coordinated-run")
    return p.digest(owner)


def _owner(repo, repo_fd, fd, run, owner_digest):
    owner = record(fd, "owner.json", "p4-coordinated-run")
    if (owner["record_type"] != "owner" or owner["run_id"] != run
            or owner["workspace"] != workspace_identity(repo, repo_fd)
            or p.digest(owner) != owner_digest):
        raise p.PolicyError("P4_RUNTIME_RUN_PROVENANCE_CHANGED")
    return owner


def require_owned_root(repo, root, run, owner_digest):
    """Producer cleanup guard; never used as manager execution authority."""
    with absolute_dir(repo) as repo_fd, relative_dir(repo_fd, NAMESPACE + "/" + _run(run), private=True) as fd:
        owner = _owner(repo, repo_fd, fd, run, owner_digest)
        if _root_marker(root, run, owner["source_commit"], owner["root_owner_digest"], owner["keep_root"]) != owner["root_identity"]:
            raise p.PolicyError("P4_RUNTIME_ROOT_PROVENANCE_CHANGED")


def publish_terminal(repo, run, owner_digest, payload, *, root_removed, binding=None):
    _run(run)
    with absolute_dir(repo) as repo_fd, relative_dir(repo_fd, NAMESPACE) as namespace, lock(namespace):
        require_private(namespace)
        with relative_dir(namespace, run, private=True) as fd, lock(fd):
            owner = _owner(repo, repo_fd, fd, run, owner_digest)
            cleanup = payload["cleanup"]
            if (payload["run_id"] != run or payload["candidate_sha"] != owner["source_commit"]
                    or payload.get("p4_storage_owner_digest") != owner["root_owner_digest"]
                    or payload.get("p4_keep_root") is not owner["keep_root"]
                    or cleanup.get("root_removed") is not root_removed
                    or (root_removed and (owner["keep_root"] or cleanup.get("run_owned_services_stopped") is not True))):
                raise p.PolicyError("P4_RUNTIME_TERMINAL_CONFLICT")
            report_bytes = p.canonical(payload)
            if len(report_bytes) > 256 * 1024:
                raise p.PolicyError("P4_RUNTIME_REPORT_LIMIT")
            terminal = {"schema_version": VERSION, "record_type": "terminal", "producer_id": "coordinated-runtime",
                        "run_id": run, "owner_digest": owner_digest, "source_commit": owner["source_commit"],
                        "report_digest": hashlib.sha256(report_bytes).hexdigest(), "completed_at": utc_now(),
                        "outcome": payload["status"], "cleanup_status": cleanup["status"],
                        "services_stopped": cleanup["run_owned_services_stopped"],
                        "root_removed_at_completion": root_removed, "keep_root": owner["keep_root"],
                        "reference_complete": False, "execution_authorization": False}
            if binding is not None and terminal["cleanup_status"] == "PASS" and terminal["services_stopped"] is True:
                from dev_storage_runtime_recovery import RuntimeOwner
                RuntimeOwner(repo).capture_terminal(fd, binding, terminal)
            try:
                atomic_record(fd, "terminal.json", terminal, schema="p4-coordinated-run")
            except p.PolicyError as exc:
                if str(exc) == "P3_DESTINATION_CONFLICT":
                    # Match publish_start's public no-clobber contract while
                    # retaining the uncertain .partial record for recovery.
                    raise FileExistsError("terminal.json already published") from exc
                raise
    if terminal["cleanup_status"] == "PASS" and terminal["services_stopped"] is True:
        try:
            from dev_storage_component_authority import publish
            publish(repo, "coordinated-runtime", run)
        except (OSError, ValueError, KeyError, TypeError, ImportError):
            pass  # original protected terminal remains authoritative
    return p.digest(terminal)
