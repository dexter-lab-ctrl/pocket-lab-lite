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


def _node_environment(run_root):
    env = os.environ.copy()
    node_bin = Path.home() / ".nvm/versions/node/v24.16.0/bin"
    if node_bin.is_dir():
        env["PATH"] = str(node_bin) + os.pathsep + env.get("PATH", "")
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
    record = {"command": command, "cwd": str(cwd), "started_at": _utc(),
              "elapsed_ms": elapsed, "exit_code": result.returncode,
              "stdout_digest": hashlib.sha256(result.stdout.encode()).hexdigest(),
              "stderr_digest": hashlib.sha256(result.stderr.encode()).hexdigest(),
              "stdout_bytes": len(result.stdout.encode()),
              "stderr_bytes": len(result.stderr.encode()),
              "expected_exit_codes": list(expected),
              "status": "passed" if result.returncode in expected else "failed"}
    _write_json(record_path, record)
    if result.returncode not in expected:
        raise QualificationFailure("P4_STAGE2C_CASE_EXECUTION_FAILED")
    return record


def _review(root, run_root, run_id, executor_id, workspace, binding,
            source_head, source_tree, contracts_digest):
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
    return review


def _review_path(run_root, binding):
    return Path(run_root) / "reviews" / (p.digest(binding) + ".json")


def _case_output(run_root, case_id):
    path = Path(run_root) / "cases" / case_id
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    return path


def _lifecycle_key(case):
    lifecycle = case.get("lifecycle") or {}
    return lifecycle.get("lane"), case.get("artifact_class")


def _find_active_operation(root):
    code = ("from pathlib import Path; from dev_storage_receipts import open_store; "
            "s=open_store(Path('.')); print(s.active()['operation_id'])")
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
    # snapshot records the exact owned checkout/scratch state; it deliberately
    # does not terminate or inspect unrelated developer processes.
    active = subprocess.run(["pgrep", "-af", str(root)], capture_output=True,
                            text=True, check=False)
    lines = [line for line in active.stdout.splitlines()
             if str(os.getpid()) not in line]
    cleanup = {"active_processes": len(lines), "active_reservations": 0,
               "fixture_state": "terminal" if not lines else "unresolved",
               "owned_checkout": str(root),
               "owned_scratch": str(scratch_root)}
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
    try:
        for case in standard:
            case_id = case["case_id"]
            binding = _case_binding(case, workspace)
            binding_key = p.digest(binding)
            bindings[binding_key] = binding
            review = _review(checkout, evidence_root, run_id, executor_id,
                             workspace, binding, head, tree, contracts_digest)
            review_path = _review_path(evidence_root, binding)
            if not review_path.exists():
                _write_json(review_path, review)
            case_dir = _case_output(evidence_root, case_id)
            env = _node_environment(evidence_root)
            case_scratch = scratch_root / case_id
            case_scratch.mkdir(mode=0o700, exist_ok=False)
            env.update({"POCKETLAB_P4_QUALIFICATION_TMPDIR": str(case_scratch)})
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
                    seed_env = dict(env)
                    seed_env.update({"POCKETLAB_P4_QUALIFICATION_CONTEXT": str(seed_context),
                                     "POCKETLAB_P4_QUALIFICATION_FAULT": "interrupt-after-executing",
                                     "POCKETLAB_P4_LIFECYCLE_REFERENCE": ""})
                    seed_previous = previous.get(p.digest(seed_binding))
                    seed_command = [sys.executable, str(checkout / "scripts/dev/lite/dev_storage_case_runner.py"),
                                    "collect", "--real-producer", "--review", str(seed_review_path),
                                    "--case-id", seed_case["case_id"], "--output", str(seed_dir),
                                    "--intent", "collect-case:" + run_id + ":" + seed_case["case_id"]]
                    if seed_previous:
                        seed_command.extend(["--previous-receipt", str(seed_previous)])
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
    parser.add_argument("command", choices=("run", "replay"))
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
        else:
            if args.evidence_root is None:
                raise p.PolicyError("P4_STAGE2C_EVIDENCE_ROOT_REQUIRED")
            value = replay(source_root, args.evidence_root.resolve())
        print(p.canonical({"status": "passed", **({"result": value["result"]} if isinstance(value, dict) and "result" in value else {})}).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError,
            p.PolicyError, KeyboardInterrupt) as exc:
        print("P4 Stage 2C Standard qualification blocked: " + type(exc).__name__ + ":" + str(exc)[:160], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
