"""Closed report dialects, negative custody and explicit comparability."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance as cli
import assurance_inputs as inputs
import assurance_results as results
from assurance_source import canonical, digest


def browser(statuses=("failed", "passed")):
    return canonical(dict(config=dict(metadata={"pocketlab_lite_mode": "mocked"}),
                          suites=[dict(specs=[dict(id="spec", tests=[dict(projectName="mobile", results=[
                              dict(retry=i, duration=37, status=s, error={"message": "private-canary"})
                              for i, s in enumerate(statuses)])])])]))


def test_health_and_clean_advisory(monkeypatch, capsys):
    raw = browser()
    monkeypatch.setattr(results, "read_owned", lambda *args: raw)
    assert cli.main(["reproduce", "--report", "playwright", "--format", "json"]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["health"]["retry_signals"] == value["health"]["eventual_pass"] == 1
    assert value["health"]["first_pass"] == 0 and value["health"]["retries"] == 1
    assert value["rows"][0]["native"] == "FAILED" and value["meta"]["receipt"] == digest(raw)
    assert value["recipes"][0]["advisory"] == ["task", "lite:dev:assurance:doctor", "--", "--lane", "mocked"]
    assert not value["recipes"][0]["dispatch"] and b"private-canary" not in canonical(value)
    assert cli.main(["results:compare", "--report", "playwright", "--format", "text"]) == 0
    assert "INCOMPARABLE" in capsys.readouterr().out


def test_formats_keep_native_exits_and_skip():
    junit = b'<testsuite><testcase name="skip"><skipped/></testcase><testcase name="fail"><failure type="AssertionError">private-canary</failure></testcase></testsuite>'
    for kind in ("pytest", "junit"):
        value = results.adapt(ROOT, kind, "", junit)
        assert value["health"]["outcomes"] == {"SKIPPED": 1, "FAIL": 1}
        assert b"private-canary" not in canonical(value)
    value = results.adapt(ROOT, "vitest", "", canonical(dict(success=False, testResults=[
        dict(name="/private-canary/file", assertionResults=[dict(fullName="case", status="failed")])])))
    assert value["rows"][0]["status"] == "FAIL"
    raw = canonical(dict(schema_version=2, platform={}, source_commit=None, commands=[
        dict(name="n", result="failed", exit_code=7, command=["private-canary"])]))
    value = results.adapt(ROOT, "validation", "", raw)
    assert value["rows"][0]["exit_code"] == 7 and b"private-canary" not in canonical(value)
    raw = canonical(dict(uuid="id", stage="finished", testCaseId="cmd", status="failed", start=1, stop=4,
                         fullName="Pocket Lab Lite validation::cmd", labels=[
                             dict(name="suite", value="Pocket Lab Lite"), dict(name="sourceCommit", value=None)]))
    assert results.adapt(ROOT, "allure", "id", raw)["rows"][0]["duration_ms"] == 3


def test_unified_security_and_controller(monkeypatch):
    monkeypatch.setattr(results, "checkout", lambda root, commit: (commit, "a" * 40))
    monkeypatch.setattr(inputs, "checkout", results.checkout)
    key = "1" * 24
    raw = canonical(dict(qualification_id=key, source_sha="2" * 40, runtime_sha="2" * 40,
                         sanitized=True, raw_output_persisted=False, schema_version="1.0.0", registry_hashes={},
                         phone_runs={}, toolchain_suites={"smoke": dict(status="BLOCKED", finding_count=3)},
                         cleanup={"status": "PASS"}))
    value = results.adapt(ROOT, "security", key, raw)
    assert value["meta"]["resources"]["findings"] == 3
    assert value["health"]["outcomes"]["BLOCKED"] == 1
    doc = dict(schema="pocketlab.coordinated-runtime-qualification/v2", run_id=key,
               production_execution=False, candidate_sha="2" * 40, status="BLOCKED", phase="cleaned",
               cleanup=dict(status="PASS"), reason_code="owner_authorization_required")
    value = results.adapt(ROOT, "controller", key, canonical(doc))
    assert value["meta"]["original"] == "BLOCKED"
    assert any(r["category"] == "POLICY" for r in value["rows"])
    with pytest.raises(ValueError):
        results.adapt(ROOT, "controller", "3" * 24, canonical(doc))


@pytest.mark.parametrize("raw", [b'<!DOCTYPE a [<!ENTITY b SYSTEM "file:///x">]><testsuite/>',
                                 b"\x00<test/>", b"<testsuite", b"<bad/>", b"x" * 2_000_001])
def test_xml_refusal(raw):
    with pytest.raises(ValueError):
        results.adapt(ROOT, "pytest", "", raw)


@pytest.mark.parametrize("raw", [b"[]", b'{"x":0,"x":1}', b'{"x":NaN}', b"{", b"0" * 2_000_001])
def test_malformed_json(raw):
    with pytest.raises(ValueError):
        inputs.parse_json(raw)


def test_no_traversal_or_alias(tmp_path):
    with pytest.raises(ValueError):
        inputs.read_owned(tmp_path, "controller", "../foreign")
    target = tmp_path / ".pocketlab-dev/validation"
    target.mkdir(parents=True)
    other = tmp_path / "private"
    other.write_bytes(browser())
    path = target / inputs.FILES["playwright"]
    path.symlink_to(other)
    with pytest.raises((ValueError, OSError)):
        inputs.read_owned(tmp_path, "playwright", "")
    path.unlink()
    path.hardlink_to(other)
    with pytest.raises((ValueError, OSError)):
        inputs.read_owned(tmp_path, "playwright", "")


def sample(label, status, *, reason="UNKNOWN", attempt=1):
    meta = dict(owner="invariants", pins={p: digest(p) for p in results.PINS}, commit=label * 40,
                tree=label * 40, target="fixture", schema="fixture/v1", linkage="FIXTURE",
                receipt=digest(label), run=label * 24, incomplete=False, original=status)
    row = results.records("invariants", digest("case"), status, reason=reason, attempt=attempt)
    return results.aggregate(meta, [row])


@pytest.mark.parametrize("current,old,label", [("PASS", "FAIL", "RESOLVED"), ("FAIL", "PASS", "REGRESSED"),
                                              ("SKIPPED", "FAIL", "NOT_RUN_OR_UNASSESSED"),
                                              ("FAIL", "FAIL", "EXISTING"), ("PASS", "PASS", "UNCHANGED")])
def test_delta_requires_intent(current, old, label):
    a, b = sample("a", current), sample("b", old)
    assert not results.compare(a, b)["eligible"]
    assert results.compare(a, b, allow_source_change=True)["deltas"][0]["disposition"] == label
    for pin in results.PINS:
        changed = sample("b", old)
        changed["meta"]["pins"][pin] = digest("changed")
        assert not results.compare(a, changed, allow_source_change=True)["eligible"]


def test_missing_ambiguous_and_interrupted():
    assert "empty" in results.adapt(ROOT, "pytest", "", b"<testsuite/>")["meta"]["missing"]
    assert "incomplete" in sample("a", "PASS", attempt=2)["meta"]["missing"]
    assert sample("a", "INTERRUPTED")["rows"][0]["category"] == "INTERRUPTION"
    assert sample("a", "FAIL", reason="FileNotFoundError")["rows"][0]["category"] == "ENVIRONMENT"
    first = sample("a", "FAIL", reason="P4_RUN_PROCESS_OBSERVATION_UNCERTAIN")["rows"][0]
    assert first["category"] == "RESOURCE"
    assert first["fingerprint"] != sample("a", "FAIL")["rows"][0]["fingerprint"]
    assert sample("a", "FAIL", reason="/private-1")["rows"] == sample("a", "FAIL", reason="/private-2")["rows"]


def test_artifact_change_on_same_source_is_incomparable():
    a, b = sample("a", "PASS"), sample("b", "FAIL")
    b["meta"].update(commit=a["meta"]["commit"], tree=a["meta"]["tree"])
    a["meta"]["artifacts"], b["meta"]["artifacts"] = digest(1), digest(2)
    assert "artifact_change" in results.compare(a, b, allow_source_change=True)["reasons"]


def test_empty_missing_and_wrong_receipt_fail_closed(monkeypatch, capsys):
    with pytest.raises(ValueError):
        results.adapt(ROOT, "playwright", digest("other"), browser())
    monkeypatch.setattr(results, "read_owned", lambda *a: (_ for _ in ()).throw(FileNotFoundError()))
    assert cli.main(["results", "--report", "playwright", "--format", "json"]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "OBSERVATION_UNAVAILABLE"
