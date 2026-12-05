"""Read-only observations from small, explicitly owned synthetic metadata."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_adapters as a
import dev_storage_policy as p

AT = "2026-12-05T10:00:00Z"
RUN = "a" * 32
MANIFEST = f"{a.DOCS}/manifests/{RUN}.json"
RECEIPT = f"{a.DOCS}/receipts/{RUN}.json"
SCRATCH = f"{a.SCRATCH}/docs-{RUN[:6]}"


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "mounts", lambda: [(Path("/"), "ext4")])
    return tmp_path


def write(root, relative, value):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return path


def docs_fixture(root, *, removed=True):
    outcome = {"status":"success","exit_code":0}
    cleanup = {"status":"removed-owned-disposable-scratch" if removed else "blocked",
               "removed_owned_scratch":removed,"receipt_path":f"receipts/{RUN}.json"}
    shared = {"schema_version":2,"producer":"pocketlab-lite.docs-playwright","run_id":RUN,
              "lifecycle_state":"completed" if removed else "protected",
              "test_outcome":outcome,"completed_at":AT,"cleanup":cleanup}
    manifest = {**shared,"repository":{"repository":"dexter-lab-ctrl/pocket-lab-lite",
                "repository_root":str(root),"head_sha":"b"*40},
                "owned_scratch_name":f"docs-{RUN[:6]}",
                "scratch_root":str(root/".pocketlab-dev/tmp"),
                "owned_scratch_path":str(root/SCRATCH),"active_leases":[],"owned_subprocesses":[]}
    write(root, MANIFEST, manifest)
    write(root, RECEIPT, shared)
    (root / f"{a.DOCS}/runs/{RUN}").mkdir(parents=True)
    if not removed:
        (root / SCRATCH).mkdir(parents=True)
    return manifest


def evaluate(root, paths):
    facts = a.observe_selected(root, paths, AT)
    return p.evaluate(p.load_json(p.CONTRACT/"policy.json"),
                      p.load_json(p.CONTRACT/"producer-registry.json"), facts, AT)


def test_removed_scratch_not_reclaimable_but_evidence_remains(local):
    docs_fixture(local)
    rows = evaluate(local,[MANIFEST])["decisions"]
    assert len(rows) == 4
    scratch = next(d for d in rows if d["logical_path"] == SCRATCH)
    assert scratch["existence"] == "absent"
    assert scratch["advisory_action"] == "no_action"
    assert scratch["additional_reclaimable_bytes"] == 0
    for d in rows:
        if d is not scratch:
            assert d["existence"] == "present"
            assert d["protection"] in {"protected","unknown"}
            assert d["additional_reclaimable_bytes"] is None
    assert (local / MANIFEST).is_file() and (local / RECEIPT).is_file()


@pytest.mark.parametrize("problem", ["missing","mismatch","unsupported","malformed","oversized","symlink","fifo"])
def test_manifest_and_receipt_uncertainty_fail_closed(local, problem):
    docs_fixture(local, removed=False)
    if problem == "missing":
        (local/RECEIPT).unlink()
    elif problem == "mismatch":
        write(local, RECEIPT, {"run_id":"wrong"})
    elif problem == "unsupported":
        write(local, MANIFEST, {"schema_version":999})
    elif problem == "malformed":
        (local/MANIFEST).write_text("{")
    elif problem == "oversized":
        (local/MANIFEST).write_text("x" * (64*1024+1))
    elif problem == "symlink":
        (local/MANIFEST).unlink()
        (local/MANIFEST).symlink_to(local/RECEIPT)
    elif problem == "fifo":
        import os
        (local/MANIFEST).unlink()
        os.mkfifo(local/MANIFEST)
    rows = evaluate(local,[MANIFEST])["decisions"]
    assert rows
    assert all(d["protection"] in {"protected","unknown"} for d in rows)
    assert all(d["execution_authorization"] is False for d in rows)
    assert (local/SCRATCH).is_dir()


def test_mount_boundary_and_symlink_root(local, monkeypatch):
    docs_fixture(local)
    monkeypatch.setattr(a,"mounts",lambda:[(Path("/"),"ext4"),(local/a.DOCS,"cifs")])
    assert evaluate(local,[MANIFEST])["decisions"][0]["producer_id"] == "unknown"
    alias = local/"alias"
    alias.symlink_to(local, target_is_directory=True)
    monkeypatch.setattr(a,"mounts",lambda:[(Path("/"),"ext4")])
    assert evaluate(alias,[MANIFEST])["decisions"][0]["producer_id"] == "unknown"


def test_qualification_cleanup_success_not_equivalent_to_absence(local):
    rel = f"{a.QUAL}/fixture-run/qualification-run.json"
    write(local,rel,{"schema":"pocketlab.coordinated-runtime-qualification/v2",
                    "run_id":"fixture-run","run_root":str((local/rel).parent),
                    "candidate_sha":"c"*40,"phase":"cleaned","status":"PASS",
                    "cleanup":{"status":"PASS","root_removed":False,"run_owned_services_stopped":True},
                    "updated_at":AT})
    d = evaluate(local,[rel])["decisions"][0]
    assert d["existence"] == "present"
    assert d["lifecycle_state"] == "owner_review_required"
    assert d["protection"] in {"protected","unknown"}


def test_untrusted_manifest_cannot_select_external_or_execute(local):
    data = docs_fixture(local, removed=False)
    data["owned_scratch_path"] = "/external/secret"
    data["command"] = "never executed"
    write(local,MANIFEST,data)
    rows = evaluate(local,[MANIFEST])["decisions"]
    scratch = next(d for d in rows if d["logical_path"] == SCRATCH)
    assert scratch["existence"] == "unknown"
    assert "/external/secret" not in json.dumps(rows)
    assert "never executed" not in json.dumps(rows)


def test_existence_closes_regular_file_descriptor(local):
    docs_fixture(local)
    obs = a.LocalObservation(local)
    before = len(list(Path("/proc/self/fd").iterdir()))
    for _ in range(32):
        assert obs.existence(MANIFEST)[0] == "present"
    after = len(list(Path("/proc/self/fd").iterdir()))
    assert after <= before + 1


@pytest.mark.parametrize("relative", ["../escape","/external","a/../b"])
def test_explicit_selection_rejects_unsafe_path(local,relative):
    with pytest.raises(p.PolicyError):
        a.observe_selected(local,[relative],AT)
