"""Deferred QL-I independent runtime-readback regressions; no live service."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_runtime_readback as readback


def _binding():
    return {
        "candidate_commit": "a" * 40,
        "baseline_commit": "b" * 40,
        "qualification_run_id": "c" * 32,
        "grant_identity": "d" * 32,
        "target_identity": "1" * 64,
        "session_identity": "session",
        "principal_identity": "principal",
        "operation_id": "e" * 32,
        "purpose": "backend-runtime-promotion",
        "revocation_state": "active",
    }


def _claims():
    return {
        "candidate_sha": "a" * 40,
        "current_production_sha": "b" * 40,
        "grant_id": "d" * 32,
        "checkpoint_sha256": "f" * 64,
        "preflight_sha256": "1" * 64,
        "artifact_sha256": "2" * 64,
        "target_identity": "1" * 64,
    }


def _request(**changes):
    value = {
        "schema_version": readback.VERSION,
        "nonce": "3" * 64,
        "operation_id": "e" * 32,
        "purpose": "promotion",
        "binding": _binding(),
        "claims": _claims(),
    }
    value.update(changes)
    return value


def test_readback_request_binds_the_exact_grant_and_checkpoint():
    purpose, binding, claims = readback._validate_request(_request())
    assert purpose == "promotion"
    assert binding["grant_identity"] == claims["grant_id"]
    assert claims["checkpoint_sha256"] == "f" * 64


@pytest.mark.parametrize("change", [
    {"claims": {**_claims(), "grant_id": "4" * 32}},
    {"claims": {**_claims(), "candidate_sha": "5" * 40}},
    {"claims": {**_claims(), "checkpoint_sha256": "not-a-digest"}},
    {"binding": {**_binding(), "session_identity": "other-session"}},
    {"purpose": "production"},
])
def test_readback_rejects_caller_substitution(change):
    with pytest.raises(readback.ReadbackError):
        readback._validate_request(_request(**change))


def test_readback_rejects_symlinked_runtime_state(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    (root / "state.json").symlink_to(target)
    with pytest.raises(readback.ReadbackError, match="QLI_READBACK_SYMLINK_REJECTED"):
        readback._safe_file(root, "state.json")


def test_readback_rejects_hardlinked_runtime_state(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    (root / "state.json").hardlink_to(target)
    with pytest.raises(readback.ReadbackError, match="QLI_READBACK_STATE_INVALID"):
        readback._safe_file(root, "state.json")
