#!/usr/bin/env python3
"""Future independent Q0/Q1 preflight; read-only, never issues qualification.

The operator supplies an independently reviewed HEAD, tree, branch, workspace
and contract fingerprint. Observations from this command are not review inputs.
No producer is run, activated, archived, restored or retired by this tool.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

from jsonschema import Draft202012Validator
import dev_storage_policy as p
import dev_storage_observation as observation
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir

ORIGINS = {"https://github.com/dexter-lab-ctrl/pocket-lab-lite",
           "git@github.com:dexter-lab-ctrl/pocket-lab-lite",
           "ssh://git@github.com/dexter-lab-ctrl/pocket-lab-lite"}
CATALOG = "p4-qualification-scenarios.json"
# Keep the bounded P4 contract-scope fence above the current 139-schema
# inventory without turning it into an open-ended discovery budget.  The
# retained-incomplete contracts add five schemas to the previously qualified
# 136-schema ceiling, so the same three-schema review margin is preserved.
MAX_CONTRACT_SCHEMAS = 142


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
    try:
        result = subprocess.run(["git", "-c", "safe.directory=" + str(root),
                                 "-C", str(root), *args], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=observation.remaining(10), check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise p.PolicyError("P4_PREFLIGHT_GIT_UNAVAILABLE") from exc
    if result.returncode or len(result.stdout) > 4096:
        raise p.PolicyError("P4_PREFLIGHT_GIT_UNAVAILABLE")
    return result.stdout.decode().strip()


def contracts():
    catalog = p.load_json(p.CONTRACT / CATALOG)
    p.validate_schema("p4-qualification-catalog", catalog)
    if [row["id"] for row in catalog["scenarios"]] != ["Q" + str(i) for i in range(13)]:
        raise p.PolicyError("P4_QUALIFICATION_CATALOG_IDENTITY_INVALID")
    import dev_storage_case_evidence as case_evidence
    case_catalog = case_evidence.load_catalog()
    from dev_storage_profiles import PROFILES, binding
    from dev_storage_summary_authority import _integration_digest
    profile_bindings = [binding(profile) for profile in sorted(PROFILES)]
    files = sorted(p.CONTRACT.glob("*.schema.json"))
    if not files or len(files) > MAX_CONTRACT_SCHEMAS:
        raise p.PolicyError("P4_CONTRACT_SCOPE_INVALID")
    schemas = {}
    for path in files:
        value = p.load_json(path)
        Draft202012Validator.check_schema(value)
        schemas[path.name] = p.digest(value)
    registry = p.load_json(p.CONTRACT / "producer-registry.json")
    policy = p.load_json(p.CONTRACT / "policy.json")
    p.validate_registry(registry)
    p.validate_policy(policy, registry)
    return {"schema_digests": schemas, "registry_digest": p.digest(registry),
            "policy_digest": p.digest(policy), "catalog_digest": p.digest(catalog), "case_catalog_digest": p.digest(case_catalog),
            "integration_digest": _integration_digest(), "profile_bindings": profile_bindings}


def preflight(root, expected_head, expected_branch, *, expected_tree,
              expected_workspace, expected_contracts):
    root = Path(root)
    def matches(value, pattern):
        return isinstance(value, str) and re.fullmatch(pattern, value) is not None
    if (root != p.ROOT or not matches(expected_head, r"[a-f0-9]{40}|[a-f0-9]{64}")
            or not matches(expected_tree, r"[a-f0-9]{40}|[a-f0-9]{64}")
            or len(expected_tree) != len(expected_head)
            or not matches(expected_branch, r"[A-Za-z0-9_./-]{1,160}")
            or not matches(expected_workspace, r"[a-f0-9]{64}")
            or not matches(expected_contracts, r"[a-f0-9]{64}")):
        raise p.PolicyError("P4_PREFLIGHT_EXACT_IDENTITY_REQUIRED")

    def check_git():
        if (Path(git(root, "rev-parse", "--show-toplevel")) != root
                or git(root, "rev-parse", "HEAD") != expected_head
                or git(root, "rev-parse", "HEAD^{tree}") != expected_tree
                or git(root, "symbolic-ref", "--short", "HEAD") != expected_branch
                or git(root, "remote", "get-url", "origin").removesuffix(".git") not in ORIGINS
                or git(root, "status", "--porcelain", "--untracked-files=normal")):
            raise p.PolicyError("P4_PREFLIGHT_IDENTITY_OR_CLEANLINESS_MISMATCH")

    with absolute_dir(root) as fd:
        workspace = workspace_identity(root, fd)
        if workspace != expected_workspace:
            raise p.PolicyError("P4_PREFLIGHT_WORKSPACE_MISMATCH")
        check_git()
        observed = contracts()
        fingerprint = p.digest(observed)
        if fingerprint != expected_contracts:
            raise p.PolicyError("P4_PREFLIGHT_CONTRACT_FINGERPRINT_MISMATCH")
        check_git()
        with absolute_dir(root) as current:
            if workspace_identity(root, current) != workspace:
                raise p.PolicyError("P4_PREFLIGHT_WORKSPACE_MISMATCH")
    return {"schema_version": "pocketlab-lite.p4-qualification-preflight/v2",
            "source_head": expected_head, "branch": expected_branch,
            "source_tree": expected_tree, "workspace": workspace,
            "reviewed_contracts_digest": fingerprint,
            **observed, "scope": "Q0-Q1-preflight-only",
            "qualification_granted": False, "execution_authorization": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--expected-branch", required=True)
    parser.add_argument("--expected-tree", required=True)
    parser.add_argument("--expected-workspace", required=True)
    parser.add_argument("--expected-contracts", required=True)
    args = parser.parse_args()
    try:
        print(p.canonical(preflight(p.ROOT, args.expected_head, args.expected_branch,
            expected_tree=args.expected_tree, expected_workspace=args.expected_workspace,
            expected_contracts=args.expected_contracts)).decode())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        # Do not print absolute paths, raw Git output or schema payloads.
        print("P4 preflight blocked:", type(exc).__name__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
