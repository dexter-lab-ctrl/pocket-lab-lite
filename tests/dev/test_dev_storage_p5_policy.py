"""P5 policy contracts and bounded selection; all inputs synthetic."""
import copy
from pathlib import Path
import sys
import time

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_maintenance as m
import dev_storage_policy as p
import dev_storage_adapters as adapters
from dev_storage_fs import absolute_dir
import dev_storage_producers as producers

AT = "2026-12-05T10:00:00Z"
GIB = 1024 ** 3


def test_contract_defaults_and_strict_fields():
    config = m.load_defaults()
    assert config["mode"] == "observe"
    assert config["automation_enabled"] is False and config["automation_allowlist"] == []
    assert config["schedule_enabled"] is False and config["paused"] is False
    for name in ("p5-maintenance", "p5-maintenance-result", "p5-maintenance-state", "p5-maintenance-dirty", "p5-producer-reservation"):
        Draft202012Validator.check_schema(p.load_json(p.CONTRACT / (name + ".schema.json")))
    for override in ({"automation_enabled": True}, {"automation_allowlist": ["archive"]},
                     {"metadata_limit": 101}, {"plan_limit": 11}, {"observation_seconds": 31},
                     {"mode": "automatic"}, {"unknown": 1}):
        with pytest.raises(p.PolicyError):
            p.validate_schema("p5-maintenance", {**config, **override})


def test_retention_boundary_and_policy_digest_change():
    policy, registry, _ = m.policy_context()
    new = {"abandoned_scratch": 1, "regenerable_scratch": 2, "routine_report": 3,
           "failed_diagnostics": 7, "reusable_cache": 7,
           "qualification_environment": 14, "lifecycle_metadata": 30}
    assert all(policy["retention_days"][k] == v for k, v in new.items())
    assert policy["retention_days"]["successful_managed_scratch"] == 0
    for key in ("interrupted", "unmanaged", "promoted_evidence", "security_evidence",
                "historical_archive", "recovery_state", "unknown"):
        assert policy["retention_days"][key] is None
    old = copy.deepcopy(policy)
    old["retention_days"].update(abandoned_scratch=3, regenerable_scratch=7,
        routine_report=14, failed_diagnostics=30, reusable_cache=30,
        qualification_environment=90, lifecycle_metadata=180)
    assert p.digest(old) != p.digest(policy)
    row = {"retention_anchor": "2026-12-04T10:00:00Z",
           "artifact_type": "abandoned_scratch", "existence": "present"}
    assert p.retention_for(row, policy, p.instant(AT))["review_due"] is True
    assert p.retention_for(row, old, p.instant(AT))["review_due"] is False
    row["retention_anchor"] = None
    assert p.retention_for(row, policy, p.instant(AT))["review_due"] is None
    row["existence"] = "absent"
    assert p.retention_for(row, policy, p.instant(AT))["disposition"] == "absent"


def test_exact_integer_watermarks_and_unknown():
    policy, _, _ = m.policy_context()
    b = policy["budgets"]
    assert b["managed_bytes"] == 32 * GIB
    high = (b["managed_bytes"] * b["high_percent"] + 99) // 100
    low = b["managed_bytes"] * b["low_percent"] // 100
    assert m.hysteresis(high - 1, b) == "between"
    assert m.hysteresis(high, b) == "high"
    assert m.hysteresis(low + 1, b, "high") == "high"
    assert m.hysteresis(low, b, "high") == "low"
    assert m.hysteresis(None, b, "high") == "unknown"
    prev = {"pressure_memory": {"state": "high", "observed_at": AT}}
    pressure, saved = m.pressure_memory(prev, AT, policy, None)
    assert pressure == "unknown" and saved == prev["pressure_memory"]
    assert m.pressure_memory(prev, "2027-01-01T00:00:00Z", policy, None) == ("unknown", None)


def test_protected_and_enhanced_candidates():
    base = {"record_type": "aggregate", "existence": "present"}
    assert m.candidate(base, "docs") == ("protected", None)
    assert m.candidate({**base, "record_type": "exact"}, "cache-generations") == ("deferred_enhanced", None)
    assert m.candidate({"record_type": "exact", "existence": "absent"}, "docs") == ("protected", None)
    policy, registry, _ = m.policy_context()
    row = adapters.facts_row("browser-tests", "a" * 32,
        ".pocketlab-dev/browser-summaries/" + "a" * 32 + "/summary.json",
        "regenerable_scratch", AT, schema="pocketlab-lite.p4-completion-summary/v1",
        source="b" * 64, state="completed", outcome="success", original="completed",
        existence="present", containment="verified", ownership="partial",
        sensitivity="routine", anchor="2026-12-01T10:00:00Z", evidence=["c" * 64],
        signals={"operator_pin": True})
    facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": [row],
             "references": [], "inventory_complete": False,
             "capacity": {"physical_host": None, "guest": None, "nas": None},
             "operation": {"kind": "routine", "estimated_peak_bytes": None}}
    decision = p.evaluate(policy, registry, facts, AT)["decisions"][0]
    assert m.candidate(decision, "browser-summaries", row) == ("protected", None)
    assert decision["execution_authorization"] is False


def test_bounded_metadata_cursor_and_no_payload_read(tmp_path):
    parent = tmp_path / ".pocketlab-dev/browser-runs"
    parent.mkdir(parents=True)
    names = [f"{i:032x}" for i in range(5)]
    for name in reversed(names):
        (parent / name).mkdir()
        (parent / name / "payload").write_text("untouched")
    with absolute_dir(tmp_path) as fd:
        page, done, note = m.metadata_page(fd, "browser", None, 2, time.monotonic() + 2)
        assert [x[0] for x in page] == names[:2]
        assert done is False and note is None
        page, done, note = m.metadata_page(fd, "browser", names[1], 3, time.monotonic() + 2)
        assert [x[0] for x in page] == names[2:]
        assert done is True and note is None
    assert all((parent / name / "payload").read_text() == "untouched" for name in names)


def test_new_convenience_namespace_is_protected():
    view = producers.explain_path(".pocketlab-dev/storage-p5/latest.json")
    assert view["producer"]["producer_id"] == "developer-storage-maintenance"
    assert view["producer"]["disposition"] == "protected"
    assert view["execution_authorization"] is False


def test_disjoint_stat_reducer_excludes_overlaps_and_aliases():
    import dev_storage_pressure as pressure
    def item(path, identity, size):
        return {"path": path, "identity": identity, "allocated_bytes": size}
    observed = pressure.reduce_allocations([item("a/report", "1", 20),
        item("a/report/child", "2", 10), item("b", "3", 100),
        item("c", "3", 100), item("d", "4", 30)])
    assert observed == {"measured_records": 1, "excluded_records": 4,
                        "allocated_bytes": 30, "complete": False, "execution_authorization": False}


def test_exact_review_is_not_execution_authority():
    policy, registry, _ = m.policy_context()
    row = adapters.facts_row("browser-tests", "a" * 32,
        ".pocketlab-dev/browser-summaries/" + "a" * 32 + "/summary.json",
        "regenerable_scratch", AT, schema="pocketlab-lite.p4-completion-summary/v1",
        source="b" * 64, state="completed", outcome="success", original="completed",
        existence="present", containment="uncertain", ownership="partial",
        sensitivity="routine", anchor="2026-12-01T10:00:00Z", evidence=["c" * 64],
        signals={"reference_incomplete": True, "process_identity_uncertain": True, "audit_hold": False})
    facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": [row],
             "references": [], "inventory_complete": False,
             "capacity": {"physical_host": None, "guest": None, "nas": None},
             "operation": {"kind": "routine", "estimated_peak_bytes": None}}
    decision = p.evaluate(policy, registry, facts, AT)["decisions"][0]
    assert decision["execution_authorization"] is False
    assert m.candidate(decision, "browser-summaries", row)[0] == "exact_review_required"
    row["signals"]["operator_pin"] = True
    decision = p.evaluate(policy, registry, facts, AT)["decisions"][0]
    assert m.candidate(decision, "browser-summaries", row) == ("protected", None)


def test_package_review_metadata_only_requests_existing_authority():
    row = {"record_type": "exact", "existence": "present", "producer_id": "source-packaging",
           "producer_outcome": "success", "logical_path": "x/developer-source.tar.gz",
           "protection": "protected", "retention": {"review_due": False}}
    assert m.candidate(row, "developer-packages") == ("protected", None)
    assert m.candidate(row, "developer-packages", package_review=True)[0] == "exact_review_required"


@pytest.mark.parametrize("namespace,producer,kind,leaf,artifact_class", [
    ("docs-summaries", "pocketlab-lite.docs-playwright", "regenerable_scratch", "/summary.json", "deterministic-completion-summary"),
    ("browser-summaries", "browser-tests", "regenerable_scratch", "/summary.json", "deterministic-completion-summary"),
    ("docs-report-trees", "pocketlab-lite.docs-playwright", "regenerable_scratch", "/report", "sanitized-test-report-tree"),
    ("browser-report-trees", "browser-tests", "regenerable_scratch", "/report", "sanitized-test-report-tree"),
    ("controller-summaries", "qualification-controller", "regenerable_scratch", "/summary.json", "controller-cleanup-summary"),
    ("runtime-summaries", "coordinated-runtime", "regenerable_scratch", "/summary.json", "runtime-cleanup-summary"),
    ("validation-summaries", "security-assurance", "regenerable_scratch", "/summary.json", "sanitized-validation-summary"),
    ("developer-packages", "source-packaging", "historical_archive", "/developer-source.tar.gz", "developer-source-package"),
    ("cache-generations", "developer-tool-cache", "reusable_cache", "", "managed-cache-generation-payload"),
])
def test_r01_accounting_dispatch_requires_exact_metadata_and_payload(namespace, producer, kind, leaf, artifact_class):
    """Selection only: no adapter metadata can grant exact authority."""
    import dev_storage_inventory as inv

    run = "a" * 32
    root = inv.NAMESPACES[namespace][0] + "/" + run
    relative = root + "/owner.json"
    row = {"record_type": "exact", "existence": "present", "producer_id": producer,
           "producer_run_id": run, "logical_path": root + leaf,
           "artifact_type": kind, "lifecycle_state": "completed", "producer_outcome": "success"}
    assert m.accounting_class(row, namespace, relative) == artifact_class
    assert m.accounting_class(row, namespace, root + "/terminal.json") is None
    for changed in (
        {"producer_run_id": "b" * 32},
        {"producer_id": "unknown"},
        {"logical_path": "unknown/" + run + leaf},
        {"logical_path": root + "/another" + leaf},
        {"artifact_type": "lifecycle_metadata"},
        {"existence": "absent"},
    ):
        assert m.accounting_class({**row, **changed}, namespace, relative) is None
