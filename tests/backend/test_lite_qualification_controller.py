from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import stat
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from cryptography import x509

from scripts.dev.lite import qualification_controller as controller
from scripts.dev.lite import qualification_trust_bootstrap as trust_bootstrap


def _run(tmp_path: Path, *, phase: str = "awaiting_owner", expires_at: str | None = None) -> dict:
    root = tmp_path / "run"
    root.mkdir(mode=0o700)
    for relative in ("baseline", "candidate", "runtime", "state", "base", "evidence"):
        (root / relative).mkdir(mode=0o700)
    run = {
        "schema": controller.SCHEMA,
        "run_id": "a" * 24,
        "status": "AWAITING_OPERATOR",
        "phase": phase,
        "next_action": "verify_candidate_https_then_request_owner_authentication",
        "baseline_sha": "b" * 40,
        "candidate_sha": "c" * 40,
        "run_root": str(root),
        "created_at": "2026-11-28T10:00:00Z",
        "updated_at": "2026-11-28T10:00:00Z",
        "expires_at": expires_at or "2999-01-01T00:00:00Z",
        "ports": {"api": 31001, "caddy": 31002, "nats": 31003, "monitor": 31004, "opa": 31005},
        "binaries": {},
        "pm2": {"path": str(root / "pm2"), "mode": "qualification_pm2_shim", "native_pm2_qualification": "not_run"},
        "node": str(root / "node"),
        "paths": {
            "baseline": "baseline",
            "candidate": "candidate",
            "runtime": "runtime",
            "state": "state",
            "base_dir": "base",
            "evidence": "evidence",
            "manifest": controller.MANIFEST_NAME,
        },
        "services": {"started": False, "owned": []},
        "authority": {"owner": "not_authenticated", "promotion": "not_issued", "recovery": "not_issued"},
        "origin": {"status": "not_verified", "url": None},
        "evidence": [],
        "cleanup_obligations": ["stop_run_owned_services", "remove_run_root"],
        "production_execution": False,
        "sanitized": True,
    }
    controller._atomic_json(root / controller.MANIFEST_NAME, run)
    return run


def test_manifest_round_trip_is_durable_and_does_not_store_credentials(tmp_path: Path):
    run = _run(tmp_path)
    loaded = controller._read_manifest(tmp_path / "run" / controller.MANIFEST_NAME)
    assert loaded["run_id"] == run["run_id"]
    serialized = json.dumps(loaded)
    assert all(secret not in serialized for secret in ("session_token", "cookie", "private_key", "signature"))
    assert controller._validate_run(loaded)["candidate_sha"] == "c" * 40


def test_manifest_rejects_same_baseline_and_candidate(tmp_path: Path):
    run = _run(tmp_path)
    run["baseline_sha"] = run["candidate_sha"]
    with pytest.raises(controller.QualificationControllerError, match="different exact commits"):
        controller._validate_run(run)


def test_manifest_rejects_expired_checkpoint(tmp_path: Path):
    run = _run(tmp_path, expires_at="2020-01-01T00:00:00Z")
    with pytest.raises(controller.QualificationControllerError, match="expired"):
        controller._validate_run(run)


def test_qualification_owner_session_lifetime_is_long_lived_but_harness_only():
    qualification_env = {
        "POCKETLAB_ENVIRONMENT": "qualification",
        "POCKETLAB_HARNESS_ENABLED": "1",
        "POCKETLAB_TEST_AUTH_BYPASS": "0",
    }
    result = controller._apply_qualification_owner_lifetime(qualification_env)

    assert result["POCKETLAB_IDENTITY_SESSION_IDLE_SECONDS"] == str(7 * 24 * 60 * 60)
    assert result["POCKETLAB_IDENTITY_SESSION_ABSOLUTE_SECONDS"] == str(30 * 24 * 60 * 60)
    assert result["POCKETLAB_QUALIFICATION_OWNER_SESSION_POLICY"] == "bounded-long-lived"
    assert "POCKETLAB_IDENTITY_OWNER_CLAIM_TTL_SECONDS" not in result
    assert "POCKETLAB_IDENTITY_OWNER_AUTHORITY_TTL_SECONDS" not in result
    assert "POCKETLAB_IDENTITY_WEBAUTHN_CHALLENGE_TTL_SECONDS" not in result
    assert "POCKETLAB_IDENTITY_STEP_UP_TTL_SECONDS" not in result

    production_env = {
        "POCKETLAB_ENVIRONMENT": "production",
        "POCKETLAB_HARNESS_ENABLED": "0",
        "POCKETLAB_TEST_AUTH_BYPASS": "0",
    }
    assert controller._apply_qualification_owner_lifetime(production_env) == production_env
    assert "POCKETLAB_IDENTITY_SESSION_IDLE_SECONDS" not in production_env
    assert "POCKETLAB_IDENTITY_SESSION_ABSOLUTE_SECONDS" not in production_env


def test_candidate_review_binds_run_owned_assurance_metadata_without_persisting_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    material = controller._assurance_material(run, create=True)
    assert material is not None
    key_path = controller._qualification_assurance_key_path(run)
    assert key_path.is_file()
    assert stat.S_IMODE(key_path.stat().st_mode) == 0o600

    monkeypatch.setattr(controller, "_base_env", lambda _run: {})
    env = controller._candidate_review_env(
        run,
        database=tmp_path / "run" / "candidate.sqlite3",
        state=tmp_path / "run" / "candidate-state",
        base=tmp_path / "run" / "candidate-base",
        api_port=31011,
        caddy_port=31012,
    )
    assert env["POCKETLAB_HARNESS_BOOTSTRAP_APPROVED"] == "1"
    assert env["POCKETLAB_HARNESS_BOOTSTRAP_PROFILE"] == "security-assurance-runner"
    assert env["POCKETLAB_HARNESS_BOOTSTRAP_PRINCIPAL_ID"] == f"qualification-{run['run_id']}"
    assert env["POCKETLAB_HARNESS_BOOTSTRAP_PUBLIC_KEY_FINGERPRINT"] == material["public_key_fingerprint"]
    assert "PRIVATE" not in json.dumps(env)
    assert controller._remove_qualification_assurance_key(run) is True
    assert not key_path.exists()


def test_candidate_policy_source_sync_uses_ephemeral_session_and_revokes_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    controller._assurance_material(run, create=True)
    key_path = controller._qualification_assurance_key_path(run)
    from scripts.dev.lite import harness as harness_client
    from scripts.dev.lite import security_assurance

    observed: dict[str, object] = {}

    def fake_bootstrap_session(**kwargs):
        observed["bootstrap"] = dict(kwargs)
        observed["bootstrap_env"] = dict(__import__("os").environ)
        return {"session_token": "session-secret"}

    def fake_request(method, path, payload=None, *, authenticated=False, session_token=None, **kwargs):
        observed.setdefault("requests", []).append({"method": method, "path": path, "authenticated": authenticated})
        if method == "POST":
            return {"status": "queued", "operation_id": "operation"}
        return {
            "source": {
                "durable": True,
                "active_revision": "candidate-policy",
                "known_good_revision": "candidate-policy",
                "repository_revision": "candidate-policy",
                "source_update_required": False,
                "activation_in_progress": False,
            },
            "sanitized": True,
        }

    monkeypatch.setattr(controller, "_candidate_policy_supervisor", lambda *_args: {"returncode": 0, "acted": True, "event": "policy_activation_active", "revision": "candidate-policy", "sanitized": True})

    def fake_revoke(*, session_token):
        observed["revoked"] = session_token
        return {"status": "PASS", "sanitized": True}

    monkeypatch.setattr(harness_client, "bootstrap_session", fake_bootstrap_session)
    monkeypatch.setattr(harness_client, "revoke_authenticated_principal", fake_revoke)
    monkeypatch.setattr(security_assurance, "_request", fake_request)
    evidence = controller._candidate_policy_source_sync(
        run,
        {"api_url": "http://127.0.0.1:31234"},
        {"POCKETLAB_ENVIRONMENT": "qualification"},
    )

    assert evidence["status"] == "PASS"
    assert evidence["session_token_persisted"] is False
    assert observed["bootstrap"]["key_file"] == str(key_path)
    assert Path(observed["bootstrap"]["key_file"]).is_relative_to(key_path.parent)
    assert observed["bootstrap_env"]["POCKETLAB_HARNESS_API_URL"] == "http://127.0.0.1:31234"
    assert [item["path"] for item in observed["requests"]] == [
        "/api/lite/harness/security-assurance/policy-sync",
        "/api/lite/harness/security-assurance/policy-sync/status",
    ]
    assert observed["revoked"] == "session-secret"
    assert "session-secret" not in json.dumps(evidence)
    assert controller._remove_qualification_assurance_key(run) is True


def test_qualification_lease_renewal_is_bounded_and_does_not_resurrect_expired_run(tmp_path: Path):
    current_expiry = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
    run = _run(tmp_path, phase="awaiting_owner", expires_at=current_expiry)
    renewed = controller.renew(run, ttl_minutes=60)

    assert renewed["expires_at"] > run["expires_at"]
    assert renewed["qualification_owner_policy"]["run_lease_mode"] == "bounded-renewable"
    assert renewed["qualification_owner_policy"]["webauthn_challenge_policy"] == "short-lived-one-use-unchanged"
    lease = tmp_path / "run" / "evidence" / "qualification-lease.json"
    assert json.loads(lease.read_text(encoding="utf-8"))["production_activation"] is False

    expired_root = tmp_path / "expired"
    expired_root.mkdir()
    expired = _run(expired_root, phase="awaiting_owner", expires_at="2020-01-01T00:00:00Z")
    with pytest.raises(controller.QualificationControllerError, match="cannot be renewed"):
        controller.renew(expired, ttl_minutes=60)


def test_manifest_rejects_run_path_escape(tmp_path: Path):
    run = _run(tmp_path)
    run["paths"]["candidate"] = "../candidate"
    with pytest.raises(controller.QualificationControllerError, match="invalid"):
        controller._validate_run(run)


def test_copied_backend_runtime_pointer_is_rebound_to_review_state(tmp_path: Path):
    root = tmp_path / "run"
    source = root / "state" / "backend-runtime"
    release = source / "releases" / ("b" * 40)
    release.mkdir(mode=0o700, parents=True)
    (release / "artifact-manifest.json").write_text("{}\n", encoding="utf-8")
    source.mkdir(mode=0o700, exist_ok=True)
    controller._atomic_json(source / "active.json", {
        "kind": "artifact",
        "source_commit": "b" * 40,
        "release_root": str(release),
        "artifact_sha256": "a" * 64,
        "sanitized": True,
    })

    destination = root / "candidate-review" / "state" / "backend-runtime"
    controller._copy_backend_runtime_state(source, destination, root)

    pointer = json.loads((destination / "active.json").read_text(encoding="utf-8"))
    assert pointer["release_root"] == str(destination / "releases" / ("b" * 40))
    assert Path(pointer["release_root"]).is_dir()
    assert str(root / "state") not in json.dumps(pointer)


@pytest.mark.parametrize("run_ttl,expected_root,expected_metadata", [(1, 30, 20), (20, 30, 25), (120, 130, 125)])
def test_disposable_trust_outlives_resumable_run_checkpoint(run_ttl: int, expected_root: int, expected_metadata: int):
    root_ttl, metadata_ttl = trust_bootstrap._trust_lifetime_minutes(run_ttl)

    assert (root_ttl, metadata_ttl) == (expected_root, expected_metadata)
    assert metadata_ttl > run_ttl
    assert root_ttl > metadata_ttl


def test_disposable_trust_rejects_unbounded_checkpoint_lifetime():
    with pytest.raises(ValueError, match="qualification_ttl_invalid"):
        trust_bootstrap._trust_lifetime_minutes(24 * 60 + 1)


def test_disposable_trusted_time_tls_certificate_can_cover_run_checkpoint(tmp_path: Path):
    certificate, key = trust_bootstrap._certificate(tmp_path, validity_minutes=130)
    parsed = x509.load_pem_x509_certificate(certificate.read_bytes())
    assert key.is_file()
    if hasattr(parsed, "not_valid_after_utc"):
        not_after = parsed.not_valid_after_utc
    else:
        not_after = parsed.not_valid_after.replace(tzinfo=timezone.utc)
    assert not_after > datetime.now(timezone.utc)


def test_disposable_trusted_time_tls_certificate_allows_maximum_bounded_renewal(tmp_path: Path):
    certificate, key = trust_bootstrap._certificate(tmp_path, validity_minutes=24 * 60 + 15)

    assert certificate.is_file()
    assert key.is_file()


def test_trust_renewal_preserves_the_accepted_root_and_persists_only_run_owned_seeds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    source_run = tmp_path / "source-run"
    source_trust = source_run / "state" / "release-trust"
    source_secrets = source_run / "secrets"
    source_trust.mkdir(mode=0o700, parents=True)
    source_secrets.mkdir(mode=0o700)
    assets = source_run / "candidate-assets" / "assets"
    assets.mkdir(mode=0o700, parents=True)
    for name in ("dist.zip", "pocketlab-lite-release.json", "checksums.txt"):
        (assets / name).write_bytes(name.encode("ascii"))

    release_signer = trust_bootstrap.Ed25519PrivateKey.generate()
    provenance_signer = trust_bootstrap.Ed25519PrivateKey.generate()
    time_signer = trust_bootstrap.Ed25519PrivateKey.generate()
    root = trust_bootstrap._root_record(
        release_signer,
        expires=(datetime.now(timezone.utc) + timedelta(hours=2)).isoformat().replace("+00:00", "Z"),
    )
    attestation = trust_bootstrap._provenance_root(provenance_signer, expires=root["expires"])
    trust_bootstrap._write(source_trust / "root.json", trust_bootstrap.canonical_bytes(root), mode=0o400)
    trust_bootstrap._write(source_trust / "qualification-provenance-root.json", trust_bootstrap.canonical_bytes(attestation), mode=0o400)
    trust_bootstrap._write(source_trust / "time-public-key.bin", trust_bootstrap._public(time_signer), mode=0o400)
    trust_bootstrap._write_signing_material(
        source_secrets,
        release=release_signer,
        provenance=provenance_signer,
        trusted_time=time_signer,
    )

    source_root = tmp_path / "candidate-source"
    (source_root / "scripts" / "dev" / "lite").mkdir(mode=0o700, parents=True)
    (source_root / "scripts" / "dev" / "lite" / "prepare_trusted_release_candidate.py").write_text("# test helper\n", encoding="utf-8")
    (source_root / "scripts" / "dev" / "lite" / "sign_trusted_release_candidate.py").write_text("# test helper\n", encoding="utf-8")
    monkeypatch.setattr(trust_bootstrap, "_qualification_git_environment", lambda *_args: {})
    monkeypatch.setattr(trust_bootstrap, "_schema_max", lambda *_args: 69)

    def fake_run(command, **_kwargs):
        if "--output" in command:
            output = Path(command[command.index("--output") + 1])
            output.mkdir(mode=0o700, parents=True, exist_ok=True)
            for name in (
                "pocketlab-lite-capabilities.json",
                "pocketlab-lite-policy-inventory.json",
                "pocketlab-lite-migration-inventory.json",
                "pocketlab-lite-trust.dsse.json",
            ):
                (output / name).write_bytes((name + "\n").encode("ascii"))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(trust_bootstrap.subprocess, "run", fake_run)
    renewed = trust_bootstrap.renew(
        run_root=tmp_path / "renewed",
        source_run_root=source_run,
        assets=assets,
        tag="lite-2026.12.03.663",
        commit="c" * 40,
        release_port=39071,
        time_port=36419,
        ttl_minutes=20,
        source_root=source_root,
        source_root_boundary=tmp_path,
    )

    assert renewed["root_sha256"] == trust_bootstrap._sha256(source_trust / "root.json")
    assert renewed["attestation_root_sha256"] == trust_bootstrap._sha256(source_trust / "qualification-provenance-root.json")
    assert renewed["time_key_sha256"] == trust_bootstrap._sha256(source_trust / "time-public-key.bin")
    for name in (trust_bootstrap.RELEASE_SIGNING_SEED, trust_bootstrap.PROVENANCE_SIGNING_SEED, trust_bootstrap.TRUSTED_TIME_SIGNING_SEED):
        path = tmp_path / "renewed" / "secrets" / name
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert not (tmp_path / "renewed" / "qualification-run.json").exists()


def test_sha256_hashes_run_owned_public_key_path_contents(tmp_path: Path):
    key = tmp_path / "promotion-key.pub"
    key.write_bytes(b"qualification-public-key")

    assert controller._sha256(key) == controller._sha256(key.read_bytes())


def test_baseline_release_projection_uses_worker_owned_identity_and_check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path)
    calls: list[tuple[list[str], dict[str, str]]] = []
    worker_payload = {
        "status": "PASS",
        "release_worker": {
            "status": "healthy",
            "phase": "source",
            "last_terminal_status": "succeeded",
            "latest_tag": "lite-2026.12.02.663",
            "installed_source_commit": run["baseline_sha"],
        },
        "trust_observation": {"state": "historical_evidence"},
        "trusted_time": {"receipt_present": True},
    }

    monkeypatch.setattr(controller, "_git", lambda *_args: "https://github.com/dexter-lab-ctrl/pocket-lab-lite.git")

    def fake_run(command, *, cwd, env, timeout, **_kwargs):
        calls.append((list(command), dict(env)))
        stdout = "" if "-c" in command else json.dumps(worker_payload)
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(controller, "_run", fake_run)
    result = controller._initialize_baseline_release_projection(run, {"POCKETLAB_LITE_SOURCE_COMMIT": run["baseline_sha"]})

    assert result["status"] == "PASS"
    assert result["installed_source_commit"] == run["baseline_sha"]
    assert any("release-check" in command for command, _env in calls)
    assert all(env["POCKETLAB_PROCESS_ROLE"] == "worker" for _command, env in calls)
    assert all(env["POCKETLAB_LITE_VERIFIED_ORIGIN"].endswith("pocket-lab-lite.git") for _command, env in calls)


def test_candidate_review_release_projection_binds_installed_baseline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path)
    calls: list[tuple[list[str], dict[str, str], Path]] = []
    worker_payload = {
        "status": "PASS",
        "release_worker": {
            "status": "healthy",
            "phase": "source",
            "last_terminal_status": "succeeded",
            "latest_tag": "lite-2026.12.02.663",
            "installed_source_commit": run["baseline_sha"],
        },
        "trust_observation": {"state": "historical_evidence"},
        "trusted_time": {"receipt_present": True},
    }

    monkeypatch.setattr(controller, "_git", lambda *_args: "https://github.com/dexter-lab-ctrl/pocket-lab-lite.git")

    def fake_run(command, *, cwd, env, timeout, **_kwargs):
        calls.append((list(command), dict(env), cwd))
        stdout = "" if "-c" in command else json.dumps(worker_payload)
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(controller, "_run", fake_run)
    result = controller._initialize_candidate_review_release_projection(
        run,
        {"POCKETLAB_LITE_SOURCE_COMMIT": run["baseline_sha"]},
    )

    assert result["status"] == "PASS"
    assert result["installed_source_commit"] == run["baseline_sha"]
    assert any("qualification-candidate-review-projection" in " ".join(command) for command, _env, _cwd in calls)
    assert all(env["POCKETLAB_PROCESS_ROLE"] == "worker" for _command, env, _cwd in calls)
    assert all(cwd == Path(run["run_root"]) / "candidate" for _command, _env, cwd in calls)


def test_candidate_owners_bind_run_owned_nats_credentials_without_manifest_persistence(tmp_path: Path):
    run = _run(tmp_path)
    state = tmp_path / "run" / "state"
    credentials = state / "nats" / "pocketlab-nats.env"
    credentials.parent.mkdir(mode=0o700)
    credentials.write_text(
        "POCKETLAB_NATS_API_USER=run_api\n"
        "POCKETLAB_NATS_API_PASSWORD=run_api_password\n"
        "POCKETLAB_NATS_WORKER_USER=run_worker\n"
        "POCKETLAB_NATS_WORKER_PASSWORD=run_worker_password\n"
        "POCKETLAB_NATS_AGENT_USER=run_agent\n"
        "POCKETLAB_NATS_AGENT_PASSWORD=run_agent_password\n"
        "UNRELATED=value\n",
        encoding="utf-8",
    )
    env = {"POCKETLAB_NATS_USER": "inherited", "POCKETLAB_NATS_PASSWORD": "inherited"}

    controller._bind_run_nats_credentials(env, state)

    assert env["POCKETLAB_NATS_USER"] == "run_api"
    assert env["POCKETLAB_NATS_PASSWORD"] == "run_api_password"
    assert env["POCKETLAB_AGENT_NATS_USER"] == "run_agent"
    assert env["POCKETLAB_AGENT_NATS_PASSWORD"] == "run_agent_password"
    assert "UNRELATED" not in env
    assert "run_api_password" not in json.dumps(run)


def test_owner_evidence_requires_backend_confirmation_and_candidate_binding(tmp_path: Path):
    run = _run(tmp_path)
    evidence = tmp_path / "owner.json"
    evidence.write_text(json.dumps({"sanitized": True, "candidate_sha": "c" * 40, "authentication": "browser_only"}), encoding="utf-8")
    with pytest.raises(controller.QualificationControllerError, match="backend has not confirmed"):
        controller._owner_evidence(run, evidence)


def test_owner_evidence_accepts_only_sanitized_backend_confirmation(tmp_path: Path):
    run = _run(tmp_path)
    evidence = tmp_path / "owner.json"
    evidence.write_text(json.dumps({
        "sanitized": True,
        "candidate_sha": "c" * 40,
        "authentication": "backend_confirmed_human_owner",
        "purpose": "lifecycle.release.prepare",
        "authority_epoch": 4,
        "policy_revision": "policy-revision",
        "expires_at": "2999-01-01T00:00:00Z",
    }), encoding="utf-8")
    assert controller._owner_evidence(run, evidence)["status"] == "PASS"


def test_owner_evidence_is_derived_from_prepared_human_backend_grant(tmp_path: Path):
    run = _run(tmp_path)
    root = tmp_path / "run"
    database = root / "candidate-review" / "state" / "pocketlab-lite.sqlite3"
    database.parent.mkdir(mode=0o700, parents=True)
    run["candidate_review"] = {"database": "candidate-review/state/pocketlab-lite.sqlite3"}
    binding = {
        "action": "lifecycle.release.prepare",
        "authority_epoch": 7,
        "policy_revision": "policy-qualification",
        "release_preparation": {"source_commit": "c" * 40, "baseline_commit": "b" * 40},
    }
    decision_id = "decision-release"
    with sqlite3.connect(database) as conn:
        conn.executescript(
            """
            CREATE TABLE lite_lifecycle_release_execution(
                grant_id TEXT, state TEXT, binding_json TEXT, decision_id TEXT,
                expires_at TEXT, revoked_at TEXT, handoff_sha256 TEXT, issued_at TEXT
            );
            CREATE TABLE policy_decisions(
                decision_id TEXT, actor_type TEXT, actor_id TEXT, action_id TEXT,
                target_revision TEXT, allow INTEGER, policy_revision TEXT
            );
            CREATE TABLE lite_lifecycle_audit(grant_id TEXT, event_type TEXT);
            """
        )
        conn.execute(
            "INSERT INTO lite_lifecycle_release_execution VALUES (?,?,?,?,?,?,?,?)",
            ("d" * 32, "prepared", json.dumps(binding), decision_id, "2999-01-01T00:00:00Z", None, "e" * 64, "2026-11-30T00:00:00Z"),
        )
        conn.execute(
            "INSERT INTO policy_decisions VALUES (?,?,?,?,?,?,?)",
            (decision_id, "human", "owner-redacted", "lifecycle.release.prepare", controller._contract_digest(binding), 1, "policy-qualification"),
        )
        conn.executemany("INSERT INTO lite_lifecycle_audit VALUES (?,?)", [("d" * 32, "release_preparation_admitted"), ("d" * 32, "release_preparation_prepared")])
    output = root / "evidence" / "owner.json"
    result = controller._owner_evidence_from_backend(run, output=output)
    assert result["status"] == "PASS"
    evidence = json.loads(output.read_text(encoding="utf-8"))
    assert evidence["authentication"] == "backend_confirmed_human_owner"
    assert evidence["grant_state"] == "prepared"
    assert evidence["handoff_ready"] is True
    assert "owner-redacted" not in output.read_text(encoding="utf-8")


def test_owner_evidence_rejects_non_human_prepared_grant(tmp_path: Path):
    run = _run(tmp_path)
    root = tmp_path / "run"
    database = root / "candidate-review" / "state" / "pocketlab-lite.sqlite3"
    database.parent.mkdir(mode=0o700, parents=True)
    run["candidate_review"] = {"database": "candidate-review/state/pocketlab-lite.sqlite3"}
    binding = {
        "action": "lifecycle.release.prepare",
        "authority_epoch": 7,
        "policy_revision": "policy-qualification",
        "release_preparation": {"source_commit": "c" * 40, "baseline_commit": "b" * 40},
    }
    with sqlite3.connect(database) as conn:
        conn.executescript(
            """
            CREATE TABLE lite_lifecycle_release_execution(
                grant_id TEXT, state TEXT, binding_json TEXT, decision_id TEXT,
                expires_at TEXT, revoked_at TEXT, handoff_sha256 TEXT, issued_at TEXT
            );
            CREATE TABLE policy_decisions(
                decision_id TEXT, actor_type TEXT, actor_id TEXT, action_id TEXT,
                target_revision TEXT, allow INTEGER, policy_revision TEXT
            );
            CREATE TABLE lite_lifecycle_audit(grant_id TEXT, event_type TEXT);
            """
        )
        conn.execute("INSERT INTO lite_lifecycle_release_execution VALUES (?,?,?,?,?,?,?,?)", ("d" * 32, "prepared", json.dumps(binding), "decision-release", "2999-01-01T00:00:00Z", None, "e" * 64, "2026-11-30T00:00:00Z"))
        conn.execute("INSERT INTO policy_decisions VALUES (?,?,?,?,?,?,?)", ("decision-release", "service", "release-reconciler", "lifecycle.release.prepare", controller._contract_digest(binding), 1, "policy-qualification"))
        conn.executemany("INSERT INTO lite_lifecycle_audit VALUES (?,?)", [("d" * 32, "release_preparation_admitted"), ("d" * 32, "release_preparation_prepared")])
    with pytest.raises(controller.QualificationControllerError, match="human Owner policy decision"):
        controller._owner_evidence_from_backend(run, output=root / "evidence" / "owner.json")


def test_qualification_authorities_bind_the_native_checkpoint(tmp_path: Path):
    run = _run(tmp_path)
    preparation = {
        "status": "checkpoint_ready",
        "scope": {"source_commit": "c" * 40, "baseline_commit": "b" * 40, "target_schema": 69, "source_sha256": "d" * 64},
        "checkpoint_sha256": "e" * 64,
        "preflight_sha256": "f" * 64,
    }
    issued = controller._issue_qualification_authorities(run, grant_id="a" * 32, preparation=preparation)
    promotion = controller._promotion_module()
    expected = {
        "candidate_sha": "c" * 40,
        "current_production_sha": "b" * 40,
        "target_device_id": "qualification-" + run["run_id"],
        "target_schema": 69,
        "artifact_sha256": "d" * 64,
        "backup_receipt_sha256": "e" * 64,
        "restore_receipt_sha256": "e" * 64,
        "preflight_sha256": "f" * 64,
    }
    assert issued["status"] == "PASS"
    assert issued["authorization"].is_file()
    assert issued["promotion_public_key"].is_file()
    assert issued["recovery_authorization"].is_file()
    assert issued["recovery_public_key"].is_file()
    assert oct(issued["authorization"].stat().st_mode & 0o777) == "0o600"
    assert promotion.verify_authorization(issued["authorization"], expected=expected, public_key=issued["promotion_public_key"])["status"] == "verified"
    recovery = json.loads(issued["recovery_authorization"].read_text(encoding="utf-8"))
    assert recovery["candidate_sha"] == expected["candidate_sha"]
    assert recovery["current_production_sha"] == expected["current_production_sha"]
    assert recovery["checkpoint_sha256"] == "e" * 64


def test_candidate_review_caddyfile_is_exact_candidate_same_origin_projection(tmp_path: Path):
    dist = tmp_path / "dist"
    dist.mkdir()
    path = tmp_path / "caddy" / "Caddyfile"

    controller._candidate_review_caddyfile(
        path,
        caddy_port=38101,
        api_port=38102,
        dist=dist,
        source_sha="c" * 40,
        run_id="a" * 24,
    )

    rendered = path.read_text(encoding="utf-8")
    assert "http://:38101" in rendered
    assert "reverse_proxy 127.0.0.1:38102" in rendered
    assert "header_up Host {http.request.header.X-Forwarded-Host}" in rendered
    assert "header_up X-Forwarded-Proto {http.request.header.X-Forwarded-Proto}" in rendered
    assert "X-PocketLab-Source-Commit \"" + ("c" * 40) + "\"" in rendered
    assert "X-PocketLab-Qualification-Run \"" + ("a" * 24) + "\"" in rendered
    assert "/api/* /health /healthz /ready" in rendered
    assert "try_files {path} /index.html" in rendered


def test_await_owner_requires_candidate_review_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="awaiting_owner")
    monkeypatch.setattr(controller, "_verify_origin", lambda *args, **kwargs: {"status": "PASS"})
    with pytest.raises(controller.QualificationControllerError, match="candidate review runtime"):
        controller.await_owner(run, "https://qualification.example")


def test_candidate_runtime_env_rebinds_live_owner_to_candidate_state_and_pwa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="candidate_owner_ready")
    root = tmp_path / "run"
    candidate_root = root / "candidate-review"
    state = candidate_root / "state"
    base = candidate_root / "base"
    (state / "opa" / "active").mkdir(mode=0o700, parents=True)
    (base / "pwa").mkdir(mode=0o700, parents=True)
    (candidate_root / "caddy").mkdir(mode=0o700, parents=True)
    database = state / "pocketlab-lite.sqlite3"
    database.touch()
    caddyfile = candidate_root / "caddy" / "Caddyfile"
    caddyfile.write_text("", encoding="utf-8")
    opa_binary = root / "bin" / "opa"
    pm2_cli = root / "bin" / "pm2"
    opa_binary.parent.mkdir(mode=0o700, parents=True)
    opa_binary.write_text("opa\n", encoding="utf-8")
    pm2_cli.write_text("pm2\n", encoding="utf-8")
    run["binaries"] = {"opa": str(opa_binary)}
    run["pm2"] = {"path": str(pm2_cli)}
    run["candidate_review"] = {
        "status": "PASS",
        "database": "candidate-review/state/pocketlab-lite.sqlite3",
        "state": "candidate-review/state",
        "base": "candidate-review/base",
        "caddyfile": "candidate-review/caddy/Caddyfile",
        "ports": {"api": 38111, "caddy": 38112, "opa": 38113},
        "services": [],
    }
    monkeypatch.setattr(controller, "_base_env", lambda *_args: {"PM2_HOME": str(root / "pm2"), "POCKETLAB_ENVIRONMENT": "qualification"})

    env = controller._candidate_runtime_env(run)

    assert env["POCKETLAB_LITE_DB_PATH"] == str(database)
    assert env["POCKETLAB_STATE_DIR"] == str(state)
    assert env["POCKETLAB_QUALIFICATION_STATE_DIR"] == str(state)
    assert env["PWA_DIR"] == str(root / "pwa_dist")
    assert env["POCKETLAB_LITE_PWA_CURRENT_LINK"] == str(root / "pwa_dist" / "current")
    assert env["POCKETLAB_API_PORT"] == "38111"
    assert env["DASH_PORT"] == "38112"
    assert env["POCKETLAB_PROCESS_ROLE"] == "coordinated-promotion-controller"
    assert env["PM2_HOME"] == str(root / "pm2")
    assert env["POCKETLAB_OPA_URL"] == "http://127.0.0.1:31005"
    assert env["POCKETLAB_QUALIFICATION_PM2_ALLOW_SERVICES"] == ",".join(controller.COORDINATED_PM2_SERVICES)


def test_candidate_review_env_binds_opa_and_pm2_to_run_owned_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path)
    root = tmp_path / "run"
    pm2 = root / "bin" / "pm2"
    opa = root / "opa"
    pm2.parent.mkdir(mode=0o700)
    pm2.write_text("#!/bin/sh\n", encoding="utf-8")
    opa.write_text("binary\n", encoding="utf-8")
    run["pm2"] = {"path": str(pm2)}
    run["binaries"] = {"opa": str(opa)}
    monkeypatch.setattr(controller, "_base_env", lambda *_args: {"PM2_HOME": str(root / "pm2"), "POCKETLAB_ENVIRONMENT": "qualification"})

    env = controller._candidate_review_env(
        run,
        database=root / "candidate-review" / "state" / "pocketlab-lite.sqlite3",
        state=root / "candidate-review" / "state",
        base=root / "candidate-review" / "base",
        api_port=38121,
        caddy_port=38122,
        opa_port=38123,
        pm2_home=root / "candidate-review" / "pm2",
    )

    assert env["POCKETLAB_OPA_URL"] == "http://127.0.0.1:38123"
    assert env["POCKETLAB_OPA_BIN"] == str(opa)
    assert env["POCKETLAB_OPA_POLICY_SOURCE_DIR"] == str(root / "candidate" / "security" / "policies" / "opa" / "pocketlab")
    assert env["PM2_HOME"] == str(root / "candidate-review" / "pm2")
    assert env["POCKETLAB_PM2_CLI"] == str(pm2)
    assert env["POCKETLAB_QUALIFICATION_PM2_ALLOW_SERVICES"] == "pocket-opa"
    assert env["POCKETLAB_RELEASE_COORDINATED_EXECUTION"] == "1"
    assert env["POCKETLAB_RELEASE_MIGRATION_REHEARSAL"] == "1"


def test_candidate_policy_reconcile_records_owner_and_observed_convergence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="candidate_owner_ready")
    validated = controller._validate_run(run)
    database = tmp_path / "run" / "candidate.sqlite3"
    database.touch()
    state = tmp_path / "run" / "candidate-state"
    state.mkdir()
    review = {"status": "PASS", "services": [{"name": "candidate-opa", "pm2_name": "pocket-opa", "pid": 10}]}
    env = {"POCKETLAB_PROCESS_ROLE": "core-supervisor"}
    monkeypatch.setattr(controller, "_candidate_review_context", lambda _run: (validated, review, database, state, env, 38123))
    monkeypatch.setattr(controller, "_candidate_policy_source_sync", lambda *_args: {"status": "PASS", "session_token_persisted": False, "sanitized": True})
    monkeypatch.setattr(
        controller,
        "_run",
        lambda *_args, **_kwargs: __import__("subprocess").CompletedProcess(
            args=[],
            returncode=0,
            stdout='{"acted": true, "event": "policy_activation_active", "revision": "candidate-policy"}\n',
            stderr="",
        ),
    )
    monkeypatch.setattr(controller, "_refresh_candidate_opa_service", lambda _run, value, _env: {**value, "services": [{"name": "candidate-opa", "pm2_name": "pocket-opa", "pid": 11}]})
    monkeypatch.setattr(
        controller,
        "_candidate_policy_runtime_observation",
        lambda *_args: {
            "database_active_revision": "candidate-policy",
            "database_known_good_revision": "candidate-policy",
            "operation_state": "active",
            "opa_health_status": 200,
            "opa_revision_status": 200,
            "opa_observed_revision": "candidate-policy",
            "sanitized": True,
        },
    )
    captured: dict[str, object] = {}

    def write_phase(_run, **fields):
        captured.update(fields)
        return {**validated, **fields}

    monkeypatch.setattr(controller, "_write_phase", write_phase)
    monkeypatch.setattr(controller, "_report", lambda *_args, **_kwargs: None)

    result = controller.candidate_policy_reconcile(run)

    assert result["phase"] == "candidate_policy_ready"
    assert captured["policy_reconciliation"]["status"] == "PASS"
    assert captured["candidate_review"]["services"][0]["pid"] == 11


def test_candidate_policy_reconcile_accepts_already_converged_policy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="candidate_owner_ready")
    validated = controller._validate_run(run)
    database = tmp_path / "run" / "candidate.sqlite3"
    database.touch()
    state = tmp_path / "run" / "candidate-state"
    state.mkdir()
    review = {"status": "PASS", "services": [{"name": "candidate-opa", "pm2_name": "pocket-opa", "pid": 10}]}
    env = {"POCKETLAB_PROCESS_ROLE": "core-supervisor"}
    monkeypatch.setattr(controller, "_candidate_review_context", lambda _run: (validated, review, database, state, env, 38123))
    monkeypatch.setattr(controller, "_candidate_policy_source_sync", lambda *_args: {"status": "PASS", "session_token_persisted": False, "sanitized": True})
    monkeypatch.setattr(
        controller,
        "_run",
        lambda *_args, **_kwargs: __import__("subprocess").CompletedProcess(
            args=[],
            returncode=0,
            stdout='{"event": "no_policy_activation"}\n',
            stderr="",
        ),
    )
    monkeypatch.setattr(controller, "_refresh_candidate_opa_service", lambda _run, value, _env: value)
    monkeypatch.setattr(
        controller,
        "_candidate_policy_runtime_observation",
        lambda *_args: {
            "database_active_revision": "candidate-policy",
            "database_known_good_revision": "candidate-policy",
            "operation_state": None,
            "opa_health_status": 200,
            "opa_revision_status": 200,
            "opa_observed_revision": "candidate-policy",
            "sanitized": True,
        },
    )
    captured: dict[str, object] = {}

    def write_phase(_run, **fields):
        captured.update(fields)
        return {**validated, **fields}

    monkeypatch.setattr(controller, "_write_phase", write_phase)
    monkeypatch.setattr(controller, "_report", lambda *_args, **_kwargs: None)

    result = controller.candidate_policy_reconcile(run)

    assert result["phase"] == "candidate_policy_ready"
    assert captured["policy_reconciliation"]["status"] == "PASS"
    assert captured["policy_reconciliation"]["owner"]["event"] == "policy_already_converged"


def test_controller_exit_codes_keep_awaiting_operator_distinct():
    assert controller.EXIT_SUCCESS != controller.EXIT_AWAITING_OPERATOR
    assert controller.EXIT_AWAITING_OPERATOR != controller.EXIT_BLOCKED
    assert controller.EXIT_FAILED != controller.EXIT_SUCCESS


def test_recovery_evidence_does_not_infer_newer_write_preservation_from_terminal_state():
    assert controller._newer_write_evidence({"status": "rolled_back"}) == {
        "state": "not_executed",
        "independently_verified": False,
        "preserved": None,
        "sanitized": True,
    }
    assert controller._newer_write_evidence({
        "status": "blocked",
        "reason_code": "post_promotion_writes_observed",
    })["state"] == "blocked"
    assert controller._newer_write_evidence({
        "status": "rolled_back",
        "newer_write_observation": {
            "state": "preserved",
            "independently_verified": True,
        },
    })["preserved"] is True


def test_terminal_recovery_acknowledgement_is_not_reported_as_recovery_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="committed")
    run["status"] = "PASS"
    run["candidate_review"] = {"status": "PASS"}

    monkeypatch.setattr(controller, "_candidate_runtime_env", lambda _run: {})
    monkeypatch.setattr(
        controller,
        "_run",
        lambda *_args, **_kwargs: SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"status": "already_terminal", "disposition": "candidate_committed", "sanitized": True}),
            stderr="",
        ),
    )

    result = controller._recover(
        run,
        journal=tmp_path / "run" / "journal.json",
        recovery_authorization=tmp_path / "run" / "recovery.json",
        recovery_public_key=tmp_path / "run" / "recovery.pub",
    )

    assert result["status"] == "BLOCKED"
    assert result["recovery"]["status"] == "NOT_RUN"
    assert result["recovery"]["reason_code"] == "already_terminal"
    report = json.loads((tmp_path / "run" / "evidence" / "recovery.json").read_text(encoding="utf-8"))
    assert report["status"] == "NOT_RUN"
    assert report["qualification_status"] == "BLOCKED"


def test_pre_cutover_recovery_is_reconciled_without_claiming_recovery_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="recovery_required")
    run["status"] = "BLOCKED"
    run["candidate_review"] = {"status": "PASS"}

    monkeypatch.setattr(controller, "_candidate_runtime_env", lambda _run: {})
    monkeypatch.setattr(
        controller,
        "_run",
        lambda *_args, **_kwargs: SimpleNamespace(
            returncode=0,
            stdout=json.dumps({
                "status": "aborted",
                "disposition": "no_cutover_observed",
                "sanitized": True,
            }),
            stderr="",
        ),
    )

    result = controller._recover(
        run,
        journal=tmp_path / "run" / "journal.json",
        recovery_authorization=tmp_path / "run" / "recovery.json",
        recovery_public_key=tmp_path / "run" / "recovery.pub",
    )

    assert result["status"] == "BLOCKED"
    assert result["phase"] == "recovery_required"
    assert result["recovery"]["status"] == "NOT_RUN"
    assert result["recovery"]["reason_code"] == "no_cutover_observed"
    report = json.loads((tmp_path / "run" / "evidence" / "recovery.json").read_text(encoding="utf-8"))
    assert report["status"] == "NOT_RUN"
    assert report["qualification_status"] == "BLOCKED"


def test_recovery_cli_paths_are_resolved_inside_run_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    run = _run(tmp_path, phase="committed")
    run["candidate_review"] = {"status": "PASS"}
    root = tmp_path / "run"
    journal = root / "candidate-review" / "state" / "backend-runtime" / "promotions" / "journal.json"
    authorization = root / "state" / "backend-runtime" / "qualification-authority" / "recovery-authorization.json"
    public_key = root / "state" / "backend-runtime" / "qualification-authority" / "recovery-key.pub"
    for path in (journal, authorization, public_key):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.write_text("{}\n", encoding="utf-8")

    captured: dict[str, Path] = {}
    monkeypatch.setattr(controller, "_candidate_runtime_env", lambda _run: {})
    monkeypatch.setattr(
        controller,
        "_run",
        lambda command, **_kwargs: captured.update({
            "journal": Path(command[command.index("--journal") + 1]),
            "authorization": Path(command[command.index("--recovery-authorization") + 1]),
            "public_key": Path(command[command.index("--recovery-public-key") + 1]),
        }) or SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"status": "already_terminal", "disposition": "candidate_committed", "sanitized": True}),
            stderr="",
        ),
    )

    result = controller._recover(
        run,
        journal=Path("run/candidate-review/state/backend-runtime/promotions/journal.json"),
        recovery_authorization=Path("run/state/backend-runtime/qualification-authority/recovery-authorization.json"),
        recovery_public_key=Path("run/state/backend-runtime/qualification-authority/recovery-key.pub"),
    )

    assert result["recovery"]["status"] == "NOT_RUN"
    assert captured["journal"] == journal
    assert captured["authorization"] == authorization
    assert captured["public_key"] == public_key


def test_cleanup_preserves_unresolved_qualification_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="recovery_required")
    run["status"] = "BLOCKED"
    controller._atomic_json(tmp_path / "run" / controller.MANIFEST_NAME, run)

    class FakeRunner:
        def _cleanup(self, env):
            return True

    monkeypatch.setattr(controller, "_runner", lambda: FakeRunner())
    monkeypatch.setattr(controller, "_base_env", lambda value: {})

    updated = controller.cleanup(run, remove_root=False)

    assert updated["status"] == "BLOCKED"
    assert updated["cleanup"]["status"] == "PASS"
    assert updated["cleanup"]["qualification_status"] == "BLOCKED"
    assert controller._read_manifest(tmp_path / "run" / controller.MANIFEST_NAME)["status"] == "BLOCKED"


def test_phase_transition_does_not_persist_internal_path_objects(tmp_path: Path):
    run = _run(tmp_path)
    updated = controller._write_phase(
        controller._validate_run(run),
        phase="cleaned",
        next_action="none",
        status="PASS",
    )
    assert "paths_resolved" not in updated
    persisted = controller._read_manifest(tmp_path / "run" / controller.MANIFEST_NAME)
    assert "paths_resolved" not in persisted
    assert persisted["phase"] == "cleaned"


def test_baseline_start_overlay_only_rebinds_legacy_nats_listeners(tmp_path: Path):
    run = _run(tmp_path)
    source = (
        tmp_path
        / "run"
        / "baseline"
        / "pocket-lab-final-structure"
        / "pocket-lab-bootstrap-production-scripts-patched"
        / "scripts"
        / "start-dashboard.sh"
    )
    source.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    candidate_common = (
        tmp_path
        / "run"
        / "candidate"
        / "pocket-lab-final-structure"
        / "pocket-lab-bootstrap-production-scripts-patched"
        / "scripts"
        / "lib"
        / "common.sh"
    )
    candidate_common.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    candidate_common.write_text("# candidate qualification common\n", encoding="utf-8")
    candidate_opa = candidate_common.parent.parent / "lite" / "start-opa-runtime.sh"
    candidate_opa.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    candidate_opa.write_text(
        '#!/usr/bin/env bash\nsource "$ROOT_SCRIPT_DIR/lib/common.sh"\n'
        'pm2_ensure_versioned_process pocket-opa x -- run --server --addr="$OPA_ADDR"\n',
        encoding="utf-8",
    )
    source.write_text(
        "#!/usr/bin/env bash\nsource \"$SCRIPT_DIR/lib/common.sh\"\n"
        'OPA_RUNTIME_START="$SCRIPT_DIR/lite/start-opa-runtime.sh"\n'
        "cat <<EOF\nlisten: 0.0.0.0:4222\nhttp: 127.0.0.1:8222\ncurl http://127.0.0.1:8222/healthz\nEOF\n",
        encoding="utf-8",
    )
    source.chmod(0o700)
    overlay = controller._baseline_start_script(run)
    assert overlay != source
    rendered = overlay.read_text(encoding="utf-8")
    assert "${POCKETLAB_LITE_NATS_PORT:-4222}" in rendered
    assert "${POCKETLAB_LITE_NATS_MONITOR_PORT:-8222}" in rendered
    assert "${POCKETLAB_LITE_NATS_MONITOR_PORT:-8222}/healthz" in rendered
    assert "listen: 0.0.0.0:4222" not in rendered
    assert 'source "$SCRIPT_DIR/lib/.qualification-common.sh"' in rendered
    assert 'OPA_RUNTIME_START="$SCRIPT_DIR/lite/.qualification-start-opa-runtime.sh"' in rendered
    assert (overlay.parent / "lib" / ".qualification-common.sh").read_text(encoding="utf-8") == "# candidate qualification common\n"
    assert 'source "$ROOT_SCRIPT_DIR/lib/.qualification-common.sh"' in (overlay.parent / "lite" / ".qualification-start-opa-runtime.sh").read_text(encoding="utf-8")


def test_trust_review_uses_sqlite_backup_and_preserves_baseline_projection(tmp_path: Path):
    run = _run(tmp_path)
    database = tmp_path / "run" / "state" / "pocketlab-lite.sqlite3"
    with sqlite3.connect(database) as conn:
        conn.executescript(
            """
            CREATE TABLE release_runtime_projection (installed_source_commit TEXT, release_tag TEXT);
            CREATE TABLE lite_release_trust_observation (singleton_id INTEGER, state TEXT, review_json TEXT);
            CREATE TABLE lite_release_trusted_time (singleton_id INTEGER, trusted_at TEXT);
            INSERT INTO release_runtime_projection VALUES ('baseline', 'baseline-tag');
            INSERT INTO lite_release_trust_observation VALUES (1, 'missing', '{}');
            INSERT INTO lite_release_trusted_time VALUES (1, 'baseline-time');
            """
        )
    (database.parent / "release-trust").mkdir(mode=0o700)
    (database.parent / "release-trust" / "root.json").write_text("root", encoding="utf-8")
    opa = database.parent / "opa"
    active_target = opa / "stage" / "qualification-revision"
    active_target.mkdir(mode=0o700, parents=True)
    (active_target / "policy.rego").write_text("package pocketlab", encoding="utf-8")
    (opa / "active").symlink_to(active_target, target_is_directory=True)
    (opa / "known-good").symlink_to(active_target, target_is_directory=True)

    review = controller._prepare_trust_review(run)

    review_db = tmp_path / "run" / review["database"]
    assert review_db.is_file()
    assert review["baseline_projection_digest"] == controller._review_projection_digest(database)
    with sqlite3.connect(review_db) as conn:
        conn.execute("UPDATE release_runtime_projection SET installed_source_commit='candidate'")
        conn.commit()
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT installed_source_commit FROM release_runtime_projection").fetchone()[0] == "baseline"
    assert (tmp_path / "run" / review["state"] / "release-trust" / "root.json").read_text(encoding="utf-8") == "root"
    review_opa = tmp_path / "run" / review["state"] / "opa"
    assert (review_opa / "active").is_symlink()
    assert (review_opa / "known-good").is_symlink()
    assert (review_opa / "active").resolve() == review_opa / "stage" / "qualification-revision"
    assert (review_opa / "active" / "policy.rego").read_text(encoding="utf-8") == "package pocketlab"


def test_candidate_opa_owner_preserves_active_symlink_for_generation_switches(tmp_path: Path):
    run = _run(tmp_path)
    root = tmp_path / "run"
    stage = root / "candidate-review" / "state" / "opa" / "stage" / "baseline"
    stage.mkdir(mode=0o700, parents=True)
    active = stage.parent.parent / "active"
    active.symlink_to(stage, target_is_directory=True)

    command = controller._candidate_opa_command(
        cli=root / "bin" / "pm2",
        opa_binary=root / "bin" / "opa",
        active_link=active,
        opa_port=39101,
    )

    assert command[-1] == str(active)
    assert command[-1] != str(active.resolve())


def test_package_inputs_bind_to_the_sealed_exact_sha(tmp_path: Path):
    run = _run(tmp_path)
    source_sha = run["baseline_sha"]
    package_root = tmp_path / "run" / "baseline-package" / "backend-artifact"
    package_root.mkdir(mode=0o700, parents=True)
    prefix = package_root / f"pocketlab-lite-backend-{source_sha}"
    for suffix in (".zip", ".manifest.json", ".checksums.txt"):
        (Path(str(prefix) + suffix)).write_text("sealed", encoding="utf-8")
    run["package"] = {"baseline": {"artifact": {"source_commit": source_sha}}}

    resolved = controller._package_inputs(run, "baseline", source_sha)

    assert resolved["verified"]["source_commit"] == source_sha
    assert set(resolved["prepared"]) == {"artifact", "manifest", "checksums"}
    assert all(Path(path).is_file() for path in resolved["prepared"].values())


def test_start_records_identity_anchors_before_owner_checkpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    run = _run(tmp_path, phase="prepared")
    root = tmp_path / "run"
    source_sha = run["baseline_sha"]
    package_root = root / "baseline-package" / "backend-artifact"
    package_root.mkdir(mode=0o700, parents=True)
    prefix = package_root / f"pocketlab-lite-backend-{source_sha}"
    for suffix in (".zip", ".manifest.json", ".checksums.txt"):
        (Path(str(prefix) + suffix)).write_text("sealed", encoding="utf-8")
    run["package"] = {"baseline": {"artifact": {"source_commit": source_sha}}}
    identity_module = root / "baseline" / "pocket-lab-final-structure" / "runtime" / "api_fastapi" / "services" / "lite_runtime_identity.py"
    identity_module.parent.mkdir(mode=0o700, parents=True)
    identity_module.write_text("# identity contract", encoding="utf-8")
    for relative in ("home", "base/pwa/current", "state", "runtime"):
        (root / relative).mkdir(mode=0o700, parents=True, exist_ok=True)
    events: list[str] = []
    commands: list[list[str]] = []

    class FakeRunner:
        SERVICE_NAMES = ["pocket-api"]

        def _assert_isolated_environment(self, env, run_root):
            events.append("assert-isolated")

        def _install_backend_baseline(self, package, env, *, commit, run_id):
            events.append("install-backend")
            assert package["verified"]["source_commit"] == commit
            return {"status": "PASS", "source_commit": commit, "sanitized": True}

        def _seed_policy_baseline(self, env, *, run_id):
            events.append("seed-policy")
            return {"status": "PASS", "revision": "qualification-policy", "sanitized": True}

        def _observe(self, env, expected):
            events.append("observe")
            return {"all_required_online": True, "sanitized": True}

        def _http_json(self, url):
            events.append(url.rsplit("/", 1)[-1])
            if url.endswith("/api/lite/runtime"):
                return 200, {"stable": True}
            return 200, {}

        def _identity_projection(self, env):
            events.append("identity")
            return {"status": "stable", "sanitized": True}

    monkeypatch.setattr(controller, "_runner", lambda: FakeRunner())
    monkeypatch.setattr(controller, "_start_trust_services", lambda *_args: [])
    monkeypatch.setattr(controller, "_reconcile_baseline_pwa_identity", lambda *_args: {"status": "PASS", "sanitized": True})
    monkeypatch.setattr(controller, "_initialize_baseline_release_projection", lambda *_args: {"status": "PASS", "sanitized": True})
    monkeypatch.setattr(controller, "_base_env", lambda value: {
        "HOME": str(root / "home"),
        "POCKETLAB_COORDINATED_API_URL": "http://127.0.0.1:1",
    })
    monkeypatch.setattr(controller, "_baseline_start_script", lambda value: root / "baseline-start.sh")
    def fake_run(*args, **kwargs):
        commands.append(list(args[0]))
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(controller, "_run", fake_run)

    updated = controller._start(run)

    assert updated["phase"] == "awaiting_owner"
    assert updated["status"] == "AWAITING_OPERATOR"
    assert updated["baseline_identity"]["installed_artifact"]["status"] == "PASS"
    assert updated["baseline_identity"]["policy"]["revision"] == "qualification-policy"
    assert events.index("install-backend") < events.index("seed-policy") < events.index("observe")
    install_commands = [
        command
        for command in commands
        if len(command) >= 2 and command[0] == "bash" and "install-pwa-ui.sh" in command[1]
    ]
    assert len(install_commands) == 1
    assert "/baseline/" in install_commands[0][1]
    assert "/candidate/" not in install_commands[0][1]
    assert controller._read_manifest(root / controller.MANIFEST_NAME)["phase"] == "awaiting_owner"
