#!/usr/bin/env python3
"""Fixed P5 qualification lane executed by the protected containment launcher.

The caller can select only one source-owned lane name.  Test paths, Python
flags, environment and the output receipt location are all fixed here; this
file is not a general shell or task runner.
"""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from datetime import datetime, timezone

import dev_storage_policy as p
from dev_storage_r01_live_policy import load as load_qli, require_complete_qli_policy
import qualification_p5_authorization as p5


ROOT = Path(__file__).resolve().parents[3]


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _run_root() -> tuple[dict, Path]:
    policy, digest = load_qli()
    require_complete_qli_policy(policy)
    run_id = os.environ.get("POCKETLAB_QLI_RUN_ID", "")
    if not p5.RUN_ID_RE.fullmatch(run_id):
        raise ValueError("P5_RUN_ID_INVALID")
    evidence = Path(policy["evidence_root"])
    run_root = evidence / "p5-qualification" / "runs" / run_id
    if (run_root.is_symlink() or not run_root.is_dir()):
        raise ValueError("P5_RUN_DIRECTORY_INVALID")
    info = run_root.lstat()
    if (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077
            or info.st_nlink < 2):
        raise ValueError("P5_RUN_DIRECTORY_CUSTODY_INVALID")
    return {"policy": policy, "digest": digest, "run_id": run_id}, run_root


def _latest_receipt(run_root: Path, lane: str) -> Path | None:
    candidates = sorted(run_root.glob(lane + ".*.receipt.json"))
    return candidates[-1] if candidates else None


def _write_receipt(run_root: Path, lane: str, value: dict) -> None:
    current = _latest_receipt(run_root, lane)
    attempt = 1
    if current is not None:
        match = re.search(r"\.(\d+)\.receipt\.json$", current.name)
        if match:
            attempt = int(match.group(1)) + 1
    path = run_root / f"{lane}.{attempt}.receipt.json"
    descriptor, temporary = tempfile.mkstemp(prefix=".p5-receipt-", dir=str(run_root))
    temporary_path = Path(temporary)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(p.canonical({**value, "attempt": attempt}) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        directory_fd = os.open(run_root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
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


def run_lane(lane: str) -> int:
    if lane not in p5.P5_LANES:
        raise ValueError("P5_LANE_NOT_SUPPORTED")
    context, run_root = _run_root()
    existing = _latest_receipt(run_root, lane)
    if existing is not None:
        value = p.load_json(existing)
        if (value.get("status") == "PASSED"
                and value.get("source_commit") == context["policy"]["source_head"]
                and value.get("source_tree") == context["policy"]["source_tree"]
                and value.get("policy_digest") == context["digest"]
                and value.get("run_id") == context["run_id"]):
            return 0
    output = io.StringIO()
    status = "FAILED"
    exit_code = 2
    error_code = None
    try:
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        os.environ["POCKETLAB_P5_QUALIFICATION_RUN_ID"] = context["run_id"]
        import pytest
        files = [str(ROOT / relative) for relative in p5.P5_LANE_FILES[lane]]
        with redirect_stdout(output), redirect_stderr(output):
            exit_code = int(pytest.main(["-q", *files]))
        if exit_code == 0:
            status = "PASSED"
        else:
            error_code = "P5_LANE_FAILED"
    except (BaseException,) as exc:
        error_code = "P5_LANE_EXCEPTION"
        output.write(type(exc).__name__)
    raw_output = output.getvalue().encode("utf-8", "replace")
    receipt = {
        "schema_version": "pocketlab-lite.p5-qualification-lane-receipt/v1",
        "lane": lane,
        "run_id": context["run_id"],
        "source_commit": context["policy"]["source_head"],
        "source_tree": context["policy"]["source_tree"],
        "policy_digest": context["digest"],
        "test_files": list(p5.P5_LANE_FILES[lane]),
        "status": status,
        "pytest_exit_code": exit_code,
        "output_digest": hashlib.sha256(raw_output).hexdigest(),
        "error_code": error_code,
        "observed_at": _utc(),
        "production_access": False,
        "qualification_execution": "completed" if status == "PASSED" else "not_completed",
        "sanitized": True,
    }
    _write_receipt(run_root, lane, receipt)
    return 0 if status == "PASSED" else 2


def main(argv: list[str] | None = None) -> int:
    values = list(sys.argv[1:] if argv is None else argv)
    if len(values) != 2 or values[0] != "--lane":
        print("P5_LANE_ARGUMENTS_INVALID", file=sys.stderr)
        return 2
    try:
        return run_lane(values[1])
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(str(exc) or "P5_LANE_BLOCKED", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
