"""Profile-specific closure records and a common cooperative reference view.

This is not a global filesystem reference index or a second execution authority.
The original copy-only closure, owner-bound holds and cache reverse references
retain their formats. Unknown external consumers are never inferred absent.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import os
import re
import time

import dev_storage_policy as p
import dev_storage_profiles as profiles
from dev_storage_fs import identity, open_member, relative_dir, require_private, ordered_artifact_leases
from dev_storage_receipts import atomic_record, exists, record

VERSION = "pocketlab-lite.p4-summary-reference-closure/v1"
NAME = "reference-closure.json"
HOLDS = {"pin": "operator_pin", "audit": "audit_hold", "investigation": "investigation_hold"}
BOUNDARY = "isolated-summary-copy-only-v1"
REPORT_BOUNDARY = "isolated-report-tree-copy-only-v1"
REPORT_VERSION = "pocketlab-lite.p4-report-reference-closure/v1"
REPORT_PROFILE = "p4-generated-tree/v1"
PACKAGE_PROFILE = "p4-managed-compressed-package/v1"
PACKAGE_VERSION = "pocketlab-lite.p4-package-reference-closure/v1"
PACKAGE_FILES = {"owner.json", "terminal.json", "developer-source.tar.gz", "pocketlab-source-provenance.json",
                 "sbom-association.json", "sbom.spdx.json", ".developer-source.tar.gz.lock", ".sbom.spdx.json.lock"}
PACKAGE_FILES.add("p5-abandonment-closure.json")


@contextmanager
def _private_namespace(repo, base):
    """Open a private producer namespace below shared namespace parents."""
    parent, _, name = base.rpartition("/")
    if not parent:
        with relative_dir(repo, base, private=True) as fd:
            yield fd
        return
    with relative_dir(repo, parent) as parent_fd:
        with relative_dir(parent_fd, name, private=True) as fd:
            yield fd


def expected(owner):
    if owner["profile"] == PACKAGE_PROFILE:
        return {"schema_version": PACKAGE_VERSION, "producer_id": "source-packaging",
                "run_id": owner["run_id"], "owner_digest": p.digest(owner),
                "boundary": "isolated-developer-package-copy-only-v1",
                "registered_sources": ["producer-terminal-provenance", "package-namespace-lock",
                                       "manager-exact-plan-lineage", "operator-hold-records",
                                       "independent-package-classification"],
                "source_mutation_supported": False}
    report = owner["profile"] == REPORT_PROFILE
    return {"schema_version": REPORT_VERSION if report else VERSION, "producer_id": owner["producer_id"],
            "run_id": owner["run_id"], "owner_digest": p.digest(owner),
            "boundary": REPORT_BOUNDARY if report else BOUNDARY, "registered_sources": [
                "producer-terminal-provenance", "summary-namespace-lock",
                "manager-exact-plan-lineage", "operator-hold-records"],
            "source_mutation_supported": False}


def publish(fd, owner):
    atomic_record(fd, NAME, expected(owner), schema="p4-summary-reference-closure")


def inspect(store, fd, owner):
    # Closed membership: unexpected paths cannot be silently ignored. No
    # recursive traversal and no inference from an empty or missing directory.
    if owner["root_identity"] != p.digest(identity(fd)):
        raise p.PolicyError("P4_REFERENCE_ROOT_CHANGED")
    closure = record(fd, NAME, "p4-summary-reference-closure")
    if closure != expected(owner):
        raise p.PolicyError("P4_REFERENCE_CLOSURE_CHANGED")
    report = owner["profile"] == REPORT_PROFILE
    payload = "report" if report else "summary.json"
    package = owner["profile"] == PACKAGE_PROFILE
    base = (PACKAGE_FILES | {NAME}) if package else {"owner.json", payload, NAME}
    allowed = base | {"hold-" + kind + ".json" for kind in HOLDS}
    if package:
        allowed.update({"classification-review.json", "p5-recovery-ready.json", "p5-owner-terminal.json"})
    seen = set()
    with os.scandir(fd) as entries:
        for entry in entries:
            if entry.name not in allowed or not (entry.is_dir(follow_symlinks=False) if report and entry.name == payload else entry.is_file(follow_symlinks=False)):
                raise p.PolicyError("P4_REFERENCE_SCOPE_UNCERTAIN")
            with open_member(fd, entry.name, directory=report and entry.name == payload, private=True):
                pass
            seen.add(entry.name)
    if not base <= seen:
        raise p.PolicyError("P4_REFERENCE_CLOSURE_INCOMPLETE")
    active = {}
    for kind in sorted(HOLDS):
        name = "hold-" + kind + ".json"
        if name in seen:
            body = store.unseal(record(fd, name))
            if (set(body) != {"schema_version", "owner_digest", "kind", "recorded_at"}
                    or body["schema_version"] != "pocketlab-lite.p4-summary-hold/v1"
                    or body["owner_digest"] != p.digest(owner) or body["kind"] != kind):
                raise p.PolicyError("P4_REFERENCE_HOLD_INVALID")
            p.instant(body["recorded_at"])
            active[kind] = p.digest(body)
    return {"state": "complete_with_references" if active else "complete_empty",
            "contract_digest": p.digest(closure), "holds": active}


def hold(store, fd, owner, kind, intent, at):
    label = owner["producer_id"] + (":" + owner["artifact_class"] if "artifact_class" in owner else ":sanitized-test-report-tree" if owner["profile"] == REPORT_PROFILE else "")
    if kind not in HOLDS or intent != "hold:" + label + ":" + owner["run_id"] + ":" + kind:
        raise p.PolicyError("P4_EXPLICIT_HOLD_REQUIRED")
    current = inspect(store, fd, owner)
    if kind not in current["holds"]:
        body = {"schema_version": "pocketlab-lite.p4-summary-hold/v1",
                "owner_digest": p.digest(owner), "kind": kind, "recorded_at": p.utc(at)}
        atomic_record(fd, "hold-" + kind + ".json", store.seal(body))
    return inspect(store, fd, owner)


SHARED_VERSION = "pocketlab-lite.p4-shared-reference-view/v1"


def shared_view(owner, artifact_class, *, profile_reference_digest, holds,
                replacement_digest=None, reverse_reference_digests=()):
    """Deterministic projection of verified profile-specific reference facts.

    This is deliberately not persisted as another registry. No caller can
    use the view to grant execution or attest universal reader closure.
    The P2 evidence digest and P3 exact plan bind the resulting projection.
    """
    producer, profile = owner["producer_id"], owner["profile"]
    if (artifact_class not in profiles.classes_for(producer)
            or profile != profiles.profile_for_class(producer, artifact_class)
            or owner.get("artifact_class", artifact_class) != artifact_class):
        raise p.PolicyError("P4_SHARED_REFERENCE_SCOPE_UNSUPPORTED")
    mutable = artifact_class == profiles.CACHE_CLASS
    reverse = sorted(set(reverse_reference_digests))
    if set(holds) - set(HOLDS) or (not mutable and (replacement_digest is not None or reverse)):
        raise p.PolicyError("P4_SHARED_REFERENCE_SCOPE_INVALID")
    body = {"schema_version": SHARED_VERSION, "producer_id": producer,
            "artifact_class": artifact_class, "profile_id": profile,
            "run_id": owner["run_id"], "workspace": owner["workspace"],
            "root_identity": owner["root_identity"],
            "artifact_identity": p.digest([producer, artifact_class, profile,
                                           owner["workspace"], owner["run_id"], owner["root_identity"]]),
            "profile_reference_digest": profile_reference_digest,
            "holds": dict(holds), "replacement_digest": replacement_digest,
            "reverse_reference_digests": reverse,
            "boundary": "managed-cache-unresolved-consumers" if mutable else "registered-copy-only-derivative",
            "consumer_roles": ["producer-publisher", "lifecycle-manager", "qualification-readback"],
            "external_reader_closure": "unproven",
            "disposition": "incomplete" if mutable else "complete_with_references" if holds else "complete_empty",
            "source_mutation_admitted": False, "execution_authorization": False}
    p.validate_schema("p4-shared-reference-view", body)
    return {"body": body, "digest": p.digest(body)}


@contextmanager
def consumer_read_leases(repo, targets, *, timeout=1.0, cancelled=None,
                         consumer_id=None, dependency_root=None):
    """Hold one bounded, alias-rejected read transaction over registered artifacts.

    Caller selects source-owned producer namespaces; this is a cooperative
    coordination primitive, not authorization or evidence of external closure.
    Acquire all distinct namespaces first, then all exact artifact identities.
    Every opened descriptor and its pathname association are rechecked before
    returning results, while locks remain held.
    """
    if not isinstance(targets, (tuple, list)) or not 1 <= len(targets) <= 64:
        raise p.PolicyError("P4_LEASE_SCOPE_LIMIT")
    if not 0 <= timeout <= 60:
        raise p.PolicyError("P4_LEASE_TIMEOUT_INVALID")
    if (any(not p.safe_path(base) or not re.fullmatch(r"[a-f0-9]{32}", run)
            for base, run in targets) or len(set(targets)) != len(targets)):
        raise p.PolicyError("P4_LEASE_ALIAS")
    bases = sorted({base for base, _ in targets})
    # A namespace must not also contain another selected namespace; otherwise
    # independent directory locks would describe overlapping authority scopes.
    if any(right.startswith(left + "/") for left in bases for right in bases if left != right):
        raise p.PolicyError("P4_LEASE_NAMESPACE_OVERLAP")
    deadline = time.monotonic() + timeout
    with ExitStack() as stack:
        namespaces = {base: stack.enter_context(_private_namespace(repo, base))
                      for base in sorted({base for base, _ in targets})}
        for fd in namespaces.values():
            require_private(fd)
        stack.enter_context(ordered_artifact_leases(list(namespaces.values()), shared=True,
            timeout=max(0, deadline - time.monotonic()), cancelled=cancelled))
        artifacts = {(base, run): stack.enter_context(relative_dir(namespaces[base], run, private=True))
                     for base, run in targets}
        all_ids = [(identity(fd)["device"], identity(fd)["inode"])
                   for fd in [*namespaces.values(), *artifacts.values()]]
        if len(set(all_ids)) != len(all_ids):
            raise p.PolicyError("P4_LEASE_ALIAS")
        stack.enter_context(ordered_artifact_leases(list(artifacts.values()), shared=True,
            timeout=max(0, deadline - time.monotonic()), cancelled=cancelled))

        def stable():
            for base, fd in namespaces.items():
                with _private_namespace(repo, base) as current:
                    if identity(fd) != identity(current):
                        raise p.PolicyError("P4_PRODUCER_NAMESPACE_CHANGED")
            for (base, run), fd in artifacts.items():
                with relative_dir(namespaces[base], run, private=True) as current:
                    if identity(fd) != identity(current):
                        raise p.PolicyError("P4_REFERENCE_ROOT_CHANGED")

        dependency_scope = None
        if consumer_id is not None:
            import dev_storage_dependency_authority as dependencies
            owners = []
            for fd in artifacts.values():
                name = "payload-authority.json" if exists(fd, "payload-authority.json") else "owner.json"
                owner = record(fd, name)
                if owner.get("root_identity") != p.digest(identity(fd)):
                    raise p.PolicyError("P4_REFERENCE_ROOT_CHANGED")
                owners.append(owner)
            # Descriptor-bound filesystem access and the durable dependency
            # registry intentionally use different identities.  Callers that
            # provide a consumer identity must bind the registry to the
            # repository path explicitly; passing an open fd would otherwise
            # turn a valid readback into an ambiguous registry lookup.
            if dependency_root is None:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ROOT_REQUIRED")
            dependency_scope = stack.enter_context(
                dependencies.consumer_scope(dependency_root, owners, consumer_id))
        stable()
        yield {target: (namespaces[target[0]], fd) for target, fd in artifacts.items()}
        stable()
