#!/usr/bin/env python3
"""Read-only native Linux containment enforcement readback for QTC.

The module has one bounded purpose: verify the administrator-owned nftables
table that is expected to be active inside the fixed qualification network
namespace. It never creates a namespace, changes a rule, resolves a host or
accepts a caller-selected command. A missing or semantically incomplete table
is a blocker, not an attestation of enforcement.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

import dev_storage_policy as p


NFT = Path("/usr/sbin/nft")
NSENTER = Path("/usr/bin/nsenter")
NAMESPACE_PATH = Path("/run/netns/pocketlab-qualification")
TABLE = "pocketlab_qtc"
OUTPUT_CHAIN = "qtc_output"
DNS_CHAIN = "qtc_dns"
ALLOWED_SET = "qtc_allowed_hosts"
MAX_OUTPUT = 256 * 1024
VOLATILE_KEYS = {"counter", "handle"}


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


def _namespace_identity(path: Path) -> dict:
    if path != NAMESPACE_PATH or path.is_symlink() or not path.exists():
        _fail("QTC_CONTAINMENT_NAMESPACE_PATH_INVALID")
    parent = path.parent
    if parent.is_symlink() or not parent.is_dir():
        _fail("QTC_CONTAINMENT_NAMESPACE_PATH_INVALID")
    parent_info = parent.stat()
    if parent_info.st_uid != 0 or stat.S_IMODE(parent_info.st_mode) & 0o022:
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
            _fail("QTC_CONTAINMENT_NAMESPACE_ENTRY_REQUIRES_ROOT")
        _namespace_identity(namespace_path)
        _nsenter_identity()
        command = [str(NSENTER), "--net", str(namespace_path), "--", *command]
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


def _objects(value: dict) -> tuple[dict, dict[str, dict], set[str], dict[str, set[str]]]:
    table = None
    chains: dict[str, dict] = {}
    sets: set[str] = set()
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
                    sets.add(name)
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


def readback(*, allowed_hosts: list[str], expected_digest: str | None = None,
             namespace_path: Path | None = None) -> dict:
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
    if ALLOWED_SET not in sets:
        _fail("QTC_NFTABLES_ALLOWED_SET_MISSING")
    expected_comment = "pocketlab-qtc-allowed-hosts:" + p.digest(sorted(allowed_hosts))
    if (expected_comment not in comments.get(OUTPUT_CHAIN, set())
            or "pocketlab-qtc-dns-contained" not in comments.get(DNS_CHAIN, set())):
        _fail("QTC_NFTABLES_SCOPE_BINDING_INVALID")
    digest = _digest(_stable(value))
    if expected_digest is not None and digest != expected_digest:
        _fail("QTC_NFTABLES_RULESET_CHANGED")
    return {"status": "ENFORCED", "backend": "nftables", "table": TABLE,
            "output_chain": OUTPUT_CHAIN, "dns_chain": DNS_CHAIN,
            "allowed_set": ALLOWED_SET, "ruleset_digest": digest,
            "production_access": False, "sanitized": True}
