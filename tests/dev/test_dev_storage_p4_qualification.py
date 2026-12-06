"""Source-authored qualification contract tests; no production operations."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_qualification_preflight as preflight


def test_qualification_catalog_is_not_evidence():
    catalog = p.load_json(p.CONTRACT / preflight.CATALOG)
    assert catalog["qualification_granted"] is False
    assert [row["id"] for row in catalog["scenarios"]] == ["Q" + str(i) for i in range(13)]
    assert all(row["execution_status"] == "NOT_EXECUTED" for row in catalog["scenarios"])
    assert any(row["source_coverage"] == "missing" for row in catalog["scenarios"])


def test_p4_source_schema_definitions_and_registry():
    result = preflight.contracts()
    assert "p4-qualification-evidence.schema.json" in result["schema_digests"]
    assert "p4-activation-event.schema.json" in result["schema_digests"]
    assert "p4-summary-reference-closure.schema.json" in result["schema_digests"]
    assert "p4-coordinated-run.schema.json" in result["schema_digests"]
    assert "p4-developer-package.schema.json" in result["schema_digests"]
