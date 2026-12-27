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
import dev_storage_fs as fs
import dev_storage_package_producer as package
import dev_storage_p5_retained_incomplete as retained
import dev_storage_policy as p
import dev_storage_r02_measurement as r02
import dev_storage_r04_coordination as r04
import dev_storage_reservation as reservation
import dev_storage_receipts as receipts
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


def _sealed_retained_approval(repo, value, proposal, tmp_path):
    state = repo / ".pocketlab-dev"
    state.mkdir(mode=0o700, exist_ok=True)
    state.chmod(0o700)
    with fs.absolute_dir(repo) as root_fd:
        with fs.relative_dir(root_fd, receipts.DOMAIN, create=True, private=True) as domain:
            receipts.initialize_domain(domain)
    body = {
        "schema_version": "pocketlab-lite.p5-r03-retained-incomplete-approval/v1",
        "purpose": "p5-r03-retain-incomplete-reservation-allowance",
        "proposal_id": proposal["proposal_id"],
        "reservation_id": value["reservation_id"],
        "reservation_digest": p.digest(value),
        "nonce": "1" * 64,
        "approved_at": proposal["issued_at"],
        "expires_at": proposal["expires_at"],
        "negative_authorization": proposal["negative_authorization"],
        "execution_authorization": False,
    }
    body["approval_id"] = p.digest(body)
    p.validate_schema("p5-r03-retained-incomplete-approval", body)
    path = tmp_path / "retained-incomplete-approval.json"
    with receipts.open_store(repo) as store:
        path.write_bytes(p.canonical(store.seal(body)) + b"\n")
    path.chmod(0o600)
    return path


def test_owner_approved_retained_incomplete_settles_without_changing_terminal(
        protected_incomplete_repo, monkeypatch, tmp_path):
    produced = package.create(protected_incomplete_repo, intent=package.INTENT)
    slot = protected_incomplete_repo / reservation.DOMAIN / reservation.SLOT
    value = p.decode(slot.read_bytes())
    run_root = protected_incomplete_repo / package.NAMESPACE / produced["run_id"]
    terminal = (run_root / "terminal.json").read_bytes()
    monkeypatch.setattr(children, "process", lambda _pid: None)
    proposal = retained.assess(protected_incomplete_repo, value["reservation_id"])["proposal"]
    approval = _sealed_retained_approval(protected_incomplete_repo, value, proposal, tmp_path)

    result = retained.execute(protected_incomplete_repo, proposal, approval)

    assert result["status"] == "retained_incomplete"
    after = p.decode(slot.read_bytes())
    assert after["state"] == "retained_incomplete"
    assert terminal == (run_root / "terminal.json").read_bytes()
    receipt = result["receipt"]
    assert receipt["disposition"] == "retained_incomplete"
    assert receipt["released_bytes"] > 0
    assert receipt["released_inodes"] > 0
    retained_path = run_root / "p5-retained-incomplete.json"
    retained_record = p.load_json(retained_path)
    p.validate_schema("p5-r03-retained-incomplete", retained_record)
    assert r04.status(protected_incomplete_repo)["state"] == "retained_incomplete"
    measurement = p.load_json(protected_incomplete_repo / r02.DOMAIN / r02.SLOT)
    assert measurement["event"] == "retained_incomplete"
    assert measurement["state"] == "retained_incomplete"
    assert measurement["execution_authorization"] is False


def _next_source_package_binding(value, scope):
    return {
        "reservation_id": "9" * 32,
        "workspace": value["workspace"],
        "producer": "source-package",
        "producer_id": "source-packaging",
        "scope": p.digest(scope),
        "source_head": value["source_head"],
        "source_tree": value["source_tree"],
        "policy_digest": value["policy_digest"],
        "r03_binding_digest": None,
    }


def test_r02_rollover_preserves_historical_bytes_and_publishes_next_binding(
        protected_incomplete_repo, monkeypatch, tmp_path):
    produced = package.create(protected_incomplete_repo, intent=package.INTENT)
    slot = protected_incomplete_repo / r02.DOMAIN / r02.SLOT
    value = p.decode(slot.read_bytes())
    old = r02.observe(protected_incomplete_repo, "source-package", value,
                      scope=produced["run_id"], event="stage_recheck")
    old_raw = slot.read_bytes()
    monkeypatch.setattr(admission, "_observe_r02", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(children, "process", lambda _pid: None)
    proposal = retained.assess(protected_incomplete_repo, value["reservation_id"])["proposal"]
    value = p.decode((protected_incomplete_repo / reservation.DOMAIN / reservation.SLOT).read_bytes())
    approval = _sealed_retained_approval(protected_incomplete_repo, value, proposal, tmp_path)
    retained.execute(protected_incomplete_repo, proposal, approval)
    assert slot.read_bytes() == old_raw

    next_value = _next_source_package_binding(value, "next-source-package")
    current = r02.observe(protected_incomplete_repo, "source-package", next_value,
                          scope="next-source-package", event="admission")

    history = protected_incomplete_repo / r02.DOMAIN / r02.HISTORY
    historical_path = history / (old["reservation_id"] + ".json")
    disposition_path = history / (old["reservation_id"] + r02.ROLLOVER_SUFFIX)
    assert historical_path.read_bytes() == old_raw
    disposition = p.load_json(disposition_path)
    p.validate_schema("p5-r02-measurement-rollover", disposition)
    assert disposition["historical_measurement_digest"] == p.digest(old)
    assert disposition["historical_sequence"] == old["sequence"]
    assert disposition["r03_disposition"] == "retained_incomplete"
    assert disposition["r04_state"] == "retained_incomplete"
    assert disposition["execution_authorization"] is False
    assert current["reservation_id"] == next_value["reservation_id"]
    assert current["sequence"] == 1
    assert current["event"] == "admission"
    assert current["execution_authorization"] is False
    assert not (protected_incomplete_repo / r02.DOMAIN / r02.PENDING).exists()


def test_r02_rollover_blocks_active_historical_claim(
        protected_incomplete_repo, monkeypatch):
    package.create(protected_incomplete_repo, intent=package.INTENT)
    slot = protected_incomplete_repo / r02.DOMAIN / r02.SLOT
    value = p.decode(slot.read_bytes())
    old_raw = slot.read_bytes()
    next_value = _next_source_package_binding(value, "blocked-next")
    with pytest.raises(p.PolicyError, match="P5_R02_HISTORICAL_SETTLEMENT_UNPROVEN"):
        r02.observe(protected_incomplete_repo, "source-package", next_value,
                    scope="blocked-next", event="admission")
    assert slot.read_bytes() == old_raw
    assert not (protected_incomplete_repo / r02.DOMAIN / r02.HISTORY).exists()


def test_r02_rollover_replays_after_interrupted_final_publication(
        protected_incomplete_repo, monkeypatch, tmp_path):
    produced = package.create(protected_incomplete_repo, intent=package.INTENT)
    slot = protected_incomplete_repo / r02.DOMAIN / r02.SLOT
    value = p.decode(slot.read_bytes())
    old = r02.observe(protected_incomplete_repo, "source-package", value,
                      scope=produced["run_id"], event="stage_recheck")
    old_raw = slot.read_bytes()
    monkeypatch.setattr(admission, "_observe_r02", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(children, "process", lambda _pid: None)
    proposal = retained.assess(protected_incomplete_repo, value["reservation_id"])["proposal"]
    value = p.decode((protected_incomplete_repo / reservation.DOMAIN / reservation.SLOT).read_bytes())
    approval = _sealed_retained_approval(protected_incomplete_repo, value, proposal, tmp_path)
    retained.execute(protected_incomplete_repo, proposal, approval)

    next_value = _next_source_package_binding(value, "replay-next")
    original_writer = r02._write_latest_locked

    def interrupt(_domain, _value):
        raise OSError("fixture interruption after durable rollover evidence")

    monkeypatch.setattr(r02, "_write_latest_locked", interrupt)
    with pytest.raises(OSError, match="fixture interruption"):
        r02.observe(protected_incomplete_repo, "source-package", next_value,
                    scope="replay-next", event="admission")
    assert slot.read_bytes() == old_raw
    assert (protected_incomplete_repo / r02.DOMAIN / r02.PENDING).is_file()
    assert (protected_incomplete_repo / r02.DOMAIN / r02.HISTORY /
            (old["reservation_id"] + ".json")).read_bytes() == old_raw

    monkeypatch.setattr(r02, "_write_latest_locked", original_writer)
    current = r02.observe(protected_incomplete_repo, "source-package", next_value,
                          scope="replay-next", event="admission")
    assert current["reservation_id"] == next_value["reservation_id"]
    assert current["sequence"] == 1
    assert not (protected_incomplete_repo / r02.DOMAIN / r02.PENDING).exists()


def test_r02_rollover_replays_after_interrupted_history_copy(
        protected_incomplete_repo, monkeypatch, tmp_path):
    produced = package.create(protected_incomplete_repo, intent=package.INTENT)
    slot = protected_incomplete_repo / r02.DOMAIN / r02.SLOT
    value = p.decode(slot.read_bytes())
    old = r02.observe(protected_incomplete_repo, "source-package", value,
                      scope=produced["run_id"], event="stage_recheck")
    old_raw = slot.read_bytes()
    monkeypatch.setattr(admission, "_observe_r02", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(children, "process", lambda _pid: None)
    proposal = retained.assess(protected_incomplete_repo, value["reservation_id"])["proposal"]
    value = p.decode((protected_incomplete_repo / reservation.DOMAIN / reservation.SLOT).read_bytes())
    approval = _sealed_retained_approval(protected_incomplete_repo, value, proposal, tmp_path)
    retained.execute(protected_incomplete_repo, proposal, approval)

    next_value = _next_source_package_binding(value, "history-replay-next")
    original_copy = r02.atomic_bytes

    def interrupt(_directory, _name, _raw, **_kwargs):
        raise OSError("fixture interruption during historical copy")

    monkeypatch.setattr(r02, "atomic_bytes", interrupt)
    with pytest.raises(OSError, match="historical copy"):
        r02.observe(protected_incomplete_repo, "source-package", next_value,
                    scope="history-replay-next", event="admission")
    history = protected_incomplete_repo / r02.DOMAIN / r02.HISTORY
    assert slot.read_bytes() == old_raw
    assert history.is_dir()
    assert not (history / (old["reservation_id"] + ".json")).exists()
    assert (protected_incomplete_repo / r02.DOMAIN / r02.PENDING).is_file()

    monkeypatch.setattr(r02, "atomic_bytes", original_copy)
    current = r02.observe(protected_incomplete_repo, "source-package", next_value,
                          scope="history-replay-next", event="admission")
    assert current["reservation_id"] == next_value["reservation_id"]
    assert current["sequence"] == 1
    assert (history / (old["reservation_id"] + ".json")).read_bytes() == old_raw
    assert not (protected_incomplete_repo / r02.DOMAIN / r02.PENDING).exists()
