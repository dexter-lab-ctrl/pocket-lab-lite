"""Bounded source regressions for QTC Stage Zero Owner enrollment."""
from __future__ import annotations

import ast
import os
from pathlib import Path
import socket
import struct
import sys
import threading
import time
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts/dev/lite") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_cli as cli
import qualification_host_enrollment as enrollment
import qualification_trust_capsule as qtc


def _source(name: str) -> str:
    return (ROOT / "scripts/dev/lite" / name).read_text(encoding="utf-8")


def test_stage_zero_plan_is_reviewable_and_sanitized():
    source = _source("qualification_host_enrollment.py")
    assert "OWNER_AUTHORIZATION_REQUIRED" in source
    assert "one-consolidated-owner-authorization" in source
    assert "Codex must not receive or relay credentials" in source
    assert '"private_material": False' in source
    assert '"production_access": False' in source
    assert '"qualification_execution": "not_started"' in source


def test_enrollment_is_fixed_owner_boundary():
    tree = ast.parse(_source("qualification_host_enrollment.py"))
    enroll = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "enroll")
    assert not enroll.args.args
    source = _source("qualification_host_enrollment.py")
    assert "PROTECTED_PLAN" in source
    assert "PROTECTED_STAGED_SOURCE" in source
    assert 'qtc.STATE_ROOT / "keys"' in source
    assert "QTC_TRUSTED_ENVIRONMENT_REQUIRED" in source
    assert "QTC_ACTIVE_TRANSACTION" in source
    assert "shell=True" not in source
    enroll_source = ast.get_source_segment(source, enroll) or ""
    assert "sudo" not in enroll_source.lower()


def test_owner_wrapper_rejects_arguments_and_sanitizes_environment():
    source = _source("qli-enroll")
    assert '"$#" -ne 0' in source
    assert "env -i" in source
    assert "PYTHONNOUSERSITE=1" in source
    assert "qualification_host_enrollment.py enroll" in source
    assert "$1" not in source


def test_protected_service_import_and_key_parent_custody_contract():
    capsule = _source("qualification_trust_capsule.py")
    enrollment_source = _source("qualification_host_enrollment.py")
    credentials = _source("qualification_credentials.py")
    assert "path.mkdir(mode=0o755, parents=True)" in capsule
    assert "versions.mkdir(mode=0o755, parents=True, exist_ok=True)" in capsule
    assert "temporary.mkdir(mode=0o755)" in capsule
    assert "os.chmod(current_path, 0o755)" in capsule
    assert "qtc.STATE_ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)" in enrollment_source
    assert "parent_info.st_uid not in {0, owner}" in credentials


def test_delegated_authority_is_purpose_limited_and_replayed_durably():
    source = _source("qualification_delegated_authority.py")
    assert "candidate-eligibility" in source
    assert "qtc_delegated_requests" in source
    assert "QTC_DELEGATED_REQUEST_SCOPE_INVALID" in source
    assert "production_access\"] is not False" in source
    assert "qualification_execution\"] != \"not_started\"" in source
    assert "request_digest" in source
    assert "QTC_DELEGATED_REQUEST_REPLAY" in source
    assert "shell=True" not in source


def test_delegated_authority_uses_signed_policy_source_binding_without_checkout_access():
    source = _source("qualification_delegated_authority.py")
    assert '"commit": qli_policy["source_head"]' in source
    assert '"tree": qli_policy["source_tree"]' in source
    assert 'qtc.source_identity(Path(qli_policy["checkout"]), allow_non_owner=True)' not in source


def test_enrollment_status_and_guidance_are_truthful(monkeypatch, tmp_path):
    monkeypatch.setattr(enrollment, "ENROLLMENT_STATE", tmp_path / "enrollment-state.json")
    value = enrollment.status()
    assert value["status"] in {"INITIAL_TRUST_REQUIRED", "ENROLLMENT_BLOCKED"}
    assert value["production_access"] is False
    assert value["qualification_execution"] == "not_started"
    guidance = cli.guidance_for(value)
    assert guidance["sanitized"] is True
    assert guidance["authorization_required"] is True
    assert all("private" not in str(action).lower() for action in guidance["next_actions"])


def test_administrator_restart_stops_before_endpoint_reconciliation(monkeypatch):
    commands = []

    monkeypatch.setattr(
        enrollment.qtc,
        "load_provisioning_policy",
        lambda *_args, **_kwargs: ({}, "d" * 64, {"administrator": {"uid": 0}}),
    )
    monkeypatch.setattr(
        enrollment.qtc,
        "_prepare_service_endpoint_for_start",
        lambda *_args, **_kwargs: commands.append("prepare") or "stale_removed",
    )
    monkeypatch.setattr(
        enrollment.qtc,
        "_wait_for_service_readiness",
        lambda *_args, **_kwargs: {"status": "READY"},
    )

    def runner(command, **_kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout="")

    monkeypatch.setattr(enrollment.subprocess, "run", runner)
    enrollment._start_administrator_service(
        {"checkout": str(ROOT)}, "d" * 64, restart_existing=True,
    )

    assert commands[0] == ["systemctl", "stop", enrollment.qtc.SERVICE_UNITS["administrator"]]
    assert commands[1] == "prepare"
    assert commands[2] == ["systemctl", "start", enrollment.qtc.SERVICE_UNITS["administrator"]]


def test_administrator_reloads_live_policy_but_preserves_fixed_root_and_state(monkeypatch, tmp_path):
    endpoint = tmp_path / "admin.sock"
    state_root = tmp_path / "state"
    initial = {
        "paths": {"admin_socket": endpoint, "state_root": state_root},
        "administrator": {"uid": os.geteuid(), "public_key": "a" * 64},
    }
    live_qli = {"executor_uid": 1000, "checkout": str(ROOT)}
    live_checked = {
        "paths": {"admin_socket": endpoint, "state_root": state_root},
        "administrator": {"uid": os.geteuid(), "public_key": "a" * 64},
    }
    monkeypatch.setattr(enrollment.qtc, "load_qli_policy", lambda: (live_qli, "l" * 64))
    monkeypatch.setattr(enrollment.qtc, "require_complete_qli_policy", lambda _value: None)
    monkeypatch.setattr(
        enrollment.qtc,
        "load_provisioning_policy",
        lambda *_args, **_kwargs: ({"policy_revision": "live"}, "p" * 64, live_checked),
    )

    result = enrollment.qtc._reload_admin_state(initial, endpoint)

    assert result[:2] == (live_qli, "l" * 64)
    assert result[2:4] == ({"policy_revision": "live"}, "p" * 64)
    assert result[4] == live_checked


def test_administrator_live_policy_root_identity_change_is_blocked(monkeypatch, tmp_path):
    endpoint = tmp_path / "admin.sock"
    state_root = tmp_path / "state"
    initial = {
        "paths": {"admin_socket": endpoint, "state_root": state_root},
        "administrator": {"uid": os.geteuid(), "public_key": "a" * 64},
    }
    live_qli = {"executor_uid": 1000, "checkout": str(ROOT)}
    live_checked = {
        "paths": {"admin_socket": endpoint, "state_root": state_root},
        "administrator": {"uid": os.geteuid(), "public_key": "b" * 64},
    }
    monkeypatch.setattr(enrollment.qtc, "load_qli_policy", lambda: (live_qli, "l" * 64))
    monkeypatch.setattr(enrollment.qtc, "require_complete_qli_policy", lambda _value: None)
    monkeypatch.setattr(
        enrollment.qtc,
        "load_provisioning_policy",
        lambda *_args, **_kwargs: ({"policy_revision": "live"}, "p" * 64, live_checked),
    )

    with pytest.raises(enrollment.qtc.QTCError, match="QTC_ADMIN_POLICY_CHANGED"):
        enrollment.qtc._reload_admin_state(initial, endpoint)


def test_admin_socket_framing_reads_complete_headers():
    source = _source("qualification_trust_capsule.py")

    assert "def _recv_exact(stream: socket.socket, size: int)" in source
    assert "header = _recv_exact(stream, 4)" in source
    assert "header = _recv_exact(connection, 4)" in source
    assert "header = stream.recv(4)" not in source
    assert "header = connection.recv(4)" not in source

    class FragmentedStream:
        def __init__(self, chunks):
            self.chunks = iter(chunks)

        def recv(self, _size):
            return next(self.chunks, b"")

    assert qtc._recv_exact(
        FragmentedStream([b"\x00", b"\x00\x00", b"\x08"]), 4,
    ) == b"\x00\x00\x00\x08"
    assert qtc._recv_exact(FragmentedStream([b"\x00", b""]), 4) is None


def test_admin_socket_exchange_accepts_fragmented_response_header(tmp_path):
    socket_path = tmp_path / "admin.sock"
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(socket_path))
    os.chmod(socket_path, 0o660)
    listener.listen(1)
    response = {"status": "RECONCILED", "sanitized": True}
    errors = []

    def serve_once():
        try:
            connection, _ = listener.accept()
            with connection:
                header = connection.recv(4)
                size = struct.unpack("!I", header)[0]
                remaining = size
                while remaining:
                    remaining -= len(connection.recv(remaining))
                raw = qtc.p.canonical(response)
                wire = struct.pack("!I", len(raw)) + raw
                for byte in wire[:4]:
                    connection.send(bytes((byte,)))
                    time.sleep(0.01)
                connection.sendall(wire[4:])
        except BaseException as exc:  # pragma: no cover - surfaced below
            errors.append(exc)
        finally:
            listener.close()

    thread = threading.Thread(target=serve_once)
    thread.start()
    result = qtc._socket_exchange(
        socket_path, {"operation": "reconcile"}, expected_uid=os.getuid(),
    )
    thread.join(timeout=2)

    assert not errors
    assert result == response


def test_candidate_publication_uses_bounded_extended_response_timeout(monkeypatch):
    observed = {}

    def exchange(path, request, *, expected_uid, timeout=None):
        observed.update(path=path, request=request, expected_uid=expected_uid,
                        timeout=timeout)
        return {
            "schema_version": qtc.RESPONSE_VERSION,
            "status": "CANDIDATE_ELIGIBILITY_PUBLISHED",
            "request_id": request["request_id"],
            "policy_digest": request["policy_digest"],
            "plan_digest": "a" * 64,
            "effects": ["candidate_eligibility_published"],
            "execution_authorization": False,
            "production_access": False,
            "sanitized": True,
        }

    monkeypatch.setattr(qtc, "_socket_exchange", exchange)
    record = {key: None for key in qtc.CANDIDATE_KEYS}
    result = qtc.publish_candidate_authorization(
        {}, "b" * 64, {},
        {"paths": {"admin_socket": Path("/run/pocketlab-qualification/admin.sock")},
         "administrator": {"uid": 0}},
        {}, record,
    )

    assert result["status"] == "CANDIDATE_ELIGIBILITY_PUBLISHED"
    assert observed["request"]["operation"] == "publish-candidate-eligibility"
    assert observed["timeout"] == qtc.ADMIN_CANDIDATE_TIMEOUT


def test_containment_refresh_uses_bounded_service_start_timeout(monkeypatch, tmp_path):
    observed = {}
    checked = {
        "paths": {"admin_socket": tmp_path / "admin.sock"},
        "administrator": {"uid": 0},
    }

    def exchange(path, request, *, expected_uid, timeout=None):
        observed.update(path=path, request=request, expected_uid=expected_uid,
                        timeout=timeout)
        return {
            "schema_version": qtc.RESPONSE_VERSION,
            "status": "CONTAINMENT_REFRESHED",
            "request_id": request["request_id"],
            "policy_digest": request["policy_digest"],
            "plan_digest": "a" * 64,
            "effects": ["containment_observation_refreshed"],
            "execution_authorization": False,
            "production_access": False,
            "sanitized": True,
        }

    monkeypatch.setattr(
        qtc,
        "load_provisioning_policy",
        lambda *_args, **_kwargs: ({}, "b" * 64, checked),
    )
    monkeypatch.setattr(qtc, "source_identity", lambda *_args, **_kwargs: {
        "repository": qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "commit": "c" * 40,
        "tree": "d" * 40,
        "dirty": False,
    })
    monkeypatch.setattr(qtc, "_socket_exchange", exchange)

    result = qtc.request_containment_observation(
        {"checkout": str(ROOT)}, "b" * 64, "e" * 32,
    )

    assert result["status"] == "CONTAINMENT_REFRESHED"
    assert observed["request"]["operation"] == "refresh-containment"
    assert observed["timeout"] == qtc.ADMIN_CONTAINMENT_TIMEOUT


def test_candidate_publication_normalizes_policy_path(monkeypatch, tmp_path):
    candidate_path = tmp_path / "qtc-candidate-eligibility.json"
    record = {key: None for key in qtc.CANDIDATE_KEYS}
    observed = {}

    def atomic_write(path, value, *, owner, mode):
        observed.update(path=path, value=value, owner=owner, mode=mode)

    monkeypatch.setattr(qtc, "CANDIDATE_RECORD_PATH", candidate_path)
    monkeypatch.setattr(qtc, "_atomic_write", atomic_write)

    result = qtc._publish_candidate_record(
        {}, {},
        {"candidate": {"approval_record": str(candidate_path)},
         "administrator": {"uid": 0}},
        record,
    )

    assert result == ["candidate_eligibility_published"]
    assert observed == {"path": candidate_path, "value": record, "owner": 0, "mode": 0o644}


def test_candidate_publication_replaces_expired_prior_policy_record(
    monkeypatch, tmp_path
):
    candidate_path = tmp_path / "qtc-candidate-eligibility.json"
    common = {
        "schema_version": "pocketlab-lite.qtc-candidate-eligibility/v1",
        "repository": qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "candidate_commit": "a" * 40,
        "candidate_tree": "b" * 40,
        "baseline_commit": "c" * 40,
        "workspace_identity": "workspace",
        "artifact_digests": {"artifact": "d" * 64},
        "trusted_bundle_digest": "e" * 64,
        "policy_revision": "qtc-enrolled-previous",
        "authority_epoch": "epoch",
        "delegation_revision": "delegation",
        "environment": "development-only",
        "expires_at": "2000-01-01T00:00:00Z",
        "revoked": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "approver_key_id": "approver",
        "delegation_scope_digest": "f" * 64,
        "artifact_manifest_digest": "1" * 64,
        "signature": "signed",
    }
    replacement = dict(common)
    replacement.update({
        "candidate_commit": "2" * 40,
        "candidate_tree": "3" * 40,
        "trusted_bundle_digest": "4" * 64,
        "policy_revision": "qtc-enrolled-current",
        "artifact_digests": {"replacement": "5" * 64},
        "artifact_manifest_digest": "6" * 64,
    })
    observed = {}

    monkeypatch.setattr(qtc, "CANDIDATE_RECORD_PATH", candidate_path)
    monkeypatch.setattr(qtc, "_read_record", lambda *_args, **_kwargs: common)
    monkeypatch.setattr(qtc, "_verify_signature", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        qtc, "_atomic_write",
        lambda path, value, *, owner, mode: observed.update(
            path=path, value=value, owner=owner, mode=mode,
        ),
    )
    candidate_path.write_text("placeholder", encoding="utf-8")

    result = qtc._publish_candidate_record(
        {"workspace": "workspace"},
        {
            "policy_revision": "qtc-enrolled-current",
            "authority_epoch": "epoch",
            "delegation_revision": "delegation",
        },
        {
            "candidate": {
                "approval_record": str(candidate_path),
                "baseline_commit": "c" * 40,
            },
            "administrator": {"uid": 0},
            "delegated_authority": {
                "key_id": "approver",
                "scope_digest": "f" * 64,
                "public_key": "0" * 64,
                "revoked": False,
            },
        },
        replacement,
    )

    assert result == ["candidate_eligibility_published"]
    assert observed == {
        "path": candidate_path,
        "value": replacement,
        "owner": 0,
        "mode": 0o644,
    }


def test_candidate_publication_does_not_replace_active_prior_policy_record(
    monkeypatch, tmp_path
):
    candidate_path = tmp_path / "qtc-candidate-eligibility.json"
    record = {
        "schema_version": "pocketlab-lite.qtc-candidate-eligibility/v1",
        "repository": qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "candidate_commit": "a" * 40,
        "candidate_tree": "b" * 40,
        "baseline_commit": "c" * 40,
        "workspace_identity": "workspace",
        "artifact_digests": {"artifact": "d" * 64},
        "trusted_bundle_digest": "e" * 64,
        "policy_revision": "qtc-enrolled-previous",
        "authority_epoch": "epoch",
        "delegation_revision": "delegation",
        "environment": "development-only",
        "expires_at": "2999-01-01T00:00:00Z",
        "revoked": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "approver_key_id": "approver",
        "delegation_scope_digest": "f" * 64,
        "artifact_manifest_digest": "1" * 64,
        "signature": "signed",
    }
    monkeypatch.setattr(qtc, "CANDIDATE_RECORD_PATH", candidate_path)
    monkeypatch.setattr(qtc, "_read_record", lambda *_args, **_kwargs: record)

    def reject_current_scope(*_args, **_kwargs):
        raise qtc.QTCError("QTC_CANDIDATE_RECORD_SCOPE_INVALID")

    monkeypatch.setattr(qtc, "_validate_candidate_record", reject_current_scope)
    monkeypatch.setattr(qtc, "_verify_signature", lambda *_args, **_kwargs: None)
    candidate_path.write_text("placeholder", encoding="utf-8")

    with pytest.raises(qtc.QTCError, match="QTC_CANDIDATE_RECORD_ACTIVE"):
        qtc._publish_candidate_record(
            {"workspace": "workspace"},
            {
                "policy_revision": "qtc-enrolled-current",
                "authority_epoch": "epoch",
                "delegation_revision": "delegation",
            },
            {
                "candidate": {
                    "approval_record": str(candidate_path),
                    "baseline_commit": "c" * 40,
                },
                "administrator": {"uid": 0},
                "delegated_authority": {
                    "key_id": "approver", "scope_digest": "f" * 64,
                    "public_key": "0" * 64, "revoked": False,
                },
            },
            record,
        )


def test_candidate_publication_replaces_expired_artifact_observation_record(
    monkeypatch, tmp_path
):
    candidate_path = tmp_path / "qtc-candidate-eligibility.json"
    existing = {"signed": "old", "expires_at": "2000-01-01T00:00:00Z"}
    replacement = {"signed": "new"}
    observed = {}

    monkeypatch.setattr(qtc, "CANDIDATE_RECORD_PATH", candidate_path)
    monkeypatch.setattr(qtc, "_read_record", lambda *_args, **_kwargs: existing)

    def invalid_artifact(*_args, **_kwargs):
        raise qtc.QTCError("QTC_ARTIFACT_OBSERVATION_BINDING_INVALID")

    monkeypatch.setattr(qtc, "_validate_candidate_record", invalid_artifact)
    monkeypatch.setattr(qtc, "_validate_expired_candidate_record_for_replacement",
                        lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        qtc, "_atomic_write",
        lambda path, value, *, owner, mode: observed.update(
            path=path, value=value, owner=owner, mode=mode,
        ),
    )
    candidate_path.write_text("placeholder", encoding="utf-8")

    result = qtc._publish_candidate_record(
        {}, {},
        {"candidate": {"approval_record": str(candidate_path)},
         "administrator": {"uid": 0}},
        replacement,
    )

    assert result == ["candidate_eligibility_published"]
    assert observed == {
        "path": candidate_path,
        "value": replacement,
        "owner": 0,
        "mode": 0o644,
    }


def test_artifact_observation_drift_requests_bounded_replacement(
    monkeypatch, tmp_path
):
    source = {
        "repository": qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "dirty": False,
        "commit": "a" * 40,
        "tree": "b" * 40,
    }
    qli_policy = {"workspace": "workspace"}
    policy = {"policy_revision": "revision", "authority_epoch": "epoch",
              "delegation_revision": "delegation"}
    checked = {"candidate": {"approval_record": str(tmp_path / "candidate.json")},
               "administrator": {"uid": 1000}}
    replacement = {
        "candidate_commit": source["commit"],
        "candidate_tree": source["tree"],
        "baseline_commit": "c" * 40,
        "trusted_bundle_digest": "e" * 64,
    }
    observed = {}
    monkeypatch.setattr(qtc, "source_identity", lambda *_args: source)
    monkeypatch.setattr(
        qtc, "_candidate_record",
        lambda *_args: (_ for _ in ()).throw(
            qtc.QTCError("QTC_ARTIFACT_OBSERVATION_BINDING_INVALID")
        ),
    )
    monkeypatch.setattr(qtc, "_read_record", lambda *_args, **_kwargs: {"expired": True})

    def validate_expired(*args):
        observed["validated"] = args[-1]

    def request(*args, **kwargs):
        observed["requested"] = kwargs.get("claims", args[-1] if args else None)
        return replacement

    monkeypatch.setattr(qtc, "_validate_expired_candidate_record_for_replacement",
                        validate_expired)
    monkeypatch.setattr(qtc, "request_candidate_authorization", request)

    result = qtc.authorize_candidate(
        tmp_path, qli_policy, "d" * 64, policy, checked,
        {"approval_digest": "e" * 64},
        candidate_claims={"artifact_digests": {"artifact": "f" * 64}},
    )
    assert result["status"] == "ELIGIBLE"
    assert observed["validated"] == {"expired": True}
    assert observed["requested"] == {"artifact_digests": {"artifact": "f" * 64}}


def test_administrator_can_read_executor_checkout_identity_with_exact_safe_directory(
    monkeypatch, tmp_path
):
    checkout = tmp_path / "executor-checkout"
    checkout.mkdir()
    outputs = iter([
        "https://github.com/dexter-lab-ctrl/pocket-lab-lite",
        "feat/dev-storage-p5-automated-maintenance",
        "a" * 40,
        "b" * 40,
        "",
    ])
    commands = []

    class _Result:
        def __init__(self, stdout):
            self.stdout = stdout

    def _run(command, **_kwargs):
        commands.append(command)
        return _Result(next(outputs))

    monkeypatch.setattr(qtc.subprocess, "run", _run)
    assert qtc.source_identity(checkout, allow_non_owner=True) == {
        "repository": "https://github.com/dexter-lab-ctrl/pocket-lab-lite",
        "branch": "feat/dev-storage-p5-automated-maintenance",
        "commit": "a" * 40,
        "tree": "b" * 40,
        "dirty": False,
    }
    expected = "safe.directory=" + str(checkout.resolve())
    assert all(command[1:3] == ["-c", expected] for command in commands)


def test_enrollment_renderer_presents_phases_without_pipe_summary(capsys):
    enrollment.render({
        "status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "plan_id": "plan-1",
        "policy_revision": "pending",
        "phases": {
            "01_trust": {"status": "PRESERVED"},
            "02_qli_policy": {"status": "PENDING"},
        },
        "effects": ["protected_root_pin"],
        "reason_codes": ["QTC_ACTIVE_TRANSACTION"],
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    })
    output = capsys.readouterr().out
    assert "Phase 01_trust" in output
    assert "Phase 02_qli_policy" in output
    assert " | " not in output
    assert "NEXT STEPS" in output


def test_contracts_and_task_wiring_include_stage_zero():
    taskfile = (ROOT / "Taskfile.yml").read_text(encoding="utf-8")
    assert "lite:dev:qualification:qtc:enrollment:prepare" in taskfile
    assert "lite:dev:qualification:qtc:enrollment:status" in taskfile
    assert "test_dev_storage_qtc_enrollment.py" in taskfile
    manifest = (ROOT / "contracts/dev-storage/qtc-trusted-installation-manifest.json").read_text(encoding="utf-8")
    assert "qli-enroll" in manifest
    assert "qtc-enrollment-plan.schema.json" in manifest
    policy = (ROOT / "contracts/dev-storage/qtc-provisioning-policy.schema.json").read_text(encoding="utf-8")
    assert "delegated_authority" in policy
    assert "enable_approved_services" in policy


def test_trusted_upgrade_contract_is_fixed_and_explicit():
    source = _source("qualification_host_enrollment.py")
    contract = enrollment._upgrade_contract()
    assert '"authorize-upgrade"' in source
    assert '"upgrade-approved-package"' in source
    assert '"rollback-upgrade"' in source
    assert '"refresh-upgrade-bootstrap"' in source
    assert "_forward_recovery_binding" in source
    assert "UPGRADE_RECOVERY_ADMIN_READ_MODE" in source
    assert "P4_ANCHOR_ADMINISTRATIVE_READ_ONLY" in _source("dev_storage_anchor_service.py")
    assert "QTC_UPGRADE_RECOVERY_REASON_INVALID" in source
    assert "UPGRADE_INPUT_ROOT" in source
    assert "UPGRADE_TRANSACTION_ROOT" in source
    assert "QTC_UPGRADE_RECONCILIATION_REQUIRED" in source
    assert "QTC_ACTIVE_TRANSACTION" in source
    assert "arbitrary command or destination" in source
    assert contract["recovery"]["trigger_reason_codes"] == [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
        "QTC_SERVICE_START_FAILED", "QTC_SLEEP_UNAVAILABLE",
        "QTC_SERVICE_PROTOCOL_POLICY_BINDING_INVALID",
        "QTC_CONTAINMENT_SUBPROCESS_INVOCATION_INVALID",
        "QTC_EXISTING_CONTAINMENT_BINDING_INVALID",
    ]
    assert any(item["mode"] == enrollment.UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
               for item in contract["recovery"]["supported_modes"])
    assert "production_access\": False" in source
    assert 'qualification_execution": "not_started"' in source
    assert "contracts/dev-storage/qtc-upgrade-contract.schema.json" in qtc.REQUIRED_BUNDLE_FILES
    assert "contracts/dev-storage/qtc-upgrade-state.schema.json" in qtc.REQUIRED_BUNDLE_FILES


def test_upgrade_contract_and_state_schemas_are_sanitized():
    import json

    contract = json.loads((ROOT / "contracts/dev-storage/qtc-upgrade-contract.schema.json").read_text())
    state = json.loads((ROOT / "contracts/dev-storage/qtc-upgrade-state.schema.json").read_text())
    assert contract["properties"]["mode"]["const"] == "protected-software-upgrade"
    assert contract["properties"]["owner_authorization"]["properties"]["approval_command"]["const"] == "authorize-upgrade"
    assert contract["properties"]["recovery"]["properties"]["trigger_status"]["const"] == "RECONCILIATION_REQUIRED"
    assert "supported_modes" in contract["properties"]["recovery"]["required"]
    assert contract["properties"]["recovery"]["properties"]["trigger_reason_codes"]["const"] == [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
        "QTC_SERVICE_START_FAILED", "QTC_SLEEP_UNAVAILABLE",
        "QTC_SERVICE_PROTOCOL_POLICY_BINDING_INVALID",
        "QTC_EXISTING_CONTAINMENT_BINDING_INVALID",
    ]
    assert contract["properties"]["bootstrap_refresh"]["properties"]["command"]["const"] == "refresh-upgrade-bootstrap"
    assert contract["properties"]["bootstrap_refresh"]["properties"]["candidate_entrypoint"]["const"].endswith(
        "/publisher/.candidate/source/scripts/dev/lite/qualification_host_enrollment.py")
    assert contract["properties"]["production_access"]["const"] is False
    assert state["properties"]["status"]["enum"]
    assert state["properties"]["qualification_execution"]["const"] == "not_started"


def test_upgrade_preserves_authority_epoch_and_delegated_identity():
    policy = {
        "authority_epoch": "new-epoch",
        "delegation_revision": "new-delegation",
        "delegated_authority": {
            "key_id": "new-key", "public_key": "n" * 64,
            "scope_digest": "s" * 64, "issued_by": "new-root",
            "service_uid": 2000, "socket": "/new.sock", "unit": "new.service",
        },
    }
    previous = {
        "authority_epoch": "old-epoch",
        "delegation_revision": "old-delegation",
        "delegated_authority": {
            "key_id": "old-key", "public_key": "o" * 64,
            "scope_digest": "p" * 64, "issued_by": "old-root",
            "service_uid": 2001, "socket": "/old.sock", "unit": "old.service",
        },
    }
    reconciled = enrollment._preserve_qtc_policy_continuity(policy, previous)
    assert reconciled["authority_epoch"] == "old-epoch"
    assert reconciled["delegation_revision"] == "old-delegation"
    assert reconciled["delegated_authority"] == previous["delegated_authority"]
    assert policy["authority_epoch"] == "new-epoch"


def test_upgrade_policy_continuity_is_finalized_before_qtc_signature():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    body = {
        "authority_epoch": "new-epoch",
        "delegation_revision": "new-delegation",
        "delegated_authority": {
            "key_id": "new-key", "public_key": "n" * 64,
            "scope_digest": "s" * 64, "issued_by": "new-root",
            "service_uid": 2000, "socket": "/new.sock", "unit": "old.service",
        },
        "signature": "",
    }
    previous = {
        "authority_epoch": "old-epoch",
        "delegation_revision": "old-delegation",
        "delegated_authority": {
            "key_id": "old-key", "public_key": "o" * 64,
            "scope_digest": "p" * 64, "issued_by": "old-root",
            "service_uid": 2001, "socket": "/old.sock", "unit": "old.service",
        },
    }

    signed_before_continuity = enrollment._signed(body, key)
    mutated_after_signature = enrollment._preserve_qtc_policy_continuity(
        signed_before_continuity, previous)
    with pytest.raises(qtc.QTCError, match="QTC_POLICY_SIGNATURE_INVALID"):
        qtc._verify_signature(
            mutated_after_signature, enrollment._public_hex(key),
            code="QTC_POLICY_SIGNATURE_INVALID")

    finalized = enrollment._sign_qtc_policy(body, key, previous)
    assert finalized["authority_epoch"] == "old-epoch"
    assert finalized["delegation_revision"] == "old-delegation"
    assert finalized["delegated_authority"] == previous["delegated_authority"]
    qtc._verify_signature(
        finalized, enrollment._public_hex(key), code="QTC_POLICY_SIGNATURE_INVALID")
