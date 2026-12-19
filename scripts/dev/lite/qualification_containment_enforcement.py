#!/usr/bin/env python3
"""Fixed native Linux containment establishment and readback for QTC.

The module owns only the qualification-specific native boundary.  The
administrator transaction may establish the fixed namespace, delegated cgroup
and fail-closed nftables table; every later observer performs semantic
readback.  No caller-selected command, namespace, firewall table or
destination is accepted.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
from pathlib import Path
import socket
import stat
import subprocess

import dev_storage_policy as p


NFT = Path("/usr/sbin/nft")
NSENTER = Path("/usr/bin/nsenter")
IP = Path("/usr/sbin/ip")
NAMESPACE_PATH = Path("/run/netns/pocketlab-qualification")
CGROUP_ROOT = Path("/sys/fs/cgroup")
CGROUP_PARENT = CGROUP_ROOT / "pocketlab-qualification"
TABLE = "pocketlab_qtc"
OUTPUT_CHAIN = "qtc_output"
DNS_CHAIN = "qtc_dns"
ALLOWED_SET = "qtc_allowed_hosts"
ALLOWED_IPV4_SET = "qtc_allowed_ipv4"
ALLOWED_IPV6_SET = "qtc_allowed_ipv6"
DNS_SET = "qtc_dns_servers"
DNS_IPV6_SET = "qtc_dns_servers_v6"
MAX_OUTPUT = 256 * 1024
VOLATILE_KEYS = {"counter", "handle"}
HOST_RE = __import__("re").compile(r"^[a-z0-9.-]{1,253}$")
FIXED_NATIVE_DESTINATION = ("198.51.100.1", 443)
FIXED_NATIVE_DNS = ("192.0.2.53", 53)
FIXED_NATIVE_PRODUCTION_ROUTE = ("203.0.113.1", 443)


class EnforcementError(ValueError):
    pass


def _fail(code: str) -> None:
    raise EnforcementError(code)


def _digest(value: object) -> str:
    return hashlib.sha256(p.canonical(value)).hexdigest()


def _stable(value: object) -> object:
    if isinstance(value, dict):
        return {key: _stable(item) for key, item in value.items()
                if key not in VOLATILE_KEYS}
    if isinstance(value, list):
        return [_stable(item) for item in value]
    return value


def _nft_identity() -> None:
    if NFT.is_symlink() or not NFT.is_file():
        _fail("QTC_NFTABLES_UNAVAILABLE")
    info = NFT.stat()
    if (info.st_uid != 0 or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) & 0o022):
        _fail("QTC_NFTABLES_CUSTODY_INVALID")


def _root_binary(path: Path, code: str) -> None:
    current = path
    seen: set[Path] = set()
    for _ in range(8):
        if (current in seen or not current.is_absolute()
                or not current.is_relative_to(Path("/usr"))):
            _fail(code)
        seen.add(current)
        try:
            info = current.lstat()
        except OSError:
            _fail(code)
        if stat.S_ISLNK(info.st_mode):
            if info.st_uid != 0 or info.st_nlink != 1:
                _fail(code)
            current = (current.parent / os.readlink(current)).resolve(strict=False)
            continue
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
            _fail(code)
        return
    _fail(code)


def _ensure_namespace_parent() -> Path:
    """Establish and verify the fixed runtime directory for one netns."""
    parent = NAMESPACE_PATH.parent
    root = parent.parent
    if root.is_symlink() or not root.is_dir():
        _fail("QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID")
    root_info = root.lstat()
    if (not stat.S_ISDIR(root_info.st_mode) or root_info.st_nlink < 2
            or root_info.st_uid != 0 or stat.S_IMODE(root_info.st_mode) & 0o022):
        _fail("QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID")
    if not parent.exists() and not parent.is_symlink():
        try:
            parent.mkdir(mode=0o755)
            os.chmod(parent, 0o755)
        except OSError as exc:
            raise EnforcementError("QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID") from exc
    if parent.is_symlink() or not parent.is_dir():
        _fail("QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID")
    parent_info = parent.lstat()
    if (not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
            or parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022):
        _fail("QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID")
    return parent


def _validate_hosts(hosts: list[str], code: str = "QTC_NFTABLES_SCOPE_INVALID") -> list[str]:
    if (not isinstance(hosts, list) or not hosts
            or any(not isinstance(host, str) or not HOST_RE.fullmatch(host)
                   for host in hosts)):
        _fail(code)
    result = sorted(set(hosts))
    if len(result) != len(hosts):
        _fail(code)
    return result


def _validate_ips(values: list[str], code: str) -> list[str]:
    if not isinstance(values, list):
        _fail(code)
    result = []
    for value in values:
        try:
            parsed = ipaddress.ip_address(value)
        except ValueError:
            _fail(code)
        canonical = str(parsed)
        if canonical in result:
            _fail(code)
        result.append(canonical)
    return sorted(result, key=lambda item: (ipaddress.ip_address(item).version, ipaddress.ip_address(item)))


def destination_bindings(allowed_hosts: list[str], dns_servers: list[str]) -> dict:
    """Resolve only the administrator-approved names into a pinned binding.

    This function is called only from the protected enrollment transaction or
    a fixed administrator reconciliation operation.  It is never a candidate
    input path and never follows redirects or downloads content.
    """
    hosts = _validate_hosts(allowed_hosts)
    dns = _validate_ips(dns_servers, "QTC_NFTABLES_DNS_SCOPE_INVALID")
    addresses: set[str] = set()
    for host in hosts:
        try:
            records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise EnforcementError("QTC_NFTABLES_DESTINATION_RESOLUTION_FAILED") from exc
        for record in records:
            address = record[4][0]
            try:
                addresses.add(str(ipaddress.ip_address(address)))
            except ValueError as exc:
                raise EnforcementError("QTC_NFTABLES_DESTINATION_RESOLUTION_INVALID") from exc
    if not addresses:
        _fail("QTC_NFTABLES_DESTINATION_BINDINGS_EMPTY")
    bindings = {
        "allowed_hosts": hosts,
        "ipv4": _validate_ips(
            [address for address in addresses if ":" not in address],
            "QTC_NFTABLES_BINDINGS_INVALID"),
        "ipv6": _validate_ips(
            [address for address in addresses if ":" in address],
            "QTC_NFTABLES_BINDINGS_INVALID"),
        "dns_servers": dns,
    }
    bindings["digest"] = _digest(bindings)
    return bindings


def _bindings_from_policy(value: dict) -> dict:
    if not isinstance(value, dict) or set(value) != {"allowed_hosts", "ipv4", "ipv6", "dns_servers", "digest"}:
        _fail("QTC_NFTABLES_BINDINGS_INVALID")
    hosts = _validate_hosts(value["allowed_hosts"])
    ipv4 = _validate_ips(value["ipv4"], "QTC_NFTABLES_BINDINGS_INVALID")
    ipv6 = _validate_ips(value["ipv6"], "QTC_NFTABLES_BINDINGS_INVALID")
    dns = _validate_ips(value["dns_servers"], "QTC_NFTABLES_DNS_SCOPE_INVALID")
    if not ipv4 and not ipv6:
        _fail("QTC_NFTABLES_DESTINATION_BINDINGS_EMPTY")
    expected = {"allowed_hosts": hosts, "ipv4": ipv4, "ipv6": ipv6, "dns_servers": dns}
    if value["digest"] != _digest(expected):
        _fail("QTC_NFTABLES_BINDINGS_DIGEST_INVALID")
    return {**expected, "digest": value["digest"]}


def _namespace_identity(path: Path) -> dict:
    if path != NAMESPACE_PATH or path.is_symlink() or not path.exists():
        _fail("QTC_CONTAINMENT_NAMESPACE_PATH_INVALID")
    parent = path.parent
    if parent.is_symlink() or not parent.is_dir():
        _fail("QTC_CONTAINMENT_NAMESPACE_PATH_INVALID")
    parent_info = parent.stat()
    if (not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
            or parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022):
        _fail("QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID")
    try:
        info = path.stat()
    except OSError as exc:
        raise EnforcementError("QTC_CONTAINMENT_NAMESPACE_UNAVAILABLE") from exc
    if info.st_uid != 0 or stat.S_IMODE(info.st_mode) & 0o022:
        _fail("QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID")
    return {"device": info.st_dev, "inode": info.st_ino}


def namespace_identity(path: Path = NAMESPACE_PATH) -> dict:
    """Read the administrator-owned namespace bind identity without mutation."""
    return _namespace_identity(path)


def _nsenter_identity() -> None:
    if NSENTER.is_symlink() or not NSENTER.is_file():
        _fail("QTC_NSENTER_UNAVAILABLE")
    info = NSENTER.stat()
    if (info.st_uid != 0 or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) & 0o022):
        _fail("QTC_NSENTER_CUSTODY_INVALID")


def _ruleset(namespace_path: Path | None = None) -> dict:
    _nft_identity()
    command = [str(NFT), "-j", "list", "table", "inet", TABLE]
    if namespace_path is not None:
        if os.geteuid() != 0:
            expected = _namespace_identity(namespace_path)
            try:
                current = os.stat("/proc/self/ns/net")
            except OSError as exc:
                raise EnforcementError("QTC_CONTAINMENT_NAMESPACE_ENTRY_UNAVAILABLE") from exc
            if {"device": current.st_dev, "inode": current.st_ino} != expected:
                _fail("QTC_CONTAINMENT_NAMESPACE_ENTRY_REQUIRES_ROOT")
            # A service already launched with NetworkNamespacePath is in the
            # fixed namespace and must not need CAP_SYS_ADMIN merely to read
            # its own nftables table.
        else:
            _namespace_identity(namespace_path)
            _nsenter_identity()
            command = [str(NSENTER), "--net=" + str(namespace_path), "--", *command]
    try:
        result = subprocess.run(
            command,
            check=True, timeout=5, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnforcementError("QTC_NFTABLES_READBACK_FAILED") from exc
    if not result.stdout or len(result.stdout) > MAX_OUTPUT:
        _fail("QTC_NFTABLES_READBACK_LIMIT")
    try:
        value = json.loads(result.stdout)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise EnforcementError("QTC_NFTABLES_READBACK_INVALID") from exc
    if not isinstance(value, dict) or not isinstance(value.get("nftables"), list):
        _fail("QTC_NFTABLES_READBACK_INVALID")
    return value


def _objects(value: dict) -> tuple[dict, dict[str, dict], dict[str, dict], dict[str, set[str]]]:
    table = None
    chains: dict[str, dict] = {}
    sets: dict[str, dict] = {}
    comments: dict[str, set[str]] = {}
    for item in value["nftables"]:
        if not isinstance(item, dict):
            _fail("QTC_NFTABLES_READBACK_INVALID")
        if isinstance(item.get("table"), dict):
            candidate = item["table"]
            if candidate.get("family") == "inet" and candidate.get("name") == TABLE:
                table = candidate
        if isinstance(item.get("chain"), dict):
            chain = item["chain"]
            if chain.get("family") == "inet" and chain.get("table") == TABLE:
                name = chain.get("name")
                if not isinstance(name, str):
                    _fail("QTC_NFTABLES_READBACK_INVALID")
                chains[name] = chain
        if isinstance(item.get("set"), dict):
            item_set = item["set"]
            if item_set.get("family") == "inet" and item_set.get("table") == TABLE:
                name = item_set.get("name")
                if isinstance(name, str):
                    sets[name] = item_set
        if isinstance(item.get("rule"), dict):
            rule = item["rule"]
            chain_name = rule.get("chain")
            comment = rule.get("comment")
            if (rule.get("family") == "inet" and rule.get("table") == TABLE
                    and isinstance(chain_name, str) and isinstance(comment, str)):
                comments.setdefault(chain_name, set()).add(comment)
    if table is None:
        _fail("QTC_NFTABLES_TABLE_MISSING")
    return table, chains, sets, comments


def _set_values(value: dict) -> list[str]:
    raw = value.get("elem", value.get("elements", []))
    if not isinstance(raw, list):
        _fail("QTC_NFTABLES_READBACK_INVALID")
    result = []
    for item in raw:
        candidate = item.get("val") if isinstance(item, dict) else item
        if isinstance(candidate, dict):
            candidate = candidate.get("prefix", {}).get("addr")
        if not isinstance(candidate, str):
            _fail("QTC_NFTABLES_READBACK_INVALID")
        result.append(candidate)
    return sorted(set(result))


def _semantic_bindings(sets: dict[str, dict], bindings: dict) -> dict:
    ipv4 = _validate_ips(
        _set_values(sets.get(ALLOWED_IPV4_SET, {})),
        "QTC_NFTABLES_BINDINGS_INVALID")
    ipv6 = _validate_ips(
        _set_values(sets.get(ALLOWED_IPV6_SET, {})),
        "QTC_NFTABLES_BINDINGS_INVALID")
    dns_servers = _validate_ips(
        _set_values(sets.get(DNS_SET, {}))
        + _set_values(sets.get(DNS_IPV6_SET, {})),
        "QTC_NFTABLES_DNS_SCOPE_INVALID")
    actual = {
        "allowed_hosts": bindings["allowed_hosts"],
        "ipv4": ipv4,
        "ipv6": ipv6,
        "dns_servers": dns_servers,
    }
    if (actual["ipv4"] != bindings["ipv4"]
            or actual["ipv6"] != bindings["ipv6"]
            or actual["dns_servers"] != bindings["dns_servers"]):
        _fail("QTC_NFTABLES_DESTINATION_BINDINGS_CHANGED")
    actual["digest"] = _digest(actual)
    if actual["digest"] != bindings["digest"]:
        _fail("QTC_NFTABLES_BINDINGS_DIGEST_INVALID")
    return actual


def _optional_ruleset(namespace_path: Path) -> dict | None:
    """Return the fixed table when present, without treating absence as drift."""
    try:
        return _ruleset(namespace_path)
    except EnforcementError as exc:
        if str(exc) == "QTC_NFTABLES_READBACK_FAILED":
            return None
        raise


def readback(*, allowed_hosts: list[str], expected_digest: str | None = None,
             namespace_path: Path | None = None, expected_bindings: dict | None = None) -> dict:
    """Verify one fixed, administrator-owned nftables containment shape."""
    if (not isinstance(allowed_hosts, list) or not allowed_hosts
            or any(not isinstance(host, str) for host in allowed_hosts)):
        _fail("QTC_NFTABLES_SCOPE_INVALID")
    value = _ruleset(namespace_path)
    table, chains, sets, comments = _objects(value)
    output = chains.get(OUTPUT_CHAIN)
    dns = chains.get(DNS_CHAIN)
    if (not isinstance(output, dict) or output.get("hook") != "output"
            or output.get("policy") != "drop"):
        _fail("QTC_NFTABLES_OUTPUT_FAIL_CLOSED")
    if (not isinstance(dns, dict) or dns.get("hook") != "output"
            or dns.get("policy") != "drop"):
        _fail("QTC_NFTABLES_DNS_FAIL_CLOSED")
    if (ALLOWED_SET not in sets or ALLOWED_IPV4_SET not in sets
            or ALLOWED_IPV6_SET not in sets or DNS_SET not in sets
            or DNS_IPV6_SET not in sets):
        _fail("QTC_NFTABLES_ALLOWED_SET_MISSING")
    expected_comment = "pocketlab-qtc-allowed-hosts:" + p.digest(sorted(allowed_hosts))
    destination_comment = "pocketlab-qtc-destination-bindings:"
    if (expected_comment not in comments.get(OUTPUT_CHAIN, set())
            or destination_comment + p.digest(sorted(allowed_hosts)) not in comments.get(OUTPUT_CHAIN, set())
            or "pocketlab-qtc-dns-contained" not in comments.get(DNS_CHAIN, set())):
        _fail("QTC_NFTABLES_SCOPE_BINDING_INVALID")
    bindings = _bindings_from_policy(expected_bindings) if expected_bindings is not None else None
    observed_bindings = _semantic_bindings(sets, bindings) if bindings is not None else None
    digest = _digest(_stable(value))
    if expected_digest is not None and digest != expected_digest:
        _fail("QTC_NFTABLES_RULESET_CHANGED")
    return {"status": "ENFORCED", "backend": "nftables", "table": TABLE,
            "output_chain": OUTPUT_CHAIN, "dns_chain": DNS_CHAIN,
            "allowed_set": ALLOWED_SET, "ruleset_digest": digest,
            "destination_bindings": observed_bindings,
            "production_access": False, "sanitized": True}


def _tcp_denied(target: tuple[str, int]) -> bool:
    """Return true only when the fixed reserved target cannot be reached."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(1.0)
        try:
            connection.connect(target)
        except (OSError, socket.timeout):
            return True
        return False


def _dns_denied() -> bool:
    """Probe one reserved DNS address without using a caller-selected name."""
    query = bytes.fromhex(
        "123401000001000000000000"
        "08706f636b65746c616207696e76616c69640000010001")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as connection:
        connection.settimeout(1.0)
        try:
            connection.connect(FIXED_NATIVE_DNS)
            connection.send(query)
            return not bool(connection.recv(512))
        except (OSError, socket.timeout):
            return True


def observe_effective_denials(*, allowed_hosts: list[str], expected_bindings: dict,
                              expected_digest: str | None = None) -> dict:
    """Read back native policy and run only the fixed reserved denial probes.

    The reserved TEST-NET addresses are harmless development-only targets.  No
    caller-controlled address, hostname, URL or command reaches this function.
    The caller must still combine this result with the independent observer's
    identity, run and freshness checks before admitting qualification.
    """
    readback(allowed_hosts=allowed_hosts, expected_digest=expected_digest,
             namespace_path=None, expected_bindings=expected_bindings)
    destination_denied = _tcp_denied(FIXED_NATIVE_DESTINATION)
    dns_denied = _dns_denied()
    production_denied = _tcp_denied(FIXED_NATIVE_PRODUCTION_ROUTE)
    observed = destination_denied and dns_denied and production_denied
    return {
        "status": "observed" if observed else "not_observed",
        "reason": "fixed-reserved-native-denials-observed" if observed
        else "fixed-reserved-native-denial-incomplete",
        "destination_denial_observed": destination_denied,
        "dns_denial_observed": dns_denied,
        "production_route_denial_observed": production_denied,
    }


def _cgroup_text(path: Path, name: str) -> str:
    target = path / name
    if target.is_symlink() or not target.is_file():
        _fail("QTC_CGROUP_CONTROL_UNAVAILABLE")
    try:
        return target.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError) as exc:
        raise EnforcementError("QTC_CGROUP_CONTROL_UNAVAILABLE") from exc


def _cgroup_write(path: Path, name: str, value: str) -> None:
    target = path / name
    if target.is_symlink() or not target.is_file():
        _fail("QTC_CGROUP_CONTROL_UNAVAILABLE")
    try:
        fd = os.open(target, os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, "w", encoding="ascii", closefd=True) as stream:
            stream.write(value + "\n")
            stream.flush()
    except OSError as exc:
        raise EnforcementError("QTC_CGROUP_DELEGATION_FAILED") from exc


def establish_cgroup(*, executor_uid: int, resource_scope: dict) -> dict:
    """Create or verify the one fixed delegated cgroup boundary."""
    if os.geteuid() != 0:
        _fail("QTC_CGROUP_ESTABLISHMENT_REQUIRES_ROOT")
    if type(executor_uid) is not int or executor_uid <= 0:
        _fail("QTC_CGROUP_EXECUTOR_INVALID")
    _directory = CGROUP_ROOT
    if _directory.is_symlink() or not _directory.is_dir() or not (_directory / "cgroup.controllers").is_file():
        _fail("QTC_CGROUP_V2_REQUIRED")
    parent = CGROUP_PARENT
    if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
        _fail("QTC_CGROUP_CUSTODY_INVALID")
    if not parent.exists():
        try:
            parent.mkdir(mode=0o750)
        except OSError as exc:
            raise EnforcementError("QTC_CGROUP_ESTABLISHMENT_FAILED") from exc
    else:
        info = parent.stat()
        if (info.st_uid not in {0, executor_uid} or info.st_nlink < 2
                or not stat.S_ISDIR(info.st_mode)
                or stat.S_IMODE(info.st_mode) & 0o022):
            _fail("QTC_CGROUP_CUSTODY_INVALID")
    controllers = set(_cgroup_text(CGROUP_ROOT, "cgroup.controllers").split())
    required = {"cpu", "memory", "pids"}
    if not required.issubset(controllers):
        _fail("QTC_CGROUP_CONTROLLERS_UNAVAILABLE")
    enabled = set(_cgroup_text(CGROUP_ROOT, "cgroup.subtree_control").replace("+", "").split())
    missing = sorted(required - enabled)
    if missing:
        _cgroup_write(CGROUP_ROOT, "cgroup.subtree_control", " ".join("+" + item for item in missing))
    limits = {
        "memory.max": int(resource_scope.get("memory_bytes", 1024 * 1024 * 1024)),
        "memory.swap.max": 0,
        "pids.max": int(resource_scope.get("processes", 128)),
        "cpu.max": str(resource_scope.get("cpu_max", "90000 100000")),
    }
    populated = _cgroup_text(parent, "cgroup.events")
    if "populated 1" in populated.splitlines():
        current_limits = {name: _cgroup_text(parent, name) for name in limits}
        if any(current_limits[name] != str(value) for name, value in limits.items()):
            _fail("QTC_CGROUP_ACTIVE_TRANSACTION")
        if parent.stat().st_uid != executor_uid:
            _fail("QTC_CGROUP_CUSTODY_INVALID")
        info = parent.stat()
        return {"path": str(parent), "device": info.st_dev, "inode": info.st_ino,
                "identity": p.digest({"device": info.st_dev, "inode": info.st_ino,
                                       "mode": stat.S_IMODE(info.st_mode), "path": str(parent)}),
                "resource_scope_digest": p.digest(resource_scope),
                "populated": True}
    for name, value in limits.items():
        desired = str(value)
        current = _cgroup_text(parent, name)
        if current != desired:
            _cgroup_write(parent, name, desired)
    try:
        os.chown(parent, executor_uid, -1)
        os.chmod(parent, 0o750)
    except OSError as exc:
        raise EnforcementError("QTC_CGROUP_DELEGATION_FAILED") from exc
    info = parent.stat()
    return {"path": str(parent), "device": info.st_dev, "inode": info.st_ino,
            "identity": p.digest({"device": info.st_dev, "inode": info.st_ino,
                                   "mode": stat.S_IMODE(info.st_mode), "path": str(parent)}),
            "resource_scope_digest": p.digest(resource_scope), "populated": False}


def establish(*, allowed_hosts: list[str], dns_servers: list[str], executor_uid: int,
              resource_scope: dict, expected_bindings: dict | None = None) -> dict:
    """Establish the fixed namespace, cgroup and nftables boundary.

    This is reachable only from the protected Owner enrollment/reconciliation
    path.  The developer CLI never calls it and no arbitrary netlink or nft
    input crosses that boundary.
    """
    if os.geteuid() != 0:
        _fail("QTC_CONTAINMENT_ESTABLISHMENT_REQUIRES_ROOT")
    _root_binary(IP, "QTC_IP_UNAVAILABLE")
    _root_binary(NFT, "QTC_NFTABLES_UNAVAILABLE")
    _root_binary(NSENTER, "QTC_NSENTER_UNAVAILABLE")
    bindings = _bindings_from_policy(expected_bindings) if expected_bindings is not None else destination_bindings(allowed_hosts, dns_servers)
    if (sorted(allowed_hosts) != bindings["allowed_hosts"]
            or sorted(dns_servers) != bindings["dns_servers"]):
        _fail("QTC_CONTAINMENT_SCOPE_BINDING_INVALID")
    _ensure_namespace_parent()
    if not NAMESPACE_PATH.exists():
        try:
            subprocess.run([str(IP), "netns", "add", NAMESPACE_PATH.name], check=True,
                           timeout=20, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                           env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
        except (OSError, subprocess.SubprocessError) as exc:
            raise EnforcementError("QTC_CONTAINMENT_NAMESPACE_ESTABLISHMENT_FAILED") from exc
    namespace = _namespace_identity(NAMESPACE_PATH)
    cgroup = establish_cgroup(executor_uid=executor_uid, resource_scope=resource_scope)
    def values(items: list[str]) -> str:
        return ", ".join(items) if items else ""
    def set_definition(name: str, address_type: str, items: list[str]) -> str:
        elements = f" elements = {{ {values(items)} }}" if items else ""
        return f"  set {name} {{ type {address_type}; flags interval;{elements} }}"
    dns_ipv4 = [item for item in bindings["dns_servers"] if ":" not in item]
    dns_ipv6 = [item for item in bindings["dns_servers"] if ":" in item]
    existing = _optional_ruleset(NAMESPACE_PATH)
    if existing is not None:
        # An existing table is either the exact approved boundary or an
        # administrator-visible drift.  Never flush an unknown table: doing so
        # could destroy unrelated host policy during a retry.
        observed = readback(allowed_hosts=sorted(bindings["allowed_hosts"]),
                            namespace_path=NAMESPACE_PATH,
                            expected_bindings=bindings)
        return {"namespace": namespace, "cgroup": cgroup, "bindings": bindings,
                "ruleset_digest": observed["ruleset_digest"], "status": "ENFORCED",
                "production_access": False, "sanitized": True}
    script = f'''table inet {TABLE} {{
{set_definition(ALLOWED_SET, "ipv4_addr", bindings["ipv4"])}
{set_definition(ALLOWED_IPV4_SET, "ipv4_addr", bindings["ipv4"])}
{set_definition(ALLOWED_IPV6_SET, "ipv6_addr", bindings["ipv6"])}
{set_definition(DNS_SET, "ipv4_addr", dns_ipv4)}
{set_definition(DNS_IPV6_SET, "ipv6_addr", dns_ipv6)}
  chain {OUTPUT_CHAIN} {{
    type filter hook output priority 0; policy drop;
    oifname "lo" accept comment "pocketlab-qtc-loopback"
    ct state established,related accept comment "pocketlab-qtc-established"
    ip daddr @{ALLOWED_IPV4_SET} tcp dport 443 accept comment "pocketlab-qtc-allowed-hosts:{p.digest(sorted(allowed_hosts))}"
    ip6 daddr @{ALLOWED_IPV6_SET} tcp dport 443 accept comment "pocketlab-qtc-destination-bindings:{p.digest(sorted(allowed_hosts))}"
  }}
  chain {DNS_CHAIN} {{
    type filter hook output priority -10; policy drop;
    oifname "lo" accept comment "pocketlab-qtc-loopback"
    ct state established,related accept comment "pocketlab-qtc-established"
    ip daddr @{ALLOWED_IPV4_SET} tcp dport 443 accept comment "pocketlab-qtc-allowed-hosts:{p.digest(sorted(allowed_hosts))}"
    ip6 daddr @{ALLOWED_IPV6_SET} tcp dport 443 accept comment "pocketlab-qtc-destination-bindings:{p.digest(sorted(allowed_hosts))}"
    ip daddr @{DNS_SET} udp dport 53 accept comment "pocketlab-qtc-dns-contained"
    ip daddr @{DNS_SET} tcp dport 53 accept comment "pocketlab-qtc-dns-contained"
    ip6 daddr @{DNS_IPV6_SET} udp dport 53 accept comment "pocketlab-qtc-dns-contained"
    ip6 daddr @{DNS_IPV6_SET} tcp dport 53 accept comment "pocketlab-qtc-dns-contained"
  }}
}}'''.encode("utf-8")
    command = [str(NSENTER), "--net=" + str(NAMESPACE_PATH), "--", str(NFT), "-f", "-"]
    try:
        subprocess.run(command, input=script, check=True, timeout=20,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError) as exc:
        raise EnforcementError("QTC_NFTABLES_ESTABLISHMENT_FAILED") from exc
    observed = readback(allowed_hosts=sorted(allowed_hosts), namespace_path=NAMESPACE_PATH,
                        expected_bindings=bindings)
    return {"namespace": namespace, "cgroup": cgroup, "bindings": bindings,
            "ruleset_digest": observed["ruleset_digest"], "status": "ENFORCED",
            "production_access": False, "sanitized": True}
