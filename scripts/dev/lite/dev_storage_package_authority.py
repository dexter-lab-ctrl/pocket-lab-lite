"""Copy-only shared P3/P4 authority for an independently reviewed developer package.

Original package, provenance, SBOM and lock files remain intact. A completed
producer record is never sufficient: exact independent classification and
qualified capability are required. No extraction, promotion or retirement.
"""
from __future__ import annotations

from datetime import timedelta
import hashlib
from pathlib import Path

import dev_storage_activation as activation
import dev_storage_dependency_authority as dependencies
import dev_storage_qualification_authority as qualification
import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_references as references
import dev_storage_tree as tree
from dev_storage_authority import reject_tracked, run_id, workspace_identity
from dev_storage_fs import hash_fd, identity, open_member, relative_dir
from dev_storage_package_integrity import verify_archive
from dev_storage_package_producer import NAMESPACE, ARCHIVE, PROVENANCE, VERSION
from dev_storage_receipts import atomic_record, lock, open_store, record
from dev_storage_planning import now_utc
from dev_storage_summary_authority import SummaryAuthority, _RECOVERY, _repository
import release_source_package as package
import release_source_sbom as sbom

PRODUCER = "source-packaging"
REVIEW = "classification-review.json"
REVIEW_VERSION = "pocketlab-lite.p4-package-classification/v1"


def observe_package(root, repo, fd, run):
    """Read actual private producer bytes and pinned source, without authority."""
    run_id(run)
    owner = record(fd, "owner.json", "p4-developer-package")
    terminal = record(fd, "terminal.json", "p4-developer-package")
    provenance = record(fd, PROVENANCE)
    association = record(fd, "sbom-association.json")
    if (owner["record_type"] != "owner" or owner["producer_id"] != PRODUCER
            or owner["run_id"] != run or owner["workspace"] != workspace_identity(root, repo)
            or owner["root_identity"] != p.digest(identity(fd))
            or terminal["record_type"] != "terminal" or terminal["run_id"] != run
            or terminal["producer_id"] != PRODUCER or terminal["owner_digest"] != p.digest(owner)
            or terminal["outcome"] != "completed" or terminal["sbom_association"] != "validated"
            or p.instant(terminal["completed_at"]) < p.instant(owner["created_at"])
            or terminal["provenance_digest"] != p.digest(provenance)
            or terminal["association_digest"] != p.digest(association)
            or terminal["selection_digest"] != provenance["selection"]["selection_sha256"]
            or terminal["archive_digest"] != provenance["archive_sha256"]
            or provenance["source_commit"] != owner["source_commit"]
            or provenance["source_tree"] != owner["source_tree"]
            or provenance["repository"] != "dexter-lab-ctrl/pocket-lab-lite"
            or provenance["artifact"] != ARCHIVE or provenance["worktree_state"] != "clean"
            or provenance["schema_version"] != package.ARCHIVE_SCHEMA
            or provenance["provenance_schema"] != package.SOURCE_PROVENANCE_SCHEMA
            or association["schema_version"] != sbom.EVIDENCE_SCHEMA
            or association["source_sha256"] != terminal["archive_digest"]
            or association["source_commit"] != owner["source_commit"]
            or association["source_tree"] != owner["source_tree"]
            or association["source_archive"] != ARCHIVE
            or association["source_profile"] != "source" or association["source_mode"] != "file"
            or association["worktree_state"] != "clean"
            or association["status"] != "validated_structural_and_bounded_coverage"
            or association["sbom_artifact"] != "sbom.spdx.json"
            or association["signed_attestation"] is not False
            or association["production_coverage"] != "UNQUALIFIED_P7"):
        raise p.PolicyError("P4_PACKAGE_PROVENANCE_CHANGED")
    verify_archive(root, fd, ARCHIVE, provenance)
    with open_member(fd, "sbom.spdx.json", private=True) as payload:
        if hash_fd(payload, sbom.MAX_SBOM, seconds=120) != association["sbom_sha256"]:
            raise p.PolicyError("P4_PACKAGE_ASSOCIATION_CHANGED")
    with profiles.scope(profiles.PACKAGE), open_member(fd, ARCHIVE, private=True) as payload:
        measured = tree.observe(payload, ARCHIVE)
    if measured["members"][0]["sha256"] != terminal["archive_digest"]:
        raise p.PolicyError("P4_PACKAGE_ARCHIVE_CHANGED")
    return {"schema_version": VERSION, "producer_id": PRODUCER, "run_id": run,
            "artifact_class": profiles.PACKAGE_CLASS, "profile": profiles.PACKAGE,
            "workspace": owner["workspace"], "root_identity": owner["root_identity"],
            "source_commit": owner["source_commit"], "source_tree": owner["source_tree"],
            "completed_at": terminal["completed_at"],
            "source_digest": p.digest([owner, terminal, provenance, association]),
            "payload_digest": terminal["archive_digest"], "members": measured["members"]}


def require_classification_dependencies(root, owner):
    """Review publication is not a lifecycle grant; reject unresolved readers.

    Coverage is not manufactured here. Exact-plan admission remains responsible
    for the complete reference and capability gates.
    """
    dependencies.require_publication(root, owner)
    view = dependencies.target_status(root, owner)
    if (not view["publication_complete"] or view["unresolved_transactions"]
            or view["conflicting_references"] or view["active_references"]
            or view["retained_references"] or view["incoming_references"]):
        raise p.PolicyError("P4_PACKAGE_REFERENCE_PRESENT")


def verify_classification(store, root, owner, review, at, *, current_proof=None):
    p.validate_schema("p4-package-classification", review)
    body = review["body"]
    expected = {"schema_version": REVIEW_VERSION, "producer_id": PRODUCER,
                "workspace": owner["workspace"], "run_id": owner["run_id"],
                "source_commit": owner["source_commit"], "source_tree": owner["source_tree"],
                "owner_digest": p.digest(owner), "source_digest": owner["source_digest"],
                "archive_digest": owner["payload_digest"], "sensitivity": "routine",
                "copy_only": True, "promotion_supported": False}
    if any(body[key] != value for key, value in expected.items()):
        raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_CHANGED")
    if not p.instant(owner["completed_at"]) <= p.instant(body["reviewed_at"]) <= p.instant(at):
        raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_CHRONOLOGY")
    key = _classification_key(store, root, owner, body, at, current_proof=current_proof)
    if body["key_id"] != key["key_id"]:
        raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_UNTRUSTED")
    activation._verify_signature(key["key"], review["signature"], body,
                                 failure="P4_PACKAGE_CLASSIFICATION_SIGNATURE_INVALID")
    return p.digest(review)


def _classification_key(store, root, owner, body, at, *, current_proof=None):
    """Resolve the exact key allowed to review this package.

    Standard actual-producer qualification is intentionally independent of
    operational activation.  Its reviewed qualification context supplies the
    disposable development signer for the exact package run.  Outside that
    context, package classification retains the existing anchored trust path;
    an available local trust record or caller assertion cannot replace it.
    """
    active = qualification.current_body()
    if active is not None and active.get("assurance_profile") == "standard":
        if (active.get("production_activation") is not False
                or active.get("execution_authorization") is not False
                or active.get("producer_id") != PRODUCER
                or active.get("artifact_class") != profiles.PACKAGE_CLASS
                or active.get("producer_run_id") != owner["run_id"]
                or active.get("action") not in {"archive", "restore", "recover"}):
            raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_UNTRUSTED")
        if hashlib.sha256(bytes.fromhex(body["public_key"])).hexdigest() != body["key_id"]:
            raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_UNTRUSTED")
        return {"key": body["public_key"], "key_id": body["key_id"]}
    # A local trust record and a matching signature are historical evidence;
    # the current external anchor must also be observed for this invocation.
    if current_proof is None:
        current_proof = activation.current_proof(store, root, at, read_only=True)
    if current_proof["execution_authorization"] is not False:
        raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_UNTRUSTED")
    trust = activation._trust(store, root, at)
    if body["public_key"] != trust["key"]:
        raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_UNTRUSTED")
    return {"key": trust["key"], "key_id": trust["key_id"]}


def publish_standard_classification(root, run, private_key):
    """Publish a development-only Standard classification for one exact run.

    The case runner calls this only after actual publication and exact context
    issuance.  The stored review is self-contained for later Standard restore
    or recovery readback; operational callers still require the anchored trust
    branch above.
    """
    active = qualification.current_body()
    if (active is None or active.get("assurance_profile") != "standard"
            or active.get("production_activation") is not False
            or active.get("execution_authorization") is not False
            or active.get("producer_id") != PRODUCER
            or active.get("artifact_class") != profiles.PACKAGE_CLASS
            or active.get("producer_run_id") != run
            or active.get("action") not in {"archive", "restore", "recover"}):
        raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_UNTRUSTED")
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    public = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    with open_store(root) as store, lock(store.domain):
        with relative_dir(store.root, NAMESPACE + "/" + run, private=True) as fd:
            owner = observe_package(root, store.root, fd, run)
        body = {"schema_version": REVIEW_VERSION, "producer_id": PRODUCER,
                "workspace": owner["workspace"], "run_id": owner["run_id"],
                "source_commit": owner["source_commit"], "source_tree": owner["source_tree"],
                "owner_digest": p.digest(owner), "source_digest": owner["source_digest"],
                "archive_digest": owner["payload_digest"], "sensitivity": "routine",
                "copy_only": True, "promotion_supported": False,
                "key_id": hashlib.sha256(bytes.fromhex(public)).hexdigest(),
                "public_key": public, "reviewed_at": now_utc()}
        review = {"body": body, "signature": private_key.sign(p.canonical(body)).hex()}
        return PackageAuthority(root).publish_classification(
            store, run, review, "review-package:" + run + ":" + p.digest(review))


class PackageAuthority(SummaryAuthority):
    artifact_class = profiles.PACKAGE_CLASS
    profile = profiles.PACKAGE

    def __init__(self, root):
        self.root = Path(root)
        self.producer_id = PRODUCER
        self.base = NAMESPACE

    def _verified_owner(self, store, run):
        run_id(run)
        _repository(self.root, store)
        reject_tracked(self.root / self.base / run)
        with relative_dir(store.root, self.base + "/" + run, private=True) as fd:
            return observe_package(self.root, store.root, fd, run)

    def owner(self, store, run):
        value = super().owner(store, run)
        base = {k: v for k, v in value.items() if k not in {"activation", "reference_closure"}}
        recovery = _RECOVERY.get()
        at = recovery[4] if recovery is not None else now_utc()
        with relative_dir(store.root, self.base + "/" + run, private=True) as fd:
            review = record(fd, REVIEW, "p4-package-classification")
            value["review_digest"] = verify_classification(store, self.root, base, review, at)
        return value

    def accounting_owner(self, stack, store, run, *, at=None):
        # Independent classification remains anchored even without lifecycle
        # activation. This path must never repair migration lineage.
        from dev_storage_observation import tick
        value = super().accounting_owner(stack, store, run, at=at)
        base = {k: v for k, v in value.items() if k != "reference_closure"}
        checked_at = now_utc()
        tick()
        current_proof = activation.current_proof(store, self.root, checked_at, read_only=True)
        tick()
        with relative_dir(store.root, self.base + "/" + run, private=True) as fd:
            review = record(fd, REVIEW, "p4-package-classification")
            if at is not None and p.instant(review["body"]["reviewed_at"]) > p.instant(at):
                raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_CHRONOLOGY")
            value["review_digest"] = verify_classification(
                store, self.root, base, review, checked_at, current_proof=current_proof)
        value["accounting_anchor_digest"] = current_proof["anchor_digest"]
        value["accounting_current_proof_digest"] = p.digest(current_proof)
        return value

    def publish_classification(self, store, run, review, intent):
        """Independent review evidence only; never authorizes execution."""
        if intent != "review-package:" + run + ":" + p.digest(review):
            raise p.PolicyError("P4_PACKAGE_EXPLICIT_REVIEW_REQUIRED")
        store.require_clear()
        at = now_utc()
        active = qualification.current_body()
        standard_context = (active is not None
                            and active.get("assurance_profile") == "standard"
                            and active.get("production_activation") is False
                            and active.get("execution_authorization") is False
                            and active.get("producer_id") == PRODUCER
                            and active.get("artifact_class") == profiles.PACKAGE_CLASS
                            and active.get("producer_run_id") == run
                            and active.get("action") in {"archive", "restore", "recover"})
        current_proof = None
        if not standard_context:
            current_proof = activation.current_proof(store, self.root, at, read_only=True)
        with relative_dir(store.root, self.base, private=True) as namespace, lock(namespace):
            owner = self._verified_owner(store, run)
            with relative_dir(namespace, run, private=True) as fd, lock(fd):
                # Same exact-artifact writer lease as the lifecycle manager.
                # Classification must not race a cooperating consumer readback.
                if observe_package(self.root, store.root, fd, run) != owner:
                    raise p.PolicyError("P4_PACKAGE_PROVENANCE_CHANGED")
                if references.inspect(store, fd, owner)["state"] != "complete_empty":
                    raise p.PolicyError("P4_PACKAGE_REFERENCE_PRESENT")
                require_classification_dependencies(self.root, owner)
                digest = verify_classification(
                    store, self.root, owner, review, at, current_proof=current_proof)
                if p.instant(at) - p.instant(review["body"]["reviewed_at"]) > timedelta(days=1):
                    raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_STALE")
                with relative_dir(namespace, run, private=True) as current:
                    if identity(current) != identity(fd):
                        raise p.PolicyError("P4_PACKAGE_ROOT_CHANGED")
                atomic_record(fd, REVIEW, review, schema="p4-package-classification")
                with relative_dir(namespace, run, private=True) as current:
                    if identity(current) != identity(fd):
                        raise p.PolicyError("P4_PACKAGE_ROOT_CHANGED")
                with relative_dir(store.root, self.base) as current:
                    if identity(current) != identity(namespace):
                        raise p.PolicyError("P4_PRODUCER_NAMESPACE_CHANGED")
                # Read back the immutable review while the namespace and
                # artifact writer leases are still held.  A successful atomic
                # write without this exact readback is not publication proof.
                if record(fd, REVIEW, "p4-package-classification") != review:
                    raise p.PolicyError("P4_PACKAGE_CLASSIFICATION_CHANGED")
        return {"review_digest": digest, "execution_authorization": False}

    def members(self, owner):
        return owner["members"]

    def metadata(self, owner):
        return [self.base + "/" + owner["run_id"] + "/" + name
                for name in ("owner.json", "terminal.json", PROVENANCE, "sbom-association.json",
                             "sbom.spdx.json", REVIEW, references.NAME)]

    def original_name(self, owner):
        return ARCHIVE

    def source(self, stack, store, owner, *, quarantine=False, allow_absent=False):
        if quarantine:
            raise p.PolicyError("P4_PACKAGE_QUARANTINE_UNSUPPORTED")
        relative = self.base + "/" + owner["run_id"]
        parent = stack.enter_context(relative_dir(store.root, relative, private=True))
        if p.digest(identity(parent)) != owner["root_identity"]:
            raise p.PolicyError("P4_PACKAGE_ROOT_CHANGED")
        fd = stack.enter_context(open_member(parent, ARCHIVE, private=True))
        with profiles.scope(profiles.PACKAGE):
            snapshot = tree.observe(fd, ARCHIVE)
        if snapshot["members"] != self.members(owner):
            raise p.PolicyError("P4_PACKAGE_ARCHIVE_CHANGED")
        path = relative + "/" + ARCHIVE
        return {"parent": parent, "name": ARCHIVE, "path": path, "fd": fd,
                "snapshot": snapshot, "allocated": snapshot["allocated"],
                "fingerprint": p.digest([owner, path, snapshot["fingerprint"]])}

    def facts(self, owner, source, at):
        row, refs = super().facts(owner, source, at)
        row["manifest_schema"] = VERSION
        evidence = [owner["review_digest"]]
        if "accounting_anchor_digest" in owner:
            evidence.append(owner["accounting_anchor_digest"])
        row["evidence_refs"] = sorted(set(row["evidence_refs"] + evidence))
        return row, refs
