from __future__ import annotations

"""Backend-suite isolation for process-global runtime state.

Production database replacement deliberately preserves projection registrations.
That is correct for restore/recovery, but a pytest process repeatedly swaps unrelated
temporary databases while importing process-global schedulers, SQLite path caches,
and release runtime locks. Selected suites therefore receive process-equivalent
isolation without changing production ownership or recovery contracts.
"""

import os
import sys
from pathlib import Path

import pytest


_SCHEDULER_ISOLATED_MODULES = {
    "test_lite_command_attention_audit_idempotency.py",
    "test_lite_command_lifecycle_reconciliation.py",
    "test_lite_control_plane_sqlite_p3.py",
    "test_lite_devices_durable_enrollment.py",
    "test_lite_dispatch_admission_logging.py",
    "test_lite_e1_e3_e4_transactional_prepared_scheduler.py",
    "test_lite_idle_efficiency_runtime.py",
    "test_lite_phase3a_apps_recovery_semantic_revisions.py",
    "test_lite_revision_sync_n4_n5.py",
    "test_lite_security_advanced_optimization.py",
}

_RELEASE_ISOLATED_MODULES = {
    "test_lite_native_release.py",
    "test_release_process_isolation.py",
}

# Release subprocesses inherit the parent environment by design. Backend tests
# exercise many failpoints and resource limits, so release suites must start from
# a clean release-specific environment instead of carrying settings from an
# earlier test into a new child process. Keep ordinary host variables intact.
_RELEASE_ENVIRONMENT_PREFIXES = (
    "POCKETLAB_RELEASE_",
    "POCKETLAB_LITE_RELEASE_",
)
_RELEASE_ENVIRONMENT_KEYS = {
    "POCKETLAB_GITHUB_RELEASES_API",
    "POCKETLAB_AUTO_RELEASE_APPLY",
    "POCKETLAB_RELEASE_TAG",
    "POCKETLAB_LITE_SOURCE_COMMIT",
    "POCKETLAB_LITE_VERIFIED_ORIGIN",
    "POCKETLAB_LITE_PWA_CURRENT_LINK",
    "POCKETLAB_LITE_PWA_RELEASES_DIR",
    "POCKET_LAB_PWA_DIR",
    "PWA_DIR",
    "POCKETLAB_CADDYFILE",
    "POCKET_LAB_CADDYFILE",
    "CADDYFILE",
}


def _freshen_projection_scheduler() -> None:
    module = sys.modules.get("api_fastapi.services.projection_scheduler")
    if module is None:
        return
    scheduler = getattr(module, "PROJECTION_SCHEDULER", None)
    if scheduler is None:
        return

    try:
        scheduler.quiesce_for_database_switch(timeout_seconds=2.0)
    except Exception:
        pass
    try:
        scheduler.shutdown(drain_seconds=2.0)
    except Exception:
        pass

    condition = getattr(scheduler, "_condition", None)
    if condition is None:
        return
    with condition:
        scheduler._states.clear()
        scheduler._jobs.clear()
        scheduler._heap.clear()
        scheduler._active_futures.clear()
        scheduler._sequence = 0
        scheduler._dispatcher = None
        scheduler._critical_executor = None
        scheduler._recovery_executor = None
        scheduler._io_executor = None
        scheduler._cpu_executor = None
        scheduler._accepting = False
        scheduler._shutdown = False
        scheduler._startup_complete = False
        scheduler._event_signal_count = 0
        scheduler._signal_schema_ready = False
        scheduler._dispatcher_started_at = ""
        scheduler._last_dispatch_at = ""
        scheduler._last_dispatch_error_type = ""
        scheduler._dispatcher_restart_count = 0
        scheduler._dispatch_count = 0
        scheduler._future_head_skip_count = 0
        condition.notify_all()


def _freshen_release_runtime_state() -> None:
    try:
        from api_fastapi.db.connection import reset_sqlite_path_cache
        from api_fastapi.db.runtime import SQLITE_READS

        reset_sqlite_path_cache()
        SQLITE_READS.invalidate()
    except Exception:
        pass
    module = sys.modules.get("api_fastapi.services.release_runtime")
    if module is not None:
        module._OPERATION_LOCK = None
        process_lock = getattr(module, "_PROCESS_LOCK", None)
        process_state = getattr(module, "_PROCESS_STATE", None)
        if process_lock is not None and isinstance(process_state, dict):
            with process_lock:
                process_state.update(
                    {
                        "process_alive": False,
                        "process_pid": 0,
                        "active_operation": "",
                        "started_at": "",
                        "last_completed_at": "",
                        "last_error_type": "",
                        "last_error_at": "",
                    }
                )


def _clear_release_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in tuple(os.environ):
        if key in _RELEASE_ENVIRONMENT_KEYS or key.startswith(_RELEASE_ENVIRONMENT_PREFIXES):
            monkeypatch.delenv(key, raising=False)


@pytest.fixture(autouse=True)
def isolate_process_global_projection_scheduler(request, monkeypatch):
    filename = Path(str(request.node.fspath)).name
    if filename not in _SCHEDULER_ISOLATED_MODULES:
        yield
        return

    # Scheduler unit/contract suites model one local execution owner. Production
    # API/worker role separation remains tested elsewhere; without an explicit
    # role here a full-suite process can inherit ownership context from earlier
    # runtime tests and persist dirty signals instead of executing their local
    # ProjectionScheduler instances.
    monkeypatch.setenv("POCKETLAB_PROCESS_ROLE", "test")
    monkeypatch.setenv("POCKETLAB_PROJECTION_EXECUTION_OWNER", "test")

    _freshen_projection_scheduler()
    yield
    _freshen_projection_scheduler()


@pytest.fixture(autouse=True)
def isolate_release_runtime_process_state(request, tmp_path, monkeypatch):
    filename = Path(str(request.node.fspath)).name
    if filename not in _RELEASE_ISOLATED_MODULES:
        yield
        return

    # A developer shell or an earlier runtime/failpoint test may carry release
    # source, retention, timeout, resource-limit, PWA or Caddy settings. The
    # bounded child intentionally inherits os.environ, so clear the entire
    # release-specific namespace before each release contract test rather than a
    # hand-picked subset that can drift as new controls are added.
    _clear_release_environment(monkeypatch)

    # Some release tests exercise defaults without calling their per-test runtime
    # initializer. Give those tests a real, isolated SQLite database so a path
    # cached by an earlier temporary runtime can never leak into them.
    state = tmp_path / "release-isolation" / "state"
    database = state / "pocketlab-lite.sqlite3"
    monkeypatch.setenv("POCKETLAB_STATE_DIR", str(state))
    monkeypatch.setenv("POCKETLAB_LITE_DB_PATH", str(database))
    _freshen_release_runtime_state()
    try:
        from api_fastapi.db.migrations import apply_migrations

        apply_migrations()
    except Exception:
        # Individual tests that intentionally exercise initialization failure
        # still own their own setup; isolation must not mask their exception.
        pass

    # Admission pressure is separately owned by production/runtime coverage.
    # These subprocess tests prove release contracts, not the host machine's
    # transient memory pressure after hundreds of tests have already run.
    try:
        from api_fastapi.services import release_runtime

        monkeypatch.setattr(release_runtime, "release_admission_reason", lambda: "")
    except Exception:
        pass

    yield
    _freshen_release_runtime_state()


@pytest.fixture
def product_storage(tmp_path, monkeypatch):
    """Create only pytest scratch. Preserve an uncertain database for its owner."""
    from contextlib import contextmanager
    import tempfile
    import shutil
    from pocket_lab_test_utils import ensure_runtime_path

    ensure_runtime_path()
    from api_fastapi import deps
    from api_fastapi.db.connection import reset_sqlite_path_cache
    from api_fastapi.db.runtime import SQLITE_READS

    @contextmanager
    def owned(disposition=None):
        from pocket_lab_test_utils import prepare_sqlite_test_database
        private = Path(tempfile.mkdtemp(dir=tmp_path, prefix="advanced-"))
        original = private.stat()
        database = private / "state" / "pocketlab-lite.sqlite3"
        try:
            with monkeypatch.context() as patch:
                patch.setattr(deps.core, "SETTINGS", deps.core.SETTINGS)
                patch.setenv("POCKETLAB_DEV_STATE_DIR", str(database.parent))
                patch.setenv("POCKETLAB_TEST_AUTH_BYPASS", "0")
                patch.setenv("POCKETLAB_API_TOKEN", "")
                prepare_sqlite_test_database(database, patch)
                state = database.parent.stat()

                def require_owned():
                    if (private.is_symlink() or not os.path.samestat(original, private.stat())
                            or database.parent.is_symlink() or database.is_symlink()
                            or not os.path.samestat(state, database.parent.stat())
                            or os.environ.get("POCKETLAB_LITE_DB_PATH") != str(database)
                            or os.environ.get("POCKETLAB_STATE_DIR") != str(database.parent)):
                        raise RuntimeError("product_fixture_ownership_changed")

                try:
                    yield private, patch
                finally:
                    require_owned()
                    prepare_sqlite_test_database(database, patch)
                    require_owned()
                    shutil.rmtree(private)
                    if os.path.lexists(private):
                        raise RuntimeError("product_fixture_cleanup_incomplete")
                    if disposition is not None:
                        disposition["cleanup"] = "PASS"
        finally:
            reset_sqlite_path_cache()
            SQLITE_READS.invalidate()

    return owned


@pytest.fixture
def product_case(request, product_storage, monkeypatch, record_property):
    """Only private, bounded projections become JUnit properties."""
    from contextlib import contextmanager
    from types import SimpleNamespace
    from uuid import uuid4

    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root / "scripts/dev/lite"))
    from assurance_remote_cases import OBSERVATIONS, product_definition, product_link
    from assurance_source import canonical, digest, workspace
    from assurance_trace import Scope, capture, observe, snapshot

    @contextmanager
    def open_case(name):
        link = product_link(name)
        assert link and root / link["path"] == request.node.path
        assert request.node.originalname == link["symbol"]
        source = workspace(root)
        definition = product_definition(root, name)
        run = uuid4().hex[:24]
        binding = digest([name, definition, run])
        scope = Scope(run, binding, 1, "fixture", "fixture", source["candidate_commit"],
                      source["candidate_tree"], digest([binding, definition]))
        proof = dict(version=1, scenario=name, scope=vars(scope), definition=definition,
                     clean=source["workspace_state"] == "CLEAN" and source["checkout"] == "MATCH",
                     resource=None, baseline=None, positive=None, before=None, control=None,
                     after=None, terminal="INTERRUPTED", cleanup="UNKNOWN", trace=None)
        reason, effect = OBSERVATIONS[name]

        def positive(resource, initial, accepted):
            assert proof["positive"] is None and resource and initial is not None and accepted is not None
            proof.update(resource=digest([run, resource]), baseline=digest(initial), before=digest(accepted))
            assert (proof["baseline"] != proof["before"]) == (effect == "one_effect")
            proof["positive"] = True

        def refused(code, state):
            assert proof["positive"] and proof["control"] is None and state is not None
            proof.update(after=digest(state))
            assert code == reason and proof["before"] == proof["after"]
            proof["control"] = code

        with capture(scope, ("runner", "assertion", "cleanup")):
            observe(scope, "runner", case=binding)
            try:
                with product_storage(proof) as (private, patch):
                    yield SimpleNamespace(root=private, patch=patch, positive=positive, refused=refused)
                    assert proof["control"] == reason
                    proof["terminal"] = "PASS"
            except Exception:
                if proof["terminal"] != "PASS":
                    proof["terminal"] = "FAIL"
                raise
            finally:
                observe(scope, "assertion", proof["terminal"], case=binding, expected=proof["before"],
                        observed=proof["after"])
                observe(scope, "cleanup", proof["cleanup"], case=binding)
                timeline = snapshot(interrupted=proof["terminal"] == "INTERRUPTED")
                proof["trace"] = timeline
                record_property("pocketlab.product", canonical(dict(proof, receipt=digest(proof))).decode())

    return open_case
