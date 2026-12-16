"""Read independently installed QL-I runtime scope; never install or sign it."""
from __future__ import annotations

import hashlib
import json
import os
import platform
from pathlib import Path
import re
import stat

from . import qualification_context as q

POLICY = Path("/etc/pocketlab-lite/r01-live-qualification.json")
PROFILE = "runtime-qualifier"
PURPOSE = "lifecycle.release.prepare.qualification"
ACTION = "lifecycle.release.prepare"
OPS = ["Q4-005", "Q4-006", "anchor-current-read", "runtime-release-preparation"]
RUNTIME_FIELDS = {"root_parent", "baseline_sha", "policy_revision", "metadata_sha256", "source_sha256",
                  "frontend_sha256", "root_sha256", "attestation_root_sha256",
                  "promotion_key_sha256", "recovery_key_sha256"}


def _deny():
    raise PermissionError("qualification_machine_policy_unproved")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _deny()
        result[key] = value
    return result


def _protected_read():
    """Every ancestor is root-owned and non-writable; no environment override."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open("/", flags)
    try:
        for part in ("", *POLICY.parts[1:-1]):
            if part:
                new = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = new
            info = os.fstat(fd)
            if info.st_uid != 0 or info.st_mode & 0o022 or not stat.S_ISDIR(info.st_mode):
                _deny()
        leaf = os.open(POLICY.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK |
                       os.O_CLOEXEC, dir_fd=fd)
        try:
            before = os.fstat(leaf)
            if (before.st_uid != 0 or before.st_mode & 0o022 or before.st_nlink != 1
                    or not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= 32768):
                _deny()
            with os.fdopen(os.dup(leaf), "rb") as stream:
                raw = stream.read(32769)
            def stamp(info):
                return (info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode,
                        info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            if (len(raw) != before.st_size or stamp(before) != stamp(os.fstat(leaf))
                    or stamp(before) != stamp(os.stat(POLICY.name, dir_fd=fd, follow_symlinks=False))):
                _deny()
            return raw
        finally:
            os.close(leaf)
    finally:
        os.close(fd)


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{%d}" % length, value) is not None


def approved():
    """Exact candidate, protected policy, native nonprivileged live qualification."""
    try:
        q.assert_safe()
        if (os.environ.get("POCKETLAB_COORDINATED_LIVE_QUALIFICATION") != "1"
                or os.environ.get("POCKETLAB_RELEASE_COORDINATED_EXECUTION") != "1"
                or os.environ.get("POCKETLAB_TEST_AUTH_BYPASS") == "1"
                or os.environ.get("POCKETLAB_QUALIFICATION_OWNER") == "1"
                or os.environ.get("POCKETLAB_HARNESS_DESTRUCTIVE") == "1"
                or os.geteuid() == 0 or os.getuid() != os.geteuid()
                or platform.system() != "Linux" or "microsoft" not in platform.release().lower()
                or os.environ.get("TERMUX_VERSION")):
            _deny()
        raw = _protected_read()
        policy = json.loads(raw, object_pairs_hook=_unique)
        scope = policy["runtime"]
        if (policy["schema_version"] != "pocketlab-lite.r01-live-policy/v1"
                or policy["repository"] != "dexter-lab-ctrl/pocket-lab-lite"
                or policy["branch"] != "feat/dev-storage-p5-automated-maintenance"
                or policy["operations"] != OPS or policy["environment"] != "qualification"
                or policy["production_access"] is not False or type(policy["executor_uid"]) is not int
                or policy["executor_uid"] != os.geteuid()
                or not _hex(policy["source_head"], 40) or not _hex(policy["source_tree"], 40)
                or policy["source_head"] != q.public_summary()["candidate_sha"]
                or not isinstance(scope, dict) or set(scope) != RUNTIME_FIELDS
                or not _hex(scope["baseline_sha"], 40) or scope["baseline_sha"] == policy["source_head"]
                or any(not _hex(scope[k], 64) for k in RUNTIME_FIELDS - {"root_parent", "baseline_sha", "policy_revision"})
                or not isinstance(scope["policy_revision"], str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]{1,160}", scope["policy_revision"])
                or scope["promotion_key_sha256"] == scope["recovery_key_sha256"]):
            _deny()
        required_qli = {"policy_revision", "authority_epoch", "delegation_revision",
                        "runtime_identity", "target_identity", "resource_scope",
                        "trusted_key_pins", "authority", "egress", "c3", "credentials"}
        if not required_qli.issubset(policy):
            _deny()
        authority = policy["authority"]
        egress = policy["egress"]
        c3 = policy["c3"]
        credentials = policy["credentials"]
        if (not _hex(policy["runtime_identity"], 64)
                or not _hex(policy["target_identity"], 64)
                or any(not isinstance(policy[key], str)
                       or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", policy[key])
                       for key in ("policy_revision", "authority_epoch", "delegation_revision"))
                or not isinstance(policy["resource_scope"], dict)
                or set(policy["resource_scope"]) != {"github", "pypi", "anchor", "runtime"}
                or not isinstance(policy["trusted_key_pins"], dict)
                or not policy["trusted_key_pins"]
                or any(not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", str(key))
                       or not _hex(value, 64) for key, value in policy["trusted_key_pins"].items())
                or not isinstance(authority, dict)
                or not isinstance(egress, dict)
                or not isinstance(c3, dict)
                or not isinstance(credentials, dict)):
            _deny()
        if (not _hex(authority.get("promotion_public_key"), 64)
                or not _hex(authority.get("recovery_public_key"), 64)
                or not _hex(authority.get("evidence_public_key"), 64)
                or not _hex(authority.get("runtime_observer_public_key"), 64)
                or not _hex(authority.get("runtime_observer_key_custody_digest"), 64)
                or len({authority.get("promotion_public_key"), authority.get("recovery_public_key"),
                        authority.get("evidence_public_key"), authority.get("runtime_observer_public_key")}) != 4
                or not _hex(egress.get("launcher_sha256"), 64)
                or not _hex(egress.get("policy_digest"), 64)
                or not _hex(egress.get("attestation_sha256"), 64)
                or not isinstance(egress.get("allowed_hosts"), list)
                or not egress["allowed_hosts"]
                or any(not isinstance(hostname, str) or not re.fullmatch(r"[a-z0-9.-]{1,253}", hostname)
                       for hostname in egress["allowed_hosts"])
                or egress.get("network_namespace") != policy.get("network_namespace")
                or egress.get("cgroup_identity") != policy.get("cgroup_identity")
                or not _hex(c3.get("public_key"), 64)
                or not _hex(c3.get("reviewer_public_key"), 64)
                or not _hex(c3.get("administrator_public_key"), 64)
                or not _hex(c3.get("key_custody_digest"), 64)
                or not _hex(credentials.get("reviewer_public_key"), 64)):
            _deny()
        if (type(authority.get("signer_service_uid")) is not int
                or type(authority.get("client_uid")) is not int
                or type(authority.get("runtime_observer_service_uid")) is not int
                or type(c3.get("service_uid")) is not int
                or type(c3.get("client_uid")) is not int
                or type(credentials.get("service_uid")) is not int
                or type(credentials.get("client_uid")) is not int
                or authority.get("client_uid") != os.geteuid()
                or authority.get("signer_service_uid") in {None, os.geteuid()}
                or authority.get("signer_service_uid") <= 0
                or authority.get("runtime_observer_service_uid") in {
                    None, os.geteuid(), authority.get("signer_service_uid"),
                    authority.get("client_uid")}
                or authority.get("runtime_observer_service_uid") <= 0
                or authority.get("policy_revision") != policy["policy_revision"]
                or authority.get("authority_epoch") != policy["authority_epoch"]
                or authority.get("delegation_revision") != policy["delegation_revision"]
                or c3.get("socket") != policy["anchor"].get("socket")
                or c3.get("public_key") != policy["anchor"].get("public_key")
                or c3.get("client_uid") != os.geteuid()
                or c3.get("service_uid") == os.geteuid()
                or credentials.get("client_uid") != os.geteuid()
                or credentials.get("service_uid") == os.geteuid()
                or egress.get("network_namespace") != policy.get("network_namespace")
                or egress.get("cgroup_identity") != policy.get("cgroup_identity")):
            _deny()
        parent = Path(scope["root_parent"])
        root = q.root()
        if (not parent.is_absolute() or parent.resolve(strict=True) != parent
                or parent.is_relative_to("/mnt") or parent.is_relative_to("/data")
                or parent.is_relative_to("/sdcard")
                or root.parent != parent or not root.name.startswith("pocketlab-coordinated-runtime-")
                or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077
                or parent.stat().st_uid != os.geteuid() or parent.stat().st_mode & 0o077):
            _deny()
        net, init = os.stat("/proc/self/ns/net"), os.stat("/proc/1/ns/net")
        if ((net.st_dev, net.st_ino) == (init.st_dev, init.st_ino)
                or policy["network_namespace"] != {"device": net.st_dev, "inode": net.st_ino}):
            _deny()
        with open("/proc/self/status", "r", encoding="ascii") as stream:
            fields = dict(line.rstrip("\n").split(":\t", 1) for line in stream if ":\t" in line)
        if fields.get("NoNewPrivs") != "1" or any(
                not re.fullmatch(r"0+", fields.get(name, "")) for name in
                ("CapEff", "CapPrm", "CapInh", "CapAmb")):
            _deny()
        return policy, hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        raise PermissionError("qualification_machine_policy_unproved") from exc


def match_scope(policy, scope, trust):
    expected = policy["runtime"]
    if (scope["source_commit"] != policy["source_head"]
            or scope["baseline_commit"] != expected["baseline_sha"]
            or scope["policy_baseline"] != expected["policy_revision"]
            or any(scope[k] != expected[k] for k in ("metadata_sha256", "source_sha256", "frontend_sha256"))
            or not trust or trust["root_sha256"] != expected["root_sha256"]
            or trust["attestation_root_sha256"] != expected["attestation_root_sha256"]):
        _deny()


def promotion_pins(binding, promotion_sha256, recovery_sha256):
    if binding.get("authority_type") != "qualification_machine":
        return
    policy, fingerprint = approved()
    if (binding["machine"]["policy_digest"] != fingerprint
            or policy["runtime"]["promotion_key_sha256"] != promotion_sha256
            or policy["runtime"]["recovery_key_sha256"] != recovery_sha256):
        _deny()


def recovery_pin(binding, recovery_sha256):
    """A separately authorized recovery retains the independent key boundary."""
    if binding.get("authority_type") != "qualification_machine":
        return
    policy, fingerprint = approved()
    if (binding["machine"]["policy_digest"] != fingerprint
            or policy["runtime"]["recovery_key_sha256"] != recovery_sha256):
        _deny()
