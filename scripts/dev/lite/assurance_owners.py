"""Bounded, read-only joins to existing validation, R03 and M08–09 owners."""
from __future__ import annotations

from collections import defaultdict
import os
import re

from assurance_receipts import (bucket, definitions, keys, opened, original, require,
                                route, stamp, RUN)
from assurance_run import corroborate
from assurance_source import digest, decode, ERRORS

OWNER_SELECTOR = re.compile(
    r"(?:lanes:current|package:current|(?:controller|isolated|physical):[a-f0-9]{24}"
    r"|android:[a-z0-9][a-z0-9._-]{0,99}"
    r"|security:(?:standard|deep|adversarial):qualification-[0-9]{8}T[0-9]{6}Z-[0-9]{1,10})")


def local(root, source, as_of, *, single=None):
    commit = source["candidate_commit"]
    definition = definitions(root)
    require(source["checkout"] == "MATCH" and source["workspace_state"] == "CLEAN")
    with bucket(root, commit) as fd:
        indexes = [single] if single else keys(fd)
    grouped, incomplete = defaultdict(list), set()
    for key in indexes:
        with opened(root, commit, key) as (_, start):
            row, mode = route(start["lane"])
            require(start["provider"] is None and start["task"] == row.task and mode == start["mode"])
            require(start["candidate"] == commit and start["tree"] == source["candidate_tree"])
        try:
            receipt, member = original(root, commit, key, as_of, definition)
            require(start == receipt["start"])
            corroborate(root, start, member)
            grouped[row.id].append(receipt)
        except ERRORS:
            incomplete.add(row.id)
    return grouped, incomplete


def package(root, source):
    """Only the currently settled release-dry-run slot can substantiate these bytes."""
    from dev_storage_release_recovery import ReleaseOwner, BASE, OWNER_TERMINAL, READY
    from dev_storage_receipts import record
    from dev_storage_reservation import gate, current
    from dev_storage_fs import open_member, read_bounded
    from dev_storage_policy import digest as owner_digest
    from release_source_sbom import verify_association
    adapter = ReleaseOwner(root)
    with gate(root, shared=True) as (slot, workspace):
        value = current(slot, workspace)
        require(value and value["producer"] == "release-dry-run" and value["state"] == "completed"
                and value["source_head"] == source["candidate_commit"]
                and value["source_tree"] == source["candidate_tree"])
        version = value["recovery"]["run_id"]
        with adapter.open_run(root, value, shared=True) as fd:
            adapter.check_locator(root, value, fd)
            terminal = adapter.verified_ready(fd, value)
            require(owner_digest(terminal) == value["terminal_digest"])
            require(record(fd, OWNER_TERMINAL, "p5-r03-release-ready") ==
                    record(fd, READY, "p5-r03-release-ready"))
            adapter.verify_effects(fd, value)
            archive = "pocketlab-source-" + version + ".tar.gz"
            provenance = "pocketlab-source-provenance.json"
            meta = decode(read_bounded(fd, provenance, 262144, private=False))
            require(meta["worktree_state"] == "clean" and meta["selection"]["prefixes"] == ["."]
                    and meta["selection"]["missing_deleted_tracked_count"] == 0)
            with open_member(fd, archive) as handle:
                size = os.fstat(handle).st_size
            directory = root / BASE / version
            sbom = verify_association(directory / archive, directory / provenance)
            association = decode(read_bounded(fd, "sbom-association.json", 262144, private=False))
            adapter.check_locator(root, value, fd)
            require(adapter.verified_ready(fd, value) == terminal)
    return dict(reference=digest(terminal), observed=meta["created_at"], size=size,
                archive=meta["archive_sha256"], sbom=sbom, sbom_digest=association.get("sbom_sha256"))


def retained(root, source, selector):
    from assurance_remote_evidence import device, security
    kind, key = selector.split(":", 1)
    if kind == "security":
        from assurance_controls import definitions as registry
        suite, run = key.split(":")
        proof = security(root, registry(root), source, run, suite)
        return "security:coverage", proof["receipt"], proof["worker"], proof["cleanup"], proof["observed"]
    proof = device(root, source, kind, key)
    # The remote view is deliberately a smaller contract. Recover observation
    # time only from the original sample with the same verified member digest.
    from assurance_performance import load
    sample = load(root, kind, key)
    require(sample["receipt"] == proof["receipt"] and sample["observed"])
    target = "platform:native" if kind == "physical" else "performance:matched-baseline"
    return target, proof["receipt"], proof["status"], proof["cleanup"], sample["observed"]


def controller_terminal(root, source, doc):
    from dev_storage_controller_recovery import ControllerOwner
    from dev_storage_reservation import gate, current
    from dev_storage_policy import digest as owner_digest
    from assurance_contract import OWNERS
    from assurance_source import read
    adapter = ControllerOwner(root)
    proof = doc["assurance"]
    proposal = proof["proposal"]
    require(doc["baseline_sha"] == source["base_commit"] and doc["phase"] == "cleaned"
            and proposal["implementation"] == digest({k: digest(read(root, k)) for k in OWNERS})
            and proposal["invocation"]["operation"] == "prepare"
            and doc["cleanup"]["qualification_status"] == doc["status"])
    with gate(root, shared=True) as (slot, workspace):
        value = current(slot, workspace)
        require(value["state"] == "completed" and value["producer"] == "qualification-controller"
                and value["recovery"]["run_id"] == doc["run_id"]
                and value["reservation_id"] == doc["p5_reservation_id"]
                and value["source_head"] == source["candidate_commit"]
                and value["source_tree"] == source["candidate_tree"])
        with adapter.open_run(root, value, shared=True) as fd:
            require(adapter.manifest(fd, value) == doc)
            terminal = adapter.verified_ready(fd, value)
            require(owner_digest(terminal) == value["terminal_digest"]
                    and adapter.outcome(terminal) == doc["status"])
