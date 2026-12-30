from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil

import pytest
from fastapi import HTTPException

from pocket_lab_test_utils import ensure_runtime_path, isolated_state_dir


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "pocket-lab-final-structure/runtime/api_fastapi/db/schema"


@pytest.fixture()
def approvals_runtime(tmp_path, monkeypatch):
    return _approvals_state(tmp_path, monkeypatch)


def _approvals_state(tmp_path, monkeypatch):
    ensure_runtime_path()
    from api_fastapi import deps
    from api_fastapi.db.connection import begin_immediate, connection, reset_sqlite_path_cache
    from api_fastapi.db.migrations import apply_migrations
    from api_fastapi.db.runtime import SQLITE_READS
    from api_fastapi.services import lite_enterprise_identity, lite_identity_auth

    state = isolated_state_dir(tmp_path)
    monkeypatch.setenv("POCKETLAB_LITE_DB_PATH", str(state / "pocketlab-lite.sqlite3"))
    monkeypatch.setenv("POCKETLAB_STATE_DIR", str(state))
    monkeypatch.setenv("POCKETLAB_IDENTITY_SETUP_TOKEN", "token")
    monkeypatch.setenv("POCKETLAB_IDENTITY_COOKIE_SECURE", "0")
    reset_sqlite_path_cache()
    SQLITE_READS.invalidate()
    deps.core.SETTINGS = deps.core.Settings(state_dir=state)
    apply_migrations()

    owner = lite_identity_auth.setup_owner(
        username="owner", display_name="Owner", password="correct horse battery staple", setup_token="token"
    )
    owner_login = lite_identity_auth.login(username="owner", password="correct horse battery staple")
    owner_auth = lite_identity_auth.authenticate_session_token(owner_login["session_token"])
    lite_enterprise_identity.set_enterprise_enabled(auth_context=owner_auth, enabled=True)

    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    admin_id = "human-p3-admin"
    with connection() as conn:
        with begin_immediate(conn) as tx:
            tx.execute(
                "INSERT INTO human_identities(human_id,username_normalized,display_name,status,auth_version,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                (admin_id, "admin", "Admin", "active", 1, now, now),
            )
            tx.execute(
                "INSERT INTO enterprise_memberships(human_id,role,status,authorization_version,created_at,updated_at,created_by_human_id,updated_by_human_id) VALUES (?,?,?,?,?,?,?,?)",
                (admin_id, "Admin", "active", 1, now, now, owner["human_id"], owner["human_id"]),
            )

    owner_auth = lite_enterprise_identity.enrich_auth_context(
        lite_identity_auth.authenticate_session_token(
            lite_identity_auth.login(username="owner", password="correct horse battery staple")["session_token"]
        )
    )
    admin_auth = {
        "actor": {"type": "human", "identity_id": admin_id, "display_name": "Admin"},
        "session": {"authenticated": True, "assurance": []},
    }
    return state, owner, owner_auth, admin_id, admin_auth


def _insert_approval_required_decision(*, actor_id: str, decision_id: str, target_id: str, revision: str = "revision-p3") -> None:
    from api_fastapi.db.connection import begin_immediate, connection

    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with connection() as conn:
        with begin_immediate(conn) as tx:
            tx.execute(
                "INSERT INTO policy_decisions(occurred_at,decision_id,correlation_id,actor_type,actor_id,action_id,target_type,target_id,target_revision,allow,reason_code,policy_revision,evaluation_ms) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (now, decision_id, decision_id, "human", actor_id, "device.remove", "device", target_id, "assessment", 0, "approval_required", revision, 0.1),
            )


def test_0028_upgrade_is_tested_from_real_schema_27_prefix(tmp_path, monkeypatch):
    ensure_runtime_path()
    from api_fastapi.db.connection import read_connection, reset_sqlite_path_cache
    from api_fastapi.db.migrations import apply_migrations, latest_schema_version, migration_versions

    legacy = tmp_path / "schema-v27"
    legacy.mkdir()
    for source in SCHEMA.glob("*.sql"):
        if int(source.name.split("_", 1)[0]) <= 27:
            shutil.copy2(source, legacy / source.name)

    database = tmp_path / "upgrade.sqlite3"
    monkeypatch.setenv("POCKETLAB_LITE_DB_PATH", str(database))
    monkeypatch.setenv("POCKETLAB_STATE_DIR", str(tmp_path))
    reset_sqlite_path_cache()
    assert apply_migrations(legacy) == migration_versions(legacy)
    applied = apply_migrations()
    assert 28 in applied
    assert applied == [version for version in migration_versions() if version >= 28]
    assert latest_schema_version() == migration_versions()[-1]
    with read_connection() as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"policy_approvals", "policy_temporary_exceptions", "policy_continuation_events"} <= tables


def test_owner_authority_never_creates_independent_removal_approval(approvals_runtime):
    from api_fastapi.services import lite_policy_approvals as approvals

    _, owner, _, _, _ = approvals_runtime
    _insert_approval_required_decision(actor_id=owner["human_id"], decision_id="decision-owner", target_id="node-owner")
    with pytest.raises(approvals.ApprovalError) as blocked:
        approvals.create_from_decision(decision_id="decision-owner", initiating_role="Owner")
    assert blocked.value.reason_code == "owner_approval_policy_inconsistent"
    assert blocked.value.status_code == 503


def test_admin_request_requires_independent_step_up_and_is_single_use(approvals_runtime):
    from api_fastapi.services import lite_policy_approvals as approvals

    _, _, owner_auth, admin_id, admin_auth = approvals_runtime
    _insert_approval_required_decision(actor_id=admin_id, decision_id="decision-admin", target_id="node-1")
    created = approvals.create_from_decision(decision_id="decision-admin", initiating_role="Admin")
    approval_id = created["approval"]["approval_id"]
    assert created["approval"]["status"] == "pending"

    with pytest.raises(approvals.ApprovalError) as self_approval:
        approvals.transition(auth_context=admin_auth, approval_id=approval_id, action="approve")
    assert self_approval.value.reason_code == "approval_self_forbidden"

    with pytest.raises(approvals.ApprovalError) as no_step_up:
        approvals.transition(auth_context=owner_auth, approval_id=approval_id, action="approve")
    assert no_step_up.value.reason_code == "approval_step_up_required"

    owner_auth["session"]["assurance"] = [{
        "purpose": approvals.APPROVAL_PURPOSES["device.remove"],
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
    }]
    approved = approvals.transition(auth_context=owner_auth, approval_id=approval_id, action="approve")
    assert approved["approval"]["status"] == "approved"
    assert admin_id not in str(approved["approval"])

    assert approvals.matching_approved(
        initiating_human_id=admin_id,
        action_id="device.remove",
        target_type="device",
        target_id="node-1",
        target_revision="assessment",
        policy_revision="revision-p3",
    ) == approval_id
    consumed = approvals.consume_matching(
        auth_context=admin_auth,
        approval_id=approval_id,
        action_id="device.remove",
        target_type="device",
        target_id="node-1",
        target_revision="assessment",
        policy_revision="revision-p3",
    )
    assert consumed["consumed"] is True
    with pytest.raises(approvals.ApprovalError) as replay:
        approvals.consume_matching(
            auth_context=admin_auth,
            approval_id=approval_id,
            action_id="device.remove",
            target_type="device",
            target_id="node-1",
            target_revision="assessment",
            policy_revision="revision-p3",
        )
    assert replay.value.reason_code == "approval_continuation_unavailable"


@pytest.mark.parametrize("role", ["Admin", "Operator"])
def test_delegated_enterprise_initiators_receive_approval_required(approvals_runtime, monkeypatch, role):
    from api_fastapi.db.connection import begin_immediate, connection
    from api_fastapi.services import lite_enterprise_identity, lite_policy_opa

    _, _, _, admin_id, admin_auth = approvals_runtime
    with connection() as conn:
        with begin_immediate(conn) as tx:
            tx.execute("UPDATE enterprise_memberships SET role=? WHERE human_id=?", (role, admin_id))
    auth = lite_enterprise_identity.enrich_auth_context(admin_auth)

    monkeypatch.setattr(lite_policy_opa, "_require_loopback_opa", lambda: None)
    monkeypatch.setattr(lite_policy_opa, "_policy_consistency", lambda: (True, "", "revision-p3"))
    monkeypatch.setattr(lite_policy_opa, "_safe_revision", lambda: "revision-p3")
    monkeypatch.setattr(
        lite_policy_opa,
        "_http_json",
        lambda *_args, **_kwargs: (
            200,
            {"result": {
                "allow": False,
                "reason_code": "approval_required",
                "constraints": [],
                "requirements": {
                    "required_approver_roles": ["Owner", "Admin"],
                    "required_assurance": "policy.approval.device.remove",
                    "approval_lifetime_seconds": 900,
                },
            }},
        ),
    )
    with pytest.raises(lite_policy_opa.PolicyDecisionError) as blocked:
        lite_policy_opa.evaluate_authorization(
            auth_context=auth,
            action_id="device.remove",
            target_type="device",
            target_id=f"node-{role}",
            target_revision="assessment",
            target={"confirmed": True, "revision_validated": True, "protected_server_host": False},
        )
    assert blocked.value.reason_code == "approval_required"
    assert blocked.value.decision["approval"]["initiating_role"] == role


def test_owner_faulty_opa_approval_result_fails_closed_as_policy_inconsistency(approvals_runtime, monkeypatch):
    from api_fastapi.services import lite_policy_opa

    _, _, owner_auth, _, _ = approvals_runtime
    monkeypatch.setattr(lite_policy_opa, "_require_loopback_opa", lambda: None)
    monkeypatch.setattr(lite_policy_opa, "_policy_consistency", lambda: (True, "", "revision-p3"))
    monkeypatch.setattr(lite_policy_opa, "_safe_revision", lambda: "revision-p3")
    monkeypatch.setattr(
        lite_policy_opa,
        "_http_json",
        lambda *_args, **_kwargs: (200, {"result": {"allow": False, "reason_code": "approval_required", "constraints": ["independent_approval"]}}),
    )
    with pytest.raises(lite_policy_opa.PolicyDecisionError) as blocked:
        lite_policy_opa.evaluate_authorization(
            auth_context=owner_auth,
            action_id="device.remove",
            target_type="device",
            target_id="node-owner",
            target_revision="assessment",
            target={"confirmed": True, "revision_validated": True, "protected_server_host": False},
        )
    assert blocked.value.reason_code == "owner_approval_policy_inconsistent"


def test_concurrent_consumption_is_single_use(approvals_runtime):
    from api_fastapi.services import lite_policy_approvals as approvals

    _, _, owner_auth, admin_id, admin_auth = approvals_runtime
    _insert_approval_required_decision(actor_id=admin_id, decision_id="decision-race", target_id="node-race")
    approval_id = approvals.create_from_decision(decision_id="decision-race", initiating_role="Admin")["approval"]["approval_id"]
    owner_auth["session"]["assurance"] = [{
        "purpose": approvals.APPROVAL_PURPOSES["device.remove"],
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
    }]
    approvals.transition(auth_context=owner_auth, approval_id=approval_id, action="approve")

    def consume():
        try:
            return approvals.consume_matching(
                auth_context=admin_auth,
                approval_id=approval_id,
                action_id="device.remove",
                target_type="device",
                target_id="node-race",
                target_revision="assessment",
                policy_revision="revision-p3",
            )["consumed"]
        except approvals.ApprovalError:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: consume(), range(2)))
    assert results.count(True) == 1
    assert results.count(False) == 1


def test_app_remove_approval_is_exact_app_action_revision_and_single_use(approvals_runtime):
    from api_fastapi.db.connection import begin_immediate, connection
    from api_fastapi.services import lite_policy_approvals as approvals

    _, _, owner_auth, admin_id, admin_auth = approvals_runtime
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with connection() as conn:
        with begin_immediate(conn) as tx:
            tx.execute(
                "INSERT INTO policy_decisions(occurred_at,decision_id,correlation_id,actor_type,actor_id,action_id,target_type,target_id,target_revision,allow,reason_code,policy_revision,evaluation_ms) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    now,
                    "decision-app-remove",
                    "corr-app-remove",
                    "human",
                    admin_id,
                    "app.remove",
                    "app",
                    "photoprism",
                    "contract-app-a",
                    0,
                    "approval_required",
                    "revision-p3",
                    0.1,
                ),
            )

    created = approvals.create_from_decision(
        decision_id="decision-app-remove",
        initiating_role="Admin",
        authorization_version=1,
        request_fingerprint="contract-app-a",
    )
    approval_id = created["approval"]["approval_id"]
    assert created["approval"]["target_type"] == "app"
    assert created["approval"]["target_id"] == "photoprism"
    assert created["approval"]["required_assurance"] == "policy.approval.app.remove"

    owner_auth["session"]["assurance"] = [{
        "purpose": "policy.approval.app.remove",
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
    }]
    approvals.transition(auth_context=owner_auth, approval_id=approval_id, action="approve")

    assert approvals.matching_approved(
        initiating_human_id=admin_id,
        action_id="app.remove",
        target_type="app",
        target_id="other-app",
        target_revision="contract-app-a",
        policy_revision="revision-p3",
        authorization_version=1,
        request_fingerprint="contract-app-a",
    ) is None
    assert approvals.matching_approved(
        initiating_human_id=admin_id,
        action_id="app.remove",
        target_type="app",
        target_id="photoprism",
        target_revision="contract-app-b",
        policy_revision="revision-p3",
        authorization_version=1,
        request_fingerprint="contract-app-b",
    ) is None

    assert approvals.matching_approved(
        initiating_human_id=admin_id,
        action_id="app.remove",
        target_type="app",
        target_id="photoprism",
        target_revision="contract-app-a",
        policy_revision="revision-p3",
        authorization_version=1,
        request_fingerprint="contract-app-a",
    ) == approval_id

    consumed = approvals.consume_matching(
        auth_context=admin_auth,
        approval_id=approval_id,
        action_id="app.remove",
        target_type="app",
        target_id="photoprism",
        target_revision="contract-app-a",
        policy_revision="revision-p3",
        request_fingerprint="contract-app-a",
    )
    assert consumed["consumed"] is True

    with pytest.raises(approvals.ApprovalError) as replay:
        approvals.consume_matching(
            auth_context=admin_auth,
            approval_id=approval_id,
            action_id="app.remove",
            target_type="app",
            target_id="photoprism",
            target_revision="contract-app-a",
            policy_revision="revision-p3",
            request_fingerprint="contract-app-a",
        )
    assert replay.value.reason_code == "approval_continuation_unavailable"


def test_temporary_app_exception_is_exact_action_app_device_capability_and_revision(approvals_runtime, monkeypatch):
    from api_fastapi.services import lite_app_governance, lite_policy_approvals as approvals

    _, _, owner_auth, admin_id, _ = approvals_runtime
    monkeypatch.setattr(
        lite_app_governance,
        "resource_contract",
        lambda *_args, **_kwargs: {
            "required_capability": "install",
            "contract_revision": "contract-install-a",
        },
    )
    monkeypatch.setattr(approvals, "_active_revision", lambda: "revision-p3")

    created = approvals.create_exception(
        auth_context=owner_auth,
        app_id="photoprism",
        action_id="app.install",
        device_id="pocket-lab-lite-server",
        human_id=admin_id,
        reason="Temporary installation window",
        duration_minutes=15,
    )
    exception_id = created["exception"]["exception_id"]

    assert approvals.matching_exception(
        human_id=admin_id,
        action_id="app.install",
        app_id="photoprism",
        device_id="pocket-lab-lite-server",
        required_capability="install",
        target_revision="contract-install-a",
        policy_revision="revision-p3",
    ) == exception_id

    assert approvals.matching_exception(
        human_id=admin_id,
        action_id="app.install",
        app_id="photoprism",
        device_id="different-device",
        required_capability="install",
        target_revision="contract-install-a",
        policy_revision="revision-p3",
    ) is None
    assert approvals.matching_exception(
        human_id=admin_id,
        action_id="app.install",
        app_id="photoprism",
        device_id="pocket-lab-lite-server",
        required_capability="install",
        target_revision="contract-install-b",
        policy_revision="revision-p3",
    ) is None
    assert approvals.matching_exception(
        human_id=admin_id,
        action_id="app.install",
        app_id="photoprism",
        device_id="pocket-lab-lite-server",
        required_capability="install",
        target_revision="contract-install-a",
        policy_revision="stale-revision",
    ) is None

    with pytest.raises(HTTPException):
        approvals.matching_exception(
            human_id=admin_id,
            action_id="app.install",
            app_id="unknown-app",
            device_id="pocket-lab-lite-server",
            required_capability="install",
            target_revision="contract-install-a",
            policy_revision="revision-p3",
        )


def test_advanced_operator_object_scope(product_case):
    from api_fastapi.db.connection import begin_immediate, connection, read_connection
    from api_fastapi.services import lite_identity_auth as identity, lite_policy_approvals as approvals

    with product_case("authorization-resource-boundary") as case:
        _, owner, _, _, _ = _approvals_state(case.root, case.patch)
        actors = []
        for actor in ("operator-left", "operator-right"):
            now = approvals._iso()
            with connection() as conn, begin_immediate(conn) as tx:
                tx.execute("""INSERT INTO human_identities(human_id,username_normalized,display_name,status,
                            auth_version,created_at,updated_at) VALUES (?,?,?,'active',1,?,?)""",
                           (actor, actor, actor, now, now))
                tx.execute("""INSERT INTO enterprise_memberships(human_id,role,status,authorization_version,
                            created_at,updated_at,created_by_human_id,updated_by_human_id)
                            VALUES (?,'Operator','active',1,?,?,?,?)""",
                           (actor, now, now, owner["human_id"], owner["human_id"]))
                session = identity._insert_session(tx, human={"human_id": actor, "auth_version": 1},
                                                   method="password")
            auth = identity.authenticate_session_token(session["session_token"])
            assert auth and auth["actor"]["identity_id"] == actor
            _insert_approval_required_decision(actor_id=actor, decision_id=actor, target_id="node-" + actor)
            obj = approvals.create_from_decision(decision_id=actor, initiating_role="Operator")["approval"]
            actors.append((auth, obj["approval_id"]))

        def state():
            with read_connection() as conn:
                return [list(row) for row in conn.execute(
                    """SELECT a.approval_id,a.status,a.target_id,e.actor_human_id,e.event_type
                       FROM policy_approvals a JOIN policy_continuation_events e ON e.subject_id=a.approval_id
                       WHERE a.approval_id IN (?,?) ORDER BY a.approval_id,e.event_id""",
                    (actors[0][1], actors[1][1]))]

        before = state()
        assert len(before) == 2
        for auth, key in actors:
            result = approvals.read_approval(auth_context=auth, approval_id=key)
            assert result["approval"]["status"] == "pending"
            actor = auth["actor"]["identity_id"]
            assert [key, "pending", "node-" + actor, actor, "approval.requested"] in before
            assert result["approval"]["target_id"] == "node-" + actor
        case.positive(actors[0][1], before, state())
        with pytest.raises(approvals.ApprovalError) as denied:
            approvals.read_approval(auth_context=actors[1][0], approval_id=actors[0][1])
        assert denied.value.status_code == 403
        case.refused(denied.value.reason_code, state())


def test_advanced_exception_expiry(product_case):
    from api_fastapi.db.connection import read_connection
    from api_fastapi.services import lite_app_governance, lite_policy_approvals as approvals

    with product_case("temporary-exception-scope-bypass") as case:
        _, _, issuer, actor, _ = _approvals_state(case.root, case.patch)
        now = datetime.now(timezone.utc).replace(microsecond=0)
        case.patch.setattr(approvals, "_now", lambda: now)
        case.patch.setattr(approvals, "_active_revision", lambda: "revision-p3")
        case.patch.setattr(lite_app_governance, "resource_contract", lambda *a, **kw: {
            "required_capability": "install", "contract_revision": "contract-install-a"})
        target = dict(human_id=actor, action_id="app.install", app_id="photoprism",
                      device_id="pocket-lab-lite-server")
        key = approvals.create_exception(auth_context=issuer, **target, reason="Fixture scope",
                                         duration_minutes=15)["exception"]["exception_id"]
        scope = dict(target, required_capability="install", target_revision="contract-install-a",
                     policy_revision="revision-p3")

        def state():
            with read_connection() as conn:
                return [list(row) for row in conn.execute(
                    "SELECT exception_id,status,policy_revision,expires_at FROM policy_temporary_exceptions "
                    "WHERE human_id=? ORDER BY exception_id", (actor,))]

        before = state()
        assert len(before) == 1 and before[0][:3] == [key, "active", "revision-p3"]
        assert approvals.matching_exception(**scope) == key
        case.positive(key, before, state())
        for field in ("human_id", "device_id", "required_capability", "target_revision", "policy_revision"):
            assert approvals.matching_exception(**dict(scope, **{field: "foreign"})) is None
        now += timedelta(minutes=15)
        assert approvals.matching_exception(**scope) is None
        case.refused("expired", state())


def test_advanced_fixture_refuses_uncertain_custody(tmp_path, monkeypatch, product_storage):
    import pocket_lab_test_utils as utilities

    foreign = tmp_path / "foreign"
    foreign.mkdir()
    marker = foreign / "retained"
    marker.write_text("untouched")
    outcome = {"cleanup": "UNKNOWN"}

    def unavailable(*args):
        raise RuntimeError("fixture_prepare_unavailable")

    with monkeypatch.context() as fault:
        fault.setattr(utilities, "prepare_sqlite_test_database", unavailable)
        with pytest.raises(RuntimeError, match="fixture_prepare_unavailable"):
            with product_storage(outcome):
                pytest.fail("preparation must be mandatory")
    assert outcome["cleanup"] == "UNKNOWN"
    with pytest.raises(RuntimeError, match="product_fixture_ownership_changed"):
        with product_storage(outcome) as (private, patch):
            patch.setenv("POCKETLAB_LITE_DB_PATH", str(marker))
    assert private.exists() and outcome["cleanup"] == "UNKNOWN" and marker.read_text() == "untouched"
    with pytest.raises(InterruptedError):
        with product_storage(outcome) as (owned, _):
            raise InterruptedError("local fixture stop")
    assert outcome["cleanup"] == "PASS" and not owned.exists() and private.exists()
