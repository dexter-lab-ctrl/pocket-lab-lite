"""Synthetic evidence only. No test here invokes a qualification or production target."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_receipts as lanes
import assurance_run as runner
from assurance_source import digest


def facts():
    return dict(repository=lanes.REPO, owner="validation", attempt=1, lane="backend",
                task="lite:test:backend", scope="unit", mode="pytest", profile="devpc",
                candidate="a"*40, tree="b"*40, checkout="a"*40, checkout_tree="b"*40,
                ref_digest=digest("HEAD"), base=None, definition=digest("synthetic"),
                environment=digest("fixture"), clean=True, provider=None,
                **{"class": "EXACT_CANDIDATE"})


def synthetic():
    start = dict(facts(), started="2026-01-01T00:00:00Z", custody=digest("fake"), run="1"*24)
    member = dict(run=start["run"], mode="pytest", inventory=digest(["case"]), report=digest("case"),
                  selected=1, required=1, passed=1, failed=0, skipped=0, blocked=0,
                  cleanup="ORIGINAL_OWNER")
    result = {k: member[k] for k in (*lanes.COUNTS, "cleanup", "inventory")}
    result.update(ended=start["started"], stable=True, exit_code=0, member=digest(member),
                  start_digest=digest(start))
    return start, result, member


def checked(start, result, member, receipt=None, now="2026-01-01T00:00:00Z"):
    return lanes.verify(ROOT, receipt or lanes.seal(start, result), start, result, member,
                        as_of=now, definition=facts()["definition"])


def test_exact_contract_is_derived_and_closed():
    start, result, member = synthetic()
    receipt = checked(start, result, member)
    assert receipt["status"] == "VERIFIED" and receipt["execution_authorization"] is False
    for field, value in (("digest", "a"*64), ("extra", True), ("execution_authorization", True),
                         ("schema_version", "old/v1"), ("artifact", {}), ("expires_at", "expired")):
        with pytest.raises(ValueError):
            checked(start, result, member, {**receipt, field: value})
    with pytest.raises(ValueError):
        checked(start, result, member, now="2025-12-31T23:59:59Z")
    with pytest.raises(ValueError):
        checked(start, result, dict(member, report=digest("other")))
    with pytest.raises(ValueError):
        checked(start, result, dict(member, report="x" * 17000))


@pytest.mark.parametrize("key,bad", [("attempt", True), ("attempt", 33), ("task", "lite:check"),
                                     ("checkout", "d"*40), ("definition", digest("foreign"))])
def test_resealing_cannot_change_contract(key, bad):
    start, result, member = synthetic()
    start[key] = bad
    result["start_digest"] = digest(start)
    with pytest.raises(ValueError):
        checked(start, result, member)


@pytest.mark.parametrize("code,stable,expected", [(1, True, "FAILED"), (-15, True, "CANCELLED"),
                                                 (0, False, "INCOMPATIBLE"), (0, True, "PARTIAL")])
def test_result_is_not_a_caller_status(code, stable, expected):
    start, result, member = synthetic()
    member.update(skipped=1, passed=0)
    result.update(skipped=1, passed=0, exit_code=code, stable=stable, member=digest(member))
    assert checked(start, result, member)["status"] == expected
    forged = deepcopy(lanes.seal(start, result))
    forged["status"] = "VERIFIED"
    with pytest.raises(ValueError):
        checked(start, result, member, forged)


def test_invocation_source_observation_is_bound_to_actual_checkout(monkeypatch):
    actual = {"checkout": "a" * 40, "checkout_tree": "b" * 40}
    monkeypatch.setenv("POCKETLAB_OBSERVED_SOURCE_COMMIT", actual["checkout"])
    monkeypatch.setenv("POCKETLAB_OBSERVED_SOURCE_TREE", actual["checkout_tree"])
    monkeypatch.setenv("POCKETLAB_OBSERVED_SOURCE_GENERATED_AT", "2027-01-02T12:00:00+00:00")
    monkeypatch.setattr(runner, "git", lambda *args: b"2027-01-02T12:00:00+00:00\n")
    first = runner.source_observation(ROOT, actual)
    assert first == lanes.source_observation_digest(
        actual["checkout"], actual["checkout_tree"], "2027-01-02T12:00:00+00:00")
    monkeypatch.setenv("POCKETLAB_OBSERVED_SOURCE_COMMIT", "c" * 40)
    with pytest.raises(ValueError, match="LANE_RECEIPT_INVALID"):
        runner.source_observation(ROOT, actual)
