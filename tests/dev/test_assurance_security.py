"""Synthetic local evidence only. No scanners, network, service or credential dependencies."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance as cli
import assurance_controls as controls
import assurance_inputs as inputs
import assurance_results as results
import assurance_review as reviews
import assurance_security as app
from assurance_source import canonical, digest

RUN = "qualification-20250101T000000Z-1"
DEV = "devpc-20250101T000001Z-2"
TREE = "c" * 40
COMMIT = "a" * 40
PATH = "pocket-lab-final-structure/runtime/example.py"


@pytest.fixture(scope="module")
def registry():
    return controls.definitions(ROOT)


def finding(tool="bandit", severity="low"):
    row = dict(tool=tool, suite="standard", severity=severity, confidence="medium",
               runtime_target="local_server_host_only", finding_id="assurance-tool:" + digest(tool)[:32],
               safe_summary="private-canary", component="example")
    if tool == "bandit":
        row["static_v1"] = dict(path=PATH, rule="B101", line=4)
    if tool in app.SCA:
        row.update(advisory_key="PYSEC-2000-1|example", package_v1=dict(
            package="example", version="1.0", ecosystem="pypi",
            manifest="pocket-lab-final-structure/runtime/requirements.txt", aliases=["CVE-2000-0001"]))
    return row


@pytest.fixture
def sample(monkeypatch, registry):
    monkeypatch.setattr(results, "checkout", lambda root, sha: (sha, TREE))
    monkeypatch.setattr(app, "git", lambda *args: ("100644 blob " + TREE + "\t" + PATH + "\0").encode())
    rows = []
    for name, spec in registry["tools"].items():
        if "standard" in spec["suite_membership"]:
            rows.append(dict(suite="standard", tool_id=name, status="PASS", version="1.2.3",
                             execution_status="PASS", sanitized=True, duration_ms=0, exit_code=0,
                             parsed_v1=True, target=spec["fixed_target"], execution_lane=spec["execution_lane"],
                             findings=[finding()] if name == "bandit" else []))
    external = registry["suites"]["standard"]["external_scenarios"]
    scenarios = [dict(scenario_id=k, status="NOT_ASSESSED", observations=[], sanitized=True,
                      human_review_required=False, required_tools=[
                          t for t in registry["scenarios"][k].get("evidence_tools", [])
                          if registry["tools"][t]["execution_lane"] != "server_phone_worker"]) for k in external]
    meta = dict(qualification_id=DEV, status="PASS", registry_sha256=registry["hashes"]["tools"])
    parent = dict(schema_version="1.0.0", qualification_id=RUN, source_sha=COMMIT, runtime_sha=COMMIT,
                  runtime=dict(revision_sha=COMMIT), registry_hashes=registry["hashes"], phone_runs={},
                  started_at="2025-01-01T00:00:00Z", completed_at="2025-01-01T00:01:00Z",
                  toolchain_suites=dict(standard=dict(**meta, finding_count=1, scenario_count=len(external),
                                                    scenario_status_counts={"NOT_ASSESSED": len(external)})),
                  identity=dict(target_scope="local_server_host_only", purpose="security.assurance",
                                profile="security-assurance-runner"),
                  cleanup={"status": "PASS"}, raw_output_persisted=False, sanitized=True)
    data = dict(manifest=dict(**meta, suite="standard", source_sha=COMMIT, schema_version="1.0.0",
                              started_at="2025-01-01T00:00:01Z", completed_at="2025-01-01T00:00:50Z",
                              sanitized=True, raw_output_persisted=False),
                toolchain=dict(tools=rows, sanitized=True, source_v1=dict(commit=COMMIT, tree=TREE,
                               adapter=digest("adapter"), rules=digest("rules"))),
                scenarios=dict(scenarios=scenarios, sanitized=True),
                findings=dict(findings=[finding()], sanitized=True), runtime_tunnel={})
    parent["toolchain_suites"]["standard"]["members_sha256_v1"] = digest(data)
    return parent, data


def projected(registry, sample):
    parent, data = sample
    return app.project(ROOT, registry, RUN, "standard", canonical(parent), data, digest(data))


def test_bundle_and_selector(monkeypatch, sample):
    files = {k.replace("_", "-") + ".json": canonical(v) for k, v in sample[1].items()}
    files["checksums.json"] = canonical(dict(sanitized=True, **{
        k: "sha256:" + digest(canonical(v)) for k, v in sample[1].items()}))
    monkeypatch.setattr(app, "member", lambda root, directory, name: files[name])
    assert app.bundle(DEV, "standard")[0]["manifest"]["source_sha"] == COMMIT
    files["findings.json"] += b" "
    with pytest.raises(ValueError):
        app.bundle(DEV, "standard")
    for bad in ("../run", "/tmp", "unknown", DEV):
        with pytest.raises(ValueError):
            inputs.read_owned(ROOT, "security", bad)
    for raw in (b"{}", b'{"a":1,"a":1}', b"x" * (inputs.MAX_BYTES + 1)):
        with pytest.raises((ValueError, KeyError)):
            inputs.parse_json(raw)["manifest"]


@pytest.mark.parametrize("key,bad", [("qualification_id", RUN), ("suite", "deep"), ("schema_version", "2"),
                                   ("source_sha", None), ("registry_sha256", "0"*64), ("raw_output_persisted", True)])
def test_refuse_cross_binding(sample, registry, key, bad):
    sample[1]["manifest"][key] = bad
    sample[0]["toolchain_suites"]["standard"]["members_sha256_v1"] = digest(sample[1])
    with pytest.raises(ValueError):
        projected(registry, sample)


def test_target_scenarios_and_limits(registry, sample):
    report = projected(registry, sample)
    assert report["tools"]["bandit"]["duration_ms"] == 0
    assert report["tools"]["bandit"]["resource"]["cpu"] is None
    tool, spec = report["tools"]["bandit"], registry["tools"]["bandit"]
    assert app.follow_up(spec, tool) == "REVIEW_CONTRIBUTORS"
    assert app.follow_up(spec, dict(tool, timeout=True)) == "INSPECT_RESOURCE_LIMIT"
    assert app.follow_up(spec, None) == "EVIDENCE_REQUIRED"
    assert report["assessment"]["assessed"] == 0
    assert b"private-canary" not in canonical(report)
    sample[1]["toolchain"]["tools"][0]["target"] = "unknown"
    sample[0]["toolchain_suites"]["standard"]["members_sha256_v1"] = digest(sample[1])
    with pytest.raises(ValueError):
        projected(registry, sample)


def test_grouping_conflict_version_and_fallback(registry):
    left, right = finding("pip-audit"), finding("osv-scanner", "high")
    right["advisory_key"] = "CVE-2000-0001|example"
    def groups():
        return app.group(registry, "standard", [left, right], True)
    assert len(groups()) == 1
    group = next(iter(groups().values()))
    assert group["severity"] == "high" and group["conflicting"] and len(group["records"]) == 2
    assert group["applicability"] == "UNKNOWN"
    assert len(app.group(registry, "standard", [left, right], False)) == 2
    right["package_v1"]["version"] = "2"
    assert len(groups()) == 2
    right["package_v1"]["version"] = "1.0"
    right["package_v1"]["aliases"].append("CVE-2000-0002")
    assert len(groups()) == 2
    left, right = finding(), finding()
    right["static_v1"]["line"] += 1
    assert len(groups()) == 2
    left, right = finding("gitleaks", "other"), finding("playwright")
    assert len(groups()) == 2 and b"private-canary" not in canonical(groups())
    assert "unknown" in {v["severity"] for v in groups().values()}


@pytest.mark.parametrize("field,value", [("execution_status", "PARTIAL"), ("version", None),
                                        ("exit_code", 1), ("parsed_v1", False), ("target", None)])
def test_incomplete_execution_cannot_clear_static_evidence(sample, registry, field, value):
    row = next(r for r in sample[1]["toolchain"]["tools"] if r["tool_id"] == "bandit")
    if value is None:
        row.pop(field)
    else:
        row[field] = value
    assert not app.execution(row, registry["tools"]["bandit"])["comparable"]


def test_manual_and_stale_controls(registry):
    states = {k: "PASS" for row in controls.MAPPING for k in row[3]}
    def results(current=True):
        return [r["status"] for r in controls.assess(registry, states, current=current)["controls"]]
    assert results() == ["PARTIAL", "PARTIAL", "PASS"]
    assert set(results(False)) == {"STALE"}
    states["recovery-object-authorization"] = "FAIL"
    assert results()[-1] == "FAIL"
    threats = json.loads((ROOT / controls.THREATS).read_text())
    for rows in (controls.MAPPING * 2, [("8.2.2", "CTRL-API-CONTROL", "API", ("missing",), "x", None)]):
        with pytest.raises(ValueError):
            controls.validate(rows, registry["scenarios"], registry["tools"], threats)


def pair(origin):
    current = deepcopy(origin)
    current["scope"].update(run=digest("other"), completed="2025-01-02T00:00:00Z",
                            receipt=digest("current"), commit="b"*40, tree="d"*40)
    current["scope"]["producer"].update(commit="b"*40, tree="d"*40)
    current["groups"] = {}
    return current


def test_deltas(sample, registry):
    old = projected(registry, sample)
    key = next(iter(old["groups"]))
    new = pair(old)
    def state():
        return app.delta(new, old, True)[key]["state"]
    assert state() == "RESOLVED"
    assert app.delta(new, old, False)[key]["state"] == "INCOMPARABLE"
    new["groups"] = old["groups"]
    assert state() == "UNCHANGED"
    new["scope"]["producer"]["rules"] = digest("changed")
    assert state() == "INCOMPARABLE"
    new = pair(old)
    new["tools"]["bandit"]["comparable"] = False
    assert state() == "INCOMPARABLE"
    new = pair(old)
    new["tools"].pop("bandit")
    assert state() == "INCOMPARABLE"


def test_scoped_proposal_and_retest(registry, sample, monkeypatch):
    old = projected(registry, sample)
    key = next(iter(old["groups"]))
    current = pair(old)
    note = dict(schema_version="assurance-review/v1", execution_authorization=False,
                scope=reviews.binding(old, key), group=key, events=[])
    def add(state, **kwargs):
        events = note["events"]
        event = dict(previous=digest([note["scope"], events[-1]]) if events else None, state=state,
                     created="2025-01-01T00:30:00Z", expires=None, reason="FIX_REQUIRED",
                     reviewer=digest("local"), evidence=digest("review"), fix=None, tests=None)
        events.append({**event, **kwargs})
    def view(now):
        return reviews.review(ROOT, note, old, now, app.delta(now, old, True))
    add("UNDER_REVIEW")
    add("CONFIRMED")
    add("EXCEPTION_PROPOSED", reason="COMPENSATING_CONTROL", expires="2025-01-02T01:00:00Z")
    assert view(old)["state"] == "REOPENED"
    note["events"][-1]["state"] = "ACCEPTED_EXCEPTION"
    with pytest.raises(ValueError):
        view(old)
    note["events"].pop()
    add("REMEDIATION_PLANNED")
    raw = canonical(dict(schema_version=2, source_commit="b"*40, platform={}, commands=[
        dict(name=n, result="passed", exit_code=0, source_commit="b"*40,
             p4_source_tree="d"*40, p4_source_identity_stable=True) for n in ("positive", "negative")]))
    monkeypatch.setattr(reviews, "read_owned", lambda *args: raw)
    monkeypatch.setattr(results, "checkout", lambda root, sha: (sha, "d"*40))
    add("FIX_PROPOSED", reason="RETEST", fix="b"*40,
        tests=dict(positive=digest("positive"), negative=digest("negative"), receipt=digest(raw)))
    assert view(old)["state"] == "FIX_PROPOSED"
    assert view(current)["state"] == "VERIFIED_RESOLVED" and not view(current)["approved"]
    mixed = json.loads(raw)
    mixed["commands"][0]["p4_source_identity_stable"] = False
    raw = canonical(mixed)
    note["events"][-1]["tests"]["receipt"] = digest(raw)
    assert view(current)["state"] == "REOPENED"
    current["groups"] = old["groups"]
    assert view(current)["state"] == "REOPENED"
    note["events"][0]["reason"] = "INVESTIGATE"
    with pytest.raises(ValueError):
        view(current)


def test_local_projection_and_no_dispatch(sample, registry, monkeypatch, capsys):
    report = projected(registry, sample)
    monkeypatch.setattr(app, "git", lambda *args: ("100644 blob " + TREE + "\t" + PATH + "\0").encode())
    first = app.sarif(ROOT, report)
    assert first == app.sarif(ROOT, report) and first["version"] == "2.1.0"
    assert len(first["runs"][0]["results"]) == 1 and b"private-canary" not in canonical(first)
    from assurance_plan import schema
    leak = deepcopy(first)
    leak["runs"][0]["results"][0]["snippet"] = "private-canary"
    with pytest.raises(ValueError):
        schema(ROOT, "sarif", leak)
    excessive = deepcopy(report)
    excessive["groups"] = {str(i): next(iter(report["groups"].values())) for i in range(129)}
    with pytest.raises(ValueError):
        app.sarif(ROOT, excessive)
    monkeypatch.setattr(app, "load", lambda *args: report)
    for route in app.COMMANDS:
        assert cli.main([route, "--run", RUN, "--format", "json"]) == 0
        out = json.loads(capsys.readouterr().out)
        assert not out.get("execution_authorization") and b"private-canary" not in canonical(out)
    for fmt in ("text", "rich"):
        assert cli.main(["security:coverage", "--format", fmt]) == 0
        assert "ASVS" in capsys.readouterr().out
    for path in ("/private/file.py", "../x.py", "pocket-lab-final-structure/../x.py"):
        row = finding()
        row["static_v1"]["path"] = path
        with pytest.raises(ValueError):
            app.coordinate(row)


def test_unpinned_legacy_and_substitution(sample, registry):
    parent, data = sample
    original = deepcopy(parent)
    parent["toolchain_suites"]["standard"].pop("members_sha256_v1")
    data["toolchain"].pop("source_v1")
    old = projected(registry, sample)
    assert not old["scope"]["linked"] and old["counts"]["native"] == 1
    assert PATH.encode() not in canonical(old)
    with pytest.raises(ValueError):
        app.sarif(ROOT, old)
    with pytest.raises(ValueError):
        projected(registry, (original, data))


def test_moved_finding_cannot_verify_absence(registry, sample):
    old = projected(registry, sample)
    key = next(iter(old["groups"]))
    current = pair(old)
    moved = finding()
    moved["static_v1"]["line"] += 1
    current["groups"] = app.group(registry, "standard", [moved], True)
    assert "POSSIBLE_MOVED_FINDING" in app.delta(current, old, True)[key]["reasons"]


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_read_discovery_and_no_live_invocation(shell, capsys):
    assert cli.main(["completion", "--shell", shell]) == 0
    script = capsys.readouterr().out
    assert "lite:dev:assurance:security:coverage" in script and "lite:dev:assurance:edge:matrix" in script
    assert "lite:security:assurance:adversarial" not in script
    assert cli.main(["security:overview", "--format", "json"]) == 0
    view = json.loads(capsys.readouterr().out)
    assert view["scope"] is None and all(r["observation"] is None for r in view["tools"])
    assert not view["execution_authorization"]
