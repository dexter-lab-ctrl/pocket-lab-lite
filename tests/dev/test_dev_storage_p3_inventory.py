"""P3 inventory, immutable planning and P2 compatibility regressions."""
import copy
import json
import os
from pathlib import Path
import sys

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_adapters as a
import dev_storage_fs as fs
import dev_storage_inventory as inv
import dev_storage_planning as plan
import dev_storage_policy as p
from test_dev_storage_adapters import docs_fixture, MANIFEST, RECEIPT, SCRATCH, AT


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    return tmp_path


def test_inventory_existing_adapters_and_absence_are_read_only(local):
    docs_fixture(local)
    before = (local / MANIFEST).read_bytes(), (local / RECEIPT).read_bytes()
    record = inv.inventory(local, at=AT, namespaces=["docs"], measure_selected=True)
    rows = record["decision"]["decisions"]
    assert len(rows) == 4
    assert record["inventory_complete"] is False
    assert record["execution_authorization"] is record["decision"]["execution_authorization"] is False
    scratch = next(row for row in rows if row["logical_path"] == SCRATCH)
    assert scratch["existence"] == "absent"
    assert scratch["additional_reclaimable_bytes"] == 0
    for row in rows:
        assert row["execution_authorization"] is False
        assert inv.explain(record, row["artifact_id"])["operation_supported"] is False
    assert before == ((local / MANIFEST).read_bytes(), (local / RECEIPT).read_bytes())
    assert not (local / ".pocketlab-dev/storage-p3").exists()


@pytest.mark.parametrize("kind", ["unsupported", "invalid", "missing"])
def test_unknown_metadata_never_actionable(local, kind):
    relative = MANIFEST if kind != "unsupported" else "unknown/private-name"
    if kind == "invalid":
        path = local / relative
        path.parent.mkdir(parents=True)
        path.write_text("{")
    result = inv.inventory(local, at=AT, manifests=[relative])
    row = result["decision"]["decisions"][0]
    assert row["protection"] == "unknown"
    assert row["measurement"]["allocated_bytes"] is None
    assert plan.inventory_plan(result, row["artifact_id"], "retire")["reasons"]
    if kind == "unsupported":
        assert relative not in json.dumps(result)


def test_bounded_enumeration_and_explicit_selection(local, monkeypatch):
    docs_fixture(local)
    parent = (local / MANIFEST).parent
    for i in range(5):
        (parent / ("%032x.json" % i)).write_text("{}")
    monkeypatch.setattr(inv, "MAX_ENUM", 3)
    result = inv.inventory(local, at=AT, namespaces=["docs"])
    assert result["selected_metadata"] == []
    assert "docs:P3_ENUMERATION_LIMIT" in result["scope_notes"]
    explicit = inv.inventory(local, at=AT, manifests=[MANIFEST])
    assert len(explicit["decision"]["decisions"]) == 4
    with pytest.raises(p.PolicyError, match="P3_SELECTION_LIMIT"):
        inv.inventory(local, at=AT, manifests=[MANIFEST, MANIFEST])
    with pytest.raises(p.PolicyError, match="P3_SELECTION_LIMIT"):
        inv.inventory(local, at=AT, manifests=["m/" + str(i) for i in range(33)])
    with pytest.raises(p.PolicyError, match="P3_PATH_INVALID"):
        inv.inventory(local, at=AT, manifests=["../outside"])


def test_measurement_is_stat_only_and_no_guaranteed_savings(local):
    owned = local / "selected"
    owned.mkdir()
    file = owned / "payload"
    file.write_bytes(b"abc")
    before = file.stat()
    with fs.absolute_dir(local) as fd:
        first = fs.measure(fd, "selected")
        assert first["complete"] is True
        assert first["apparent_bytes"] >= 3
        assert first["fingerprint"]
        assert first == fs.measure(fd, "selected")
    assert file.stat().st_mtime_ns == before.st_mtime_ns


def test_measurement_accepts_playwright_trace_resource_name(local):
    owned = local / "selected"
    owned.mkdir(mode=0o700)
    resource = owned / "page@trace-0.jpeg"
    resource.write_bytes(b"trace")
    resource.chmod(0o600)
    with fs.absolute_dir(local) as fd:
        measured = fs.measure(fd, "selected")
    assert measured["complete"] is True
    assert measured["entries"] == 2


def test_hardlink_measurement_incomplete_and_counts_inode_once(local):
    owned = local / "selected"
    owned.mkdir()
    file = owned / "payload"
    file.write_bytes(b"x" * 4096)
    with fs.absolute_dir(local) as fd:
        single = fs.measure(fd, "selected")
        os.link(file, owned / "alias")
        linked = fs.measure(fd, "selected")
        assert linked["complete"] is False
        assert linked["reason"] == "P3_HARDLINK_AMBIGUITY"
        assert linked["allocated_bytes"] == (owned.stat().st_blocks + file.stat().st_blocks) * 512
        assert linked["fingerprint"] != single["fingerprint"]


@pytest.mark.parametrize("problem", ["symlink", "special", "entry_limit", "depth", "mount"])
def test_incomplete_measurement_never_zero(local, monkeypatch, problem):
    owned = local / "selected"
    owned.mkdir()
    (owned / "first").write_bytes(b"a")
    if problem == "symlink":
        (owned / "link").symlink_to(local)
    elif problem == "special":
        os.mkfifo(owned / "fifo")
    elif problem == "entry_limit":
        monkeypatch.setattr(fs, "MAX_ENTRIES", 1)
    elif problem == "depth":
        monkeypatch.setattr(fs, "MAX_DEPTH", 0)
    elif problem == "mount":
        monkeypatch.setattr(fs, "same_mount", lambda *args: (_ for _ in ()).throw(p.PolicyError("P3_MOUNT_BOUNDARY")))
    with fs.absolute_dir(local) as fd:
        result = fs.measure(fd, "selected")
    assert result["complete"] is False
    assert result["allocated_bytes"] is None
    assert result["fingerprint"] is None


def test_overlapping_roots_not_accounted(local, monkeypatch):
    docs_fixture(local, removed=False)
    facts = a.observe_selected(local, [MANIFEST], AT)
    existing = next(row for row in facts["artifacts"] if row["logical_path"] == SCRATCH)
    child = copy.deepcopy(existing)
    child["logical_path"] += "/child"
    child["producer_run_id"] = "nested"
    (local / child["logical_path"]).mkdir()
    facts["artifacts"].append(child)
    monkeypatch.setattr(a, "observe_selected", lambda *args: facts)
    _, _, _, measurements = inv.observe(local, at=AT, manifests=[MANIFEST], measure_selected=True)
    assert measurements[p.artifact_id(existing)]["reason"] == "P3_OVERLAPPING_ROOTS"
    assert measurements[p.artifact_id(child)]["reason"] == "P3_OVERLAPPING_ROOTS"


def test_plan_determinism_and_exact_selection(local):
    docs_fixture(local, removed=False)
    report = inv.inventory(local, at=AT, manifests=[MANIFEST], measure_selected=True)
    row = next(row for row in report["decision"]["decisions"] if row["logical_path"] == SCRATCH)
    first = plan.inventory_plan(report, row["artifact_id"], "archive",
                                 destination={"provider":"local","identity":None,"reference":None})
    second = plan.inventory_plan(copy.deepcopy(report), row["artifact_id"], "archive",
                                  destination={"provider":"local","identity":None,"reference":None})
    assert first == second
    assert first["execution_authorization"] is False
    assert first["estimate"]["guaranteed_savings"] is None
    assert p.instant(first["expires_at"]) - p.instant(first["created_at"]) == plan.timedelta(seconds=1800)
    changed = plan.inventory_plan(report, row["artifact_id"], "quarantine")
    assert changed["plan_id"] != first["plan_id"]
    nas = plan.inventory_plan(report, row["artifact_id"], "archive",
                               destination={"provider":"nas","identity":None,"reference":None})
    assert "P3_NAS_AUTHORIZATION_BLOCKED" in nas["reasons"]
    assert nas["plan_id"] != first["plan_id"]
    with pytest.raises(p.PolicyError, match="P3_ARTIFACT_NOT_SELECTED"):
        plan.inventory_plan(report, "a"*64, "archive")


def test_schema_contracts_and_strict_plan_admission(local):
    for path in sorted(p.CONTRACT.glob("p3-*.schema.json")):
        Draft202012Validator.check_schema(p.load_json(path))
    docs_fixture(local, removed=False)
    record = inv.inventory(local, at=AT, manifests=[MANIFEST])
    p.validate_schema("p3-inventory", record)
    row = record["decision"]["decisions"][0]
    proposed = plan.inventory_plan(record, row["artifact_id"], "review")
    p.validate_schema("p3-plan", proposed)
    with pytest.raises(p.PolicyError, match="P3_PLAN_EXPIRED_OR_FUTURE"):
        plan.admit_plan(proposed, at=proposed["expires_at"])
    changed = {**proposed, "action":"retire"}
    with pytest.raises(p.PolicyError, match="P3_PLAN_DIGEST_MISMATCH"):
        plan.admit_plan(changed)
    with pytest.raises(p.PolicyError, match="SCHEMA_INVALID_P3_PLAN"):
        plan.admit_plan({**proposed, "override":True})
    with pytest.raises(p.PolicyError, match="SCHEMA_INVALID_P3_PLAN"):
        plan.admit_plan({**proposed, "schema_version":"unknown"})


def test_aggregate_remains_blocked(local):
    relative = ".pocketlab-dev/validation/coordinated-runtime-" + "a"*40 + "/coordinated-runtime-preflight.json"
    path = local / relative
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"schema_version":1,"qualification":"isolated-dev-pc-coordinated-runtime-preflight",
                                "run_id":"synthetic","status":"PASS","cleanup":{"root_removed":False}}))
    record = inv.inventory(local, at=AT, manifests=[relative])
    row = record["decision"]["decisions"][0]
    assert row["record_type"] == "aggregate"
    assert "AGGREGATE_NOT_ACTIONABLE" in row["reason_codes"]
    assert plan.inventory_plan(record, row["artifact_id"], "archive")["reasons"]
