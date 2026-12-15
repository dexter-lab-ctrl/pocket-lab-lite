"""R01-001-E native filesystem and bounded convergence regression source.

IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING.
These tests use only disposable future fixtures when explicitly qualified.
They never use operational evidence, NAS, a Server Phone or a product
maintenance invocation as part of this implementation session.
"""
from __future__ import annotations

import ast
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_accounting as accounting
import dev_storage_capacity as capacity
import dev_storage_inventory as inventory
import dev_storage_maintenance as maintenance
import dev_storage_pagination as pagination
import dev_storage_policy as policy
import dev_storage_pressure as pressure
import dev_storage_tree as tree
from dev_storage_fs import absolute_dir, measure
import r01_package_e_filesystem as coverage


GIB = 1024 ** 3


def _budget():
    value, _, _ = maintenance.policy_context()
    return value["budgets"]


def test_native_measure_distinguishes_logical_and_allocated_bytes(tmp_path):
    payload = tmp_path / "payload"
    payload.write_bytes(b"x" * 8192)
    with absolute_dir(tmp_path) as root:
        observed = measure(root, "payload")
    assert observed["complete"] is True
    assert observed["apparent_bytes"] == payload.stat().st_size
    assert isinstance(observed["allocated_bytes"], int)
    assert observed["allocated_bytes"] >= 0


def test_sparse_measurement_does_not_assume_logical_allocation(tmp_path):
    if not hasattr(os, "truncate"):
        pytest.skip("native sparse-file capability unavailable")
    payload = tmp_path / "sparse"
    with payload.open("wb") as stream:
        stream.truncate(32 * 1024 * 1024)
    with absolute_dir(tmp_path) as root:
        observed = measure(root, "sparse")
    assert observed["apparent_bytes"] == 32 * 1024 * 1024
    assert observed["allocated_bytes"] <= observed["apparent_bytes"]


def test_hardlink_observation_is_incomplete_and_not_unique_reclaimable(tmp_path):
    original = tmp_path / "original"
    alias = tmp_path / "alias"
    original.write_bytes(b"hardlink")
    try:
        os.link(original, alias)
    except (AttributeError, OSError):
        pytest.skip("native hardlink capability unavailable")
    with absolute_dir(tmp_path) as root:
        observed = measure(root, original.name)
    assert observed["complete"] is False
    assert observed["reason"] == "P3_HARDLINK_AMBIGUITY"


def test_unsafe_symlink_and_special_object_never_become_zero_measurements(tmp_path):
    target = tmp_path / "target"
    target.write_bytes(b"outside")
    link = tmp_path / "link"
    try:
        link.symlink_to(target)
    except (AttributeError, OSError):
        pytest.skip("native symlink capability unavailable")
    with absolute_dir(tmp_path) as root:
        observed = measure(root, "link")
    assert observed["complete"] is False
    assert observed["allocated_bytes"] is None
    assert observed["apparent_bytes"] is None


def test_overlap_and_shared_identity_are_excluded_from_complete_totals():
    rows = [
        {"path": "root", "identity": "a", "existence": "present"},
        {"path": "root/member", "identity": "b", "existence": "present"},
        {"path": "other", "identity": "a", "existence": "present"},
    ]
    assert accounting.conflicts(rows) == {0, 1, 2}
    selected, excluded = pressure.disjoint_allocations([
        {**row, "allocated_bytes": 10} for row in rows])
    assert selected == [] and excluded == 3


def test_partial_lower_bound_can_raise_high_but_cannot_establish_low():
    budget = _budget()
    high = (budget["managed_bytes"] * budget["high_percent"] + 99) // 100
    low = budget["managed_bytes"] * budget["low_percent"] // 100
    assert maintenance.bounded_pressure(high, budget, coverage="partial") == "high"
    assert maintenance.bounded_pressure(low, budget, coverage="partial") == "unknown"
    assert maintenance.bounded_pressure(low, budget, coverage="stale") == "unknown"


def test_complete_integer_hysteresis_boundaries_remain_exact():
    budget = _budget()
    high = (budget["managed_bytes"] * budget["high_percent"] + 99) // 100
    low = budget["managed_bytes"] * budget["low_percent"] // 100
    assert maintenance.bounded_pressure(high, budget) == "high"
    assert maintenance.bounded_pressure(high - 1, budget) == "between"
    assert maintenance.bounded_pressure(low, budget, previous="high") == "low"
    assert maintenance.bounded_pressure(low + 1, budget, previous="high") == "high"


def test_capacity_projection_keeps_dimensions_separate():
    at = "2026-12-15T10:00:00Z"
    row = {"free_bytes": 100, "observed_at": at, "measurement_status": "current",
           "confidence": "verified", "inode_total": 1000, "inode_free": 500}
    full_policy, _, _ = maintenance.policy_context()
    projected = maintenance.safe_capacity({
        "platform": "linux", "physical_host_status": "not_applicable",
        "source": row, "guest": row, "physical_host": None, "destination": None,
    }, full_policy, at)
    assert projected["source"]["free_bytes"] == 100
    assert projected["guest"]["free_bytes"] == 100
    assert projected["nas"]["pressure"] == "disabled"


def test_bounded_continuation_and_derived_projection_are_present_in_source():
    sqlite_source = (ROOT / "scripts/dev/lite/dev_storage_accounting_sqlite.py").read_text()
    maintenance_source = (ROOT / "scripts/dev/lite/dev_storage_maintenance.py").read_text()
    assert "def project(self, repo, enumeration, scopes, at, age, *, after=None" in sqlite_source
    assert "proof_cursor" in sqlite_source
    assert "P5_ACCOUNTING_INVALIDATED" in maintenance_source
    assert "ledger_backend" in maintenance_source


def test_future_fixture_prerequisites_are_explicit_and_bounded():
    assert coverage.CASES
    assert "native-identity" in coverage.CASES
    assert "sqlite-derived-projection" in coverage.CASES
    assert "restart-recovery" in coverage.CASES
    assert "unsupported-coverage" in coverage.CASES
    assert policy.load_json(policy.CONTRACT / "policy.json")["budgets"]["managed_bytes"] == 32 * GIB


def test_pagination_and_admission_paths_are_actual_sources_not_fixtures():
    assert hasattr(pagination, "scope_stamp")
    assert hasattr(capacity, "observe")
    source = (ROOT / "scripts/dev/lite/dev_storage_reservation.py").read_text()
    assert "def reserve(" in source and "def complete(" in source


def test_native_source_contains_descriptor_identity_rechecks():
    source = (ROOT / "scripts/dev/lite/dev_storage_fs.py").read_text()
    tree_ast = ast.parse(source)
    measure_node = next(node for node in tree_ast.body
                        if isinstance(node, ast.FunctionDef) and node.name == "measure")
    calls = [node for node in ast.walk(measure_node)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id == "stat_key"]
    assert len(calls) >= 2
    assert "same_mount(fd, root)" in source


@pytest.mark.parametrize("case", coverage.CASES)
def test_every_filesystem_case_has_a_named_future_regression(case):
    assert case in coverage.CASE_SOURCE
    for reference in coverage.CASE_SOURCE[case]:
        path_text, separator, symbol = reference.partition(":")
        path = ROOT / path_text
        assert separator and path.is_file()
        assert coverage.symbol_exists(reference)
