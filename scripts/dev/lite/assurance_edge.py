"""Role and capability projections. A retained report never grants device access."""
from __future__ import annotations

import os
import platform

from assurance_catalog import catalog
from assurance_doctor import doctor
from assurance_performance import FORMATS, load, compare
from assurance_plan import schema
from assurance_source import workspace
from assurance_trace import require

COMMANDS = ("edge:matrix", "edge:preflight", "performance:summary", "performance:compare",
            "performance:reproduce")
# Evidence class, catalog owner, role, scope, explicit limit.
MATRIX = (
    ("hosted-source", "full", "collector", "Hosted checkout and source fixtures", "No device proof"),
    ("hosted-mock", "mocked", "renderer", "Hosted mocked browser", "No live latency"),
    ("hosted-live", "ui-qualified", "renderer", "Hosted browser report", "No deployment inference"),
    ("mock-browser", "mocked", "renderer", "Local mocked interaction", "No backend timing"),
    ("live-browser", "ui-qualified", "renderer", "Qualified browser interaction", "No physical equivalence"),
    ("browser-tests", "mocked", "renderer", "Per-attempt browser result", "No frame gate inference"),
    ("controller", "controller", "controller", "Coordinated disposable run", "Prepare cannot prove cutover"),
    ("isolated", "isolated", "server", "Isolated service scenarios", "No physical inference"),
    ("wsl2", "controller", "controller", "Guest workspace", "Independent backing reserve required"),
    ("linux", "backend", "controller", "Native local toolchain", "No Android parity"),
    ("windows", "backend", "controller", "Native tool subset", "POSIX custody unavailable"),
    ("macos", "backend", "controller", "Future platform", "Unavailable in current qualification"),
    ("android-browser", "android-browser", "renderer", "Physical Chrome baseline", "No Termux host proof"),
    ("android-pair", "android-pair", "server", "Disposable Android server", "Exact artifact only"),
    ("android-pair", "android-pair", "secondary", "Disposable secondary", "Selected route only"),
    ("termux", "physical", "server", "Android smoke", "Independent Owner admission"),
)
LIMITS = ("R01 incomplete accounting stays unknown", "R02 reserve full peak",
          "R03 preserve interrupted claims for original owner", "R04 shared claims require coordination",
          "No projected reclaim, external destination or admission assumed")


def host():
    system = platform.system()
    if system == "Linux" and any(v in platform.release().lower() for v in ("microsoft", "wsl")):
        return "wsl2"
    return {"Linux": "linux", "Windows": "windows", "Darwin": "macos"}.get(system, "unsupported")


def matrix(rows, observation):
    env = host()
    lookup = {r["id"]: r for r in rows}
    result = []
    for key, lane, role, scope, limit in MATRIX:
        item = lookup[lane]
        local = key == env or (key == "hosted-source" and os.environ.get("GITHUB_ACTIONS") == "true")
        seen = bool(observation and observation["context"]["lane"] == key)
        if seen and key == "android-pair":
            seen = role.upper() + "_PHONE_UNOBSERVED" not in observation["missing"]
        result.append(dict(id=key, lane=lane, role=role, scope=scope, limit=limit, local=local,
                           configured=item["registered"], observed=seen, authorized=None, qualified=None,
                           available="HOST_DETECTED" if local else "UNKNOWN", owner=item["task"],
                           needs=list(item["requires"]), reason="RETAINED_ONLY" if seen else
                           "SEPARATE_AUTHORITY" if "authority" in item["requires"] else "NO_SELECTED_EVIDENCE"))
    return result


def concerns(cap, env):
    issues = list(cap["reasons"])
    if cap["accounting"] != "CURRENT":
        issues.append("ACCOUNTING_INCOMPLETE")
    if cap["reservation"] != "none":
        issues.append("CLAIM_ACTIVE_OR_UNKNOWN")
    if cap["status"] != "VERIFIED" or cap["peak_bytes"] is None or cap["peak_inodes"] is None:
        issues.append("FULL_PEAK_UNPROVEN")
    if env == "wsl2" and (cap["physical"] != "VERIFIED" or not any(
            b["boundary"] in ("physical", "physical_host") and b.get("free_bytes") is not None
            for b in cap["boundaries"])):
        issues.append("BACKING_VOLUME_UNPROVEN")
    return sorted(set(issues))


def view(root, args, command):
    require(args.report in FORMATS)
    rows, _ = catalog(root)
    observed = load(root, args.report, args.run, args.case) if args.run else None
    prior = comparison = preflight = None
    if observed:
        schema(root, "performance", observed)
    if command == "performance:compare" and observed:
        if args.baseline_run:
            prior = load(root, args.report, args.baseline_run, args.case)
            schema(root, "performance", prior)
        comparison = compare(observed, prior, args.compare_source)
    capabilities = matrix(rows, observed)
    lane = args.lane or "controller"
    if observed:
        lane = next(r["lane"] for r in capabilities if r["id"] == observed["context"]["lane"])
        if args.report == "playwright" and observed["context"]["topology"] != "mocked":
            lane = "ui-qualified"
        require(not args.lane or lane == args.lane)
    require(lane in {r["lane"] for r in capabilities})
    owner = next(r for r in rows if r["id"] == lane)
    limitations = []
    if command == "edge:preflight":
        preflight = doctor(root, lane, workspace(root, args.candidate, args.base))
        schema(root, "doctor", preflight)
        limitations = concerns(preflight["capacity"], host())
        if observed and observed["commit"] != preflight["source"]["candidate_commit"]:
            limitations.append("CANDIDATE_MISMATCH")
    if "authority" in owner["requires"]:
        limitations.append("EXACT_OWNER_AND_TARGET_REQUIRED")
    guidance = ("Select --report and --run from retained evidence. No connection or replay."
                if not observed and command.startswith("performance:") else
                "Compare only the same workload and conditions. Confirm custody, target and admission separately.")
    arch = platform.machine().lower()
    report = dict(schema_version="assurance-edge/v1", command=command, host=host(),
                  architecture=arch if arch in ("x86_64", "amd64", "arm64", "aarch64", "armv7l") else "unknown",
                  matrix=capabilities, limits=list(LIMITS), concerns=limitations,
                  sample=observed, baseline=prior, comparison=comparison, preflight=preflight, guidance=guidance,
                  reproduction=dict(lane=lane, registered=owner["registered"], owner=owner["task"],
                                    prerequisites=list(owner["requires"]), dispatch=False,
                                    next_task="task lite:dev:assurance:doctor -- --lane " + lane),
                  execution_authorization=False)
    schema(root, "edge", report)
    return report


def render(view, report, tone):
    view.line(report["guidance"], "info")
    view.line("Collector | " + report["host"] + " / " + report["architecture"])
    if report["command"] == "edge:matrix":
        for item in report["matrix"]:
            view.field(item["id"] + " / " + item["role"], item["reason"])
            view.line(item["scope"] + " | " + item["limit"])
    if report["preflight"]:
        check = report["preflight"]
        view.field("Doctor", check["readiness"], tone(check["readiness"]))
        cap = check["capacity"]
        view.line(f'Storage {cap["status"]} | physical {cap["physical"]} | claims {cap["reservation"]}')
        for boundary in cap["boundaries"]:
            view.line(f'{boundary["boundary"]} | {boundary.get("free_bytes")} bytes free')
        for item in report["limits"]:
            view.line(item)
    for item in report["concerns"]:
        view.line(item, "warn")
    for field in ("sample", "baseline"):
        row = report[field]
        if row:
            view.field(field + " / " + row["context"]["lane"], row["status"], tone(row["status"]))
            view.line(f'Commit {row["commit"]} | receipt {row["receipt"]}')
            view.line(f'Gate {row["gate"]} | React {row["react_gate"]} | native {row["classification"]}')
            for m in row["metrics"]:
                view.line(f'{m["role"] or ""} {m["id"]} | {m["value"] if m["value"] is not None else "unknown"} '
                          f'{m["unit"]} | n={m["samples"]}')
            if row["missing"]:
                view.line(", ".join(row["missing"]), "warn")
    comparison = report["comparison"]
    if comparison:
        view.field("Comparison", comparison["disposition"], tone(comparison["disposition"]))
        view.line(", ".join(comparison["reasons"]), "warn")
        for change in comparison["changes"]:
            view.line(f'{change["metric"]} | {change["delta"]:+.4g} {change["unit"]}')
    recipe = report["reproduction"]
    view.line(recipe["next_task"], "info")
    view.line("Existing owner | " + recipe["owner"] + " | needs " + ", ".join(recipe["prerequisites"]))
    view.line("Advisory only. No device access, dispatch or waiver.", "warn")
