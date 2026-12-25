#!/usr/bin/env python3
"""Explicit new developer-source-package producer; never promotes releases.

Reuse the tracked-source packager and its SBOM association implementation.
The resulting source bytes and original provenance remain protected: a clean
checkout and a successful SBOM are not proof of all consumers or sensitivity.
No lifecycle mutation/activation is supplied by this producer.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import tarfile
import subprocess
import uuid

import dev_storage_policy as p
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
from dev_storage_receipts import atomic_record, lock, record, reason
from dev_storage_planning import now_utc
import release_source_package as package
import release_source_sbom as sbom
from dev_storage_package_integrity import verify_archive

NAMESPACE = ".pocketlab-dev/releases/p4-developer-packages"
VERSION = "pocketlab-lite.p4-developer-package/v1"
ARCHIVE = "developer-source.tar.gz"
PROVENANCE = "pocketlab-source-provenance.json"
INTENT = "create:managed-developer-source-package"


def publish_completed(repo, fd, observed):
    """Original deterministic reference/publication sequence, replayable exactly."""
    import dev_storage_dependency_authority as dependencies
    import dev_storage_references as references
    from dev_storage_receipts import exists
    if exists(fd, references.NAME):
        if record(fd, references.NAME, "p4-summary-reference-closure") != references.expected(observed):
            raise p.PolicyError("P5_R03_ARTIFACT_EFFECTS_UNPROVEN")
    else:
        references.publish(fd, observed)
    dependencies.record_publication(
        repo, observed, observed["source_digest"], "source-package-input",
        source_producer="source-packaging", source_run=observed["run_id"],
        source_artifact_class="tracked-source-package-input",
        source_profile="p4-source-package-input/v1", at=observed["completed_at"])


def create(repo, *, intent):
    repo = Path(repo)
    if intent != INTENT:
        raise p.PolicyError("P4_EXPLICIT_PACKAGE_CREATION_REQUIRED")
    if repo != p.ROOT:
        raise p.PolicyError("P4_REPOSITORY_REQUIRED")
    from dev_storage_admission import require_if_selected, notify_many, complete, recheck, tool_paths
    reject_tracked(repo / NAMESPACE)
    source_identity = package._git_identity(repo)
    if package._git_worktree_state(repo) != "clean":
        raise p.PolicyError("P4_PACKAGE_CLEAN_SOURCE_REQUIRED")
    run = uuid.uuid4().hex
    paths = [repo / NAMESPACE, *tool_paths(temporary=True)]
    reservation = require_if_selected(repo, "source-package", paths, scope=run, recovery=True)
    recheck(repo, "source-package", reservation, paths, scope=run)
    with absolute_dir(repo) as repo_fd, relative_dir(repo_fd, NAMESPACE, create=True) as namespace:
        require_private(namespace)
        with lock(namespace):
            os.mkdir(run, 0o700, dir_fd=namespace)
            os.fsync(namespace)
            with relative_dir(namespace, run, private=True) as fd:
                root = repo / NAMESPACE / run
                owner = {"schema_version": VERSION, "record_type": "owner",
                         "producer_id": "source-packaging", "run_id": run,
                         "workspace": workspace_identity(repo, repo_fd),
                         "root_identity": p.digest(identity(fd)),
                         "source_commit": source_identity[0], "source_tree": source_identity[1],
                         "created_at": now_utc(), "artifact_class": "developer-source-package",
                         "promotion_supported": False, "reference_complete": False,
                         "execution_authorization": False}
                atomic_record(fd, "owner.json", owner, schema="p4-developer-package")
        binding = None
        if reservation.get("reservation_id"):
            from dev_storage_p5_recovery import bind_owner
            binding = bind_owner(repo, reservation["reservation_id"], run, producer="source-package")
            recheck(repo, "source-package", reservation, paths, scope=run)
        with lock(namespace), relative_dir(namespace, run, private=True) as fd, lock(fd):
                if binding is not None:
                    from dev_storage_artifact_recovery import PackageOwner
                    PackageOwner(repo).check_locator(repo, binding, fd)
                outcome, association = "interrupted", None
                archive_digest, provenance_digest, selection_digest, association_digest = None, None, None, None
                try:
                    prefixes, required, allowed = package._profile("source")
                    result = package.create_archive(repo, root / ARCHIVE, prefixes=prefixes,
                        required_paths=required, allowed_prefixes=allowed,
                        provenance_path=root / PROVENANCE, source_identity=source_identity)
                    if (result["source_commit"], result["source_tree"]) != source_identity or result["worktree_state"] != "clean":
                        raise p.PolicyError("P4_PACKAGE_SOURCE_CHANGED")
                    if package._git_identity(repo) != source_identity or package._git_worktree_state(repo) != "clean":
                        raise p.PolicyError("P4_PACKAGE_SOURCE_CHANGED")
                    provenance = record(fd, PROVENANCE)
                    if provenance != result:
                        raise p.PolicyError("P4_PACKAGE_PROVENANCE_CHANGED")
                    verify_archive(repo, fd, ARCHIVE, provenance)
                    archive_digest = result["archive_sha256"]
                    provenance_digest = p.digest(provenance)
                    selection_digest = result["selection"]["selection_sha256"]
                    sbom.generate(root / ARCHIVE, root / PROVENANCE)
                    association = sbom.verify_association(root / ARCHIVE, root / PROVENANCE)
                    association_record = record(fd, "sbom-association.json")
                    if (association_record["source_sha256"] != archive_digest
                            or association_record["source_commit"] != source_identity[0]
                            or association_record["source_tree"] != source_identity[1]):
                        raise p.PolicyError("P4_PACKAGE_ASSOCIATION_CHANGED")
                    verify_archive(repo, fd, ARCHIVE, provenance)
                    association_digest = p.digest(association_record)
                    # SBOM tooling may run for a long time. Recheck source and
                    # all associated metadata at the terminal publication boundary.
                    if package._git_identity(repo) != source_identity or package._git_worktree_state(repo) != "clean":
                        raise p.PolicyError("P4_PACKAGE_SOURCE_CHANGED")
                    if (record(fd, PROVENANCE) != provenance
                            or record(fd, "sbom-association.json") != association_record):
                        raise p.PolicyError("P4_PACKAGE_ASSOCIATION_CHANGED")
                    with relative_dir(repo_fd, NAMESPACE) as current_namespace:
                        if identity(current_namespace) != identity(namespace):
                            raise p.PolicyError("P4_PACKAGE_ROOT_CHANGED")
                    with relative_dir(namespace, run, private=True) as current:
                        if identity(current) != identity(fd):
                            raise p.PolicyError("P4_PACKAGE_ROOT_CHANGED")
                    outcome = "completed" if association == "validated" else "protected_incomplete"
                except (OSError, ValueError, TypeError, KeyError, package.SourcePackageError, p.PolicyError, tarfile.TarError, subprocess.SubprocessError):
                    outcome = "failed"
                    raise
                finally:
                    terminal = {"schema_version": VERSION, "record_type": "terminal",
                                "producer_id": "source-packaging", "run_id": run,
                                "owner_digest": p.digest(owner), "completed_at": now_utc(),
                                "outcome": outcome, "archive_digest": archive_digest,
                                "provenance_digest": provenance_digest, "selection_digest": selection_digest,
                                "sbom_association": association, "association_digest": association_digest,
                                "promotion_supported": False, "reference_complete": False,
                                "execution_authorization": False}
                    if outcome == "completed" and binding is not None:
                        PackageOwner(repo).capture_terminal(fd, binding, terminal)
                    atomic_record(fd, "terminal.json", terminal, schema="p4-developer-package")
                    notify_many(repo, "developer-packages")
                if outcome == "completed":
                    from dev_storage_package_authority import observe_package
                    observed = observe_package(repo, repo_fd, fd, run)
                    publish_completed(repo, fd, observed)
                    if binding is not None:
                        PackageOwner(repo).publish_ready(fd, binding)
    if outcome == "completed":
        recheck(repo, "source-package", reservation, paths, scope=run,
                stage="source-package:publication")
        complete(repo, "source-package", reservation, terminal, scope=run,
                 stage="source-package:publication", paths=paths)
    return {"producer_id": "source-packaging", "run_id": run, "outcome": outcome,
                        "sbom_association": association, "execution_authorization": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intent", required=True)
    args = parser.parse_args()
    try:
        result = create(p.ROOT, intent=args.intent)
        print(p.canonical(result).decode())
        return 0 if result["outcome"] == "completed" else 2
    except (OSError, ValueError, TypeError, KeyError, package.SourcePackageError, p.PolicyError, tarfile.TarError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("Managed developer package blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
