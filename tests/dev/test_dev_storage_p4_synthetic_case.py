"""Future synthetic lifecycle observation regressions."""
from pathlib import Path
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_synthetic_case as synthetic
import dev_storage_case_evidence as evidence


def review():
    return {"qualification_run_id": "1" * 32, "source_head": "2" * 40,
            "source_tree": "3" * 40, "workspace": "4" * 64, "executor_id": "5" * 64,
            "producer_id": "browser-tests", "artifact_class": "deterministic-completion-summary",
            "profile_id": "p4-small-completion-summary/v1", "capabilities": ["archive", "recover"]}


def test_copy_readback_binds_fixture_and_detects_unexpected_effect(tmp_path):
    value = synthetic.prepare(tmp_path, review())
    scope = tmp_path / synthetic.name(review()["qualification_run_id"])
    synthetic.execute(scope)
    observation = synthetic.readback(tmp_path, review(), value)
    assert observation["source_before"] == observation["source_after"]
    assert observation["source_content_digest"] == observation["restore_content_digest"]
    assert observation["execution_authorization"] is False
    with pytest.raises(FileExistsError):
        synthetic.prepare(tmp_path, review())
    with pytest.raises(p.PolicyError):
        synthetic.readback(tmp_path, {**review(), "source_tree": "5" * 40})
    with pytest.raises(p.PolicyError):
        synthetic.readback(tmp_path, {**review(), "capabilities": ["recover", "restore"]})
    (scope / "archives" / "unexpected").touch()
    with pytest.raises(p.PolicyError, match="P4_SYNTHETIC_UNEXPECTED_EFFECT"):
        synthetic.readback(tmp_path, review(), value)


def test_synthetic_requires_versioned_observation():
    case = {"case_id": synthetic.CASE, "command": synthetic.COMMAND}
    with pytest.raises(p.PolicyError, match="P4_CASE_SYNTHETIC_OBSERVATION_REQUIRED"):
        evidence.verify_fixture({"schema_version": evidence.CASE_V1}, case, {})
