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
from dev_storage_cache_coordination import managed_generation
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private, open_member, hash_fd, read_bounded
from dev_storage_receipts import atomic_record, reason, lock
from dev_storage_planning import now_utc

NAMESPACE = ".pocketlab-dev/tools/p4-cache-generations"
VERSION = "pocketlab-lite.p4-cache-generation/v1"
MAX_BYTES = 256 * 1024 * 1024
INTENT = "regenerate:managed-tool-cache:"


def github_payload(fd, tool, arch):
    """Exact bounded offline readback of the actual managed download."""
    spec = tool["install"]
    pattern = spec.get("asset_regex", {}).get(arch)
    if not pattern:
        raise p.PolicyError("P4_CACHE_TOOL_SCOPE_UNSUPPORTED")
    relative = "/".join((tool["id"], tool["version"], arch))
    with relative_dir(fd, relative) as parent:
        manifest = p.decode(read_bounded(parent, "verified.json", 16 * 1024, private=False))
        if not isinstance(manifest, dict) or set(manifest) != {"asset_name", "sha256", "release_tag"}:
            raise p.PolicyError("P4_CACHE_MANIFEST_CHANGED")
        name, expected = manifest["asset_name"], manifest["sha256"]
        if (not isinstance(name, str) or Path(name).name != name or name in {"", ".", "..", "verified.json"}
                or not re.fullmatch(pattern, name) or not isinstance(expected, str)
                or not re.fullmatch(r"[a-f0-9]{64}", expected) or manifest["release_tag"] != spec["tag"]):
            raise p.PolicyError("P4_CACHE_MANIFEST_CHANGED")
        with os.scandir(parent) as entries:
            names = set()
            for entry in entries:
                if entry.name not in {name, "verified.json"} or len(names) >= 2:
                    raise p.PolicyError("P4_CACHE_MEMBERSHIP_CHANGED")
                names.add(entry.name)
        if names != {name, "verified.json"}:
            raise p.PolicyError("P4_CACHE_MEMBERSHIP_CHANGED")
        with open_member(parent, name) as payload:
            size = os.fstat(payload).st_size
            if not 0 < size <= MAX_BYTES or hash_fd(payload, MAX_BYTES, seconds=120) != expected:
                raise p.PolicyError("P4_CACHE_REGENERATION_CHANGED")
        if p.decode(read_bounded(parent, "verified.json", 16 * 1024, private=False)) != manifest:
            raise p.PolicyError("P4_CACHE_MANIFEST_CHANGED")
    return name, expected, size


def regenerate(root, tool_id, *, intent, view=None):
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
    from dev_storage_admission import require_if_selected, notify_many, complete, recheck, tool_paths
    reject_tracked(root / NAMESPACE)
    from dev_storage_cache_payload import source_binding, publish
    source = source_binding(root)
    if view:
        view.event("Tool contract and source resolved", "verified")
    run = uuid.uuid4().hex
    paths = [root / NAMESPACE, *tool_paths(pip=True, temporary=True)]
    if view:
        view.event("Check producer capacity and admission")
    reservation = require_if_selected(root, "cache-generation", paths, scope=run, recovery=True)
    if view:
        view.reservation(reservation)
    recheck(root, "cache-generation", reservation, paths, scope=run)
    with absolute_dir(root) as repo, relative_dir(repo, NAMESPACE, create=True) as namespace, lock(namespace):
        require_private(namespace)
        os.mkdir(run, 0o700, dir_fd=namespace)
        os.fsync(namespace)
        generation = root / NAMESPACE / run
        with relative_dir(namespace, run, private=True) as fd, lock(fd):
            owner = {"schema_version": VERSION if method == "github-release" else VERSION.replace("/v1", "/v2"), "record_type": "owner", "producer_id": "developer-tool-cache",
                     "run_id": run, "tool_id": tool_id, "version": tool["version"], "architecture": arch,
                     "workspace": workspace_identity(root, repo), "root_identity": p.digest(identity(fd)),
                     "tool_contract_digest": p.digest(tool), "created_at": now_utc(),
                     "reference_complete": False, "execution_authorization": False}
            if method == "pypi-venv":
                owner["method"] = method
            atomic_record(fd, "owner.json", owner, schema="p4-cache-generation")
    binding = None
    if reservation.get("reservation_id"):
        from dev_storage_p5_recovery import bind_owner
        binding = bind_owner(root, reservation["reservation_id"], run, producer="cache-generation")
        recheck(root, "cache-generation", reservation, paths, scope=run)
    with absolute_dir(root) as repo, relative_dir(repo, NAMESPACE) as namespace, lock(namespace):
        with relative_dir(namespace, run, private=True) as fd, lock(fd):
            if binding is not None:
                from dev_storage_artifact_recovery import CacheOwner
                CacheOwner(root).check_locator(root, binding, fd)
            state, digest, size = "interrupted", None, None
            try:
                if view:
                    view.event("Build PyPI environment" if method == "pypi-venv" else "Fetch and verify release payload")
                with managed_generation(root, namespace, fd, run, tool, arch):
                    if method == "pypi-venv":
                        from dev_storage_pypi_generation import regenerate as regenerate_wheelhouse
                        digest, size = regenerate_wheelhouse(tool, generation, owner, arch)
                    else:
                        artifact, expected = tools.github_release(tool, generation, arch, False, managed=True)
                        observed, offline_digest = tools.github_release(tool, generation, arch, True, managed=True)
                        if artifact != observed or expected != offline_digest or not re.fullmatch(r"[a-f0-9]{64}", expected):
                            raise p.PolicyError("P4_CACHE_REGENERATION_CHANGED")
                        relative = artifact.relative_to(generation)
                        if tuple(relative.parts[:-1]) != (tool_id, tool["version"], arch):
                            raise p.PolicyError("P4_CACHE_GENERATION_SCOPE_CHANGED")
                        name, verified_digest, size = github_payload(fd, tool, arch)
                        if name != relative.name or verified_digest != expected:
                            raise p.PolicyError("P4_CACHE_REGENERATION_CHANGED")
                        digest = expected
                    # Actual reusable payload membership is published before the
                    # terminal record. Missing terminal means no eligible generation.
                    publish(root, fd, owner, tool, source, digest, size)
                    if view:
                        view.event("Payload membership published", "verified", artifact_bytes=size)
                    with relative_dir(repo, NAMESPACE) as current_namespace, relative_dir(current_namespace, run, private=True) as current:
                        if identity(current_namespace) != identity(namespace) or identity(current) != identity(fd):
                            raise p.PolicyError("P4_CACHE_ROOT_CHANGED")
            except (OSError, ValueError, RuntimeError, SystemExit, ImportError):
                state = "failed"
                raise
            else:
                # Success is not established until the managed context exits.
                state = "verified"
            finally:
                terminal = {"schema_version": owner["schema_version"], "record_type": "terminal", "producer_id": "developer-tool-cache",
                            "run_id": run, "owner_digest": p.digest(owner), "completed_at": now_utc(),
                            "outcome": state, "artifact_sha256": digest, "artifact_bytes": size,
                            "upstream_and_offline_verified": state == "verified",
                            "reference_complete": False, "execution_authorization": False}
                if method == "pypi-venv":
                    terminal["method"] = method
                if state == "verified" and binding is not None:
                    CacheOwner(root).capture_terminal(fd, binding, terminal)
                atomic_record(fd, "terminal.json", terminal, schema="p4-cache-generation")
                notify_many(root, "cache-generations")
                if view:
                    view.receipt("Cache terminal receipt recorded", state)
            # The managed-generation context has successfully exited.
            if state == "verified" and binding is not None:
                CacheOwner(root).publish_ready(fd, binding)
    if state == "verified":
        demand = recheck(root, "cache-generation", reservation, paths, scope=run,
                stage=("cache-generation:pypi-publication" if method == "pypi-venv"
                       else "cache-generation:github-publication"))
        if view:
            view.receipt("Cache publication rechecked", "verified", demand=demand)
        complete(root, "cache-generation", reservation, terminal, scope=run,
                 stage=("cache-generation:pypi-publication" if method == "pypi-venv"
                        else "cache-generation:github-publication"), paths=paths)
        if view:
            view.settled(reservation)
    return {"run_id": run, "outcome": state, "regeneration_verified_at_completion": state == "verified",
            "retirement_authorization": False, "execution_authorization": False}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tool-id")
    cli.add_argument("--intent")
    cli.add_argument("--compare-old")
    cli.add_argument("--compare-replacement")
    formats = cli.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("json", "rich", "text"))
    formats.add_argument("--json", action="store_const", dest="format", const="json")
    cli.add_argument("--interactive", action="store_true")
    import sys as _sys
    selected = list(_sys.argv[1:] if argv is None else argv)
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        selected, task = task_args(selected, selection=None)
    args = cli.parse_args(selected)
    args.storage_task = task
    view = None
    if getattr(args, "format", None) != "json" and (task or getattr(args, "format", None)
                                                    or getattr(args, "interactive", False)):
        from storage_terminal import select
        view = select(args, review=True)
    try:
        if args.compare_old or args.compare_replacement:
            if not args.compare_old or not args.compare_replacement or args.tool_id or args.intent:
                raise p.PolicyError("P4_CACHE_COMPARISON_SCOPE_REQUIRED")
            from dev_storage_cache_payload import compare_runs
            result = compare_runs(p.ROOT, args.compare_old, args.compare_replacement)
        else:
            if not args.tool_id or not args.intent:
                raise p.PolicyError("P4_EXPLICIT_CACHE_REGENERATION_REQUIRED")
            result = regenerate(p.ROOT, args.tool_id, intent=args.intent, view=view)
        if view:
            view.show("Managed cache", result)
        else:
            print(p.canonical(result).decode())
        return 0
    except (OSError, ValueError, RuntimeError, SystemExit, ImportError, KeyboardInterrupt) as exc:
        if view:
            view.show("Managed cache", {"status": "interrupted" if isinstance(exc, KeyboardInterrupt) else "blocked",
                                  "reason_codes": [reason(exc)]})
        print("P4 cache generation blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
