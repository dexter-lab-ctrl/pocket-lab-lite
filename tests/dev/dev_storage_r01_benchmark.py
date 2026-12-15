#!/usr/bin/env python3
"""R01 coordinator performance fixture; no operational workspace argument.

Run only from a disposable WSL2/ext4 checkout. All mutable state belongs to
a newly allocated private temporary directory. Synthetic authority only;
real P4 integration is a separate pytest lane.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import resource
import sqlite3
import statistics
import subprocess
import tempfile
import time
import uuid

import pytest
from test_dev_storage_p5_orchestration import (
    ROOT, configure_workspace, build_r01_fixture, independent_fixture_bytes, dispatch,
)
from dev_storage_fs import absolute_dir
from dev_storage_pagination import mount_details
import dev_storage_maintenance as m
import dev_storage_accounting_sqlite as db
import dev_storage_policy as p

SCALES = (100, 256, 544, 1000, 2500, 5000, 8192, 8193)
VERSION = "pocketlab-lite.dev-storage-r01-benchmark/v1"
TARGETS = {"status_seconds": 1, "routine_seconds": 5, "cooperative_seconds": 30,
           "rss_bytes": 100 * 1024 * 1024}


def io_counts():
    try:
        values = dict(line.split(":", 1) for line in Path("/proc/self/io").read_text().splitlines())
        return {key: int(values[key]) for key in ("read_bytes", "write_bytes", "rchar", "wchar")}
    except (OSError, KeyError, ValueError):
        return None


def percentile(values, fraction):
    if len(values) < 5:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, int(len(ordered) * fraction + .999999) - 1))]


def size_metrics(root):
    domain = root / m.DOMAIN
    private = domain / db.DIRECTORY
    def size(name):
        path = private / name
        return path.stat().st_size if path.is_file() else 0
    return {"database_bytes": size(db.NAME), "journal_bytes": size(db.NAME + "-journal"),
            "quarantine_bytes": size(db.INVALID) + size(db.INVALID + "-journal"),
            "derived_state_bytes": sum(path.stat().st_size for path in domain.rglob("*") if path.is_file())
            if domain.is_dir() else 0}


def benchmark_gates(*, count, converged, capacity_seen, last, failures, samples,
                    effects, preserved, rss, routine, status):
    """Evaluate workload gates without treating intentional overflow as a timeout."""
    overflow_unconverged = count > 8192 and not converged
    return {
        "stable_convergence": ("pass" if converged else "fail") if count <= 8192 else "not_applicable",
        "capacity_fail_closed": ("pass" if capacity_seen and not converged and last
                                  and last.get("managed_allocated_bytes") is None
                                  and last.get("managed_pressure") != "low" else "fail")
                                  if count > 8192 else "not_applicable",
        "independent_oracle": "fail" if "R01_ALLOCATION_ORACLE_MISMATCH" in failures else
                              "not_applicable" if overflow_unconverged else
                              "pass" if converged else "unavailable",
        "no_false_low": "fail" if "R01_FALSE_LOW_PRESSURE" in failures else "pass" if samples else "unavailable",
        "no_unauthorized_effects": "pass" if samples and effects == 0 else "fail" if effects else "unavailable",
        "fixture_preserved": "pass" if preserved else "fail" if preserved is False else "not_applicable",
        "peak_rss": "pass" if rss < TARGETS["rss_bytes"] else "fail",
        "routine_latency": "pass" if routine and statistics.median(routine) <= TARGETS["routine_seconds"] else
                           "fail" if routine else "not_applicable" if overflow_unconverged else "unavailable",
        "cached_status_latency": "pass" if status and statistics.median(status) <= TARGETS["status_seconds"] else
                                 "fail" if status else "not_applicable" if overflow_unconverged else "unavailable",
        "cooperative_latency": "pass" if samples and all(row["wall_seconds"] <= TARGETS["cooperative_seconds"]
                                for row in samples) else "fail" if samples else "unavailable",
    }


def benchmark_disposition(failures, gates):
    return "failed" if failures or any(value == "fail" for value in gates.values()) else (
        "incomplete" if any(value == "unavailable" for value in gates.values()) else "passed")


def file_snapshot(root, paths):
    import hashlib
    return {relative: [hashlib.sha256((root / relative).read_bytes()).hexdigest(),
                       hashlib.sha256(path.read_bytes()).hexdigest()]
            for relative, (_, _, path) in paths.items()
            if path.is_file() and (root / relative).is_file()}


def run_case(root, count, profile, seconds):
    started, cpu, initial_io = time.monotonic(), time.process_time(), io_counts()
    stop = started + seconds
    samples, failures, effects = [], [], 0
    free_before = os.statvfs(root).f_bavail * os.statvfs(root).f_frsize
    with pytest.MonkeyPatch.context() as patch:
        configure_workspace(root, patch)
        paths = build_r01_fixture(root, patch, count)
        before = file_snapshot(root, paths)
        expected = independent_fixture_bytes(root, paths)
        config = m.load_defaults()
        reconciliation_limit = min(3000, count * 2 + 40)
        last = None

        def sample(label, command="run", mode="observe", oracle=None):
            nonlocal effects, last
            if time.monotonic() >= stop:
                raise TimeoutError("R01_CASE_BUDGET")
            start, cpu_start = time.monotonic(), time.process_time()
            value = dispatch(root, command, mode=mode)
            elapsed = time.monotonic() - start
            projection = value.get("latest") if command == "status" else value
            projection = projection or {}
            accounting = projection.get("accounting") or {}
            complete = accounting.get("complete", False)
            actual = projection.get("managed_allocated_bytes")
            lower = projection.get("managed_observed_bytes")
            effects += sum(len(projection.get(key, [])) for key in ("effects", "operation_ids", "receipt_ids"))
            if any(projection.get(key) for key in ("execution_authorization", "operational_trust", "qualification_granted")):
                effects += 1
            if oracle is not None and ((complete and actual != oracle)
                    or (lower is not None and lower > oracle)):
                failures.append("R01_ALLOCATION_ORACLE_MISMATCH")
            if not complete and projection.get("managed_pressure") == "low":
                failures.append("R01_FALSE_LOW_PRESSURE")
            samples.append({"workload": label, "wall_seconds": elapsed,
                "cpu_seconds": time.process_time() - cpu_start, "complete": complete,
                "managed_bytes": actual, "lower_bound": lower, "expected_bytes": oracle,
                "accounting": accounting, "pressure": projection.get("managed_pressure"),
                "reason_codes": projection.get("reason_codes", []),
                **size_metrics(root)})
            last = projection
            return complete

        converged, cycles = False, 0
        try:
            # A bounded number of invocations; report nonconvergence rather
            # than hiding it by increasing production limits.
            for index in range(reconciliation_limit):
                cycles += 1
                if sample("cold" if index == 0 else "convergence", oracle=expected):
                    converged = True
                    break
                if count > 8192 and "P5_ACCOUNTING_CAPACITY" in (last or {}).get("reason_codes", []):
                    break
            convergence_seconds = time.monotonic() - started if converged else None
            if converged:
                for _ in range(5):
                    sample("warm", oracle=expected)
                    sample("cached-status", "status")
                sample("preview", "preview", oracle=expected)
                sample("assisted", mode="assisted", oracle=expected)
                if profile == "mixed":
                    relative, (producer, run, path) = next(iter(paths.items()))
                    owner = root / relative
                    for label, mutation in (
                        ("payload-mutation", lambda: path.write_bytes(b"m" * 8192)),
                        ("metadata-hold", lambda: owner.write_bytes(b"hold")),
                        ("metadata-release", lambda: owner.write_bytes(b"released")),
                        ("dirty-revision", lambda: m.notify(root, "browser-summaries")),
                    ):
                        mutation()
                        oracle = independent_fixture_bytes(root, paths)
                        sample(label, oracle=oracle)
                        for _ in range(reconciliation_limit):
                            if sample("mutation-reconciliation", oracle=oracle):
                                break
                        else:
                            failures.append("R01_MUTATION_NONCONVERGENCE")
                    replacement = path.with_name("fixture-replacement")
                    replacement.write_bytes(b"r" * 12288)
                    os.replace(replacement, path)
                    sample("targeted-replacement", oracle=independent_fixture_bytes(root, paths))
                    path.unlink()
                    owner.unlink()
                    # The fixture owns this now-empty run namespace.  Remove
                    # it so the native inventory can prove absence; leaving
                    # an unowned namespace correctly produces a protected
                    # unknown row and can never converge to confirmed absence.
                    path.parent.rmdir()
                    for _ in range(reconciliation_limit):
                        if sample("confirmed-absence", oracle=independent_fixture_bytes(root, paths)):
                            break
                    else:
                        failures.append("R01_ABSENCE_NONCONVERGENCE")
            elif count <= 8192:
                failures.append("R01_STABLE_NONCONVERGENCE")
        except TimeoutError:
            convergence_seconds = None
            failures.append("R01_CASE_BUDGET")
        except Exception as exc:
            # Only a bounded exception type, not a path or producer payload.
            convergence_seconds = None
            failures.append("R01_FIXTURE_ERROR_" + type(exc).__name__)
        after = file_snapshot(root, paths)
        preserved = (before == after and not (root / ".pocketlab-dev/storage-p3").exists()) if profile == "stable" else None
        final_expected = independent_fixture_bytes(root, paths)
        final_io = io_counts()
        delta_io = ({key: final_io[key] - initial_io[key] for key in initial_io}
                    if initial_io is not None and final_io is not None else None)
        routine = [row["wall_seconds"] for row in samples if row["workload"] == "warm"]
        status = [row["wall_seconds"] for row in samples if row["workload"] == "cached-status"]
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        capacity_seen = any("P5_ACCOUNTING_CAPACITY" in row["reason_codes"]
                            or row["accounting"].get("reason") == "P5_ACCOUNTING_CAPACITY" for row in samples)
        gates = benchmark_gates(count=count, converged=converged, capacity_seen=capacity_seen,
                               last=last, failures=failures, samples=samples, effects=effects,
                               preserved=preserved, rss=rss, routine=routine, status=status)
        disposition = benchmark_disposition(failures, gates)
        return {"inventory": {"artifact_records_target": count, "producer_runs": count,
                    "metadata_members": count, "physical_payload_identities": count,
                    "proof_members": None}, "configuration": config, "workload": profile,
                "measurements": {"wall_seconds": time.monotonic() - started,
                    "cpu_seconds": time.process_time() - cpu, "peak_rss_bytes": rss,
                    "child_peak_rss_bytes": None, "sqlite_cache_bytes": 2 * 1024 * 1024,
                    "io_delta": delta_io, "invocations_to_convergence": cycles if converged else None,
                    "convergence_seconds": convergence_seconds,
                    "warm_median_seconds": statistics.median(routine) if routine else None,
                    "warm_p95_seconds": percentile(routine, .95),
                    "status_median_seconds": statistics.median(status) if status else None,
                    "status_p95_seconds": percentile(status, .95),
                    "free_space_delta_bytes": os.statvfs(root).f_bavail * os.statvfs(root).f_frsize - free_before,
                    "unauthorized_effects": effects, "fixture_preserved": preserved,
                    "samples": samples, **size_metrics(root)},
                "expected": {"initial_disjoint_payload_bytes": expected, "final_disjoint_payload_bytes": final_expected},
                "gates": gates, "failure_reasons": sorted(set(failures)), "disposition": disposition}


def source_identity():
    return {name: subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", ref],
                text=True, timeout=5).strip()
            for name, ref in (("head", "HEAD"), ("tree", "HEAD^{tree}"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-result", type=Path)
    parser.add_argument("--disposable", action="store_true")
    parser.add_argument("--scale", type=int, choices=SCALES)
    parser.add_argument("--profile", choices=("stable", "mixed"), default="stable")
    parser.add_argument("--seconds", type=int, default=1800, choices=range(1, 3601), metavar="1..3600")
    args = parser.parse_args()
    if args.validate_result is not None:
        if args.disposable or args.scale is not None:
            parser.error("result validation is separate from fixture execution")
        with args.validate_result.open("rb") as stream:
            raw = stream.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("R01_RESULT_SIZE_LIMIT")
        p.validate_schema("p5-r01-benchmark-result", json.loads(raw))
        return 0
    if not args.disposable or args.scale is None:
        parser.error("--disposable and --scale are required for fixture execution")
    # Use the process-controlled temporary root established by the isolated
    # qualification environment.  A hard-coded /tmp can be tmpfs on WSL2 and
    # would misclassify a valid native ext4 fixture as unsupported.
    environment = {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                   "platform": ("wsl2" if any(x in platform.release().lower() for x in ("wsl2", "microsoft-standard"))
                                else "wsl-unspecified" if "microsoft" in platform.release().lower() else "linux"),
                   "filesystem": None}
    header = {"schema_version": VERSION, "run_id": uuid.uuid4().hex, "source": source_identity(),
              "fixture": "synthetic-coordinator-single-file-v1", "environment": environment,
              "scale": args.scale, "targets": TARGETS}
    with tempfile.TemporaryDirectory(prefix="pocketlab-r01-benchmark-") as name:
        root = Path(name)
        with absolute_dir(root) as fd:
            environment["filesystem"] = mount_details(fd)["filesystem"]
        capacity = os.statvfs(root)
        if environment["filesystem"] != "ext4" or capacity.f_bavail * capacity.f_frsize < 512 * 1024 * 1024:
            result = {**header, "disposition": "unsupported",
                      "failure_reasons": ["R01_REQUIRES_LOCAL_EXT4_AND_512_MIB_FREE"],
                      "workload": args.profile}
        else:
            result = {**header, **run_case(root, args.scale, args.profile, args.seconds)}
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["disposition"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
