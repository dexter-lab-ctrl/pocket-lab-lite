"""Read-only console. Task passes one shell-quoted options string. Never dispatch a task."""
from __future__ import annotations

import argparse
import shlex
import sys

import storage_terminal as ui
from assurance_catalog import DOCS, LANES, PREFIX, ROOT, catalog, inventory
from assurance_doctor import READ_ERRORS, capacity, counts, doctor, history
from assurance_source import MAX_REPORT, canonical, workspace

from assurance_security import COMMANDS as SECURITY_READS, SEVERITIES, SUITES

from assurance_edge import COMMANDS as EDGE_READS
from assurance_remote_view import COMMANDS as REMOTE_READS
from assurance_performance import FORMATS as EDGE_FORMATS
from assurance_readiness import (CI_RUN_SELECTOR, COMMANDS as READINESS_READS,
                                 OWNER_SELECTOR)

MENU = ("doctor", "plan", "contract:describe", "status", "history", "trace", "trace:explain", "results", "results:compare", "failures", "reproduce", "experiments", "experiments:describe", *SECURITY_READS, *EDGE_READS, *REMOTE_READS, *READINESS_READS, "help")
COMMANDS = ("console", *MENU, "completion", "plan:check", "contract:check")


class Options(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid assurance options. Use task lite:dev:assurance:help\n")


def options(args):
    parser = Options(allow_abbrev=False)
    parser.add_argument("command", choices=COMMANDS)
    from assurance_inputs import FORMATS
    parser.add_argument("--report", choices=tuple(dict.fromkeys((*FORMATS, *EDGE_FORMATS))), default="controller")
    parser.add_argument("--run", default="")
    parser.add_argument("--perspective", choices=("S1", "S2", "S3", "S4", "S5", "S6"))
    parser.add_argument("--scenario")
    parser.add_argument("--suite", choices=(*SUITES, "smoke"), default="standard")
    parser.add_argument("--tool")
    parser.add_argument("--severity", choices=SEVERITIES)
    parser.add_argument("--review", action="store_true")
    parser.add_argument("--resolved-run")
    parser.add_argument("--experiment")
    parser.add_argument("--case")
    parser.add_argument("--page", type=int, choices=range(1, 33), default=1)
    parser.add_argument("--baseline-run")
    parser.add_argument("--compare-source", action="store_true")
    parser.add_argument("--attempt", type=int, choices=range(1, 33), default=1)
    parser.add_argument("--format", choices=ui.FORMATS)
    parser.add_argument("--intent", choices=("development", "qualification", "release"), default=None)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--base", default="HEAD~1")
    parser.add_argument("--candidate", default="HEAD")
    parser.add_argument("--ci-run")
    parser.add_argument("--owner", action="append")
    parser.add_argument("--lane", choices=[row.id for row in LANES], default=None)
    parser.add_argument("--shell", choices=("bash", "zsh"), default="bash")
    parser.add_argument("--as-of")
    if len(args) == 2 and args[1].startswith("--options="):
        try:
            args = [args[0], *shlex.split(args[1].split("=", 1)[1])]
        except ValueError:
            parser.error("invalid quoting")
    if len(args) > 24 or any(len(arg) > 512 for arg in args):
        parser.error("limit")
    parsed = parser.parse_args(args)
    if parsed.command in REMOTE_READS:
        allowed = {"--details", "--format", "--base", "--candidate", "--suite", "--perspective", "--scenario"}
        if parsed.command in ("remote:status", "remote:report"):
            allowed.update(("--run", "--report", "--baseline-run"))
        flags = [v.split("=", 1)[0] for v in args[1:] if v.startswith("-")]
        if set(flags) - allowed or len(flags) != len(set(flags)):
            parser.error("unsupported remote selector")
        if "--report" not in flags:
            parsed.report = "security"
        if parsed.report not in ("security", "physical", "android", "isolated", "controller", "pytest"):
            parser.error("unsupported owner")
        if parsed.report != "security" and ("--suite" in flags or not parsed.run):
            parser.error("device reports require their own selector")
        if parsed.baseline_run and (not parsed.run or parsed.report in ("security", "pytest")):
            parser.error("select a device evidence pair")
    elif parsed.perspective or parsed.scenario or parsed.suite == "smoke":
        parser.error("use a remote view")
    if parsed.report not in FORMATS and parsed.command not in (*EDGE_READS, *REMOTE_READS, "console"):
        parser.error("invalid report")
    if parsed.resolved_run and not (parsed.review and parsed.baseline_run and parsed.compare_source):
        parser.error("requires an origin, retest and explicit source comparison")
    if parsed.review and (parsed.command != "security:remediation" or not parsed.run):
        parser.error("requires a selected review")
    if parsed.command == "security:sarif":
        if parsed.format not in (None, "json") or not parsed.run:
            parser.error("requires a selected suite")
        parsed.format = "json"
    if parsed.case:
        from assurance_source import DIGEST
        if not DIGEST.fullmatch(parsed.case):
            parser.error("invalid case")
    if parsed.command.startswith("contract:"):
        if parsed.intent and parsed.intent != "qualification":
            parser.error("requires qualification")
        parsed.lane = parsed.lane or "controller"
    if parsed.command in READINESS_READS:
        flags = [v.split("=", 1)[0] for v in args[1:] if v.startswith("-")]
        allowed = {"--base", "--candidate", "--details", "--format", "--intent", "--as-of",
                   "--export", "--run", "--baseline-run", "--ci-run", "--owner"}
        single = [flag for flag in flags if flag != "--owner"]
        if set(flags) - allowed or len(single) != len(set(single)):
            parser.error("unsupported readiness selector")
        if parsed.ci_run and not CI_RUN_SELECTOR.fullmatch(parsed.ci_run):
            parser.error("invalid CI run selector")
        if parsed.owner and (len(parsed.owner) > 6 or len(set(parsed.owner)) != len(parsed.owner)
                             or not all(OWNER_SELECTOR.fullmatch(key) for key in parsed.owner)):
            parser.error("invalid fixed owner selector")
        if parsed.command == "readiness:compare" and bool(parsed.run) != bool(parsed.baseline_run):
            parser.error("comparison requires both report IDs")
        if parsed.command == "readiness:compare" and parsed.export:
            parser.error("comparison cannot export")
        if parsed.command == "readiness:compare" and (parsed.ci_run or parsed.owner):
            parser.error("comparison cannot perform live evidence lookup")
        if parsed.command != "readiness:compare" and (parsed.run or parsed.baseline_run):
            parser.error("report IDs require readiness:compare")
    parsed.intent = parsed.intent or "development"
    if parsed.export:
        if parsed.command not in ("plan", "contract:describe", *READINESS_READS):
            parser.error("invalid export")
        parsed.format = "json"
    if not parsed.format:
        parsed.format = "rich" if ui.terminal() else "text"
    return parsed


def observe(command, args):
    report = dict(schema_version="assurance-view/v1", command=command, guide=DOCS,
                  execution_authorization=False)
    if command in READINESS_READS:
        import assurance_readiness
        from assurance_plan import schema
        if command == "readiness:compare":
            value = assurance_readiness.comparison(ROOT, args)
        else:
            evidence, collection = assurance_readiness.collect_evidence(
                ROOT, args.base, args.candidate, args.intent, as_of=args.as_of,
                ci_run=args.ci_run, owner=args.owner)
            value = assurance_readiness.assess(
                ROOT, args.base, args.candidate, args.intent, as_of=args.as_of,
                command=command, evidence=evidence, collection=collection)
        if args.export and command != "readiness:compare":
            value = assurance_readiness.export_report(value)
        schema(ROOT, "readiness", value)
        return value
    if command in REMOTE_READS:
        import assurance_remote_view
        return assurance_remote_view.view(ROOT, args, command)
    if command in EDGE_READS:
        import assurance_edge
        return assurance_edge.view(ROOT, args, command)
    if command in SECURITY_READS:
        import assurance_security
        return assurance_security.view(ROOT, args, command)
    if command in ("experiments", "experiments:describe"):
        from assurance_experiments import catalog as experiment_catalog
        return experiment_catalog(ROOT, args, command)
    if command in ("results", "results:compare", "failures", "reproduce"):
        import assurance_results
        from assurance_inputs import FILES
        from assurance_plan import schema
        if not args.run and args.report not in FILES:
            return dict(report, guidance="Use --report playwright or select --run from history. "
                        "Formats include " + ", ".join(assurance_results.ADAPTERS))
        result = assurance_results.view(ROOT, args, command)
        schema(ROOT, "results", result)
        return result
    if command in ("trace", "trace:explain"):
        from assurance_inputs import trace
        from assurance_plan import schema
        if not args.run:
            return dict(report, guidance="Select --report and --run from history or results. Browser needs --case.")
        value = trace(ROOT, args.report, args.run, args.case, args.attempt)
        schema(ROOT, "trace", value)
        report.update(timeline=value)
        if command == "trace:explain":
            report.update(explanation="Only shared typed references form links. Missing stages are unobserved. "
                          "Repeated parents are ambiguous. Artifact labels indicate private report references only.")
        return report
    if command.startswith("contract:"):
        import assurance_contract
        from argparse import Namespace
        selected = Namespace(**vars(args))
        selected.lane = args.lane or "controller"
        return assurance_contract.report(ROOT, selected, command == "contract:check")
    if command in ("plan", "plan:check"):
        import assurance_plan
        return assurance_plan.report(ROOT, args, command == "plan:check")
    if command == "completion":
        from storage_catalog import completion_script, tasks
        routes = {x for x in inventory()[0] if x == PREFIX or x.startswith(PREFIX + ":")}
        report.update(completion_script(sorted(set(tasks(ROOT)) | routes), args.shell))
    elif command in ("console", "help"):
        report.update(routes=catalog()[0], inventory=counts(ROOT), commands=list(MENU))
    else:
        source = workspace(ROOT, args.candidate, args.base)
        if command == "doctor":
            return doctor(ROOT, args.lane or "backend", source)
        report.update(source=source, history=history(ROOT, source["candidate_commit"],
                                                    1 if command == "status" else 8))
        if command == "status":
            report["capacity"] = capacity(ROOT, "qualification-controller")
    return report


def outcome_tone(status):
    return {"INCOMPARABLE": "warn", "INCONCLUSIVE": "warn", "REGRESSION": "danger",
            "FAIL": "danger", "PASS": "ok", "UNKNOWN": "muted",
            "NOT_ASSESSED": "muted", "OBSERVED": "info"}.get(status, ui.role(status))


def render(view, report, details):
    if "script" in report:
        print(report["script"], end="")
        return
    view.heading("Pocket Lab Lite / Assurance / " + report.get("command", "Run contract" if "contract_id" in report else "Plan" if "plan_id" in report else "Doctor"))
    if report.get("schema_version") == "assurance-remote-view/v1":
        import assurance_remote_view
        assurance_remote_view.render(view, report, details)
        return
    if report.get("schema_version") == "assurance-readiness/v1":
        import assurance_readiness
        assurance_readiness.render(view, report, details)
        return
    if report.get("schema_version") == "assurance-edge/v1":
        import assurance_edge
        assurance_edge.render(view, report, outcome_tone)
        return
    if report.get("schema_version") == "assurance-security/v1":
        import assurance_security
        assurance_security.render(view, report, outcome_tone)
        view.line("Read only. No scan, approval or upload.", "info")
        return
    if "guidance" in report:
        view.line(report["guidance"], "warn")
    for row in report.get("catalog", report).get("experiments", []):
        view.field(row["id"], row["native"])
        view.line(f"{row['invariant']} | {row['workload']} | {row['target']}")
        if details or report["command"] == "experiments:describe":
            view.line(f"Steady | {row['steady']} / recovery | {row['recovery']}")
            view.line("Needs | " + ", ".join(row["prerequisites"]))
            view.line("Stop | " + ", ".join(row["stop"]), "warn")
            view.line(row["cleanup"])
    if "observation" in report:
        view.line(canonical(report["observation"]).decode())
    if "health" in report:
        meta = report["meta"]
        view.field(meta["owner"], meta["completeness"])
        if meta["owner"] == "security":
            view.line("Review the retained Dev-PC suite | task " + PREFIX + ":security:overview -- --run ID", "info")
        if meta["owner"] in ("playwright", "controller", "isolated"):
            view.line("Inspect measurements | task " + PREFIX + ":performance:summary -- --report "
                      + meta["owner"] + " --run ID", "info")
        view.line(f"Run {meta['run']} | checkout {meta['commit']} / {meta['tree']} | {meta['linkage']}")
        view.line("Missing | " + ", ".join(meta["missing"]), "warn")
        health = report["health"]
        view.line(f"Cases {health['observed']} | first pass {health['first_pass']} | "
                  f"eventual {health['eventual_pass']} | retries {health['retries']}")
        view.line(f"Page {report['page']} | {report['total']} selected observations")
        for row in report["rows"]:
            view.field(f"{row['case']} / {row['attempt']}", row["status"], outcome_tone(row["status"]))
            if row.get("fixture"):
                fixture = row["fixture"]
                view.line(f"{fixture['rule']} / seed {fixture['seed']} / {fixture['owner']}")
            view.line(f"  {row['native']} | {row['reason']} | {row['category']} | "
                      + (f"{row['duration_ms']} ms" if row["duration_ms"] is not None else "time unknown"))
        for item in report["recipes"]:
            view.line(" ".join(item["advisory"]) + " | " + item["admission"], "info")
        comparison = report["comparison"]
        if comparison:
            view.field("Comparison", "ELIGIBLE" if comparison["eligible"] else "INCOMPARABLE")
            view.line(", ".join(comparison["reasons"]))
            for item in comparison["deltas"]:
                view.field(item["case"], item["disposition"])
        if details:
            view.line("Receipt | " + meta["receipt"])
            view.line("Pins | " + canonical(meta["pins"]).decode())
            view.line("Observed | " + canonical(meta["resources"]).decode())
            if comparison and comparison["baseline"]:
                prior = comparison["baseline"]
                view.line(f"Prior {prior['run']} | {prior['commit']} / {prior['tree']}")
    if "timeline" in report:
        trace = report["timeline"]
        view.field("Diagnostic coverage", trace["completeness"])
        scope = trace["scope"]
        view.line(f"Run {scope['run']} / {scope['owner']} / {scope['target']}")
        view.line(f"Case {scope['case']} / attempt {scope['attempt']}")
        view.line(f"Source {scope['commit']} / {scope['tree']}")
        view.line(f"Report {scope['receipt']} / trace {trace['identity']}")
        for n in trace["nodes"]:
            view.field(f"{n['ordinal']:02}  {n['stage']}", n["status"], outcome_tone(n["status"]))
            view.line(f"  {n['wall_utc'] or 'time unknown'} | {n['relation']} | {n['basis'] or 'no edge'}"
                      f" | {n['reason']} | {' '.join(n['artifacts'])}")
            if details:
                view.line(canonical(n).decode())
        view.line("Unobserved | " + ", ".join(trace["missing"]), "warn")
        view.line(f"Rejected {trace['rejected']} | truncated {trace['truncated']} | gaps {trace['gaps']}")
        if "explanation" in report:
            view.line(report["explanation"])
    if "error" in report:
        view.line("BLOCKED | " + report["error"], "danger")
    if "source" in report:
        src = report["source"]
        view.line(f"Candidate {src['candidate_commit']} / {src['candidate_tree']}", "info")
        view.line(f"Base {src['base_commit']} | {src['workspace_state']} | checkout {src['checkout']}")
    if "contract_id" in report or "coverage" in report:
        import assurance_contract
        assurance_contract.render(view, report, details)
    elif "plan_id" in report:
        import assurance_plan
        assurance_plan.render(view, report, details)
    elif "readiness" in report:
        view.field(report["lane"], report["readiness"])
        view.line("Local switches | " + canonical(report["posture"]).decode())
        for row in report["checks"]:
            view.field(row["id"] + ("" if row["mandatory"] else " (context)"), row["status"])
            if details or row["status"] not in ("VERIFIED", "NOT_APPLICABLE"):
                view.line(f"  {row['reason']} | {row['origin']} | {row['version'] or 'version unknown'}")
                if row["status"] != "VERIFIED":
                    view.line(row["remedy"] + " See task " + row["next_task"], "warn")
        view.line("Existing route | task " + report["task"], "info")
    if "capacity" in report:
        row = report["capacity"]
        view.line(f"Storage {row['status']} | physical {row['physical']} | accounting {row['accounting']}")
        view.line(f"Reservation {row['reservation']} | {' '.join(row['reasons'])}")
        if details:
            for item in row["boundaries"]:
                view.line(canonical(item).decode())
    history_view = report.get("history") or report.get("recent")
    if history_view:
        view.field("Evidence", history_view["state"])
        for row in history_view["records"]:
            view.line(f"{row['reference']} | reported {row['reported']} | {row['freshness']}")
            if details:
                view.line(canonical(row).decode())
    if "routes" in report:
        view.line("Registry definitions only | " + canonical(report["inventory"]).decode())
        for key in MENU:
            view.line("task " + PREFIX + ":" + key, "info")
        if report["command"] == "help" or details:
            view.line("Exact lane fixtures | task lite:dev:assurance:receipts:regression")
            view.line("Readiness | --owner lanes:current | --owner package:current | optional --ci-run RUN_ID")
            for row in report["routes"]:
                view.field(row["id"], row["task"] if row["registered"] else "UNREGISTERED")
                view.line(f"{row['scope']} | {row['effect']} | needs {' '.join(row['requires'])}"
                          f" | evidence {row['evidence']}")
    if "readiness" in report or "history" in report or "plan_id" in report:
        view.line("Evidence views | task " + PREFIX + ":edge:matrix or task " + PREFIX + ":security:overview")
        view.line("Inspect existing evidence | task " + PREFIX + ":results -- --report controller --run ID")
    view.line(DOCS + " | Advisory only. No task dispatched or authorized.", "info")


def display(command, args, view=None):
    try:
        if command == "security:sarif" and args.command == "console":
            print("Use the explicit security:sarif task with --run for JSON output.")
            return 0
        report = observe(command, args)
        raw = canonical(report)
        if len(raw) > MAX_REPORT:
            raise ValueError("OUTPUT_LIMIT")
    except READ_ERRORS:
        code = ("REPLAN" if command == "plan:check" else "CONTRACT_REJECTED"
                if command.startswith("contract:") else "OBSERVATION_UNAVAILABLE")
        report = {"error": code, "execution_authorization": False}
        raw = canonical(report)
    if args.format == "json":
        print(raw.decode())
    else:
        try:
            render(view or ui.View(args.format), report, args.details)
        except Exception:
            print("Presentation unavailable. No retry.", file=sys.stderr)
            return 2
    if "error" in report:
        return 2
    if report.get("schema_version") == "assurance-readiness/v1":
        return 0 if report.get("aggregate", {}).get("decision") == "READY FOR SCOPED OWNER REVIEW" else 1
    return 1 if report.get("readiness") in ("BLOCKED", "PARTIAL") else 0


def main(argv=None):
    args = options(sys.argv[1:] if argv is None else argv)
    try:
        if args.command != "console" or args.format == "json" or not ui.terminal() or not sys.stdin.isatty():
            return display(args.command, args)
        from storage_console import choose
        view = ui.View(args.format, interactive=True)
        while True:
            view.heading("Pocket Lab Lite / Assurance")
            view.line("Q exits. Each read returns here.")
            key = choose(view, MENU)
            if key in ("q", "b", ""):
                return 0
            if key in {str(i + 1) for i in range(len(MENU))}:
                display(MENU[int(key) - 1], args, view)
    except (KeyboardInterrupt, EOFError):
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
