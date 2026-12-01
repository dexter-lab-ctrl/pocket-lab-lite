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
            CREATE TABLE lite_lifecycle_release_execution(grant_id TEXT, state TEXT, revoked_at TEXT);
            INSERT INTO lite_lifecycle_release_execution VALUES ('current', 'cutover_claimed', NULL);
            INSERT INTO lite_lifecycle_release_execution VALUES ('other', 'prepared', NULL);
            CREATE TABLE lite_lifecycle_policy_execution(revoked_at TEXT);
            INSERT INTO lite_lifecycle_policy_execution VALUES (NULL);
        """)
        module._revoke_generation_authority(connection, type("Clock", (), {"_utc": staticmethod(lambda: "now")})(), preserve_grant_id="current")
        current = connection.execute("SELECT state, revoked_at FROM lite_lifecycle_release_execution WHERE grant_id='current'").fetchone()
        other = connection.execute("SELECT state, revoked_at FROM lite_lifecycle_release_execution WHERE grant_id='other'").fetchone()
        epoch = connection.execute("SELECT authority_epoch FROM lite_lifecycle_workspace").fetchone()[0]

    assert current == ("cutover_claimed", None)
    assert other == ("revoked", "now")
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
