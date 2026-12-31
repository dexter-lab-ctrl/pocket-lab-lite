"""Static portal contracts. No CLI, renderer, browser, network or operator context."""
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/docs"))
import assurance_reference as docs
from enterprise.documentation_ia_core import _owner, _generator_for
from knowledge.generate_codebase_map import resolve_python_import
from storage.generate import publish
from storage.source import Sources, clean


@pytest.fixture(scope="module")
def tracked():
    return set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0"))


def fake(key, view, components, *, assurance):
    assert assurance and key == "system" and view["summary"]
    return {f"docs/assets/development-assurance/{key}/{theme}.svg": "fixture\n"
            for theme in ("light", "dark")}


def test_traceability_and_reproducibility(monkeypatch, tracked):
    monkeypatch.setenv("HOSTNAME", "private-fixture-value")
    a = docs.build(Sources(tracked), render=fake)
    monkeypatch.setenv("HOSTNAME", "second-value")
    b = docs.build(Sources(reversed(sorted(tracked))), render=fake)
    assert a == b and "private-fixture-value" not in str(a)
    body, manifest = a[docs.DOC], json.loads(a[docs.MANIFEST])
    assert manifest["source_fingerprint"] in body and manifest["outputs"][docs.DOC] == docs.sha(body)
    assert manifest["inputs"].keys() <= tracked
    assert "light.svg" in body and "dark.svg" in body and 'alt="' in body
    for key in ("selection", "doctor", "admission"):
        assert body.count("{#flow-" + key + "}") == 1
    for key in Sources(tracked).yaml(docs.MODEL)["components"]:
        assert body.count("{#component-" + key + "}") == 1
    assert _owner(docs.DOC[5:]) == "build-test"
    assert _generator_for(docs.DOC[5:], True) == docs.GENERATOR
    assert resolve_python_import("assurance_plan", tracked, "tests/dev/test_assurance_plan.py") == (
        "scripts/dev/lite/assurance_plan.py")
    assert "10_000_000" in (ROOT / "scripts/docs/knowledge/generate_codebase_map.py").read_text()


def test_closed_graph_and_source_inputs(tracked):
    source = Sources(tracked)
    model = source.yaml(docs.MODEL)
    model["map"]["edges"][0][-1] = "missing"
    with pytest.raises(ValueError, match="topology"):
        docs.architecture(source, model, fake)
    with pytest.raises(ValueError):
        docs.build(Sources(tracked - {"contracts/assurance/plan.schema.json"}), render=fake)
    assert clean("pwa-offline-secret-retention") == "pwa-offline-secret-retention"
    with pytest.raises(ValueError):
        clean("secret: value123")
    with pytest.raises(ValueError):
        clean("Do not publish /home/example/raw")


def test_bounded_publisher_and_drift(tmp_path):
    files = {docs.DOC: "sample\n"}
    publish(tmp_path, files, False, assurance=True)
    publish(tmp_path, files, True, assurance=True)
    with pytest.raises(ValueError, match="Stale"):
        publish(tmp_path, {docs.DOC: "different\n"}, True, assurance=True)
    with pytest.raises(ValueError, match="Unowned"):
        publish(tmp_path, {"docs/other.md": "other\n"}, False, assurance=True)
    orphan = tmp_path / Path(docs.DOC).parent / "orphan.md"
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_text("orphan\n")
    with pytest.raises(ValueError, match="Unowned"):
        publish(tmp_path, {"docs/other.md": "other\n"}, False, assurance=True)
    assert (tmp_path / docs.DOC).read_text() == "sample\n"


def test_existing_ci_obligations_and_effects(tracked):
    commands, routes = docs.inventory(Sources(tracked))
    assert len(commands) == len(docs.COMMANDS) and len(routes) == len(docs.LANES)
    jobs = yaml.safe_load((ROOT / ".github/workflows/lite-quality.yml").read_text())["jobs"]
    assert {"quick-and-docs", "isolated-devpc-qualification", "ui-performance-qualification"} <= jobs.keys()
    steps = jobs["quick-and-docs"]["steps"]
    runs = [s.get("run", "") for s in steps]
    assert runs.index("task lite:dev:assurance:regression") < runs.index("task lite:docs:assurance:check")
    assert any("task lite:docs:generate" in action for action in runs)
    assert all("--assurance-contract-stdin" not in action for action in runs)
    for step in steps:
        if step.get("run") == "task lite:dev:assurance:regression":
            assert step["timeout-minutes"] <= 5


def test_bc_static_contracts_and_no_dispatch(tracked):
    source = Sources(tracked)
    text = docs.build(source, render=fake)[docs.DOC]
    for anchor in ("trace-coverage", "adapters", "invariants", "experiments", "flow-experiment",
                   "flow-isolation", "flow-correlation", "flow-examples", "flow-diagnosis"):
        assert text.count("{#" + anchor + "}") == 1
    for item in source.literal("scripts/dev/lite/assurance_experiments.py", "EXPERIMENTS"):
        assert item in text
    for item in source.literal("scripts/dev/lite/assurance_invariants.py", "INVARIANTS"):
        assert item in text
    assert resolve_python_import("assurance_trace", tracked, "tests/backend/test_lite_harness.py") == (
        "scripts/dev/lite/assurance_trace.py")
    for bad in ("<script>alert(1)</script>", "Bearer " + "x" * 24, "/home/example/private"):
        with pytest.raises(ValueError):
            clean(bad)
    assert clean("pwa-offline-secret-retention") == "pwa-offline-secret-retention"
    routes, _ = docs.inventory(source)
    for row in routes:
        if ":regression" not in row[0]:
            assert row[3] == "Read-only"
    with pytest.raises(ValueError):
        docs.diagnostics(Sources(tracked - {"tests/backend/test_lite_harness.py"}))


def test_d_source_inventory_roles_and_ownership(tracked):
    source = Sources(tracked)
    page = docs.build(source, render=fake)[docs.DOC]
    for key in ("security-mapping", "review-transitions", "edge-roles", "edge-metrics",
                "flow-security", "flow-review", "flow-measurement", "flow-authority", "flow-edge",
                "schema-review", "schema-security", "schema-edge", "schema-performance"):
        assert page.count("{#" + key + "}") == 1
    for key in source.literal("scripts/dev/lite/assurance_performance.py", "METRICS"):
        assert key in page
    for code, _, _, refs, _, _ in source.literal("scripts/dev/lite/assurance_controls.py", "MAPPING"):
        assert "v5.0.0-" + code in page and all(ref in page for ref in refs)
    for path in ("scripts/dev/lite/assurance_controls.py", "src/performance/litePerformanceBudget.js",
                 "tests/backend/test_lite_security_assurance_scenario_contracts.py"):
        with pytest.raises(ValueError):
            docs.intelligence(Sources(tracked - {path}))
    for name in ("security", "edge", "qualification-d"):
        assert _owner(f"development/assurance/{name}.md") == "build-test"
    for name in ("security", "edge", "review", "performance"):
        assert resolve_python_import("assurance_" + name, tracked, "tests/dev/test_assurance_edge.py") == (
            "scripts/dev/lite/assurance_" + name + ".py")


def test_d_ci_and_process_discovery(tracked):
    tasks = json.loads((ROOT / ".vscode/tasks.json").read_text())["tasks"]
    routes = {row["args"][0] for row in tasks if row.get("type") == "process"
              and row["command"] == "task" and row.get("args")}
    for route in ("security:overview", "security:coverage", "edge:matrix", "edge:preflight"):
        assert docs.PREFIX + ":" + route in routes
    jobs = yaml.safe_load((ROOT / ".github/workflows/lite-quality.yml").read_text())["jobs"]
    steps = jobs["quick-and-docs"]["steps"]
    step = next(step for step in steps if "task lite:dev:assurance:edge:regression" in step.get("run", ""))
    assert step["timeout-minutes"] <= 5
    assert step["run"].splitlines() == [
        "task lite:dev:assurance:security:regression", "task lite:dev:assurance:edge:regression",
        "npm exec --offline -- vitest run src/performance/liteAndroidBaselineAnalyzer.test.js"]


def test_registered_remote_routes_and_evidence_boundaries(tracked):
    src = Sources(tracked)
    output = docs.build(src, render=fake)[docs.DOC]
    for anchor in ("remote-lanes", "remote-packs", "remote-cases", "remote-decisions",
                   "flow-remote", "flow-components", "flow-perspectives", "flow-session",
                   "flow-fixture", "flow-receipts", "schema-remote"):
        assert output.count("{#" + anchor + "}") == 1
    commands, _ = docs.inventory(src)
    for suffix in ("doctor", "plan", "status", "report", "regression"):
        route = "lite:dev:assurance:remote:" + suffix
        row, = (item for item in commands if item[0] == "`task " + route + "`")
        assert row[3] == ("Fixture tests and disposable scratch" if suffix == "regression" else "Read-only")
    for key in src.literal("scripts/dev/lite/assurance_remote.py", "REASONS"):
        assert key in output
    assert "task lite:dev:assurance:remote:regression" in (ROOT / ".github/workflows/lite-quality.yml").read_text()
    assert resolve_python_import("security_assurance_runtime_tunnel", tracked,
                                 "tests/dev/test_assurance_remote_transport.py") == (
        "scripts/dev/lite/security_assurance_runtime_tunnel.py")


def test_product_evidence_is_source_derived_and_offline(tracked):
    src = Sources(tracked)
    result = docs.build(src, render=fake)
    body = result[docs.DOC]
    for anchor in ("product-evidence", "flow-levels", "flow-product", "flow-boundaries"):
        assert body.count("{#" + anchor + "}") == 1
    cases = "scripts/dev/lite/assurance_remote_cases.py"
    links = src.literal(cases, "PRODUCT")
    assert src.literal(cases, "OBSERVATIONS").keys() <= links.keys()
    for _, symbol, limit in links.values():
        assert "test_" + symbol in body and limit in body
    assert set(src.literal(cases, "NEEDS")) == set(src.literal("scripts/dev/lite/assurance_remote.py", "PERSPECTIVES"))
    assert {"contracts/assurance/checkpoints.schema.json", "tests/backend/conftest.py",
            "tests/e2e/lite-trusted-lifecycle.spec.ts", "docs/development/assurance/advanced.md"} <= set(
                json.loads(result[docs.MANIFEST])["inputs"])
    assert resolve_python_import("assurance_remote_cases", tracked, "tests/backend/conftest.py") == cases
    with pytest.raises(ValueError):
        docs.remote_reference(Sources(tracked - {"tests/backend/test_lite_policy_approvals_p3_1.py"}))

    task = docs.PREFIX + ":advanced:regression"
    commands, lanes = docs.inventory(src)
    assert any(c[0] == "`task " + task + "`" and c[3] == "Fixture tests and disposable scratch" for c in commands)
    lane, = (r for r in lanes if r[0] == "product-review")
    assert lane[4] == "remote-review" and lane[6] == "local-tests"
    editor = json.loads((ROOT / ".vscode/tasks.json").read_text())["tasks"]
    assert any(t.get("type") == "process" and t.get("command") == "task" and t.get("args") == [task] for t in editor)
    jobs = yaml.safe_load((ROOT / ".github/workflows/lite-quality.yml").read_text())["jobs"]
    steps = jobs["quick-and-docs"]["steps"]
    selected, = (s for s in steps if s.get("run") == "task " + task)
    assert selected["timeout-minutes"] <= 5
    assert steps.index(selected) < next(i for i, s in enumerate(steps) if s.get("run") == "task lite:docs:assurance:check")
    policy, = (s for s in jobs["isolated-devpc-qualification"]["steps"]
               if "test_app_resource_operator_install_requires_temporary_access" in s.get("run", ""))
    assert policy["timeout-minutes"] <= 2 and policy["run"].startswith("opa test security/policies/opa/pocketlab ")
    for step in (selected, policy):
        assert set(step) == {"name", "run", "timeout-minutes"}
        assert all(word not in step["run"] for word in ("secrets.", "ssh", "adb ", "http:", "https:", "approval"))
    command, = docs.taskfiles(src)[task]["commands"]
    assert "--timeout=45" in command and "CLI_ARGS" not in command
    for scenario in src.literal(cases, "OBSERVATIONS"):
        module, symbol, _ = links[scenario]
        assert f"tests/backend/test_lite_{module}.py::test_{symbol}" in command


def test_receipt_inputs_topology_and_routes(tracked):
    source = Sources(tracked)
    page = docs.build(source, render=fake)[docs.DOC]
    for key in ("lane-evidence", "schema-lane-receipt", "receipt-owners",
                "flow-lane-origin", "flow-hosted-scope", "flow-release-boundary"):
        assert page.count("{#" + key + "}") == 1
    for text in ("lanes:current", "package:current", "PR_INTEGRATION", "ARTIFACT_BOUND",
                 "POCKETLAB_LANE_RECEIPTS=1", "lite:dev:assurance:receipts:regression"):
        assert text in page
    assert docs.GUIDE + "qualification-receipts.md" in source.digests
    for name in (docs.LANE_SCHEMA, docs.CI, "scripts/dev/lite/release_scope_hold.py"):
        assert name in source.digests
        with pytest.raises(ValueError):
            docs.receipt_reference(Sources(tracked - {name}))
    assert "10_000_000" in (ROOT / "scripts/docs/knowledge/generate_codebase_map.py").read_text()
