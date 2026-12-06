"""Protected producer metadata regressions; no actual runtime, release or cache operations."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_adapters as a
import dev_storage_policy as p
import dev_storage_protected as protected

AT = "2026-12-06T00:00:00Z"


def test_controller_root_marker_is_no_clobber(tmp_path):
    root = tmp_path / "controller"
    root.mkdir(mode=0o700)
    digest = protected.publish_root_owner(root, "qualification-controller", "a" * 24, "b" * 40)
    marker = json.loads((root / protected.ROOT_OWNER).read_text())
    assert protected.digest(marker) == digest
    assert marker["execution_authorization"] is False
    assert marker["reference_complete"] is False
    with pytest.raises(FileExistsError):
        protected.publish_root_owner(root, "qualification-controller", "a" * 24, "b" * 40)


def test_validation_projection_excludes_raw_output(tmp_path, monkeypatch):
    payload = {"source_commit": "a" * 40, "exit_code": 1,
               "started_at": AT, "ended_at": AT, "stdout": "private sentinel",
               "command": ["private sentinel"], "artifact_paths": ["private sentinel"]}
    receipt = protected.validation_receipt(payload)
    assert "private sentinel" not in json.dumps(receipt)
    relative = ".pocketlab-dev/validation/p4-receipts/" + "a" * 32 + ".json"
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(receipt))
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    facts = a.observe_selected(tmp_path, [relative], AT)
    row = facts["artifacts"][0]
    assert row["producer_id"] == "security-assurance"
    assert row["signals"]["audit_hold"] is True
    assert row["signals"]["investigation_hold"] is True
    assert row["reference_complete"] is False
    report = p.evaluate(p.load_json(p.CONTRACT / "policy.json"),
                        p.load_json(p.CONTRACT / "producer-registry.json"), facts, AT)
    assert report["decisions"][0]["execution_authorization"] is False


def test_tool_install_receipt_is_not_regeneration_proof(tmp_path, monkeypatch):
    relative = ".pocketlab-dev/tools/documentation-security/receipts/tool.json"
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"tool": "tool", "version": "1", "sha256": "b" * 64}))
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    row = a.observe_selected(tmp_path, [relative], AT)["artifacts"][0]
    assert row["producer_id"] == "developer-tool-cache"
    assert row["regeneration_verified"] is False
    assert row["reference_complete"] is False
