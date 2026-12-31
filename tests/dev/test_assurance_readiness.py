"""Deterministic M10 readiness projection contracts; no live evidence or dispatch."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import assurance_readiness as readiness
from assurance_source import digest

NOW = datetime(2026, 12, 31, tzinfo=timezone.utc)
AS_OF = "2026-12-31T00:00:00Z"
SOURCE = {
    "candidate_commit": "a" * 40,
    "candidate_tree": "b" * 40,
    "base_commit": "c" * 40,
    "base_tree": "d" * 40,
    "checkout": "MATCH",
    "workspace_state": "CLEAN",
    "untracked": False,
    "ignored": False,
    "shallow": False,
    "repository": "local-root",
}


def _plan(*, required=True):
    return {
        "schema_version": "assurance-plan/v1",
        "plan_id": "e" * 64,
        "inputs": {"impact": "1" * 64, "lanes": "2" * 64, "policy": "3" * 64},
        "uncertainties": [],
        "ci_obligations": ["quick-and-docs"],
        "lanes": [{
            "id": "unit", "route": "lite:test:backend", "owner": "Taskfile.yml",
            "scope": "unit", "registered": True, "required": required,
            "prerequisites": ["git", "python"], "producer": None,
            "evidence": "test-summary", "effect": "local-tests", "disposition": "mandatory",
        }],
    }


@pytest.fixture
def seams(monkeypatch):
    monkeypatch.setattr(readiness, "workspace", lambda *args: deepcopy(SOURCE))
    monkeypatch.setattr(readiness, "build_plan", lambda *args: _plan())
    monkeypatch.setattr(readiness, "capacity", lambda *args: {
        "status": "VERIFIED", "accounting": "INCOMPLETE", "physical": "VERIFIED",
        "reservation": "completed", "boundaries": [], "reasons": [],
    })
    monkeypatch.setattr(readiness, "_file_digest", lambda *args: "f" * 64)


def _schema(report):
    readiness.schema(ROOT, "readiness", report)
    return report


def _receipt(identifier, *, profile="qualification", status="VERIFIED", **extra):
    return readiness.fixture_receipt(SOURCE, identifier, profile=profile, status=status,
                                     observed_at="2026-12-30T00:00:00Z", **extra)


def _green_evidence(profile="qualification"):
    return {
        "receipts": {"lane:unit": _receipt("lane:unit", profile=profile)},
        "ci": {"ci:quick-and-docs": _receipt("ci:quick-and-docs", profile=profile, target="hosted")},
    }


def test_development_source_scope_is_ready_but_never_authorizes(seams):
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "development", as_of=AS_OF, now=NOW))
    assert report["aggregate"]["decision"] == "READY FOR SCOPED OWNER REVIEW"
    assert report["scope"] == "source-only Dev/Test review"
    assert report["execution_authorization"] is False
    assert report["blockers"] == []
    assert any(row["id"] == "artifact:source-package" and row["mandatory"] is False
               for row in report["obligations"])


def test_fixture_qualification_receipts_close_only_the_declared_scope(seams):
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "qualification", as_of=AS_OF,
                                     now=NOW, evidence=_green_evidence()))
    assert report["aggregate"]["decision"] == "READY FOR SCOPED OWNER REVIEW"
    assert report["aggregate"]["mandatory_verified"] == report["aggregate"]["mandatory_total"]
    lane = next(row for row in report["obligations"] if row["id"] == "lane:unit")
    assert lane["evidence"]["kind"] == "fixture"
    assert lane["evidence"]["candidate_tree"] == SOURCE["candidate_tree"]
    assert report["execution_authorization"] is False


def test_release_remains_blocked_when_fixture_and_ci_are_green(seams):
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "release", as_of=AS_OF,
                                     now=NOW, evidence=_green_evidence("release")))
    assert report["aggregate"]["decision"] == "NOT READY — INCOMPLETE/BLOCKED"
    blocker_ids = {row["id"] for row in report["blockers"]}
    assert {"artifact:source-package", "lifecycle:trusted-release", "platform:native", "owner:approval"} <= blocker_ids
    assert report["execution_authorization"] is False


def test_fully_populated_synthetic_release_still_cannot_authorize(seams):
    initial = readiness.assess(ROOT, "main", "HEAD", "release", as_of=AS_OF, now=NOW,
                               evidence=_green_evidence("release"))
    evidence = {"receipts": {}, "ci": {}, "requirements": {}, "security": {}}
    for row in initial["obligations"]:
        if not row["mandatory"] or row["id"] == "source:candidate-identity":
            continue
        receipt = _receipt(row["id"], profile="release", target=row["target"])
        if row["id"].startswith("ci:"):
            evidence["ci"][row["id"]] = receipt
        elif row["id"].startswith("lane:"):
            evidence["receipts"][row["id"]] = receipt
        elif row["id"] == "security:coverage":
            evidence["security"][row["id"]] = {**receipt, "coverage_complete": True}
        else:
            evidence["requirements"][row["id"]] = receipt
    artifact = _receipt("artifact:source-package", profile="release", target="release",
                        type="source-package", digest="9" * 64)
    evidence["artifact"] = {**artifact, "source_commit": SOURCE["candidate_commit"],
                             "source_tree": SOURCE["candidate_tree"]}
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "release", as_of=AS_OF,
                                     now=NOW, evidence=evidence))
    assert report["aggregate"]["decision"] == "READY FOR SCOPED OWNER REVIEW"
    assert report["execution_authorization"] is False
    assert report["identity"]["artifact"]["status"] == "VERIFIED"


def test_wrong_candidate_and_invalid_attempt_fail_closed(seams):
    evidence = _green_evidence()
    evidence["receipts"]["lane:unit"] = _receipt("lane:unit", candidate_commit="z" * 40)
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "qualification", as_of=AS_OF,
                                     now=NOW, evidence=evidence))
    lane = next(row for row in report["obligations"] if row["id"] == "lane:unit")
    assert lane["status"] == "INCOMPATIBLE"
    assert lane["reason_code"] == "EVIDENCE_BINDING_INVALID"

    retry = _receipt("lane:unit", attempt=2, attempt_history=("FAILED", "VERIFIED"))
    status, proof, reason = readiness._apply_receipt(retry, SOURCE, "qualification", AS_OF)
    assert status == "VERIFIED" and proof["original_outcome"] == "FAILED" and reason == "EVIDENCE_VERIFIED"


def test_schema_target_and_expiry_mismatches_never_become_proof(seams):
    foreign = _receipt("lane:unit")
    foreign["schema_version"] = "future/v9"
    status, _, reason = readiness._apply_receipt(foreign, SOURCE, "qualification", AS_OF,
                                                  expected_target="devpc")
    assert status == "INCOMPATIBLE" and reason == "EVIDENCE_SCHEMA_INCOMPATIBLE"

    wrong_target = _receipt("lane:unit")
    wrong_target["fixture"] = False
    wrong_target["target"] = "native"
    status, _, reason = readiness._apply_receipt(wrong_target, SOURCE, "qualification", AS_OF,
                                                  expected_target="devpc")
    assert status == "INCOMPATIBLE" and reason == "EVIDENCE_TARGET_MISMATCH"

    expired = _receipt("lane:unit", expires_at="2026-12-30T00:00:00Z")
    status, proof, reason = readiness._apply_receipt(expired, SOURCE, "qualification", AS_OF,
                                                     expected_target="devpc")
    assert status == "STALE" and proof["freshness"] == "STALE" and reason == "EVIDENCE_STALE"
    with pytest.raises(ValueError, match="AS_OF_FUTURE"):
        readiness.parse_as_of("2027-01-01T00:00:00Z", now=NOW)


def test_untyped_or_mismatched_artifact_remains_an_explicit_blocker(seams):
    evidence = _green_evidence("release")
    evidence["artifact"] = {"source_commit": SOURCE["candidate_commit"],
                             "source_tree": SOURCE["candidate_tree"],
                             "digest": "9" * 64, "profile": "release",
                             "observed_at": "2026-12-30T00:00:00Z"}
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "release", as_of=AS_OF,
                                     now=NOW, evidence=evidence))
    artifact = next(row for row in report["obligations"] if row["id"] == "artifact:source-package")
    assert artifact["status"] == "INCOMPATIBLE"
    assert artifact["reason_code"] == "EVIDENCE_SCHEMA_INCOMPATIBLE"
    assert report["execution_authorization"] is False


def test_security_review_proposal_is_not_risk_acceptance(seams):
    evidence = _green_evidence("release")
    evidence["security"] = {"security:coverage": _receipt("security:coverage", profile="release",
                                                            target="release", review_only=True,
                                                            coverage_complete=True)}
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "release", as_of=AS_OF,
                                     now=NOW, evidence=evidence))
    security = next(row for row in report["obligations"] if row["id"] == "security:coverage")
    assert security["status"] == "REVIEW_NEEDED"
    assert security["mandatory"] is True
    assert report["aggregate"]["decision"] == "NOT READY — INCOMPLETE/BLOCKED"


def test_comparison_is_like_for_like_and_preserves_dispositions(seams):
    baseline = readiness.assess(ROOT, "main", "HEAD", "qualification", as_of=AS_OF, now=NOW,
                               evidence={})
    current = readiness.assess(ROOT, "main", "HEAD", "qualification", as_of=AS_OF, now=NOW,
                              evidence=_green_evidence())
    result = readiness.compare_reports(current, baseline)
    assert result["eligible"] is True
    assert any(row["disposition"] == "RESOLVED_WITH_EVIDENCE" for row in result["changes"])
    assert all(row["obligation_id"] != "storage:admission" for row in result["changes"])
    changed = deepcopy(current)
    changed["identity"]["fingerprints"]["policy"] = digest("changed-policy")
    incomparable = readiness.compare_reports(changed, baseline)
    assert incomparable["eligible"] is False
    assert "fingerprint_policy_changed" in incomparable["reasons"]
    changed_identity = deepcopy(current)
    changed_identity["identity"]["candidate_commit"] = "f" * 40
    incomparable = readiness.compare_reports(changed_identity, baseline)
    assert "identity_candidate_commit_changed" in incomparable["reasons"]


def test_private_export_is_digest_addressed_and_read_only_comparison(tmp_path, seams, monkeypatch):
    monkeypatch.setattr(readiness, "EXPORT_ROOT", tmp_path)
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "development", as_of=AS_OF, now=NOW))
    exported = readiness.export_report(report)
    assert exported["report_id"] == readiness._report_id(exported)
    assert list(tmp_path.glob("*.json"))
    loaded = readiness._read_export(exported["report_id"])
    assert loaded["execution_authorization"] is False
    with pytest.raises(ValueError):
        readiness._read_export("../foreign")


def _ci_run_payload():
    return {
        "id": 685001, "repository": {"full_name": "dexter-lab-ctrl/pocket-lab-lite"},
        "workflow_name": "Pocket Lab Lite quality", "path": readiness.CI,
        "event": "pull_request", "head_sha": SOURCE["candidate_commit"],
        "head_branch": "feat/test", "run_attempt": 1,
        "updated_at": "2026-12-31T00:00:00Z",
        "pull_requests": [{"number": 685, "head": {"sha": SOURCE["candidate_commit"]},
                            "base": {"sha": SOURCE["base_commit"], "ref": "main"}}],
    }


def _ci_jobs_payload(name="quick-and-docs", *, conclusion="success", status="completed"):
    return {"jobs": [{
        "id": 9001, "name": name, "status": status, "conclusion": conclusion,
        "steps": [{"name": marker, "status": "completed", "conclusion": "success"}
                   for marker in readiness.CI_JOB_SCOPE[name]],
    }]}


def test_public_collection_consumes_authenticated_ci_and_rejects_merge_jobs(seams, monkeypatch):
    monkeypatch.setattr(readiness, "_github_repository",
                        lambda root: "dexter-lab-ctrl/pocket-lab-lite")
    monkeypatch.setattr(readiness, "_ci_checkout_mode",
                        lambda root, job: ("EXACT_CANDIDATE" if job == "quick-and-docs" else "SYNTHETIC_MERGE",
                                           "f" * 64))
    monkeypatch.setattr(readiness, "_github_api",
                        lambda root, endpoint: (_ci_run_payload() if "/jobs" not in endpoint
                                               else _ci_jobs_payload()))
    evidence, collection = readiness.collect_evidence(
        ROOT, "main", "HEAD", "qualification", as_of=AS_OF, now=NOW, ci_run="685001")
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "qualification", as_of=AS_OF, now=NOW,
                                     evidence=evidence, collection=collection))
    ci = next(row for row in report["obligations"] if row["id"] == "ci:quick-and-docs")
    assert collection["mode"] == "AUTHENTICATED_CI"
    assert collection["sources"][0]["authenticated"] is True
    assert ci["status"] == "VERIFIED"
    assert ci["evidence"]["kind"] == "ci"
    assert report["execution_authorization"] is False


def test_missing_real_receipt_proof_fields_fail_closed(seams):
    receipt = _receipt("lane:unit")
    receipt["fixture"] = False
    receipt["target"] = "devpc"
    receipt.pop("profile")
    receipt.pop("digest", None)
    receipt.pop("reference", None)
    status, proof, reason = readiness._apply_receipt(
        receipt, SOURCE, "qualification", AS_OF, expected_target="devpc")
    assert status == "INCOMPATIBLE"
    assert reason == "EVIDENCE_FIELD_MISSING"
    assert set(("profile", "digest", "reference")) <= set(proof["absent_fields"])


def test_artifact_binding_is_normalized_before_blockers_and_checklist(seams):
    artifact = _receipt("artifact:source-package", profile="release", target="release")
    artifact["fixture"] = False
    artifact["source_commit"] = SOURCE["candidate_commit"]
    artifact["source_tree"] = SOURCE["candidate_tree"]
    artifact["digest"] = "9" * 64
    artifact["reference"] = digest(artifact)
    evidence = _green_evidence("release")
    evidence["artifact"] = artifact
    report = _schema(readiness.assess(ROOT, "main", "HEAD", "release", as_of=AS_OF,
                                     now=NOW, evidence=evidence))
    row = next(item for item in report["obligations"] if item["id"] == "artifact:source-package")
    assert row["status"] == "VERIFIED"
    assert row["id"] not in {item["id"] for item in report["blockers"]}
    assert row["id"] not in {item["obligation_id"] for item in report["checklist"]}
    assert report["aggregate"]["status_counts"]["VERIFIED"] >= 2
