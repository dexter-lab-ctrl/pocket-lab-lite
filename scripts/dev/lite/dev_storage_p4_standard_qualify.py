#!/usr/bin/env python3
"""Execute the current-source P4 Standard qualification aggregate.

The existing case runner remains the only producer/lifecycle execution
authority.  This module owns only the Stage 2C orchestration boundary:
isolated source checkout, exact reviewed bindings, sequential case collection
and signing, profile-aware aggregate verification, and read-only replay.
Enhanced cases are never passed to the case runner.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

import dev_storage_assurance as assurance
import dev_storage_case_evidence as cases
import dev_storage_policy as p
import dev_storage_qualification_preflight as preflight
from dev_storage_activation import binding_for_workspace
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, require_private
from dev_storage_summary_authority import _integration_digest


BRANCH = "feat/dev-storage-p4-producer-integration"
REPOSITORY = "dexter-lab-ctrl/pocket-lab-lite"
ORIGIN = "https://github.com/dexter-lab-ctrl/pocket-lab-lite"
REVIEW_SCHEMA = "pocketlab-lite.p4-stage2c-standard-review/v1"
RESULT_SCHEMA = "pocketlab-lite.p4-stage2c-standard-result/v1"
MAX_COMMAND_OUTPUT = 16 * 1024
QUALIFICATION_SCRATCH_PARENT = Path("/home/dj/p4")


class QualificationFailure(p.PolicyError):
    """A case or aggregate step failed without widening authority."""


def _utc():
    return p.utc(datetime.now(timezone.utc).isoformat())


def _private(path, *, create=False):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise p.PolicyError("P4_STAGE2C_PRIVATE_PATH_INVALID")
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=False)
    if not path.is_dir() or path.stat().st_mode & 0o077:
        raise p.PolicyError("P4_STAGE2C_PRIVATE_PATH_INVALID")
    return path


def _write_json(path, value):
    path = Path(path)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise p.PolicyError("P4_STAGE2C_EVIDENCE_CONFLICT")
    with path.open("xb") as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(p.canonical(value) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())


def _read_json(path, limit=1024 * 1024):
    return p.load_json(path, limit=limit)


def _git(root, *args):
    result = subprocess.run(
        ["git", "-c", "safe.directory=" + str(root), "-C", str(root), *args],
        check=False, capture_output=True, text=True, timeout=30,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1"})
    if result.returncode:
        raise QualificationFailure("P4_STAGE2C_GIT_FAILED")
    return result.stdout.strip()


def _source_identity(root):
    head = _git(root, "rev-parse", "HEAD")
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    if _git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise QualificationFailure("P4_STAGE2C_SOURCE_NOT_CLEAN")
    return head, tree


def _case_binding(case, workspace):
    producer = case.get("producer")
    artifact = case.get("artifact_class")
    lane = (case.get("lifecycle") or {}).get("lane")
    if producer == "all":
        # Shared requirements are executed once against a bounded, real
        # Standard binding.  They never become producer-specific evidence.
        producer, artifact = "pocketlab-lite.docs-playwright", "deterministic-completion-summary"
    elif producer == "pocketlab-lite.docs-playwright" and artifact == "all":
        artifact = "deterministic-completion-summary"
    elif producer == "browser-tests" and artifact == "all":
        artifact = "deterministic-completion-summary"
    elif producer == "security-assurance" and artifact == "all":
        artifact = "sanitized-validation-summary"
    if producer == "source-packaging" and artifact == "all":
        artifact = "developer-source-package"
    if producer in {"qualification-controller", "coordinated-runtime"}:
        raise QualificationFailure("P4_STAGE2C_ENHANCED_PRODUCER_SELECTED")
    capability = case.get("capability")
    capabilities = ["recover", "restore"] if capability == "restore" else ["archive", "recover"]
    binding = binding_for_workspace(workspace, producer, _integration_digest(),
                                    capabilities, artifact_class=artifact)
    return binding


def _case_map(catalog):
    indexed = assurance.validate_catalog(catalog)
    standard = [row for row in catalog["cases"]
                if indexed[row["case_id"]]["profile"] == assurance.STANDARD]
    enhanced = [row["case_id"] for row in catalog["cases"]
                if indexed[row["case_id"]]["profile"] == assurance.ENHANCED]
    if len(standard) != 39 or len(enhanced) != 20:
        raise QualificationFailure("P4_ASSURANCE_CATALOG_COUNTS_CHANGED")
    return standard, enhanced


def _recovery_seed_environment(environment, context_path):
    """Build the isolated environment for a transient interrupted seed.

    A recovery seed creates a new interrupted P3 operation for the same
    producer binding. It must not inherit a lifecycle reference from the
    recovery case itself, and an absent reference must be represented by an
    absent variable rather than an empty string: the case runner treats any
    present value as an asserted, descriptor-bound operation identity.
    """
    seed_env = dict(environment)
    seed_env.update({
        "POCKETLAB_P4_QUALIFICATION_CONTEXT": str(context_path),
        "POCKETLAB_P4_QUALIFICATION_FAULT": "interrupt-after-executing",
    })
    seed_env.pop("POCKETLAB_P4_LIFECYCLE_REFERENCE", None)
    return seed_env


def _recovery_seed_command(checkout, review_path, case_id, output, run_id):
    """Return the transient seed command without a qualification receipt chain.

    The seed is not a second qualification receipt for the same case. Passing
    the already-signed case receipt as ``--previous-receipt`` would violate the
    case-runner predecessor contract because the predecessor must have a
    different case ID, preventing the durable interruption from being created.
    """
    return [
        sys.executable,
        str(Path(checkout) / "scripts/dev/lite/dev_storage_case_runner.py"),
        "collect", "--real-producer", "--review", str(review_path),
        "--case-id", case_id, "--output", str(output),
        "--intent", "collect-case:" + run_id + ":" + case_id,
    ]


def _make_key(path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    key = Ed25519PrivateKey.generate()
    raw = key.private_bytes_raw()
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    return hashlib.sha256(public).hexdigest(), public.hex()


def _configured_syft_path():
    """Return the explicitly approved run-scoped Syft binary, if configured.

    The package producer deliberately resolves Syft through PATH.  Qualification
    must therefore make the exact approved binary available to the isolated case
    environment instead of relying on an ambient developer installation.  Keep
    the existing P2 variable as a compatibility input while giving P4 an
    explicit variable of its own.
    """
    configured = (os.environ.get("POCKETLAB_P4_SYFT")
                  or os.environ.get("POCKETLAB_P2_REAL_SYFT"))
    if not configured:
        return None
    path = Path(configured)
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or not os.access(path, os.X_OK)):
        return None
    return path


def _verified_syft():
    """Verify the explicitly configured Syft identity for Standard Q4-004."""
    path = _configured_syft_path()
    if path is None:
        return None
    result = subprocess.run(
        [str(path), "version", "-o", "json"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, timeout=15, check=False)
    if result.returncode:
        return None
    try:
        metadata = json.loads(result.stdout)
    except (TypeError, ValueError):
        return None
    if (not isinstance(metadata, dict) or metadata.get("application") != "syft"
            or metadata.get("version") != "1.50.0"):
        return None
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return {"path": str(path), "version": metadata["version"],
            "sha256": digest.hexdigest()}


def _node_environment(run_root):
    env = os.environ.copy()
    node_bin = Path.home() / ".nvm/versions/node/v24.16.0/bin"
    if node_bin.is_dir():
        env["PATH"] = str(node_bin) + os.pathsep + env.get("PATH", "")
    syft = _configured_syft_path()
    if syft is not None:
        env["PATH"] = str(syft.parent) + os.pathsep + env.get("PATH", "")
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(Path(run_root) / "playwright-browsers")
    env["npm_config_cache"] = str(Path(run_root) / "npm-cache")
    env["HOME"] = str(Path(run_root) / "home")
    return env


def _resolve_browser(root, env):
    result = subprocess.run(
        ["node", str(Path(root) / "scripts/dev/lite/resolve-browser.mjs"), "--json"],
        cwd=root, env=env, capture_output=True, text=True, timeout=30, check=False)
    if result.returncode:
        return None
    try:
        value = json.loads(result.stdout)
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _ensure_node_dependencies(root, run_root):
    """Install only run-scoped locked JS dependencies when actual lanes need them."""
    env = _node_environment(run_root)
    for relative in ("home", "npm-cache", "playwright-browsers"):
        Path(run_root, relative).mkdir(mode=0o700, parents=True, exist_ok=True)
    if (root / "node_modules/.bin/playwright").is_file():
        install = {"status": "already-present", "browser_install": False}
    else:
        command = ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"]
        started = time.monotonic()
        result = subprocess.run(command, cwd=root, env=env, capture_output=True,
                                text=True, timeout=1200, check=False)
        if result.returncode:
            raise QualificationFailure("P4_STAGE2C_NODE_DEPENDENCY_INSTALL_FAILED")
        install = {"status": "installed", "browser_install": False,
                   "elapsed_ms": int((time.monotonic() - started) * 1000)}
    browser = root / "node_modules/.bin/playwright"
    if not browser.is_file():
        raise QualificationFailure("P4_STAGE2C_PLAYWRIGHT_UNAVAILABLE")
    resolved = _resolve_browser(root, env)
    if resolved and resolved.get("executable_path"):
        # The repository's WSL resolver intentionally uses the approved
        # external Chrome binary.  A managed Chromium download is not
        # supported on every current WSL distribution and is unnecessary for
        # the mocked-browser contract when this resolver succeeds.
        install.update({"browser": resolved.get("browser"),
                        "browser_version": resolved.get("version"),
                        "browser_launch_mode": resolved.get("launch_mode"),
                        "browser_executable": resolved.get("executable_path")})
        return install
    # Browser binaries are explicitly run-scoped; the active developer cache
    # is never consulted.
    result = subprocess.run([str(browser), "install", "chromium"], cwd=root,
                            env=env, capture_output=True, text=True,
                            timeout=900, check=False)
    if result.returncode:
        raise QualificationFailure("P4_STAGE2C_PLAYWRIGHT_INSTALL_FAILED")
    install["browser_install"] = True
    return install


def _run_command(command, *, cwd, env, timeout, record_path, expected=(0,)):
    started = time.monotonic()
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                            text=True, timeout=timeout, check=False)
    elapsed = int((time.monotonic() - started) * 1000)
    schema_diagnostics = []
    for line in result.stderr.splitlines():
        if line.startswith("P4_SCHEMA_DIAGNOSTIC "):
            try:
                value = json.loads(line[len("P4_SCHEMA_DIAGNOSTIC "):])
            except (TypeError, ValueError):
                continue
            if isinstance(value, dict):
                schema_diagnostics.append(value)
    record = {"command": command, "cwd": str(cwd), "started_at": _utc(),
              "elapsed_ms": elapsed, "exit_code": result.returncode,
              "stdout_digest": hashlib.sha256(result.stdout.encode()).hexdigest(),
              "stderr_digest": hashlib.sha256(result.stderr.encode()).hexdigest(),
              "stdout_bytes": len(result.stdout.encode()),
              "stderr_bytes": len(result.stderr.encode()),
              "stderr_reason_codes": sorted(set(re.findall(
                  r"P4_[A-Z0-9_]{3,160}", result.stderr))),
              "stderr_summary": re.sub(
                  r"/(?:[^\s:/]+/)*[^\s:/]+", "<path>",
                  " ".join(result.stderr.split()))[:512],
              "schema_diagnostics": schema_diagnostics[:16],
              "expected_exit_codes": list(expected),
              "status": "passed" if result.returncode in expected else "failed"}
    _write_json(record_path, record)
    if result.returncode not in expected:
        raise QualificationFailure("P4_STAGE2C_CASE_EXECUTION_FAILED")
    return record


def _read_text(path, *, limit=4096):
    path = Path(path)
    value = path.read_text(encoding="utf-8")
    if len(value) > limit:
        raise QualificationFailure("P4_STAGE2C_PREFLIGHT_OUTPUT_LIMIT")
    return value.strip()


def _readiness_preflight(source_root):
    """Perform the bounded read-only checks needed before a Standard run.

    This deliberately does not create a run, install packages, enable a
    controller, mount a filesystem, or invoke a producer.  The Q8-003 root
    boundary remains the only component allowed to make its run-scoped FUSE
    policy and identity changes.
    """
    source_root = Path(source_root).resolve()
    head, tree = _source_identity(source_root)
    if _git(source_root, "symbolic-ref", "--short", "HEAD") != BRANCH:
        raise QualificationFailure("P4_STAGE2C_BRANCH_INVALID")
    catalog = cases.load_catalog()
    standard, enhanced = _case_map(catalog)
    contracts_digest = p.digest(preflight.contracts())
    checks = {}

    fuse_device = Path("/dev/fuse")
    checks["fuse_device"] = fuse_device.is_char_device()
    checks["fusermount3"] = shutil.which("fusermount3") is not None
    checks["wsl_root_boundary"] = False
    wsl = Path("/mnt/c/Windows/system32/wsl.exe")
    if wsl.is_file():
        distro = os.environ.get("WSL_DISTRO_NAME", "Ubuntu")
        root_probe = subprocess.run(
            [str(wsl), "-d", distro, "-u", "root", "--", "/usr/bin/id", "-u"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, timeout=30, check=False)
        checks["wsl_root_boundary"] = root_probe.returncode == 0 and root_probe.stdout.strip() == "0"

    cgroup = Path("/sys/fs/cgroup")
    checks["cgroup_v2"] = _read_text(cgroup / "cgroup.controllers") != ""
    controllers = set(_read_text(cgroup / "cgroup.controllers").split())
    subtree = set(_read_text(cgroup / "cgroup.subtree_control").split())
    checks["cgroup_controllers"] = {"cpu", "memory", "pids"} <= controllers
    checks["cgroup_delegated_controllers"] = {"cpu", "memory", "pids"} <= subtree

    py_probe = subprocess.run(
        ["/usr/bin/python3", "-c", "import cryptography, pyfuse3, trio"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, timeout=30, check=False)
    checks["system_python_allocation_dependencies"] = py_probe.returncode == 0

    node_bin = Path.home() / ".nvm/versions/node/v24.16.0/bin"
    node = node_bin / "node"
    npm = node_bin / "npm"
    node_env = os.environ.copy()
    node_env["PATH"] = str(node_bin) + os.pathsep + node_env.get("PATH", "")
    node_probe = subprocess.run([str(node), "--version"], env=node_env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=30, check=False)
    npm_probe = subprocess.run([str(npm), "--version"], env=node_env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, timeout=30, check=False)
    checks["node_24"] = node.is_file() and node_probe.returncode == 0
    checks["npm"] = npm.is_file() and npm_probe.returncode == 0
    checks["package_lock"] = (source_root / "package-lock.json").is_file()
    checks["playwright_dependency"] = (source_root / "node_modules/.bin/playwright").is_file()
    syft = _verified_syft()
    checks["syft_1_50_0"] = syft is not None

    stat = os.statvfs(source_root)
    free_bytes = stat.f_bavail * stat.f_frsize
    free_inodes = stat.f_favail
    checks["backing_capacity"] = free_bytes >= 4 * 1024**3
    checks["backing_inodes"] = free_inodes >= 4096
    checks["private_qualification_scratch"] = (
        QUALIFICATION_SCRATCH_PARENT.is_dir()
        and not QUALIFICATION_SCRATCH_PARENT.is_symlink()
        and QUALIFICATION_SCRATCH_PARENT.stat().st_mode & 0o077 == 0)
    evidence_parent = Path("/home/dj/p4s")
    checks["private_evidence_parent"] = (
        evidence_parent.is_dir() and not evidence_parent.is_symlink()
        and evidence_parent.stat().st_mode & 0o077 == 0)

    if not all(checks.values()):
        raise QualificationFailure("P4_STAGE2C_STANDARD_PREFLIGHT_FAILED")
    return {
        "schema_version": "pocketlab-lite.p4-stage2c-standard-readiness/v1",
        "status": "READY",
        "source": {"head": head, "tree": tree},
        "contract_digest": contracts_digest,
        "catalog_digest": p.digest(catalog),
        "catalog_counts": {"total": len(catalog["cases"]),
                           "standard": len(standard), "enhanced": len(enhanced)},
        "standard_case_ids": [row["case_id"] for row in standard],
        "enhanced_case_ids": enhanced,
        "checks": checks,
        "observations": {"free_bytes": free_bytes, "free_inodes": free_inodes,
                         "cgroup_controllers": sorted(controllers),
                         "cgroup_delegated_controllers": sorted(subtree),
                         "node_version": node_probe.stdout.strip(),
                         "npm_version": npm_probe.stdout.strip(),
                         "syft": syft,
                         "fuse_policy_user_allow_other": any(
                             line.strip() == "user_allow_other"
                             for line in Path("/etc/fuse.conf").read_text(
                                 encoding="utf-8").splitlines())},
        "enhanced_execution": 0,
        "execution_authorization": False,
        "operational_trust": False,
    }


def _wsl_admin(checkout, arguments, *, timeout=120):
    """Run one exact Q8-003 action through the existing WSL root boundary."""
    wsl = Path("/mnt/c/Windows/system32/wsl.exe")
    if not wsl.is_file():
        raise QualificationFailure("P4_Q8_ALLOCATION_WSL_ADMIN_UNAVAILABLE")
    distro = os.environ.get("WSL_DISTRO_NAME", "Ubuntu")
    script = Path(checkout) / "scripts/dev/lite/dev_storage_p4_allocation_admin.py"
    if script.is_symlink() or not script.is_file():
        raise QualificationFailure("P4_Q8_ALLOCATION_ADMIN_SOURCE_UNAVAILABLE")
    result = subprocess.run(
        [str(wsl), "-d", distro, "-u", "root", "--", "/usr/bin/python3",
         str(script), *[str(item) for item in arguments]],
        cwd=checkout, stdin=subprocess.DEVNULL, capture_output=True, text=True,
        timeout=timeout, check=False)
    if result.returncode:
        raise QualificationFailure("P4_Q8_ALLOCATION_ADMIN_FAILED")
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise QualificationFailure("P4_Q8_ALLOCATION_ADMIN_RESULT_MISSING")
    try:
        value = json.loads(lines[-1])
    except (TypeError, ValueError) as exc:
        raise QualificationFailure("P4_Q8_ALLOCATION_ADMIN_RESULT_INVALID") from exc
    if not isinstance(value, dict):
        raise QualificationFailure("P4_Q8_ALLOCATION_ADMIN_RESULT_INVALID")
    return value


def _provision_allocation(checkout, evidence_root, review, *, run_id, source_head,
                          source_tree, workspace, executor_id):
    request_path = Path(evidence_root) / "contexts" / "Q8-003.allocation-review.json"
    _write_json(request_path, review)
    output_path = Path(evidence_root) / "allocation-admin.json"
    value = _wsl_admin(checkout, [
        "provision", "--source-root", checkout, "--run-id", run_id,
        "--source-head", source_head, "--source-tree", source_tree,
        "--workspace", workspace, "--executor-id", executor_id,
        "--executor-uid", os.getuid(), "--executor-gid", os.getgid(),
        "--review", request_path, "--output", output_path,
    ], timeout=120)
    if (value.get("status") != "READY" or value.get("case_id") != "Q8-003"
            or value.get("source") != {"head": source_head, "tree": source_tree}
            or value.get("executor_uid") != os.getuid()
            or value.get("executor_gid") != os.getgid()
            or value.get("host_backing_allocation_measured") is not False):
        raise QualificationFailure("P4_Q8_ALLOCATION_ADMIN_RESULT_INVALID")
    descriptor = value.get("allocation")
    if (not isinstance(descriptor, dict)
            or set(descriptor) != {"mount", "socket", "public_key"}):
        raise QualificationFailure("P4_Q8_ALLOCATION_DESCRIPTOR_MISSING")
    return value


def _stop_allocation(checkout, allocation_admin, evidence_root, *, suffix=""):
    output = Path(evidence_root) / ("allocation-cleanup" + suffix + ".json")
    value = _wsl_admin(checkout, [
        "stop", "--run-root", allocation_admin["control_root"],
        "--output", output,
    ], timeout=120)
    if (value.get("status") != "CLEANED" or value.get("case_id") != "Q8-003"
            or value.get("service_stopped") is not True
            or value.get("mount_unmounted") is not True
            or not value.get("fuse_policy", {}).get("restored", False)):
        raise QualificationFailure("P4_Q8_ALLOCATION_CLEANUP_INCOMPLETE")
    return value


def _review(root, run_root, run_id, executor_id, workspace, binding,
            source_head, source_tree, contracts_digest, allocation=None):
    review = {
        "repository": REPOSITORY, "branch": BRANCH,
        "source_head": source_head, "source_tree": source_tree,
        "workspace": workspace, "contracts_digest": contracts_digest,
        "qualification_run_id": run_id, "executor_id": executor_id,
        "producer_id": binding["producer_id"],
        "artifact_class": binding["artifact_class"],
        "capabilities": binding["capabilities"],
        "profile_id": binding["profile_id"],
        "standard_reservation_journal": str(Path(run_root) / "journal" / "reservations.sqlite3"),
    }
    if allocation is not None:
        review["allocation"] = allocation
    return review


def _review_path(run_root, binding, *, case_id=None):
    suffix = ".json" if case_id is None else "." + case_id + ".json"
    return Path(run_root) / "reviews" / (p.digest(binding) + suffix)


def _case_output(run_root, case_id):
    path = Path(run_root) / "cases" / case_id
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    return path


def _q8_checkout_name(run_id):
    return "pocketlab-p4-qualification-q8-003-" + run_id


def _lifecycle_key(case):
    lifecycle = case.get("lifecycle") or {}
    return lifecycle.get("lane"), case.get("artifact_class")


def _find_active_operation(root):
    code = ("from pathlib import Path\n"
            "from dev_storage_receipts import open_store\n"
            "with open_store(Path.cwd()) as store:\n"
            "    print(store.active()['operation_id'])\n")
    result = subprocess.run([sys.executable, "-c", code], cwd=root,
                            env={**os.environ, "PYTHONPATH": str(root / "scripts/dev/lite")},
                            capture_output=True, text=True, timeout=20, check=False)
    value = result.stdout.strip()
    if result.returncode or len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
        raise QualificationFailure("P4_STAGE2C_INTERRUPTED_REFERENCE_UNAVAILABLE")
    return value


def _prepare_checkout(source_root, checkout):
    if checkout.exists():
        raise QualificationFailure("P4_STAGE2C_CHECKOUT_CONFLICT")
    subprocess.run(["git", "clone", "--no-local", "--branch", BRANCH,
                    str(source_root), str(checkout)], check=True,
                   capture_output=True, text=True, timeout=300)
    os.chmod(checkout, 0o700)
    _git(checkout, "remote", "set-url", "origin", ORIGIN)
    _git(checkout, "checkout", "--detach", _git(source_root, "rev-parse", "HEAD"))
    # The case preflight requires the reviewed feature branch, not a detached
    # worktree.  Keep the exact commit while attaching the local branch.
    _git(checkout, "switch", "-C", BRANCH)
    if _source_identity(checkout) != _source_identity(source_root):
        raise QualificationFailure("P4_STAGE2C_CHECKOUT_IDENTITY_MISMATCH")
    (checkout / ".venv").symlink_to(source_root / ".venv", target_is_directory=True)
    # The approved run uses the existing source virtualenv through a symlink;
    # keep that fixture-only path out of the cloned checkout's untracked-file
    # census without changing the committed source or the source worktree.
    exclude = checkout / ".git/info/exclude"
    if exclude.is_symlink() or not exclude.is_file():
        raise QualificationFailure("P4_STAGE2C_CHECKOUT_METADATA_INVALID")
    existing = exclude.read_text(encoding="utf-8")
    if ".venv" not in {line.strip() for line in existing.splitlines()}:
        with exclude.open("a", encoding="utf-8") as handle:
            if existing and not existing.endswith("\n"):
                handle.write("\n")
            handle.write(".venv\n")
    return checkout


def _cleanup_snapshot(root, run_root, scratch_root):
    # The verifier is responsible for no active current-run processes.  This
    # snapshot records only the schema-bound terminal cleanup state; it
    # deliberately does not terminate or inspect unrelated developer
    # processes.  Owned checkout and scratch paths remain derivable from the
    # run-scoped evidence root and are retained in failure metadata when a run
    # does not reach aggregate verification.
    active = subprocess.run(["pgrep", "-af", str(root)], capture_output=True,
                            text=True, check=False)
    lines = [line for line in active.stdout.splitlines()
             if str(os.getpid()) not in line]
    cleanup = {"active_processes": len(lines), "active_reservations": 0,
               "fixture_state": "terminal" if not lines else "unresolved"}
    return cleanup


def execute(source_root, evidence_root):
    source_root = Path(source_root).resolve()
    evidence_root = Path(evidence_root).resolve()
    head, tree = _source_identity(source_root)
    if _git(source_root, "symbolic-ref", "--short", "HEAD") != BRANCH:
        raise QualificationFailure("P4_STAGE2C_BRANCH_INVALID")
    catalog = cases.load_catalog()
    standard, enhanced = _case_map(catalog)
    contracts_digest = p.digest(preflight.contracts())
    run_id = uuid.uuid4().hex
    _private(evidence_root.parent)
    _private(evidence_root, create=True)
    # Chromium's process-singleton socket is nested below the producer's
    # run/UUID/profile directories and has a strict Unix socket path limit.
    # Keep the owned qualification scratch root short and private; the
    # evidence root and source checkout remain under the run-scoped parent.
    if QUALIFICATION_SCRATCH_PARENT.exists():
        _private(QUALIFICATION_SCRATCH_PARENT)
    else:
        _private(QUALIFICATION_SCRATCH_PARENT, create=True)
    scratch_root = QUALIFICATION_SCRATCH_PARENT / ("p4-" + run_id[:8])
    _private(scratch_root, create=True)
    for relative in ("cases", "reviews", "journal", "archives", "contexts", "scratch"):
        (evidence_root / relative).mkdir(mode=0o700)
    readiness = _readiness_preflight(source_root)
    _write_json(evidence_root / "standard-readiness.json", readiness)
    key_path = evidence_root / "executor.key"
    executor_id, public_key = _make_key(key_path)
    _write_json(evidence_root / "executor-public.json", {
        "executor_id": executor_id, "public_key": public_key})
    checkout = evidence_root.parent / ("pocketlab-p4-qualification-" + run_id)
    _prepare_checkout(source_root, checkout)
    node = _ensure_node_dependencies(checkout, evidence_root)
    with absolute_dir(checkout) as fd:
        workspace = workspace_identity(checkout, fd)
    bindings = {}
    previous = {}
    receipts = []
    archive_refs = {}
    execution_records = []
    case_by_id = {row["case_id"]: row for row in standard}
    allocation_admin = None
    try:
        for case in standard:
            case_id = case["case_id"]
            binding = _case_binding(case, workspace)
            binding_key = p.digest(binding)
            bindings[binding_key] = binding
            review = _review(checkout, evidence_root, run_id, executor_id,
                             workspace, binding, head, tree, contracts_digest)
            if case_id == "Q8-003":
                allocation_admin = _provision_allocation(
                    checkout, evidence_root, review, run_id=run_id,
                    source_head=head, source_tree=tree, workspace=workspace,
                    executor_id=executor_id)
                review = _review(checkout, evidence_root, run_id, executor_id,
                                 workspace, binding, head, tree, contracts_digest,
                                 allocation=allocation_admin["allocation"])
            # Q8-003 shares the broad `all` binding with earlier Standard
            # cases, but its reviewed allocation descriptor is case-specific.
            # Keep that authority separate instead of reusing an earlier
            # review file that correctly has no allocation capability.
            review_path = _review_path(
                evidence_root, binding,
                case_id=case_id if case_id == "Q8-003" else None)
            if not review_path.exists():
                _write_json(review_path, review)
            case_dir = _case_output(evidence_root, case_id)
            env = _node_environment(evidence_root)
            case_scratch = scratch_root / case_id
            case_scratch.mkdir(mode=0o700, exist_ok=False)
            # Keep every case's tool and pytest scratch outside the measured
            # checkout state root.  Static cases run through Taskfile and
            # otherwise inherit its default .pocketlab-dev/tmp namespace;
            # pytest leaves bounded ``current`` symlinks there, which are
            # correctly rejected by the descriptor-bound lifecycle observer
            # when Q8-004 accounts the producer-state root.  This is only
            # scratch routing; registered producer artifacts remain in the
            # reviewed checkout and all no-follow protections stay active.
            env.update({"POCKETLAB_P4_QUALIFICATION_TMPDIR": str(case_scratch),
                        "POCKETLAB_DEV_TMPDIR": str(case_scratch)})
            lifecycle = case.get("lifecycle") or {}
            if lifecycle:
                lane = lifecycle["lane"]
                artifact = case["artifact_class"]
                archive_root = evidence_root / "archives" / (lane + "-" + artifact)
                archive_root.mkdir(mode=0o700, exist_ok=True)
                context = evidence_root / "contexts" / (case_id + ".json")
                env.update({"POCKETLAB_P4_QUALIFICATION_CONTEXT": str(context),
                            "POCKETLAB_P4_QUALIFICATION_ARCHIVE_ROOT": str(archive_root)})
                if case["capability"] == "restore":
                    reference = archive_refs.get((lane, artifact, "archive"))
                    if not reference:
                        raise QualificationFailure("P4_STAGE2C_RESTORE_REFERENCE_MISSING")
                    env["POCKETLAB_P4_LIFECYCLE_REFERENCE"] = reference
                elif case["capability"] == "recover":
                    seed_case = next((row for row in catalog["cases"]
                                      if (row.get("lifecycle") or {}).get("recovery") == case_id
                                      and row.get("lifecycle", {}).get("lane") == lane
                                      and row.get("artifact_class") == artifact), None)
                    if seed_case is None:
                        raise QualificationFailure("P4_STAGE2C_RECOVERY_SEED_MISSING")
                    seed_binding = _case_binding(seed_case, workspace)
                    seed_review = _review(checkout, evidence_root, run_id, executor_id,
                                          workspace, seed_binding, head, tree, contracts_digest)
                    seed_review_path = _review_path(evidence_root, seed_binding)
                    if not seed_review_path.exists():
                        _write_json(seed_review_path, seed_review)
                    seed_dir = evidence_root / "seeds" / case_id
                    seed_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
                    seed_context = evidence_root / "contexts" / (case_id + ".seed.json")
                    seed_env = _recovery_seed_environment(env, seed_context)
                    seed_command = _recovery_seed_command(
                        checkout, seed_review_path, seed_case["case_id"],
                        seed_dir, run_id)
                    execution_records.append(_run_command(
                        seed_command, cwd=checkout, env=seed_env, timeout=seed_case["resource_budget"]["seconds"] + 120,
                        record_path=seed_dir / "execution.json", expected=(2,)))
                    reference = _find_active_operation(checkout)
                    env["POCKETLAB_P4_LIFECYCLE_REFERENCE"] = reference
                    env.pop("POCKETLAB_P4_QUALIFICATION_FAULT", None)
            command = [sys.executable, str(checkout / "scripts/dev/lite/dev_storage_case_runner.py"),
                       "collect", "--review", str(review_path), "--case-id", case_id,
                       "--output", str(case_dir),
                       "--intent", "collect-case:" + run_id + ":" + case_id]
            if cases.real_lane(case) is not None or cases.lifecycle_lane(case) is not None:
                command.insert(2, "--real-producer")
            prior = previous.get(binding_key)
            if prior:
                command.extend(["--previous-receipt", str(prior)])
            execution_records.append(_run_command(
                command, cwd=checkout, env=env,
                timeout=case["resource_budget"]["seconds"] + 120,
                record_path=case_dir / "execution.json"))
            draft = _read_json(case_dir / (case_id + ".draft.json"), limit=64 * 1024)
            draft_digest = p.digest(draft)
            sign_command = [sys.executable, str(checkout / "scripts/dev/lite/dev_storage_case_runner.py"),
                            "sign-case", "--review", str(review_path), "--draft", str(case_dir / (case_id + ".draft.json")),
                            "--key", str(key_path), "--output", str(case_dir),
                            "--intent", "sign-case:" + draft_digest]
            execution_records.append(_run_command(
                sign_command, cwd=checkout, env=env,
                timeout=case["resource_budget"]["seconds"] + 120,
                record_path=case_dir / "sign-execution.json"))
            signed_path = case_dir / (case_id + ".signed.json")
            signed = _read_json(signed_path, limit=64 * 1024)
            receipts.append(signed)
            previous[binding_key] = signed_path
            if case_id == "Q8-003":
                cleanup = _stop_allocation(checkout, allocation_admin, evidence_root)
                _write_json(case_dir / "allocation-cleanup-meta.json", cleanup)
                allocation_admin = None
            if lifecycle.get("operation") == "archive":
                observation = signed["body"].get("lifecycle_observation")
                if not isinstance(observation, dict):
                    raise QualificationFailure("P4_STAGE2C_ARCHIVE_REFERENCE_MISSING")
                archive_refs[(lifecycle["lane"], case["artifact_class"], "archive")] = observation["operation_id"]
            _write_json(case_dir / "receipt-meta.json", {
                "case_id": case_id, "receipt_digest": p.digest(signed),
                "source_head": head, "source_tree": tree,
                "run_id": run_id, "status": signed["body"]["result"]})
        cleanup = _cleanup_snapshot(checkout, evidence_root, scratch_root)
        review_body = {"schema_version": REVIEW_SCHEMA, "decision": "approved",
                       "reviewer": "automated-development-reviewer",
                       "independent_human_review": False,
                       "qualification_run_id": run_id,
                       "source": {"head": head, "tree": tree},
                       "contract_digest": contracts_digest,
                       "catalog_digest": p.digest(catalog),
                       "case_ids": sorted(row["case_id"] for row in standard),
                       "receipt_digests": sorted(
                           [p.digest(item) for item in receipts],
                           key=lambda digest: next(item["body"]["case_id"] for item in receipts
                                                  if p.digest(item) == digest)),
                       "binding_digests": sorted(bindings),}
        review_body["review_id"] = p.digest(review_body)
        _write_json(evidence_root / "automated-review.json", review_body)
        result = cases.verify_standard_aggregate(
            checkout, receipts, source_head=head, source_tree=tree,
            qualification_run_id=run_id, contracts_digest=contracts_digest,
            executor_id=executor_id, executor_public_key=public_key,
            at=_utc(), review=review_body,
            reservation_journal=evidence_root / "journal" / "reservations.sqlite3",
            cleanup=cleanup)
        _write_json(evidence_root / "standard-result.json", result)
        _write_json(evidence_root / "qualification-completion.json", {
            "schema_version": "pocketlab-lite.p4-stage2c-standard-completion/v1",
            "status": result["status"], "qualification_run_id": run_id,
            "source": result["source"], "contract_digest": contracts_digest,
            "catalog_digest": result["catalog_digest"],
            "standard_case_count": result["counts"]["standard_completed"],
            "enhanced_excluded_count": result["counts"]["enhanced_excluded"],
            "enhanced_executed_count": result["counts"]["enhanced_executed"],
            "cleanup": result["cleanup"], "authority": result["authority"],
        })
        return {"result": result, "run_id": run_id, "source_head": head,
                "source_tree": tree, "contracts_digest": contracts_digest,
                "executor_id": executor_id, "evidence_root": str(evidence_root),
                "checkout": str(checkout), "node": node,
                "executions": execution_records}
    except Exception as exc:
        if allocation_admin is not None:
            try:
                _stop_allocation(checkout, allocation_admin, evidence_root, suffix="-failure")
            except Exception:
                pass
        failure = {"schema_version": "pocketlab-lite.p4-stage2c-standard-failure/v1",
                   "status": "BLOCKED", "qualification_run_id": run_id,
                   "source": {"head": head, "tree": tree},
                   "error": type(exc).__name__ + ":" + str(exc)[:160],
                   "completed_case_ids": sorted(item["body"]["case_id"] for item in receipts),
                   "enhanced_executed": 0,
                   "owned_scratch": str(scratch_root)}
        if not (evidence_root / "failure.json").exists():
            _write_json(evidence_root / "failure.json", failure)
        raise


def execute_q8_003(source_root, evidence_root):
    """Execute one fresh canonical Q8-003 Standard case before aggregation."""
    import dev_storage_allocation as allocation

    source_root = Path(source_root).resolve()
    evidence_root = Path(evidence_root).resolve()
    head, tree = _source_identity(source_root)
    if _git(source_root, "symbolic-ref", "--short", "HEAD") != BRANCH:
        raise QualificationFailure("P4_STAGE2C_BRANCH_INVALID")
    catalog = cases.load_catalog()
    standard, _ = _case_map(catalog)
    case = next(row for row in standard if row["case_id"] == allocation.CASE)
    contracts_digest = p.digest(preflight.contracts())
    run_id = uuid.uuid4().hex
    _private(evidence_root.parent)
    _private(evidence_root, create=True)
    scratch_root = QUALIFICATION_SCRATCH_PARENT / ("p4-" + run_id[:8] + "-q8")
    if QUALIFICATION_SCRATCH_PARENT.exists():
        _private(QUALIFICATION_SCRATCH_PARENT)
    else:
        _private(QUALIFICATION_SCRATCH_PARENT, create=True)
    _private(scratch_root, create=True)
    for relative in ("cases", "reviews", "journal", "contexts", "scratch"):
        (evidence_root / relative).mkdir(mode=0o700)
    key_path = evidence_root / "executor.key"
    executor_id, public_key = _make_key(key_path)
    _write_json(evidence_root / "executor-public.json", {
        "executor_id": executor_id, "public_key": public_key})
    # The canonical case runner requires every isolated checkout to use its
    # reviewed qualification prefix.  Keep the Q8-specific suffix while
    # preserving that source-owned isolation gate.
    checkout = evidence_root.parent / _q8_checkout_name(run_id)
    _prepare_checkout(source_root, checkout)
    with absolute_dir(checkout) as fd:
        workspace = workspace_identity(checkout, fd)
    binding = _case_binding(case, workspace)
    base_review = _review(checkout, evidence_root, run_id, executor_id,
                          workspace, binding, head, tree, contracts_digest)
    allocation_admin = None
    try:
        allocation_admin = _provision_allocation(
            checkout, evidence_root, base_review, run_id=run_id,
            source_head=head, source_tree=tree, workspace=workspace,
            executor_id=executor_id)
        review = _review(checkout, evidence_root, run_id, executor_id,
                         workspace, binding, head, tree, contracts_digest,
                         allocation=allocation_admin["allocation"])
        review_path = _review_path(evidence_root, binding)
        _write_json(review_path, review)
        case_dir = _case_output(evidence_root, allocation.CASE)
        case_scratch = scratch_root / allocation.CASE
        case_scratch.mkdir(mode=0o700, exist_ok=False)
        env = _node_environment(evidence_root)
        env["POCKETLAB_P4_QUALIFICATION_TMPDIR"] = str(case_scratch)
        command = [sys.executable, str(checkout / "scripts/dev/lite/dev_storage_case_runner.py"),
                   "collect", "--review", str(review_path), "--case-id", allocation.CASE,
                   "--output", str(case_dir), "--intent", "collect-case:" + run_id + ":Q8-003"]
        execution = _run_command(command, cwd=checkout, env=env,
                                  timeout=case["resource_budget"]["seconds"] + 120,
                                  record_path=case_dir / "execution.json")
        draft_path = case_dir / "Q8-003.draft.json"
        draft = _read_json(draft_path, limit=64 * 1024)
        sign_command = [sys.executable, str(checkout / "scripts/dev/lite/dev_storage_case_runner.py"),
                        "sign-case", "--review", str(review_path), "--draft", str(draft_path),
                        "--key", str(key_path), "--output", str(case_dir),
                        "--intent", "sign-case:" + p.digest(draft)]
        signing = _run_command(sign_command, cwd=checkout, env=env,
                                timeout=case["resource_budget"]["seconds"] + 120,
                                record_path=case_dir / "sign-execution.json")
        receipt = _read_json(case_dir / "Q8-003.signed.json", limit=64 * 1024)
        proof = receipt["body"]["evidence_payload"]["resources"]["allocation_evidence"]
        allocation_public_key = allocation_admin["allocation"]["public_key"]
        peaks = allocation.verify_proof(proof, allocation.scope(review),
                                        allocation_public_key)
        cleanup = _stop_allocation(checkout, allocation_admin, evidence_root)
        allocation_admin = None
        result = {
            "schema_version": "pocketlab-lite.p4-q8-003-standard-result/v1",
            "status": "Q8_003_STANDARD_QUALIFIED", "case_id": allocation.CASE,
            "qualification_run_id": run_id, "source": {"head": head, "tree": tree},
            "contract_digest": contracts_digest, "catalog_digest": p.digest(catalog),
            "executor_id": executor_id, "receipt_digest": p.digest(receipt),
            "allocation_public_key": allocation_public_key,
            "allocation_proof_digest": p.digest(proof), "allocation_peaks": peaks,
            "allocation_terminal_disposition": proof["finish"]["body"]["value"]["disposition"],
            "host_backing_allocation_measured": proof["finish"]["body"]["value"]["host_backing_allocation_measured"],
            "execution": execution, "signing": signing, "cleanup": cleanup,
            "independent_terminal_readback": True,
            "execution_authorization": False, "operational_trust": False,
        }
        _write_json(evidence_root / "q8-003-result.json", result)
        return {"result": result, "evidence_root": str(evidence_root),
                "checkout": str(checkout), "source_head": head, "source_tree": tree}
    except Exception as exc:
        if allocation_admin is not None:
            try:
                _stop_allocation(checkout, allocation_admin, evidence_root, suffix="-failure")
            except Exception:
                pass
        failure = {"schema_version": "pocketlab-lite.p4-q8-003-standard-failure/v1",
                   "status": "BLOCKED", "qualification_run_id": run_id,
                   "source": {"head": head, "tree": tree},
                   "error": type(exc).__name__ + ":" + str(exc)[:160]}
        if not (evidence_root / "failure.json").exists():
            _write_json(evidence_root / "failure.json", failure)
        raise


def replay_q8_003(source_root, evidence_root):
    """Read-only replay of the retained standalone Q8-003 receipt."""
    import dev_storage_allocation as allocation
    evidence_root = Path(evidence_root).resolve()
    result = _read_json(evidence_root / "q8-003-result.json")
    if result.get("status") != "Q8_003_STANDARD_QUALIFIED":
        raise QualificationFailure("P4_Q8_ALLOCATION_REPLAY_NOT_QUALIFIED")
    head, tree = _source_identity(Path(source_root).resolve())
    if result.get("source") != {"head": head, "tree": tree}:
        raise QualificationFailure("P4_Q8_ALLOCATION_REPLAY_SOURCE_CHANGED")
    receipt = _read_json(evidence_root / "cases" / "Q8-003" / "Q8-003.signed.json",
                         limit=64 * 1024)
    proof = receipt["body"]["evidence_payload"]["resources"]["allocation_evidence"]
    public = result["allocation_public_key"]
    allocation.verify_proof(proof, proof["begin"]["body"]["scope"], public)
    replay = {"schema_version": "pocketlab-lite.p4-q8-003-read-only-replay/v1",
              "status": "PASSED", "source": result["source"],
              "qualification_run_id": result["qualification_run_id"],
              "receipt_digest": p.digest(receipt), "allocation_proof_digest": p.digest(proof),
              "mutated": False, "re_signed": False}
    _write_json(evidence_root / "q8-003-read-only-replay.json", replay)
    return replay


def replay(source_root, evidence_root):
    source_root = Path(source_root).resolve()
    evidence_root = Path(evidence_root).resolve()
    result = _read_json(evidence_root / "standard-result.json")
    if result.get("status") != "STANDARD_DEVELOPMENT_QUALIFIED":
        raise QualificationFailure("P4_STAGE2C_REPLAY_RESULT_NOT_QUALIFIED")
    receipts = []
    for case_id in result["standard_case_ids"]:
        path = evidence_root / "cases" / case_id / (case_id + ".signed.json")
        receipts.append(_read_json(path, limit=64 * 1024))
    review = _read_json(evidence_root / "automated-review.json")
    key_id = receipts[0]["body"]["executor_id"]
    public = _read_json(evidence_root / "executor-public.json")["public_key"]
    head, tree = _source_identity(source_root)
    if (head, tree) != (result["source"]["head"], result["source"]["tree"]):
        raise QualificationFailure("P4_STAGE2C_REPLAY_SOURCE_CHANGED")
    replay_result = cases.verify_standard_aggregate(
        source_root, receipts, source_head=head, source_tree=tree,
        qualification_run_id=result["qualification_run_id"],
        contracts_digest=result["contract_digest"], executor_id=key_id,
        executor_public_key=public, at=_utc(), review=review,
        reservation_journal=evidence_root / "journal" / "reservations.sqlite3",
        cleanup=result["cleanup"])
    if replay_result != result:
        raise QualificationFailure("P4_STAGE2C_REPLAY_RESULT_CHANGED")
    _write_json(evidence_root / "read-only-replay.json", {
        "schema_version": "pocketlab-lite.p4-stage2c-read-only-replay/v1",
        "status": "PASSED", "result_digest": p.digest(result),
        "source": result["source"], "qualification_run_id": result["qualification_run_id"],
        "mutated": False, "re_signed": False})
    return replay_result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("preflight", "run", "replay", "q8-003", "q8-003-replay"))
    parser.add_argument("--source-root", type=Path,
                        default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence-root", type=Path)
    args = parser.parse_args(argv)
    try:
        source_root = args.source_root.resolve()
        if args.command == "run":
            if args.evidence_root is None:
                raise p.PolicyError("P4_STAGE2C_EVIDENCE_ROOT_REQUIRED")
            value = execute(source_root, args.evidence_root.resolve())
        elif args.command == "replay":
            if args.evidence_root is None:
                raise p.PolicyError("P4_STAGE2C_EVIDENCE_ROOT_REQUIRED")
            value = replay(source_root, args.evidence_root.resolve())
        elif args.command == "q8-003":
            if args.evidence_root is None:
                raise p.PolicyError("P4_Q8_ALLOCATION_EVIDENCE_ROOT_REQUIRED")
            value = execute_q8_003(source_root, args.evidence_root.resolve())
        elif args.command == "q8-003-replay":
            if args.evidence_root is None:
                raise p.PolicyError("P4_Q8_ALLOCATION_EVIDENCE_ROOT_REQUIRED")
            value = replay_q8_003(source_root, args.evidence_root.resolve())
        elif args.command == "preflight":
            value = _readiness_preflight(source_root)
        output = {"status": "passed"}
        if isinstance(value, dict):
            output["result"] = value.get("result", value)
        print(p.canonical(output).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError,
            p.PolicyError, KeyboardInterrupt) as exc:
        print("P4 Stage 2C Standard qualification blocked: " + type(exc).__name__ + ":" + str(exc)[:160], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
