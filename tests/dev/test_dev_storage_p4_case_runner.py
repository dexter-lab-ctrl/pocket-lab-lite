"""Future P4 bounded case collector tests; no actual real producer operations."""
from pathlib import Path
import hashlib
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import dev_storage_case_runner as runner


def test_capture_does_not_persist_raw_output(tmp_path):
    sentinel = b"password=private-fixture-sentinel\n"
    result, payload = runner.capture([sys.executable, "-c", "print('password=private-fixture-sentinel')"],
                                    cwd=tmp_path, env={}, seconds=5, output_limit=4096)
    assert result == "passed"
    assert payload["exit_code"] == 0
    assert payload["output_digest"] == hashlib.sha256(sentinel).hexdigest()
    assert payload["output_bytes"] == len(sentinel)
    assert "private-fixture-sentinel" not in str(payload)


def test_capture_output_budget_fails_closed(tmp_path):
    result, payload = runner.capture([sys.executable, "-c", "print('x' * 10000)"],
                                    cwd=tmp_path, env={}, seconds=5, output_limit=64)
    assert result != "passed"
    assert payload["output_complete"] is False
    assert payload["output_bytes"] == 64


def test_resource_observation_rejects_unavailable_and_limit_events():
    import pytest
    import dev_storage_case_evidence as cases
    import dev_storage_policy as p
    budget = cases.resource_limits({"resource_budget": {"seconds": 10}})
    row = {"filesystem_identity": "a" * 64, "free_bytes": 8 * 1024**3, "free_inodes": 10000}
    observed = {"schema_version": "pocketlab-lite.p4-case-resources/v1",
                "memory_limit_bytes": budget["memory_bytes"], "process_limit": budget["processes"],
                "population_drained": True, "oom_kills": 0, "process_limit_events": 0,
                "capacity_samples": 2, "cpu_usec": 1000, "peak_memory_bytes": 4096, "peak_processes": 1,
                "capacity_before": [row, row], "capacity_minimum_sampled": [row, row],
                "temporary_peak_bytes": None, "archive_restore_peak_bytes": None,
                "filesystem_peak_status": "unavailable_shared_filesystem"}
    cases.verify_resources(observed, budget)
    for patch in ({"population_drained": False}, {"oom_kills": 1},
                  {"cpu_usec": budget["cpu_usec"] + 1}, {"peak_processes": 0},
                  {"temporary_peak_bytes": 0}, {"archive_restore_peak_bytes": 0},
                  {"filesystem_peak_status": "exact"}):
        with pytest.raises(p.PolicyError, match="P4_CASE_RESOURCE_EVIDENCE_INCOMPLETE"):
            cases.verify_resources({**observed, **patch}, budget)
    with pytest.raises(p.PolicyError, match="P4_CASE_RESOURCE_EVIDENCE_INCOMPLETE"):
        cases.verify_resources(None, budget)


def test_required_exact_storage_fails_closed():
    import pytest
    import dev_storage_case_evidence as cases
    import dev_storage_policy as p
    budget = cases.resource_limits({"resource_budget": {"seconds": 1, "exact_storage_required": True}})
    with pytest.raises(p.PolicyError, match="P4_CASE_EXACT_STORAGE_ACCOUNTING_UNSUPPORTED"):
        cases.verify_resources(None, budget)


def test_historical_schema_digest_uses_original_git_objects(monkeypatch, tmp_path):
    import hashlib
    import dev_storage_case_evidence as cases
    import dev_storage_package_integrity as package
    import dev_storage_policy as p
    body = {"source_head": "a" * 40, "source_tree": "b" * 40}
    monkeypatch.setattr(cases, "historical_contract", lambda root, body, name: {})
    def git(root, *args, limit):
        if args[0] == "ls-tree":
            return b"z.schema.json\x00policy.json\x00a.schema.json\x00"
        return {"a.schema.json": b"a", "z.schema.json": b"z"}[args[-1].rsplit("/", 1)[-1]]
    monkeypatch.setattr(package, "_git", git)
    expected = p.digest([(name + ".schema.json", hashlib.sha256(name.encode()).hexdigest())
                         for name in ("a", "z")])
    assert cases.historical_schema_digest(tmp_path, body) == expected


def test_observer_phases_share_resource_scope_and_budgets(monkeypatch, tmp_path):
    import hashlib
    import dev_storage_case_runner as runner
    import dev_storage_policy as p
    scope = object()
    calls = []
    baseline = {"identity": "before"}
    observation = {"input_digest": p.digest(baseline)}

    def fake_capture(argv, *, cwd, env, seconds, output_limit, resource_scope,
                     combined_digest, structured):
        calls.append((argv, seconds, output_limit, resource_scope))
        assert resource_scope is scope
        raw = (p.canonical(baseline) if argv == ["before"] else
               p.canonical(observation) if argv == ["after"] else b"operation")
        if argv == ["after"]:
            assert p.decode(env["POCKETLAB_P4_OBSERVER_BASELINE"].encode()) == baseline
        combined_digest.update(raw)
        if structured is not None:
            structured.extend(raw)
        return "passed", {"exit_code": 0, "output_bytes": len(raw), "output_complete": True,
                          "resources": {"aggregate": True}}

    monkeypatch.setattr(runner, "capture", fake_capture)
    result, observed, first, last = runner.capture_observed_case(
        ["operation"], cwd=tmp_path, env={}, seconds=60, output_limit=4096,
        resource_scope=scope, before=["before"], after=["after"])
    assert result == "passed" and first == baseline and last == observation
    assert [row[0] for row in calls] == [["before"], ["operation"], ["after"]]
    assert calls[1][2] < calls[0][2] and calls[2][2] < calls[1][2]
    assert observed["output_digest"] == hashlib.sha256(
        p.canonical(baseline) + b"operation" + p.canonical(observation)).hexdigest()
