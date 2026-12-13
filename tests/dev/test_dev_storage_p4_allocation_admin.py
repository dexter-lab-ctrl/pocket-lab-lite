"""Bounded Q8-003 administrator-boundary regressions.

These tests exercise only the source-owned request validation.  They do not
invoke root, create identities, change FUSE policy, mount filesystems, or
start the allocation service.
"""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_p4_allocation_admin as admin


def _review():
    return {
        "repository": admin.REPOSITORY,
        "branch": admin.BRANCH,
        "source_head": "a" * 40,
        "source_tree": "b" * 40,
        "workspace": "c" * 64,
        "contracts_digest": "d" * 64,
        "qualification_run_id": "e" * 32,
        "executor_id": "f" * 64,
        "producer_id": "pocketlab-lite.docs-playwright",
        "artifact_class": "deterministic-completion-summary",
        "capabilities": ["archive", "recover"],
        "profile_id": "p4-small-completion-summary/v1",
    }


def test_review_accepts_only_the_optional_standard_journal(tmp_path):
    path = tmp_path / "review.json"
    value = _review()
    value["standard_reservation_journal"] = str(tmp_path / "reservations.sqlite3")
    path.write_text(json.dumps(value), encoding="utf-8")

    observed = admin._review(
        path, run_id=value["qualification_run_id"],
        source_head=value["source_head"], source_tree=value["source_tree"],
        executor_id=value["executor_id"])

    assert observed == value


def test_review_rejects_unreviewed_scope_or_profile_fields(tmp_path):
    path = tmp_path / "review.json"
    value = _review()
    value["unexpected"] = True
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(admin.AllocationAdminError, match="P4_Q8_ALLOCATION_REVIEW_INVALID"):
        admin._review(path, run_id=value["qualification_run_id"],
                      source_head=value["source_head"],
                      source_tree=value["source_tree"],
                      executor_id=value["executor_id"])

    value.pop("unexpected")
    value["profile_id"] = "p4-managed-compressed-package/v1"
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(admin.AllocationAdminError, match="P4_Q8_ALLOCATION_REVIEW_INVALID"):
        admin._review(path, run_id=value["qualification_run_id"],
                      source_head=value["source_head"],
                      source_tree=value["source_tree"],
                      executor_id=value["executor_id"])
