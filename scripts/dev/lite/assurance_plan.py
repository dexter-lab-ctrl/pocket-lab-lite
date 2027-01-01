"""Deterministic projection of the portal advisor. Never retain a diff or a user path."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
import os
import stat
import time
import re
import sys

import jsonschema

from assurance_catalog import QUALITY_JOBS, CI, LANES, REGISTRIES, ROOT, catalog, registry
from assurance_doctor import READ_ERRORS, capacity, tool
from assurance_source import MAX_REPORT, canonical, decode, digest, git, read, workspace

MODEL = "scripts/docs/enterprise/change_advisor.py"
POLICY = ("scripts/dev/lite/assurance_plan.py", "scripts/dev/lite/assurance_catalog.py",
          "scripts/dev/lite/assurance_source.py", "scripts/docs/storage/source.py",
          "scripts/dev/lite/assurance_readiness.py", "contracts/assurance/readiness.schema.json",
          "scripts/dev/lite/assurance_trace.py", "scripts/dev/lite/assurance_inputs.py",
          "scripts/dev/lite/assurance_results.py", "scripts/dev/lite/assurance_experiments.py",
          "scripts/dev/lite/assurance_invariants.py", "contracts/assurance/trace.schema.json",
          "contracts/assurance/results.schema.json", "contracts/assurance/experiments.schema.json",
          "contracts/assurance/plan.schema.json", "contracts/dev-storage/policy.json",
          "contracts/dev-storage/producer-registry.json", "security/threat-model-scenarios.json",
          "scripts/dev/lite/assurance_security.py", "scripts/dev/lite/assurance_controls.py",
          "scripts/dev/lite/assurance_review.py", "scripts/dev/lite/assurance_edge.py",
          "scripts/dev/lite/assurance_performance.py", "scripts/dev/lite/validation_evidence.py",
          "scripts/dev/lite/security_assurance_toolchain.py", "security/assurance/semgrep-rules.yml",
          "src/performance/liteAndroidBaselinePolicy.js", "src/performance/litePerformanceBudget.js",
          "scripts/dev/lite/analyze-ui-performance-android-baseline.mjs",
          "scripts/dev/lite/run-ui-performance-android-baseline.sh",
          "scripts/dev/lite/qualify-ui-performance-android-baseline.mjs",
          "scripts/dev/lite/qualify-ui-performance-android-cdp.mjs",
          "scripts/dev/lite/security_assurance.py", "contracts/assurance/sarif.schema.json",
          "scripts/dev/lite/check-ui-performance-evidence.mjs", "tests/e2e/lite-performance-helpers.ts",
          "contracts/assurance/security.schema.json", "contracts/assurance/review.schema.json",
          "contracts/assurance/edge.schema.json", "contracts/assurance/performance.schema.json",
          "contracts/assurance/checkpoints.schema.json", "tests/backend/conftest.py",
          "scripts/dev/lite/assurance_remote.py", "scripts/dev/lite/security_assurance_runtime_tunnel.py",
          "security/policies/opa/pocketlab/pocketlab.rego", "contracts/assurance/remote.schema.json",
          "scripts/dev/lite/assurance_remote_cases.py", "scripts/dev/lite/assurance_remote_fixture.py",
          "scripts/dev/lite/assurance_remote_evidence.py", "scripts/dev/lite/assurance_remote_view.py",
          "scripts/dev/lite/assurance_receipts.py", "scripts/dev/lite/assurance_run.py",
          "scripts/dev/lite/assurance_owners.py", "scripts/dev/lite/assurance_hosted.py",
          "scripts/dev/lite/assurance_ci.py", "scripts/dev/lite/assurance_pytest.py",
          "scripts/dev/lite/release_scope_hold.py", "contracts/assurance/lane-receipt.schema.json",
          ".github/workflows/release-dist.yml", "package.json", CI, *REGISTRIES)
INTENTS = ("development", "qualification", "release")
JOBS = QUALITY_JOBS
MAX_CHANGES = 512
BROAD = ("backend", "frontend", "stories", "visual", "accessibility", "parity",
         "consumer", "openapi", "breaking", "events", "trust", "registry", "isolated",
         "docs-browser", "full", "security", "package", "resilience", "security-review", "edge-review", "remote-review", "product-review")
RULES = (
    ("PRODUCT", r"assurance|harness|policy|identity|approv|invit|worker|workload_admission|runtime_promotion|trusted.lifecycle|conftest", "product-review"),
    ("REMOTE", r"assurance|harness|termux|android|qualification|security/|caddy|dev_storage", "remote-review"),
    ("EVIDENCE", r"assurance|security|auth|threat.model|policy|lockfile|validation_evidence", "security-review"),
    ("EDGE", r"runtime|worker|agent|supervisor|migration|sqlite|android|termux|assurance|performance|^src/", "edge-review"),
    ("MEASUREMENT", r"performance|android.*baseline", "mocked edge-review android-browser"),
    ("DEVICE", r"android|termux|node.agent|supervisor", "physical android-pair"),
    ("DIAGNOSTICS", r"assurance|validation_evidence|playwright|junit|report", "diagnostics"),
    ("INVARIANTS", r"^src/|api_fastapi|schema|openapi|policy|\.rego$|contract|harness", "invariants"),
    ("RESILIENCE", r"nats|worker|event|agent|projection|promotion|migration|isolated|webdav|experiment",
     "resilience"),
    ("UI", r"^src/", "stories visual accessibility mocked"),
    ("API", r"api_fastapi/|openapi|endpoint|api[-_]schema", "api openapi breaking parity mocked events"),
    ("EVENT", r"nats|event|jetstream|worker|node_agent|/agents/|supervisor|asyncapi",
     "events event-schema consumer isolated"),
    ("MIGRATION", r"sqlite|migration|/db/schema|\.sql$|projection", "migration sqlite parity isolated"),
    ("SECURITY", r"auth|trust|identity|harness|lifecycle|security|policy|opa\b|\.rego$|bootstrap",
     "negative trust security"),
    ("DOCS", r"^docs/|^scripts/docs/|mkdocs|graphviz|^architecture/", "docs docs-browser"),
    ("STORAGE", r"dev[-_]storage|storage_|producer|admission|reservation", "storage"),
    ("ADMISSION", r"storage.*(admission|reservation|policy|recovery|maintenance|r04|p5)|producer-registry",
     "admission controller"),
    ("FOUNDATION", r"(^|/)(package.*\.json|requirements[^/]*|taskfile.*|.*lock.*|vite\.config.*)$"
                   r"|^\.github/|theme|tokens|shared/|release|packag|/assurance|change_advisor|^contracts/metadata",
     "full registry package assurance"),
)


def changes(root, source):
    if not source["base_commit"] or not source["candidate_commit"]:
        return [], ["REF_UNAVAILABLE"]
    try:
        raw = git(root, "diff", "--raw", "-z", "--no-abbrev", "--no-ext-diff", "--no-textconv",
                  "--find-renames=50%", "-l512", "--ignore-submodules=none", source["base_commit"],
                  source["candidate_commit"], "--", limit=262144)
        return parse(raw)
    except READ_ERRORS:
        return [], ["DIFF_UNAVAILABLE"]


def parse(raw):
    fields = iter(raw.split(b"\0"))
    changes, issues = [], set()
    try:
        for header in fields:
            if not header:
                if next(fields, None) is not None:
                    raise ValueError("DIFF_INVALID")
                break
            if len(changes) >= MAX_CHANGES:
                return [], ["DIFF_LIMIT"]
            old, new, left, right, op = header.decode("ascii").split()
            kind = op[0]
            if not re.fullmatch(r":[0-7]{6} [0-7]{6} [a-f0-9]{40} [a-f0-9]{40} (?:[ADMT]|R\d{1,3})",
                                header.decode("ascii")):
                raise ValueError("DIFF_INVALID")
            if "160000" in (old[1:], new):
                issues.add("SUBMODULE")
            if kind == "T" or "120000" in (old[1:], new):
                issues.add("SPECIAL_PATH")
            paths = [next(fields).decode("utf-8") for _ in range(2 if kind == "R" else 1)]
            if any(not re.fullmatch(r"[a-zA-Z0-9_@+./() -]{1,384}", p)
                   or ".." in p.split("/") or p.startswith("/") for p in paths):
                issues.add("UNSUPPORTED_PATH")
            changes.append((kind, paths, digest(header)))
    except StopIteration:
        raise ValueError("DIFF_INVALID") from None
    if raw and not raw.endswith(b"\0"):
        raise ValueError("DIFF_INVALID")
    if {"A", "D"} <= {x[0] for x in changes}:
        issues.add("POSSIBLE_RENAME")
    return sorted(changes), sorted(issues)


def inputs(root):
    folder = str(ROOT / "scripts/docs/enterprise")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    issues, hashes = set(), {}
    try:
        from change_advisor import change_advisor
        rules = change_advisor()["rules"]
        if (not isinstance(rules, list) or not rules or len(rules) > 512 or
                any(not isinstance(r["path_prefix"], str) or not r["path_prefix"]
                    or not isinstance(r["recommended_tests_tasks"], list)
                    or not all(isinstance(t, str) for t in r["recommended_tests_tasks"])
                    for r in rules)):
            raise ValueError("ROUTE_OR_GRAPH_GAP")
    except READ_ERRORS + (SyntaxError,):
        rules = []
        issues.add("ROUTE_OR_GRAPH_GAP")
    try:
        rows, task_hashes = catalog(root)
        registry(root)
    except READ_ERRORS:
        from dataclasses import asdict
        rows = [{**asdict(item), "owner": None, "registered": False} for item in LANES]
        task_hashes = {}
        issues.add("CATALOG_UNPROVEN")
    for path in (MODEL, *POLICY):
        try:
            hashes[path] = digest(read(root, path))
        except READ_ERRORS:
            issues.add("INPUT_UNAVAILABLE")
    jobs = []
    try:
        from storage.source import Metadata
        import yaml
        workflow = yaml.load(read(root, CI), Loader=Metadata)
        jobs = sorted(workflow["jobs"])
        if set(jobs) != set(JOBS):
            issues.add("CI_POLICY_CHANGED")
        if any(not re.fullmatch("[a-z0-9_-]{1,80}", name) for name in jobs):
            jobs = []
    except READ_ERRORS:
        issues.add("CI_UNAVAILABLE")
    if not rules or any(not row["registered"] for row in rows):
        issues.add("ROUTE_OR_GRAPH_GAP")
    return rows, rules, dict(impact=digest([rules, hashes.get(MODEL)]), lanes=digest([rows, task_hashes]),
                             policy=digest(hashes)), sorted(set(jobs) | set(JOBS)), issues


def select(rows, rules, changes, intent, issues):
    reasons = defaultdict(set)
    by_task = {r["task"]: r["id"] for r in rows}
    required = {r["id"] for r in rows if intent in r["required"]}
    surfaces = set()
    for key in required:
        reasons[key].add("MANDATORY")
    for _, names, _ in changes:
        for path in names:
            matched = False
            for rule in rules:
                if path.startswith(rule["path_prefix"]):
                    matched = True
                    surfaces.add(rule["path_prefix"])
                    for task in rule["recommended_tests_tasks"]:
                        if task in by_task:
                            reasons[by_task[task]].add("ADVISOR")
                        else:
                            issues.add("ADVISOR_ROUTE_UNRESOLVED")
            for label, regex, lanes in RULES:
                if re.search(regex, path, re.I):
                    matched = True
                    surfaces.add(label)
                    for key in lanes.split():
                        reasons[key].add(label)
                    if label in ("SECURITY", "MIGRATION", "FOUNDATION"):
                        issues.add("BROAD_" + label)
            if path.startswith(("scripts/docs/", "architecture/metadata/")):
                issues.add("GENERATOR_INPUT")
            if not matched:
                issues.add("PATH_UNMAPPED")
    if not changes:
        issues.add("NO_DIFF")
    if issues:
        # Ignored files are excluded from this committed comparison. Retain
        # the full repository gate without drowning the mapped fast lanes.
        fallback = BROAD if issues - {"IGNORED_EXCLUDED", "NO_DIFF"} else ("full",)
        for key in fallback:
            reasons[key].add("FALLBACK")
        if "full" in reasons:
            required.add("full")
    for row in reversed(rows):
        if row["id"] in reasons:
            for dep in row["deps"]:
                reasons[dep].add("DEPENDENCY")
                if row["id"] in required:
                    required.add(dep)
    lanes = []
    for r in rows:
        key = r["id"]
        why = sorted(reasons[key])
        state = ("not-applicable" if not why else "blocked" if not r["registered"] else
                 "deferred" if "authority" in r["requires"] or key in ("controller", "isolated", "supply", "sync")
                 else "mandatory" if key in required else "fallback" if why == ["FALLBACK"] else "recommended")
        lanes.append(dict(id=key, route=r["task"], owner=r["owner"], disposition=state,
                          required=key in required, reasons=why or ["NO_RULE_FOR_INTENT"],
                          dependencies=list(r["deps"]), prerequisites=list(r["requires"]),
                          evidence=r["evidence"], effect=r["effect"], producer=r["producer"]))
    return lanes, sorted(surfaces)


def build(root, base, candidate, intent):
    if intent not in INTENTS:
        raise ValueError("INTENT_INVALID")
    src = workspace(root, candidate, base)
    rows, rules, fingerprints, jobs, issues = inputs(root)
    delta, problems = changes(root, src)
    issues.update(problems)
    if src["workspace_state"] != "CLEAN":
        issues.add("WORKSPACE_UNPROVEN")
    if src["untracked"]:
        issues.add("UNTRACKED")
    if src["ignored"]:
        issues.add("IGNORED_EXCLUDED")
    if src["checkout"] != "MATCH":
        issues.add("MODEL_CHECKOUT_MISMATCH")
    if src["shallow"] is not False:
        issues.add("HISTORY_INCOMPLETE")
    lanes, surfaces = select(rows, rules, delta, intent, issues)
    plan = dict(schema_version="assurance-plan/v1", intent=intent, source=src, inputs=fingerprints,
                comparison="base-to-candidate", change_fingerprint=digest(delta),
                changes=dict(Counter(row[0] for row in delta)), surfaces=surfaces, lanes=lanes,
                ci_obligations=jobs, uncertainties=sorted(issues), fallback=bool(issues),
                readiness="advisory", execution_authorization=False)
    return {**plan, "plan_id": digest(plan)}


def schema(root, key, obj):
    spec = json.loads(read(root, "contracts/assurance/" + key + ".schema.json"))
    if key == "edge":
        # Resolve only these two checked-in schemas. No dynamic document retrieval.
        for name, contract in (("sample", "performance"), ("doctor", "doctor")):
            if spec["$defs"][name] != {"$ref": contract + ".schema.json"}:
                raise ValueError("UNSUPPORTED_BINDING")
            bound = json.loads(read(root, "contracts/assurance/" + contract + ".schema.json"))
            spec["$defs"][name] = json.loads(json.dumps(bound).replace(
                '"#/$defs/', '"#/$defs/' + name + '/$defs/'))
    if next(jsonschema.Draft202012Validator(spec).iter_errors(obj), None) is not None:
        raise ValueError("SCHEMA_INVALID")


def incoming(stream):
    if stream.isatty():
        raise ValueError("STDIN_REQUIRED")
    try:
        fd = stream.fileno()
    except (OSError, AttributeError):
        fd = None
    if fd is None or stat.S_ISREG(os.fstat(fd).st_mode):
        raw = stream.read(MAX_REPORT + 1)
    else:
        if os.name != "posix" or not stat.S_ISFIFO(os.fstat(fd).st_mode):
            raise ValueError("UNSUPPORTED_STREAM")
        import select
        raw = b""
        deadline = time.monotonic() + 20
        while len(raw) <= MAX_REPORT:
            if not select.select([fd], [], [], max(0, deadline - time.monotonic()))[0]:
                raise ValueError("INPUT_TIMEOUT")
            data = os.read(fd, min(8192, MAX_REPORT + 1 - len(raw)))
            if not data:
                break
            raw += data
    value = decode(raw)
    if raw not in (canonical(value), canonical(value) + b"\n"):
        raise ValueError("NONCANONICAL")
    return value


def check(root, plan, base, candidate, intent):
    schema(root, "plan", plan)
    actual = build(root, base, candidate, intent)
    if (canonical(actual) != canonical(plan) or actual["source"]["workspace_state"] != "CLEAN"
            or actual["source"]["checkout"] != "MATCH"
            or set(actual["uncertainties"]) & INVALID):
        raise ValueError("REPLAN")
    return actual


INVALID = {"REF_UNAVAILABLE", "DIFF_UNAVAILABLE", "DIFF_LIMIT", "HISTORY_INCOMPLETE",
           "CATALOG_UNPROVEN", "ROUTE_OR_GRAPH_GAP", "INPUT_UNAVAILABLE", "CI_UNAVAILABLE",
           "CI_POLICY_CHANGED", "MODEL_CHECKOUT_MISMATCH", "WORKSPACE_UNPROVEN"}


def report(root, args, verify=False):
    plan = (check(root, incoming(sys.stdin.buffer), args.base, args.candidate, args.intent) if verify
            else build(root, args.base, args.candidate, args.intent))
    # Export is the canonical plan. Volatile capacity observations never alter its identity.
    if args.export or verify:
        return plan
    producers = sorted({r["producer"] for r in plan["lanes"]
                        if r["disposition"] != "not-applicable" and r["producer"]})
    required = sorted({name for row in plan["lanes"] if row["disposition"] != "not-applicable"
                       for name in row["prerequisites"]})
    capabilities = {name: tool(root, name)[0] for name in required}
    return {**plan, "prerequisite_status": capabilities,
            "observations": [capacity(root, p) for p in producers or [None]]}


def render(view, report, details):
    view.line(f"{report['intent']} | {report['plan_id']} | advisory", "info")
    view.line("Affected | " + ", ".join(report["surfaces"]))
    if report["fallback"]:
        view.line("Full fallback | " + ", ".join(report["uncertainties"]), "warn")
    view.line("Always retain CI | " + ", ".join(report["ci_obligations"]))
    for row in report["lanes"]:
        if row["disposition"] == "not-applicable" and not details:
            continue
        required = "required " if row["required"] else ""
        view.line(f"{required}{row['disposition']} | task {row['route']} | {', '.join(row['reasons'])}")
        view.line("  Needs " + " ".join(row["prerequisites"]) + " | " + row["effect"])
    for name, status in report.get("prerequisite_status", {}).items():
        if details or status != "VERIFIED":
            view.field(name, status)
    for cap in report.get("observations", []):
        view.line(f"{cap['producer'] or 'workspace'} | {cap['status']} | {' '.join(cap['reasons'])}")
