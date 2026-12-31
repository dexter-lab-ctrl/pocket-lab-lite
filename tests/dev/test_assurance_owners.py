"""Public CLI, retained validation history and narrow package projection doubles."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance
import assurance_readiness as ready
import assurance_receipts as lanes
import assurance_run as runner
import assurance_owners as owners
from assurance_source import digest
from test_assurance_readiness import seams, SOURCE, AS_OF, NOW, _plan
from test_assurance_receipts import facts


def test_public_owner_view_is_offline_and_has_no_authority(monkeypatch, seams, capsys):
    plan = _plan()
    plan["lanes"][0]["id"] = "backend"
    monkeypatch.setattr(ready, "build_plan", lambda *a: plan)
    monkeypatch.setattr(ready, "_github_api", lambda *a: pytest.fail("implicit network"))
    from test_assurance_receipts import synthetic
    start, result, _ = synthetic()
    first = lanes.seal(start, dict(result, exit_code=1))
    second = lanes.seal(dict(start, run="2"*24, started="2026-01-02T00:00:00Z"),
                        dict(result, ended="2026-01-02T00:00:01Z"))
    monkeypatch.setattr(owners, "local", lambda *a, **kw: ({"backend": [first, second]}, set()))
    assert assurance.main(["readiness", "--owner", "lanes:current", "--intent", "qualification",
                           "--format", "json"]) == 1
    output = capsys.readouterr().out
    assert "\x1b" not in output
    report = json.loads(output)
    lane = next(row for row in report["obligations"] if row["id"] == "lane:backend")
    assert lane["status"] == "VERIFIED" and lane["evidence"]["attempt_history"] == ["FAILED"]
    assert report["collection"]["network"] == "NOT_REQUESTED"
    assert report["execution_authorization"] is False
    assert {"ci:quick-and-docs"} == {row["id"] for row in report["blockers"]}


@pytest.mark.parametrize("selector", ["lanes:other", "controller:../x", "package:/tmp/a", "https://invalid"])
def test_no_general_import(selector):
    with pytest.raises(SystemExit):
        assurance.options(["readiness", "--owner", selector])


@pytest.mark.parametrize("status,expected", [("validated","VERIFIED"), ("skipped","PARTIAL"), ("failed","FAILED")])
def test_package_and_sbom_have_separate_results(monkeypatch, seams, status, expected):
    monkeypatch.setattr(owners, "package", lambda *a: dict(reference=digest("owner"), observed=AS_OF,
                        archive=digest("archive"), sbom=status, sbom_digest=digest("sbom"), size=123))
    evidence, collection = ready.collect_evidence(ROOT, "main", "HEAD", "release", as_of=AS_OF,
                                                  now=NOW, owner=["package:current"])
    report = ready.assess(ROOT, "main", "HEAD", "release", as_of=AS_OF, now=NOW,
                          evidence=evidence, collection=collection)
    ready.schema(ROOT, "readiness", report)
    rows = {row["id"]: row for row in report["obligations"]}
    assert rows["artifact:sbom"]["status"] == expected
    assert rows["artifact:source-package"]["evidence"]["evidence_class"] == "ARTIFACT_BOUND"
    assert report["identity"]["artifact"]["size"] == 123
    assert rows["owner:approval"]["status"] != "VERIFIED"
    assert report["execution_authorization"] is False


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="P3 descriptor custody")
def test_real_member_join_fails_closed_after_tampering(tmp_path, monkeypatch):
    contracts = tmp_path / "contracts/assurance"
    contracts.mkdir(parents=True)
    (tmp_path / lanes.SCHEMA).write_bytes((ROOT / lanes.SCHEMA).read_bytes())
    monkeypatch.setattr(owners, "definitions", lambda root: facts()["definition"])
    start = lanes.begin(tmp_path, facts())
    cases = dict(inventory=digest(["case"]), states="P", run=start["run"])
    with lanes.opened(tmp_path, start["checkout"], start["run"]) as (fd, _):
        lanes.store(fd, "cases", cases)
    lanes.finish(tmp_path, start, 0, True, runner.case_member(start, cases))
    grouped, incomplete = owners.local(tmp_path, SOURCE, lanes.utc())
    assert not incomplete and grouped["backend"][0]["status"] == "VERIFIED"
    report = tmp_path / lanes.DOMAIN / "lane-receipts" / start["checkout"] / start["run"] / "cases.json"
    report.write_bytes(b'{"status":"PASS"}')
    grouped, incomplete = owners.local(tmp_path, SOURCE, lanes.utc())
    assert not grouped and incomplete == {"backend"}


def test_retained_partial_does_not_refresh_owner_timestamp(monkeypatch, seams):
    received = "2026-01-01T00:00:00Z"
    monkeypatch.setattr(owners, "retained", lambda *a: (
        "platform:native", digest("physical sample"), "PASS", "PASS", received))
    selector = "physical:" + "a"*24
    evidence, collection = ready.collect_evidence(ROOT, "main", "HEAD", "release",
        as_of=AS_OF, now=NOW, owner=[selector])
    observation = evidence["requirements"]["platform:native"]
    assert observation["observed_at"] == received and observation["status"] == "PARTIAL"
    assert collection["sources"][0]["observed_at"] == AS_OF
    with pytest.raises(ValueError):
        ready.collect_evidence(ROOT, "main", "HEAD", "release", as_of=AS_OF,
                               now=NOW, owner=[selector, selector])


def test_single_and_grouped_observation_keep_same_terminal_history():
    value = {"reference": digest("id"), "digest": digest("member"), "attempt": 1,
             "status": "VERIFIED", "attempt_history": []}
    series = dict(value, attempt=2, attempt_history=["FAILED"])
    for first, second in [(value, series), (series, value)]:
        evidence = {"receipts": {"lane:isolated": first}}
        ready._join(evidence, {"receipts": {"lane:isolated": second}})
        assert evidence["receipts"]["lane:isolated"] == series
