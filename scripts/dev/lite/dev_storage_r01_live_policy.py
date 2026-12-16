"""Independent QL-I development policy input, not a production grant.

The candidate cannot choose the policy location or install/modify its own
approval. The administrator must establish the exact policy outside the
checkout. This module performs read-only custody, source and scope checks;
it never creates accounts, changes firewall policy, or elevates privileges.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat

from dev_storage_fs import absolute_dir, identity, require_private, parent_dir, read_bounded
from dev_storage_case_resources import parent_binding
from dev_storage_r01_live_scope import resolve_live_scope
from dev_storage_r01_live_status import git, oid

POLICY_PATH = Path("/etc/pocketlab-lite/r01-live-qualification.json")
VERSION = "pocketlab-lite.r01-live-policy/v1"
BRANCH = "feat/dev-storage-p5-automated-maintenance"
REPOSITORY = "dexter-lab-ctrl/pocket-lab-lite"
MAX_POLICY = 32 * 1024
CATALOG = "contracts/dev-storage/p4-qualification-cases.json"
TOOLS = "contracts/metadata/documentation-security-tools.json"
OPS = ("Q4-005", "Q4-006", "anchor-current-read")
HEX64 = re.compile(r"^[a-f0-9]{64}$")


class PolicyError(ValueError):
    pass


def fail(code):
    raise PolicyError(code)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("QLI_POLICY_DUPLICATE_KEY")
        result[key] = value
    return result


def _hex(value):
    return isinstance(value, str) and HEX64.fullmatch(value) is not None


def _keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected.split()):
        fail("QLI_POLICY_FIELDS_INVALID")


def _absolute(value):
    if not isinstance(value, str) or not value or len(value) > 512:
        fail("QLI_POLICY_PATH_INVALID")
    path = Path(value)
    if (not path.is_absolute() or path == Path("/") or ".." in path.parts
            or str(path) != value or path.is_relative_to("/mnt")
            or path.is_relative_to("/data") or path.is_relative_to("/sdcard")):
        fail("QLI_POLICY_PATH_INVALID")
    return path


def _private_path(value):
    path = _absolute(value)
    with absolute_dir(path) as fd:
        require_private(fd)
    return path


def _root_owned(info, *, regular=False):
    if (info.st_uid != 0 or info.st_mode & 0o022
            or (regular and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))
            or (not regular and not stat.S_ISDIR(info.st_mode))):
        fail("QLI_POLICY_CUSTODY_INVALID")


def _protected_bytes(path):
    """Walk the complete root-owned path without symlinks or writable parents."""
    path = _absolute(str(path))
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open("/", flags)
    try:
        _root_owned(os.fstat(fd))
        for part in path.parts[1:-1]:
            new = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = new
            _root_owned(os.fstat(fd))
        leaf = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK |
                       os.O_CLOEXEC, dir_fd=fd)
        try:
            before = os.fstat(leaf)
            _root_owned(before, regular=True)
            if not 0 < before.st_size <= MAX_POLICY:
                fail("QLI_POLICY_SIZE_INVALID")
            with os.fdopen(os.dup(leaf), "rb") as stream:
                raw = stream.read(MAX_POLICY + 1)
            after = os.fstat(leaf)
            named = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            def stamp(info):
                return (info.st_dev, info.st_ino, info.st_mode, info.st_uid,
                        info.st_gid, info.st_nlink, info.st_size, info.st_mtime_ns,
                        info.st_ctime_ns)
            if (len(raw) != before.st_size or stamp(before) != stamp(after)
                    or stamp(after) != stamp(named)):
                fail("QLI_POLICY_CHANGED")
            return raw
        finally:
            os.close(leaf)
    finally:
        os.close(fd)


def parse(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_POLICY:
        fail("QLI_POLICY_SIZE_INVALID")
    try:
        value = json.loads(raw, object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise PolicyError("QLI_POLICY_INVALID") from exc
    has_runtime = isinstance(value, dict) and "runtime" in value
    _keys(value, "schema_version repository branch source_head source_tree executor_uid "
                 "workspace contracts_digest catalog_sha256 tools_sha256 checkout evidence_root "
                 "reviewer_public_key cgroup_parent cgroup_identity network_namespace "
                 "anchor operations environment production_access" + (" runtime" if has_runtime else ""))
    if has_runtime:
        runtime = value["runtime"]
        _keys(runtime, "root_parent baseline_sha policy_revision metadata_sha256 source_sha256 frontend_sha256 "
                       "root_sha256 attestation_root_sha256 promotion_key_sha256 recovery_key_sha256")
        _absolute(runtime["root_parent"])
        oid(runtime["baseline_sha"])
        if (runtime["baseline_sha"] == value["source_head"]
                or not isinstance(runtime["policy_revision"], str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]{1,160}", runtime["policy_revision"])
                or any(not _hex(runtime[k]) for k in runtime if k not in ("root_parent", "baseline_sha", "policy_revision"))
                or runtime["promotion_key_sha256"] == runtime["recovery_key_sha256"]):
            fail("QLI_POLICY_RUNTIME_SCOPE_INVALID")
    if (value["schema_version"] != VERSION or value["repository"] != REPOSITORY
            or value["branch"] != BRANCH or value["environment"] != "qualification"
            or value["production_access"] is not False
            or type(value["executor_uid"]) is not int or value["executor_uid"] <= 0
            or value["operations"] != list(OPS) + (["runtime-release-preparation"] if has_runtime else [])):
        fail("QLI_POLICY_SCOPE_INVALID")
    oid(value["source_head"])
    oid(value["source_tree"])
    for key in ("workspace", "contracts_digest", "catalog_sha256", "tools_sha256",
                "reviewer_public_key", "cgroup_identity"):
        if not _hex(value[key]):
            fail("QLI_POLICY_PIN_INVALID")
    for key in ("checkout", "evidence_root", "cgroup_parent"):
        _absolute(value[key])
    if not Path(value["cgroup_parent"]).is_relative_to("/sys/fs/cgroup") or value["cgroup_parent"] == "/sys/fs/cgroup":
        fail("QLI_POLICY_CGROUP_INVALID")
    network = value["network_namespace"]
    _keys(network, "device inode")
    if any(type(network[k]) is not int or network[k] <= 0 for k in network):
        fail("QLI_POLICY_NETWORK_NAMESPACE_INVALID")
    anchor = value["anchor"]
    _keys(anchor, "socket service_uid public_key workspace checkpoint_digest sequence")
    _absolute(anchor["socket"])
    if (type(anchor["service_uid"]) is not int or anchor["service_uid"] <= 0
            or anchor["service_uid"] == value["executor_uid"]
            or type(anchor["sequence"]) is not int or anchor["sequence"] <= 0
            or any(not _hex(anchor[k]) for k in ("public_key", "workspace", "checkpoint_digest"))):
        fail("QLI_POLICY_ANCHOR_INVALID")
    return value


def load():
    try:
        raw = _protected_bytes(POLICY_PATH)
    except FileNotFoundError:
        fail("QLI_ADMINISTRATOR_POLICY_REQUIRED")
    except OSError as exc:
        raise PolicyError("QLI_POLICY_CUSTODY_UNAVAILABLE") from exc
    return parse(raw), hashlib.sha256(raw).hexdigest()


def _native_mount(fd):
    mount = identity(fd)["mount"]
    # Bound proc input; no filesystem traversal or mount side effects.
    with open("/proc/self/mountinfo", "rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        fail("QLI_MOUNT_OBSERVATION_LIMIT")
    matches = []
    for line in raw.decode("utf-8").splitlines():
        prefix, sep, suffix = line.partition(" - ")
        if sep and prefix.split()[0] == str(mount):
            matches.append(suffix.split()[0])
    if matches != ["ext4"]:
        fail("QLI_NATIVE_EXT4_REQUIRED")


def _source_file(root, relative):
    # Read exact committed bytes rather than trusting a mutable file.
    size = int(git(root, "cat-file", "-s", "HEAD:" + relative))
    if not 0 < size <= 1024 * 1024:
        fail("QLI_CONTRACT_SIZE_INVALID")
    # git helper is deliberately output bounded to 256 KiB; these reviewed
    # contracts must fit. Preserve raw working-tree bytes for SHA-256 and
    # compare their Git object identity to HEAD without running filters.
    with absolute_dir(root) as fd:
        with parent_dir(fd, relative) as (parent, name):
            raw = read_bounded(parent, name, size, private=False)
    if len(raw) != size:
        fail("QLI_CONTRACT_CHANGED")
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    result = subprocess.run(["git", "-C", str(root), "hash-object", "--stdin", "--no-filters"],
                            input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            env=env, timeout=10, check=True)
    if result.stdout.decode().strip() != git(root, "rev-parse", "HEAD:" + relative):
        fail("QLI_CONTRACT_CHANGED")
    return raw


def assert_source(root, policy):
    if (git(root, "rev-parse", "--show-toplevel") != str(root)
            or git(root, "rev-parse", "HEAD") != policy["source_head"]
            or git(root, "rev-parse", "HEAD^{tree}") != policy["source_tree"]
            or git(root, "symbolic-ref", "--short", "HEAD") != BRANCH
            or git(root, "status", "--porcelain", "--untracked-files=normal")):
        fail("QLI_EXACT_CLEAN_SOURCE_REQUIRED")


def readiness(root, policy):
    """Validate actual native prerequisite observations, not workload success."""
    if (os.getuid() == 0 or os.getuid() != os.geteuid()
            or os.geteuid() != policy["executor_uid"]
            or platform.system() != "Linux" or "microsoft" not in platform.release().lower()
            or os.environ.get("TERMUX_VERSION")):
        fail("QLI_NATIVE_WSL_EXECUTOR_REQUIRED")
    root = Path(root)
    assert_source(root, policy)
    checkout = _private_path(policy["checkout"])
    evidence = _private_path(policy["evidence_root"])
    if (not checkout.name.startswith("pocketlab-p4-qualification-")
            or not (checkout / ".git").is_dir() or (checkout / ".git").is_symlink()
            or checkout == root or checkout.is_relative_to(root) or root.is_relative_to(checkout)
            or evidence.is_relative_to(checkout) or checkout.is_relative_to(evidence)
            or evidence.is_relative_to(root) or root.is_relative_to(evidence)):
        fail("QLI_ISOLATED_WORKSPACE_REQUIRED")
    with absolute_dir(checkout) as fd, absolute_dir(evidence) as evidence_fd:
        from dev_storage_authority import workspace_identity
        _native_mount(fd)
        _native_mount(evidence_fd)
        if workspace_identity(checkout, fd) != policy["workspace"]:
            fail("QLI_WORKSPACE_PIN_CHANGED")
        for handle in (fd, evidence_fd):
            capacity = os.fstatvfs(handle)
            if (capacity.f_bavail * capacity.f_frsize < 2 * 1024**3
                    or capacity.f_favail < 4096):
                fail("QLI_CAPACITY_UNAVAILABLE")
    assert_source(checkout, policy)
    if git(checkout, "rev-parse", "--git-common-dir") != ".git":
        fail("QLI_ISOLATED_WORKSPACE_REQUIRED")
    cgroup = Path(policy["cgroup_parent"])
    with absolute_dir(cgroup) as fd:
        if parent_binding(cgroup, fd) != policy["cgroup_identity"]:
            fail("QLI_CGROUP_PIN_CHANGED")
    # The executor and subprocesses must not gain privileges or administer
    # the independently configured network namespace.
    with open("/proc/self/status", "r", encoding="ascii") as stream:
        proc = dict(line.rstrip("\n").split(":\t", 1) for line in stream if ":\t" in line)
    if (proc.get("NoNewPrivs") != "1" or any(
            not re.fullmatch(r"0+", proc.get(name, "")) for name in
            ("CapEff", "CapPrm", "CapInh", "CapAmb"))):
        fail("QLI_UNPRIVILEGED_NAMESPACE_REQUIRED")
    net = os.stat("/proc/self/ns/net")
    init = os.stat("/proc/1/ns/net")
    if ((net.st_dev, net.st_ino) == (init.st_dev, init.st_ino)
            or {"device": net.st_dev, "inode": net.st_ino} != policy["network_namespace"]):
        fail("QLI_INDEPENDENT_NETWORK_NAMESPACE_REQUIRED")
    machine = platform.machine().lower()
    arch = {"x86_64": "amd64", "aarch64": "arm64", "amd64": "amd64", "arm64": "arm64"}.get(machine)
    catalog, tools = _source_file(checkout, CATALOG), _source_file(checkout, TOOLS)
    scopes = {case: resolve_live_scope(case, arch, catalog_bytes=catalog, tools_bytes=tools,
                trusted_catalog_sha256=policy["catalog_sha256"],
                trusted_tools_sha256=policy["tools_sha256"]) for case in OPS[:2]}
    return scopes
