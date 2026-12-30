from __future__ import annotations

import json
from pathlib import Path
import shutil
import zipfile

import pytest

from scripts.dev.lite import backend_runtime_promotion as promotion


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "pocket-lab-final-structure/runtime/api_fastapi/db/schema"


def _artifact(tmp_path: Path, source_sha: str = "a" * 40):
    contract = promotion.migration_contract(SCHEMA)
    records = [
        (
            f"runtime/api_fastapi/db/schema/{path.name}",
            path.read_bytes(),
            0o644,
        )
        for version in range(1, promotion.REQUIRED_SCHEMA + 1)
        for path in SCHEMA.glob(f"{version:04d}_*.sql")
    ]
    assert len(records) == promotion.REQUIRED_SCHEMA
    records.extend([
        ("bootstrap/scripts/start-dashboard.sh", b"#!/usr/bin/env bash\nexit 0\n", 0o755),
        ("controller/backend_runtime_promotion.py", promotion.CONTROLLER_SOURCE.read_bytes(), 0o755),
    ])
    inner = promotion._artifact_inner_manifest(records, source_sha, contract)
    artifact = tmp_path / "backend.zip"
    manifest = tmp_path / "backend.manifest.json"
    checksums = tmp_path / "backend.checksums.txt"
    promotion._zip_bytes(artifact, records, inner)
    external = {
        **inner,
        "artifact_name": artifact.name,
        "artifact_sha256": promotion._sha256(artifact),
        "artifact_size_bytes": artifact.stat().st_size,
        "manifest_name": manifest.name,
        "checksums_name": checksums.name,
    }
    promotion._atomic_json(manifest, external, mode=0o644)
    checksums.write_text(
        f"{external['artifact_sha256']}  {artifact.name}\n"
        f"{promotion._sha256(manifest)}  {manifest.name}\n",
        encoding="utf-8",
    )
    return artifact, manifest, checksums, external, contract


def _database(tmp_path: Path, contract):
    database = tmp_path / "state" / promotion.DATABASE_NAME
    promotion._make_test_database(database, contract, 42)
    return database


def test_backend_artifact_is_exact_sha_bound_and_rejects_path_traversal(tmp_path: Path):
    artifact, manifest, checksums, _external, _contract = _artifact(tmp_path)

    verified = promotion.verify_artifact(artifact, manifest, checksums)

    assert verified["status"] == "verified"
    assert verified["source_commit"] == "a" * 40
    assert verified["required_schema"] == promotion.REQUIRED_SCHEMA
    assert verified["feature_migrations"] == list(promotion.FEATURE_MIGRATIONS)
    assert promotion._safe_relative("runtime/api_fastapi/pocket.py").as_posix() == "runtime/api_fastapi/pocket.py"
    with pytest.raises(promotion.PromotionError, match="unsafe"):
        promotion._safe_relative("../escape.txt")
    assert not promotion._contains_embedded_secret_marker("runtime/fixture.py", b"private_key = f'-----BEGIN PRIVATE KEY-----\\n{marker}\\n-----END PRIVATE KEY-----'")
    assert promotion._contains_embedded_secret_marker("runtime/key.txt", b"-----BEGIN PRIVATE KEY-----\n" + b"A" * 48 + b"\n-----END PRIVATE KEY-----")


def test_backup_restore_and_schema_42_to_latest_rehearsal_are_independent(tmp_path: Path):
    artifact, manifest, checksums, external, contract = _artifact(tmp_path)
    database = _database(tmp_path, contract)

    before = promotion.validate_database(database, contract, expected_schema=42)
    backup = promotion.create_backup(
        database=database,
        backup_root=tmp_path / "backup",
        source_sha="c" * 40,
        device_id="pocket-lab-lite-server",
        contract=contract,
    )
    restore = promotion.restore_rehearsal(
        backup_manifest=Path(backup["backup_manifest"]),
        restore_root=tmp_path / "restore",
        contract=contract,
    )
    migration = promotion.migration_rehearsal(
        backup_manifest=Path(backup["backup_manifest"]),
        artifact=artifact,
        artifact_manifest=manifest,
        rehearsal_root=tmp_path / "migration",
        old_schema=42,
    )

    assert before["schema_version"] == 42
    assert restore["status"] == "verified"
    assert migration["status"] == "verified"
    assert migration["source_schema"] == 42
    assert migration["target_schema"] == promotion.REQUIRED_SCHEMA
    assert migration["applied_migrations"] == list(promotion.FEATURE_MIGRATIONS)
    assert migration["old_runtime_code_rollback_compatible"] is False
    assert promotion.validate_database(database, contract, expected_schema=42)["sha256"] == before["sha256"]
    assert external["artifact_sha256"] == promotion.verify_artifact(artifact, manifest, checksums)["artifact_sha256"]


def _authorization_files(tmp_path: Path, *, candidate: str, current: str, device: str, artifact_sha: str, backup: dict, restore: dict, preflight: Path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    recovery_key = Ed25519PrivateKey.generate()
    private = tmp_path / "promotion.key"
    public = tmp_path / "promotion.pub"
    recovery_private = tmp_path / "recovery.key"
    recovery_public = tmp_path / "recovery.pub"
    private.write_bytes(key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()))
    recovery_private.write_bytes(recovery_key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()))
    private.chmod(0o600)
    recovery_private.chmod(0o600)
    public.write_text(promotion._b64u(key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)) + "\n", encoding="ascii")
    recovery_public.write_text(promotion._b64u(recovery_key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)) + "\n", encoding="ascii")
    auth = tmp_path / "authorization.json"
    payload = promotion.authorization_payload(
        candidate_sha=candidate,
        current_sha=current,
        device_id=device,
        target_schema=promotion.REQUIRED_SCHEMA,
        artifact_sha256=artifact_sha,
        backup_receipt_sha256=promotion._sha256_bytes(promotion._canonical(backup)),
        restore_receipt_sha256=promotion._sha256_bytes(promotion._canonical(restore)),
        preflight_sha256=promotion._sha256(preflight),
        audit_identity="test-owner",
    )
    promotion.issue_authorization(private_key=private, output=auth, payload=payload)
    return private, public, recovery_private, recovery_public, auth


def test_atomic_lifecycle_commits_and_health_failure_rolls_back(tmp_path: Path):
    artifact, manifest, checksums, external, contract = _artifact(tmp_path, source_sha="b" * 40)
    database = _database(tmp_path, contract)
    backup = promotion.create_backup(database=database, backup_root=tmp_path / "backup", source_sha="c" * 40, device_id="server", contract=contract)
    restore = promotion.restore_rehearsal(backup_manifest=Path(backup["backup_manifest"]), restore_root=tmp_path / "restore", contract=contract)
    migration = promotion.migration_rehearsal(backup_manifest=Path(backup["backup_manifest"]), artifact=artifact, artifact_manifest=manifest, rehearsal_root=tmp_path / "migration", old_schema=42)
    migration_receipt = json.loads(Path(migration["migration_receipt"]).read_text(encoding="utf-8"))
    migration_receipt["migration_contract"] = contract
    preflight = tmp_path / "preflight.json"
    promotion._atomic_json(preflight, {"status": "admissible", "admitted": True})
    _private, public, recovery_private, recovery_public, auth = _authorization_files(
        tmp_path,
        candidate="b" * 40,
        current="c" * 40,
        device="server",
        artifact_sha=external["artifact_sha256"],
        backup=json.loads(Path(backup["backup_receipt"]).read_text(encoding="utf-8")),
        restore=json.loads(Path(restore["restore_receipt"]).read_text(encoding="utf-8")),
        preflight=preflight,
    )
    checkpoint = tmp_path / "checkpoint.sqlite3"
    promotion._copy_sqlite_backup(database, checkpoint)
    recovery = tmp_path / "recovery.json"
    promotion.issue_recovery_authorization(private_key=recovery_private, output=recovery, candidate_sha="b" * 40, current_sha="c" * 40, device_id="server", checkpoint_sha256=promotion._sha256(checkpoint), audit_identity="test-recovery")
    staged = promotion.stage_artifact(artifact=artifact, manifest_path=manifest, checksums_path=checksums, staging_root=tmp_path / "staging", expected_device_id="server", target_device_id="server")
    state = tmp_path / "state"
    (state / "backend-runtime").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(artifact, state / "backend-runtime" / "artifact.zip")
    inputs = promotion.PromotionInputs(
        state_root=state,
        database=database,
        release_root=Path(staged["release_root"]),
        candidate_sha="b" * 40,
        current_sha="c" * 40,
        device_id="server",
        artifact_sha256=external["artifact_sha256"],
        backup_receipt=json.loads(Path(backup["backup_receipt"]).read_text(encoding="utf-8")),
        restore_receipt=json.loads(Path(restore["restore_receipt"]).read_text(encoding="utf-8")),
        migration_receipt=migration_receipt,
        preflight_sha256=promotion._sha256(preflight),
        artifact=artifact,
    )
    committed = promotion.PromotionController(inputs, promotion.SimulationAdapter()).activate(authorization=auth, promotion_public_key=public, recovery_authorization=recovery, recovery_public_key=recovery_public, confirm_cutover=True, isolated=True)
    assert committed["status"] == "committed"
    assert promotion.validate_database(database, contract, expected_schema=promotion.REQUIRED_SCHEMA)["schema_version"] == promotion.REQUIRED_SCHEMA
    assert json.loads((state / "backend-runtime/active.json").read_text(encoding="utf-8"))["source_commit"] == "b" * 40
    with pytest.raises(promotion.PromotionError, match="already been consumed"):
        promotion.PromotionController(inputs, promotion.SimulationAdapter()).activate(authorization=auth, promotion_public_key=public, recovery_authorization=recovery, recovery_public_key=recovery_public, confirm_cutover=True, isolated=True)


def test_isolated_failure_modes_and_restart_reconciliation_fail_closed(tmp_path: Path):
    artifact, manifest, checksums, _external, _contract = _artifact(tmp_path, source_sha="d" * 40)
    health_workspace = tmp_path / "health-failure"
    health = promotion.qualify_isolated(artifact=artifact, manifest_path=manifest, checksums_path=checksums, workspace=health_workspace, device_id="server", failure_mode="health-failure")
    assert health["status"] == "PASS"
    assert health["lifecycle"]["reason_code"] == "promotion_rolled_back"
    assert not any((health_workspace / name).exists() for name in ("promotion-key", "recovery-key", "authorization.json", "recovery.json"))

    writes_workspace = tmp_path / "writes-observed"
    writes = promotion.qualify_isolated(artifact=artifact, manifest_path=manifest, checksums_path=checksums, workspace=writes_workspace, device_id="server", failure_mode="writes-observed")
    assert writes["status"] == "PASS"
    assert writes["lifecycle"]["reason_code"] == "post_promotion_writes_observed"
    state_root = writes_workspace / "state"
    reconciled = promotion.reconcile_promotions(state_root)
    assert reconciled["status"] == "recovery_required"
    assert reconciled["destructive_action"] == "none"
    assert all(item["destructive_action"] == "none" for item in reconciled["journals"])


def test_isolated_baseline_can_be_built_from_verified_artifact_without_checkout_schema(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    artifact, manifest, checksums, _external, contract = _artifact(tmp_path, source_sha="e" * 40)
    monkeypatch.setattr(promotion, "RUNTIME_SOURCE", tmp_path / "absent-runtime-source")

    result = promotion.qualify_isolated(
        artifact=artifact,
        manifest_path=manifest,
        checksums_path=checksums,
        workspace=tmp_path / "source-less-qualification",
        device_id="server",
    )

    assert result["status"] == "PASS"
    assert result["migration"]["source_schema"] == 42
    assert result["migration"]["target_schema"] == promotion.REQUIRED_SCHEMA
    assert result["phone_checkout_touched"] is False


@pytest.mark.parametrize("newer_write", [False, True], ids=["unchanged", "newer-write"])
def test_interrupted_cutover_requires_fresh_recovery_and_preserves_checkpoint(tmp_path: Path, newer_write):
    class InterruptingAdapter(promotion.SimulationAdapter):
        def activate(self, release_root: Path):
            raise KeyboardInterrupt

    artifact, manifest, checksums, external, contract = _artifact(tmp_path, source_sha="b" * 40)
    database = _database(tmp_path, contract)
    backup = promotion.create_backup(database=database, backup_root=tmp_path / "backup", source_sha="c" * 40, device_id="server", contract=contract)
    restore = promotion.restore_rehearsal(backup_manifest=Path(backup["backup_manifest"]), restore_root=tmp_path / "restore", contract=contract)
    migration = promotion.migration_rehearsal(backup_manifest=Path(backup["backup_manifest"]), artifact=artifact, artifact_manifest=manifest, rehearsal_root=tmp_path / "migration", old_schema=42)
    migration_receipt = json.loads(Path(migration["migration_receipt"]).read_text(encoding="utf-8"))
    migration_receipt["migration_contract"] = contract
    preflight = tmp_path / "preflight.json"
    promotion._atomic_json(preflight, {"status": "admissible", "admitted": True})
    _private, public, recovery_private, recovery_public, auth = _authorization_files(
        tmp_path, candidate="b" * 40, current="c" * 40, device="server",
        artifact_sha=external["artifact_sha256"],
        backup=json.loads(Path(backup["backup_receipt"]).read_text(encoding="utf-8")),
        restore=json.loads(Path(restore["restore_receipt"]).read_text(encoding="utf-8")),
        preflight=preflight,
    )
    checkpoint_preview = tmp_path / "checkpoint-preview.sqlite3"
    promotion._copy_sqlite_backup(database, checkpoint_preview)
    recovery_for_activation = tmp_path / "recovery-for-activation.json"
    promotion.issue_recovery_authorization(
        private_key=recovery_private, output=recovery_for_activation, candidate_sha="b" * 40,
        current_sha="c" * 40, device_id="server",
        checkpoint_sha256=promotion._sha256(checkpoint_preview), audit_identity="test-recovery",
    )
    staged = promotion.stage_artifact(artifact=artifact, manifest_path=manifest, checksums_path=checksums, staging_root=tmp_path / "staging", expected_device_id="server", target_device_id="server")
    state = tmp_path / "state"
    inputs = promotion.PromotionInputs(
        state_root=state, database=database, release_root=Path(staged["release_root"]),
        candidate_sha="b" * 40, current_sha="c" * 40, device_id="server",
        artifact_sha256=external["artifact_sha256"],
        backup_receipt=json.loads(Path(backup["backup_receipt"]).read_text(encoding="utf-8")),
        restore_receipt=json.loads(Path(restore["restore_receipt"]).read_text(encoding="utf-8")),
        migration_receipt=migration_receipt, preflight_sha256=promotion._sha256(preflight), artifact=artifact,
    )
    with pytest.raises(KeyboardInterrupt):
        promotion.PromotionController(inputs, InterruptingAdapter()).activate(
            authorization=auth, promotion_public_key=public,
            recovery_authorization=recovery_for_activation, recovery_public_key=recovery_public,
            confirm_cutover=True, isolated=True,
        )
    journal = next((state / "backend-runtime" / "promotions").glob("*/journal.json"))
    journal_payload = json.loads(journal.read_text(encoding="utf-8"))
    recovery = tmp_path / "recovery.json"
    promotion.issue_recovery_authorization(
        private_key=recovery_private, output=recovery, candidate_sha="b" * 40,
        current_sha="c" * 40, device_id="server",
        checkpoint_sha256=journal_payload["checkpoint_sha256"], audit_identity="test-recovery",
    )
    if newer_write:
        import sqlite3
        db = sqlite3.connect(database)
        try:
            db.execute("CREATE TABLE assurance_newer(value INTEGER)")
            db.execute("INSERT INTO assurance_newer VALUES(1)")
            db.commit()
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        finally:
            db.close()
        before = promotion._sha256(database)
        assert before != journal_payload["database_sha256"]
        owner = promotion.PromotionController.for_existing_journal(inputs, promotion.SimulationAdapter(), journal)
        with pytest.raises(promotion.PromotionError) as refusal:
            owner.recover(recovery_authorization=recovery, recovery_public_key=recovery_public, confirm_recovery=True)
        assert refusal.value.reason_code == "post_promotion_writes_observed"
        assert promotion._sha256(database) == before
        # Verify the application-visible generation through a fresh read-only handle.
        from contextlib import closing
        with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as current:
            assert current.execute("SELECT value FROM assurance_newer").fetchall() == [(1,)]
        assert json.loads(journal.read_text()) == journal_payload
        assert promotion._sha256(journal.parent / "checkpoint.sqlite3") == journal_payload["checkpoint_sha256"]
        return
    recovered = promotion.PromotionController.for_existing_journal(
        inputs, promotion.SimulationAdapter(), journal,
    ).recover(recovery_authorization=recovery, recovery_public_key=recovery_public, confirm_recovery=True)
    assert recovered["status"] == "rolled_back"
    assert recovered["disposition"] == "recovery_completed_and_verified"
    assert promotion.validate_database(database, contract, expected_schema=42)["schema_version"] == 42
    assert promotion.reconcile_promotions(state)["status"] == "stable"


@pytest.mark.parametrize(
    ("journal", "expected"),
    [
        ({"phase": "checkpointed", "status": "running"}, False),
        ({"phase": "manual_recovery_required", "status": "blocked",
          "interruption": {"after_phase": "checkpointed"}}, False),
        ({"phase": "manual_recovery_required", "status": "blocked",
          "interruption": {"after_phase": "database_staged"},
          "database_sha256": "a" * 64}, False),
        ({"phase": "manual_recovery_required", "status": "blocked",
          "interruption": {"after_phase": "pointer_and_database_promoted"},
          "database_sha256": "a" * 64}, True),
        ({"phase": "manual_recovery_required", "status": "blocked",
          "cutover_started": True, "database_sha256": "a" * 64}, True),
        ({"phase": "manual_recovery_required", "status": "blocked",
          "cutover_observed": False, "database_sha256": "a" * 64}, False),
    ],
)
def test_recovery_requires_observed_pointer_and_database_cutover(journal, expected):
    assert promotion._cutover_was_observed(journal) is expected


def test_authority_and_final_confirmation_are_separate_gates(tmp_path: Path):
    _artifact(tmp_path)
    with pytest.raises(promotion.PromotionError, match="production promotion authority"):
        promotion.authorization_payload(candidate_sha="a" * 40, current_sha="c" * 40, device_id="server", target_schema=promotion.REQUIRED_SCHEMA, artifact_sha256="d" * 64, backup_receipt_sha256="e" * 64, restore_receipt_sha256="f" * 64, preflight_sha256="1" * 64, audit_identity="qualification-owner", authority="qualification-owner")

    adapter = promotion.SimulationAdapter()
    assert adapter.snapshot()["services"]["pocket-worker"] == "online"
    assert promotion._worker_heartbeat({"reachable": True, "json": True, "state": "stable", "stable": True, "services": [{"process": "pocket-worker", "status": "Recovered recently", "stable": True}]})
    assert not promotion._worker_heartbeat({"reachable": True, "json": True, "state": "stable", "stable": True, "services": [{"process": "pocket-worker", "status": "Something changed", "stable": False}]})


def test_quiesced_database_drains_and_removes_sqlite_sidecars(tmp_path: Path):
    database = tmp_path / "state" / promotion.DATABASE_NAME
    database.parent.mkdir()
    with promotion.sqlite3.connect(database) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE sample(value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample VALUES ('committed')")

    inputs = promotion.PromotionInputs(
        state_root=tmp_path / "promotion-state",
        database=database,
        release_root=tmp_path / "release",
        candidate_sha="a" * 40,
        current_sha="b" * 40,
        device_id="qualification",
        artifact_sha256="c" * 64,
        backup_receipt={},
        restore_receipt={},
        migration_receipt={},
        preflight_sha256="d" * 64,
    )
    controller = promotion.PromotionController(inputs, promotion.ServiceAdapter())
    controller._quiesced_database()

    assert not database.with_name(database.name + "-wal").exists()
    assert not database.with_name(database.name + "-shm").exists()
    with promotion.sqlite3.connect(database) as connection:
        assert connection.execute("SELECT value FROM sample").fetchone() == ("committed",)


def test_migration_contract_rejects_gaps_and_noncanonical_versions():
    with pytest.raises(promotion.PromotionError):
        promotion._target_schema([{"version": True, "name":"a", "checksum":"a"*64}]*43)
    contract = promotion.migration_contract(SCHEMA)
    with pytest.raises(promotion.PromotionError):
        promotion._validate_migration_rows([contract[0], contract[2]], contract)


def test_promotion_journal_preserves_checkpoint_and_prior_identity(tmp_path):
    inputs = promotion.PromotionInputs(tmp_path / "state", tmp_path / "db",
        tmp_path / "candidate", "a"*40, "b"*40, "server", "c"*64, {}, {}, {}, "d"*64)
    controller = promotion.PromotionController(inputs, promotion.SimulationAdapter())
    controller._journal({"phase":"checkpointed", "checkpoint_sha256":"e"*64,
                         "previous_pointer":{"kind":"artifact","source_commit":"b"*40}})
    result = controller._journal({"phase":"cutover_started"})
    assert result["checkpoint_sha256"] == "e"*64
    assert result["previous_pointer"]["source_commit"] == "b"*40
    assert result["sequence"] == 2
    assert promotion.reconcile_promotions(inputs.state_root)["status"] == "recovery_required"



@pytest.mark.parametrize("mode,phase,status,convergence,expected", [
    ("offline_qualification", "committed", "rehearsed", "not_exercised", "stable"),
    ("offline_qualification", "committed", "rehearsed", "confirmed", "recovery_required"),
    ("offline_qualification", "committed", "failed", "not_exercised", "recovery_required"),
    (None, "committed", "running", None, "recovery_required"),
    (None, "rolled_back", "rolled_back", None, "stable"),
    (None, "cutover_started", "running", None, "recovery_required"),
])
def test_reconciliation_distinguishes_terminal_rehearsal_and_live_proof(
        tmp_path, mode, phase, status, convergence, expected):
    root = tmp_path / "backend-runtime" / "promotions" / "promotion-fixture"
    path = root / "journal.json"
    payload = {"schema": promotion.JOURNAL_SCHEMA, "sequence": 2, "sanitized": True,
               "phase": phase, "status": status}
    if mode is not None:
        payload.update(mode=mode, runtime_convergence=convergence)
    promotion._atomic_json(path, payload)
    original = path.read_bytes()
    result = promotion.reconcile_promotions(tmp_path)
    assert result["status"] == expected
    assert result["destructive_action"] == "none"
    assert path.read_bytes() == original
    if mode:
        assert result["journals"][0]["runtime_convergence"] == "not_exercised"


def test_reconciliation_blocks_missing_malformed_and_linked_journals(tmp_path):
    root = tmp_path / "backend-runtime" / "promotions"
    (root / "missing").mkdir(parents=True)
    (root / "malformed").mkdir()
    (root / "malformed" / "journal.json").write_text('{"phase":"committed"}')
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "linked").symlink_to(outside, target_is_directory=True)
    result = promotion.reconcile_promotions(tmp_path)
    assert result["status"] == "recovery_required"
    assert result["journal_count"] == 3
    assert all(item["status"] == "blocked" for item in result["journals"])
    assert not (outside / "journal.json").exists()
