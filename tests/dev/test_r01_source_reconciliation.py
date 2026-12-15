"""R01-001-F source traceability regression source.

IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING.
The tests mutate in-memory records only when future qualification runs them;
they do not execute product tests, workloads or qualification.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import r01_source_reconciliation as reconciliation


def _document():
    import json
    return json.loads((ROOT / "contracts/dev-storage/audit/r01-001-f/requirement-traceability.json").read_text())


def test_requirement_inventory_is_exact_and_complete():
    document = _document()
    ids = [row["requirement_id"] for row in document["requirements"]]
    assert ids == list(reconciliation.REQUIRED_REQUIREMENTS)
    assert not reconciliation.validate_source(document)


def test_missing_requirement_is_rejected():
    document = _document()
    document["requirements"] = document["requirements"][1:]
    errors = reconciliation.validate_source(document)
    assert any("requirement inventory" in error for error in errors)


def test_historical_validation_cannot_become_current():
    document = _document()
    document["historical_validation_as_current"] = True
    errors = reconciliation.validate_source(document)
    assert any("historical validation" in error for error in errors)


def test_current_blob_drift_requires_reconciliation():
    document = _document()
    document["current_source"]["records"][0]["sha256"] = "0" * 64
    errors = reconciliation.validate_source(document)
    assert any("current source drift" in error for error in errors)


def test_findings_and_census_records_cannot_be_dropped():
    document = _document()
    document["findings"] = document["findings"][:-1]
    document["census_findings"] = document["census_findings"][:-1]
    errors = reconciliation.validate_source(document)
    assert any("F001-F005" in error for error in errors)
    assert any("CENSUS-001" in error for error in errors)


def test_package_q_status_is_deferred_and_not_executed():
    document = _document()
    assert document["package_q"]["status"] == reconciliation.Q_STATUS
    assert document["package_q"]["execution"] == "not_executed"


@pytest.mark.parametrize("path", reconciliation.REQUIRED_SOURCE_FILES)
def test_current_source_inventory_has_each_implementation_path(path):
    document = _document()
    assert path in {row["path"] for row in document["current_source"]["records"]}


def test_no_orphans_are_permitted():
    document = _document()
    for key in ("orphaned_requirements", "orphaned_findings", "orphaned_source_changes", "orphaned_regressions"):
        assert document[key] == []
