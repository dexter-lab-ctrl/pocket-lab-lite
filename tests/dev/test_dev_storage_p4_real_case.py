"""Source-authored isolated real producer lane admission; no producer execution."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_real_case as real
import dev_storage_case_evidence as cases


def test_real_lane_requires_explicit_isolation(tmp_path, monkeypatch):
    monkeypatch.delenv("POCKETLAB_P4_REAL_CASE", raising=False)
    with pytest.raises(p.PolicyError, match="P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED"):
        real.observe(tmp_path, "browser")


def test_unknown_lane_fails_closed():
    with pytest.raises(p.PolicyError, match="P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED"):
        real.observe(p.ROOT, "runtime")


def test_reconciliation_keeps_incomplete_authority_blocked():
    catalog = cases.load_catalog()
    ledger = p.load_json(p.CONTRACT / "p4-source-reconciliation.json")
    assert ledger["qualification_status"] == "INDEPENDENT QUALIFICATION PENDING"
    assert ledger["disposition"] == "PHASE P4 — PARTIAL SOURCE IMPLEMENTATION PUBLISHED"
    assert all(scope["source_coverage"] == "partial" for scope in catalog["scopes"])
    assert {case["scenario_id"] for case in catalog["cases"]} == set(cases.GROUPS)
