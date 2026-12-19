"""Trusted P3 producer execution authority and isolated qualification implementation."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import hashlib
import gzip
from typing import Protocol
import dev_storage_tree as tree
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import uuid

import dev_storage_adapters as a
import dev_storage_archive as archive
import dev_storage_policy as p
import dev_storage_observation as observation
from dev_storage_fs import (absolute_dir, hash_fd, identity, open_member, relative_dir,
                            rename_noreplace, require_private, same_mount, stat_key)
from dev_storage_planning import MUTATIONS, admit_plan, check_id, make_plan, now_utc
from dev_storage_receipts import (DOMAIN, Store, atomic_bytes, atomic_record, exists,
                                  lock, open_store, reason, record, initialize_domain)

PRODUCER = "p3-qualification-fixture"
MARKER = "qualification.json"
RUN_RE = re.compile(r"[a-f0-9]{32}")
FIXTURE_VERSION = "pocketlab-lite.dev-storage-qualification-fixture/v1"
EFFECTS = {"archive": "archive_published", "quarantine": "quarantine_published",
           "retire": "source_retired", "restore": "restore_published"}


def run_id(value):
    if not isinstance(value, str) or not RUN_RE.fullmatch(value):
        raise p.PolicyError("P3_FIXTURE_ID_INVALID")
    return value


def payload_for(run):
    return ("Pocket Lab Lite P3 synthetic lifecycle qualification\n" + run_id(run) + "\n").encode("ascii")


def workspace_identity(root, fd):
    return p.digest([str(root), identity(fd)])


def reject_tracked(path):
    """Check exact Git ownership, including an enclosing checkout, without globbing."""
    path = Path(path)
    probe = path if path.is_dir() else path.parent
    # A missing leaf is checked against its nearest existing ancestor.
    while not probe.exists():
        probe = probe.parent
    # Do not trust Git environment overrides in an admission decision.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    # If no ancestor has a .git marker this is an isolated non-Git workspace.
    if not any(os.path.lexists(parent / ".git") for parent in (probe, *probe.parents)):
        return
    try:
        result = subprocess.run(["git", "-C", str(probe), "rev-parse", "--show-toplevel"],
                                env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=observation.remaining(5), check=False)
        if result.returncode or len(result.stdout) > 4096:
            raise p.PolicyError("P3_GIT_AUTHORITY_UNAVAILABLE")
        top = Path(os.fsdecode(result.stdout.rstrip(b"\n")))
        if not path.is_relative_to(top) or path == top or ".git" in path.relative_to(top).parts:
            raise p.PolicyError("P3_TRACKED_OR_GIT_ROOT")
        if observation.active():
            # A staged tracked path may change without a HEAD/tree change.
            # Worktree gitfiles or unsafe index paths fail closed in accounting.
            with absolute_dir(top) as repo, relative_dir(repo, ".git") as git_dir:
                with open_member(git_dir, "index", metadata_only=True):
                    pass
        query = subprocess.run(["git", "--literal-pathspecs", "-C", str(top), "ls-files",
                                "--cached", "--error-unmatch", "--", str(path.relative_to(top))],
                               env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=observation.remaining(5), check=False)
        if observation.active():
            with absolute_dir(top) as repo, relative_dir(repo, ".git") as git_dir:
                with open_member(git_dir, "index", metadata_only=True):
                    pass
        if query.returncode == 0:
            raise p.PolicyError("P3_TRACKED_SOURCE")
        if query.returncode != 1:
            raise p.PolicyError("P3_GIT_AUTHORITY_UNAVAILABLE")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise p.PolicyError("P3_GIT_AUTHORITY_UNAVAILABLE") from exc


def initialize_qualification(root, *, at, kind="file"):
    """Test harness API: allocate a fresh private workspace and known payload.

    No public import/registration command, no real repository marker creation,
    no existing-directory adoption, and no arbitrary input bytes.
    """
    root = Path(root)
    p.instant(at)
    if kind not in {"file", "tree", "compressed", "profile-tree", "profile-compressed"}:
        raise p.PolicyError("P3_FIXTURE_KIND_INVALID")
    if not root.is_absolute() or root.name in {"", ".", "..", ".git", ".pocketlab-dev"}:
        raise p.PolicyError("P3_FIXTURE_ROOT_INVALID")
    with absolute_dir(root.parent) as parent:
        require_private(parent)
        reject_tracked(root)
        os.mkdir(root.name, 0o700, dir_fd=parent)
        os.fsync(parent)
        with open_member(parent, root.name, directory=True, private=True) as repo:
            if archive.mount_details(repo)["filesystem"] not in archive.LOCAL_DURABLE_FS:
                from dev_storage_allocation import allocation_binding_active, require_active_mount
                if not allocation_binding_active():
                    raise p.PolicyError("P3_LOCAL_PROVIDER_UNSUPPORTED")
                require_active_mount(repo)
            with relative_dir(repo, DOMAIN, create=True, private=True) as domain:
                marker = {"schema_version": FIXTURE_VERSION, "workspace": workspace_identity(root, repo),
                          "nonce": uuid.uuid4().hex}
                atomic_record(domain, MARKER, marker)
                initialize_domain(domain, qualification=True)
                run = uuid.uuid4().hex
                with relative_dir(domain, "fixtures", private=True) as fixtures:
                    os.mkdir(run, 0o700, dir_fd=fixtures)
                    os.fsync(fixtures)
                    with relative_dir(fixtures, run, private=True) as owned:
                        data = payload_for(run)
                        owner = {"schema_version": FIXTURE_VERSION, "run_id": run,
                                 "created_at": p.utc(at), "workspace": marker["workspace"],
                                 "nonce": marker["nonce"], "payload_digest": hashlib.sha256(data).hexdigest()}
                        if kind == "file":
                            atomic_bytes(owned, archive.MEMBER, data)
                        else:
                            owner["kind"] = kind
                            owner["schema_version"] = FIXTURE_VERSION.replace("/v1", "/v2")
                            expected = expected_members(run, kind)
                            owner["payload_digest"] = p.digest(expected)
                            if kind in {"compressed", "profile-compressed"}:
                                atomic_bytes(owned, "payload.gz", gzip.compress(data, mtime=0))
                            elif kind == "profile-tree":
                                with relative_dir(owned, "artifact", create=True, private=True) as artifact:
                                    for index in range(600):
                                        atomic_bytes(artifact, f"item-{index:04d}.txt", data)
                            else:
                                with relative_dir(owned, "artifact", create=True, private=True) as artifact:
                                    with relative_dir(artifact, "nested", create=True, private=True) as nested:
                                        atomic_bytes(nested, "data.bin", bytes(range(32)))
                                    with relative_dir(artifact, "empty", create=True, private=True):
                                        pass
                                    atomic_bytes(artifact, "note.txt", data)
                        atomic_record(owned, "owner.json", owner)
    return run



def fixture_kind(owner):
    return owner.get("kind", "file")


def logical_name(owner):
    return {"file": archive.MEMBER, "compressed": "payload.gz", "tree": "artifact", "profile-tree": "artifact", "profile-compressed": "payload.gz"}[fixture_kind(owner)]


def expected_members(run, kind):
    def file(name, data):
        return {"name": name, "type": "file", "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
    def directory(name):
        return {"name": name, "type": "directory", "size": 0, "sha256": None}
    data = payload_for(run)
    if kind == "tree":
        return [directory("artifact"), directory("artifact/empty"), directory("artifact/nested"),
                file("artifact/nested/data.bin", bytes(range(32))), file("artifact/note.txt", data)]
    if kind == "profile-tree":
        return [directory("artifact")] + [file(f"artifact/item-{index:04d}.txt", data) for index in range(600)]
    if kind in {"compressed", "profile-compressed"}:
        return [file("payload.gz", gzip.compress(data, mtime=0))]
    if kind == "file":
        return [file(archive.MEMBER, data)]
    raise p.PolicyError("P3_FIXTURE_KIND_INVALID")


class ExecutionAuthority(Protocol):
    """Trusted code registration only. Observe and coordinate exact producer objects.

    Future P4 implementations must prove lifecycle/process/lease/reference facts,
    supply an exact descriptor-bound source and hold their producer-owned lock
    until publication completes. Caller metadata is never an authority adapter.
    """
    producer_id: str
    capabilities: frozenset

    def admit(self, store): ...
    def owner(self, store, run): ...
    def source(self, stack, store, owner, *, quarantine=False, allow_absent=False): ...
    def stable(self, store, owner, source): ...
    def members(self, owner): ...
    def facts(self, owner, source, at): ...
    def coordinate(self, stack, store, *, run=None, shared=False): ...
    def metadata(self, owner): ...
    def original_name(self, owner): ...


class QualificationAuthority:
    producer_id = PRODUCER
    capabilities = frozenset({"archive", "quarantine", "retire", "restore", "recover"})

    def __init__(self, root):
        self.root = Path(root)

    def coordinate(self, stack, store, *, run=None, shared=False):
        # Distinct lock on the invocation-owned fixture namespace. There is no
        # live producer after initialization; all fixture operations use it.
        fd = stack.enter_context(store.directory("fixtures"))
        stack.enter_context(lock(fd, shared=shared))
        if run is not None:
            artifact = stack.enter_context(relative_dir(fd, run_id(run), private=True))
            stack.enter_context(lock(artifact, shared=shared))
            with relative_dir(fd, run, private=True) as current:
                if identity(current) != identity(artifact):
                    raise p.PolicyError("P4_REFERENCE_ROOT_CHANGED")
        self.admit(store)

    def metadata(self, owner):
        return [DOMAIN + "/fixtures/" + owner["run_id"] + "/owner.json"]

    def original_name(self, owner):
        return logical_name(owner)

    def admit(self, store):
        require_private(store.root)
        store.stable()
        if archive.mount_details(store.root)["filesystem"] not in archive.LOCAL_DURABLE_FS:
            from dev_storage_allocation import allocation_binding_active, require_active_mount
            if allocation_binding_active():
                require_active_mount(store.root)
        if exists(store.root, ".git"):
            raise p.PolicyError("P3_REAL_PRODUCER_AUTHORITY_REQUIRED")
        with absolute_dir(self.root) as current:
            if identity(current) != identity(store.root):
                raise p.PolicyError("P3_WORKSPACE_CHANGED")
        marker = record(store.domain, MARKER)
        if (set(marker) != {"schema_version", "workspace", "nonce"}
                or marker["schema_version"] != FIXTURE_VERSION
                or marker["workspace"] != workspace_identity(self.root, store.root)
                or not isinstance(marker["nonce"], str) or not RUN_RE.fullmatch(marker["nonce"])):
            raise p.PolicyError("P3_QUALIFICATION_PROVENANCE_INVALID")
        reject_tracked(self.root / DOMAIN)
        return marker

    def owner(self, store, run):
        run_id(run)
        marker = self.admit(store)
        with store.directory("fixtures/" + run) as fd:
            owner = record(fd, "owner.json")
        kind = fixture_kind(owner)
        keys = {"schema_version", "run_id", "created_at", "workspace", "nonce", "payload_digest"}
        if kind not in {"file", "tree", "compressed", "profile-tree", "profile-compressed"}:
            raise p.PolicyError("P3_FIXTURE_KIND_INVALID")
        version = FIXTURE_VERSION
        if kind != "file":
            keys.add("kind")
            version = FIXTURE_VERSION.replace("/v1", "/v2")
        expected = (hashlib.sha256(payload_for(run)).hexdigest() if kind == "file"
                    else p.digest(expected_members(run, kind)))
        if (set(owner) != keys or owner["schema_version"] != version
                or owner["run_id"] != run or owner["workspace"] != marker["workspace"]
                or owner["nonce"] != marker["nonce"] or owner["payload_digest"] != expected):
            raise p.PolicyError("P3_FIXTURE_PROVENANCE_INVALID")
        p.instant(owner["created_at"])
        return owner

    def members(self, owner):
        rows = expected_members(owner["run_id"], fixture_kind(owner))
        return rows  # all new operations use the common version-2 archive engine

    def source(self, stack, store, owner, *, quarantine=False, allow_absent=False):
        run = owner["run_id"]
        logical = logical_name(owner)
        relative = ("quarantine/" + run + ".payload" if quarantine
                    else "fixtures/" + run + "/" + logical)
        parent, name = relative.rsplit("/", 1)
        fd = stack.enter_context(store.directory(parent))
        path = DOMAIN + "/" + relative
        if not exists(fd, name):
            if allow_absent:
                return {"parent": fd, "name": name, "path": path, "fd": None,
                        "fingerprint": None, "allocated": None, "snapshot": None}
            raise p.PolicyError("P3_SOURCE_ABSENT")
        opened = stack.enter_context(open_member(fd, name, directory=fixture_kind(owner) in {"tree", "profile-tree"}, private=True))
        snapshot = tree.observe(opened, logical)
        if snapshot["members"] != expected_members(run, fixture_kind(owner)):
            raise p.PolicyError("P3_FIXTURE_PAYLOAD_CHANGED")
        fingerprint = p.digest([p.digest(owner), path, snapshot["fingerprint"]])
        return {"parent": fd, "name": name, "path": path, "fd": opened,
                "fingerprint": fingerprint, "allocated": snapshot["allocated"], "snapshot": snapshot}

    def stable(self, store, owner, source):
        self.admit(store)
        if self.owner(store, owner["run_id"]) != owner:
            raise p.PolicyError("P3_FIXTURE_PROVENANCE_CHANGED")
        relative_parent = source["path"].removeprefix(DOMAIN + "/").rsplit("/", 1)[0]
        with store.directory(relative_parent) as current_parent:
            if identity(current_parent) != identity(source["parent"]):
                raise p.PolicyError("P3_SOURCE_PARENT_CHANGED")
        if source["fd"] is None:
            if exists(source["parent"], source["name"]):
                raise p.PolicyError("P3_SOURCE_CHANGED")
            return
        with open_member(source["parent"], source["name"], directory=fixture_kind(owner) in {"tree", "profile-tree"}, private=True) as current:
            snapshot = tree.observe(current, logical_name(owner))
            if (identity(current) != identity(source["fd"]) or snapshot != source["snapshot"]
                    or p.digest([p.digest(owner), source["path"], snapshot["fingerprint"]]) != source["fingerprint"]):
                raise p.PolicyError("P3_SOURCE_CHANGED")

    def facts(self, owner, source, at):
        row = a.facts_row(self.producer_id, owner["run_id"], source["path"], "regenerable_scratch",
                          at, schema="1", source=p.digest(owner), state="completed",
                          outcome="success", original="completed",
                          existence="present" if source["fd"] is not None else "absent",
                          ownership="verified", containment="verified", sensitivity="routine",
                          anchor=owner["created_at"], evidence=[p.digest(owner)],
                          signals=dict.fromkeys(p.SIGNAL_REASONS, False))
        row.update(reference_complete=True, regeneration_verified=True, storage_tier="local_working")
        if source["fd"] is not None:
            row["measurement"].update(apparent_bytes=source["snapshot"]["apparent"],
                allocated_bytes=source["allocated"], measured_scope="subtree" if fixture_kind(owner) in {"tree", "profile-tree"} else "exact",
                measurement_status="current", allocation_identity=p.digest(identity(source["fd"])),
                disjoint=True, reason=None)
        return row, []


def registered_authority(root, producer_id=PRODUCER, *, artifact_class=None):
    # No dynamic import, caller-supplied class or manifest permission flag.
    if producer_id == PRODUCER and artifact_class is None:
        return QualificationAuthority(root)
    from dev_storage_summary_authority import PRODUCERS, SummaryAuthority
    from dev_storage_activation import SUMMARY_CLASS, REPORT_CLASS
    repository_marker = Path(root) / DOMAIN / "repository.json"
    if (producer_id in PRODUCERS
            and (artifact_class == SUMMARY_CLASS
                 or (artifact_class is None and repository_marker.is_file()))):
        return SummaryAuthority(root, producer_id)
    if producer_id in PRODUCERS and artifact_class == REPORT_CLASS:
        from dev_storage_report_authority import ReportAuthority
        return ReportAuthority(root, producer_id)
    from dev_storage_profiles import COMPONENTS, PACKAGE_CLASS, CACHE_CLASS
    if producer_id == "developer-tool-cache" and artifact_class == CACHE_CLASS:
        from dev_storage_cache_authority import CacheAuthority
        return CacheAuthority(root)
    if producer_id == "source-packaging" and artifact_class == PACKAGE_CLASS:
        from dev_storage_package_authority import PackageAuthority
        return PackageAuthority(root)
    if producer_id in COMPONENTS and artifact_class == COMPONENTS[producer_id][0]:
        from dev_storage_component_authority import ComponentAuthority
        return ComponentAuthority(root, producer_id)
    raise p.PolicyError("P3_PRODUCER_AUTHORITY_UNSUPPORTED")


def initialize_repository_evidence(root, *, intent):
    """Explicit operator setup of a distinct protected real repository domain.

    No synthetic marker, producer registration, archive root or mutation authority.
    """
    root = Path(root)
    if root != p.ROOT or intent != "initialize:repository-p3-evidence":
        raise p.PolicyError("P3_EXPLICIT_EVIDENCE_SETUP_REQUIRED")
    with absolute_dir(root) as repo:
        if not exists(repo, ".git"):
            raise p.PolicyError("P3_REPOSITORY_IDENTITY_UNPROVEN")
        reject_tracked(root / DOMAIN)
        # Existing .pocketlab-dev may have producer-owned data; never adopt
        # an existing storage-p3 directory or replace its keys.
        try:
            os.mkdir(".pocketlab-dev", 0o700, dir_fd=repo)
            os.fsync(repo)
        except FileExistsError:
            pass
        with relative_dir(repo, ".pocketlab-dev") as parent:
            os.mkdir("storage-p3", 0o700, dir_fd=parent)
            os.fsync(parent)
            with relative_dir(parent, "storage-p3", private=True) as domain:
                initialize_domain(domain)
                atomic_record(domain, "repository.json", {
                    "schema_version": "pocketlab-lite.dev-storage-domain/v1",
                    "repository": "dexter-lab-ctrl/pocket-lab-lite",
                    "workspace": workspace_identity(root, repo),
                    "domain": p.digest(identity(domain))})
    return {"initialized": True, "execution_authorization": False}
