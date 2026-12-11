"""Actual cache payload identity and exact replacement readback.

Only freshly producer-published reusable payload bytes are represented. The
PyPI proof environment, installer receipts, terminal evidence and legacy
generations are not payload members. Comparison never grants execution.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import platform
import sys

import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_tree as tree
import documentation_security_tools as tools
from dev_storage_authority import run_id, reject_tracked, workspace_identity
from dev_storage_fs import absolute_dir, identity, open_member, relative_dir, require_private, read_bounded, ordered_artifact_leases
from dev_storage_receipts import atomic_record, lock, record

VERSION = "pocketlab-lite.p4-cache-payload-owner/v1"
NAME = "payload-authority.json"
NAMESPACE = ".pocketlab-dev/tools/p4-cache-generations"
LOGICAL = "payload"
MAX_RECORD = 256 * 1024


def source_binding(root):
    from dev_storage_qualification_preflight import git
    if (Path(git(root, "rev-parse", "--show-toplevel")) != root
            or git(root, "status", "--porcelain", "--untracked-files=normal")):
        raise p.PolicyError("P4_CACHE_SOURCE_UNREVIEWED")
    return git(root, "rev-parse", "HEAD"), git(root, "rev-parse", "HEAD^{tree}")


def tool_for(owner):
    values = [row for row in tools.load_meta()["tools"] if row["id"] == owner["tool_id"]]
    if (len(values) != 1 or p.digest(values[0]) != owner["tool_contract_digest"]
            or values[0]["version"] != owner["version"] or tools.arch_id() != owner["architecture"]
            or values[0]["install"]["method"] != owner.get("method", "github-release")):
        raise p.PolicyError("P4_CACHE_TOOL_CONTRACT_CHANGED")
    return values[0]


def logical_path(owner):
    if owner.get("method", "github-release") == "github-release":
        parts = [owner["tool_id"], owner["version"], owner["architecture"]]
        if not all(p.safe_path(part) and "/" not in part for part in parts):
            raise p.PolicyError("P4_CACHE_TOOL_IDENTITY_INVALID")
        return "/".join(parts)
    if owner.get("method") == "pypi-venv":
        return "wheelhouse"
    raise p.PolicyError("P4_CACHE_TOOL_SCOPE_UNSUPPORTED")


@contextmanager
def payload_parent(fd, owner):
    path = logical_path(owner)
    base, _, leaf = path.rpartition("/")
    if base:
        with relative_dir(fd, base) as parent:
            yield parent, leaf
    else:
        yield fd, leaf


def compatibility(tool, owner):
    method = owner.get("method", "github-release")
    runtime = None
    if method == "pypi-venv":
        from dev_storage_pypi_generation import _packaging
        _, tags, _, _, _ = _packaging()
        runtime = [platform.python_version(), sorted(str(tag) for tag in tags())]
    return p.digest([tool, owner["architecture"], sys.platform, runtime])


def _proof(root, fd, owner, tool, artifact_digest, artifact_bytes):
    if owner.get("method", "github-release") == "github-release":
        from dev_storage_cache_generation import github_payload
        name, digest, size = github_payload(fd, tool, owner["architecture"])
        if (digest, size) != (artifact_digest, artifact_bytes):
            raise p.PolicyError("P4_CACHE_PAYLOAD_PROOF_CHANGED")
        with payload_parent(fd, owner) as (parent, leaf), open_member(parent, leaf, directory=True) as payload:
            manifest_raw = read_bounded(payload, "verified.json", 16 * 1024, private=False)
        return hashlib.sha256(manifest_raw).hexdigest(), {name: (size, digest),
                    "verified.json": (len(manifest_raw), hashlib.sha256(manifest_raw).hexdigest())}
    from dev_storage_pypi_generation import MANIFEST, wheel_rows, lock_bytes, verify_installed
    manifest = record(fd, MANIFEST, "p4-pypi-wheelhouse", limit=512 * 1024)
    rows = wheel_rows(root / "wheelhouse")
    if (manifest["owner_digest"] != p.digest(owner) or manifest["members"] != rows
            or manifest["architecture"] != owner["architecture"]
            or manifest["python"] != platform.python_version() or manifest["platform"] != sys.platform
            or manifest["total_bytes"] != sum(row["bytes"] for row in rows)
            or (p.digest(manifest), manifest["total_bytes"]) != (artifact_digest, artifact_bytes)):
        raise p.PolicyError("P4_CACHE_PAYLOAD_PROOF_CHANGED")
    raw = read_bounded(fd, "requirements.lock", 256 * 1024)
    baseline = p.decode(read_bounded(fd, "bootstrap-distributions.json", 256 * 1024, private=False))
    installed = p.decode(read_bounded(fd, "installed-distributions.json", 256 * 1024, private=False))
    if (raw != lock_bytes(rows) or hashlib.sha256(raw).hexdigest() != manifest["lock_digest"]
            or verify_installed(rows, baseline, installed) != manifest["installed_digest"]):
        raise p.PolicyError("P4_CACHE_PAYLOAD_PROOF_CHANGED")
    return p.digest(manifest), {row["filename"]: (row["bytes"], row["sha256"]) for row in rows}


def _private_payload(fd, owner, expected):
    # Only the fixed actual payload files verified by the producer are adjusted.
    # Unknown members, links, special files and unexpected names fail closed.
    with payload_parent(fd, owner) as (parent, leaf), open_member(parent, leaf, directory=True) as payload:
        with os.scandir(payload) as entries:
            names = set()
            for entry in entries:
                if entry.name not in expected or entry.name in names or not entry.is_file(follow_symlinks=False):
                    raise p.PolicyError("P4_CACHE_PAYLOAD_MEMBERSHIP_CHANGED")
                names.add(entry.name)
        if names != set(expected):
            raise p.PolicyError("P4_CACHE_PAYLOAD_MEMBERSHIP_CHANGED")
        for name in sorted(names):
            with open_member(payload, name) as member:
                info = os.fstat(member)
                if info.st_uid != os.geteuid() or info.st_nlink != 1:
                    raise p.PolicyError("P4_CACHE_PAYLOAD_OWNERSHIP_CHANGED")
                os.fchmod(member, 0o600)
                os.fsync(member)
        if os.fstat(payload).st_uid != os.geteuid():
            raise p.PolicyError("P4_CACHE_PAYLOAD_OWNERSHIP_CHANGED")
        os.fchmod(payload, 0o700)
        os.fsync(payload)


def observe(fd, owner, expected):
    with payload_parent(fd, owner) as (parent, leaf), open_member(parent, leaf, directory=True, private=True) as payload:
        with profiles.scope(profiles.CACHE):
            snapshot = tree.observe(payload, LOGICAL)
        rows = snapshot["members"]
        if (rows[0] != {"name": LOGICAL, "type": "directory", "size": 0, "sha256": None}
                or any(row["type"] != "file" for row in rows[1:])
                or {row["name"].removeprefix(LOGICAL + "/"): (row["size"], row["sha256"])
                    for row in rows[1:]} != expected):
            raise p.PolicyError("P4_CACHE_PAYLOAD_MEMBERSHIP_CHANGED")
        return p.digest(identity(payload)), snapshot


def publish(root, fd, owner, tool, source, digest, size):
    # The generation writer already holds the namespace and exact generation
    # locks. No post-hoc adoption of a pre-existing generation is exposed.
    if source_binding(root) != source:
        raise p.PolicyError("P4_CACHE_SOURCE_CHANGED")
    generation = root / NAMESPACE / owner["run_id"]
    reject_tracked(generation)
    proof, expected = _proof(generation, fd, owner, tool, digest, size)
    _private_payload(fd, owner, expected)
    payload_identity, snapshot = observe(fd, owner, expected)
    if _proof(generation, fd, owner, tool, digest, size) != (proof, expected):
        raise p.PolicyError("P4_CACHE_PAYLOAD_PROOF_CHANGED")
    if source_binding(root) != source:
        raise p.PolicyError("P4_CACHE_SOURCE_CHANGED")
    value = {"schema_version": VERSION, "producer_id": "developer-tool-cache",
             "run_id": owner["run_id"], "workspace": owner["workspace"],
             "root_identity": owner["root_identity"], "owner_digest": p.digest(owner),
             "source_commit": source[0], "source_tree": source[1],
             "profile": profiles.CACHE, "artifact_class": profiles.CACHE_CLASS,
             "payload_identity": payload_identity, "payload_path": logical_path(owner),
             "members": snapshot["members"], "member_digest": p.digest(snapshot["members"]),
             "proof_digest": proof, "compatibility_digest": compatibility(tool, owner),
             "artifact_digest": digest, "artifact_bytes": size,
             "execution_authorization": False}
    atomic_record(fd, NAME, value, schema="p4-cache-payload-owner", limit=MAX_RECORD)
    import dev_storage_dependency_authority as dependencies
    dependencies.record_publication(
        root, value,
        p.digest([source[0], source[1], owner["tool_contract_digest"],
                  owner["tool_id"], owner["version"], owner["architecture"]]),
        "git-tool-contract", source_producer="git-source", source_run=source[0],
        source_artifact_class="tool-source", source_profile="p4-tool-source/v1",
        at=owner["created_at"])
    return value


def metadata(root, repo, fd, run):
    run_id(run)
    require_private(fd)
    owner = record(fd, "owner.json", "p4-cache-generation")
    terminal = record(fd, "terminal.json", "p4-cache-generation")
    value = record(fd, NAME, "p4-cache-payload-owner", limit=MAX_RECORD)
    tool = tool_for(owner)
    if (owner["record_type"] != "owner" or owner["run_id"] != run
            or owner["workspace"] != workspace_identity(root, repo)
            or owner["root_identity"] != p.digest(identity(fd))
            or terminal["record_type"] != "terminal" or terminal["run_id"] != run
            or terminal["schema_version"] != owner["schema_version"]
            or terminal.get("method") != owner.get("method")
            or terminal["owner_digest"] != p.digest(owner)
            or terminal["outcome"] != "verified" or not terminal["upstream_and_offline_verified"]
            or p.instant(terminal["completed_at"]) < p.instant(owner["created_at"])
            or value["run_id"] != run or value["workspace"] != owner["workspace"]
            or value["root_identity"] != owner["root_identity"] or value["owner_digest"] != p.digest(owner)
            or value["payload_path"] != logical_path(owner)
            or value["member_digest"] != p.digest(value["members"])
            or value["compatibility_digest"] != compatibility(tool, owner)
            or (value["artifact_digest"], value["artifact_bytes"]) != (terminal["artifact_sha256"], terminal["artifact_bytes"])):
        raise p.PolicyError("P4_CACHE_PAYLOAD_PROVENANCE_CHANGED")
    # Pinned historical Git objects must still identify the original source.
    from dev_storage_package_integrity import _git
    if _git(root, "rev-parse", value["source_commit"] + "^{tree}", limit=4096).decode().strip() != value["source_tree"]:
        raise p.PolicyError("P4_CACHE_SOURCE_CHANGED")
    return owner, terminal, value, tool


def readback(root, repo, fd, run):
    owner, terminal, value, tool = metadata(root, repo, fd, run)
    proof, expected = _proof(root / NAMESPACE / run, fd, owner, tool,
                             value["artifact_digest"], value["artifact_bytes"])
    payload_identity, snapshot = observe(fd, owner, expected)
    if (proof != value["proof_digest"] or payload_identity != value["payload_identity"]
            or snapshot["members"] != value["members"]):
        raise p.PolicyError("P4_CACHE_PAYLOAD_PROVENANCE_CHANGED")
    return owner, terminal, value, snapshot


def compare(old, replacement):
    _, old_terminal, first, _ = old
    _, new_terminal, second, _ = replacement
    if (first["run_id"] == second["run_id"] or first["root_identity"] == second["root_identity"]
            or first["payload_identity"] == second["payload_identity"]
            or first["workspace"] != second["workspace"]
            or first["compatibility_digest"] != second["compatibility_digest"]
            or first["members"] != second["members"]
            or p.instant(new_terminal["completed_at"]) <= p.instant(old_terminal["completed_at"])):
        raise p.PolicyError("P4_CACHE_REPLACEMENT_UNSUITABLE")
    return {"old_run_id": first["run_id"], "replacement_run_id": second["run_id"],
            "old_payload_digest": p.digest(first), "replacement_payload_digest": p.digest(second),
            "old_terminal_digest": p.digest(old_terminal), "replacement_terminal_digest": p.digest(new_terminal),
            "member_digest": first["member_digest"], "compatibility_digest": first["compatibility_digest"],
            "execution_authorization": False}


def compare_runs(root, old, replacement):
    root = Path(root)
    if root != p.ROOT:
        raise p.PolicyError("P4_CACHE_REPOSITORY_REQUIRED")
    run_id(old)
    run_id(replacement)
    with absolute_dir(root) as repo, relative_dir(repo, NAMESPACE, private=False) as namespace, lock(namespace, shared=True):
        require_private(namespace)
        before = identity(namespace)
        with relative_dir(namespace, old, private=True) as first, relative_dir(namespace, replacement, private=True) as second, ordered_artifact_leases((first, second), shared=True):
            result = compare(readback(root, repo, first, old), readback(root, repo, second, replacement))
            for name, original in ((old, first), (replacement, second)):
                with relative_dir(namespace, name, private=True) as current:
                    if identity(current) != identity(original):
                        raise p.PolicyError("P4_CACHE_ROOT_CHANGED")
        with relative_dir(repo, NAMESPACE) as current:
            if identity(current) != before:
                raise p.PolicyError("P4_CACHE_ROOT_CHANGED")
    return result
