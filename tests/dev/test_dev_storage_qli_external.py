"""Deferred QL-I external trust-anchor and custody regressions."""
from __future__ import annotations

from pathlib import Path
import os
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_anchor as anchor
import qualification_egress as egress


def test_c3_rejects_candidate_symlink_entrypoint(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("pass", encoding="utf-8")
    root = tmp_path / "run"
    root.mkdir()
    link = root / "candidate.py"
    link.symlink_to(outside)
    with pytest.raises(anchor.AnchorError, match="QLI_C3_CANDIDATE_PRIVILEGED_ENTRYPOINT_DENIED"):
        anchor.reject_candidate_privileged_entrypoint(root, link)


def test_c3_rejects_executor_owned_mutable_entrypoint(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("pass", encoding="utf-8")
    root = tmp_path / "run"
    root.mkdir()
    with pytest.raises(anchor.AnchorError, match="QLI_C3_PROTECTED_ENTRYPOINT_REQUIRED"):
        anchor.reject_candidate_privileged_entrypoint(root, outside)


def test_c3_rejects_hardlinked_entrypoint(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("pass", encoding="utf-8")
    root = tmp_path / "run"
    root.mkdir()
    linked = tmp_path / "linked.py"
    linked.hardlink_to(outside)
    with pytest.raises(anchor.AnchorError, match="QLI_C3_PROTECTED_ENTRYPOINT_REQUIRED"):
        anchor.reject_candidate_privileged_entrypoint(root, linked)


def test_egress_requires_https_and_allowlisted_host():
    policy = {"egress": {
        "launcher": "/run/qli/launcher", "launcher_sha256": "a" * 64,
        "policy_digest": "b" * 64, "network_namespace": {"device": 1, "inode": 2},
        "cgroup_identity": "c" * 64, "allowed_hosts": ["api.github.com"],
        "max_response_bytes": 1024, "max_retries": 1, "total_seconds": 10,
        "attestation_path": "/run/qli/attestation.json", "attestation_sha256": "d" * 64,
    }}
    with pytest.raises(egress.EgressError, match="QLI_EGRESS_DESTINATION_DENIED"):
        egress.validate_url(policy, "http://api.github.com/repos/example/example")
