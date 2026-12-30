"""Evidence projections are ephemeral and cannot satisfy a runner's gate."""
from __future__ import annotations

from collections import Counter, defaultdict
import re
import time
import xml.etree.ElementTree as ET

from assurance_inputs import (FILES, MAX_BYTES, MAX_ROWS, browser_cases, browser_metadata, checkout,
                              cleanup_state, controller, isolated, milliseconds, outcome, parse_json, read_owned)
from assurance_source import DIGEST, SHA, digest
from assurance_trace import STATES, guarded, opaque, require

ADAPTERS = {
    "playwright": "Playwright JSON / spec and project / retry plus one / private attachment kinds",
    "junit": "Playwright JUnit / test case / no inferred retries",
    "pytest": "pytest JUnit / test case / optional fixture evidence",
    "vitest": "Vitest JSON / assertionResults / explicit local output only",
    "allure": "Local validation command result / sourceCommit / UUID",
    "validation": "Validation manifest v2 / original command exit",
    "controller": "Coordinated v2 / private run / optional proposal binding",
    "isolated": "Isolated v1 / scenario outcomes / cleanup and resource observations",
    "security": "Unified 1.0.0 / tool suites and phone runs / counts only",
}
REASONS = {
    "AssertionError": "ASSERTION_SIGNAL",
    "CONTRACT_MISMATCH": "CONTRACT",
    "FIXTURE_INVALID": "FIXTURE",
    "FileNotFoundError": "ENVIRONMENT",
    "TOOL_MISSING": "ENVIRONMENT",
    "ModuleNotFoundError": "ENVIRONMENT",
    "owner_authorization_required": "POLICY",
    "harness_session_revoked": "POLICY",
    "harness_session_expired": "POLICY",
    "P4_RUN_PROCESS_OBSERVATION_UNCERTAIN": "RESOURCE",
    "P5_ACCOUNTING_COVERAGE_INCOMPLETE": "RESOURCE",
    "ADMISSION_UNPROVEN": "RESOURCE",
    "qualification_interrupt_phase_invalid": "FIXTURE",
    "INTERRUPTED": "INTERRUPTION",
    "CONFLICT": "RECOVERY",
    "UNKNOWN": "UNKNOWN",
}
BAD = {"FAIL", "BLOCKED", "PARTIAL", "INTERRUPTED", "UNKNOWN", "NOT_ASSESSED"}
PINS = ("environment", "tools", "fixture", "definition", "configuration", "profile")
PAGE = 32


def records(kind, case, status, *, attempt=1, duration=None, reason=None, exit_code=None,
            artifacts=(), stage=None, trace=None, detail=None):
    require(kind in ADAPTERS or kind in ("invariants", "resilience"))
    require(DIGEST.fullmatch(case) and type(attempt) is int and 1 <= attempt <= 32)
    require(exit_code is None or type(exit_code) is int and -65535 <= exit_code <= 65535)
    require(type(status) is str)
    state = outcome(status)
    native = status.upper().replace(" ", "_")
    if native not in (*STATES, "ERROR", "PASSED", "FAILED", "TIMEDOUT", "NOT_RUN", "CANCELLED"):
        native = "UNKNOWN"
    if state == "INTERRUPTED":
        reason = "INTERRUPTED"
    code = reason if reason in REASONS else "UNKNOWN"
    category = REASONS[code] if state in BAD else "NONE"
    require(set(artifacts) <= {"trace", "screenshot", "video"})
    require(stage in (None, "workload", "recovery", "cleanup", "scenario", "command"))
    if trace is not None:
        require(DIGEST.fullmatch(trace))
    if detail is not None:
        require(DIGEST.fullmatch(detail))
    return dict(case=case, attempt=attempt, native=native, status=state,
                duration_ms=None if duration is None else milliseconds(duration),
                exit_code=exit_code, reason=code, category=category, stage=stage,
                fingerprint=digest([kind, case, stage, category, code, native, exit_code, detail])
                if state in BAD else None, artifacts=sorted(set(artifacts)), trace=trace)


def junit(raw, kind, *, timelines=None, products=None):
    # Restrict the XML dialect before invoking the parser, including encodings and DTDs.
    require(0 < len(raw) <= MAX_BYTES and b"\0" not in raw)
    xml = raw.decode("utf-8-sig")
    require(not re.search(r"<!\s*(?:DOCTYPE|ENTITY)|<\?[^x]", xml, re.I))
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        raise ValueError("INVALID_XML") from None
    require(root.tag in ("testsuite", "testsuites"))
    for test in root.iter("testcase"):
        flags = [tag for tag in ("error", "failure", "skipped") if test.find(tag) is not None]
        require(len(flags) <= 1)
        status = {"error": "ERROR", "failure": "FAIL", "skipped": "SKIPPED"}.get(
            flags[0] if flags else "", "PASS")
        problem = test.find(flags[0]) if flags else None
        reason = problem.get("type") if problem is not None else None
        identity = digest([test.get("classname"), test.attrib["name"]])
        duration = float(test.get("time")) * 1000 if "time" in test.attrib else None
        props = test.findall("./properties/property[@name='pocketlab.assurance']")
        require(len(props) <= 1)
        trace = detail = fixture = None
        links = test.findall("./properties/property[@name='pocketlab.timeline']")
        require(len(links) <= len(props))
        if props:
            # The XML verdict wins even when fixture teardown fails after capture.
            from assurance_invariants import GENERATOR, INVARIANTS, SEEDS
            from assurance_trace import Scope
            item = parse_json(props[0].attrib["value"].encode())
            require(item["generator"] == GENERATOR and item["seed"] in SEEDS and item["rule"] in INVARIANTS
                    and item["execution_authorization"] is False and 0 < len(item["steps"]) <= 20
                    and all(type(n) is int and 0 <= n < 32 for n in item["steps"]))
            scope = Scope(**item["scope"])
            require(scope.target == "fixture" and scope.owner in ("invariants", "resilience")
                    and scope.case == digest([scope.owner, item["rule"], item["seed"], item["steps"]])
                    and scope.case == item["result"]["case"])
            trace = item["result"]["trace"]
            detail = digest([item["rule"], item["seed"], item["steps"], item["definition"]])
            identity = digest([identity, scope.case])
            require(scope.attempt == 1 and scope.contract is None and scope.plan is None
                    and scope.receipt == digest([scope.case, item["definition"]])
                    and (item["definition"] is None or DIGEST.fullmatch(item["definition"])))
            fixture = dict(rule=item["rule"], seed=item["seed"], owner=scope.owner, run=scope.run,
                           commit=scope.commit, tree=scope.tree, definition=item["definition"])
            if links and timelines is not None:
                timelines.append((identity, scope, trace, links[0].attrib["value"]))
        if products is not None:
            markers = test.findall("./properties/property[@name='pocketlab.product']")
            require(len(markers) <= 1)
            if markers:
                require(kind == "pytest" and not props and len(products) < 32)
                products.append((test.get("classname"), test.attrib["name"], status,
                                 parse_json(markers[0].attrib["value"].encode())))
        row = records(kind, identity, status, duration=duration, reason=reason, trace=trace, detail=detail)
        if fixture is not None:
            row["fixture"] = fixture
        yield row


def adapt(root, kind, key, raw):
    receipt = digest(raw)
    meta = dict(owner=kind, run=receipt, receipt=receipt, bytes=len(raw), commit=None, tree=None,
                target="unknown", contract=None, plan=None, pins={}, resources={}, original=None,
                schema=kind, incomplete=False, linkage="REPORT_ONLY")
    rows = []
    deadline = time.monotonic() + 2

    def add(row):
        require(len(rows) < MAX_ROWS and time.monotonic() <= deadline)
        rows.append(row)

    def add_case(label, value, stage=None):
        add(records(kind, opaque(label), value.get("status", "UNKNOWN"),
                    reason=value.get("reason_code"), stage=stage))

    if kind in FILES and key:
        require(key == receipt)
    if kind in ("junit", "pytest"):
        for row in junit(raw, kind):
            add(row)
    else:
        doc = parse_json(raw)
        if kind == "controller":
            native, commit, tree, contract, plan = controller(root, doc, key)
            meta.update(run=key, commit=commit, tree=tree, target="disposable", contract=contract,
                        plan=plan, original=native["reported"], schema="coordinated/v2")
            if contract:
                value = doc["assurance"]["proposal"]
                env = value["environment"]
                meta.update(linkage="CONTENT_BOUND", pins=dict(
                    environment=digest([env["system"], env["architecture"]]),
                    tools=digest(env), fixture=digest(value["fixtures"]),
                    definition=value["implementation"], profile=digest(value["authority"]),
                    configuration=digest([value["invocation"], value["isolation"], value["scenario"],
                                          value["source"]["base_commit"], value["inputs"]])))
                meta["resources"]["packages"] = len(native["packages"])
                meta["artifacts"] = digest(native["packages"])
                meta["incomplete"] = len(native["packages"]) != 4
            add_case(kind, doc, "workload")
            for field in ("cutover", "recovery", "cleanup"):
                if doc.get(field):
                    add_case(field, doc[field], "workload" if field == "cutover" else field)
            meta["incomplete"] |= not native["cleaned"]
        elif kind == "isolated":
            isolated(doc, key)
            meta.update(run=key, commit=doc["candidate_sha"], target="disposable",
                        original=outcome(doc["status"]), schema="isolated/v1",
                        pins=dict(environment=digest(doc["host_platform"]), tools=digest(doc["component_versions"])))
            add_case(kind, doc, "workload")
            for label, item in sorted(doc["scenarios"].items()):
                if isinstance(item, dict) and "status" in item:
                    add_case(label, item, "scenario")
            observed = doc["scenarios"].get("resource_budget", {}).get("observed", {})
            for k in ("rss_kib", "root_bytes", "runtime_root_bytes", "destination_bytes"):
                if k in observed:
                    require(type(observed[k]) is int and 0 <= observed[k] <= 2**63 - 1)
                    meta["resources"][k] = observed[k]
            add(records(kind, opaque("cleanup"), cleanup_state(doc), stage="cleanup"))
            meta["incomplete"] = cleanup_state(doc) != "PASS"
        elif kind == "playwright":
            commit, target = browser_metadata(doc)
            meta.update(commit=commit, target=target, incomplete=bool(doc.get("errors")))
            for case, attempt, item in browser_cases(doc):
                add(records(kind, case, item["status"], attempt=attempt, duration=item["duration"],
                            artifacts=[a["name"] for a in item.get("attachments", [])
                                       if a.get("name") in ("trace", "screenshot", "video")]))
        elif kind == "vitest":
            require("schema_version" not in doc and type(doc["success"]) is bool)
            meta.update(original="PASS" if doc["success"] else "FAIL")
            for suite in doc["testResults"]:
                for item in suite["assertionResults"]:
                    case = digest([suite["name"].replace("\\", "/").split("/")[-1], item["fullName"]])
                    add(records(kind, case, item["status"], duration=item.get("duration")))
            if not rows or doc.get("numTotalTests", len(rows)) != len(rows):
                meta["incomplete"] = True
        elif kind == "validation":
            require(doc["schema_version"] == 2)
            meta.update(commit=doc["source_commit"], schema="validation/v2",
                        pins=dict(environment=digest(doc["platform"])))
            for item in doc["commands"]:
                exit_code = item["exit_code"]
                state = outcome(item["result"])
                require(type(exit_code) is int and state in ("PASS", "FAIL") and
                        (exit_code == 0) == (state == "PASS"))
                add(records(kind, opaque(item["name"]), item["result"], exit_code=exit_code, stage="command"))
        elif kind == "allure":
            require(doc["uuid"] == key and doc["stage"] == "finished" and "schema_version" not in doc
                    and doc["fullName"] == "Pocket Lab Lite validation::" + doc["testCaseId"])
            labels = {r["name"]: r["value"] for r in doc["labels"]}
            require(len(labels) == len(doc["labels"]) and labels["suite"] == "Pocket Lab Lite")
            meta.update(commit=labels["sourceCommit"], schema="validation/allure")
            add(records(kind, opaque(doc["testCaseId"]), doc["status"],
                        duration=doc["stop"] - doc["start"], stage="command"))
        elif kind == "security":
            require(doc["schema_version"] == "1.0.0" and doc["qualification_id"] == key
                    and doc["sanitized"] is True and doc["raw_output_persisted"] is False
                    and doc["runtime_sha"] == doc["source_sha"] and SHA.fullmatch(doc["source_sha"]))
            meta.update(commit=doc["source_sha"], schema="security/1.0.0", run=opaque(key),
                        target="security-report", pins=dict(configuration=digest(doc["registry_hashes"])))
            for group in ("phone_runs", "toolchain_suites"):
                for name, value in sorted(doc[group].items()):
                    if group == "phone_runs":
                        require(value.get("revision_sha") in (None, doc["source_sha"]))
                    else:
                        count = value["finding_count"]
                        if count is not None:
                            require(type(count) is int and 0 <= count <= 1_000_000)
                            meta["resources"]["findings"] = meta["resources"].get("findings", 0) + count
                        else:
                            meta["incomplete"] = True
                    add_case(group + "/" + name, value, "scenario")
            add_case("cleanup", doc["cleanup"], "cleanup")
            meta["incomplete"] |= len(rows) == 1
        else:
            raise ValueError("UNSUPPORTED_REPORT")
    if meta["commit"] and not meta["tree"]:
        meta["commit"], meta["tree"] = checkout(root, meta["commit"])
    require(time.monotonic() <= deadline)
    return aggregate(meta, rows)


def aggregate(meta, rows):
    require(len(rows) <= MAX_ROWS)
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["case"]].append(row)
    cases = {}
    for key, group in sorted(grouped.items()):
        group.sort(key=lambda r: r["attempt"])
        valid = [r["attempt"] for r in group] == list(range(1, len(group) + 1))
        first, last = group[0], group[-1]
        failed = any(r["status"] in BAD for r in group)
        eventual = valid and last["status"] == "PASS"
        cases[key] = dict(first=first["status"] if valid else "UNKNOWN",
                          last=last["status"] if valid else "UNKNOWN", valid=valid, failed=failed,
                          retry_signal=eventual and first["status"] == "FAIL", attempts=len(group),
                          duration_ms=last["duration_ms"] if valid else None,
                          failures=[r["fingerprint"] for r in group if r["fingerprint"]])
    health = dict(observed=len(cases), attempts=len(rows),
                  retries=sum(c["attempts"] - 1 for c in cases.values() if c["valid"]),
                  first_pass=sum(c["first"] == "PASS" for c in cases.values()),
                  eventual_pass=sum(c["last"] == "PASS" for c in cases.values()),
                  retry_signals=sum(c["retry_signal"] for c in cases.values()),
                  outcomes=dict(Counter(c["last"] for c in cases.values())),
                  slowest=sorted(([r["duration_ms"], r["case"], r["attempt"]] for r in rows
                                  if r["duration_ms"] is not None), reverse=True)[:5])
    missing = [p for p in PINS if not meta["pins"].get(p)]
    if not meta["commit"] or not meta["tree"]:
        missing.append("source")
    if not cases:
        missing.append("empty")
    if meta["incomplete"] or any(not c["valid"] or c["last"] in
            ("UNKNOWN", "INTERRUPTED", "RUNNING", "PARTIAL", "PREPARED", "AWAITING_OPERATOR")
            for c in cases.values()):
        missing.append("incomplete")
    if meta["original"] == "FAIL" and not any(c["failed"] for c in cases.values()):
        missing.append("runner_failure")
    meta = dict(meta, missing=missing, completeness="PARTIAL" if missing else "OBSERVED_SCOPE")
    return dict(meta=meta, cases=cases, health=health,
                rows=sorted(rows, key=lambda r: (r["case"], r["attempt"])))


def compare(now, prior, *, allow_source_change=False):
    left, right = now["meta"], prior["meta"]
    reasons = sorted(set(left["missing"] + right["missing"]))
    for key in ("owner", "target", "schema", "linkage"):
        if left[key] != right[key]:
            reasons.append(key)
    reasons.extend(p for p in PINS if left["pins"].get(p) != right["pins"].get(p))
    if left["run"] == right["run"] or left["receipt"] == right["receipt"]:
        reasons.append("same_evidence")
    if not allow_source_change and (left["commit"], left["tree"]) != (right["commit"], right["tree"]):
        reasons.append("source_change_requires_opt_in")
    if (left.get("artifacts") != right.get("artifacts") and
            (not allow_source_change or left["commit"] == right["commit"])):
        reasons.append("artifact_change")
    result = dict(baseline=right, eligible=not reasons, reasons=sorted(set(reasons)), deltas=[])
    if reasons:
        return result
    for key in sorted(set(now["cases"]) | set(prior["cases"])):
        a, b = now["cases"].get(key), prior["cases"].get(key)
        delta = None
        if not a or a["last"] not in ("FAIL", "PASS"):
            label = "NOT_RUN_OR_UNASSESSED"
        elif not b:
            label = "NEW"
        elif b["last"] not in ("FAIL", "PASS"):
            label = "NO_BASELINE"
        elif a["attempts"] > 1 or b["attempts"] > 1:
            label = "RETRY_REVIEW"
        else:
            label = {("FAIL", "PASS"): "REGRESSED", ("PASS", "FAIL"): "RESOLVED",
                     ("PASS", "PASS"): "UNCHANGED", ("FAIL", "FAIL"):
                     "EXISTING" if a["failures"] == b["failures"] else "CHANGED_FAILURE"}[a["last"], b["last"]]
            if a["duration_ms"] is not None and b["duration_ms"] is not None:
                delta = a["duration_ms"] - b["duration_ms"]
        result["deltas"].append(dict(case=key, disposition=label, duration_delta_ms=delta))
    return result


def recipe(meta, row):
    from assurance_catalog import LANES, PREFIX
    fixed = {"playwright": "mocked", "vitest": "frontend", "pytest": "backend",
             "controller": "controller", "isolated": "isolated", "security": "security",
             "invariants": "invariants", "resilience": "resilience"}
    lane = fixed.get(row.get("fixture", {}).get("owner", meta["owner"]))
    if meta["owner"] == "playwright" and meta["target"] != "mocked":
        lane = None
    route = next((item for item in LANES if item.id == lane), None)
    return dict(case=row["case"], attempt=row["attempt"], original=row["native"],
                category=row["category"], fingerprint=row["fingerprint"],
                prerequisites=meta["missing"], advisory=["task", PREFIX + ":doctor", "--", "--lane", lane]
                if route else ["task", PREFIX + ":help"],
                registered_lane=route.task if route else None,
                admission="FRESH_OWNER_REQUIRED" if lane in ("security", "controller", "isolated")
                else "REVIEW_PREREQUISITES", dispatch=False)


def view(root, args, command):
    kind = args.report
    now = adapt(root, kind, args.run, read_owned(root, kind, args.run))
    selected = [r for r in now["rows"] if (not args.case or r["case"] == args.case)
                and (command not in ("failures", "reproduce") or r["status"] in BAD)]
    offset = (args.page - 1) * PAGE
    rows = selected[offset:offset + PAGE]
    comparison = None
    if command == "results:compare":
        if args.baseline_run:
            prior = adapt(root, kind, args.baseline_run, read_owned(root, kind, args.baseline_run))
            comparison = compare(now, prior, allow_source_change=args.compare_source)
            comparison["deltas"] = comparison["deltas"][offset:offset + PAGE]
        else:
            comparison = dict(baseline=None, eligible=False, reasons=["baseline_missing"], deltas=[])
    value = dict(schema_version="assurance-results/v1", command=command, meta=now["meta"],
                 health=now["health"], rows=rows, total=len(selected), page=args.page,
                 recipes=[recipe(now["meta"], r) for r in rows] if command == "reproduce" else [],
                 comparison=comparison, execution_authorization=False)
    return guarded(value)
