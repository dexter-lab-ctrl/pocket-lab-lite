"""Read-only genuine Git history and bounded retained-evidence regressions."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_case_evidence as cases
import dev_storage_c3_retained as retained
import dev_storage_policy as p
from dev_storage_fs import absolute_dir


def test_original_c2_git_objects_and_profile():
    body = {"source_head": retained.SOURCE_HEAD, "source_tree": retained.SOURCE_TREE,
            "binding": {"profile_id": "p4-small-completion-summary/v1"}}
    catalog = cases.historical_contract(ROOT, body, cases.CATALOG)
    cases.validate_historical_schema(ROOT, body, "p4-qualification-case-catalog", catalog)
    assert len(catalog["cases"]) == 59
    reconstructed, profile = cases.historical_implementation_binding(ROOT, body, include_profile=True)
    assert reconstructed["profile_digest"] == p.digest([body["binding"]["profile_id"], profile])
    assert len(reconstructed["integration_digest"]) == 64
    assert len(retained.closure(ROOT)) == 22
    with pytest.raises(p.PolicyError):
        cases.historical_contract(ROOT, {**body, "source_tree": "0" * 40}, cases.CATALOG)
    with pytest.raises(p.PolicyError):
        cases.historical_contract(ROOT, {**body, "source_head": "0" * 40}, cases.CATALOG)


def test_historical_partial_scope_does_not_widen_current_admission():
    body = {"source_head": retained.SOURCE_HEAD, "source_tree": retained.SOURCE_TREE,
            "binding": {"producer_id": "browser-tests",
                        "artifact_class": "deterministic-completion-summary",
                        "capabilities": ["archive", "recover"],
                        "profile_id": "p4-small-completion-summary/v1"}}
    historical = cases.historical_contract(ROOT, body, cases.CATALOG)

    with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE"):
        cases.required_cases(body["binding"], historical)

    required = cases.required_cases(body["binding"], historical, historical=True)
    assert len(required) == 20
    assert "Q8-008" in required


@pytest.mark.parametrize("name", ["../outside.signed.json", "/outside.signed.json",
                                  "a/../outside.signed.json", "unknown.json"])
def test_retained_path_is_bounded(tmp_path, name):
    with absolute_dir(tmp_path) as fd:
        with pytest.raises(p.PolicyError, match="P4_C3_EVIDENCE_PATH_INVALID"):
            retained.read_relative(fd, name)


def test_retained_symlink_is_not_read(tmp_path):
    target = tmp_path / "target.signed.json"
    target.write_text("{}")
    (tmp_path / "link.signed.json").symlink_to(target)
    with absolute_dir(tmp_path) as fd:
        with pytest.raises((p.PolicyError, OSError)):
            retained.read_relative(fd, "link.signed.json")
