#!/usr/bin/env python3
"""Source-owned P5 qualification preparation and execution coordinator.

The coordinator composes the existing QL-I/QTC policy, delegated candidate
eligibility, run-bound containment and pinned egress launcher.  It owns no
new trust or privilege system.  A short-lived exact Owner authorization is
required before any P5 lane starts; after that authorization, the fixed lane
sequence can run and resume without manual command substitution.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import stat
import sys
import tempfile
import time
from typing import Any

import dev_storage_policy as p
from dev_storage_r01_live_policy import load as load_qli, require_complete_qli_policy
import qualification_egress as egress
import qualification_p5_authorization as authorization
import qualification_trust_capsule as qtc


ROOT = Path(__file__).resolve().parents[3]
STATE_VERSION = "pocketlab-lite.p5-qualification-run/v1"
RUN_ID_RE = authorization.RUN_ID_RE


class P5QualificationError(ValueError):
    """Sanitized failure from the fixed P5 execution lifecycle."""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _context(root: Path) -> dict[str, Any]:
    root = Path(root).expanduser().resolve(strict=True)
    qli_policy, qli_digest = load_qli()
    require_complete_qli_policy(qli_policy)
    qtc_policy, qtc_digest, checked = qtc.load_provisioning_policy(
        qli_policy, qli_digest, root)
    bundle = qtc.verify_trusted_bundle(qtc_policy, checked)
    source = qtc.source_identity(root, allow_non_owner=True)
    if (source["repository"] not in {qtc.REPOSITORY, "https://github.com/" + qtc.REPOSITORY}
            or source["branch"] != qtc.BRANCH or source["dirty"] is not False
            or source["commit"] != qli_policy["source_head"]
            or source["tree"] != qli_policy["source_tree"]):
        raise P5QualificationError("P5_SOURCE_BINDING_INVALID")
    return {"root": root, "qli_policy": qli_policy, "qli_digest": qli_digest,
            "qtc_policy": qtc_policy, "qtc_digest": qtc_digest,
            "checked": checked, "bundle": bundle, "source": source}


def _paths(context: dict[str, Any]) -> dict[str, Path]:
    paths = authorization.ensure_paths(context["qli_policy"])
    return paths


def _read_json(path: Path, code: str) -> dict:
    if path.is_symlink() or not path.is_file():
        raise P5QualificationError(code)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) & 0o022 or info.st_size > 1024 * 1024):
        raise P5QualificationError(code)
    try:
        value = p.decode(path.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise P5QualificationError(code) from exc
    if not isinstance(value, dict):
        raise P5QualificationError(code)
    return value


def _atomic_json(path: Path, value: dict) -> None:
    parent = path.parent
    if parent.is_symlink() or not parent.is_dir():
        raise P5QualificationError("P5_RUN_DIRECTORY_INVALID")
    descriptor, temporary = tempfile.mkstemp(prefix=".p5-state-", dir=str(parent))
    temporary_path = Path(temporary)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(p.canonical(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        directory_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary_path.unlink(missing_ok=True)
        raise


@contextmanager
def _run_lock(run_root: Path):
    path = run_root / ".lock"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        os.close(descriptor)
        raise P5QualificationError("P5_QUALIFICATION_ALREADY_RUNNING") from exc
    try:
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _run_directory(paths: dict[str, Path], run_id: str) -> Path:
    if not RUN_ID_RE.fullmatch(run_id):
        raise P5QualificationError("P5_RUN_ID_INVALID")
    path = paths["runs"] / run_id
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_dir():
            raise P5QualificationError("P5_RUN_DIRECTORY_INVALID")
        info = path.lstat()
        if (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077
                or info.st_nlink < 2):
            raise P5QualificationError("P5_RUN_DIRECTORY_CUSTODY_INVALID")
        return path
    path.mkdir(mode=0o700)
    return path


def _state_path(run_root: Path) -> Path:
    return run_root / "run-state.json"


def _new_state(auth: dict, context: dict[str, Any]) -> dict:
    return {
        "schema_version": STATE_VERSION,
        "status": "PREPARED",
        "run_id": auth["run_id"],
        "authorization_digest": p.digest(auth),
        "source_commit": context["source"]["commit"],
        "source_tree": context["source"]["tree"],
        "workspace": context["qli_policy"]["workspace"],
        "qli_policy_digest": context["qli_digest"],
        "qtc_policy_digest": context["qtc_digest"],
        "trusted_bundle_digest": context["bundle"]["approval_digest"],
        "candidate_eligibility_digest": auth["candidate_eligibility_digest"],
        "containment_observation_digest": auth["containment_observation_digest"],
        "lanes": [{"name": lane, "status": "PENDING", "attempts": 0,
                   "receipt": None, "reason_code": None}
                  for lane in authorization.P5_LANES],
        "created_at": _utc(),
        "updated_at": _utc(),
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }


def _validate_state(state: dict, auth: dict, context: dict[str, Any]) -> None:
    try:
        p.validate_schema("p5-qualification-run", state)
    except p.PolicyError as exc:
        raise P5QualificationError("P5_RUN_STATE_SCHEMA_INVALID") from exc
    if (state.get("schema_version") != STATE_VERSION
            or state.get("run_id") != auth["run_id"]
            or state.get("authorization_digest") != p.digest(auth)
            or state.get("source_commit") != context["source"]["commit"]
            or state.get("source_tree") != context["source"]["tree"]
            or state.get("workspace") != context["qli_policy"]["workspace"]
            or state.get("qli_policy_digest") != context["qli_digest"]
            or state.get("qtc_policy_digest") != context["qtc_digest"]
            or state.get("trusted_bundle_digest") != context["bundle"]["approval_digest"]
            or state.get("candidate_eligibility_digest") != auth["candidate_eligibility_digest"]
            or state.get("containment_observation_digest") != auth["containment_observation_digest"]
            or state.get("production_access") is not False
            or state.get("sanitized") is not True):
        raise P5QualificationError("P5_RUN_STATE_BINDING_INVALID")
    lanes = state.get("lanes")
    if (not isinstance(lanes, list) or [row.get("name") for row in lanes] != list(authorization.P5_LANES)
            or any(not isinstance(row, dict) or row.get("status") not in {
                "PENDING", "RUNNING", "PASSED", "FAILED"} for row in lanes)):
        raise P5QualificationError("P5_RUN_STATE_INVALID")


def _fresh_run_id() -> str:
    return secrets.token_hex(16)


def _candidate_and_containment(context: dict[str, Any], run_id: str) -> tuple[dict, dict]:
    candidate = qtc.authorize_candidate(
        context["root"], context["qli_policy"], context["qli_digest"],
        context["qtc_policy"], context["checked"], context["bundle"],
        candidate_claims={"artifact_digests": context["bundle"]["file_digests"]})
    if candidate.get("status") != "ELIGIBLE":
        raise P5QualificationError(
            (candidate.get("reason_codes") or ["P5_CANDIDATE_NOT_ELIGIBLE"])[0])
    try:
        containment = qtc.require_run_containment(
            context["qli_policy"], run_id, require_local_identity=False)
    except qtc.QTCError as exc:
        raise P5QualificationError(str(exc)) from exc
    if containment.get("status") != "FRESH_AND_RUN_BOUND":
        raise P5QualificationError("P5_CONTAINMENT_NOT_READY")
    return candidate, containment


def prepare(root: Path = ROOT) -> dict:
    """Establish candidate and run-bound prerequisites without executing P5."""
    context = _context(root)
    paths = _paths(context)
    retired = authorization.retire_superseded_authorization(context, paths)
    if not retired:
        retired = authorization.retire_expired_preparation(context, paths)
    if paths["preparation"].exists() and not retired:
        preparation = _read_json(paths["preparation"], "P5_PREPARATION_INVALID")
        run_id = preparation.get("run_id")
        if not RUN_ID_RE.fullmatch(str(run_id)):
            raise P5QualificationError("P5_PREPARATION_INVALID")
        candidate, containment = _candidate_and_containment(context, run_id)
    else:
        run_id = _fresh_run_id()
        candidate, containment = _candidate_and_containment(context, run_id)
    return authorization.prepare(root, run_id, candidate, containment)


def fresh_prepare(root: Path = ROOT) -> dict:
    """Run existing fresh P3/P4/QL-I establishment, then prepare P5."""
    driver_path = Path(__file__).with_name("run-r01-live-qualification.py")
    spec = importlib.util.spec_from_file_location("fresh_qli_driver", driver_path)
    if spec is None or spec.loader is None:
        raise P5QualificationError("P5_FRESH_DRIVER_UNAVAILABLE")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    establishment = driver.establish_fresh(root)
    if establishment.get("status") != "FRESH_ESTABLISHMENT_COMPLETE":
        raise P5QualificationError("P5_FRESH_ESTABLISHMENT_INCOMPLETE")
    qli = driver.orchestrate(root)
    if qli.get("status") not in {"complete", "stage-complete"}:
        raise P5QualificationError("P5_QLI_ESTABLISHMENT_INCOMPLETE")
    result = prepare(root)
    result["fresh_establishment"] = establishment
    result["qli"] = qli
    return result


def _receipt(run_root: Path, lane: str) -> dict | None:
    rows = sorted(run_root.glob(lane + ".*.receipt.json"))
    if not rows:
        return None
    try:
        return _read_json(rows[-1], "P5_LANE_RECEIPT_INVALID")
    except P5QualificationError:
        raise


def _invoke_lane(context: dict[str, Any], run_id: str, lane: str) -> dict:
    interpreter, _ = qtc._trusted_interpreter()
    checkout = Path(context["qli_policy"]["checkout"]).resolve(strict=True)
    script = checkout / "scripts/dev/lite/dev_storage_p5_qualification_runner.py"
    if script.is_symlink() or not script.is_file() or not script.is_relative_to(checkout):
        raise P5QualificationError("P5_RUNNER_SOURCE_INVALID")
    base_env = {
        "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "POCKETLAB_QTC_CONTAINMENT_REQUIRED": "1",
        "POCKETLAB_QLI_RUN_ID": run_id,
    }
    try:
        result = egress.run_child(
            context["qli_policy"], [str(interpreter), str(script), "--lane", lane],
            cwd=checkout, deadline=time.monotonic() + 1800,
            base_env=base_env, run_id=run_id)
    except Exception as exc:
        if isinstance(exc, P5QualificationError):
            raise
        raise P5QualificationError("P5_LANE_EXECUTION_BLOCKED") from exc
    return result


def _execute(root: Path, *, resume: bool) -> dict:
    verified = authorization.verify(root)
    auth = verified["authorization"]
    context = verified["context"]
    paths = verified["context"]["paths"]
    run_root = _run_directory(paths, auth["run_id"])
    with _run_lock(run_root):
        state_path = _state_path(run_root)
        if state_path.exists():
            state = _read_json(state_path, "P5_RUN_STATE_INVALID")
            _validate_state(state, auth, context)
        else:
            if resume:
                raise P5QualificationError("P5_RUN_STATE_REQUIRED")
            state = _new_state(auth, context)
            _atomic_json(state_path, state)
        if state["status"] == "COMPLETED":
            return _result(state, reused=True)
        if state["status"] in {"FAILED", "RUNNING"} and not resume:
            raise P5QualificationError("P5_QUALIFICATION_RESUME_REQUIRED")
        state["status"] = "RUNNING"
        state["qualification_execution"] = "running"
        state["updated_at"] = _utc()
        _atomic_json(state_path, state)
        for lane in authorization.P5_LANES:
            row = next(item for item in state["lanes"] if item["name"] == lane)
            receipt = _receipt(run_root, lane)
            if row["status"] == "PASSED" and receipt and receipt.get("status") == "PASSED":
                continue
            if receipt and receipt.get("status") == "PASSED":
                row.update(status="PASSED", receipt=p.digest(receipt), reason_code=None)
                _atomic_json(state_path, state)
                continue
            row["status"] = "RUNNING"
            row["attempts"] = int(row.get("attempts", 0)) + 1
            row["reason_code"] = None
            state["updated_at"] = _utc()
            _atomic_json(state_path, state)
            try:
                _invoke_lane(context, auth["run_id"], lane)
                receipt = _receipt(run_root, lane)
                if (receipt is None or receipt.get("status") != "PASSED"
                        or receipt.get("run_id") != auth["run_id"]
                        or receipt.get("source_commit") != context["source"]["commit"]
                        or receipt.get("source_tree") != context["source"]["tree"]
                        or receipt.get("policy_digest") != context["qli_digest"]):
                    raise P5QualificationError("P5_LANE_RECEIPT_BINDING_INVALID")
                row.update(status="PASSED", receipt=p.digest(receipt), reason_code=None)
            except P5QualificationError as exc:
                row.update(status="FAILED", reason_code=str(exc))
                state["status"] = "FAILED"
                state["qualification_execution"] = "not_completed"
                state["updated_at"] = _utc()
                _atomic_json(state_path, state)
                raise
            state["updated_at"] = _utc()
            _atomic_json(state_path, state)
        state["status"] = "COMPLETED"
        state["qualification_execution"] = "completed"
        state["completed_at"] = _utc()
        state["updated_at"] = state["completed_at"]
        _atomic_json(state_path, state)
        return _result(state, reused=False)


def _result(state: dict, *, reused: bool) -> dict:
    return {
        "status": "P5_QUALIFICATION_COMPLETED_REUSED" if reused else "P5_QUALIFICATION_COMPLETED",
        "run_id": state["run_id"], "scope": authorization.SCOPE,
        "source_commit": state["source_commit"], "source_tree": state["source_tree"],
        "trusted_bundle_digest": state["trusted_bundle_digest"],
        "authorization_digest": state["authorization_digest"],
        "lanes": [{"name": row["name"], "status": row["status"],
                   "attempts": row["attempts"]} for row in state["lanes"]],
        "execution_authorization": True, "production_access": False,
        "qualification_execution": state["qualification_execution"],
        "sanitized": True,
    }


def status(root: Path = ROOT) -> dict:
    try:
        verified = authorization.verify(root)
        auth_summary = verified["summary"]
    except (authorization.P5AuthorizationError, qtc.QTCError, OSError, ValueError, TypeError, KeyError) as exc:
        auth_summary = {"status": "P5_AUTHORIZATION_BLOCKED", "reason_codes": [str(exc)]}
    try:
        context = _context(root)
        paths = _paths(context)
        run_id = auth_summary.get("run_id")
        state = None
        if isinstance(run_id, str) and RUN_ID_RE.fullmatch(run_id):
            state_path = paths["runs"] / run_id / "run-state.json"
            if state_path.exists():
                state = _read_json(state_path, "P5_RUN_STATE_INVALID")
        return {"status": "P5_QUALIFICATION_STATUS", "authorization": auth_summary,
                "run": state, "production_access": False,
                "qualification_execution": (state or {}).get("qualification_execution", "not_started"),
                "sanitized": True}
    except (P5QualificationError, authorization.P5AuthorizationError, qtc.QTCError,
            OSError, ValueError, TypeError, KeyError) as exc:
        return {"status": "P5_QUALIFICATION_BLOCKED", "reason_codes": [str(exc)],
                "authorization": auth_summary, "production_access": False,
                "qualification_execution": "not_started", "sanitized": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "fresh-prepare", "qualify", "resume", "status"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare(ROOT)
        elif args.command == "fresh-prepare":
            result = fresh_prepare(ROOT)
        elif args.command == "qualify":
            result = _execute(ROOT, resume=False)
        elif args.command == "resume":
            result = _execute(ROOT, resume=True)
        else:
            result = status(ROOT)
    except (P5QualificationError, authorization.P5AuthorizationError, qtc.QTCError,
            OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        result = {"status": "P5_QUALIFICATION_BLOCKED", "reason_codes": [str(exc)],
                  "production_access": False, "qualification_execution": "not_started",
                  "sanitized": True}
    if args.json:
        print(p.canonical(result).decode())
    else:
        print(result.get("status", "P5_QUALIFICATION_BLOCKED"))
    return 0 if result.get("status") in {
        "P5_QUALIFICATION_PREPARED", "P5_QUALIFICATION_PREPARED_REUSED",
        "P5_QUALIFICATION_COMPLETED", "P5_QUALIFICATION_COMPLETED_REUSED",
        "P5_QUALIFICATION_STATUS",
    } else 2


if __name__ == "__main__":
    raise SystemExit(main())
