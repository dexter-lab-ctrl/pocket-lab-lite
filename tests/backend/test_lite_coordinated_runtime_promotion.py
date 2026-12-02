from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import sqlite3

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/dev/lite/coordinated_runtime_promotion.py"


def _module():
    spec = importlib.util.spec_from_file_location("pocketlab_coordinated_runtime_promotion", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Qualification:
    def __init__(self, root: Path):
        self._root = root

    def root(self):
        return self._root

    def assert_safe(self):
        return None


def test_live_coordinated_owner_is_disabled_without_explicit_gate(monkeypatch, tmp_path):
    module = _module()
    monkeypatch.delenv("POCKETLAB_COORDINATED_LIVE_QUALIFICATION", raising=False)
    assert module._live_binding(_Qualification(tmp_path), tmp_path / "state/db.sqlite3") is None


def test_live_coordinated_owner_requires_qualification_and_contained_paths(monkeypatch, tmp_path):
    module = _module()
    root = tmp_path / "run"
    root.mkdir()
    state = root / "state"
    state.mkdir()
    pm2 = root / "pm2"
    pm2.mkdir()
    runtime = root / "runtime"
    runtime.mkdir()
    caddy = root / "caddy/Caddyfile"
    caddy.parent.mkdir()
    caddy.write_text(":8443 {}\n", encoding="utf-8")
    database = state / "pocketlab-lite.sqlite3"
    database.touch()
    monkeypatch.setenv("POCKETLAB_COORDINATED_LIVE_QUALIFICATION", "1")
    monkeypatch.setenv("POCKETLAB_ENVIRONMENT", "production")
    with pytest.raises(PermissionError, match="qualification_environment"):
        module._live_binding(_Qualification(root), database)

    monkeypatch.setenv("POCKETLAB_ENVIRONMENT", "qualification")
    monkeypatch.setenv("POCKETLAB_STATE_DIR", str(state))
    monkeypatch.setenv("PM2_HOME", str(pm2))
    monkeypatch.setenv("POCKETLAB_COORDINATED_RUNTIME_ROOT", str(runtime))
    monkeypatch.setenv("POCKETLAB_CADDYFILE", str(caddy))
    monkeypatch.setenv("POCKETLAB_COORDINATED_API_URL", "http://127.0.0.1:18080")
    monkeypatch.setenv("POCKETLAB_COORDINATED_PROXY_URL", "http://127.0.0.1:18443")
    monkeypatch.setenv("POCKETLAB_OPA_URL", "http://127.0.0.1:18181")
    monkeypatch.setenv("POCKETLAB_QUALIFICATION_RUN_ID", "a" * 24)
    binding = module._live_binding(_Qualification(root), database)
    assert binding["database"] == database
    assert binding["runtime_root"] == runtime

    monkeypatch.setenv("POCKETLAB_COORDINATED_API_URL", "https://example.invalid:18080")
    with pytest.raises(PermissionError, match="coordinated_api_must_be_loopback"):
        module._live_binding(_Qualification(root), database)


def test_live_owner_materializes_only_regular_candidate_tree(tmp_path):
    module = _module()
    source = tmp_path / "source"
    (source / "pocket-lab-final-structure/runtime").mkdir(parents=True)
    (source / "pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/scripts").mkdir(parents=True)
    (source / "security/policies").mkdir(parents=True)
    (source / "scripts/dev/lite").mkdir(parents=True)
    (source / "pocket-lab-final-structure/runtime/service.py").write_text("x", encoding="utf-8")
    (source / "pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/scripts/run.sh").write_text("x", encoding="utf-8")
    (source / "security/policies/policy.rego").write_text("x", encoding="utf-8")
    (source / "scripts/dev/lite/owner.py").write_text("x", encoding="utf-8")
    target = module._materialize_runtime_tree(source, tmp_path / "runtime")
    assert (target / "runtime/service.py").is_file()
    assert (target / "bootstrap/scripts/run.sh").is_file()
    assert (target / "security/policies/policy.rego").is_file()
    assert (target / "scripts/dev/lite/owner.py").is_file()


def test_admitted_opa_stage_is_verified_without_rederiving_revision(tmp_path):
    module = _module()
    revision = "plr-" + "a" * 32
    stage = tmp_path / "stage" / revision
    stage.mkdir(parents=True)
    policy = stage / "pocketlab.rego"
    policy.write_text("package pocketlab\n", encoding="utf-8")
    import hashlib

    rows = [{"path": policy.name, "sha256": hashlib.sha256(policy.read_bytes()).hexdigest()}]
    (stage / "manifest.json").write_text(json.dumps({
        "revision": revision,
        "files": rows,
        "candidate_hash": hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }), encoding="utf-8")
    (stage / "revision.txt").write_text(revision + "\n", encoding="utf-8")

    assert module._staged_policy_is_valid(tmp_path / "stage", revision) is True
    policy.write_text("package pocketlab\n# changed\n", encoding="utf-8")
    assert module._staged_policy_is_valid(tmp_path / "stage", revision) is False


def test_live_opa_activation_uses_the_admitted_stage_pointer(tmp_path):
    module = _module()
    revision = "plr-" + "b" * 32
    state = tmp_path / "state"
    stage = state / "opa" / "stage" / revision
    stage.mkdir(parents=True)
    policy = stage / "pocketlab.rego"
    policy.write_text("package pocketlab\n", encoding="utf-8")
    import hashlib

    rows = [{"path": policy.name, "sha256": hashlib.sha256(policy.read_bytes()).hexdigest()}]
    (stage / "manifest.json").write_text(json.dumps({
        "revision": revision,
        "files": rows,
        "candidate_hash": hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }), encoding="utf-8")
    (stage / "revision.txt").write_text(revision + "\n", encoding="utf-8")
    runtime = tmp_path / "runtime"
    (runtime / "bootstrap/scripts/lite").mkdir(parents=True)

    class Native:
        class PromotionError(RuntimeError):
            def __init__(self, reason_code, message):
                super().__init__(message)
                self.reason_code = reason_code

    adapter = object.__new__(module.LiveQualificationServiceAdapter)
    adapter.native = Native
    adapter.runtime_root = runtime
    adapter.binding = {"state": state}
    adapter.scope = {"policy_baseline": revision}
    calls = []
    adapter._run = lambda command, **kwargs: calls.append((command, kwargs))

    adapter._activate_opa()

    assert len(calls) == 1
    assert calls[0][0][-2:] == ["activate", revision]


def test_live_opa_activation_rejects_missing_admitted_stage(tmp_path):
    module = _module()
    revision = "plr-" + "c" * 32

    class Native:
        class PromotionError(RuntimeError):
            def __init__(self, reason_code, message):
                super().__init__(message)
                self.reason_code = reason_code

    runtime = tmp_path / "runtime"
    (runtime / "bootstrap/scripts/lite").mkdir(parents=True)
    adapter = object.__new__(module.LiveQualificationServiceAdapter)
    adapter.native = Native
    adapter.runtime_root = runtime
    adapter.binding = {"state": tmp_path / "state"}
    adapter.scope = {"policy_baseline": revision}
    adapter._run = lambda *args, **kwargs: pytest.fail("OPA activation must not run for an invalid stage")

    with pytest.raises(Native.PromotionError, match="staged OPA policy"):
        adapter._activate_opa()


def test_live_activation_of_staged_runtime_selects_candidate_switch_path(tmp_path):
    module = _module()
    runtime = tmp_path / "runtime"
    install = runtime / "bootstrap/scripts/install-pwa-ui.sh"
    reconcile = runtime / "bootstrap/scripts/lite/reconcile-runtime.sh"
    install.parent.mkdir(parents=True)
    reconcile.parent.mkdir(parents=True)
    install.write_text("#!/usr/bin/env bash\n", encoding="utf-8")
    reconcile.write_text("#!/usr/bin/env bash\n", encoding="utf-8")

    class Native:
        class PromotionError(RuntimeError):
            def __init__(self, reason_code, message):
                super().__init__(message)
                self.reason_code = reason_code

    adapter = object.__new__(module.LiveQualificationServiceAdapter)
    adapter.native = Native
    adapter.runtime_root = runtime
    adapter.candidate_runtime_root = runtime
    adapter.env = {}
    adapter.binding = {"root": tmp_path, "state": tmp_path / "state"}
    adapter.events = []
    calls = []
    adapter._run = lambda command, **_kwargs: calls.append(command)
    adapter._activate_opa = lambda: calls.append(["activate-opa"])

    result = adapter.activate(runtime)

    assert result["status"] == "activated"
    assert calls == [
        ["bash", str(install)],
        ["activate-opa"],
        ["bash", str(reconcile), "--repair", "--reason", "coordinated_live_qualification"],
    ]


def test_recovery_restores_and_validates_previous_pwa_identity(tmp_path):
    module = _module()

    class Native:
        class PromotionError(RuntimeError):
            def __init__(self, reason_code, message):
                super().__init__(message)
                self.reason_code = reason_code

        @staticmethod
        def _sha256(path):
            import hashlib

            return hashlib.sha256(Path(path).read_bytes()).hexdigest()

        @staticmethod
        def _fsync_directory(_path):
            return None

    root = tmp_path / "root"
    (root / "pwa_dist").mkdir(parents=True)
    state = tmp_path / "state"
    promotions = state / "backend-runtime" / "promotions"
    promotion = promotions / "promotion-test"
    promotion.mkdir(parents=True)
    marker = {
        "source_commit": "a" * 40,
        "artifact_sha256": "b" * 64,
        "release_tag": "lite-baseline",
        "verified": True,
    }
    previous = promotion / "previous-pwa-identity.json"
    previous.write_text(json.dumps(marker), encoding="utf-8")
    adapter = object.__new__(module.LiveQualificationServiceAdapter)
    adapter.native = Native
    adapter.binding = {"root": root, "state": state}
    identity = {
        "frontend_source_commit": marker["source_commit"],
        "frontend_artifact_sha256": marker["artifact_sha256"],
        "frontend_generation": marker["release_tag"],
    }
    journal = {
        "previous_pwa_identity_file": "promotion-test/previous-pwa-identity.json",
        "previous_pwa_identity_sha256": Native._sha256(previous),
        "previous_runtime_identity": identity,
    }

    adapter.restore_previous_identity(journal)

    assert json.loads((root / "pwa_dist/installed-release-identity.json").read_text(encoding="utf-8")) == marker


def test_recovery_rejects_mismatched_previous_pwa_identity(tmp_path):
    module = _module()

    class Native:
        class PromotionError(RuntimeError):
            def __init__(self, reason_code, message):
                super().__init__(message)
                self.reason_code = reason_code

        @staticmethod
        def _sha256(path):
            import hashlib

            return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    state = tmp_path / "state"
    promotions = state / "backend-runtime" / "promotions"
    promotion = promotions / "promotion-test"
    promotion.mkdir(parents=True)
    previous = promotion / "previous-pwa-identity.json"
    previous.write_text(json.dumps({
        "source_commit": "a" * 40,
        "artifact_sha256": "b" * 64,
        "release_tag": "lite-baseline",
        "verified": True,
    }), encoding="utf-8")
    adapter = object.__new__(module.LiveQualificationServiceAdapter)
    adapter.native = Native
    adapter.binding = {"root": tmp_path / "root", "state": state}
    with pytest.raises(Native.PromotionError, match="does not match"):
        adapter.restore_previous_identity({
            "previous_pwa_identity_file": "promotion-test/previous-pwa-identity.json",
            "previous_pwa_identity_sha256": Native._sha256(previous),
            "previous_runtime_identity": {
                "frontend_source_commit": "c" * 40,
                "frontend_artifact_sha256": "b" * 64,
                "frontend_generation": "lite-baseline",
            },
        })


def test_live_health_uses_prepared_runtime_identity_projection(monkeypatch, tmp_path):
    module = _module()

    class Native:
        class PromotionError(RuntimeError):
            pass

    adapter = object.__new__(module.LiveQualificationServiceAdapter)
    adapter.native = Native
    adapter.events = []
    adapter.artifact_sha256 = "b" * 64
    adapter.binding = {
        "api_url": "http://127.0.0.1:18080",
        "proxy_url": "http://127.0.0.1:18443",
        "root": tmp_path,
    }
    adapter.scope = {
        "source_commit": "a" * 40,
        "source_sha256": "b" * 64,
        "frontend_sha256": "c" * 64,
        "release_tag": "lite-qualified",
        "policy_baseline": "plr-qualified",
        "target_schema": 69,
    }
    adapter._snapshot = lambda: {
        "services": {
            name: {"status": "online"}
            for name in (
                "pocket-api", "pocket-worker", "pocket-node-agent",
                "pocketlab-core-supervisor", "pocketlab-runtime-reconciler",
                "pocket-nats", "pocket-opa", "caddy-proxy",
            )
        }
    }
    adapter._probe = lambda _base, _path: (200, {"runtime_identity": {"status": "not-used"}})
    adapter._pwa_matches = lambda _expected: True
    adapter._opa_matches = lambda _expected: True
    adapter._runtime_identity = lambda: {
        "status": "stable",
        "execution_eligible": True,
        "converged": True,
        "authenticated_source_commit": "a" * 40,
        "installed_artifact_sha256": "b" * 64,
        "frontend_generation": "lite-qualified",
        "loaded_policy_revision": "plr-qualified",
        "sqlite_schema_version": 69,
        "coordinated_generation": "backend-aaaaaaaaaaaa-cccccccccccc",
    }
    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)

    result = adapter.health()

    assert result["healthy"] is True
    assert result["consecutive_observations"] == 3
    assert result["runtime_identity_stable"] is True


def test_live_probe_accepts_non_json_pwa_root_without_relaxing_json_checks(monkeypatch, tmp_path):
    module = _module()

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return b"<!doctype html><html><body>Pocket Lab Lite</body></html>"

    monkeypatch.setattr(module, "urlopen", lambda *_args, **_kwargs: Response())
    adapter = object.__new__(module.LiveQualificationServiceAdapter)

    assert adapter._probe("http://127.0.0.1:18443", "/") == (200, {})


def test_live_health_waits_for_runtime_identity_convergence(monkeypatch, tmp_path):
    module = _module()

    class Native:
        class PromotionError(RuntimeError):
            pass

    adapter = object.__new__(module.LiveQualificationServiceAdapter)
    adapter.native = Native
    adapter.events = []
    adapter.artifact_sha256 = "b" * 64
    adapter.binding = {
        "api_url": "http://127.0.0.1:18080",
        "proxy_url": "http://127.0.0.1:18443",
        "root": tmp_path,
    }
    adapter.scope = {
        "source_commit": "a" * 40,
        "source_sha256": "b" * 64,
        "frontend_sha256": "c" * 64,
        "release_tag": "lite-qualified",
        "policy_baseline": "plr-qualified",
        "target_schema": 69,
    }
    names = (
        "pocket-api", "pocket-worker", "pocket-node-agent",
        "pocketlab-core-supervisor", "pocketlab-runtime-reconciler",
        "pocket-nats", "pocket-opa", "caddy-proxy",
    )
    adapter._snapshot = lambda: {"services": {name: {"status": "online"} for name in names}}
    adapter._probe = lambda _base, _path: (200, {})
    adapter._pwa_matches = lambda _expected: True
    adapter._opa_matches = lambda _expected: True
    identities = iter([
        {"status": "degraded", "execution_eligible": False, "converged": False},
        *[
            {
                "status": "stable",
                "execution_eligible": True,
                "converged": True,
                "authenticated_source_commit": "a" * 40,
                "installed_artifact_sha256": "b" * 64,
                "frontend_generation": "lite-qualified",
                "loaded_policy_revision": "plr-qualified",
                "sqlite_schema_version": 69,
                "coordinated_generation": "backend-aaaaaaaaaaaa-cccccccccccc",
            }
            for _ in range(3)
        ],
    ])
    adapter._runtime_identity = lambda: next(identities)
    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)

    result = adapter.health()

    assert result["healthy"] is True
    assert result["consecutive_observations"] == 3
    assert result["runtime_identity_stable"] is True


def test_authenticated_backend_stage_binds_verified_artifact_digest(tmp_path):
    module = _module()
    run_root = tmp_path / "run"
    workspace = run_root / "coordinated-cutover" / "grant"
    workspace.mkdir(parents=True)
    package_root = run_root / "candidate-package" / "backend-artifact"
    package_root.mkdir(parents=True)
    source_commit = "a" * 40
    prefix = package_root / f"pocketlab-lite-backend-{source_commit}"
    for suffix in (".zip", ".manifest.json", ".checksums.txt"):
        (Path(str(prefix) + suffix)).write_bytes(b"sealed")
    state = run_root / "candidate-review" / "state"
    state.mkdir(parents=True)
    release = state / "backend-runtime" / "releases" / source_commit

    class Native:
        class PromotionError(RuntimeError):
            def __init__(self, reason_code, message):
                super().__init__(message)
                self.reason_code = reason_code

        @staticmethod
        def verify_artifact(*_args, **_kwargs):
            return {
                "source_commit": source_commit,
                "artifact_sha256": "d" * 64,
                "payload_sha256": "e" * 64,
            }

        @staticmethod
        def stage_artifact(**_kwargs):
            release.mkdir(parents=True)
            (release / "artifact-manifest.json").write_text(json.dumps({
                "source_commit": source_commit,
                "artifact_sha256": "d" * 64,
                "payload_sha256": "e" * 64,
            }), encoding="utf-8")
            return {"release_root": str(release)}

    result_root, verified = module._stage_authenticated_backend(
        workspace,
        {"state": state},
        {"source_commit": source_commit},
        Native,
        "qualification-run",
    )

    assert result_root == release
    assert verified["artifact_sha256"] == "d" * 64


def test_quiesced_checkpoint_is_captured_and_bound_before_claim_mutation(tmp_path):
    module = _module()
    database = tmp_path / "runtime.sqlite3"
    database.write_bytes(b"baseline")
    checkpoint = tmp_path / "checkpoint.sqlite3"
    events = []

    class Native:
        @staticmethod
        def _copy_sqlite_backup(source, destination):
            shutil.copyfile(source, destination)

        @staticmethod
        def _sha256(path):
            import hashlib
            return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    class Controller:
        def _quiesced_database(self):
            events.append("quiesced")

    expected = Native._sha256(database)
    actual = module._capture_quiesced_checkpoint(
        controller=Controller(), database_path=lambda: database, native=Native(),
        checkpoint=checkpoint, expected_sha256=expected)

    assert actual == expected
    assert checkpoint.read_bytes() == b"baseline"
    assert events == ["quiesced"]

    database.write_bytes(b"unexpected-writer-change")
    with pytest.raises(PermissionError, match="live_checkpoint_changed"):
        module._capture_quiesced_checkpoint(
            controller=Controller(), database_path=lambda: database, native=Native(),
            checkpoint=tmp_path / "changed.sqlite3", expected_sha256=expected)


def test_live_generation_authority_fence_preserves_current_claim(tmp_path):
    module = _module()
    database = tmp_path / "authority.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.executescript("""
            CREATE TABLE lite_lifecycle_workspace(authority_epoch INTEGER NOT NULL);
            INSERT INTO lite_lifecycle_workspace VALUES (1);
            CREATE TABLE lite_lifecycle_grants(grant_id TEXT, revoked_at TEXT);
            INSERT INTO lite_lifecycle_grants VALUES ('grant', NULL);
            CREATE TABLE lite_lifecycle_release_execution(grant_id TEXT, state TEXT, revoked_at TEXT, reason_code TEXT);
            INSERT INTO lite_lifecycle_release_execution VALUES ('current', 'cutover_claimed', NULL, '');
            INSERT INTO lite_lifecycle_release_execution VALUES ('other', 'prepared', NULL, '');
            CREATE TABLE lite_lifecycle_policy_execution(revoked_at TEXT);
            INSERT INTO lite_lifecycle_policy_execution VALUES (NULL);
        """)
        module._revoke_generation_authority(connection, type("Clock", (), {"_utc": staticmethod(lambda: "now")})(), preserve_grant_id="current")
        current = connection.execute("SELECT state, revoked_at, reason_code FROM lite_lifecycle_release_execution WHERE grant_id='current'").fetchone()
        other = connection.execute("SELECT state, revoked_at, reason_code FROM lite_lifecycle_release_execution WHERE grant_id='other'").fetchone()
        epoch = connection.execute("SELECT authority_epoch FROM lite_lifecycle_workspace").fetchone()[0]

    assert current == ("cutover_claimed", None, "generation_authority_fenced")
    assert other == ("revoked", "now", "")
    assert epoch == 2


def test_runtime_owner_failure_retains_sanitized_diagnostic_details(tmp_path):
    module = _module()

    class Native:
        class PromotionError(RuntimeError):
            def __init__(self, reason_code, message, details=None):
                super().__init__(message)
                self.reason_code = reason_code
                self.message = message
                self.details = dict(details or {})

    class Adapter(module.LiveQualificationServiceAdapter):
        pass

    adapter = object.__new__(Adapter)
    adapter.native = Native
    adapter.runtime_root = tmp_path
    adapter.env = {"PATH": "/usr/bin"}
    adapter.last_owner_failure = None
    command = ["python3", "-c", "import sys; sys.stderr.write('safe failure\\npassword=hidden\\n'); sys.exit(7)"]

    with pytest.raises(Native.PromotionError) as caught:
        adapter._run(command, capture=True)

    assert caught.value.reason_code == "runtime_owner_failed"
    assert caught.value.details["returncode"] == 7
    assert caught.value.details["stderr_tail"] == ["safe failure"]
    assert "password" not in json.dumps(caught.value.details)


def test_live_generation_manifest_binds_explicit_coordinated_generation():
    module = _module()

    scope = {
        "source_commit": "a" * 40,
        "frontend_sha256": "b" * 64,
    }

    assert module._coordinated_generation(scope) == "backend-aaaaaaaaaaaa-bbbbbbbbbbbb"


def test_live_generation_requires_complete_identity_inputs():
    module = _module()

    with pytest.raises(PermissionError, match="coordinated_generation_unproved"):
        module._coordinated_generation({"source_commit": "a" * 40})


def test_unstructured_runtime_owner_exception_retains_bounded_sanitized_details(tmp_path):
    module = _module()
    failure = module._runtime_owner_exception_details(
        RuntimeError(f"failed at {tmp_path}/state"), tmp_path
    )

    assert failure["reason_code"] == "runtime_owner_exception"
    assert failure["exception_type"] == "RuntimeError"
    assert failure["exception_message"] == ["failed at <qualification-root>/state"]
    assert failure["sanitized"] is True


def test_recovery_finalizes_failed_claim_only_after_newer_write_fence(tmp_path):
    module = _module()
    database = tmp_path / "recovered.sqlite3"
    database.write_bytes(b"restored-checkpoint")
    events = []

    class Execution:
        @staticmethod
        def finish_cutover(grant_id, authorization_sha256, *, rehearsed):
            events.append((grant_id, authorization_sha256, rehearsed))
            return "failed"

    class Controller:
        @staticmethod
        def _journal(payload):
            events.append(payload)
            return payload

    class Native:
        @staticmethod
        def _sha256(path):
            return module.hashlib.sha256(Path(path).read_bytes()).hexdigest()

    evidence = module._finalize_recovered_claim(
        execution=Execution(),
        controller=Controller(),
        native=Native(),
        database_path=lambda: database,
        grant_id="g" * 32,
        authorization_sha256="a" * 64,
    )

    assert events[0] == ("g" * 32, "a" * 64, False)
    assert evidence["status"] == "failed_grant_finalized"
    assert evidence["grant_id_present"] is True
    assert evidence["database_sha256"] == module.hashlib.sha256(database.read_bytes()).hexdigest()
    assert events[1]["grant_finalization"] == "completed_after_recovery"
