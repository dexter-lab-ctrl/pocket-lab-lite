"""Read-only lane observations. A reported result is never a grant."""
from __future__ import annotations

from datetime import datetime, timezone
import importlib.metadata
from itertools import islice
import json
import os
import platform
import re
import shutil
import sys
import time

import yaml

from assurance_catalog import CONTROLLER, DOCS, PREFIX, ROOT, catalog, registry
from assurance_source import DIGEST, ERRORS, SHA, digest, read, version, workspace

RUNS = ".pocketlab-dev/qualification-runs"
MANIFEST = "qualification-run.json"
READ_ERRORS = ERRORS + (yaml.YAMLError, NotImplementedError)
REMEDY = {
    "SOURCE": "Use a clean checkout at the exact candidate and an available local base.",
    "ROUTE": "Reconcile the route with the flattened Taskfiles.",
    "TOOL": "Review the lane toolchain and environment before using its task.",
    "TARGET": "Confirm target and profile with the existing execution owner.",
    "CAPACITY": "Review current filesystem and backing reserves. Never assume reclamation.",
    "EVIDENCE": "Review retained manifests and incomplete claims before proceeding.",
    "POSTURE": "Use an isolated developer shell. Review default-off switches.",
}


def counts(root):
    try:
        return {k: len(v) for k, v in registry(root).items()}
    except READ_ERRORS:
        return {}


def posture():
    raw = os.environ.get("POCKETLAB_ENVIRONMENT", "").strip().lower() or "development"
    kind = ("production" if raw in ("production", "prod", "release") else
            raw if raw in ("development", "qualification", "test", "dev") else "unknown")
    def flag(key):
        return os.getenv("POCKETLAB_" + key, "").strip().lower() in ("1", "true", "yes", "on")
    return dict(environment=kind, harness=flag("HARNESS_ENABLED"),
                owner=flag("QUALIFICATION_OWNER"), destructive=flag("HARNESS_DESTRUCTIVE"),
                principal="UNVALIDATED", server="UNOBSERVED")


def tool(root, name):
    if name == "python":
        return "VERIFIED", platform.python_version()
    if name == "venv":
        return ("VERIFIED" if sys.prefix != sys.base_prefix else "BLOCKED"), None
    if name == "authority":
        return "DEFERRED", None
    if name == "registry":
        return ("VERIFIED" if counts(root) else "UNKNOWN"), None
    if name == "fonts":
        return ("UNVALIDATED" if shutil.which("fc-list") else "UNKNOWN"), None
    if name == "browser":
        return ("UNVALIDATED" if any(shutil.which(k) for k in
                ("chromium", "chromium-browser", "google-chrome")) else "UNKNOWN"), None
    if name in ("pytest", "schemathesis"):
        try:
            value = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return "BLOCKED", None
    elif name in ("playwright", "vitest"):
        package = "@playwright/test" if name == "playwright" else name
        try:
            value = json.loads(read(root, "node_modules/" + package + "/package.json", 65536))["version"]
        except READ_ERRORS:
            return "BLOCKED", None
    else:
        if not shutil.which(name):
            return "BLOCKED", None
        value = version(root, name)
    return "VERIFIED", value if re.fullmatch(r"\d+(\.\d+){1,4}", str(value)) else None


def capacity(root, producer=None):
    """Observe defaults only. No destination/NAS lookup, setup, schedule or producer calls."""
    result = dict(producer=producer, status="UNKNOWN", boundaries=[], peak_bytes=None,
                  peak_inodes=None, reasons=[], accounting="UNKNOWN", reservation="unknown",
                  physical="UNKNOWN", execution_authorization=False)
    try:
        import storage_productivity as storage
        import dev_storage_capacity as cap
        from dev_storage_observation import budget
        from dev_storage_planning import now_utc
        with budget(time.monotonic() + 12):
            if producer:
                report = storage.preflight(root, producer)
                for key in ("peak_bytes", "peak_inodes", "boundaries"):
                    result[key] = report[key]
                result["reservation"] = report.get("reservation_state", "unknown")
                result["reasons"] = sorted({f["code"] for f in report["findings"]
                                             if f["state"] != "healthy"})
                result["status"] = {"proceed": "VERIFIED", "blocked": "BLOCKED",
                                    "proceed_with_warning": "PARTIAL"}.get(report["status"], "UNKNOWN")
                kind = cap.platform_kind()
                if kind == "wsl2":
                    result["physical"] = ("VERIFIED" if any(b["boundary"] == "physical"
                                          for b in result["boundaries"]) else "UNKNOWN")
                elif kind == "linux":
                    result["physical"] = "NOT_APPLICABLE"
                if result["physical"] == "UNKNOWN" and result["status"] != "BLOCKED":
                    result["status"] = "UNKNOWN"
            else:
                raw = cap.workspace_observation(root, now_utc())
                result["physical"] = raw["physical_host_status"].upper()
                for name in ("source", "guest", "physical_host"):
                    row = raw.get(name)
                    if row:
                        result["boundaries"].append(dict(boundary=name, free_bytes=row.get("free_bytes"),
                                                         free_inodes=row.get("inode_free")))
                result["status"] = "UNVALIDATED" if raw["complete"] else "UNKNOWN"
            items = []
            storage.accounting_rows(root, items)
            result["accounting"] = "CURRENT" if any(
                f["scope"] == "Managed accounting" and f["state"] == "healthy" for f in items
            ) else "INCOMPLETE"
            if any(f["state"] in ("blocked", "recovery_required") for f in items):
                result.update(status="BLOCKED", reservation="active")
    except READ_ERRORS:
        result["reasons"].append("OBSERVATION_INCOMPLETE")
    return result


def summary(row, key, head, root=ROOT):
    if (row["schema"] != "pocketlab.coordinated-runtime-qualification/v2" or row["run_id"] != key
            or not SHA.fullmatch(row["candidate_sha"]) or row["production_execution"] is not False):
        raise ValueError("RECEIPT_UNKNOWN")
    outcome = row["status"]
    if outcome not in {"PASS", "FAIL", "BLOCKED", "PARTIAL", "RUNNING", "PREPARED", "AWAITING_OPERATOR"}:
        outcome = "UNKNOWN"
    state = "UNVALIDATED"
    if row.get("p5_r03") and row.get("phase") != "cleaned":
        from dev_storage_controller_recovery import ControllerOwner
        if ControllerOwner(root).snapshot(row) != row:
            raise ValueError("CHANGED")
        state = "LEASE_READBACK"
    proof = row.get("assurance", {})
    contract = proof.get("contract_id")
    if contract is not None and not DIGEST.fullmatch(contract):
        raise ValueError("CONTRACT_UNKNOWN")
    packages = proof.get("packages", {})
    linked = {}
    for label in ("baseline_pwa", "candidate_pwa", "baseline_artifact", "candidate_artifact"):
        if label in packages and DIGEST.fullmatch(packages[label]):
            linked[label] = packages[label]
    return dict(run_id=key, candidate=row["candidate_sha"], reported=outcome, packages=linked,
                freshness=("UNKNOWN" if not head else "CURRENT" if head == row["candidate_sha"] else "STALE"),
                observation=state, contract_id=contract, receipt_digest=digest(row),
                cleaned=row.get("phase") == "cleaned" and (row.get("cleanup") or {}).get("status") == "PASS",
                reference=f"qualification-runs/{key}/{MANIFEST}")


def history(root, head, limit=8):
    """One bounded window. Never follow a run alias or infer successful cleanup."""
    runs, incomplete = [], False
    if os.name != "posix":
        return {"records": [], "state": "UNAVAILABLE"}
    try:
        from dev_storage_fs import absolute_dir, relative_dir, require_private
        from dev_storage_receipts import read_bounded
        with absolute_dir(root) as repo, relative_dir(repo, RUNS) as parent:
            with os.scandir(parent) as entries:
                window = list(islice(entries, 65))
            incomplete = len(window) > 64
            keys = []
            for entry in window[:64]:
                if re.fullmatch("[0-9a-f]{24}", entry.name) and entry.is_dir(follow_symlinks=False):
                    keys.append((entry.stat(follow_symlinks=False).st_mtime_ns, entry.name))
            for _, key in sorted(keys, reverse=True)[:limit]:
                try:
                    with relative_dir(parent, key) as run:
                        require_private(run)
                        raw = read_bounded(run, MANIFEST, 512 * 1024, private=True)
                        from dev_storage_policy import decode
                        runs.append(summary(decode(raw), key, head, root))
                except READ_ERRORS:
                    incomplete = True
    except FileNotFoundError:
        return {"records": [], "state": "UNINITIALIZED"}
    except READ_ERRORS:
        incomplete = True
    return {"records": runs, "state": "PARTIAL" if incomplete else "OBSERVED" if runs else "EMPTY"}


def doctor(root, lane, source, *, probe=tool, observe=capacity):
    rows, _ = catalog(root)
    selected = next(row for row in rows if row["id"] == lane)
    facts = []
    def check(key, group, state, origin, mandatory=True, value=None):
        facts.append(dict(id=key, status=state, applicable=state != "NOT_APPLICABLE",
                          mandatory=mandatory, origin=origin, version=value,
                          reason=group + "_" + state, remedy=REMEDY[group],
                          next_task="lite:dev:storage:doctor" if group == "CAPACITY" else PREFIX + ":help"))

    clean = (source["checkout"] == "MATCH" and source["workspace_state"] == "CLEAN")
    check("candidate", "SOURCE", "VERIFIED" if clean else "BLOCKED", "local-git")
    check("base", "SOURCE", "VERIFIED" if source["base_commit"] else "UNKNOWN", "local-git",
          lane == "controller")
    check("route", "ROUTE", "VERIFIED" if selected["registered"] else "BLOCKED", "taskfiles")
    local = posture()
    check("local-environment", "POSTURE",
          "BLOCKED" if local["environment"] in ("production", "unknown") or local["destructive"]
          else "VERIFIED", "local-switches")
    for name in selected["requires"]:
        status, value = probe(root, name)
        check(name, "TARGET" if name == "authority" else "TOOL", status, "local-capability", True, value)
    if lane == "controller":
        check("contract-profile", "POSTURE", "BLOCKED" if local["owner"] or local["harness"]
              else "VERIFIED", "local-switches")
        fixtures = ("node_modules/.package-lock.json", "scripts/dev/lite/qualification_pm2.py",
                    "scripts/dev/lite/qualification_trust_bootstrap.py")
        check("fixture-inputs", "TOOL", "VERIFIED" if all(
            (root / p).is_file() and not (root / p).is_symlink() for p in fixtures)
            else "BLOCKED", "local-metadata")
    physical = selected["scope"] == "physical"
    if physical:
        check("adb", "TOOL", "UNVALIDATED" if shutil.which("adb") else "DEFERRED", "optional-path", False)
    check("device", "TARGET", "DEFERRED" if physical else "NOT_APPLICABLE",
          "no-device-probe", physical)
    cap = observe(root, selected["producer"])
    check("storage", "CAPACITY", cap["status"], "storage-preflight", bool(selected["producer"]))
    check("accounting", "CAPACITY", "VERIFIED" if cap["accounting"] == "CURRENT" else "UNKNOWN",
          "cached-observe", False)
    recent = history(root, source["candidate_commit"], 1) if lane == "controller" else None
    if recent:
        check("history", "EVIDENCE", "UNKNOWN" if recent["state"] == "PARTIAL" else "UNVALIDATED",
              "retained-manifest", False)
    failed = {f["status"] for f in facts if f["mandatory"] and f["status"] != "VERIFIED"}
    return dict(schema_version="assurance-doctor/v1", lane=lane, source=source, posture=local,
                readiness="BLOCKED" if "BLOCKED" in failed else "PARTIAL" if failed else "OBSERVED",
                observed_at=datetime.now(timezone.utc).isoformat(), checks=facts, capacity=cap, recent=recent,
                task=selected["task"], scope=selected["scope"], guide=DOCS, execution_authorization=False)
