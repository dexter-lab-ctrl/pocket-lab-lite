"""Offline Build & Test reference. Only read source metadata and tracked inputs."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

import jsonschema

DOCS = Path(__file__).resolve().parent
sys.path[:0] = [str(DOCS), str(DOCS / "graphviz"), str(DOCS.parent / "dev/lite")]

from storage.generate import bounded, publish, sha, stable
from storage.source import DEV, ROOT, Sources, clean, taskfiles
from storage.views import diagram_assets, link, table
from architecture_model import fingerprint
from architecture_pages import _diagram
from assurance_catalog import CI, LANES, PREFIX, REGISTRIES, RELEASE_REQUIREMENTS, validate
from assurance_receipts import SCHEMA as LANE_SCHEMA, VERSION as LANE_VERSION, route as receipt_route

GENERATOR = "scripts/docs/assurance_reference.py"
MODEL = "architecture/metadata/assurance.yml"
DOC = "docs/generated/development/assurance/reference.md"
MANIFEST = "contracts/generated/assurance/manifest.json"
GUIDE = "docs/development/assurance/"
COMMANDS = {
    "remote:doctor": "Local only. Optional --suite NAME --perspective S1..S6 --scenario ID",
    "remote:plan": "Doctor selectors plus --base REF --candidate REF. Exact intents require a clean local candidate",
    "remote:status": "Local scope or --run ID with the remote report selectors",
    "remote:report": "--run ID [--suite NAME] or --report pytest --run DIGEST or --report physical|android|isolated|controller --run ID [--baseline-run PRIOR]",
    "advanced:regression": "Offline product tests with private scratch. No selector or live grants",
    "remote:regression": "Pytest local evidence, in-memory objects and mock transport only",
    "security:overview": "Optional --run ID --suite standard, deep or adversarial",
    "security:coverage": "Same suite selectors, observations only",
    "security:findings": "--run ID [--suite NAME --tool ID --severity LEVEL --case GROUP --page N --baseline-run ID --compare-source]",
    "security:remediation": "Finding selectors plus optional --review for canonical stdin. Optional --resolved-run ID for recurrence",
    "security:sarif": "--run ID [--suite NAME], JSON only. No upload",
    "edge:matrix": "Optional --report FORMAT --run ID",
    "edge:preflight": "--lane ID [--base REF --candidate REF]",
    "performance:summary": "--report FORMAT --run ID [--case DIGEST]",
    "performance:compare": "Summary selectors with --baseline-run PRIOR [--compare-source] or paired android alone",
    "performance:reproduce": "Optional summary selectors or --lane ID",
    "security:regression": "Pytest synthetic manifests, controls and review chains",
    "edge:regression": "Pytest measurement, comparison, custody and role fixtures",
    "experiments": "Optional --experiment ID",
    "experiments:describe": "--experiment ID [--run ID --candidate REF]",
    "results": "--report FORMAT [--run ID] [--page N]",
    "results:compare": "--report FORMAT --run ID --baseline-run ID [--compare-source]",
    "failures": "Results selectors plus optional --case DIGEST",
    "reproduce": "Failures selectors. Fresh admission required for effects",
    "trace": "--report controller|isolated|playwright|pytest --run ID [--case DIGEST --attempt N]",
    "trace:explain": "Same selectors as trace. No producer dispatch",
    "": "Select a number or Q on a TTY. Pipes return help.",
    "doctor": "--lane ID --base REF --candidate REF",
    "status": "--candidate REF",
    "history": "--candidate REF",
    "help": "List all registered routes",
    "completion": "--shell bash or zsh, stdout only",
    "plan": "--base REF --candidate REF --intent development, qualification or release. Optional --export",
    "plan:check": "Matching plan options and canonical plan on stdin",
    "contract:describe": "--base REF --candidate REF --lane controller. Optional --export",
    "contract:check": "Matching refs and controller proposal on stdin",
    "readiness": "--base REF --candidate REF --intent development, qualification or release; optional authenticated --ci-run RUN_ID and up to six distinct --owner selectors. --export writes a private report",
    "readiness:explain": "Readiness with evidence ownership, reason codes, collection source and next safe actions",
    "readiness:checklist": "Readiness blockers, evidence collection state and bounded next-safe-step checklist",
    "readiness:compare": "--baseline-run REPORT_ID --run REPORT_ID for private exported reports",
    "receipts:regression": "Synthetic receipt, custody, CI and publication refusal fixtures",
    "readiness:regression": "Deterministic M10 readiness and comparison fixtures",
    "regression": "Bounded synthetic fixtures only",
    "diagnostics:regression": "Pytest trace and report contracts",
    "invariants:regression": "Pytest fixed seeds and disposable database",
    "resilience:regression": "Pytest fixed doubles and recovery simulation",
}
CASES = ("doctor", "plan", "contract", "trace", "results", "experiments", "security", "review", "performance", "edge", "remote", "readiness")


def architecture(src, model, render):
    components = model["components"]
    icons = {item["id"] for item in src.json("architecture/metadata/icon-sources.json")["icons"]}
    src.read("architecture/metadata/icon-licenses.json")
    lines = ["## Responsibilities {#responsibilities}"]
    for key, (title, icon, zone, role, source) in sorted(components.items()):
        if not re.fullmatch("[a-z-]+", key) or icon not in icons or zone not in ("local", "user"):
            raise ValueError("Invalid assurance component")
        src.read(source)
        lines.extend([f"### {title} {{#component-{key}}}", f"{role}. {link(source)}"])
    view = model["map"]
    nodes = {n for left, _, right in view["edges"] for n in (left, right)}
    if model["version"] != 1 or nodes != set(components) or set(model["flows"]) != {
            "doctor", "selection", "admission", "correlation", "diagnosis", "examples", "experiment", "isolation",
            "security", "review", "edge", "measurement", "authority", "remote", "components",
            "perspectives", "session", "fixture", "receipts", "levels", "product", "boundaries", "readiness",
            "lane-origin", "hosted-scope", "release-boundary"}:
        raise ValueError("Assurance topology drift")
    assets = render("system", view, components, assurance=True)
    lines.insert(1, _diagram("system", view["summary"], assurance=True))
    lines.insert(2, table(["From", "Relationship", "To"], view["edges"]))
    for key, flow in sorted(model["flows"].items()):
        steps = ["flowchart TD", "    accTitle: " + flow["title"], "    accDescr: " + flow["summary"]]
        if not flow["steps"]:
            raise ValueError("Missing flow")
        for a, label, b in flow["steps"]:
            if not re.fullmatch("[A-Za-z]+", a + b) or not re.fullmatch("[a-zA-Z ]+", label):
                raise ValueError("Invalid flow")
            steps.append(f'    {a} -->|"{label}"| {b}')
        lines.extend([f"## {flow['title']} {{#flow-{key}}}", flow["summary"],
                      "```mermaid\n" + "\n".join(steps) + "\n```"])
    return lines, assets


def inventory(src):
    tasks = taskfiles(src)
    selected = {name: row for name, row in tasks.items() if name == PREFIX or name.startswith(PREFIX + ":")}
    if set(selected) != {PREFIX + (":" + k if k else "") for k in COMMANDS}:
        raise ValueError("Unreviewed assurance task")
    sections = []
    for name, row in sorted(selected.items()):
        key = name[len(PREFIX):].lstrip(":")
        example = "task " + name
        if row["internal"] or row["deps"] or len(row["commands"]) != 1:
            raise ValueError("Unreviewed assurance dependency")
        if key == "regression" or key.endswith(":regression"):
            effect = "Fixture tests and disposable scratch"
            if "pytest" not in row["commands"][0] or "CLI_ARGS" in row["commands"][0]:
                raise ValueError("Unexpected regression route")
        else:
            effect = "Read-only"
            expected = "{{.PYTHON}} -B scripts/dev/lite/assurance.py " + (key or "console") + " --options={{shellQuote .CLI_ARGS}}"
            if row["commands"] != [expected]:
                raise ValueError("Unreviewed assurance wrapper")
        sections.append([f"`{example}`", row["spec"]["desc"], COMMANDS[key], effect, link(row["source"])])
    validate(LANES)
    routes = []
    for lane in LANES:
        row = tasks[lane.task]
        if row["internal"] or not (row["commands"] or row["deps"]):
            raise ValueError("Unregistered lane")
        routes.append([lane.id, link(row["source"], lane.task), lane.scope, ", ".join(lane.requires),
                       ", ".join(lane.deps) or "—", ", ".join(lane.required) or "impact",
                       lane.effect, lane.evidence, lane.producer or "—"])
    return sections, routes


def diagnostics(src):
    layers = src.literal(DEV + "assurance_trace.py", "LAYERS")
    joins = src.literal(DEV + "assurance_trace.py", "LINKS")
    adapters = src.literal(DEV + "assurance_results.py", "ADAPTERS")
    reasons = src.literal(DEV + "assurance_results.py", "REASONS")
    rules = src.literal(DEV + "assurance_invariants.py", "INVARIANTS")
    seeds = src.literal(DEV + "assurance_invariants.py", "SEEDS")
    registry = DEV + "assurance_experiments.py"
    experiments = src.literal(registry, "EXPERIMENTS")
    src.read(DEV + "assurance_inputs.py")
    src.read("tests/dev/test_assurance_invariants.py")
    src.read("playwright.config.ts")
    src.read(DEV + "validation_evidence.py")
    src.read(DEV + "run-isolated-runtime-qualification.py")
    if set(layers) != set(src.json("contracts/assurance/trace.schema.json")["$defs"]["stage"]["enum"]):
        raise ValueError("Trace stage drift")
    ids = src.json("contracts/assurance/experiments.schema.json")["properties"]["experiments"]["items"]
    if set(experiments) != set(ids["properties"]["id"]["enum"]):
        raise ValueError("Experiment identity drift")
    if set(rules) != {f"INV-{n:02}" for n in range(1, 11)}:
        raise ValueError("Invariant identity drift")

    def source(path):
        if path not in src.tracked or not re.fullmatch(r"[A-Za-z0-9_./-]+", path) or ".." in path:
            raise ValueError("Missing invariant source")
        # Only static links for product code outside the handbook reader's allowlist.
        return link(path)

    checks = [(key, label, source(provider), source(test))
              for key, (label, provider, test) in sorted(rules.items())]
    cases = []
    for key, (scenario, rule, steady, fault, recovery, test) in sorted(experiments.items()):
        if rule not in rules:
            raise ValueError("Unknown invariant")
        cases.append((key, scenario or "fixture only", rule, steady, fault, recovery, source(test)))
    for child, parents in joins.items():
        for parent, keys in parents:
            if not set(keys.split()) <= set(layers[child][1].split()) & set(layers[parent][1].split()):
                raise ValueError("Unbound trace link")
    return [
        "## Attempt evidence {#trace-coverage}",
        "Only typed references can join. A clock or successful cleanup cannot fill a gap. "
        "Only explicit fixture observations can cross the request and decision boundary.",
        table(["Stage", "Owner", "Safe reference inputs", "Possible parent and basis"],
              [(k, owner, fields, ", ".join(p + " / " + keys for p, keys in joins.get(k, ())) or "none")
               for k, (owner, fields) in layers.items()]),
        "## Report formats and failure signals {#adapters}",
        table(["Report", "Scope and source"], sorted(adapters.items())),
        "Incomplete scope, mixed pins, equal receipts and different sources without consent prevent a delta. "
        "A second attempt never removes a first failure. Unknown signals require investigation.",
        table(["Evidence code", "Derived category"], sorted(reasons.items())),
        "## Contract fixtures {#invariants}",
        "Fixed seeds " + ", ".join(map(str, seeds)) + ". The first failing prefix is retained.",
        table(["Rule", "Invariant", "Provider", "Consumer"], checks),
        "## Disposable scenarios {#experiments}",
        "All descriptions are read only. One fixture at a time, one action, 45 seconds per test. "
        "Existing isolated owner observations require independent evidence. Retain incomplete claims.",
        "Prerequisites · " + ", ".join(src.literal(registry, "REQUIRES")),
        "Stop conditions · " + ", ".join(src.literal(registry, "STOP")),
        table(["ID", "Owner scenario", "Rule", "Steady state", "Transition", "Recovery", "Fixture"], cases),
        "[Debugging](../../../development/assurance/debugging.md) · "
        "[Resilience](../../../development/assurance/resilience.md) · "
        "[Qualification](../../../development/assurance/qualification-bc.md)",
    ]


def intelligence(src):
    """Never import a scanner, open a report or evaluate a command to build the portal."""
    path = DEV + "assurance_controls.py"
    jsonschema.Draft202012Validator.check_schema(src.json("contracts/assurance/sarif.schema.json"))
    mapping = src.literal(path, "MAPPING")
    edition = src.literal(path, "EDITION")
    test = src.literal(path, "TEST")
    src.read(test)
    src.read(DEV + "security_assurance_toolchain.py")
    src.read(DEV + "security_assurance.py")
    src.read(DEV + "run-ui-performance-android-baseline.sh")
    src.read(DEV + "qualify-ui-performance-android-cdp.mjs")
    src.read(DEV + "qualify-ui-performance-android-baseline.mjs")
    src.read(DEV + "analyze-ui-performance-android-baseline.mjs")
    src.read("tests/e2e/lite-performance-helpers.ts")
    sources = [src.yaml(name) for name in REGISTRIES]
    tools = {v["id"]: v for v in sources[0]["toolchain"]}
    scenarios = {v["id"]: v for v in sources[1]["scenarios"]}
    suites = sources[2]["profiles"]
    if edition != "5.0.0" or len({m[0] for m in mapping}) != len(mapping):
        raise ValueError("Unreviewed control association")
    control_rows = []
    for code, control, target, refs, scope, manual in mapping:
        if not scope or not refs or any(k not in scenarios or control not in scenarios[k]["controls"]
                                        or not set(scenarios[k]["evidence_tools"]) <= tools.keys() for k in refs):
            raise ValueError("Unknown control dependency")
        control_rows.append([f"v{edition}-{code}", control, target, scope, ", ".join(refs), manual or "Scoped observations"])
    edge = DEV + "assurance_edge.py"
    perf = DEV + "assurance_performance.py"
    matrix = src.literal(edge, "MATRIX")
    lanes = {lane.id: lane.task for lane in LANES}
    metrics = src.literal(perf, "METRICS")
    gates = [src.literal(perf, key) for key in ("BUDGET", "ANDROID", "CHECK")]
    for provider in gates + [src.literal(path, "THREATS"), "src/performance/liteAndroidBaselineAnalyzer.test.js"]:
        if provider not in src.tracked:
            raise ValueError("Missing assurance authority")
    src.read(gates[-1])
    transitions = src.literal(DEV + "assurance_review.py", "TRANSITIONS")
    if any(state not in transitions for values in transitions.values() for state in values):
        raise ValueError("Unknown review state")
    return [
        "## Security evidence {#security-mapping}",
        "Source definitions only. Use the [review guide](../../../development/assurance/security.md) and "
        "[edge guide](../../../development/assurance/edge.md) with a private receipt. No installation, "
        "observed coverage or certification is implied. " + link(path) + " · " + link(test)
        + " · [ASVS edition](" + src.literal(path, "STANDARD") + ")",
        table(["Requirement", "Control", "Surface", "Applicability", "Required cases", "Additional review"], control_rows),
        table(["Suite", "Owner", "Existing profile", "Maximum seconds", "Explicit", "Qualification only"],
              [(k, sources[2]["execution_owner"], v.get("existing_security_profile") or "none",
                v["maximum_seconds"], v["explicit_only"], v["qualification_only"]) for k, v in sorted(suites.items())]),
        table(["Tool", "Lane", "Capability", "Class", "Timeout seconds", "Suites"],
              [(k, v["execution_lane"], v["required_capability"], v["resource_class"],
                v["timeout_seconds"], ", ".join(v["suite_membership"])) for k, v in sorted(tools.items())]),
        table(["Scenario", "Safety", "Suites", "Evidence tools", "Controls", "Attack paths"],
              [(k, v["safety_class"], ", ".join(v["suites"]), ", ".join(v.get("evidence_tools", [])) or "owner",
                ", ".join(v["controls"]), ", ".join(v["attack_paths"])) for k, v in sorted(scenarios.items())]),
        "## Private review transitions {#review-transitions}",
        table(["From", "Advisory successor"], [(k, ", ".join(v)) for k, v in transitions.items()]),
        "Expiry and changed scope reopen review. VERIFIED_RESOLVED refers to an exact static retest and "
        "the referenced cases. REGRESSED requires an intermediate verified absence. Neither accepts risk.",
        "Local SARIF 2.1.0 includes ruleId, level where known, a generic message, tracked location, "
        "partialFingerprints and omission count. Use only the explicit JSON route. No upload. "
        + link("contracts/assurance/sarif.schema.json"),
        "## Evidence classes {#edge-roles}",
        table(["Scope", "Existing route", "Role", "Observation", "Limit"],
              [(k, lanes[lane], role, scope, limit) for k, lane, role, scope, limit in matrix]),
        "## Comparable measurements {#edge-metrics}",
        "Methods and gates · " + " · ".join(map(link, gates)),
        table(["Metric", "Unit", "Provider", "Direction"], [(k, *v) for k, v in sorted(metrics.items())]),
        "Pairing requires " + ", ".join(src.literal(perf, "MATCH")) + ". Each unknown or changed field "
        "produces an unmatched reason. A source change requires consent. No missing measurement becomes zero.",
        "Native classifications · " + ", ".join(src.literal(perf, "CLASSES")),
        "Formats · " + ", ".join(src.literal(perf, "FORMATS")) + ". Fixed selectors only. "
        "No machine names, addresses, arbitrary paths, raw logs or credentials. "
        "[Independent evidence matrix](../../../development/assurance/qualification-d.md).",
    ]


def remote_reference(src):
    """Read literals and canonical inventories only. No runtime imports or live facts."""
    remote = DEV + "assurance_remote.py"
    cases = DEV + "assurance_remote_cases.py"
    for path in ("assurance_remote_fixture", "assurance_remote_view", "assurance_remote_evidence",
                 "security_assurance_runtime_tunnel"):
        src.read(DEV + path + ".py")
    for name in ("fixture", "transport"):
        src.read("tests/dev/test_assurance_remote_" + name + ".py")
    lanes = src.literal(remote, "PERSPECTIVES")
    packs = src.literal(cases, "PACKS")
    fixtures = src.literal(cases, "FIXTURES")
    tests = src.literal(cases, "PRODUCT")
    controls = src.literal(cases, "OBSERVATIONS")
    needs = src.literal(cases, "NEEDS")
    recovery = src.literal(cases, "RECOVERY")
    experiments = src.literal(DEV + "assurance_experiments.py", "EXPERIMENTS")
    checkpoint = "contracts/assurance/checkpoints.schema.json"
    spec = src.json(checkpoint)
    jsonschema.Draft202012Validator.check_schema(spec)
    if (spec.get("additionalProperties") is not False or set(spec["required"]) != {"binding", "before", "after"}
            or needs.keys() != lanes.keys() or not controls.keys() <= tests.keys()):
        raise ValueError("Advanced source contract drift")
    src.read("tests/backend/conftest.py")
    browser = "tests/e2e/lite-trusted-lifecycle.spec.ts"
    if "offline historical trust cannot offer activation" not in src.read(browser):
        raise ValueError("Missing offline workflow fixture")
    other = ("security/policies/opa/pocketlab/pocketlab_test.rego",
             "src/lite/components/TrustedLifecyclePanel.test.jsx")
    if not set(other) <= src.tracked:
        raise ValueError("Missing related policy or component test")
    product_rows = []
    tools, registry, profiles = [src.yaml(p) for p in REGISTRIES]
    tool_ids = {v["id"] for v in tools["toolchain"]}
    names = {v["id"]: v for v in registry["scenarios"]}
    owners = {item.id: item.task for item in LANES}
    schema_lanes = src.json("contracts/assurance/remote.schema.json")["properties"]["perspective"]
    if set(schema_lanes["properties"]["id"]["enum"]) != lanes.keys():
        raise ValueError("Remote perspective drift")
    lane_rows = [[key, target, route, owners[owner], tier, identity, custody]
                 for key, (target, route, owner, tier, identity, custody) in lanes.items()]
    assigned, coverage, suites = set(), [], []
    for key, profile in profiles["profiles"].items():
        phone = profile["scenarios"]
        external = profile.get("external_scenarios", [])
        selected = phone + external
        if (len(set(selected)) != len(selected) or not set(selected) <= names.keys()
                or set(profile["allowed_safety_classes"]) != {"PASSIVE", "SAFE_ACTIVE"}):
            raise ValueError("Profile drift")
        suites.append([key, len(phone), len(external), profile["maximum_seconds"]])
    for pack, components, perspectives, ids in src.literal(cases, "GROUPS"):
        if pack not in packs or not set(perspectives.split()) <= lanes.keys():
            raise ValueError("Missing remote scope")
        for name in ids.split():
            spec = names[name]
            if (name in assigned or not set(spec.get("evidence_tools", [])) <= tool_ids
                    or spec["safety_class"] not in ("PASSIVE", "SAFE_ACTIVE")):
                raise ValueError("Unknown or duplicate remote contributor")
            assigned.add(name)
            fixture = fixtures.get(name)
            if fixture and fixture[0] not in perspectives.split():
                raise ValueError("Wrong fixture perspective")
            disposition = ("human review" if name.startswith("webauthn-") else
                           "domain owner required" if "S4" in perspectives else
                           "physical proof required" if "S5" in perspectives else
                           "isolation required" if "S6" in perspectives else "owner evidence required")
            views = perspectives.split()
            levels = " + ".join(sorted({lanes[key][3] for key in views}))
            related = recovery.get(name, ())
            if related and ("S6" not in views or not set(related) <= experiments.keys()):
                raise ValueError("Foreign recovery reference")
            source = "No direct test link"
            if name in tests:
                module, symbol, scope = tests[name]
                path = (f"tests/dev/test_{module[4:]}.py" if module.startswith("dev/") else
                        f"tests/backend/test_lite_{module}.py")
                symbol = "test_" + symbol
                if not any(getattr(n, "name", None) == symbol for n in src.tree(path).body):
                    raise ValueError("Missing product test " + symbol)
                source = link(path, symbol) + " · " + scope
            product_rows.append([pack, name, levels, perspectives, source,
                                 " / ".join(controls[name]) if name in controls else "—",
                                 ", ".join(related) or "—", disposition])
            coverage.append([pack, name, components, perspectives, spec["execution"],
                             spec["required_capability"], ", ".join(spec["controls"]),
                             ", ".join(spec.get("evidence_tools", [])) or "worker receipt",
                             "fixture only / " + fixture[1] + " / " + fixture[2] if fixture else disposition])
    if (assigned != names.keys() or not (fixtures.keys() | tests.keys() | recovery.keys()) <= assigned
            or {r[0] for r in product_rows if r[1] in tests} != packs.keys()):
        raise ValueError("Incomplete remote associations")
    return [
        "## Remote perspectives {#remote-lanes}",
        "[Guide](../../../development/assurance/remote.md) · "
        "[Independent gates](../../../development/assurance/qualification-remote.md). "
        "Task links identify related owners. S4 has no live grant. S6 requires an isolated owner. "
        "A mixed suite cannot be selected as a browser-only route.",
        table(["ID", "Target", "Perspective", "Related task", "Tier", "Role", "Custody"], lane_rows),
        table(["Profile", "Worker", "External", "Maximum seconds"], suites),
        "## Remote control pairs {#remote-packs}",
        table(["Pack", "Focus", "Positive", "Negative and readback"], [[k, *v] for k, v in packs.items()]),
        "## Component coverage {#remote-cases}",
        f"{len(assigned)} distinct scenario definitions at registry version {registry['schema_version']}. "
        "Contributors are candidates for evidence. Each perspective needs its own scope and cleanup proof.",
        table(["Pack", "Scenario", "Components", "Views", "Adapter", "Capability", "Controls",
               "Registered contributors", "Additional proof"], coverage),
        "## Product evidence {#product-evidence}",
        f"{len(tests)} source associations across {len(packs)} packs and {len(names)} distinct definitions. "
        f"{len(controls)} have a scoped pytest property. {len(fixtures)} have a separate memory model. "
        f"{len(tool_ids)} tools are registered. These counts overlap and convey no result or permission.",
        "[How to read the evidence](../../../development/assurance/advanced.md) · "
        + link(checkpoint, "Signed observations") + " · " + link(browser, "Desktop offline fixture")
        + " · " + link(other[0], "OPA controls") + " · " + link(other[1], "Lifecycle component"),
        table(["View", "Level", "Evidence owner", "Prerequisite or gap"],
              [[k, lanes[k][3], lanes[k][5], need] for k, need in needs.items()]),
        "Each link identifies the narrow property under test. The related experiment may only test recovery. "
        "Retain every view in the component matrix, including human review and separate native evidence.",
        table(["Pack", "Scenario", "Level", "Views", "Test and limit", "Fixture expectation",
               "Related M07", "Still needed"], product_rows),
        "## Remote decisions {#remote-decisions}",
        table(["Reason", "Next safe step"], sorted(src.literal(remote, "REASONS").items())),
    ]


def receipt_reference(src):
    """Read policy and the declared producers. Never enumerate run directories."""
    for file in ("assurance_run", "assurance_pytest", "assurance_hosted", "assurance_ci",
                 "assurance_owners", "assurance_receipts", "assurance_inputs", "assurance_plan",
                 "assurance", "validation_evidence", "run-isolated-runtime-qualification",
                 "release_scope_hold", "sign_trusted_release_candidate", "publish_trusted_release"):
        src.read(DEV + file + ".py")
    for file in ("receipts", "producers", "ci", "owners", "release_hold"):
        src.read("tests/dev/test_assurance_" + file + ".py")
    src.read(CI)
    src.read(".github/workflows/release-dist.yml")
    src.read(DEV + "run-gate.sh")
    schema = src.json(LANE_SCHEMA)
    jsonschema.Draft202012Validator.check_schema(schema)
    if (schema.get("additionalProperties") is not False
            or schema["properties"]["execution_authorization"] != {"const": False}
            or schema["properties"]["schema_version"] != {"const": LANE_VERSION}
            or set(schema["required"]) != set(schema["properties"])):
        raise ValueError("Unreviewed lane contract")
    rows = []
    tasks = taskfiles(src)
    for lane in LANES:
        try:
            owner, mode = receipt_route(lane.id)
        except ValueError:
            continue
        text = " ".join(tasks[owner.task]["commands"])
        if mode != "isolated" and "assurance_run.py " + lane.id not in text:
            raise ValueError("Task receipt owner missing")
        rows.append([owner.id, link(tasks[owner.task]["source"], owner.task), mode, owner.scope])
    return [
        "## Exact lane evidence {#lane-evidence}",
        "[Developer workflow and Phase E](../../../development/assurance/qualification-receipts.md). "
        "Set `POCKETLAB_LANE_RECEIPTS=1` on a listed task for private validation members. "
        "Quality jobs also upload a bounded summary. A read command cannot run a producer.",
        table(["Lane", "Task", "Observation", "Scope"], rows),
        "### Original receipt {#schema-lane-receipt}",
        f"`{LANE_VERSION}` · {link(LANE_SCHEMA)} · {link(DEV + 'assurance_receipts.py')}. "
        "Start and terminal members stay with the owner. The readiness view is derived.",
        table(["Contract", "Required fields"], [(name, ", ".join(definition["required"]))
              for name, definition in (("receipt", schema), ("start", schema["$defs"]["start"]),
                                       ("result", schema["$defs"]["result"]))]),
        "Reasons include " + ", ".join(schema["properties"]["reason"]["enum"]) + ".",
        "### Fixed evidence owners {#receipt-owners}",
        "Select `lanes:current`, `package:current`, `controller:ID`, `isolated:ID`, `physical:ID`, "
        "`android:ID` or `security:SUITE:ID`. Only `--ci-run` contacts GitHub. "
        "PR_INTEGRATION never satisfies EXACT_CANDIDATE. ARTIFACT_BOUND covers only verified bytes.",
        table(["Release requirement", "Responsible owner", "Scope"],
              [(r["id"], r["owner"], r["scope"]) for r in RELEASE_REQUIREMENTS]),
        "Protected signing and publication require independently verified proof. "
        "Missing protected readers block both operations.",
    ]


def build(src, render=diagram_assets):
    for path in (GENERATOR, "scripts/docs/storage/source.py", "scripts/docs/storage/generate.py",
                 "scripts/docs/storage/views.py", "scripts/docs/graphviz/graphviz_renderer.py",
                 "scripts/docs/graphviz/architecture_pages.py", "scripts/docs/enterprise/change_advisor.py",
                 DEV + "assurance_catalog.py", DEV + "assurance_source.py", DEV + "storage_terminal.py",
                 DEV + "assurance_readiness.py",
                 "tests/docs/test_assurance_reference.py", ".vscode/tasks.json"):
        src.read(path)
    nav = src.read("mkdocs.yml")
    for path in sorted({p for p in src.tracked if p.startswith(GUIDE) and p.endswith(".md")} | {DOC}):
        if nav.count(": " + path[5:] + "\n") != 1:
            raise ValueError("Missing or duplicate assurance navigation")
        if path != DOC:
            clean(src.read(path))
    model = src.yaml(MODEL)
    clean(json.dumps(model))
    topology, assets = architecture(src, model, render)
    commands, routes = inventory(src)
    sections = [
        "[Start here](../../../development/assurance/index.md) · [Plan](../../../development/assurance/planning.md) · "
        "[Controller](../../../development/assurance/contracts.md) · [Troubleshooting](../../../development/assurance/troubleshooting.md)",
        "## Commands {#commands}",
        "Use Task and the project venv. Append options after `--`. Read routes support `--details` and "
        "`--format text|rich|json`. No console entry dispatches another task. Plan and contract describe support `--export` for canonical stdout. "
        "Exit 0 denotes an observation or matching comparison, 1 denotes blocked or partial Doctor prerequisites, "
        "2 denotes rejected input or unavailable observation. Regression retains pytest exits.",
        table(["Command", "Purpose", "Options or input", "Effect", "Owner"], commands),
        "## Lane inventory {#lanes}",
        "Definitions only. Device, live, unobserved and missing capabilities require independent evidence. "
        "Only coordinated prepare accepts a proposal. Related tasks follow the dependency column.",
        table(["ID", "Task", "Scope", "Requires", "Depends on", "Mandatory for", "Effect", "Evidence", "Preflight"], routes),
    ]
    counts = {}
    for path, key in zip(REGISTRIES, ("toolchain", "scenarios", "profiles")):
        data = src.yaml(path)
        values = data[key]
        names = sorted(values if isinstance(values, dict) else (r["id"] for r in values))
        if not names or len(set(names)) != len(names) or any(not re.fullmatch("[A-Za-z0-9_.-]+", n) for n in names):
            raise ValueError("Unreviewed registry")
        counts[key] = len(names)
        sections.append(f"{link(path, key)} · {len(names)} definitions · schema {data['schema_version']} · "
                        + ", ".join(f"`{n}`" for n in names))
    sections.extend(receipt_reference(src))
    sections.extend(topology)
    sections.extend(diagnostics(src))
    sections.extend(intelligence(src))
    sections.extend(remote_reference(src))
    sections.extend(["## Decisions {#decisions}", table(["Doctor reason family", "Remedy"],
                     sorted(src.literal(DEV + "assurance_doctor.py", "REMEDY").items())),
                     "Doctor reason codes join the family and status with an underscore. "
                     "REPLAN means current inputs disagree. CONTRACT_REJECTED requires a fresh proposal and preflight. "
                     "OBSERVATION_UNAVAILABLE means no trustworthy projection was available.",
                     table(["Change reason", "Additional lanes"],
                           [(tag, lanes) for tag, _, lanes in src.literal(DEV + "assurance_plan.py", "RULES")]),
                     "## Readiness reason codes {#readiness-reasons}",
                     table(["Code", "Meaning"], sorted(src.literal(DEV + "assurance_readiness.py", "REASONS").items())),
                     "## Schemas and traceability {#contracts}",
                     "Each v1 object is closed. Exact comparison binds source and policy. "
                     "Plan observations are separate. Proposal values never replace actual controller receipts."])
    for name in CASES:
        path = "contracts/assurance/" + name + ".schema.json"
        schema = src.json(path)
        jsonschema.Draft202012Validator.check_schema(schema)
        if schema.get("additionalProperties") is not False or schema["properties"]["execution_authorization"] != {"const": False}:
            raise ValueError("Unreviewed contract")
        test = "tests/dev/test_assurance_" + ("security" if name == "review" else name) + ".py"
        src.read(test)
        sections.extend([f"### {name.title()} {{#schema-{name}}}",
                         " · ".join([link(path), link(DEV + "assurance_" + name + ".py"), link(test)]),
                         table(["Required field", "Shape"], [(key, ", ".join(spec.get("properties", {}))
                              or str(spec.get("const", spec.get("type", "enumeration"))))
                              for key, spec in schema["properties"].items()])])
    identity = fingerprint(src.digests)
    header = ("---\ntitle: Qualification and assurance reference\ndescription: Local routes, prerequisites and evidence.\n"
              "audience: development\npage_type: reference\nconfidence: source-derived\ngenerated: true\n"
              f"generator: {GENERATOR}\nschema_revision: 1\nsource_fingerprint: {identity}\nvalidation_status: generated\n"
              "---\n\n# Qualification and assurance reference")
    outputs = {**assets, DOC: "\n\n".join([header, *sections]).rstrip() + "\n"}
    outputs[MANIFEST] = stable(dict(schema_version=1, source_fingerprint=identity, inputs=src.digests,
                                    counts=counts, outputs={p: sha(v) for p, v in outputs.items()}))
    for text in outputs.values():
        clean(text)
    bounded(outputs)
    return outputs


def main():
    if sys.argv[1:] not in (["generate"], ["check"]):
        raise SystemExit("Expected generate or check")
    raw = sys.stdin.buffer.read(4_000_001)
    if len(raw) > 4_000_000 or not raw.endswith(b"\0"):
        raise ValueError("Tracked source inventory unavailable")
    outputs = build(Sources(raw[:-1].decode().split("\0")))
    publish(ROOT, outputs, sys.argv[1] == "check", assurance=True)


if __name__ == "__main__":
    main()
