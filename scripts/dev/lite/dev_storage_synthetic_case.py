"""Parent-observed P3 copy fixture; not real producer or exact-peak evidence."""
from __future__ import annotations

from contextlib import ExitStack
import os
from pathlib import Path
import re
import sys

import dev_storage_archive as archive
import dev_storage_policy as p
import dev_storage_tree as tree
from dev_storage_authority import QualificationAuthority, initialize_qualification
from dev_storage_execution import Manager
from dev_storage_fs import absolute_dir, identity, open_member, require_private, same_mount
from dev_storage_planning import plan_restore_target
from dev_storage_receipts import atomic_record, lock, open_store, record

CASE = "Q8-002"
COMMAND = ["python", "scripts/dev/lite/dev_storage_synthetic_case.py", "copy"]
VERSION = "pocketlab-lite.p4-synthetic-copy-observation/v1"
CREATED = "2026-11-01T10:00:00Z"
AT = "2026-11-09T10:00:00Z"
INPUT = "case-input.json"


def name(run):
    if not re.fullmatch(r"[a-f0-9]{32}", run):
        raise p.PolicyError("P4_SYNTHETIC_RUN_INVALID")
    return "synthetic-copy-" + run


def context(review):
    return {key: review[key] for key in ("qualification_run_id", "source_head", "source_tree", "workspace",
        "executor_id", "producer_id", "artifact_class", "capabilities", "profile_id")} | {"case_id": review.get("case_id", CASE)}


def _names(fd, expected):
    with os.scandir(fd) as entries:
        found = set()
        for entry in entries:
            if len(found) >= len(expected) or entry.name not in expected:
                raise p.PolicyError("P4_SYNTHETIC_UNEXPECTED_EFFECT")
            found.add(entry.name)
    if found != set(expected):
        raise p.PolicyError("P4_SYNTHETIC_UNEXPECTED_EFFECT")


def _source(root, run):
    authority = QualificationAuthority(root)
    with open_store(root) as store, lock(store.domain, shared=True), ExitStack() as stack:
        owner = authority.owner(store, run)
        source = authority.source(stack, store, owner)
        with store.directory("fixtures/" + run) as owned:
            _names(owned, {"owner.json", authority.original_name(owner)})
        with store.directory("quarantine") as quarantine:
            _names(quarantine, set())
        marker = authority.admit(store)
        return {"workspace_identity": p.digest(identity(store.root)),
                "owner_digest": p.digest(owner), "marker_digest": p.digest(marker),
                "source": source["snapshot"], "source_identity": p.digest(identity(source["fd"]))}


def _manager(root, dest):
    return Manager(root, archive_root=dest, clock=lambda: AT)


def prepare(output, review):
    output = Path(output)
    directory = output / name(review["qualification_run_id"])
    with absolute_dir(output) as parent:
        require_private(parent)
        os.mkdir(directory.name, 0o700, dir_fd=parent)
        os.fsync(parent)
        with open_member(parent, directory.name, directory=True, private=True) as scope:
            os.mkdir("archives", 0o700, dir_fd=scope)
            os.fsync(scope)
            root, dest = directory / "workspace", directory / "archives"
            run = initialize_qualification(root, at=CREATED)
            baseline = _source(root, run)
            with absolute_dir(dest) as archive_fd, open_store(root) as store:
                same_mount(archive_fd, scope)
                archive.assert_disjoint_local(archive_fd, dest, store.root, root)
                _names(archive_fd, set())
                with store.directory("restores") as restored:
                    _names(restored, set())
                dest_identity = p.digest(identity(archive_fd))
            plan = _manager(root, dest).plan(run, "archive")
            value = {"context": context(review), "scope_identity": p.digest(identity(scope)),
                     "archive_root_identity": dest_identity, "run": run,
                     "before": baseline, "archive_plan": plan}
            atomic_record(scope, INPUT, value, limit=64 * 1024)
            return value


def _input(directory, expected=None):
    with absolute_dir(directory) as fd:
        require_private(fd)
        value = record(fd, INPUT, limit=64 * 1024)
        if (value["scope_identity"] != p.digest(identity(fd))
                or directory.name != name(value["context"]["qualification_run_id"])
                or value["context"]["case_id"] not in {CASE, "Q8-003"}
                or (expected is not None and value != expected)):
            raise p.PolicyError("P4_SYNTHETIC_FIXTURE_CHANGED")
        _names(fd, {INPUT, "archives", "workspace"})
        return value


def execute(directory):
    directory = Path(directory)
    value = _input(directory)
    root, dest = directory / "workspace", directory / "archives"
    run = value["run"]
    if _source(root, run) != value["before"]:
        raise p.PolicyError("P4_SYNTHETIC_FIXTURE_CHANGED")
    with absolute_dir(dest) as fd:
        if p.digest(identity(fd)) != value["archive_root_identity"]:
            raise p.PolicyError("P4_SYNTHETIC_FIXTURE_CHANGED")
        _names(fd, set())
    manager = _manager(root, dest)
    plan = value["archive_plan"]
    if plan != manager.plan(run, "archive"):
        raise p.PolicyError("P4_SYNTHETIC_PLAN_CHANGED")

    def apply(plan):
        oid = plan["plan_id"]
        approval = manager.approve(plan, digest=oid, intent="authorize:" + plan["action"] + ":" + oid)
        receipt = manager.apply(plan, digest=oid, approval_id=approval["approval_id"])
        if receipt["outcome"] != "completed":
            print("P4_SYNTHETIC_RECEIPT " + p.canonical({
                "outcome": receipt.get("outcome"),
                "reason_codes": receipt.get("reason_codes", []),
                "recovery_required": receipt.get("recovery_required", False),
            }).decode(), file=sys.stderr)
            raise p.PolicyError("P4_SYNTHETIC_OPERATION_INCOMPLETE")

    apply(plan)
    apply(manager.plan(run, "restore", reference=plan["plan_id"]))


def readback(output, review, expected=None):
    directory = Path(output) / name(review["qualification_run_id"])
    value = _input(directory, expected)
    if value["context"] != context(review):
        raise p.PolicyError("P4_SYNTHETIC_FIXTURE_CHANGED")
    root, dest = directory / "workspace", directory / "archives"
    run, plan = value["run"], value["archive_plan"]
    after = _source(root, run)
    if after != value["before"]:
        raise p.PolicyError("P4_SYNTHETIC_SOURCE_NOT_PRESERVED")
    members = after["source"]["members"]
    bundle = archive.bundle_name(plan["plan_id"])
    with absolute_dir(dest) as fd, lock(fd, shared=True):
        if p.digest(identity(fd)) != value["archive_root_identity"]:
            raise p.PolicyError("P4_SYNTHETIC_FIXTURE_CHANGED")
        _names(fd, {bundle})
        proof = archive.bundle_snapshot(fd, bundle, plan["details"]["format"])
        manifest = archive.verify_bundle(fd, bundle, plan=plan, expected_member=members)
        archive.assert_bundle_snapshot(fd, bundle, manifest["format"], proof)
    target = plan_restore_target(plan)
    with open_store(root) as store, lock(store.domain, shared=True), store.directory("restores") as fd, lock(fd, shared=True):
        _names(fd, {target})
        with open_member(fd, target, private=True) as restored:
            restored_snapshot = tree.observe(restored, members[0]["name"])
            restored_identity = p.digest(identity(restored))
    if restored_snapshot["members"] != members or restored_identity == after["source_identity"]:
        raise p.PolicyError("P4_SYNTHETIC_RESTORE_CHANGED")
    if _source(root, run) != after or _input(directory, value) != value:
        raise p.PolicyError("P4_SYNTHETIC_FIXTURE_CHANGED")
    return {"schema_version": VERSION, "kind": "synthetic-p3-copy",
            "context": value["context"], "fixture_run": run,
            "scope_identity": value["scope_identity"], "input_digest": p.digest(value),
            "source_before": p.digest(value["before"]), "source_after": p.digest(after),
            "archive_plan": plan["plan_id"], "archive_manifest_digest": p.digest(manifest),
            "archive_identity_digest": p.digest(proof), "restore_identity": restored_identity,
            "source_content_digest": p.digest(members),
            "restore_content_digest": p.digest(restored_snapshot["members"]),
            "source_logical_bytes": after["source"]["apparent"],
            "source_allocated_bytes": after["source"]["allocated"],
            "restore_allocated_bytes": restored_snapshot["allocated"],
            "prohibited_effects": "absent-in-observed-fixture", "execution_authorization": False}


def observer(command, directory, review):
    directory = Path(directory)
    if directory.name != name(review["qualification_run_id"]):
        raise p.PolicyError("P4_SYNTHETIC_FIXTURE_CHANGED")
    if command == "--observe-before":
        return prepare(directory.parent, review)
    if command == "--observe-after":
        expected = p.decode(os.environ["POCKETLAB_P4_OBSERVER_BASELINE"].encode())
        return readback(directory.parent, review, expected)
    raise p.PolicyError("P4_CASE_OBSERVER_COMMAND_INVALID")


if __name__ == "__main__":
    if len(sys.argv) != 2 or "POCKETLAB_P4_SYNTHETIC_SCOPE" not in os.environ:
        raise SystemExit(2)
    directory = Path(os.environ["POCKETLAB_P4_SYNTHETIC_SCOPE"])
    if sys.argv[1] == "copy":
        execute(directory)
    elif sys.argv[1] in {"--observe-before", "--observe-after"}:
        review = p.decode(os.environ["POCKETLAB_P4_SYNTHETIC_REVIEW"].encode())
        print(p.canonical(observer(sys.argv[1], directory, review)).decode())
    else:
        raise SystemExit(2)
