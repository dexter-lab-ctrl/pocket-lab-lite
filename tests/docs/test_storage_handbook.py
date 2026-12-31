"""Offline contract cases for the documentation adapter. Never import storage engines."""
from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys

import jsonschema
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/docs"))
sys.path.insert(0, str(ROOT / "scripts/docs/graphviz"))
from storage.generate import (MANIFEST, OUTPUT_LIMIT, TITLES, bounded, build, check_examples,
                              publish, sha, verify_links, reconcile_catalog)
from storage.commands import EFFECTS, anchor, inventory
from storage.source import (BASE, CONTRACT, DEV, MODEL, Metadata, Sources, clean, exact,
                            selected, taskfiles, validate_model)
from storage.views import (ART, DOC, SAMPLES, ddl, diagram_assets, preflight_states,
                           reason_index, samples, settings)
from enterprise.documentation_ia_core import _owner
from knowledge.generate_codebase_map import build_browser_projection
from architecture_pages import _diagram
import generate_lite_diagrams
import graphviz_renderer


@pytest.fixture(scope="module")
def tracked():
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return raw.decode().rstrip("\0").split("\0")


@pytest.fixture
def src(tracked):
    return Sources(tracked)


@pytest.fixture(scope="module")
def commands(tracked):
    return inventory(Sources(tracked))


def fake_diagrams(key, view, components):
    # No external renderer required for Q1. Q2 exercises real DOT, icons and SVG.
    assert view["edges"] and components
    return {ART + key + "/" + theme + "." + ext: theme + key + "\n"
            for theme in ("light", "dark") for ext in ("dot", "svg")}


@pytest.fixture(scope="module")
def projected(tracked):
    return build(Sources(tracked), strict=True, render=fake_diagrams)


def test_independent_task_census_and_call_closure(src, commands):
    # Independent reading of today's flattened includes, without fixture counts.
    root = yaml.safe_load(src.read("Taskfile.yml"))
    definitions = dict(root["tasks"])
    for item in root["includes"].values():
        assert item["flatten"] is True
        child = yaml.safe_load(src.read(Path(item["taskfile"]).as_posix()))
        assert not child.get("includes")
        assert not set(definitions).intersection(child["tasks"])
        definitions.update(child["tasks"])
    direct = {k for k in definitions if k == BASE or k.startswith(BASE + ":")}
    assert direct == {k for k in commands if exact(k)}
    assert BASE in direct
    for name, row in commands.items():
        definition = definitions[name]
        assert row["effect"] in EFFECTS and row["effect"] != "unknown"
        assert row["aliases"] == definition.get("aliases", [])
        assert row["internal"] == bool(definition.get("internal"))
        assert set(row["deps"]) <= commands.keys()
        assert row["source"] in src.tracked
    assert commands["lite:dev:scratch:prepare"]["internal"]
    assert BASE + ":policy:validate" in commands[BASE + ":p2:regression"]["deps"]
    assert "lite:test:docs" in commands and "lite:release:dry-run" in commands
    assert len({anchor(k) for k in commands}) == len(commands)


def sandbox(tmp_path, task_text, child=None):
    inputs = {"Taskfile.yml": task_text, MODEL: "review: {Taskfile.yml: pending}\n"}
    if child:
        inputs["tasks/Taskfile.fixture.yml"] = child
    for name, data in inputs.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")
    return Sources(inputs, tmp_path)


def test_include_inheritance_and_alias_dependency(tmp_path):
    src = sandbox(tmp_path, """
includes:
  lite:dev:storage: {taskfile: tasks/Taskfile.fixture.yml, internal: true}
tasks:
  other: {desc: Other, cmds: [echo]}
""", """
tasks:
  inspection: {desc: View, aliases: [inspect], deps: [':other']}
  summary: {desc: Browse, cmds: [{task: inspect}]}
""")
    rows = selected(taskfiles(src))
    assert rows[BASE + ":inspection"]["internal"]
    assert rows[BASE + ":summary"]["deps"] == [BASE + ":inspection"]
    assert rows[BASE + ":inspection"]["deps"] == ["other"]
    assert rows[BASE + ":inspection"]["aliases"] == [BASE + ":inspect"]


@pytest.mark.parametrize("body", [
    "  lite:dev:storage: {cmds: [echo]}",
    "  lite:dev:storage: {desc: ' ', cmds: [echo]}",
    "  lite:dev:storage: {desc: x, aliases: broken}",
    "  lite:dev:storage: {desc: x, aliases: ['lite:dev:storage']}",
    "  lite:dev:storage: {desc: x, internal: unknown}",
    "  lite:dev:storage: {desc: x, deps: [missing]}",
    "  lite:dev:storage: {desc: x, deps: ['lite:dev:storage']}",
    "  lite:dev:storage: {desc: x}\n  lite:dev:storage: {desc: y}",
    "  lite:dev:storage: {desc: x, desc: y}",
])
def test_reject_bad_task_sources(tmp_path, body):
    src = sandbox(tmp_path, "tasks:\n" + body)
    with pytest.raises(ValueError):
        inventory(src, strict=False)


@pytest.mark.parametrize("bad", ["x: &value [1]\ny: *value", "x: !!python/object:builtins.dict {}"])
def test_no_yaml_alias_or_python_object(bad):
    with pytest.raises((ValueError, yaml.YAMLError)):
        yaml.load(bad, Loader=Metadata)


def test_new_command_discovered_without_execution_and_fails_review(tmp_path, monkeypatch):
    src = sandbox(tmp_path, """
tasks:
  lite:dev:storage:new:
    desc: View
    cmds: ['{{.DYNAMIC}} $(unknown_program)']
""")
    def deny(*args, **kwargs):
        pytest.fail("A discovery path tried to evaluate the Task")
    monkeypatch.setattr(subprocess, "Popen", deny)
    monkeypatch.setattr(os, "system", deny)
    name = BASE + ":new"
    assert inventory(src, strict=False)[name]["effect"] == "unknown"
    with pytest.raises(ValueError, match="Unreviewed task"):
        inventory(src)
    assert src.reviewed(src.yaml(MODEL)["review"]) == ["Taskfile.yml"]


def test_parser_boundaries_and_effects(commands):
    def row(suffix):
        return commands[BASE + ":" + suffix]
    assert row("doctor")["forwarding"] == "quoted"
    assert set(row("doctor")["options"]) == {"json", "format"}
    assert row("preflight")["options"]["producer"]["required"]
    assert "source-packaging" in row("preflight")["options"]["producer"]["choices"]
    assert row("insights")["options"]["days"]["default"] == 7
    assert row("inventory")["options"]["namespace"]["repeat"]
    assert "interactive" in row("alerts")["options"]
    assert "interactive" not in row("notifications:status")["options"]
    assert row("p5:r03:reconcile")["options"]["reservation"]["required"]
    assert "json" not in row("p5:r03:reconcile")["options"]
    assert row("p5:r04:enroll")["options"] == {}
    assert row("p4:source:managed")["effect"] == "work"
    assert row("maintenance:observe")["effect"] == "refresh"
    assert row("maintenance:pause")["effect"] == "config"
    assert row("alerts:acknowledge")["effect"] == "ack"
    assert row("notifications:test")["effect"] == "send"
    assert row("p5:r03:retained-incomplete:execute")["effect"] == "approve"
    assert row("p4:qualification:real-case")["effect"] == "protected"
    assert commands["lite:dev:qualification:p5:authorize"]["effect"] == "admin"


@pytest.mark.parametrize("line", [
    "maintenance:observe", "notifications:test", "p5:r04:enroll", "p4:browser:managed",
    "p5:r03:retained-incomplete:execute", "doctor -- --interactive", "doctor -- --format xml",
    "doctor -- --format text --json", "doctor -- --json --json", "alerts -- --page 0",
    "help -- --search", "preflight", "preflight -- --producer docs", "insights -- --days 8",
    "alerts -- --severity arbitrary", "doctor | cat", "doctor $(echo)", "unknown",
])
def test_reject_unsafe_examples(line, commands):
    with pytest.raises(ValueError):
        check_examples("    ```bash\n    task " + BASE + ":" + line + "\n    ```", commands)


def test_claim_bindings_and_diagram_types(src):
    model = validate_model(src, src.yaml(MODEL))
    assert not src.reviewed(model["review"])
    assert all("edges" in v for v in model["maps"].values())
    assert all(v["refs"] and v["steps"] for v in model["flows"].values())
    assert {e[0] for e in model["evidence"]} >= set(range(664, 681))
    assert any(e[0] == 669 and e[7] == "partial" for e in model["evidence"])


def test_diagram_caption_preserves_terminal_punctuation():
    punctuated = _diagram("context", "Storage boundary.", storage=True)
    plain = _diagram("context", "Storage boundary", storage=True)
    assert "<figcaption>Storage boundary. <a" in punctuated
    assert "<figcaption>Storage boundary. <a" in plain
    assert ".. <a" not in punctuated + plain


def test_graphviz_headers_are_version_neutral_and_multiline_safe():
    one_line = (
        '<?xml version="1.0"?>\n'
        '<!-- Generated by graphviz version 2.43.0 (0) -->\n'
        '<!-- Title: example Pages: 1 -->\n'
        '<svg viewBox="0 0 10 10"><title>old</title><g /></svg>\n'
    )
    multiline = one_line.replace(
        '<!-- Generated by graphviz version 2.43.0 (0) -->',
        '<!-- Generated by graphviz version 14.1.2 (0)\n -->',
    )
    assert graphviz_renderer.strip_graphviz_headers(one_line) == (
        graphviz_renderer.strip_graphviz_headers(multiline)
    )
    normalized = generate_lite_diagrams.normalize_svg(
        multiline, title="Example", description="Description", key="example", theme="light"
    )
    assert "Generated by graphviz version" not in normalized
    assert "<!-- Title:" not in normalized
    assert "\n -->" not in normalized
    assert '<title id="pocketlab-example-light-title">Example</title>' in normalized


def test_reusable_storage_svg_accepts_renderer_version_but_rejects_drift(tmp_path):
    svg_path = ROOT / ART / "context/light.svg"
    dot_path = ROOT / ART / "context/light.dot"
    svg = svg_path.read_text(encoding="utf-8")
    fingerprint = graphviz_renderer._svg_source_fingerprint(dot_path.read_text(encoding="utf-8"))

    alternate_renderer = tmp_path / "alternate.svg"
    alternate_renderer.write_text(svg.replace("14.1.2", "2.43.0"), encoding="utf-8")
    assert graphviz_renderer._read_reusable_svg(alternate_renderer, fingerprint) == (
        alternate_renderer.read_text(encoding="utf-8")
    )

    stale = tmp_path / "stale.svg"
    stale.write_text(svg.replace(fingerprint, "0" * 64), encoding="utf-8")
    assert graphviz_renderer._read_reusable_svg(stale, fingerprint) is None
    assert graphviz_renderer._read_reusable_svg(tmp_path / "missing.svg", fingerprint) is None

    modified = tmp_path / "modified.svg"
    modified.write_text(
        svg.replace('<use class="pl-node-icon__primary"', '<use class="pl-node-icon__modified"'),
        encoding="utf-8",
    )
    assert graphviz_renderer._read_reusable_svg(modified, fingerprint) is None


def test_storage_diagrams_reuse_valid_tracked_svgs_without_rendering(src, monkeypatch):
    model = validate_model(src, src.yaml(MODEL))

    def deny(*args, **kwargs):
        pytest.fail("A valid tracked storage SVG requested a fresh Graphviz render")

    monkeypatch.setattr(graphviz_renderer, "render_svg", deny)
    outputs = diagram_assets("context", model["maps"]["context"], model["components"])
    assert outputs[ART + "context/light.svg"] == (
        ROOT / ART / "context/light.svg"
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize("case", [
    "edge", "symbol", "owner", "unreachable", "duplicate", "version", "milestone",
    "claim", "status", "stale", "missing-review", "binding", "path",
])
def test_reject_malformed_relationships_and_stale_claims(src, case):
    model = src.yaml(MODEL)
    view = model["flows"]["observe"]
    evidence = next(row for row in model["evidence"] if row[0] == 680)
    if case == "edge":
        model["maps"]["context"]["edges"][0][2] = "nonexistent"
    elif case == "symbol":
        view["refs"] = ["storage_watch.no_such_symbol"]
    elif case == "owner":
        view["owner"] = "missing"
    elif case == "unreachable":
        view["steps"].append(["Separate", "isolated", "Unreachable"])
    elif case == "duplicate":
        view["steps"].append(view["steps"][0])
    elif case == "version":
        model["version"] += 1
    elif case == "milestone":
        model["evidence"].append(evidence)
    elif case == "claim":
        evidence[8] = "Fully qualified on all platforms"
    elif case == "status":
        evidence[7] = "production"
    elif case == "stale":
        evidence[9] = "Verified banner"
    elif case == "missing-review":
        del model["review"]["Taskfile.yml"]
    elif case == "binding":
        evidence[3] = "abridged"
    else:
        model["components"]["trust"][-1] = "scripts/dev/lite/nonexistent.py"
    with pytest.raises((ValueError, jsonschema.ValidationError)):
        validate_model(src, model)


def test_ide_and_preflight(src):
    rows = inventory(src)
    reconcile_catalog(src, rows)
    assert rows[BASE + ":maintenance:observe"]["editor"]
    assert set(preflight_states(src)) == {"proceed", "proceed_with_warning", "unknown", "blocked"}
    rows = inventory(src)
    rows[BASE + ":preflight"]["options"]["producer"]["choices"].append("unavailable")
    with pytest.raises(ValueError, match="IDE preflight"):
        reconcile_catalog(src, rows)


def test_policy_reason_ddl_and_fixture_contracts(src):
    config, _ = settings(src, "p5-maintenance")
    assert not config["automation_enabled"] and not config["schedule_enabled"]
    assert not config["automation_allowlist"]
    codes = reason_index(src)
    assert "WATCH_HOST_CRITICAL" in codes
    assert set(src.literal(DEV + "storage_terminal.py", "GUIDE")) <= codes.keys()
    for mod, pair in [("storage_watch_db", ("alert_events", "notification_deliveries")),
                      ("dev_storage_accounting_sqlite", ("proof_group", "proof_member"))]:
        tables, edges = ddl(src.literal(DEV + mod + ".py", "SCHEMA"))
        assert pair in edges and all(tables.values())
    for statement in ("DROP TABLE foo", "CREATE TABLE a (id INTEGER REFERENCES b(id))",
                      "CREATE TABLE a (v TEXT);CREATE TABLE a (v BLOB)"):
        with pytest.raises(ValueError):
            ddl(statement)
    examples = samples(src)
    assert examples["preflight"]["reservation_created"] is False
    assert examples["alerts"]["entries"] == []
    schema = src.json(CONTRACT + "storage-watch.schema.json")
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate(dict(examples["alerts"], execution_authorization=True))


def test_deterministic_static_projection_and_manifest(tracked, projected, monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail("Forbidden process, network or database access")
    for module, method in ((subprocess, "Popen"), (os, "system"), (socket, "create_connection"),
                           (socket.socket, "connect"), (sqlite3, "connect")):
        monkeypatch.setattr(module, method, deny)
    src = Sources(reversed(tracked))
    assert build(src, strict=True, render=fake_diagrams) == projected
    report = json.loads(projected[MANIFEST])
    assert report["pending_review"] == []
    assert report["outputs"] == {k: sha(v) for k, v in projected.items() if k != MANIFEST}
    assert report["storage_count"] == sum(exact(k) for k in report["tasks"])
    assert SAMPLES in report["inputs"]
    assert set(report["inputs"]) <= src.tracked
    assert not any(p.startswith((".pocketlab-dev/", "state/")) for p in report["inputs"])
    assert {DOC + key + ".md" for key in TITLES} == {p for p in projected if p.endswith(".md")}
    assert "stateDiagram-v2" in projected[DOC + "lifecycle.md"]
    assert projected[DOC + "data.md"].count("erDiagram") == 2
    for key in src.yaml(MODEL)["maps"]:
        for theme in ("light", "dark"):
            assert ART + key + "/" + theme + ".svg" in projected
    assert all(_owner(path[5:]) == "build-test" for path in projected if path.endswith(".md"))


def test_history_and_anchors(src, projected, commands):
    history = "docs/development/developer-storage-lifecycle.md"
    assert src.reviewed({history: "df53f2f64af8739e1dd8dab5012078e18f354721"}) == []
    assert _owner(history[5:]) == "build-test"
    verify_links(src, projected, commands)
    broken = projected.copy()
    page = DOC + "everyday.md"
    broken[page] = broken[page].replace("{#" + anchor(BASE + ":doctor") + "}", "")
    with pytest.raises(ValueError, match="anchor"):
        verify_links(src, broken, commands)
    for url in ("system.md#component-absent", "absent.md"):
        with pytest.raises(ValueError):
            verify_links(src, {**projected, page: projected[page] + "\n[broken](" + url + ")"}, commands)


@pytest.mark.parametrize("value", [
    "/" + "home/example/file", "/" + "mnt/x/private", "pass" + "word=" + "x" * 10,
    "gh" + "p_" + "x" * 18, "!" + "[file](https://example.invalid/image)", "<scr" + "ipt>",
])
def test_redaction(value):
    with pytest.raises(ValueError):
        clean(value)


def test_redaction_does_not_cross_option_table_lines():
    # Generated option tables can place a harmless option name and its type on
    # adjacent lines. Redaction must not treat that layout as a secret value.
    assert clean("token\n        INTEGER") == "token\n        INTEGER"


def test_output_scope_and_drift(tmp_path):
    path = DOC + "example.md"
    outputs = {path: "example\n"}
    publish(tmp_path, outputs, False)
    publish(tmp_path, outputs, True)
    (tmp_path / path).write_text("edited")
    with pytest.raises(ValueError, match="Stale"):
        publish(tmp_path, outputs, True)
    (tmp_path / DOC / "orphan.md").write_text("unowned")
    with pytest.raises(ValueError, match="Orphan"):
        publish(tmp_path, outputs, False)
    with pytest.raises(ValueError, match="budget"):
        bounded({path: "é" * (OUTPUT_LIMIT // 2 + 1)})


def test_untracked_unsafe_and_aliased_sources(tmp_path):
    with pytest.raises(ValueError):
        publish(tmp_path, {"docs/unrelated.md": "data"}, False)
    src = sandbox(tmp_path, "tasks: {}")
    for path in ("private.db", "tasks/../Taskfile.yml", ".pocketlab-dev/secrets"):
        with pytest.raises(ValueError):
            src.read(path)
    path = tmp_path / DOC / "a.md"
    path.parent.mkdir(parents=True)
    path.symlink_to(tmp_path / "Taskfile.yml")
    with pytest.raises(ValueError):
        publish(tmp_path, {DOC + "a.md": "unowned"}, False)
    assert src.read("Taskfile.yml") == "tasks: {}"


def test_lossless_browser_defaults():
    node = dict(id="file", path="docs/development/storage/index.md", kind="file", role="page",
                facets=[], facts={}, execution_owner="docs", architecture_refs=[], trust_boundaries=[],
                knowledge_refs=[], explanation=dict(confidence="verified", freshness_status="current",
                                                    purpose="Storage handbook"))
    model = dict(nodes=[node, dict(node, id="asset", path="icon.svg", facets=["icon"],
                                  facts=dict(generated=True, loc=5), architecture_refs=["brand"])],
                 indexes=dict(symbols_by_file={}, by_path={node["path"]: "file", "icon.svg": "asset"},
                              children_by_parent={}), relationships=[], topology=dict(external_entities={},
                 root_id="file"), statistics={}, documentation_health={}, capabilities={}, source_fingerprint="fixture")
    browser = build_browser_projection(model)
    for origin, sparse in zip(model["nodes"], browser["nodes"], strict=True):
        restored = {**browser["node_defaults"], **sparse}
        assert restored["arch"] == origin["architecture_refs"]
        assert restored["generated"] is bool(origin["facts"].get("generated"))
        assert restored["loc"] == origin["facts"].get("loc")
        assert restored["f"] == origin["facets"]
        assert restored["symbols"] == restored["knowledge"] == restored["boundaries"] == []
        assert restored["p"] == origin["path"]
        assert browser["indexes"]["search"][restored["id"]].startswith(origin["path"])
    assert browser["indexes"]["by_path"] == model["indexes"]["by_path"]


def test_storage_pipeline_order(src):
    tasks = src.yaml("tasks/Taskfile.docs.yml")["tasks"]
    def calls(name):
        return [cmd["task"] for cmd in tasks["lite:docs:" + name]["cmds"]
                if isinstance(cmd, dict) and "task" in cmd]
    order = calls("generate")
    assert order.index("lite:docs:architecture:generate") < order.index("lite:docs:storage:generate")
    assert order.index("lite:docs:storage:generate") < order.index("lite:docs:knowledge:generate")
    assert order[-1] == "lite:docs:codebase-map:generate"
    check = calls("check")
    if "lite:docs:storage:check" not in check:
        check = calls("check:steps")
    assert "lite:docs:storage:check" in check
    assert "lite:docs:storage:tests" in calls("storage:check")
    assert calls("sync") == ["lite:docs:generate", "lite:docs:check"]
