"""Bounded source contracts for the autonomous P5 qualification seam."""
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
LITE = ROOT / "scripts/dev/lite"
sys.path.insert(0, str(LITE))

import dev_storage_policy as p
import dev_storage_p5_qualification_runner as lane_runner
import qualification_p5_authorization as auth

_spec = importlib.util.spec_from_file_location(
    "p5_qualification_runner", LITE / "run-p5-qualification.py")
runner = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(runner)


def _context(tmp_path):
    source = {
        "repository": "https://github.com/dexter-lab-ctrl/pocket-lab-lite",
        "branch": "feat/dev-storage-p5-automated-maintenance",
        "commit": "a" * 40,
        "tree": "b" * 40,
        "dirty": False,
    }
    qli = {
        "workspace": "c" * 64,
        "source_head": source["commit"],
        "source_tree": source["tree"],
        "executor_uid": 1000,
        "evidence_root": str(tmp_path / "evidence"),
        "anchor": {"sequence": 1, "checkpoint_digest": "d" * 64},
    }
    qtc_policy = {
        "policy_revision": "p5-policy-v1",
        "authority_epoch": "p5-authority-v1",
        "delegation_revision": "p5-delegation-v1",
    }
    return {"root": tmp_path, "source": source, "qli_policy": qli,
            "qli_digest": "e" * 64, "qtc_policy": qtc_policy,
            "qtc_digest": "f" * 64, "bundle": {"approval_digest": "1" * 64}}


def test_p5_authorization_binds_fixed_scope_and_all_lanes(tmp_path):
    context = _context(tmp_path)
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    value = auth._base_binding(context, "2" * 32, "3" * 64, "4" * 64,
                               expires_at=expires)
    assert value["scope"] == "p5-development-storage-framework"
    assert value["lanes"] == list(auth.P5_LANES)
    assert value["production_access"] is False
    assert value["qualification_execution"] == "not_started"
    auth._validate_base(value, context, candidate_digest="3" * 64,
                        containment_digest="4" * 64)


def test_p5_authorization_rejects_changed_source_or_lane(tmp_path):
    context = _context(tmp_path)
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    value = auth._base_binding(context, "2" * 32, "3" * 64, "4" * 64,
                               expires_at=expires)
    changed = {**value, "source_tree": "9" * 40}
    with pytest.raises(auth.P5AuthorizationError, match="P5_AUTHORIZATION_BINDING_INVALID"):
        auth._validate_base(changed, context, candidate_digest="3" * 64,
                            containment_digest="4" * 64)
    changed = {**value, "lanes": ["policy"]}
    with pytest.raises(auth.P5AuthorizationError, match="P5_AUTHORIZATION_BINDING_INVALID"):
        auth._validate_base(changed, context, candidate_digest="3" * 64,
                            containment_digest="4" * 64)


def test_upgrade_transition_falls_back_to_executor_readable_completion_proof(
    tmp_path, monkeypatch
):
    context = _context(tmp_path)
    state_path = tmp_path / "qtc-upgrade-state.json"
    state_path.write_bytes(b"{}")
    real_lstat = Path.lstat

    def fake_lstat(path):
        if path == state_path:
            observed = real_lstat(path)
            return SimpleNamespace(st_mode=observed.st_mode, st_uid=0,
                                   st_nlink=observed.st_nlink, st_size=observed.st_size)
        return real_lstat(path)

    monkeypatch.setattr(auth, "UPGRADE_STATE_PATH", state_path)
    monkeypatch.setattr(Path, "lstat", fake_lstat)
    monkeypatch.setattr(auth.os, "access", lambda _path, _mode: False)
    monkeypatch.setattr(
        auth, "_completed_enrollment_transition_matches", lambda _context: True)
    assert auth._upgrade_transition_matches(context) is True


def test_completed_enrollment_transition_requires_matching_upgrade_policy_prefix(
    tmp_path, monkeypatch
):
    context = _context(tmp_path)
    state_path = tmp_path / "enrollment-state.json"
    phases = {
        f"0{i}_{name}": {"status": "REUSED"}
        for i, name in ((1, "trust"), (2, "qli_policy"), (3, "containment"),
                        (4, "identities"), (5, "custody"), (6, "delegation"),
                        (7, "readiness"))
    }
    phases["07_readiness"] = {"status": "READY"}
    state = {
        "schema_version": "pocketlab-lite.qtc-enrollment/v1",
        "status": "ENROLLED",
        "plan_id": "1" * 64,
        "policy_revision": "qtc-enrolled-" + "1" * 16,
        "production_access": False,
        "qualification_execution": "not_started",
        "reason_codes": [],
        "phases": phases,
    }
    state_path.write_bytes(p.canonical(state) + b"\n")
    real_lstat = Path.lstat

    def fake_lstat(path):
        if path == state_path:
            observed = real_lstat(path)
            return SimpleNamespace(st_mode=observed.st_mode, st_uid=0,
                                   st_nlink=observed.st_nlink, st_size=observed.st_size)
        return real_lstat(path)

    monkeypatch.setattr(auth, "ENROLLMENT_STATE_PATH", state_path)
    monkeypatch.setattr(Path, "lstat", fake_lstat)
    monkeypatch.setattr(auth.os, "access", lambda _path, _mode: True)
    context["qli_policy"]["policy_revision"] = "qli-upgrade-" + "1" * 16
    context["qtc_policy"]["policy_revision"] = "qtc-enrolled-" + "1" * 16
    assert auth._completed_enrollment_transition_matches(context) is True
    context["qli_policy"]["policy_revision"] = "qli-enrolled-" + "1" * 16
    assert auth._completed_enrollment_transition_matches(context) is False


def test_historical_authorization_uses_contract_schema_names(tmp_path, monkeypatch):
    context = _context(tmp_path)
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace(
        "+00:00", "Z")
    preparation = auth._base_binding(context, "2" * 32, "3" * 64, "4" * 64,
                                     expires_at=expires)
    preparation["schema_version"] = auth.PREPARATION_VERSION
    preparation["authorization_id"] = preparation["run_id"]
    preparation["preparation_digest"] = auth._preparation_digest(preparation)
    authorization = {
        **preparation,
        "schema_version": auth.VERSION,
        "status": "OWNER_APPROVED",
        "owner_key_id": auth.OWNER_KEY_ID,
        "owner_public_key": auth._owner_pin(),
        "approved_at": preparation["prepared_at"],
        "signature": "s" * 86,
    }
    seen = []
    monkeypatch.setattr(
        auth, "_validate_schema", lambda name, _value, _code: seen.append(name))
    monkeypatch.setattr(auth.qtc, "_verify_signature", lambda *_args, **_kwargs: None)
    auth._validate_historical_authorization(preparation, authorization)
    assert seen == [auth.PREPARATION_SCHEMA, auth.AUTHORIZATION_SCHEMA]


def test_retire_failed_run_uses_protected_enrollment_completion_readback(
    tmp_path, monkeypatch
):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    run_id = "a" * 32
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace(
        "+00:00", "Z")
    preparation = auth._base_binding(context, run_id, "b" * 64, "c" * 64,
                                     expires_at=expires)
    preparation["schema_version"] = auth.PREPARATION_VERSION
    preparation["preparation_digest"] = auth._preparation_digest(preparation)
    owner_public_key = "9" * 64
    authorization = {
        **preparation,
        "schema_version": auth.VERSION,
        "status": "OWNER_APPROVED",
        "owner_key_id": auth.OWNER_KEY_ID,
        "owner_public_key": owner_public_key,
        "approved_at": preparation["prepared_at"],
        "signature": "s" * 86,
    }
    paths["preparation"].write_bytes(p.canonical(preparation) + b"\n")
    paths["authorization"].write_bytes(p.canonical(authorization) + b"\n")
    run_dir = paths["runs"] / run_id
    run_dir.mkdir(mode=0o700)
    (run_dir / "run-state.json").write_bytes(p.canonical({"status": "FAILED"}) + b"\n")
    for item in (paths["preparation"], paths["authorization"], run_dir / "run-state.json"):
        item.chmod(0o600)

    upgrade_state = tmp_path / "qtc-upgrade-state.json"
    upgrade_state.write_bytes(b"{}")
    enrollment_state = tmp_path / "enrollment-state.json"
    plan_id = "1" * 64
    phases = {
        f"0{i}_{name}": {"status": "REUSED"}
        for i, name in ((1, "trust"), (2, "qli_policy"), (3, "containment"),
                        (4, "identities"), (5, "custody"), (6, "delegation"),
                        (7, "readiness"))
    }
    phases["07_readiness"] = {"status": "READY"}
    enrollment_state.write_bytes(p.canonical({
        "schema_version": "pocketlab-lite.qtc-enrollment/v1",
        "status": "ENROLLED", "plan_id": plan_id,
        "policy_revision": "qtc-enrolled-" + plan_id[:16],
        "production_access": False, "qualification_execution": "not_started",
        "reason_codes": [], "phases": phases,
    }) + b"\n")
    context["qli_policy"]["policy_revision"] = "qli-upgrade-" + plan_id[:16]
    context["qtc_policy"]["policy_revision"] = "qtc-enrolled-" + plan_id[:16]

    real_lstat = Path.lstat

    def fake_lstat(path):
        if path in {upgrade_state, enrollment_state}:
            observed = real_lstat(path)
            return SimpleNamespace(st_mode=observed.st_mode, st_uid=0,
                                   st_nlink=observed.st_nlink, st_size=observed.st_size)
        return real_lstat(path)

    monkeypatch.setattr(auth, "UPGRADE_STATE_PATH", upgrade_state)
    monkeypatch.setattr(auth, "ENROLLMENT_STATE_PATH", enrollment_state)
    monkeypatch.setattr(Path, "lstat", fake_lstat)
    monkeypatch.setattr(
        auth.os, "access", lambda path, _mode: path != upgrade_state)
    monkeypatch.setattr(auth, "_owner_pin", lambda: owner_public_key)
    monkeypatch.setattr(auth.qtc, "_verify_signature", lambda *_args, **_kwargs: None)

    assert auth.retire_superseded_authorization(context, paths) is True
    assert not paths["preparation"].exists()
    assert not paths["authorization"].exists()
    assert (run_dir / "preparation.superseded.json").is_file()
    assert (run_dir / "authorization.superseded.json").is_file()


def test_lane_runner_rejects_arbitrary_command_shape():
    assert lane_runner.main(["--lane", "arbitrary-shell-command"]) == 2
    assert lane_runner.main(["--lane"]) == 2


def test_lane_runner_executes_fixed_test_file_and_records_receipt(tmp_path, monkeypatch):
    evidence = tmp_path / "evidence"
    run_root = evidence / "p5-qualification" / "runs" / ("5" * 32)
    run_root.mkdir(mode=0o700, parents=True)
    test_file = tmp_path / "test_fixed.py"
    test_file.write_text("def test_fixed_p5_lane():\n    assert True\n", encoding="utf-8")
    policy = {
        "source_head": "a" * 40, "source_tree": "b" * 40,
        "evidence_root": str(evidence), "executor_uid": 1000,
    }
    monkeypatch.setattr(lane_runner, "load_qli", lambda: (policy, "c" * 64))
    monkeypatch.setattr(lane_runner, "require_complete_qli_policy", lambda _value: None)
    monkeypatch.setattr(lane_runner, "ROOT", tmp_path)
    monkeypatch.setattr(lane_runner.p5, "P5_LANE_FILES", {"policy": ("test_fixed.py",)})
    monkeypatch.setenv("POCKETLAB_QLI_RUN_ID", "5" * 32)
    result = lane_runner.run_lane("policy")
    assert result == 0
    receipts = list(run_root.glob("policy.*.receipt.json"))
    assert len(receipts) == 1
    value = p.load_json(receipts[0])
    assert value["status"] == "PASSED"
    assert value["production_access"] is False
    assert value["qualification_execution"] == "completed"


def test_runner_state_preserves_authorization_and_lane_order(tmp_path):
    context = _context(tmp_path)
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    auth_value = auth._base_binding(context, "6" * 32, "7" * 64, "8" * 64,
                                    expires_at=expires)
    auth_value["schema_version"] = auth.VERSION
    auth_value["status"] = "OWNER_APPROVED"
    auth_value["owner_key_id"] = auth.OWNER_KEY_ID
    auth_value["owner_public_key"] = "9" * 64
    auth_value["approved_at"] = expires
    auth_value["signature"] = "s" * 86
    state = runner._new_state(auth_value, context)
    assert [row["name"] for row in state["lanes"]] == list(auth.P5_LANES)
    assert state["qualification_execution"] == "not_started"
    runner._validate_state(state, auth_value, context)
    result = runner._result({**state, "status": "COMPLETED", "qualification_execution": "completed"}, reused=False)
    assert result["status"] == "P5_QUALIFICATION_COMPLETED"
    assert result["execution_authorization"] is True


def test_runner_composes_all_lanes_and_exact_replay(tmp_path, monkeypatch):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    auth_value = auth._base_binding(context, "a" * 32, "b" * 64, "c" * 64,
                                    expires_at=expires)
    auth_value.update(schema_version=auth.VERSION, status="OWNER_APPROVED",
                      owner_key_id=auth.OWNER_KEY_ID, owner_public_key="d" * 64,
                      approved_at=expires, preparation_digest="e" * 64, signature="s" * 86)
    verified = {"authorization": auth_value,
                "context": {**context, "paths": paths}}
    monkeypatch.setattr(runner.authorization, "verify", lambda _root: verified)

    def invoke(fake_context, run_id, lane):
        receipt = {
            "schema_version": "pocketlab-lite.p5-qualification-lane-receipt/v1",
            "lane": lane, "run_id": run_id,
            "source_commit": fake_context["source"]["commit"],
            "source_tree": fake_context["source"]["tree"],
            "policy_digest": fake_context["qli_digest"], "status": "PASSED",
        }
        path = fake_context["paths"]["runs"] / run_id / f"{lane}.1.receipt.json"
        path.write_bytes(p.canonical(receipt))
        return {"status": "completed"}

    monkeypatch.setattr(runner, "_invoke_lane", invoke)
    first = runner._execute(tmp_path, resume=False)
    assert first["status"] == "P5_QUALIFICATION_COMPLETED"
    assert [row["name"] for row in first["lanes"]] == list(auth.P5_LANES)
    second = runner._execute(tmp_path, resume=False)
    assert second["status"] == "P5_QUALIFICATION_COMPLETED_REUSED"


def test_runner_resume_reuses_completed_lane_after_failure(tmp_path, monkeypatch):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    auth_value = auth._base_binding(context, "f" * 32, "1" * 64, "2" * 64,
                                    expires_at=expires)
    auth_value.update(schema_version=auth.VERSION, status="OWNER_APPROVED",
                      owner_key_id=auth.OWNER_KEY_ID, owner_public_key="3" * 64,
                      approved_at=expires, preparation_digest="4" * 64, signature="s" * 86)
    verified = {"authorization": auth_value, "context": {**context, "paths": paths}}
    monkeypatch.setattr(runner.authorization, "verify", lambda _root: verified)
    attempts = []
    fail_once = {"admission"}

    def invoke(fake_context, run_id, lane):
        attempts.append(lane)
        if lane in fail_once:
            fail_once.remove(lane)
            raise runner.P5QualificationError("P5_LANE_EXECUTION_BLOCKED")
        receipt = {
            "schema_version": "pocketlab-lite.p5-qualification-lane-receipt/v1",
            "lane": lane, "run_id": run_id,
            "source_commit": fake_context["source"]["commit"],
            "source_tree": fake_context["source"]["tree"],
            "policy_digest": fake_context["qli_digest"], "status": "PASSED",
        }
        index = len(list((fake_context["paths"]["runs"] / run_id).glob(lane + ".*.receipt.json"))) + 1
        (fake_context["paths"]["runs"] / run_id / f"{lane}.{index}.receipt.json").write_bytes(
            p.canonical(receipt))
        return {"status": "completed"}

    monkeypatch.setattr(runner, "_invoke_lane", invoke)
    with pytest.raises(runner.P5QualificationError, match="P5_LANE_EXECUTION_BLOCKED"):
        runner._execute(tmp_path, resume=False)
    result = runner._execute(tmp_path, resume=True)
    assert result["status"] == "P5_QUALIFICATION_COMPLETED"
    assert attempts.count("policy") == 1
    assert attempts.count("admission") == 2


def _expired_preparation(context):
    old = datetime.now(timezone.utc) - timedelta(hours=4)
    expires = (old + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    value = auth._base_binding(context, "1" * 32, "2" * 64, "3" * 64,
                               expires_at=expires)
    value["prepared_at"] = old.isoformat().replace("+00:00", "Z")
    value["schema_version"] = auth.PREPARATION_VERSION
    value["preparation_digest"] = auth._preparation_digest(value)
    return value


def test_expired_unsigned_preparation_is_retained_and_rotated(tmp_path):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    value = _expired_preparation(context)
    paths["preparation"].write_bytes(p.canonical(value) + b"\n")
    paths["preparation"].chmod(0o600)

    assert auth.retire_expired_preparation(context, paths) is True
    assert not paths["preparation"].exists()
    retained = paths["runs"] / value["run_id"] / "preparation.expired.json"
    assert retained.is_file()
    assert p.decode(retained.read_bytes()) == value


def test_expired_preparation_from_previous_runtime_context_is_retired(tmp_path):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    value = _expired_preparation(context)
    value.update(
        source_commit="9" * 40,
        source_tree="8" * 40,
        workspace="7" * 64,
        qli_policy_digest="6" * 64,
        qtc_policy_digest="5" * 64,
        trusted_bundle_digest="4" * 64,
        candidate_eligibility_digest="3" * 64,
        containment_observation_digest="2" * 64,
        policy_revision="previous-policy-v1",
        authority_epoch="previous-authority-v1",
        delegation_revision="previous-delegation-v1",
        anchor_checkpoint_digest="1" * 64,
    )
    value["preparation_digest"] = auth._preparation_digest(value)
    paths["preparation"].write_bytes(p.canonical(value) + b"\n")
    paths["preparation"].chmod(0o600)

    assert auth.retire_expired_preparation(context, paths) is True
    retained = paths["runs"] / value["run_id"] / "preparation.expired.json"
    assert retained.is_file()
    assert p.decode(retained.read_bytes()) == value


def test_live_preparation_from_previous_runtime_context_is_superseded(tmp_path):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    value = auth._base_binding(
        context, "9" * 32, "8" * 64, "7" * 64,
        expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace(
            "+00:00", "Z"),
    )
    value["source_commit"] = "6" * 40
    value["source_tree"] = "5" * 40
    value["workspace"] = "4" * 64
    value["qli_policy_digest"] = "3" * 64
    value["qtc_policy_digest"] = "2" * 64
    value["schema_version"] = auth.PREPARATION_VERSION
    value["trusted_bundle_digest"] = "1" * 64
    value["preparation_digest"] = auth._preparation_digest(value)
    paths["preparation"].write_bytes(p.canonical(value) + b"\n")
    paths["preparation"].chmod(0o600)

    assert auth.retire_expired_preparation(context, paths) is True
    assert not paths["preparation"].exists()
    retained = paths["runs"] / value["run_id"] / "preparation.superseded.json"
    assert retained.is_file()
    assert p.decode(retained.read_bytes()) == value


def test_live_or_conflicting_preparation_is_not_rotated(tmp_path):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    value = _expired_preparation(context)
    paths["preparation"].write_bytes(p.canonical(value) + b"\n")
    paths["preparation"].chmod(0o600)
    (paths["runs"] / value["run_id"]).mkdir(mode=0o700)

    with pytest.raises(auth.P5AuthorizationError, match="P5_PREPARATION_CONFLICT"):
        auth.retire_expired_preparation(context, paths)
    assert paths["preparation"].is_file()


def test_failed_signed_authorization_is_retained_before_new_runtime_run(
    tmp_path, monkeypatch
):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    run_id = "a" * 32
    preparation = auth._base_binding(
        context, run_id, "b" * 64, "c" * 64,
        expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace(
            "+00:00", "Z"),
    )
    preparation.update(
        source_commit="d" * 40,
        source_tree="e" * 40,
        workspace="f" * 64,
        qli_policy_digest="1" * 64,
        qtc_policy_digest="2" * 64,
        trusted_bundle_digest="3" * 64,
        candidate_eligibility_digest="4" * 64,
        containment_observation_digest="5" * 64,
        policy_revision="previous-policy-v1",
        authority_epoch="previous-authority-v1",
        delegation_revision="previous-delegation-v1",
        anchor_checkpoint_digest="6" * 64,
    )
    preparation["preparation_digest"] = auth._preparation_digest(preparation)
    authorization = {**preparation, "schema_version": auth.VERSION,
                     "status": "OWNER_APPROVED", "owner_key_id": auth.OWNER_KEY_ID,
                     "owner_public_key": "9" * 64, "approved_at": preparation["prepared_at"],
                     "signature": "s" * 86}
    paths["preparation"].write_bytes(p.canonical(preparation) + b"\n")
    paths["authorization"].write_bytes(p.canonical(authorization) + b"\n")
    run_dir = paths["runs"] / run_id
    run_dir.mkdir(mode=0o700)
    (run_dir / "run-state.json").write_bytes(p.canonical({"status": "FAILED"}) + b"\n")
    for item in (paths["preparation"], paths["authorization"], run_dir / "run-state.json"):
        item.chmod(0o600)
    monkeypatch.setattr(auth, "_owner_pin", lambda: "9" * 64)
    monkeypatch.setattr(auth.qtc, "_verify_signature", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(auth, "_upgrade_transition_matches", lambda _context: True)
    monkeypatch.setattr(auth, "_validate_schema", lambda *_args, **_kwargs: None)
    assert auth.retire_superseded_authorization(context, paths) is True
    assert not paths["preparation"].exists()
    assert not paths["authorization"].exists()
    assert (run_dir / "preparation.superseded.json").is_file()
    assert (run_dir / "authorization.superseded.json").is_file()


def test_failed_signed_authorization_is_retired_after_candidate_rebind(
    tmp_path, monkeypatch
):
    context = _context(tmp_path)
    context["checked"] = {}
    context["bundle"] = {"approval_digest": "1" * 64}
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    run_id = "c" * 32
    preparation = auth._base_binding(
        context, run_id, "b" * 64, "c" * 64,
        expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace(
            "+00:00", "Z"),
    )
    preparation["schema_version"] = auth.PREPARATION_VERSION
    preparation["preparation_digest"] = auth._preparation_digest(preparation)
    authorization = {
        **preparation, "schema_version": auth.VERSION,
        "status": "OWNER_APPROVED", "owner_key_id": auth.OWNER_KEY_ID,
        "owner_public_key": "9" * 64, "approved_at": preparation["prepared_at"],
        "signature": "s" * 86,
    }
    paths["preparation"].write_bytes(p.canonical(preparation) + b"\n")
    paths["authorization"].write_bytes(p.canonical(authorization) + b"\n")
    run_dir = paths["runs"] / run_id
    run_dir.mkdir(mode=0o700)
    (run_dir / "run-state.json").write_bytes(p.canonical({"status": "FAILED"}) + b"\n")
    for item in (paths["preparation"], paths["authorization"], run_dir / "run-state.json"):
        item.chmod(0o600)

    monkeypatch.setattr(auth, "_validate_base", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        auth.qtc, "authorize_candidate",
        lambda *_args, **_kwargs: {"status": "ELIGIBLE", "eligibility_digest": "d" * 64},
    )
    monkeypatch.setattr(auth, "_owner_pin", lambda: "9" * 64)
    monkeypatch.setattr(auth.qtc, "_verify_signature", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(auth, "_upgrade_transition_matches", lambda _context: True)
    monkeypatch.setattr(auth, "_validate_schema", lambda *_args, **_kwargs: None)

    assert auth.retire_superseded_authorization(context, paths) is True
    assert not paths["preparation"].exists()
    assert not paths["authorization"].exists()
    assert (run_dir / "preparation.superseded.json").is_file()
    assert (run_dir / "authorization.superseded.json").is_file()


def test_prepare_uses_new_run_after_expired_preparation_rotation(tmp_path, monkeypatch):
    context = _context(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir(mode=0o700)
    paths = auth.ensure_paths(context["qli_policy"])
    captured = {}
    monkeypatch.setattr(runner, "_context", lambda _root: context)
    monkeypatch.setattr(runner, "_paths", lambda _context_value: paths)
    monkeypatch.setattr(
        runner.authorization, "retire_expired_preparation",
        lambda _context_value, _paths: True,
    )
    monkeypatch.setattr(
        runner, "_candidate_and_containment",
        lambda _context_value, run_id: ({"status": "ELIGIBLE", "eligibility_digest": "4" * 64},
                                         {"status": "FRESH_AND_RUN_BOUND", "observation_digest": "5" * 64}),
    )

    def fake_prepare(_root, run_id, _candidate, _containment):
        captured["run_id"] = run_id
        return {"status": "P5_QUALIFICATION_PREPARED", "run_id": run_id}

    monkeypatch.setattr(runner.authorization, "prepare", fake_prepare)
    result = runner.prepare(tmp_path)
    assert result["status"] == "P5_QUALIFICATION_PREPARED"
    assert auth.RUN_ID_RE.fullmatch(captured["run_id"])


def test_task_and_launcher_wiring_is_fixed():
    taskfile = (ROOT / "Taskfile.yml").read_text(encoding="utf-8")
    assert "lite:dev:qualification:p5:prepare" in taskfile
    assert "run-p5-qualification.py qualify" in taskfile
    assert "qualification_p5_authorization.py authorize" in taskfile
    launcher = (LITE / "qualification_containment_launcher.py").read_text(encoding="utf-8")
    assert "dev_storage_p5_qualification_runner.py" in launcher
    import qualification_trust_capsule as qtc
    assert "scripts/dev/lite/qualification_p5_authorization.py" in qtc.REQUIRED_BUNDLE_FILES
    assert "scripts/dev/lite/dev_storage_p5_qualification_runner.py" in qtc.REQUIRED_BUNDLE_FILES
    assert "contracts/dev-storage/p5-qualification-run.schema.json" in qtc.REQUIRED_BUNDLE_FILES
    assert "contracts/dev-storage/p5-qualification-preparation.schema.json" in qtc.REQUIRED_BUNDLE_FILES
    assert "contracts/dev-storage/p5-qualification-authorization.schema.json" in qtc.REQUIRED_BUNDLE_FILES


def test_p5_lane_bundle_contains_reviewed_runtime_closure():
    import qualification_trust_capsule as qtc

    expected = {
        "tests/dev/test_dev_storage_p5_policy.py",
        "tests/dev/test_dev_storage_p5_admission.py",
        "tests/dev/test_dev_storage_p5_orchestration.py",
        "tests/dev/test_dev_storage_p5_scheduler.py",
        "tests/dev/test_dev_storage_p5_accounting.py",
        "tests/dev/test_dev_storage_p5_sqlite.py",
        "scripts/dev/lite/dev_storage_manager.py",
        "scripts/dev/lite/dev_storage_browser.py",
        "scripts/dev/lite/dev_storage_producers.py",
        "scripts/dev/lite/dev_storage_retained_reports.py",
        "scripts/dev/lite/docs_scratch_lifecycle.py",
        "scripts/dev/lite/p4-playwright-report.ts",
        "playwright.docs.config.ts",
        "playwright.managed.config.ts",
        "contracts/dev-storage/policy.json",
        "contracts/dev-storage/producer-registry.json",
        "contracts/dev-storage/p4-qualification-scenarios.json",
        "contracts/dev-storage/p4-qualification-cases.json",
        "contracts/dev-storage/p5-maintenance.json",
        "contracts/dev-storage/facts.schema.json",
        "contracts/dev-storage/decision.schema.json",
        "scripts/dev/lite/harness.py",
        "scripts/dev/lite/qualification_machine_controller.py",
        "scripts/dev/lite/qualification_trust_bootstrap.py",
        "scripts/dev/lite/security_assurance.py",
        "scripts/dev/lite/security_assurance_report_core.py",
        "scripts/dev/lite/security_assurance_toolchain.py",
        "scripts/dev/lite/qualification_ql_i.py",
        "scripts/dev/lite/redaction_check.py",
        "scripts/dev/lite/security_assurance_runtime_tunnel.py",
    }
    assert expected <= set(qtc.REQUIRED_BUNDLE_FILES)


def test_p5_bundle_local_import_closure_is_complete():
    import qualification_trust_capsule as qtc

    qtc._verify_bundle_dependency_closure(
        ROOT,
        {relative: "0" * 64 for relative in qtc.REQUIRED_BUNDLE_FILES},
    )
