"""P4 authority for newly produced, deterministic completion-summary projections.

These are disposable derived summaries, not retained HTML, raw traces, runtime
state or authoritative receipts. Their only consumer is this lifecycle manager.
The producer publishes once; the manager uses the same namespace lock. Existing
runs cannot be adopted. Archive/restore copy only; no source retirement.
"""
from __future__ import annotations

from contextlib import ExitStack
import hashlib
import os
from pathlib import Path

import dev_storage_adapters as a
import dev_storage_policy as p
import dev_storage_tree as tree
from dev_storage_authority import reject_tracked, run_id, workspace_identity
from dev_storage_fs import absolute_dir, identity, open_member, relative_dir, read_bounded, require_private
from dev_storage_planning import check_id, now_utc
from dev_storage_receipts import DOMAIN, atomic_bytes, atomic_record, exists, lock, record

VERSION = "pocketlab-lite.p4-completion-summary/v1"
PROFILE = "p4-small-completion-summary/v1"
MAX_SUMMARY = 4096
PRODUCERS = {
    "pocketlab-lite.docs-playwright": ".pocketlab-dev/validation/docs-scratch/p4-summaries",
    "browser-tests": ".pocketlab-dev/browser-summaries",
}
CAPABILITIES = frozenset({"archive", "restore", "recover"})
NAME = "summary.json"


def _source_path(producer, run):
    run_id(run)
    if producer == "pocketlab-lite.docs-playwright":
        return a.DOCS + "/receipts/" + run + ".json"
    if producer == "browser-tests":
        return ".pocketlab-dev/browser-runs/" + run + "/terminal.json"
    raise p.PolicyError("P4_PRODUCER_UNSUPPORTED")


def _source_record(repo, producer, run):
    path = _source_path(producer, run)
    parent, name = path.rsplit("/", 1)
    with relative_dir(repo, parent) as fd:
        value = p.decode(read_bounded(fd, name, 16 * 1024, private=False))
    if not isinstance(value, dict) or value.get("run_id") != run:
        raise p.PolicyError("P4_SUMMARY_SOURCE_INVALID")
    if producer == "pocketlab-lite.docs-playwright":
        if (value.get("schema_version") != 2 or value.get("producer") != producer
                or value.get("lifecycle_state") != "completed"
                or (value.get("test_outcome") or {}).get("status") != "success"
                or (value.get("test_outcome") or {}).get("exit_code") != 0
                or (value.get("cleanup") or {}).get("removed_owned_scratch") is not True
                or (value.get("cleanup") or {}).get("status") != "removed-owned-disposable-scratch"):
            raise p.PolicyError("P4_SUMMARY_SOURCE_NOT_SUCCESSFUL")
        # The existing P1A manifest/receipt pairing is also required.
        with relative_dir(repo, a.DOCS + "/manifests") as fd:
            manifest = p.decode(read_bounded(fd, run + ".json", 64 * 1024, private=False))
        if (manifest.get("schema_version") != 2 or manifest.get("p4_summary_contract") != VERSION
                or (manifest.get("repository") or {}).get("repository_root") != str(p.ROOT)
                or manifest.get("run_id") != run or manifest.get("producer") != producer
                or manifest.get("lifecycle_state") != "completed"
                or manifest.get("completed_at") != value.get("completed_at")
                or manifest.get("test_outcome") != value.get("test_outcome")
                or (manifest.get("cleanup") or {}).get("removed_owned_scratch") is not True
                or (manifest.get("cleanup") or {}).get("status") != "removed-owned-disposable-scratch"):
            raise p.PolicyError("P4_SUMMARY_SOURCE_CONFLICT")
        evidence = p.digest([manifest, value])
    else:
        p.validate_schema("p4-browser-run", value)
        with relative_dir(repo, ".pocketlab-dev/browser-runs/" + run) as fd:
            owner = record(fd, "owner.json", "p4-browser-run")
        if (value["record_type"] != "terminal" or value["outcome"] != "success"
                or value["exit_code"] != 0 or owner["record_type"] != "owner"
                or owner.get("p4_summary_contract") != VERSION
                or owner["run_id"] != run or value["owner_digest"] != p.digest(owner)
                or owner["workspace_digest"] != workspace_identity(p.ROOT, repo)
                or owner["root_identity_digest"] != _directory_identity(repo, ".pocketlab-dev/browser-runs/" + run)):
            raise p.PolicyError("P4_SUMMARY_SOURCE_CONFLICT")
        evidence = p.digest([owner, value])
    return p.utc(value["completed_at"]), evidence


def _directory_identity(repo, relative):
    with relative_dir(repo, relative) as fd:
        return p.digest(identity(fd))


def _payload(producer, run, completed, source_digest):
    # No paths, output, arbitrary text, credentials or raw evidence.
    return p.canonical({"schema_version": VERSION, "producer_id": producer,
                        "run_id": run, "completed_at": completed,
                        "outcome": "success", "source_digest": source_digest}) + b"\n"


def publish_completion_summary(root, producer, run):
    """Producer call after its successful terminal record; never imports arbitrary bytes."""
    if producer not in PRODUCERS:
        raise p.PolicyError("P4_PRODUCER_UNSUPPORTED")
    run_id(run)
    root = Path(root)
    if root != p.ROOT:
        raise p.PolicyError("P4_REPOSITORY_REQUIRED")
    base = PRODUCERS[producer]
    reject_tracked(root / base)
    with absolute_dir(root) as repo, relative_dir(repo, base, create=True) as namespace:
        require_private(namespace)
        with lock(namespace):
            completed, evidence = _source_record(repo, producer, run)
            os.mkdir(run, 0o700, dir_fd=namespace)  # no adoption or replacement
            os.fsync(namespace)
            with relative_dir(namespace, run, private=True) as owned:
                payload = _payload(producer, run, completed, evidence)
                atomic_bytes(owned, NAME, payload, limit=MAX_SUMMARY)
                atomic_record(owned, "owner.json", {
                    "schema_version": VERSION, "producer_id": producer, "run_id": run,
                    "completed_at": completed, "source_digest": evidence,
                    "workspace": workspace_identity(root, repo),
                    "root_identity": p.digest(identity(owned)),
                    "payload_digest": hashlib.sha256(payload).hexdigest(),
                    "profile": PROFILE,
                }, schema="p4-summary-owner")
    return run


def _integration_digest():
    # Bind activation to implementation and canonical policy/registry, not the
    # mutable branch name. Subsequent implementation changes require review.
    base = Path(__file__).resolve().parent
    names = ("dev_storage_summary_authority.py", "dev_storage_authority.py",
             "dev_storage_execution.py", "dev_storage_recovery.py", "dev_storage_tree.py", "dev_storage_profiles.py", "docs_scratch_lifecycle.py",
             "dev_storage_archive.py", "dev_storage_manager.py", "dev_storage_planning.py",
             "dev_storage_fs.py", "dev_storage_receipts.py", "dev_storage_capacity.py",
             "dev_storage_provider.py", "run-docs-tests.py", "dev_storage_browser.py",
             "dev_storage_policy.py", "dev_storage_adapters.py", "dev_storage_inventory.py",
             "dev_storage_protected.py")
    return p.digest([[(n, hashlib.sha256((base / n).read_bytes()).hexdigest()) for n in names],
                     p.load_json(p.CONTRACT / "policy.json"),
                     p.load_json(p.CONTRACT / "producer-registry.json"),
                     [(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
                      for path in sorted(p.CONTRACT.glob("*.schema.json"))]])


def _repository(root, store):
    if root != p.ROOT:
        raise p.PolicyError("P4_REPOSITORY_REQUIRED")
    store.stable()
    marker = record(store.domain, "repository.json")
    expected = {"schema_version": "pocketlab-lite.dev-storage-domain/v1",
                "repository": "dexter-lab-ctrl/pocket-lab-lite",
                "workspace": workspace_identity(root, store.root),
                "domain": p.digest(identity(store.domain))}
    if marker != expected or not exists(store.root, ".git"):
        raise p.PolicyError("P4_REPOSITORY_EVIDENCE_INVALID")
    reject_tracked(root / DOMAIN)


def _activation_name(producer):
    if producer not in PRODUCERS:
        raise p.PolicyError("P4_PRODUCER_UNSUPPORTED")
    return "p4-activation-" + p.digest(producer)[:24] + ".json"


def activate(root, store, producer, qualification_digest, intent, at):
    """Explicit operator attestation of independent qualification; not proof of it."""
    _repository(root, store)
    store.require_clear()
    check_id(qualification_digest)
    if intent != "activate:" + producer + ":" + qualification_digest:
        raise p.PolicyError("P4_EXPLICIT_ACTIVATION_REQUIRED")
    name = _activation_name(producer)
    if exists(store.domain, name):
        raise p.PolicyError("P4_ACTIVATION_ALREADY_RECORDED")
    # Existing stores may not have controlled restore space. Never adopt an
    # unsafe directory; all new restores remain outside producer roots.
    with relative_dir(store.domain, "restores", create=True, private=True):
        pass
    body = {"schema_version": "pocketlab-lite.p4-activation/v1",
            "producer_id": producer, "profile": PROFILE, "capabilities": sorted(CAPABILITIES),
            "qualification_digest": qualification_digest, "integration_digest": _integration_digest(),
            "workspace": workspace_identity(root, store.root), "activated_at": p.utc(at)}
    atomic_record(store.domain, name, store.seal(body))
    return {"activation_id": p.digest(body), "qualification": "operator_attested",
            "execution_authorization": False}


def revoke(root, store, producer, activation_id, intent, at):
    _repository(root, store)
    store.require_clear()
    name = _activation_name(producer)
    body = store.unseal(record(store.domain, name))
    if check_id(activation_id) != p.digest(body) or intent != "revoke:" + producer + ":" + activation_id:
        raise p.PolicyError("P4_EXPLICIT_REVOCATION_REQUIRED")
    atomic_record(store.domain, name + ".revoked", store.seal({
        "activation_id": activation_id, "revoked_at": p.utc(at)}))
    return {"revoked": True, "execution_authorization": False}


class SummaryAuthority:
    """Fixed producer contract; no arbitrary roots, manifest permission bits or plugins."""
    capabilities = CAPABILITIES

    def __init__(self, root, producer):
        self.root = Path(root)
        self.producer_id = producer
        self.base = PRODUCERS[producer]

    def admit(self, store):
        _repository(self.root, store)
        name = _activation_name(self.producer_id)
        if not exists(store.domain, name) or exists(store.domain, name + ".revoked"):
            raise p.PolicyError("P4_PRODUCER_ACTIVATION_REQUIRED")
        body = store.unseal(record(store.domain, name))
        if (body.get("schema_version") != "pocketlab-lite.p4-activation/v1"
                or body.get("producer_id") != self.producer_id or body.get("profile") != PROFILE
                or body.get("capabilities") != sorted(CAPABILITIES)
                or body.get("workspace") != workspace_identity(self.root, store.root)
                or body.get("integration_digest") != _integration_digest()):
            raise p.PolicyError("P4_ACTIVATION_CHANGED")
        check_id(body.get("qualification_digest"))
        p.instant(body["activated_at"])
        return p.digest(body)

    def coordinate(self, stack, store):
        self.admit(store)
        fd = stack.enter_context(relative_dir(store.root, self.base))
        require_private(fd)
        stack.enter_context(lock(fd))
        self.admit(store)

    def owner(self, store, run):
        run_id(run)
        activation = self.admit(store)
        reject_tracked(self.root / self.base / run)
        with relative_dir(store.root, self.base + "/" + run) as fd:
            require_private(fd)
            owner = record(fd, "owner.json", "p4-summary-owner")
            completed, evidence = _source_record(store.root, self.producer_id, run)
            payload = _payload(self.producer_id, run, completed, evidence)
            expected = {"schema_version": VERSION, "producer_id": self.producer_id,
                        "run_id": run, "completed_at": completed, "source_digest": evidence,
                        "workspace": workspace_identity(self.root, store.root),
                        "root_identity": p.digest(identity(fd)),
                        "payload_digest": hashlib.sha256(payload).hexdigest(), "profile": PROFILE}
            if owner != expected:
                raise p.PolicyError("P4_SUMMARY_PROVENANCE_CHANGED")
        return {**owner, "activation": activation}

    def members(self, owner):
        payload = _payload(self.producer_id, owner["run_id"], owner["completed_at"], owner["source_digest"])
        return [{"name": NAME, "type": "file", "size": len(payload),
                 "sha256": owner["payload_digest"]}]

    def metadata(self, owner):
        return [self.base + "/" + owner["run_id"] + "/owner.json",
                _source_path(self.producer_id, owner["run_id"])]

    def original_name(self, owner):
        return NAME

    def source(self, stack, store, owner, *, quarantine=False, allow_absent=False):
        if quarantine:
            raise p.PolicyError("P4_SUMMARY_QUARANTINE_UNSUPPORTED")
        relative = self.base + "/" + owner["run_id"]
        parent = stack.enter_context(relative_dir(store.root, relative))
        require_private(parent)
        if p.digest(identity(parent)) != owner["root_identity"]:
            raise p.PolicyError("P4_SUMMARY_ROOT_CHANGED")
        fd = stack.enter_context(open_member(parent, NAME, private=True))
        if os.fstat(fd).st_size > MAX_SUMMARY:
            raise p.PolicyError("P4_SUMMARY_SIZE_LIMIT")
        snapshot = tree.observe(fd, NAME)
        if snapshot["members"] != self.members(owner):
            raise p.PolicyError("P4_SUMMARY_PAYLOAD_CHANGED")
        path = relative + "/" + NAME
        return {"parent": parent, "name": NAME, "path": path, "fd": fd,
                "snapshot": snapshot, "allocated": snapshot["allocated"],
                "fingerprint": p.digest([owner, path, snapshot["fingerprint"]])}

    def stable(self, store, owner, source):
        if self.owner(store, owner["run_id"]) != owner:
            raise p.PolicyError("P4_SUMMARY_AUTHORITY_CHANGED")
        with ExitStack() as stack:
            current = self.source(stack, store, owner)
            if (identity(current["parent"]) != identity(source["parent"])
                    or identity(current["fd"]) != identity(source["fd"])
                    or current["snapshot"] != source["snapshot"]):
                raise p.PolicyError("P4_SUMMARY_SOURCE_CHANGED")

    def facts(self, owner, source, at):
        # Scope is the deterministic, isolated derivative only. Its upstream
        # receipt remains protected; no report/trace or runtime data is admitted.
        row = a.facts_row(self.producer_id, owner["run_id"], source["path"],
            "regenerable_scratch", at, schema=VERSION, source=p.digest(owner),
            state="completed", outcome="success", original="completed", existence="present",
            ownership="verified", containment="verified", sensitivity="routine",
            anchor=owner["completed_at"], evidence=[owner["source_digest"], p.digest(owner)],
            signals=dict.fromkeys(p.SIGNAL_REASONS, False))
        row.update(reference_complete=True, regeneration_verified=True, storage_tier="local_working")
        row["measurement"].update(apparent_bytes=source["snapshot"]["apparent"],
            allocated_bytes=source["allocated"], measured_scope="exact", measurement_status="current",
            allocation_identity=p.digest(identity(source["fd"])), disjoint=True, reason=None)
        return row, []
