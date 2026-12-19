"""Independent QL-I development policy input, not a production grant.

The candidate cannot choose the policy location or install/modify its own
approval. The administrator must establish the exact policy outside the
checkout. This module performs read-only custody, source and scope checks;
it never creates accounts, changes firewall policy, or elevates privileges.
"""
from __future__ import annotations

import hashlib
import ipaddress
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
IDENTITY_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,160}$")
POLICY_OPTIONAL = {
    "policy_revision", "authority_epoch", "delegation_revision",
    "runtime_identity", "target_identity", "resource_scope",
    "trusted_key_pins", "authority", "egress", "c3", "credentials",
}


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


def _canonical_ip_values(values):
    return sorted(values, key=lambda value: (
        ipaddress.ip_address(value).version, ipaddress.ip_address(value)))


def _keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected.split()):
        fail("QLI_POLICY_FIELDS_INVALID")


def _keys_with_optional(value, required, optional=()):
    if not isinstance(value, dict):
        fail("QLI_POLICY_FIELDS_INVALID")
    required = set(required.split())
    optional = set(optional)
    if not required.issubset(value) or set(value) - required - optional:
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
    _keys_with_optional(
        value,
        "schema_version repository branch source_head source_tree executor_uid "
        "workspace contracts_digest catalog_sha256 tools_sha256 checkout evidence_root "
        "reviewer_public_key cgroup_parent cgroup_identity network_namespace "
        "anchor operations environment production_access",
        POLICY_OPTIONAL | ({"runtime"} if has_runtime else set()),
    )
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
    for key in ("policy_revision", "authority_epoch", "delegation_revision"):
        if key in value and (not isinstance(value[key], str) or not IDENTITY_RE.fullmatch(value[key])):
            fail("QLI_POLICY_AUTHORITY_REVISION_INVALID")
    for key in ("runtime_identity", "target_identity"):
        if key in value and not _hex(value[key]):
            fail("QLI_POLICY_IDENTITY_PIN_INVALID")
    if "resource_scope" in value:
        scope = value["resource_scope"]
        _keys_with_optional(scope, "github pypi anchor runtime")
        if any(not isinstance(scope[name], dict) for name in ("github", "pypi", "anchor", "runtime")):
            fail("QLI_POLICY_RESOURCE_SCOPE_INVALID")
    if "trusted_key_pins" in value:
        pins = value["trusted_key_pins"]
        if (not isinstance(pins, dict) or not pins
                or any(not isinstance(name, str) or not IDENTITY_RE.fullmatch(name)
                       or not _hex(pin) for name, pin in pins.items())):
            fail("QLI_POLICY_TRUST_PINS_INVALID")
    authority = value.get("authority")
    if authority is not None:
        legacy_keys = {"signer_socket", "signer_service_uid", "client_uid",
                       "promotion_public_key", "recovery_public_key",
                       "evidence_public_key", "policy_revision", "authority_epoch",
                       "delegation_revision", "ledger_path", "key_custody_digest",
                       "ledger_custody_digest"}
        current_keys = legacy_keys | {
            "runtime_observer_socket", "runtime_observer_service_uid",
            "runtime_observer_public_key", "runtime_observer_key_custody_digest"}
        if set(authority) not in (legacy_keys, current_keys):
            fail("QLI_POLICY_FIELDS_INVALID")
        current_authority = set(authority) == current_keys
        for key in ("signer_socket", "ledger_path") + (("runtime_observer_socket",) if current_authority else ()):
            _absolute(authority[key])
        if (type(authority["signer_service_uid"]) is not int
                or type(authority["client_uid"]) is not int
                or authority["signer_service_uid"] <= 0
                or authority["client_uid"] <= 0
                or authority["signer_service_uid"] == authority["client_uid"]
                or authority["client_uid"] != value["executor_uid"]):
            fail("QLI_POLICY_AUTHORITY_UID_INVALID")
        for key in ("promotion_public_key", "recovery_public_key", "evidence_public_key",
                    "key_custody_digest", "ledger_custody_digest") + ((
                        "runtime_observer_public_key", "runtime_observer_key_custody_digest")
                    if current_authority else ()):
            if not _hex(authority[key]):
                fail("QLI_POLICY_AUTHORITY_PIN_INVALID")
        pins = {authority["promotion_public_key"], authority["recovery_public_key"],
                authority["evidence_public_key"]}
        if current_authority:
            if (type(authority["runtime_observer_service_uid"]) is not int
                    or authority["runtime_observer_service_uid"] <= 0
                    or authority["runtime_observer_service_uid"] in {
                        authority["signer_service_uid"], authority["client_uid"]}
                    or authority["runtime_observer_public_key"] in pins):
                fail("QLI_POLICY_AUTHORITY_UID_INVALID")
            pins.add(authority["runtime_observer_public_key"])
        if len(pins) != (4 if current_authority else 3):
            fail("QLI_POLICY_AUTHORITY_KEYS_NOT_DISTINCT")
        for key in ("policy_revision", "authority_epoch", "delegation_revision"):
            if not isinstance(authority[key], str) or not IDENTITY_RE.fullmatch(authority[key]):
                fail("QLI_POLICY_AUTHORITY_REVISION_INVALID")
    egress = value.get("egress")
    if egress is not None:
        egress_keys = ("launcher launcher_sha256 policy_digest network_namespace cgroup_identity "
                       "allowed_hosts max_response_bytes max_retries total_seconds attestation_path "
                       "attestation_sha256 destination_bindings attestation_mode")
        legacy_egress_keys = set(egress_keys.split()) - {"destination_bindings"}
        extended_egress_keys = set(egress_keys.split()) - {"attestation_mode"}
        run_bound_egress_keys = set(egress_keys.split())
        if set(egress) not in (legacy_egress_keys, extended_egress_keys,
                               run_bound_egress_keys):
            fail("QLI_POLICY_FIELDS_INVALID")
        for key in ("launcher", "attestation_path"):
            _absolute(egress[key])
        for key in ("launcher_sha256", "policy_digest", "cgroup_identity", "attestation_sha256"):
            if not _hex(egress[key]):
                fail("QLI_POLICY_EGRESS_PIN_INVALID")
        if (not isinstance(egress["network_namespace"], dict)
                or set(egress["network_namespace"]) != {"device", "inode"}
                or any(type(egress["network_namespace"][key]) is not int
                       or egress["network_namespace"][key] <= 0
                       for key in ("device", "inode"))
                or not isinstance(egress["allowed_hosts"], list)
                or not egress["allowed_hosts"]
                or any(not isinstance(host, str) or not re.fullmatch(r"[a-z0-9.-]{1,253}", host)
                       for host in egress["allowed_hosts"])
                or type(egress["max_response_bytes"]) is not int
                or egress["max_response_bytes"] <= 0
                or type(egress["max_retries"]) is not int
                or not 0 <= egress["max_retries"] <= 5
                or type(egress["total_seconds"]) is not int
                or not 1 <= egress["total_seconds"] <= 3600):
            fail("QLI_POLICY_EGRESS_INVALID")
        if "destination_bindings" in egress:
            bindings = egress["destination_bindings"]
            _keys(bindings, "allowed_hosts ipv4 ipv6 dns_servers digest")
            try:
                versions_valid = (
                    all(ipaddress.ip_address(value).version == 4 for value in bindings["ipv4"])
                    and all(ipaddress.ip_address(value).version == 6 for value in bindings["ipv6"])
                    and all(isinstance(value, str) for value in bindings["dns_servers"])
                )
            except (TypeError, ValueError):
                versions_valid = False
            if (bindings["allowed_hosts"] != sorted(egress["allowed_hosts"])
                    or any(not isinstance(value, str) for key in ("ipv4", "ipv6", "dns_servers")
                           for value in bindings[key])
                    or not versions_valid
                    or any(not isinstance(value, str) for value in bindings["allowed_hosts"])
                    or not _hex(bindings["digest"])):
                fail("QLI_POLICY_EGRESS_BINDINGS_INVALID")
            expected_bindings = {
                "allowed_hosts": sorted(bindings["allowed_hosts"]),
                "ipv4": _canonical_ip_values(bindings["ipv4"]),
                "ipv6": _canonical_ip_values(bindings["ipv6"]),
                "dns_servers": _canonical_ip_values(bindings["dns_servers"]),
            }
            if bindings["digest"] != hashlib.sha256(
                    json.dumps(expected_bindings, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=True, allow_nan=False).encode()).hexdigest():
                fail("QLI_POLICY_EGRESS_BINDINGS_DIGEST_INVALID")
        if "attestation_mode" in egress and egress["attestation_mode"] != "qtc-run-bound-observer":
            fail("QLI_POLICY_EGRESS_ATTESTATION_MODE_INVALID")
    c3 = value.get("c3")
    if c3 is not None:
        _keys(c3, "socket service_uid client_uid public_key workspace ledger_path "
              "reviewer_public_key administrator_public_key key_custody_digest")
        for key in ("socket", "ledger_path"):
            _absolute(c3[key])
        if (type(c3["service_uid"]) is not int or type(c3["client_uid"]) is not int
                or c3["service_uid"] <= 0 or c3["client_uid"] <= 0
                or c3["service_uid"] == c3["client_uid"]
                or c3["client_uid"] != value["executor_uid"]):
            fail("QLI_POLICY_C3_UID_INVALID")
        for key in ("public_key", "workspace", "reviewer_public_key",
                    "administrator_public_key", "key_custody_digest"):
            if not _hex(c3[key]):
                fail("QLI_POLICY_C3_PIN_INVALID")
    credentials = value.get("credentials")
    if credentials is not None:
        _keys(credentials, "socket roles service_uid client_uid reviewer_public_key")
        _absolute(credentials["socket"])
        if (type(credentials["service_uid"]) is not int or type(credentials["client_uid"]) is not int
                or credentials["service_uid"] <= 0 or credentials["client_uid"] <= 0
                or credentials["service_uid"] == credentials["client_uid"]
                or credentials["client_uid"] != value["executor_uid"]
                or not _hex(credentials["reviewer_public_key"])
                or not isinstance(credentials["roles"], list) or not credentials["roles"]
                or any(not isinstance(role, str) or not IDENTITY_RE.fullmatch(role)
                       for role in credentials["roles"])):
            fail("QLI_POLICY_CREDENTIALS_INVALID")
    return value


def require_complete_qli_policy(policy):
    """Require the administrator-controlled additions used by the QL-I path.

    The older parser remains able to read historical read-only policy fixtures.
    This separate gate prevents those fixtures from being mistaken for the
    independently administered policy required by the unattended workflow.
    """
    required = ("runtime", "policy_revision", "authority_epoch", "delegation_revision",
                "runtime_identity", "target_identity", "resource_scope", "trusted_key_pins",
                "authority", "egress", "c3", "credentials")
    if any(key not in policy for key in required):
        fail("QLI_ADMINISTRATOR_POLICY_INCOMPLETE")
    runtime = policy["runtime"]
    if runtime.get("promotion_key_sha256") != policy["authority"]["promotion_public_key"]:
        fail("QLI_POLICY_PROMOTION_PIN_MISMATCH")
    if runtime.get("recovery_key_sha256") != policy["authority"]["recovery_public_key"]:
        fail("QLI_POLICY_RECOVERY_PIN_MISMATCH")
    if policy["authority"]["policy_revision"] != policy["policy_revision"]:
        fail("QLI_POLICY_REVISION_MISMATCH")
    if policy["authority"]["authority_epoch"] != policy["authority_epoch"]:
        fail("QLI_POLICY_AUTHORITY_EPOCH_MISMATCH")
    if policy["authority"]["delegation_revision"] != policy["delegation_revision"]:
        fail("QLI_POLICY_DELEGATION_REVISION_MISMATCH")
    if (policy["c3"]["socket"] != policy["anchor"]["socket"]
            or policy["c3"]["workspace"] != policy["anchor"]["workspace"]
            or policy["c3"]["public_key"] != policy["anchor"]["public_key"]):
        fail("QLI_POLICY_C3_ANCHOR_MISMATCH")
    if (policy["egress"]["network_namespace"] != policy["network_namespace"]
            or policy["egress"]["cgroup_identity"] != policy["cgroup_identity"]):
        fail("QLI_POLICY_EGRESS_SCOPE_MISMATCH")
    if policy["c3"]["client_uid"] != policy["executor_uid"] or policy["credentials"]["client_uid"] != policy["executor_uid"]:
        fail("QLI_POLICY_CLIENT_SCOPE_MISMATCH")
    authority = policy["authority"]
    if (authority["runtime_observer_service_uid"] in {
            authority["signer_service_uid"], authority["client_uid"], policy["executor_uid"]}
            or len({authority["promotion_public_key"], authority["recovery_public_key"],
                    authority["evidence_public_key"], authority["runtime_observer_public_key"]}) != 4):
        fail("QLI_POLICY_RUNTIME_OBSERVER_SCOPE_INVALID")
    return policy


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
