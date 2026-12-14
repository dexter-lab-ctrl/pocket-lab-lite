"""P5 capacity preflight seam for real developer producer entry points.

The existing P4 Standard reservation journal is qualification-bound, not a
workspace-wide operational reservation authority. Explicit P5-required
producer admission fails closed until that authority is reconciled. Existing
producer/qualification lanes retain their own admission and cleanup semantics.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

import dev_storage_policy as p
import dev_storage_capacity as capacity
from dev_storage_accounting_enforcement import standard_admission
from dev_storage_planning import now_utc
from dev_storage_adapters import LocalObservation
from dev_storage_fs import absolute_dir, relative_dir

PRODUCERS = frozenset({
    "docs", "browser", "qualification-controller", "coordinated-runtime",
    "release-dry-run", "source-package", "cache-generation",
})


def boundary_decision(boundary, *, peak_bytes, peak_inodes, reserve_bytes,
                      reserve_inodes, outstanding_bytes, outstanding_inodes):
    """Use the P4 application reservation formula for independently bound inputs.

    This pure decision is not a reservation. Outstanding amounts must be the
    *unconsumed* amount on this exact filesystem, not full historical peaks.
    No public CLI accepts caller-supplied reservation or capacity assertions.
    """
    values = (peak_bytes, peak_inodes, reserve_bytes, reserve_inodes,
              outstanding_bytes, outstanding_inodes)
    if any(type(x) is not int or x < 0 for x in values) or peak_bytes == 0 or peak_inodes == 0:
        return {"status": "blocked", "reason_codes": ["P5_PEAK_OR_RESERVATION_UNPROVEN"],
                "execution_authorization": False}
    try:
        result = standard_admission([boundary], required_bytes=peak_bytes,
            required_inodes=peak_inodes, protected_free_bytes=reserve_bytes,
            protected_free_inodes=reserve_inodes, outstanding_bytes=outstanding_bytes,
            outstanding_inodes=outstanding_inodes)
    except p.PolicyError:
        return {"status": "blocked", "reason_codes": ["P5_BOUNDARY_ADMISSION_BLOCKED"],
                "execution_authorization": False}
    return {"status": "proceed", "headroom_bytes": result["allocatable_bytes"] - peak_bytes,
            "headroom_inodes": result["allocatable_inodes"] - peak_inodes,
            "execution_authorization": False}


def physical_decision(policy, raw, at, *, peak_bytes, outstanding_bytes):
    """Separate physical backing decision; never add guest bytes to host bytes."""
    if raw["platform"] == "linux":
        return {"status": "proceed", "physical_host": "not_applicable", "reason_codes": []}
    row = raw.get("physical_host")
    if (raw["platform"] != "wsl2" or raw.get("physical_host_status") != "current"
            or not row or row.get("confidence") != "verified"
            or row.get("measurement_status") != "current"
            or not p.fresh(row.get("observed_at"), p.instant(at), policy["evidence_max_age_seconds"])
            or any(type(x) is not int or x < 0 for x in (peak_bytes, outstanding_bytes, row.get("free_bytes")))):
        return {"status": "blocked", "reason_codes": ["P5_PHYSICAL_CAPACITY_UNPROVEN"]}
    headroom = row["free_bytes"] - peak_bytes - outstanding_bytes
    budget = policy["budgets"]
    if headroom < budget["host_emergency_bytes"]:
        return {"status": "blocked", "reason_codes": ["P5_PHYSICAL_CAPACITY_INSUFFICIENT"]}
    return {"status": "warning" if headroom < budget["host_preferred_bytes"] else "proceed",
            "reason_codes": ["P5_PHYSICAL_PREFERRED_TARGET"] if headroom < budget["host_preferred_bytes"] else []}


def preflight(root, producer, paths=()):
    """Read-only, repo-local observation; never creates a reservation or adopts a path."""
    if producer not in PRODUCERS:
        raise p.PolicyError("P5_PRODUCER_SCOPE_UNSUPPORTED")
    root = Path(root).absolute()
    policy = p.load_json(p.CONTRACT / "policy.json")
    registry = p.load_json(p.CONTRACT / "producer-registry.json")
    p.validate_policy(policy, registry)
    reason_codes = ["P5_OPERATIONAL_RESERVATION_AUTHORITY_UNAVAILABLE", "P5_PRODUCER_PEAK_UNPROVEN"]
    # Until a producer-owned exact peak contract exists, a P4 artifact size
    # limit is not a bound on npm, SBOM, staging or download working storage.
    try:
        LocalObservation(root)
        with absolute_dir(root) as fd:
            for path in paths:
                target = Path(path).absolute()
                if not target.is_relative_to(root):
                    raise p.PolicyError("P5_EXTERNAL_DESTINATION_UNPROVEN")
                relative = target.relative_to(root)
                if not relative.parts:
                    continue
                # Open existing ancestors without symlink or mount traversal.
                for n in range(1, len(relative.parts) + 1):
                    try:
                        with relative_dir(fd, "/".join(relative.parts[:n])):
                            pass
                    except FileNotFoundError:
                        break
        at = now_utc()
        raw = capacity.workspace_observation(root, at)
        physical = physical_decision(policy, raw, at, peak_bytes=None, outstanding_bytes=None)
        reason_codes.extend(physical["reason_codes"])
        source = raw.get("source")
        if not source or source.get("free_bytes") is None:
            reason_codes.append("P5_SOURCE_CAPACITY_UNPROVEN")
        elif source["free_bytes"] < policy["budgets"]["routine_reserve_bytes"]:
            reason_codes.append("P5_SOURCE_CAPACITY_INSUFFICIENT")
    except (OSError, p.PolicyError, ValueError, TypeError):
        reason_codes.append("P5_CAPACITY_SCOPE_UNPROVEN")
    return {"producer": producer, "status": "blocked",
            "reason_codes": sorted(set(reason_codes)),
            "reservation_created": False, "execution_authorization": False}


def require_if_selected(root, producer, paths=()):
    """Restrict an explicitly selected P5 admission lane before material work.

    No environment assertion creates authority. Unselected existing producer
    paths remain P4/P1A paths, not falsely reported as P5-admitted.
    """
    selected = os.environ.get("POCKETLAB_P5_PRODUCER_ADMISSION")
    if selected is None:
        return {"producer": producer, "status": "unsupported",
                "reason_codes": ["P5_PRODUCER_ADMISSION_NOT_INTEGRATED"],
                "execution_authorization": False}
    if selected != "required":
        raise p.PolicyError("P5_PRODUCER_ADMISSION_MODE_INVALID")
    result = preflight(root, producer, paths)
    if result["status"] == "blocked":
        raise p.PolicyError("P5_PRODUCER_ADMISSION_BLOCKED")
    return result


def notify_many(root, *namespaces):
    """No producer outcome depends on a P5 convenience notification."""
    try:
        # Avoid loading the coordinator on legacy runs with no P5 state.
        with absolute_dir(Path(root)) as fd, relative_dir(fd, ".pocketlab-dev/storage-p5/dirty", private=True):
            pass
        from dev_storage_maintenance import notify
        for namespace in namespaces:
            notify(root, namespace)
    except Exception:
        # Advisory only; no lifecycle state or cleanup result is changed.
        return


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("preflight", "guard", "notify-release"))
    cli.add_argument("--producer", choices=sorted(PRODUCERS), default="release-dry-run")
    args = cli.parse_args(argv)
    try:
        if args.command == "notify-release":
            notify_many(p.ROOT, "releases", "developer-packages")
            return 0
        if args.command == "guard":
            result = require_if_selected(p.ROOT, args.producer, [p.ROOT / ".pocketlab-dev/releases"])
        else:
            result = preflight(p.ROOT, args.producer, [p.ROOT / ".pocketlab-dev/releases"])
        print(p.canonical(result).decode())
        return 2 if result["status"] == "blocked" else 0
    except (OSError, p.PolicyError, ValueError, TypeError) as exc:
        from dev_storage_receipts import reason
        print(p.canonical({"status": "blocked", "reason_codes": [reason(exc)],
                           "execution_authorization": False}).decode())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
