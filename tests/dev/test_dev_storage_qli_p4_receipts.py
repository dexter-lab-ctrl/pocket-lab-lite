"""QL-I/P4 receipt-boundary fixtures; no producer, network, or signer service."""
from pathlib import Path
import hashlib
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_case_evidence as case_evidence
import dev_storage_policy as p
from dev_storage_fs import absolute_dir
from dev_storage_receipts import atomic_record
import qualification_producer_review as producer_review


def _fixture(tmp_path, monkeypatch, case):
    catalog = case_evidence.load_catalog()
    definition = next(row for row in catalog["cases"] if row["case_id"] == case)
    from dev_storage_activation import binding_for_workspace
    from dev_storage_summary_authority import _integration_digest
    binding = binding_for_workspace(
        "a" * 64, "developer-tool-cache", _integration_digest(),
        ["archive", "recover"], artifact_class="managed-cache-generation-payload")
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    policy = {
        "checkout": str(tmp_path), "workspace": "a" * 64,
        "source_head": "b" * 40, "source_tree": "c" * 40,
        "reviewer_public_key": public,
    }
    run_id = "d" * 32
    evidence_payload = {
        "exit_code": 0, "elapsed_ms": 1, "output_bytes": 0,
        "output_digest": hashlib.sha256(b"").hexdigest(), "output_complete": True,
    }
    body = {
        "schema_version": case_evidence.CASE_V1,
        "binding": binding, "source_head": policy["source_head"],
        "source_tree": policy["source_tree"], "qualification_run_id": run_id,
        "scenario_id": "Q4", "case_id": case,
        "definition_digest": p.digest(definition),
        "fixture_digest": p.digest(definition["fixture"]),
        "executor_id": hashlib.sha256(bytes.fromhex(public)).hexdigest(),
        "assurance_profile": "enhanced",
        "assurance_classification": "ENHANCED_REQUIRED",
        "started_at": "2026-12-17T00:00:00Z",
        "completed_at": "2026-12-17T00:00:01Z", "result": "passed",
        "expected_outcome": "exit_zero", "evidence_payload": evidence_payload,
        "evidence_payload_digest": p.digest(evidence_payload),
        "previous_receipt": None,
    }
    output = tmp_path / "output"
    output.mkdir(mode=0o700)
    monkeypatch.setattr(producer_review, "_draft", lambda *_args, **_kwargs: body)
    # The fixture exercises the native verifier's V1 case path without
    # pretending to have run the real GitHub/PyPI producer lane.
    monkeypatch.setattr(case_evidence, "real_lane", lambda _case: None)
    return policy, run_id, output, body, key, public


@pytest.mark.parametrize("case", ["Q4-005", "Q4-006"])
def test_native_p4_signed_receipt_is_verified_for_each_qli_case(tmp_path, monkeypatch, case):
    policy, run_id, output, body, key, _ = _fixture(tmp_path, monkeypatch, case)
    signed = {"body": body, "signature": key.sign(p.canonical(body)).hex()}
    with absolute_dir(output) as fd:
        atomic_record(fd, case + ".signed.json", signed,
                      schema="p4-qualification-case-receipt")

    result = producer_review.p4_receipt_readback(policy, run_id, case, output)

    assert result["status"] == "p4_signed_receipt_verified"
    assert result["receipt_schema"] == case_evidence.CASE_V1
    assert result["verifier"] == "dev_storage_case_evidence._verify+verify_fixture"
    assert result["assembly_owner"] == "dev_storage_case_runner.assemble"
    assert result["assembly_scope"].startswith("full-catalog-only")


def test_p4_receipt_wrong_key_and_changed_body_are_rejected(tmp_path, monkeypatch):
    policy, run_id, output, body, key, _ = _fixture(tmp_path, monkeypatch, "Q4-005")
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    wrong_key = Ed25519PrivateKey.generate()
    signed_path = output / "Q4-005.signed.json"
    with absolute_dir(output) as fd:
        atomic_record(fd, signed_path.name, {
            "body": body, "signature": wrong_key.sign(p.canonical(body)).hex(),
        }, schema="p4-qualification-case-receipt")
    with pytest.raises(producer_review.ReviewError, match="P4_CASE_RECEIPT_SIGNATURE_INVALID"):
        producer_review.p4_receipt_readback(policy, run_id, "Q4-005", output)

    signed_path.unlink()
    changed = {**body, "source_tree": "e" * 40}
    with absolute_dir(output) as fd:
        atomic_record(fd, signed_path.name, {
            "body": changed, "signature": key.sign(p.canonical(changed)).hex(),
        }, schema="p4-qualification-case-receipt")
    with pytest.raises(producer_review.ReviewError, match="QLI_P4_SIGNED_RECEIPT_BINDING_INVALID"):
        producer_review.p4_receipt_readback(policy, run_id, "Q4-005", output)


def test_qli_review_requires_native_p4_receipt(tmp_path, monkeypatch):
    policy, run_id, output, body, _key, _ = _fixture(tmp_path, monkeypatch, "Q4-006")
    with pytest.raises(producer_review.ReviewError, match="QLI_P4_SIGNED_RECEIPT_REQUIRED"):
        producer_review.review(
            policy, "f" * 64, run_id, "Q4-006", output,
            {"candidate_commit": body["source_head"],
             "candidate_tree": body["source_tree"]},
            reviewer_attestation={})
