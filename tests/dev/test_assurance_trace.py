"""Only in-memory events, no transport or storage activation."""
import asyncio
from dataclasses import replace
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_inputs as inputs
from assurance_plan import schema
from assurance_source import canonical, digest
import assurance_trace as trace

S = trace.Scope("a" * 24, digest("case"), 1, "fixture", "fixture", "1" * 40, "2" * 40, digest("receipt"))


def test_links_preserve_delivery_and_do_not_guess_ack():
    with trace.capture(S):
        trace.observe(S, "projection", generation=8, event_id="evt")
        trace.observe(S, "assertion", "FAIL", generation=8)
        trace.envelope(S, {"schema_version": 2, "id": "evt", "event_id": "evt",
                           "trace_id": "edge", "correlation_id": "edge",
                           "data": {"command_id": "cmd", "ignored": "sensitive-canary"}})
        trace.observe(S, "worker", event_id="evt", delivery=1)
        trace.observe(S, "worker", event_id="evt", delivery=2)
        trace.observe(S, "command", command_id="cmd", trace_id="edge")
        trace.observe(S, "policy", request_id="request")
        trace.observe(S, "api", request_id="request", command_id="cmd")
        value = trace.project()
        schema(ROOT, "trace", value)
        rows = value["nodes"]
        assert rows[0]["parent"] == rows[2]["id"] and rows[1]["parent"] == rows[0]["id"]
        assert rows[2]["parent"] == rows[5]["id"] and rows[6]["parent"] == rows[7]["id"]
        assert "ack" in value["missing"] and value["completeness"] == "PARTIAL"
        assert b"sensitive-canary" not in canonical(value)
        assert trace.envelope(S, {"id": "evt"})
        assert trace.project()["nodes"][0]["relation"] == "ambiguous"
        assert not trace.envelope(S, {"id": "evt", "event_id": "different"})
        assert not trace.envelope(S, {"schema_version": 3})
        assert trace.project()["rejected"] == 2


def test_async_scope_and_cancellation():
    async def one(attempt):
        with trace.capture(replace(S, attempt=attempt)) as scope:
            trace.observe(scope, "runner", case="case", elapsed=True)
            await asyncio.sleep(0)
            assert not trace.observe(replace(scope, run="f" * 24), "runner")
            assert not trace.observe(replace(scope, tree="b" * 40), "runner")
            assert not trace.observe(scope, "api", proof="sensitive-canary")
            assert trace.project()["rejected"] == 3
            return trace.project()["nodes"][0]["id"]

    async def siblings():
        with trace.capture(S):
            results = await asyncio.gather(one(1), one(2))
            assert len(set(results)) == 2 and not trace.project()["nodes"]

    asyncio.run(siblings())
    with pytest.raises(KeyboardInterrupt), trace.capture(S):
        raise KeyboardInterrupt
    assert not trace.observe(S, "runner")
    with pytest.raises(ValueError):
        replace(S, run="../invalid")


def test_budget_and_original_failure(monkeypatch):
    with trace.capture(S):
        for _ in range(130):
            trace.observe(S, "runner")
        assert trace.project()["truncated"] and len(trace.project()["nodes"]) == 128
        assert trace.project() == trace.project()
        monkeypatch.setattr(trace, "project", lambda: 1 / 0)
        with pytest.raises(AssertionError, match="original"):
            try:
                raise AssertionError("original")
            finally:
                assert trace.snapshot() is None


def test_playwright_selection_requires_report_digest(monkeypatch):
    raw = canonical(dict(config=dict(metadata={"pocketlab_lite_mode": "mocked"}),
                         suites=[dict(specs=[dict(id="spec", tests=[dict(projectId="mobile", results=[
                             dict(retry=0, duration=50, status="failed", attachments=[
                                 dict(name="trace", path="/private-canary")]),
                             dict(retry=1, duration=30, status="passed")])])])]))
    monkeypatch.setattr(inputs, "read_owned", lambda *args: raw)
    case = digest(["spec", "mobile"])
    value = inputs.trace(ROOT, "playwright", digest(raw), case, 1)
    assert value["nodes"][1]["status"] == "FAIL"
    assert value["scope"]["target"] == "mocked" and not value["execution_authorization"]
    assert b"private-canary" not in canonical(value)
    assert inputs.trace(ROOT, "playwright", digest(raw), case, 2)["nodes"][1]["status"] == "PASS"
    with pytest.raises(ValueError):
        inputs.trace(ROOT, "playwright", "e" * 64, case, 1)
