"""Narrow authority for fresh, verified managed cache payloads.

No installer, proof environment, legacy cache, arbitrary path, or whole
generation can be retired. The shared lifecycle manager owns all effects.
Replacement holds are durable and deliberately cannot be silently released.
"""
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path
import os
import re

import dev_storage_adapters as a
import dev_storage_cache_payload as payload
import dev_storage_dependency_authority as dependencies
import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_references as references
import dev_storage_tree as tree
from dev_storage_authority import reject_tracked, run_id
from dev_storage_fs import identity, open_member, relative_dir, require_private, ordered_artifact_leases
from dev_storage_receipts import DOMAIN, atomic_record, exists, lock, record
from dev_storage_summary_authority import SummaryAuthority, _repository, _RECOVERY

PRODUCER = "developer-tool-cache"
REPLACEMENT = "replacement.json"
VERSION = "pocketlab-lite.p4-cache-replacement/v1"
GRACE = timedelta(days=7)


def reverse_name(run):
    return "replacement-hold-" + run_id(run) + ".json"


def metadata(store, root, run):
    with relative_dir(store.root, payload.NAMESPACE + "/" + run_id(run), private=True) as fd:
        return payload.metadata(root, store.root, fd, run)


def readback(store, root, run):
    with relative_dir(store.root, payload.NAMESPACE + "/" + run_id(run), private=True) as fd:
        return payload.readback(root, store.root, fd, run)


def inspect_holds(store, fd, owner):
    holds = {}
    for kind in references.HOLDS:
        name = "hold-" + kind + ".json"
        if exists(fd, name):
            value = store.unseal(record(fd, name))
            if (set(value) != {"owner_digest", "kind", "recorded_at"}
                    or value["owner_digest"] != p.digest(owner) or value["kind"] != kind):
                raise p.PolicyError("P4_CACHE_HOLD_CHANGED")
            p.instant(value["recorded_at"])
            holds[kind] = p.digest(value)
    return holds


def namespace_entries(fd, original):
    # Only fixed producer metadata and payload/proof top-level entries.
    # Proof environment internals are never admitted for removal.
    dirs = ({original["tool_id"]} if original.get("method", "github-release") == "github-release"
            else {"wheelhouse", "offline-proof", "home", "tmp"})
    files = {"owner.json", "terminal.json", payload.NAME, REPLACEMENT,
             "wheelhouse-evidence.json", "requirements.lock", "p5-recovery-ready.json",
             "bootstrap-distributions.json", "installed-distributions.json"}
    files.update("hold-" + kind + ".json" for kind in references.HOLDS)
    inbound = []
    with os.scandir(fd) as entries:
        for entry in entries:
            if entry.name in dirs and entry.is_dir(follow_symlinks=False):
                continue
            if entry.name in files and entry.is_file(follow_symlinks=False):
                continue
            if re.fullmatch(r"replacement-hold-[a-f0-9]{32}\.json", entry.name) and entry.is_file(follow_symlinks=False):
                inbound.append(entry.name)
                if len(inbound) > 256:
                    raise p.PolicyError("P4_CACHE_REFERENCE_LIMIT")
                continue
            raise p.PolicyError("P4_CACHE_REFERENCE_SCOPE_UNCERTAIN")
    return inbound


def binding(store, root, original, terminal, owner, fd):
    if namespace_entries(fd, original):
        raise p.PolicyError("P4_CACHE_REPLACEMENT_IN_USE")
    value = store.unseal(record(fd, REPLACEMENT))
    if (set(value) != {"schema_version", "comparison", "bound_at"}
            or value["schema_version"] != VERSION):
        raise p.PolicyError("P4_CACHE_REPLACEMENT_CHANGED")
    p.instant(value["bound_at"])
    comparison = value["comparison"]
    replacement = run_id(comparison["replacement_run_id"])
    with relative_dir(store.root, payload.NAMESPACE + "/" + replacement, private=True) as second:
        new = payload.readback(root, store.root, second, replacement)
        if (reverse_name(owner["run_id"]) not in namespace_entries(second, new[0])
                or exists(second, REPLACEMENT)
                or store.unseal(record(second, reverse_name(owner["run_id"]))) != value
                or payload.compare((original, terminal, owner, None), new) != comparison):
            raise p.PolicyError("P4_CACHE_REPLACEMENT_CHANGED")
    return value


def require_replacement_dependency(root, original, replacement, comparison):
    """The permanent sealed reverse hold must have its exact C1 lineage."""
    source = dependencies.endpoint_for_owner(original)
    target = dependencies.endpoint_for_owner(replacement)
    rows = [row for row in dependencies.direct_dependencies(root, target)
            if row["source"] == source and row["relation_type"] == "replacement_lineage"
            and row["state"] == "retained"]
    if len(rows) != 1 or rows[0]["lineage"].get("plan_id") != p.digest(comparison):
        raise p.PolicyError("P4_CACHE_REPLACEMENT_DEPENDENCY_INCOMPLETE")
    return rows[0]


def bind_replacement(store, root, old, replacement, *, intent, at):
    _repository(root, store)
    store.require_clear()
    old, replacement = run_id(old), run_id(replacement)
    if old == replacement:
        raise p.PolicyError("P4_CACHE_REPLACEMENT_UNSUITABLE")
    with relative_dir(store.root, payload.NAMESPACE, private=True) as namespace, lock(namespace):
        with relative_dir(namespace, old, private=True) as first, relative_dir(namespace, replacement, private=True) as second, ordered_artifact_leases((first, second)):
            left = payload.readback(root, store.root, first, old)
            right = payload.readback(root, store.root, second, replacement)
            comparison = payload.compare(left, right)
            dependencies.require_publication(root, left[2])
            dependencies.require_publication(root, right[2])
            if (intent != "bind-cache-replacement:" + p.digest(comparison)
                    or namespace_entries(first, left[0])
                    or exists(second, REPLACEMENT)
                    or inspect_holds(store, first, left[2])):
                raise p.PolicyError("P4_CACHE_EXPLICIT_REPLACEMENT_REQUIRED")
            namespace_entries(second, right[0])
            for name, original in ((old, first), (replacement, second)):
                reject_tracked(root / payload.NAMESPACE / name)
                with relative_dir(namespace, name, private=True) as current:
                    if identity(current) != identity(original):
                        raise p.PolicyError("P4_CACHE_ROOT_CHANGED")
            # Reverse hold first: interrupted binding preserves the replacement.
            # Retry uses the same immutable record rather than replacing it.
            reverse = reverse_name(old)
            if exists(second, reverse):
                value = store.unseal(record(second, reverse))
                if (set(value) != {"schema_version", "comparison", "bound_at"}
                        or value["schema_version"] != VERSION or value["comparison"] != comparison):
                    raise p.PolicyError("P4_CACHE_REPLACEMENT_CHANGED")
                p.instant(value["bound_at"])
            else:
                if exists(first, REPLACEMENT):
                    raise p.PolicyError("P4_CACHE_REPLACEMENT_CHANGED")
                value = {"schema_version": VERSION, "comparison": comparison, "bound_at": p.utc(at)}
                atomic_record(second, reverse, store.seal(value))
            if exists(first, REPLACEMENT):
                if store.unseal(record(first, REPLACEMENT)) != value:
                    raise p.PolicyError("P4_CACHE_REPLACEMENT_CHANGED")
            else:
                atomic_record(first, REPLACEMENT, store.seal(value))
            if binding(store, root, *left[:3], first) != value:
                raise p.PolicyError("P4_CACHE_REPLACEMENT_CHANGED")
            dependencies.record_link(
                root, left[2], right[2], "replacement_lineage", state="retained",
                at=value["bound_at"], plan_id=p.digest(comparison))
            require_replacement_dependency(root, left[2], right[2], comparison)
            with relative_dir(store.root, payload.NAMESPACE, private=True) as current:
                if identity(current) != identity(namespace):
                    raise p.PolicyError("P4_CACHE_ROOT_CHANGED")
    return {**value, "execution_authorization": False}


class CacheAuthority(SummaryAuthority):
    capabilities = frozenset({"archive", "quarantine", "retire", "restore", "recover"})
    artifact_class = profiles.CACHE_CLASS
    profile = profiles.CACHE

    def __init__(self, root):
        self.root = Path(root)
        self.producer_id = PRODUCER
        self.base = payload.NAMESPACE

    def coordinate_artifacts(self, stack, store, namespace, run, *, shared):
        # Namespace lock is held first. Resolve the immutable replacement
        # association there, then acquire both physical identities in order.
        owner = self._verified_owner(store, run_id(run))
        replacement = run_id(owner["replacement"]["comparison"]["replacement_run_id"])
        first = stack.enter_context(relative_dir(namespace, run, private=True))
        second = stack.enter_context(relative_dir(namespace, replacement, private=True))
        stack.enter_context(ordered_artifact_leases((first, second), shared=shared))
        self._namespace_stable(store)
        for name, fd in ((run, first), (replacement, second)):
            with relative_dir(namespace, name, private=True) as current:
                if identity(current) != identity(fd):
                    raise p.PolicyError("P4_CACHE_ROOT_CHANGED")
        if self._verified_owner(store, run) != owner:
            raise p.PolicyError("P4_CACHE_AUTHORITY_CHANGED")

    def _verified_owner(self, store, run):
        _repository(self.root, store)
        reject_tracked(self.root / self.base / run_id(run))
        original, terminal, owner, _ = metadata(store, self.root, run)
        with relative_dir(store.root, self.base + "/" + run, private=True) as fd:
            replacement = binding(store, self.root, original, terminal, owner, fd)
            replacement_run = replacement["comparison"]["replacement_run_id"]
            _, _, replacement_owner, _ = metadata(store, self.root, replacement_run)
            dependencies.require_publication(self.root, owner)
            dependencies.require_publication(self.root, replacement_owner)
            require_replacement_dependency(self.root, owner, replacement_owner, replacement["comparison"])
            holds = inspect_holds(store, fd, owner)
        return {**owner, "completed_at": terminal["completed_at"], "replacement": replacement,
                "holds": holds}

    def owner(self, store, run):
        recovery = _RECOVERY.get()
        if recovery is not None and recovery[1] != run:
            raise p.PolicyError("P4_RECOVERY_ORIGINAL_AUTHORITY_REQUIRED")
        self._namespace_stable(store)
        activation = self.admit(store)
        owner = self._verified_owner(store, run)
        self._namespace_stable(store)
        return {**owner, "activation": activation}

    def accounting_owner(self, stack, store, run, *, at=None):
        # Cache observations remain P2-protected where reader closure is
        # incomplete; this is not cache lifecycle activation.
        self.accounting_coordinate(stack, store, run)
        return self._verified_owner(store, run)

    def reference_status(self, store, run, *, kind=None, intent=None, at=None):
        _repository(self.root, store)
        with relative_dir(store.root, self.base, private=True) as namespace, lock(namespace, shared=kind is None):
            original, terminal, owner, _ = metadata(store, self.root, run)
            with relative_dir(namespace, run_id(run), private=True) as fd, lock(fd, shared=kind is None):
                inbound = namespace_entries(fd, original)
                holds = inspect_holds(store, fd, owner)
                if kind is not None:
                    if kind not in references.HOLDS or intent != "hold:" + PRODUCER + ":" + self.artifact_class + ":" + run + ":" + kind:
                        raise p.PolicyError("P4_EXPLICIT_HOLD_REQUIRED")
                    if kind not in holds:
                        atomic_record(fd, "hold-" + kind + ".json", store.seal(
                            {"owner_digest": p.digest(owner), "kind": kind, "recorded_at": p.utc(at)}))
                        holds = inspect_holds(store, fd, owner)
                replacement = None
                if exists(fd, REPLACEMENT) and not inbound:
                    replacement = binding(store, self.root, original, terminal, owner, fd)
                reverse = []
                for name in sorted(inbound):
                    value = store.unseal(record(fd, name))
                    if (value.get("schema_version") != VERSION
                            or value.get("comparison", {}).get("replacement_run_id") != run
                            or value["comparison"].get("replacement_payload_digest") != p.digest(owner)
                            or reverse_name(value["comparison"]["old_run_id"]) != name):
                        raise p.PolicyError("P4_CACHE_REVERSE_HOLD_CHANGED")
                    p.instant(value["bound_at"])
                    reverse.append(p.digest(value))
                view = references.shared_view(owner, self.artifact_class,
                    profile_reference_digest=p.digest([owner, terminal]), holds=holds,
                    replacement_digest=p.digest(replacement) if replacement else None,
                    reverse_reference_digests=reverse)
                return {"producer_id": PRODUCER, "run_id": run, "holds": holds,
                        "replacement": replacement, "inbound_holds": sorted(inbound),
                        "shared_reference": view, "state": "protected",
                        "execution_authorization": False}

    def members(self, owner):
        return owner["members"]

    def metadata(self, owner):
        base = self.base + "/" + owner["run_id"] + "/"
        replacement = self.base + "/" + owner["replacement"]["comparison"]["replacement_run_id"] + "/"
        return [base + name for name in ("owner.json", "terminal.json", payload.NAME, REPLACEMENT)] + [
            replacement + name for name in ("owner.json", "terminal.json", payload.NAME, reverse_name(owner["run_id"]))]

    def original_name(self, owner):
        return payload.LOGICAL

    def original_path(self, owner):
        return self.base + "/" + owner["run_id"] + "/" + owner["payload_path"]

    def source(self, stack, store, owner, *, quarantine=False, allow_absent=False):
        path = self.original_path(owner)
        if quarantine:
            parent = stack.enter_context(store.directory("quarantine"))
            name = owner["run_id"] + ".payload"
            path = DOMAIN + "/quarantine/" + name
        else:
            root = stack.enter_context(relative_dir(store.root, self.base + "/" + owner["run_id"], private=True))
            if p.digest(identity(root)) != owner["root_identity"]:
                raise p.PolicyError("P4_CACHE_ROOT_CHANGED")
            original, _, _, _ = payload.metadata(self.root, store.root, root, owner["run_id"])
            parent, name = stack.enter_context(payload.payload_parent(root, original))
        reject_tracked(self.root / path)
        immutable = {key: value for key, value in owner.items() if key != "activation"}
        if not exists(parent, name):
            if not allow_absent:
                raise p.PolicyError("P4_CACHE_PAYLOAD_MISSING")
            return {"parent": parent, "name": name, "path": path, "fd": None,
                    "snapshot": None, "allocated": None, "fingerprint": p.digest([immutable, path, "absent"])}
        fd = stack.enter_context(open_member(parent, name, directory=True, private=True))
        snapshot = tree.observe(fd, payload.LOGICAL)
        if p.digest(identity(fd)) != owner["payload_identity"] or snapshot["members"] != owner["members"]:
            raise p.PolicyError("P4_CACHE_PAYLOAD_CHANGED")
        return {"parent": parent, "name": name, "path": path, "fd": fd, "snapshot": snapshot,
                "allocated": snapshot["allocated"], "fingerprint": p.digest([immutable, path, snapshot["fingerprint"]])}

    def stable(self, store, owner, source):
        if self.owner(store, owner["run_id"]) != owner:
            raise p.PolicyError("P4_CACHE_AUTHORITY_CHANGED")
        with ExitStack() as stack:
            actual = self.source(stack, store, owner, quarantine=source["path"].startswith(DOMAIN + "/quarantine/"),
                                 allow_absent=source["fd"] is None)
            if (identity(actual["parent"]) != identity(source["parent"])
                    or actual["fingerprint"] != source["fingerprint"]
                    or actual["snapshot"] != source["snapshot"]):
                raise p.PolicyError("P4_CACHE_PAYLOAD_CHANGED")

    def facts(self, owner, source, at):
        immutable = {key: value for key, value in owner.items() if key != "activation"}
        row = a.facts_row(PRODUCER, owner["run_id"], self.original_path(owner), "reusable_cache",
            at, schema=payload.VERSION, source=p.digest(immutable), state="completed", outcome="success",
            original="completed", existence="present" if source["fd"] is not None else "absent",
            ownership="verified", containment="verified", sensitivity="routine",
            anchor=owner["completed_at"], evidence=[p.digest(immutable), p.digest(owner["replacement"])],
            signals={**dict.fromkeys(p.SIGNAL_REASONS, False),
                     **{references.HOLDS[kind]: True for kind in owner["holds"]}})
        # A replacement and the local cooperative lock are not evidence that
        # external consumers are closed. Keep all cache lifecycle scopes
        # protected until a reviewed applicable closure is actually integrated.
        view = references.shared_view(owner, self.artifact_class,
            profile_reference_digest=p.digest(immutable), holds=owner["holds"],
            replacement_digest=p.digest(owner["replacement"]))
        row["evidence_refs"] = sorted(set(row["evidence_refs"] + [view["digest"]]))
        row.update(reference_complete=False, regeneration_verified=True, storage_tier="local_working")
        if source["fd"] is not None:
            row["measurement"].update(apparent_bytes=source["snapshot"]["apparent"],
                allocated_bytes=source["allocated"], measured_scope="subtree", measurement_status="current",
                allocation_identity=p.digest(identity(source["fd"])), disjoint=True, reason=None)
        return row, []
