"""Bounded source regressions for QTC Stage Zero Owner enrollment."""
from __future__ import annotations

import ast
from pathlib import Path
import sys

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
    assert "sudo" not in source.lower()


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
