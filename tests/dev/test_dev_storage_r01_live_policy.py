"""Independent policy and custody regression source; no actual host setup."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import stat
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_r01_live_policy as q


def document():
    return {
        "schema_version": q.VERSION, "repository": q.REPOSITORY, "branch": q.BRANCH,
        "source_head": "a" * 40, "source_tree": "b" * 40, "executor_uid": 1000,
        "workspace": "c" * 64, "contracts_digest": "d" * 64,
        "catalog_sha256": "e" * 64, "tools_sha256": "f" * 64,
        "checkout": "/home/fixture/pocketlab-p4-qualification-run",
        "evidence_root": "/home/fixture/evidence", "reviewer_public_key": "a" * 64,
        "cgroup_parent": "/sys/fs/cgroup/fixture", "cgroup_identity": "b" * 64,
        "network_namespace": {"device": 4, "inode": 10},
        "anchor": {"socket": "/run/p4/anchor.sock", "service_uid": 1001,
                   "public_key": "c" * 64, "workspace": "d" * 64,
                   "checkpoint_digest": "e" * 64, "sequence": 3},
        "operations": list(q.OPS), "environment": "qualification", "production_access": False,
    }


def parse(doc):
    return q.parse(json.dumps(doc).encode())


def test_exact_policy_shape():
    assert parse(document())["operations"] == list(q.OPS)


def test_repository_and_slash_bearing_feature_branch_are_exact():
    value = parse(document())
    assert value["repository"] == "dexter-lab-ctrl/pocket-lab-lite"
    assert value["branch"] == "feat/dev-storage-p5-automated-maintenance"
    for branch in ("main", "feat/dev-storage-p5-automated-maintenance/other"):
        invalid = document()
        invalid["branch"] = branch
        with pytest.raises(q.PolicyError, match="QLI_POLICY_SCOPE_INVALID"):
            parse(invalid)
    invalid = document()
    invalid["repository"] = "dexter-lab-ctrl/other"
    with pytest.raises(q.PolicyError, match="QLI_POLICY_SCOPE_INVALID"):
        parse(invalid)


@pytest.mark.parametrize("key,value", [
    ("production_access", True), ("environment", "production"),
    ("executor_uid", 0), ("executor_uid", True),
    ("operations", ["Q4-005", "release"]), ("catalog_sha256", ""),
    ("checkout", "/mnt/c/operational"), ("evidence_root", "/data/data"),
    ("cgroup_parent", "/sys/fs/cgroup"), ("network_namespace", {"device": 4, "inode": 0}),
    ("source_head", "main"), ("reviewer_public_key", "unreviewed"),
])
def test_denied_policy_variants(key, value):
    doc = document()
    doc[key] = value
    with pytest.raises(ValueError):
        parse(doc)


def test_no_self_hosting_authority_or_extra_fields():
    doc = document()
    doc["anchor"]["service_uid"] = doc["executor_uid"]
    with pytest.raises(q.PolicyError, match="QLI_POLICY_ANCHOR_INVALID"):
        parse(doc)
    doc = document()
    doc["arbitrary_command"] = ["sudo", "anything"]
    with pytest.raises(q.PolicyError, match="QLI_POLICY_FIELDS_INVALID"):
        parse(doc)


def test_duplicate_json_key():
    raw = json.dumps(document()).encode()
    with pytest.raises(q.PolicyError, match="QLI_POLICY_DUPLICATE_KEY"):
        q.parse(raw[:-1] + b',"production_access":true}')


@pytest.mark.parametrize("uid,mode,links", [
    (1000, stat.S_IFREG | 0o644, 1), (0, stat.S_IFREG | 0o664, 1),
    (0, stat.S_IFLNK | 0o777, 1), (0, stat.S_IFREG | 0o644, 2),
])
def test_protected_policy_custody_rejects_unsafe_file(uid, mode, links):
    with pytest.raises(q.PolicyError, match="QLI_POLICY_CUSTODY_INVALID"):
        q._root_owned(SimpleNamespace(st_uid=uid, st_mode=mode, st_nlink=links), regular=True)


def test_policy_missing_never_self_provisions(monkeypatch):
    def missing(path):
        raise FileNotFoundError
    monkeypatch.setattr(q, "_protected_bytes", missing)
    monkeypatch.setenv("POCKETLAB_QLI_POLICY", "/candidate-controlled/policy.json")
    with pytest.raises(q.PolicyError, match="QLI_ADMINISTRATOR_POLICY_REQUIRED"):
        q.load()


def test_runtime_policy_requires_independent_baseline_and_separate_keys():
    doc = document()
    doc["operations"].append("runtime-release-preparation")
    doc["runtime"] = {"root_parent": "/home/fixture/runtime", "baseline_sha": "9" * 40,
                      "policy_revision": "reviewed-r1",
                      "metadata_sha256": "1" * 64, "source_sha256": "2" * 64,
                      "frontend_sha256": "3" * 64, "root_sha256": "4" * 64,
                      "attestation_root_sha256": "5" * 64,
                      "promotion_key_sha256": "6" * 64, "recovery_key_sha256": "7" * 64}
    assert parse(doc)["runtime"]["baseline_sha"] == "9" * 40
    same_baseline = copy.deepcopy(doc)
    same_baseline["runtime"]["baseline_sha"] = doc["source_head"]
    with pytest.raises(q.PolicyError):
        parse(same_baseline)
    doc["runtime"]["recovery_key_sha256"] = doc["runtime"]["promotion_key_sha256"]
    with pytest.raises(q.PolicyError):
        parse(doc)
