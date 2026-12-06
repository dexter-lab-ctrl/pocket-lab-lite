"""Explicit isolated qualification producer-observation lane.

No activation, archive/restore, retirement, live device, release or NAS.
The child proves publication by verifying newly generated ownership records;
a successful producer exit without its derivative is not sufficient.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

import dev_storage_policy as p
import dev_storage_profiles as profiles
from dev_storage_fs import absolute_dir, relative_dir, require_private
from dev_storage_qualification_preflight import preflight
from dev_storage_receipts import record, reason
from dev_storage_summary_authority import PRODUCERS
from dev_storage_report_authority import BASES

LANES = {
    "docs": "pocketlab-lite.docs-playwright",
    "browser": "browser-tests",
    "validation": "security-assurance",
}


def snapshot(root, base):
    with absolute_dir(root) as repo:
        try:
            with relative_dir(repo, base) as fd:
                require_private(fd)
                result = set()
                with os.scandir(fd) as entries:
                    for index, entry in enumerate(entries):
                        if index >= 512:
                            raise p.PolicyError("P4_REAL_CASE_NAMESPACE_LIMIT")
                        if not re.fullmatch(r"[a-f0-9]{32}", entry.name) or not entry.is_dir(follow_symlinks=False):
                            raise p.PolicyError("P4_REAL_CASE_NAMESPACE_UNCERTAIN")
                        result.add(entry.name)
                return result
        except FileNotFoundError:
            return set()


def observe(root, lane):
    if (lane not in LANES or root != p.ROOT or sys.platform != "linux"
            or os.environ.get("TERMUX_VERSION")
            or not root.name.startswith("pocketlab-p4-qualification-")
            or root.is_relative_to(Path("/data")) or root.is_relative_to(Path("/mnt"))
            or os.environ.get("POCKETLAB_P4_REAL_CASE") != lane):
        raise p.PolicyError("P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED")
    with absolute_dir(root) as fd:
        require_private(fd)
    preflight(root, os.environ["POCKETLAB_P4_EXPECTED_HEAD"],
              os.environ["POCKETLAB_P4_EXPECTED_BRANCH"],
              expected_tree=os.environ["POCKETLAB_P4_EXPECTED_TREE"],
              expected_workspace=os.environ["POCKETLAB_P4_EXPECTED_WORKSPACE"],
              expected_contracts=os.environ["POCKETLAB_P4_EXPECTED_CONTRACTS"])
    producer = LANES[lane]
    if lane == "validation":
        namespaces = [(profiles.COMPONENTS[producer][1], "p4-component-owner")]
        command = [sys.executable, "scripts/dev/lite/validation_evidence.py", "run",
                   "--name", "p4-qualification-" + uuid.uuid4().hex,
                   "--", sys.executable, "-c", "print('isolated P4 validation fixture')"]
    else:
        namespaces = [(PRODUCERS[producer], "p4-summary-owner"), (BASES[producer], "p4-report-owner")]
        command = [sys.executable, "scripts/dev/lite/dev_storage_browser.py" if lane == "browser"
                   else "scripts/dev/lite/run-docs-tests.py"]
    before = {base: snapshot(root, base) for base, _ in namespaces}
    # The collector supplies an allowlisted environment; do not reuse a
    # running docs server and never route mocked browser tests to a live URL.
    env = os.environ.copy()
    env.update(CI="1", POCKETLAB_DEV_TMPDIR=str(root / ".pocketlab-dev/tmp"),
               POCKETLAB_DEV_PYTHON=sys.executable)
    for key in ("POCKETLAB_SKIP_DOCS_WEB_SERVER", "LITE_DOCS_URL", "LITE_BASE_URL",
                "POCKETLAB_HARNESS_BROWSER_BRIDGE", "LITE_QUALIFICATION_BROWSER_BRIDGE"):
        env.pop(key, None)
    result = subprocess.run(command, cwd=root, env=env, check=False, timeout=1500)
    if result.returncode:
        raise p.PolicyError("P4_REAL_CASE_PRODUCER_FAILED")
    observations = []
    for base, schema in namespaces:
        after = snapshot(root, base)
        added = after - before[base]
        if len(added) != 1 or not before[base] <= after:
            raise p.PolicyError("P4_REAL_CASE_PUBLICATION_UNCERTAIN")
        run = added.pop()
        with absolute_dir(root) as repo, relative_dir(repo, base + "/" + run) as fd:
            require_private(fd)
            owner = record(fd, "owner.json", schema)
            closure = record(fd, "reference-closure.json", "p4-summary-reference-closure")
            if (owner["producer_id"] != producer or owner["run_id"] != run
                    or closure["owner_digest"] != p.digest(owner)
                    or closure["source_mutation_supported"] is not False):
                raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
            from dev_storage_authority import workspace_identity
            if owner["workspace"] != workspace_identity(root, repo):
                raise p.PolicyError("P4_REAL_CASE_WORKSPACE_CHANGED")
            observations.append({"owner_digest": p.digest(owner), "reference_digest": p.digest(closure)})
    return {"producer": producer, "observations": observations, "qualification_granted": False,
            "execution_authorization": False}


def main():
    try:
        if len(sys.argv) != 2:
            raise p.PolicyError("P4_REAL_CASE_SELECTOR_REQUIRED")
        print(p.canonical(observe(p.ROOT, sys.argv[1])).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("P4 real producer observation blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
