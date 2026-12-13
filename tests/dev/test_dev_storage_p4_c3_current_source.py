from copy import deepcopy
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_c2_c3_handoff as handoff
import dev_storage_policy as policy


SOURCE = {
    "source_head": "3c28bc7fa40343965f79906ac70c6e37625b8c63",
    "source_tree": "f8a720397a0dfeaddc541a5c85d351b1e39e1e9f",
    "qualification_run_id": "bb6bc57d4febee131b5fac7cc75f8143",
    "workspace_identity": "c89e8918b406699c6461edc322925926d0c69e4ed4f94ccf1b64990993068a42",
    "executor_id": "db03d63c29a95113bde4410ece45f473af42bb4e649e8e01a1d375ecc58ecf49",
    "manifest_digest": "d" * 64,
}


def _case_ids():
    return sorted(handoff._current_cases(handoff.cases.load_catalog()))


def _manifest():
    return {
        "manifest_digest": SOURCE["manifest_digest"],
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "package_classification": "NEW_CURRENT_SOURCE_C2_QUALIFICATION",
        "historical_substitution": False,
        "original_custody": False,
        "source": {"source_head": SOURCE["source_head"],
                   "source_tree": SOURCE["source_tree"]},
        "qualification_run_id": SOURCE["qualification_run_id"],
        "workspace_identity": SOURCE["workspace_identity"],
        "executor_id": SOURCE["executor_id"],
        "case_ids": _case_ids(),
        "case_count": 22,
        "review_count": 22,
        "terminal_reservation_count": 22,
        "public_key_index": "public-key-index.json",
        "journal_snapshot": "journal/standard-reservations.sqlite3",
        "journal_quiescence": "journal-quiescence.json",
    }


def _expected():
    return SOURCE.copy()


def test_current_source_manifest_rejects_package_and_manifest_mutation():
    value = _manifest()
    with pytest.raises(policy.PolicyError, match="MANIFEST_DIGEST"):
        handoff._validate_current_source_manifest(
            {**value, "manifest_digest": "e" * 64}, _expected(), _case_ids())
    with pytest.raises(policy.PolicyError, match="CASE_SET"):
        mutated = deepcopy(value)
        mutated["case_ids"] = mutated["case_ids"][:-1]
        handoff._validate_current_source_manifest(mutated, _expected(), _case_ids())


@pytest.mark.parametrize("field", [
    "source_head", "source_tree", "qualification_run_id", "workspace_identity",
])
def test_current_source_manifest_rejects_wrong_source_or_run_identity(field):
    expected = _expected()
    expected[field] = "0" * len(expected[field])
    with pytest.raises(policy.PolicyError):
        handoff._validate_current_source_manifest(_manifest(), expected, _case_ids())


def test_current_source_manifest_files_reject_missing_extra_and_cross_case_receipts():
    manifest = {"files": [
        {"path": "receipts/Q4-001.signed.json"},
        {"path": "receipts/Q4-002.signed.json"},
        {"path": "reviews/Q4-001.review.json"},
    ]}
    with pytest.raises(policy.PolicyError):
        handoff._validate_current_manifest_files(
            manifest, {"receipts/Q4-001.signed.json"}, {"reviews/Q4-001.review.json"})
    with pytest.raises(policy.PolicyError):
        handoff._validate_current_manifest_files(
            manifest, {"receipts/Q4-001.signed.json", "receipts/Q4-002.signed.json"},
            {"reviews/Q4-001.review.json", "reviews/Q4-002.review.json"})


def test_current_source_public_key_index_rejects_missing_extra_and_substituted_paths():
    case_ids = _case_ids()
    valid = {
        case_id: {"path": f"receipts/{case_id}.signed.json", "public_key": "a" * 64}
        for case_id in case_ids
    }
    assert len(handoff._validate_current_public_key_index(valid, case_ids)) == 22
    with pytest.raises(policy.PolicyError):
        handoff._validate_current_public_key_index({key: value for key, value in valid.items()
                                                    if key != case_ids[-1]}, case_ids)
    with pytest.raises(policy.PolicyError):
        extra = {**valid, "Q99-999": {"path": "receipts/Q99-999.signed.json",
                                       "public_key": "a" * 64}}
        handoff._validate_current_public_key_index(extra, case_ids)
    with pytest.raises(policy.PolicyError):
        substituted = deepcopy(valid)
        substituted[case_ids[-1]]["path"] = valid[case_ids[0]]["path"]
        handoff._validate_current_public_key_index(substituted, case_ids)


def test_current_source_rejects_incorrect_recovery_predecessor_mapping():
    catalog = handoff.cases.load_catalog()
    recovery = next(item for item in catalog["cases"] if item["case_id"] == "Q9-003")
    predecessor = next(item for item in catalog["cases"] if item["case_id"] == "Q8-008")
    binding = {
        "producer_id": recovery["producer"],
        "artifact_class": recovery["artifact_class"],
        "profile_id": recovery["profile"],
    }
    wrong = {
        "case_id": "Q8-009",
        "operation": predecessor["lifecycle"]["operation"],
        "producer_id": predecessor["producer"],
        "artifact_class": predecessor["artifact_class"],
        "producer_profile": predecessor["profile"],
    }
    with pytest.raises(policy.PolicyError):
        handoff._journal_binding_relation(catalog, recovery["case_id"], binding, wrong)


def test_current_source_rejects_standard_evidence_for_enhanced_admission():
    catalog = handoff.cases.load_catalog()
    classifications = handoff._classifications(catalog, set(_case_ids()))
    enhanced = next(row for row in classifications["cases"]
                    if row["classification"] == "ENHANCED_REQUIRED")
    enhanced["status"] = "QUALIFIED_CURRENT_SOURCE_RECEIPT"
    with pytest.raises(policy.PolicyError, match="ENHANCED_DOWNGRADE"):
        handoff._validate_current_classification(catalog, classifications, _case_ids())


def test_current_source_rejects_revoked_historical_root_without_opening_it(tmp_path):
    with pytest.raises(policy.PolicyError, match="HISTORICAL_INPUT_REJECTED"):
        handoff.admit_current_source(
            tmp_path / "handoff", manifest_digest="d" * 64,
            manifest_file_sha256="e" * 64, source_head="f" * 40,
            source_tree="0" * 40, qualification_run_id="1" * 32,
            workspace_identity="2" * 64, executor_id="3" * 64,
            historical_root=tmp_path / "revoked-historical-root",
        )


def test_current_source_rejects_repository_controlled_handoff_path():
    with pytest.raises(policy.PolicyError, match="PATH_INVALID"):
        handoff._private_dir(ROOT)


def test_current_source_contract_metadata_allows_only_additive_c3_contracts():
    info = handoff.preflight_contracts()
    current = handoff._metadata_digest_files(handoff.cases.load_catalog())
    additive = handoff.C3_CURRENT_SOURCE_ADDITIVE_SCHEMA_NAMES
    package_schemas = {
        name: digest for name, digest in info["schema_digests"].items()
        if name not in additive
    }
    package_info = dict(info)
    package_info["schema_digests"] = package_schemas
    package_info["integration_digest"] = "a" * 64
    package = {
        "schema_version": "pocketlab-lite.p4-c2-contract-digests/v1",
        "case_catalog_digest": info["case_catalog_digest"],
        "policy_digest": info["policy_digest"],
        "registry_digest": info["registry_digest"],
        "scenario_catalog_digest": info["catalog_digest"],
        "integration_digest": package_info["integration_digest"],
        "schema_digests": package_schemas,
    }
    package["contract_fingerprint"] = policy.digest(package_info)
    handoff._validate_current_contract_metadata(package, current, info)

    unauthorized = dict(current)
    unauthorized["schema_digests"] = {
        **info["schema_digests"], "unreviewed.schema.json": "b" * 64,
    }
    with pytest.raises(policy.PolicyError, match="CONTRACT_METADATA_MISMATCH"):
        handoff._validate_current_contract_metadata(package, unauthorized, info)
