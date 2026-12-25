"""P2 synthetic report-only contract qualification; never use live artifact roots."""
import copy
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import os

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p

AT = "2026-12-05T10:00:00Z"
GIB = 1024 ** 3


@pytest.fixture
def inputs():
    return (p.load_json(p.CONTRACT / "policy.json"),
            p.load_json(p.CONTRACT / "producer-registry.json"),
            p.load_json(ROOT / "tests/dev/fixtures/p2-storage-facts.json"))


def report(inputs, at=AT):
    result = p.evaluate(*inputs, at)
    assert result["execution_authorization"] is False
    assert result["budget"]["execution_authorization"] is False
    assert all(d["execution_authorization"] is False for d in result["decisions"])
    return result


def decision(inputs, at=AT):
    return report(inputs, at)["decisions"][0]


def test_threshold_and_determinism(inputs):
    first = report(inputs)
    assert first == report(copy.deepcopy(inputs))
    d = first["decisions"][0]
    assert d["protection"] == "disposable_candidate"
    assert d["retention"]["review_due"] is True
    assert d["operator_approval_required"] is True
    assert d["additional_reclaimable_bytes"] is None
    assert d["reason_codes"] == sorted(d["reason_codes"])
    assert d["artifact_id"] == p.artifact_id(inputs[2]["artifacts"][0])
    inputs[2]["artifacts"][0]["retention_anchor"] = "2026-12-04T10:00:01Z"
    assert decision(inputs)["retention"]["review_due"] is False


@pytest.mark.parametrize("signal", sorted(p.SIGNAL_REASONS))
@pytest.mark.parametrize("value", [True, None])
def test_every_protection_signal_overrides_age_and_pressure(inputs, signal, value):
    row = inputs[2]["artifacts"][0]
    row["signals"][signal] = value
    inputs[2]["capacity"]["physical_host"]["free_bytes"] = GIB
    d = decision(inputs)
    assert d["protection"] == "protected"
    assert p.SIGNAL_REASONS[signal] in d["reason_codes"]
    assert d["advisory_action"] != "potential_disposal_review"
    if value is None:
        assert signal in d["missing_evidence"]


@pytest.mark.parametrize("field,value", [
    ("ownership", "unknown"), ("producer_state", "ambiguous"),
    ("containment", "uncertain"), ("manifest_schema", "999"),
    ("producer_outcome", "blocked"), ("lifecycle_state", "running"),
    ("lifecycle_state", "interrupted"), ("lifecycle_state", "resumable"),
    ("lifecycle_state", "recovery_required"), ("lifecycle_state", "completed"),
    ("sensitivity", "sensitive"), ("reference_complete", False),
    ("regeneration_verified", False), ("retention_anchor", None),
    ("retention_anchor", "2027-01-01T00:00:00Z"),
    ("storage_tier", "protected_local"), ("storage_tier", "independent_backup"),
    ("storage_tier", "restricted_archive"), ("storage_tier", "optional_nas"),
])
def test_missing_or_protected_facts(inputs, field, value):
    inputs[2]["artifacts"][0][field] = value
    assert decision(inputs)["protection"] in {"protected", "unknown"}


@pytest.mark.parametrize("kind", sorted(p.REFERENCE_REASONS))
def test_reference_holds_never_expire_into_permission(inputs, kind):
    row = inputs[2]["artifacts"][0]
    inputs[2]["references"].append({
        "reference_id": "ref-1", "source_id": "fixture-owner",
        "target_id": p.artifact_id(row), "reference_type": kind,
        "origin": "synthetic", "observed_at": AT, "confidence": "verified",
        "review_at": "2026-12-04T10:00:00Z",
    })
    d = decision(inputs)
    assert d["protection"] == "protected"
    assert p.REFERENCE_REASONS[kind] in d["reason_codes"]
    assert "REFERENCE_REVIEW_DUE" in d["reason_codes"]


@pytest.mark.parametrize("value", ["/escape", "../escape", "a/../../b", "a\\b", "C:/x", "a//b"])
def test_path_rejected(inputs, value):
    inputs[2]["artifacts"][0]["logical_path"] = value
    with pytest.raises(p.PolicyError, match="ARTIFACT_PATH_INVALID"):
        report(inputs)


def test_duplicate_identity_and_overlap(inputs):
    row = inputs[2]["artifacts"][0]
    inputs[2]["artifacts"].append(copy.deepcopy(row))
    with pytest.raises(p.PolicyError, match="DUPLICATE_ARTIFACT_ID"):
        report(inputs)
    other = inputs[2]["artifacts"][1]
    other["producer_run_id"] = "different"
    assert all(d["protection"] == "protected" for d in report(inputs)["decisions"])
    assert report(inputs)["budget"]["protected"]["allocated_bytes"] is None


@pytest.mark.parametrize("shared_path", [True, False])
def test_overlap_and_hardlinks_not_double_counted(inputs, shared_path):
    row = inputs[2]["artifacts"][0]
    other = copy.deepcopy(row)
    other["producer_run_id"] = "different"
    other["logical_path"] = row["logical_path"] + "/child" if shared_path else row["logical_path"] + "-other"
    if shared_path:
        other["measurement"]["allocation_identity"] = "fixture:2"
    inputs[2]["artifacts"].append(other)
    b = report(inputs)["budget"]["managed"]
    assert b["allocated_bytes"] is None
    assert b["measured_bytes"] == 0


@pytest.mark.parametrize("used,pressure", [(0,"low"),(7*GIB,"low"),(24*GIB,"between"),(30*GIB,"high")])
def test_managed_budget(inputs, used, pressure):
    inputs[2]["artifacts"][0]["measurement"]["allocated_bytes"] = used
    b = report(inputs)["budget"]["managed"]
    assert b["allocated_bytes"] == used
    assert b["pressure"] == pressure


@pytest.mark.parametrize("free,pressure", [(100,"healthy"),(75,"watch"),(50,"warning"),(32,"high"),(31,"critical")])
def test_physical_host_boundaries(inputs, free, pressure):
    inputs[2]["capacity"]["physical_host"]["free_bytes"] = free * GIB
    b = report(inputs)["budget"]
    assert b["physical_host"]["pressure"] == pressure
    assert b["guest"]["pressure"] == "healthy"
    assert b["nas"]["capability"] == "authorization_blocked"
    assert b["nas"]["fallback_allowed"] is False


@pytest.mark.parametrize("mode", ["missing","stale","historical"])
def test_guest_does_not_substitute_for_host(inputs, mode):
    cap = inputs[2]["capacity"]["physical_host"]
    if mode == "missing":
        inputs[2]["capacity"]["physical_host"] = None
    elif mode == "stale":
        cap["observed_at"] = "2026-11-01T00:00:00Z"
    else:
        cap["measurement_status"] = "historical"
    b = report(inputs)["budget"]
    assert b["physical_host"]["free_bytes"] is None
    assert b["operation"]["assessment"] == "incomplete"


@pytest.mark.parametrize("kind,minimum", [("routine",8),("large",16)])
def test_reserve(inputs, kind, minimum):
    inputs[2]["operation"]["kind"] = kind
    b = report(inputs)["budget"]["operation"]
    assert b["minimum_reserve_bytes"] == minimum * GIB
    assert b["required_bytes"] == minimum * GIB


def test_peak_is_max_of_reserve_and_estimate_with_integer_headroom(inputs):
    inputs[2]["operation"].update(kind="routine", estimated_peak_bytes=12 * GIB)
    result = report(inputs)
    assert result["budget"]["operation"]["required_bytes"] == 12 * GIB
    assert result["budget"]["physical_host"]["headroom_after_operation_bytes"] == 75 * GIB - 32 * GIB - 12 * GIB
    inputs[2]["operation"].update(kind="large", estimated_peak_bytes=24 * GIB)
    assert report(inputs)["budget"]["operation"]["required_bytes"] == 24 * GIB


def test_protected_evidence_is_accounted_separately_from_managed_budget(inputs):
    row = copy.deepcopy(inputs[2]["artifacts"][0])
    row.update(artifact_type="routine_report",
               logical_path=".pocketlab-dev/validation/docs-scratch/report.json",
               source_identity="report-source", lifecycle_state="completed",
               original_state="completed", sensitivity="potentially_sensitive")
    row["measurement"].update(allocated_bytes=10 * GIB, apparent_bytes=10 * GIB,
                               allocation_identity="fixture:evidence", measured_scope="exact",
                               measurement_status="current", disjoint=True)
    inputs[2]["artifacts"].append(row)
    result = report(inputs)
    assert result["budget"]["managed"]["allocated_bytes"] == 4096
    assert result["budget"]["persistent_evidence"]["allocated_bytes"] == 10 * GIB
    assert result["budget"]["managed"]["allocated_bytes"] != result["budget"]["persistent_evidence"]["allocated_bytes"]


def test_absent_aggregate_and_unmeasured(inputs):
    row = inputs[2]["artifacts"][0]
    row["existence"] = "absent"
    assert decision(inputs)["additional_reclaimable_bytes"] == 0
    row["existence"] = "present"
    row["record_type"] = "aggregate"
    assert decision(inputs)["protection"] == "protected"
    assert report(inputs)["budget"]["managed"]["allocated_bytes"] is None
    row["record_type"] = "exact"
    row["measurement"].update(allocated_bytes=None, apparent_bytes=None, measurement_status="unmeasured")
    assert report(inputs)["budget"]["managed"]["allocated_bytes"] is None


def test_policy_cannot_authorize_or_reverse_thresholds(inputs):
    policy = inputs[0]
    policy["execution_authorization"] = True
    with pytest.raises(p.PolicyError):
        report(inputs)
    policy["execution_authorization"] = False
    policy["budgets"]["low_percent"] = 99
    with pytest.raises(p.PolicyError, match="WATERMARK_ORDER"):
        report(inputs)


def test_supplied_facts_cannot_inject_execution_authorization(inputs):
    for target in (inputs[2], inputs[2]["artifacts"][0]):
        target["execution_authorization"] = True
        with pytest.raises(p.PolicyError, match="SCHEMA_INVALID_FACTS"):
            report(inputs)
        target.pop("execution_authorization")
    inputs[2]["budget"] = {"execution_authorization": True}
    with pytest.raises(p.PolicyError, match="SCHEMA_INVALID_FACTS"):
        report(inputs)


def test_unknown_producer_and_registry_conflicts_fail_closed(inputs):
    row = inputs[2]["artifacts"][0]
    row.update(producer_id="unregistered-producer", producer_state="known")
    d = decision(inputs)
    assert d["protection"] == "unknown"
    assert d["advisory_action"] == "investigate_ownership"
    registry = copy.deepcopy(inputs[1])
    duplicate = copy.deepcopy(registry["producers"][0])
    registry["producers"].append(duplicate)
    with pytest.raises(p.PolicyError):
        p.validate_policy(inputs[0], registry)
    registry = copy.deepcopy(inputs[1])
    registry["producers"][1]["namespaces"].append(registry["producers"][0]["namespaces"][0])
    with pytest.raises(p.PolicyError):
        p.validate_policy(inputs[0], registry)


def test_malformed_duplicate_and_oversized_json_fail_closed(tmp_path):
    with pytest.raises(p.PolicyError, match="DUPLICATE_JSON_KEY"):
        p.decode(b'{"x":1,"x":2}')
    with pytest.raises(p.PolicyError, match="INVALID_JSON_NUMBER"):
        p.decode(b'{"x":NaN}')
    oversized = tmp_path / "oversized.json"
    oversized.write_bytes(b"{" + b'"x":"y",' * 700000 + b'"z":0}')
    with pytest.raises(p.PolicyError, match="INPUT_SIZE_LIMIT"):
        p.load_json(oversized)


def test_critical_pressure_never_overrides_protection(inputs):
    row = inputs[2]["artifacts"][0]
    row["signals"]["active_process"] = True
    inputs[2]["capacity"]["physical_host"]["free_bytes"] = 1
    d = decision(inputs)
    assert d["protection"] == "protected"
    assert d["advisory_action"] != "potential_disposal_review"
    assert report(inputs)["budget"]["physical_host"]["pressure"] == "critical"
    assert report(inputs)["execution_authorization"] is False


def test_no_side_effects_or_implicit_clock(inputs, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("forbidden side effect")
    for module, name in [(os,"kill"), (os,"unlink"), (os,"rename"), (os,"replace"),
                         (shutil,"rmtree"), (subprocess,"run"), (subprocess,"Popen"),
                         (socket,"socket"), (Path,"write_text"), (Path,"write_bytes")]:
        monkeypatch.setattr(module, name, forbidden)
    result = report(inputs)
    assert result["evaluation_at"] == AT
    assert result["mode"] == "report-only"
    assert "apply" not in result

@pytest.mark.parametrize("state", ["unconfigured","unavailable","unvalidated","authorization_blocked",
                                  "available_not_enabled","qualified_future_capability"])
def test_nas_observation_never_enables_destination(inputs,state):
    inputs[2]["nas_observation_state"] = state
    b = report(inputs)["budget"]["nas"]
    assert b["observed_capability"] == state
    assert b["capability"] == "authorization_blocked"
    assert b["fallback_allowed"] is False


@pytest.mark.parametrize("path", [
    ".pocketlab-dev/validation/docs-scratch/unmanaged/run",
    ".pocketlab-dev/validation/docs-scratch/UNMANAGED/run",
    ".pocketlab-dev/validation/COORDINATED-runtime/run",
])
def test_r01_nested_namespace_cannot_fall_back_to_parent(inputs, path):
    """Synthetic P2 facts cannot adopt another producer's nested namespace."""
    import dev_storage_producers as producers

    row = inputs[2]["artifacts"][0]
    row["logical_path"] = path
    # The ordinary parent claim is otherwise fully managed-eligible.
    row["producer_id"] = ("security-assurance" if "/COORDINATED-" in path
                          else "pocketlab-lite.docs-playwright")
    if row["producer_id"] == "security-assurance":
        row.update(artifact_type="regenerable_scratch",
                   manifest_schema="pocketlab-lite.p4-component-summary/v1",
                   lifecycle_state="completed")
    _, namespaces = p.validate_registry(inputs[1])
    expected = "browser-tests" if "/unmanaged/" in path else "unknown"
    assert producers.classify_path(path, namespaces) == expected
    assert p.owner_for(path, namespaces) == (None if expected == "unknown" else expected)
    result = next(d for d in report(inputs)["decisions"]
                  if d["logical_path"] == path)
    assert "PATH_CONTAINMENT_UNCERTAIN" in result["reason_codes"]
    assert p.accounting_bucket(result) != "managed"
    assert result["execution_authorization"] is False
