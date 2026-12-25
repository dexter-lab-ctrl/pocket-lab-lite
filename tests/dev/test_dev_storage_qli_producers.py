"""Deferred QL-I producer and child-egress regressions; no network effects."""
from __future__ import annotations

from pathlib import Path
import os
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_egress as egress
import qualification_producer_review as review


def policy():
    return {"egress": {
        "launcher": "/run/qli/egress-launcher", "launcher_sha256": "a" * 64,
        "policy_digest": "b" * 64, "network_namespace": {"device": 1, "inode": 2},
        "cgroup_identity": "c" * 64, "allowed_hosts": ["api.github.com", "pypi.org"],
        "max_response_bytes": 1024, "max_retries": 2, "total_seconds": 30,
        "attestation_path": "/run/qli/attestation.json", "attestation_sha256": "d" * 64,
    }}


@pytest.mark.parametrize("url", [
    "http://api.github.com/repos/example/example",
    "https://evil.example/repos/example/example",
    "https://api.github.com@evil.example/repos/example/example",
    "https://api.github.com:443/repos/example/example",
])
def test_upstream_scope_rejects_unapproved_destinations(url):
    with pytest.raises(egress.EgressError, match="QLI_EGRESS_DESTINATION_DENIED"):
        egress.validate_url(policy(), url)


def test_child_environment_removes_credentials_and_proxy(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setenv("HTTPS_PROXY", "proxy")
    value = egress.child_environment(policy())
    assert "GITHUB_TOKEN" not in value
    assert value["HTTPS_PROXY"] == ""
    assert value["POCKETLAB_QLI_EGRESS_REQUIRED"] == "1"


def test_child_environment_removes_unlisted_secret_and_token_names(monkeypatch):
    monkeypatch.setenv("CUSTOM_TOKEN", "secret")
    monkeypatch.setenv("SERVICE_SECRET_VALUE", "secret")
    value = egress.child_environment(policy())
    assert "CUSTOM_TOKEN" not in value
    assert "SERVICE_SECRET_VALUE" not in value


def test_egress_policy_rejects_unexpected_fields():
    altered = {**policy(), "egress": {**policy()["egress"], "unreviewed_proxy": "http://proxy"}}
    with pytest.raises(egress.EgressError, match="QLI_EGRESS_POLICY_FIELDS_INVALID"):
        egress.validate_url(altered, "https://api.github.com/repos/example/example")


def test_run_child_invokes_non_executable_reviewed_launcher_with_trusted_python():
    source = (ROOT / "scripts/dev/lite/qualification_egress.py").read_text(encoding="utf-8")
    assert 'interpreter, _ = qtc._trusted_interpreter()' in source
    assert 'command = [str(interpreter), "-B", str(launcher)' in source
    assert 'if qtc._cgroup_identity(cgroup) != egress["cgroup_identity"]' in source


def test_producer_claims_require_exact_source_identity():
    with pytest.raises(review.ReviewError, match="QLI_PRODUCER_SOURCE_IDENTITY_INVALID"):
        review.claims({}, "a" * 32, "Q4-005", {
            "evidence_payload": {}, "fixture_observation": {},
            "source_head": "main", "source_tree": "b" * 40,
        }, grant_id="a" * 32)


def test_producer_claims_bind_artifact_digest_to_fixture_observation():
    body = {
        "evidence_payload": {}, "fixture_observation": {"run": "fresh"},
        "source_head": "a" * 40, "source_tree": "b" * 40,
    }
    result = review.claims(
        {"target_identity": "1" * 64},
        "a" * 32,
        "Q4-005",
        body,
        grant_id="a" * 32,
    )
    import dev_storage_policy as storage_policy
    assert result["artifact_digest"] == storage_policy.digest(body["fixture_observation"])


def test_producer_scope_rejects_unknown_case():
    with pytest.raises(review.ReviewError, match="QLI_PRODUCER_REVIEW_SCOPE_INVALID"):
        review.claims({}, "a" * 32, "Q4-999", {
            "evidence_payload": {}, "fixture_observation": {},
            "source_head": "a" * 40, "source_tree": "b" * 40,
        }, grant_id="a" * 32)
