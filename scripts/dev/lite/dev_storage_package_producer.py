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
import stat
import uuid

import dev_storage_policy as p
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_fs import absolute_dir, identity, open_member, relative_dir, require_private
from dev_storage_receipts import atomic_record, lock, record, reason
from dev_storage_planning import now_utc
from dev_storage_tree import observe as observe_tree
import release_source_package as package
import release_source_sbom as sbom
from dev_storage_package_integrity import verify_archive

NAMESPACE = ".pocketlab-dev/releases/p4-developer-packages"
VERSION = "pocketlab-lite.p4-developer-package/v1"
ARCHIVE = "developer-source.tar.gz"
PROVENANCE = "pocketlab-source-provenance.json"
INTENT = "create:managed-developer-source-package"
ABANDONMENT_CLOSURE = "p5-abandonment-closure.json"
ABANDONMENT_CLOSURE_VERSION = "pocketlab-lite.dev-storage-r03-abandonment-closure/v1"


def _native_owner_measurement(fd, owner_digest):
    with open_member(fd, "owner.json", private=True) as owner_fd:
        observed = observe_tree(owner_fd, "owner")
    return {"owner_digest": owner_digest, "members": observed["members"],
            "allocated_bytes": observed["allocated"],
            "apparent_bytes": observed["apparent"]}


def _native_owner_allocation(fd):
    with open_member(fd, "owner.json", private=True) as owner_fd:
        info = os.fstat(owner_fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
        row = {"name": "owner.json", "size": info.st_size,
               "mode": stat.S_IMODE(info.st_mode)}
        allocation_identity = p.digest([{"name": "owner.json", "identity": identity(owner_fd)}])
    return {"scope": "producer-owner-record", "files": [row],
            "apparent_bytes": info.st_size, "allocated_bytes": info.st_blocks * 512,
            "inode_count": 1, "allocation_identity": allocation_identity}


def _publish_native_abandonment_closure(repo, fd, binding, owner):
    """Publish producer-owned no-effect evidence for a safe pre-effect stop.

    This path is called only by the source-package producer while it still
    owns the run root.  It never changes the admission slot and it refuses
    every root shape other than the untouched owner record.  A later
    assessment verifies the recorded process identity after this producer has
    exited.
    """
    import dev_storage_child_session as children
    import dev_storage_reservation as reservations

    if binding is None or binding.get("coordination") is not None:
        raise p.PolicyError("P5_R03_ABANDONMENT_COORDINATION_UNCERTAIN")
    descriptor = binding.get("recovery") or {}
    process = children.process(descriptor.get("pid"))
    if (descriptor.get("pid") != os.getpid()
            or descriptor.get("boot") != children.boot_identity()
            or not process or process.get("zombie")
            or process.get("start_ticks") != descriptor.get("start_ticks")):
        raise p.PolicyError("P5_R03_ABANDONMENT_WRAPPER_UNPROVEN")
    names = []
    with os.scandir(fd) as entries:
        for entry in entries:
            if not entry.is_file(follow_symlinks=False):
                raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
            names.append(entry.name)
    if sorted(names) != ["owner.json"]:
        raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
    if record(fd, "owner.json", "p4-developer-package") != owner:
        raise p.PolicyError("P5_R03_ABANDONMENT_OWNER_CHANGED")
    owner_digest = p.digest(owner)
    with reservations.gate(repo, shared=True, coordination=False) as (admission_fd, workspace):
        current = reservations.current(admission_fd, workspace)
        if current != binding or current["state"] != "active":
            raise p.PolicyError("P5_R03_ABANDONMENT_RESERVATION_CHANGED")
        reservations.fence_p3(repo)
    from dev_storage_artifact_recovery import PackageOwner
    PackageOwner(repo).check_locator(repo, binding, fd)
    owner_measurement = _native_owner_measurement(fd, owner_digest)
    retained = _native_owner_allocation(fd)
    closure = {
        "schema_version": ABANDONMENT_CLOSURE_VERSION,
        "record_type": "abandonment-closure",
        "reservation_id": binding["reservation_id"],
        "producer_id": binding["producer_id"],
        "run_id": descriptor["run_id"],
        "workspace": binding["workspace"],
        "owner_digest": owner_digest,
        "source_head": binding["source_head"],
        "source_tree": binding["source_tree"],
        "root_identity": p.digest(identity(fd)),
        "quiescence": {"status": "verified", "boot": descriptor["boot"],
                       "pid": descriptor["pid"]},
        "effect_state": "none",
        "reference_state": "none",
        "holds": [],
        "captured_at": now_utc(),
        "owner_measurement": owner_measurement,
        "retained_allocation": retained,
        "execution_authorization": False,
    }
    atomic_record(fd, ABANDONMENT_CLOSURE, closure,
                  schema="p5-r03-abandonment-closure")
    return closure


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


def create(repo, *, intent, view=None):
    repo = Path(repo)
    if intent != INTENT:
        raise p.PolicyError("P4_EXPLICIT_PACKAGE_CREATION_REQUIRED")
    if repo != p.ROOT:
        raise p.PolicyError("P4_REPOSITORY_REQUIRED")
    from dev_storage_admission import (require_if_selected, notify_many, complete,
                                       recheck, tool_paths, source_package_prerequisites)
    reject_tracked(repo / NAMESPACE)
    source_identity = package._git_identity(repo)
    if package._git_worktree_state(repo) != "clean":
        raise p.PolicyError("P4_PACKAGE_CLEAN_SOURCE_REQUIRED")
    if view:
        view.event("Clean source identity", "verified")
    prerequisites = source_package_prerequisites(repo)
    if view:
        view.event("Syft and private temporary storage resolved", "verified")
    syft_path = prerequisites["syft_path"]
    temporary_root = prerequisites["temporary_root"]
    run = uuid.uuid4().hex
    paths = [repo / NAMESPACE, *tool_paths(temporary=True, root=repo)]
    if view:
        view.event("Check producer capacity and admission")
    reservation = require_if_selected(repo, "source-package", paths, scope=run, recovery=True)
    if view:
        view.reservation(reservation)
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
                effect_started = False
                try:
                    prefixes, required, allowed = package._profile("source")
                    # Archive creation is the first operation allowed to
                    # materialize producer output.  Any interruption after
                    # this boundary stays on ordinary protected recovery,
                    # even if a later filesystem scan happens to look empty.
                    if view:
                        view.event("Create developer archive")
                    effect_started = True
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
                    if view:
                        view.event("Source archive and provenance verified", "verified")
                        view.event("Generate and check the SBOM association")
                    sbom.generate(root / ARCHIVE, root / PROVENANCE,
                                  required=True, syft_path=syft_path,
                                  temporary_dir=temporary_root)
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
                    closure_published = False
                    if (outcome in {"failed", "interrupted"} and not effect_started
                            and binding is not None):
                        try:
                            _publish_native_abandonment_closure(repo, fd, binding, owner)
                            closure_published = True
                            outcome = "interrupted"
                        except (OSError, ValueError, TypeError, KeyError,
                                p.PolicyError):
                            # A failed closure attempt is deliberately not
                            # treated as abandonment evidence.  Preserve the
                            # active reservation and write ordinary failure
                            # evidence when possible.
                            closure_published = False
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
                    if not closure_published:
                        atomic_record(fd, "terminal.json", terminal, schema="p4-developer-package")
                    notify_many(repo, "developer-packages")
                    if view and not closure_published:
                        view.receipt("Package terminal receipt recorded", outcome)
                if outcome == "completed":
                    from dev_storage_package_authority import observe_package
                    observed = observe_package(repo, repo_fd, fd, run)
                    publish_completed(repo, fd, observed)
                    if binding is not None:
                        PackageOwner(repo).publish_ready(fd, binding)
    if outcome == "completed":
        demand = recheck(repo, "source-package", reservation, paths, scope=run,
                         stage="source-package:publication")
        if view:
            view.receipt("Publication stage rechecked", "verified", demand=demand)
        complete(repo, "source-package", reservation, terminal, scope=run,
                 stage="source-package:publication", paths=paths)
        if view:
            view.settled(reservation)
    return {"producer_id": "source-packaging", "run_id": run, "outcome": outcome,
                        "sbom_association": association, "execution_authorization": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intent", required=True)
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("json", "rich", "text"))
    formats.add_argument("--json", action="store_const", dest="format", const="json")
    parser.add_argument("--interactive", action="store_true")
    import sys as _sys
    selected = list(_sys.argv[1:] if argv is None else argv)
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        selected, task = task_args(selected, selection=None)
    args = parser.parse_args(selected)
    args.storage_task = task
    view = None
    if getattr(args, "format", None) != "json" and (task or getattr(args, "format", None)
                                                    or getattr(args, "interactive", False)):
        from storage_terminal import select
        view = select(args, review=True)
    try:
        result = create(p.ROOT, intent=args.intent, view=view)
        if view:
            view.show("Source package", result)
        else:
            print(p.canonical(result).decode())
        return 0 if result["outcome"] == "completed" else 2
    except (OSError, ValueError, TypeError, KeyError, package.SourcePackageError, p.PolicyError, tarfile.TarError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        if view:
            view.show("Source package", {"status": "interrupted" if isinstance(exc, KeyboardInterrupt) else "blocked",
                                  "reason_codes": [reason(exc)]})
        print("Managed developer package blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
