"""Local remote-qualification readouts. No live transport or tool probes."""
from __future__ import annotations

from assurance_catalog import CONTROLLER, catalog
from assurance_controls import definitions
from assurance_doctor import capacity, doctor
from assurance_edge import host, matrix
from assurance_plan import INVALID, build
from assurance_remote import PERSPECTIVES, REASONS, intent, perspective, resource_gaps
from assurance_remote_cases import PACKS, coverage, progression
from assurance_remote_evidence import device, products, security
from assurance_source import workspace
from assurance_trace import require

COMMANDS = ("remote:doctor", "remote:plan", "remote:status", "remote:report")


def view(root, args, command):
    require(command in COMMANDS)
    reg = definitions(root)
    plan = build(root, args.base, args.candidate, "qualification") if command == "remote:plan" else None
    source = plan["source"] if plan else workspace(root, args.candidate, args.base)
    platform = host()
    rows, _ = catalog(root)
    local = doctor(root, "remote-review", source) if command == "remote:doctor" else None
    cap = capacity(root, CONTROLLER)
    gaps = resource_gaps(cap, platform)
    if (not source["candidate_commit"] or not source["candidate_tree"] or not source["base_commit"]
            or source["workspace_state"] != "CLEAN" or source["checkout"] != "MATCH"
            or plan and INVALID.intersection(plan["uncertainties"])):
        gaps.append("SOURCE_UNPROVEN")
    retained_device = args.run and args.report != "security" and args.command != "console"
    cases = [] if retained_device else coverage(reg, args.suite, args.perspective, args.scenario)
    lanes, intents, tools = [], [], {}
    for key in PERSPECTIVES:
        chosen = [row for row in cases if key in row["tools"]]
        if not chosen:
            continue
        ids = [row["id"] for row in chosen]
        providers = sorted({name for row in chosen for name in row["tools"][key]})
        for name in providers:
            spec = reg["tools"][name]
            tools[name] = dict(pin=spec["version_pin"], mode=spec["execution_lane"],
                               timeout=spec["timeout_seconds"], output=spec["max_output_bytes"],
                               observed_version=None)
        p = perspective(key)
        if plan and "SOURCE_UNPROVEN" not in gaps:
            intents.append(intent(root, plan, reg, args.suite, key, ids))
        lanes.append(dict(**p, configured=any(r["task"] == p["owner"] and r["registered"] for r in rows),
                          available=None, authorized=False, admitted=False, running=None, terminal=None,
                          cleaned=None, qualified=False, scenarios=ids, tools=providers))
    gaps += ["OWNER_ONLY_DEFERRED"]
    if tools:
        gaps.append("TOOL_UNOBSERVED")
    keys = {lane["id"] for lane in lanes}
    if keys & {"S2", "S3", "S4", "S5"}:
        gaps.append("DEVICE_UNOBSERVED")
    if "S4" in keys:
        gaps.append("FIXTURE_UNAVAILABLE")
    if "S6" in keys:
        gaps.append("ISOLATION_REQUIRED")
    evidence = None
    if args.run:
        require(command in ("remote:status", "remote:report") and not args.perspective and not args.scenario)
        if args.report == "security" or args.command == "console":
            require(not args.baseline_run)
            evidence = security(root, reg, source, args.run, args.suite)
            if "RECOVERY_REQUIRED" in evidence["limitations"] or evidence["cleanup"] != "PASS":
                gaps.append("RECOVERY_REQUIRED")
        elif args.report == "pytest":
            require(not args.baseline_run)
            evidence = products(root, source, args.run)
            if evidence["cleanup"] != "PASS":
                gaps.append("RECOVERY_REQUIRED")
        else:
            evidence = device(root, source, args.report, args.run, args.baseline_run)
            if (evidence.get("recovery") or {}).get("next") == "RETAIN_INCOMPLETE":
                gaps.append("RECOVERY_REQUIRED")
        gaps.append("EVIDENCE_INCOMPLETE")
    elif command in ("remote:report", "remote:status"):
        gaps.append("EVIDENCE_INCOMPLETE")
    return dict(schema_version="assurance-remote-view/v1", command=command, host=platform,
                execution_authorization=False, connection_observed=False, source=source,
                suite=None if retained_device else args.suite, local=local, capacity=cap, matrix=matrix(rows, None),
                lanes=lanes, tools=tools, registered=len(reg["scenarios"]), selected=len(cases),
                progression=progression(reg, cases),
                cases=cases if command == "remote:plan" else None,
                controls={r["pack"]: PACKS[r["pack"]] for r in cases},
                intents=intents, evidence=evidence,
                obligations=[r["id"] for r in plan["lanes"] if r["disposition"] != "not-applicable"] if plan else [],
                uncertainties=plan["uncertainties"] if plan else [],
                reasons={code: REASONS[code] for code in gaps})


def render(view, report, details):
    src = report["source"]
    view.field("Candidate", src["candidate_commit"] or "UNKNOWN", "info")
    if report["suite"]:
        view.line(f"{report['host']} | {report['suite']} | {report['selected']} selected scenarios")
    else:
        view.line("Separate owner evidence. No suite coverage inferred.")
    view.line("Local read only. No connection attempted. Execution NOT AUTHORIZED.", "warn")
    for row in report["lanes"]:
        view.field(row["id"] + " / " + row["target"], row["route"] + " / " + row["tier"], "info")
        view.line(f"  {row['identity']} | {row['owner']} | {len(row['scenarios'])} scenarios")
        if details:
            view.line("  Compatible providers | " + (", ".join(row["tools"]) or "none attributed"))
    progress = report["progression"]
    if progress["cases"]:
        view.field("Levels", "L1 observation | L2 disposable workflow | L3 isolated recovery", "info")
        for key in sorted({k for r in progress["cases"].values() for k in r["required"]}):
            view.line(key + " requires | " + progress["prerequisites"][key], "warn")
        if details or report["selected"] == 1:
            for name, item in progress["cases"].items():
                link = item["product"]
                view.field(name, item["pack"] + " / " + "+".join(item["levels"]) + " / " +
                           "+".join(item["required"]) + " / " + item["native"], "info")
                view.line("  " + (link["path"] + "::" + link["symbol"] if link else "No product link"), "muted")
                if link:
                    view.line("  " + link["property"] + " | source only", "muted")
                view.line("  " + " / ".join(item["components"]) + " | " + item["adapter"], "muted")
                view.line("  Evidence | " + ", ".join(k + " " + v for k, v in item["owners"].items()), "muted")
                if item["expected"]:
                    view.line("  Expected only | " + " / ".join(item["expected"]), "muted")
                if item["memory"]:
                    view.line("  Separate memory model | " + item["memory"], "muted")
    cap = report["capacity"]
    view.field("Full peak / physical / accounting", f"{cap['status']} / {cap['physical']} / {cap['accounting']}")
    if report["local"]:
        for check in report["local"]["checks"]:
            view.field(check["id"], check["status"])
    if report["obligations"]:
        view.line("Planner obligations | " + ", ".join(report["obligations"]))
    for row in report["cases"] or []:
        view.field(row["id"], " / ".join(row["applicability"].values()))
        if details:
            view.line("  " + row["adapter"] + " | " + row["capability"])
            view.line("  " + " | ".join(report["controls"][row["pack"]]))
    observed = report["evidence"]
    if observed:
        view.field("Retained owner", observed["owner"], "info")
        for name in ("worker", "external", "signed_preflights", "status", "cleanup", "assessment"):
            if name in observed:
                view.field(name, observed[name] or "UNKNOWN")
        if observed["owner"] == "unified":
            pair = observed.get("observations")
            bound = pair and pair["prepared_pair"]
            view.field("Signed prepared identity", "PAIRED" if bound else "UNPROVEN",
                       "info" if bound else "warn")
            view.line("Physical identity and ordinary Caddy origin require separate evidence.", "muted")
            if pair and details:
                for side in ("before", "after"):
                    data = pair[side]
                    view.field(side, "MISSING" if not data else "OBSERVED", "info" if data else "warn")
                    if data:
                        facts = dict(data["facts"], opa_ready=data["opa_ready"], storage_known=data["storage_known"],
                                     memory_known=data["memory_known"])
                        for key, flag in facts.items():
                            view.line(f"  {key} | " + ("UNKNOWN" if flag is None else str(flag)), "muted")
                for pin in ("runtime_artifact", "policy_revision"):
                    view.line(pin + " | " + (observed[pin] or "UNKNOWN"), "muted")
            for limitation in observed["limitations"]:
                view.line(limitation, "danger" if limitation == "RECOVERY_REQUIRED" else "warn")
        if observed.get("context_pin") and details:
            view.field("Measurement context", observed["context_pin"], "muted")
            if observed["context_gaps"]:
                view.line("Unknown context | " + ", ".join(observed["context_gaps"]), "warn")
        if observed.get("physical_scope"):
            pair = observed["physical_scope"]
            view.field("Android candidate only", pair["role"] + " / " + pair["route"], "warn")
            view.line("Device and installed identity unproven. No narrow live grant.", "warn")
            if details:
                for key in ("server_phone", "secondary_phone", "component_proof", "snapshot"):
                    view.field(key, pair[key], "muted")
        if observed.get("recovery"):
            recovery = observed["recovery"]
            view.field("Isolated recovery", recovery["next"], "warn")
            for key, check in recovery["experiments"].items():
                view.field(key, check["terminal"] + " / recovery " + check["recovery"] + " / effect UNKNOWN")
            view.field("Cleanup including revocation", recovery.get("cleanup", "UNKNOWN"))
        if observed["owner"] == "pytest":
            view.line("Product fixtures only | independent attempts | native proof absent", "warn")
            if observed["original_failure"]:
                view.field("First failed XML case", observed["original_failure"], "danger")
            if observed["missing"]:
                view.line("Missing product records | " + ", ".join(observed["missing"]), "warn")
            for item in observed["observations"]:
                view.field(item["scenario"], item["status"], "danger" if item["status"] == "FAIL" else "info")
                view.line(f"  Positive {item['positive'] or 'UNKNOWN'} | {item['control'] or 'UNKNOWN'} | "
                          f"effect {item['effect']} | terminal {item['terminal']} | cleanup {item['cleanup']}")
                if details:
                    view.line(item["owner"] + "::" + item["symbol"] + " | " + item["property"], "muted")
                    view.line(" / ".join(item["levels"]) + " | " + " / ".join(item["required"]), "muted")
                    view.line("Trace linked | " + str(item["trace_linked"]), "muted")
                    view.line("Related controls | " + ", ".join(item["controls"]) + " | NOT_ASSESSED", "muted")
                    for label in ("baseline", "before", "after"):
                        view.line(label + " | " + (item[label] or "UNKNOWN"), "muted")
        if observed.get("transport"):
            lease = observed["transport"]
            view.field("Transport / cleanup", lease["state"] + " / " + lease["cleanup"])
        for key, value in observed.get("scenarios", {}).items():
            if details or value != "PASS":
                view.field(key, value)
        for metric in observed.get("measurements", []):
            view.field(metric["id"] + " / " + (metric["role"] or "collector"),
                       "UNKNOWN" if metric["value"] is None else f"{metric['value']} {metric['unit']}")
        view.line("Retained receipt | " + observed["receipt"], "muted")
    for code, next_step in report["reasons"].items():
        view.line(code + " | " + next_step, "danger" if code == "RECOVERY_REQUIRED" else "warn")
    view.line("Guide | docs/development/assurance/remote.md", "info")
