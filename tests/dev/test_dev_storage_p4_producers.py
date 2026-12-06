"""Read-only P4 producer recognition and protection regressions (authored only)."""
from pathlib import Path
import json
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_producers as producers
import dev_storage_policy as p
import dev_storage_authority as authority


def test_catalog_covers_registry_without_real_execution():
    catalog = producers.producer_catalog()
    registry = p.load_json(p.CONTRACT / "producer-registry.json")
    assert {row["producer_id"] for row in catalog["producers"]} == {
        row["producer_id"] for row in registry["producers"]
    }
    assert catalog["execution_authorization"] is False
    assert catalog["real_operational_profiles"] == []
    for row in catalog["producers"]:
        assert row["real_execution_enabled"] is False
        assert row["real_operation_capabilities"] == []
        assert row["execution_authorization"] is False
        assert row["ownership_verified"] is False


@pytest.mark.parametrize("path,pid", [
    ("dist.zip", "production-release"),
    ("contracts/generated/releases/index.json", "release-evidence"),
    ("historical/archive/private.tar.gz", "historical-archive"),
    (".pocketlab-dev/storage-p3/approvals/example.json", "p3-lifecycle-evidence"),
    (".pocketlab-dev/storage-p3/fixtures/example", "p3-lifecycle-evidence"),
    (".pocketlab-dev/validation/docs-scratch/unmanaged/run", "browser-tests"),
    (".pocketlab-dev/validation/docs-scratch/runs/run", "pocketlab-lite.docs-playwright"),
    (".pocketlab-dev/validation/coordinated-runtime/run", "coordinated-runtime"),
    (".pocketlab-dev/qualification-runs/run", "qualification-controller"),
    (".pocketlab-dev/releases/run", "source-packaging"),
    (".pocketlab-dev/validation/private", "security-assurance"),
    (".venv/bin/python", "developer-tool-cache"),
    ("node_modules/example", "developer-tool-cache"),
    ("dist.zip-other", "unknown"),
    (".POCKETLAB-DEV/validation/private", "unknown"),
    ("unrecognized/private-name", "unknown"),
])
def test_namespace_recognition_never_elevates_authority(path, pid):
    result = producers.explain_path(path)
    assert result["producer"]["producer_id"] == pid
    assert result["existence"] == "unknown"
    assert result["operation_supported"] is False
    assert result["execution_authorization"] is False
    assert result["selection_digest"] == p.digest(path)
    assert path not in json.dumps(result) or path in result["producer"]["namespaces"]


@pytest.mark.parametrize("path", ["../outside", "/absolute", "a/../b", ""])
def test_invalid_selection_rejected(path):
    with pytest.raises(p.PolicyError, match="P4_PATH_INVALID"):
        producers.explain_path(path)


def test_real_producers_remain_rejected_by_executor(tmp_path):
    for row in producers.producer_catalog()["producers"]:
        if row["producer_id"] in {producers.SYNTHETIC, "pocketlab-lite.docs-playwright", "browser-tests"}:
            continue
        with pytest.raises(p.PolicyError, match="P3_PRODUCER_AUTHORITY_UNSUPPORTED"):
            authority.registered_authority(tmp_path, row["producer_id"])
    assert not list(tmp_path.iterdir())
