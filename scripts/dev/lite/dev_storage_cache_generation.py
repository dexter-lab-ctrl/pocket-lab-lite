#!/usr/bin/env python3
"""Explicit fresh developer cache regeneration evidence, not retirement authority.

One reviewed GitHub-release or PyPI tool, one architecture and a fresh private namespace.
The real installer verifies upstream SHA-256, then reads the new cache offline.
No prior installation receipt is promoted to regeneration proof; PyPI dependency
resolution has a separate wheel-only lane; external readers remain protected.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys
import uuid

import documentation_security_tools as tools
import dev_storage_policy as p
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_cache_coordination import cache_scope
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private, open_member, hash_fd
from dev_storage_receipts import atomic_record, reason
from dev_storage_planning import now_utc

NAMESPACE = ".pocketlab-dev/tools/p4-cache-generations"
VERSION = "pocketlab-lite.p4-cache-generation/v1"
MAX_BYTES = 256 * 1024 * 1024
INTENT = "regenerate:managed-tool-cache:"


def regenerate(root, tool_id, *, intent):
    root = Path(root)
    if root != p.ROOT or tools.is_termux() or intent != INTENT + tool_id:
        raise p.PolicyError("P4_EXPLICIT_CACHE_REGENERATION_REQUIRED")
    selected = [row for row in tools.load_meta()["tools"] if row.get("id") == tool_id]
    if len(selected) != 1 or selected[0]["install"]["method"] not in {"github-release", "pypi-venv"}:
        raise p.PolicyError("P4_CACHE_TOOL_SCOPE_UNSUPPORTED")
    tool = selected[0]
    arch = tools.arch_id()
    method = tool["install"]["method"]
    if method == "pypi-venv" and tool["version"] != tool["install"]["version"]:
        raise p.PolicyError("P4_CACHE_TOOL_IDENTITY_INVALID")
    if not all(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", value)
               and value not in {".", ".."} for value in (tool_id, tool["version"], arch)):
        raise p.PolicyError("P4_CACHE_TOOL_IDENTITY_INVALID")
    reject_tracked(root / NAMESPACE)
    run = uuid.uuid4().hex
    with absolute_dir(root) as repo, relative_dir(repo, NAMESPACE, create=True) as namespace:
        require_private(namespace)
        with cache_scope(root / NAMESPACE):
            os.mkdir(run, 0o700, dir_fd=namespace)
            os.fsync(namespace)
        generation = root / NAMESPACE / run
        with relative_dir(namespace, run, private=True) as fd, cache_scope(generation):
            owner = {"schema_version": VERSION if method == "github-release" else VERSION.replace("/v1", "/v2"), "record_type": "owner", "producer_id": "developer-tool-cache",
                     "run_id": run, "tool_id": tool_id, "version": tool["version"], "architecture": arch,
                     "workspace": workspace_identity(root, repo), "root_identity": p.digest(identity(fd)),
                     "tool_contract_digest": p.digest(tool), "created_at": now_utc(),
                     "reference_complete": False, "execution_authorization": False}
            if method == "pypi-venv":
                owner["method"] = method
            atomic_record(fd, "owner.json", owner, schema="p4-cache-generation")
            state, digest, size = "interrupted", None, None
            try:
                if method == "pypi-venv":
                    from dev_storage_pypi_generation import regenerate as regenerate_wheelhouse
                    digest, size = regenerate_wheelhouse(tool, generation, owner, arch)
                    state = "verified"
                else:
                    artifact, expected = tools.github_release(tool, generation, arch, False, managed=True)
                    observed, offline_digest = tools.github_release(tool, generation, arch, True, managed=True)
                    if artifact != observed or expected != offline_digest or not re.fullmatch(r"[a-f0-9]{64}", expected):
                        raise p.PolicyError("P4_CACHE_REGENERATION_CHANGED")
                    relative = artifact.relative_to(generation)
                    if tuple(relative.parts[:-1]) != (tool_id, tool["version"], arch):
                        raise p.PolicyError("P4_CACHE_GENERATION_SCOPE_CHANGED")
                    with relative_dir(fd, "/".join(relative.parts[:-1])) as parent, open_member(parent, relative.name) as payload:
                        size = os.fstat(payload).st_size
                        if not 0 < size <= MAX_BYTES or hash_fd(payload, MAX_BYTES, seconds=120) != expected:
                            raise p.PolicyError("P4_CACHE_REGENERATION_CHANGED")
                    digest, state = expected, "verified"
            except (OSError, ValueError, RuntimeError, SystemExit, ImportError):
                state = "failed"
                raise
            finally:
                terminal = {"schema_version": owner["schema_version"], "record_type": "terminal", "producer_id": "developer-tool-cache",
                            "run_id": run, "owner_digest": p.digest(owner), "completed_at": now_utc(),
                            "outcome": state, "artifact_sha256": digest, "artifact_bytes": size,
                            "upstream_and_offline_verified": state == "verified",
                            "reference_complete": False, "execution_authorization": False}
                if method == "pypi-venv":
                    terminal["method"] = method
                atomic_record(fd, "terminal.json", terminal, schema="p4-cache-generation")
    return {"run_id": run, "outcome": state, "regeneration_verified_at_completion": state == "verified",
            "retirement_authorization": False, "execution_authorization": False}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tool-id", required=True)
    cli.add_argument("--intent", required=True)
    args = cli.parse_args()
    try:
        print(p.canonical(regenerate(p.ROOT, args.tool_id, intent=args.intent)).decode())
        return 0
    except (OSError, ValueError, RuntimeError, SystemExit, ImportError, KeyboardInterrupt) as exc:
        print("P4 cache generation blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
