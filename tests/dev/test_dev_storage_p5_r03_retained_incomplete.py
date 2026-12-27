"""Focused retained-incomplete accounting fixtures; no live reservation mutation."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_admission as admission
import dev_storage_child_session as children
import dev_storage_package_producer as package
import dev_storage_p5_retained_incomplete as retained
import dev_storage_policy as p
import dev_storage_r04_coordination as r04
import dev_storage_reservation as reservation
import release_source_sbom as sbom


@pytest.fixture
def protected_incomplete_repo(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir(mode=0o700)
    manifest = {"name": "retained-fixture", "version": "1.0.0",
                "dependencies": {"lodash": "4.17.21"}}
    lockfile = {"name": "retained-fixture", "version": "1.0.0", "lockfileVersion": 3,
                "requires": True, "packages": {"": manifest}}
    for name, body in {
        ".gitignore": ".pocketlab-dev/\n",
        "package.json": json.dumps(manifest),
        "package-lock.json": json.dumps(lockfile),
        "scripts/dev/release-dry-run.sh": "# fixture\n",
        "scripts/dev/lite/release_artifact_check.py": "# fixture\n",
    }.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run([
        "git", "-C", str(repo), "-c", "user.name=retained fixture",
        "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
        "commit", "-qm", "fixture source",
    ], check=True)
    monkeypatch.setattr(p, "ROOT", repo)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    monkeypatch.delenv("POCKETLAB_P4_STANDARD_RESERVATION", raising=False)
    monkeypatch.delenv("POCKETLAB_P4_REAL_CASE", raising=False)
    monkeypatch.setattr(reservation, "LocalObservation", lambda *_args: None)
    monkeypatch.setattr(reservation, "fence_p3", lambda *_args: None)
    monkeypatch.setattr(reservation, "observations", lambda *_args: ("linux", [{
        "filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
        "free_inodes": 2_000_000, "total_inodes": 3_000_000,
    }], []))
    monkeypatch.setattr(admission, "tool_paths",
                        lambda **_kwargs: [repo / ".pocketlab-dev" / "fixture-tmp"])
    temp = repo / ".pocketlab-dev" / "tmp"
    temp.mkdir(parents=True, mode=0o700)
    monkeypatch.setattr(admission, "source_package_prerequisites", lambda _root: {
        "syft_path": Path("/bin/true"), "syft_proof": {"status": "READY"},
        "temporary_root": temp, "execution_authorization": False,
    })

    def fake_sbom(archive, provenance, **_kwargs):
        source = sbom.bounded_json(provenance, sbom.MAX_METADATA)
        sbom.atomic_record(archive.parent / "sbom-association.json", {
            "schema_version": sbom.EVIDENCE_SCHEMA,
            "source_archive": archive.name,
            "source_sha256": sbom._sha256(archive),
            "source_commit": source["source_commit"],
            "source_tree": source["source_tree"],
            "worktree_state": source.get("worktree_state"),
            "source_profile": "source", "source_mode": "file",
            "production_coverage": "UNQUALIFIED_P7", "signed_attestation": False,
            "status": "skipped", "reason": "SYFT_UNAVAILABLE",
        })
        return "skipped"

    monkeypatch.setattr(package.sbom, "generate", fake_sbom)
    r04.enroll(repo)
    return repo


def test_protected_incomplete_assessment_preserves_historical_terminal(protected_incomplete_repo, monkeypatch):
    result = package.create(protected_incomplete_repo, intent=package.INTENT)
    assert result["outcome"] == "protected_incomplete"
    value = p.decode((protected_incomplete_repo / reservation.DOMAIN / reservation.SLOT).read_bytes())
    monkeypatch.setattr(children, "process", lambda _pid: None)
    assessed = retained.assess(protected_incomplete_repo, value["reservation_id"])
    assert assessed["status"] == "retained_incomplete_eligible"
    assert assessed["successful_completion_established"] is False
    assert assessed["proposal"]["execution_authorization"] is False
    assert assessed["evidence"]["retained_allocation"]["inode_count"] >= 1


def test_invalid_owner_approval_does_not_publish_retained_state(protected_incomplete_repo, monkeypatch, tmp_path):
    package.create(protected_incomplete_repo, intent=package.INTENT)
    value = p.decode((protected_incomplete_repo / reservation.DOMAIN / reservation.SLOT).read_bytes())
    monkeypatch.setattr(children, "process", lambda _pid: None)
    proposal = retained.assess(protected_incomplete_repo, value["reservation_id"])["proposal"]
    approval = tmp_path / "not-an-approval.json"
    approval.write_text("{}")
    approval.chmod(0o600)
    with pytest.raises(p.PolicyError, match="P5_R03_RETAINED_APPROVAL_INVALID"):
        retained.execute(protected_incomplete_repo, proposal, approval)
    after = p.decode((protected_incomplete_repo / reservation.DOMAIN / reservation.SLOT).read_bytes())
    assert after["state"] == "active"
    assert not (protected_incomplete_repo / reservation.DOMAIN / reservation.RETAINED_PENDING).exists()
