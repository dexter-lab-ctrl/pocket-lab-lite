"""Bounded independent oracle for health, provenance and first failing prefix."""
from pathlib import Path
import json
import sys
from xml.etree import ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_invariants as model
import assurance_results as results
import assurance_trace as trace
from assurance_source import digest


@pytest.mark.parametrize("seed", model.SEEDS)
def test_assurance_attempt_model(seed, record_property):
    steps = model.sequence(seed, (0, 1, 2), (1, 0, 2))
    assert steps == model.sequence(seed, (0, 1, 2), (1, 0, 2))
    with model.example("INV-08", seed, steps, record_property) as (scope, actions):
        statuses = ["PASS", "FAIL", "SKIPPED"]
        meta = dict(pins={}, commit=None, tree=None, original=None, incomplete=False)
        rows = []
        for n, code in enumerate(actions, 1):
            rows.insert(0, results.records("playwright", scope.case, statuses[code], attempt=n))
            health = results.aggregate(meta, rows)["health"]
            assert health["observed"] == 1 and health["retries"] == n - 1
            assert health["first_pass"] == 0 and health["eventual_pass"] == int(code == 0)
            assert health["retry_signals"] == int(code == 0)
            assert not trace.observe(scope, "browser", auth_proof="private-canary")
        result = results.aggregate(meta, rows + [rows[0]])
        assert "incomplete" in result["meta"]["missing"] and not result["health"]["eventual_pass"]


def test_prefix_reduction_and_junit_link():
    props = {}
    with pytest.raises(AssertionError, match="original"):
        with model.example("INV-08", 682, (0, 1, 2), props.__setitem__) as (_, actions):
            for action in actions:
                assert action != 1, "original"
    info = json.loads(props["pocketlab.assurance"])
    assert info["failing_prefix"] == [0, 1] and info["result"]["status"] == "FAIL"
    suite = ET.Element("testsuite")
    case = ET.SubElement(suite, "testcase", name="case")
    ET.SubElement(case, "failure", type="AssertionError")
    ET.SubElement(ET.SubElement(case, "properties"), "property",
                  name="pocketlab.assurance", value=props["pocketlab.assurance"])
    ET.SubElement(case.find("properties"), "property", name="pocketlab.timeline",
                  value=props["pocketlab.timeline"])
    links = []
    row, = results.junit(ET.tostring(suite), "pytest", timelines=links)
    _, scope, identity, encoded = links[0]
    timeline = json.loads(encoded)
    assert trace.restore_fixture(ROOT, scope, identity, timeline) == timeline
    timeline["nodes"][0]["owner"] = "unreviewed"
    with pytest.raises(ValueError):
        trace.restore_fixture(ROOT, scope, identity, timeline)
    assert row["trace"] == info["result"]["trace"] and row["status"] == "FAIL"


def test_closed_rules_and_privacy():
    assert set(model.INVARIANTS) == {f"INV-{i:02}" for i in range(1, 11)}
    for _, owner, test in model.INVARIANTS.values():
        assert (ROOT / owner).is_file() and (ROOT / test).is_file()
    with pytest.raises(ValueError):
        model.sequence(7, (1, 2))
    with pytest.raises(ValueError):
        trace.guarded({"bad": "Bearer " + "example" * 3})
    with pytest.raises(ValueError):
        trace.Scope("e"*24, digest("case"), 1, "fixture", "production", None, None, digest("bad"))
