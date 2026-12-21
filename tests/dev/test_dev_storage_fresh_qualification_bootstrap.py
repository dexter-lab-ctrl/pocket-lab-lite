"""Fresh-install P3/P4 bootstrap and policy-binding lifecycle regressions."""
from pathlib import Path
import importlib.util
import sqlite3
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
LITE = ROOT / "scripts/dev/lite"
sys.path.insert(0, str(LITE))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import dev_storage_activation as activation
import dev_storage_anchor_service as anchor_service
import dev_storage_authority as authority
import dev_storage_policy as p
from dev_storage_receipts import open_store, lock
from dev_storage_trust_anchor import Client

spec = importlib.util.spec_from_file_location(
    "fresh_r01_driver", LITE / "run-r01-live-qualification.py")
driver = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(driver)


def _public(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def test_repository_p3_initializer_is_explicit_and_reused(monkeypatch, tmp_path):
    monkeypatch.setattr(p, "ROOT", tmp_path)
    monkeypatch.setattr(authority, "reject_tracked", lambda _path: None)
    (tmp_path / ".git").mkdir()

    first, _ = driver._repository_p3_evidence(tmp_path)
    second, marker = driver._repository_p3_evidence(tmp_path)

    assert first == "initialized"
    assert second == "reused"
    assert marker["repository"] == "dexter-lab-ctrl/pocket-lab-lite"
    assert (tmp_path / ".pocketlab-dev/storage-p3/approval-key").is_file()

    marker_path = tmp_path / ".pocketlab-dev/storage-p3/repository.json"
    marker_path.write_bytes(p.canonical({**marker, "workspace": "0" * 64}) + b"\n")
    with pytest.raises(driver.Blocked, match="QLI_P3_EVIDENCE_INVALID"):
        driver._repository_p3_evidence(tmp_path)


def test_p4_fresh_trust_bootstrap_is_exactly_replayable(monkeypatch, tmp_path):
    monkeypatch.setattr(p, "ROOT", tmp_path)
    monkeypatch.setattr(authority, "reject_tracked", lambda _path: None)
    (tmp_path / ".git").mkdir()
    authority.initialize_repository_evidence(
        tmp_path, intent="initialize:repository-p3-evidence")

    service_key = Ed25519PrivateKey.generate()
    local_workspace = None
    with open_store(tmp_path) as store:
        local_workspace = store.root
        authority.workspace_identity(tmp_path, local_workspace)
    # The enrolled C3 service is bound to the isolated QL-I workspace, not the
    # developer checkout that owns the P3 evidence domain.
    c3_workspace = "9" * 64
    ledger = anchor_service.Ledger.initialize(sqlite3.connect(":memory:"), c3_workspace)
    client = Client(_public(service_key),
                    lambda request: anchor_service.signed_response(ledger, service_key, request))
    qualifier = Ed25519PrivateKey.generate()
    public = _public(qualifier)
    intent = "trust-qualifier:" + __import__("hashlib").sha256(bytes.fromhex(public)).hexdigest()

    with open_store(tmp_path) as store, lock(store.domain):
        first = activation.provision_trust(
            store, tmp_path, public, intent, at="2026-12-21T00:00:00Z", client=client,
            workspace=c3_workspace)
        second = activation.provision_trust(
            store, tmp_path, public, intent, at="2026-12-21T00:01:00Z", client=client,
            workspace=c3_workspace)

    assert first["replayed"] is False
    assert second["replayed"] is True
    assert second["checkpoint_digest"] == first["checkpoint_digest"]
    with open_store(tmp_path) as store, lock(store.domain):
        # All subsequent P4 operations must reuse the explicitly recorded
        # enrolled workspace, not silently recompute the repository-local P3
        # workspace.
        assert activation._anchor_state(store, tmp_path)["workspace"] == c3_workspace
        assert activation._trust(store, tmp_path)["key"] == public
        monkeypatch.setattr(activation.anchor, "client_for", lambda _root: client)
        status = activation.trust_status(store, tmp_path)
        assert status["generation"] == 1
        assert status["anchor_checkpoint"] == first["checkpoint_digest"]
        other = _public(Ed25519PrivateKey.generate())
        other_intent = "trust-qualifier:" + __import__("hashlib").sha256(
            bytes.fromhex(other)).hexdigest()
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_TRUST_CHANGED"):
            activation.provision_trust(store, tmp_path, other, other_intent, client=client,
                                       workspace=c3_workspace)


def test_bootstrap_driver_composes_p3_initializer_and_p4_service(monkeypatch, tmp_path):
    """Exercise the source-owned bridge, including its exact replay path."""
    monkeypatch.setattr(p, "ROOT", tmp_path)
    monkeypatch.setattr(authority, "reject_tracked", lambda _path: None)
    (tmp_path / ".git").mkdir()

    service_key = Ed25519PrivateKey.generate()
    c3_workspace = "8" * 64
    ledger = anchor_service.Ledger.initialize(sqlite3.connect(":memory:"), c3_workspace)
    qualifier = Ed25519PrivateKey.generate()
    qualifier_public = _public(qualifier)
    policy = {
        "workspace": c3_workspace,
        "authority": {"evidence_public_key": qualifier_public},
        "c3": {"public_key": _public(service_key), "socket": "/run/c3.sock",
                "service_uid": 993},
    }
    monkeypatch.setattr(driver, "load", lambda: (policy, "d" * 64))
    monkeypatch.setattr(driver, "require_complete_qli_policy", lambda _value: None)
    monkeypatch.setattr(
        driver, "_socket_exchange",
        lambda _root, _path, request, expected_uid=None:
            anchor_service.signed_response(ledger, service_key, request),
    )

    first = driver.bootstrap_fresh(tmp_path)
    second = driver.bootstrap_fresh(tmp_path)

    assert first["status"] == "P4_TRUST_BOOTSTRAPPED"
    assert first["p3_evidence"] == "initialized"
    assert second["status"] == "P4_TRUST_BOOTSTRAP_REUSED"
    assert second["p3_evidence"] == "reused"
    assert second["p4"]["checkpoint_digest"] == first["p4"]["checkpoint_digest"]
    assert "bind-fresh-anchor --json" in first["next_operation"]


def test_fresh_anchor_policy_binding_changes_only_actual_checkpoint(monkeypatch):
    import qualification_host_enrollment as enrollment
    import dev_storage_r01_live_policy as live_policy

    workspace = "a" * 64
    empty_digest = p.digest({"workspace": workspace, "sequence": 0, "state": "empty"})
    qli = {"workspace": workspace,
           "anchor": {"sequence": 1, "checkpoint_digest": empty_digest},
           "unchanged": {"source": "fixed"}}
    qtc = {"qli_policy_digest": p.digest(qli),
           "resource_scope": {"qli_policy_digest": p.digest(qli)},
           "signature": "old"}
    checkpoint = {
        "workspace": workspace, "sequence": 1, "previous": None,
        "previous_record": None, "scope": "trust", "transition": "bootstrap",
        "activation_generation": 0, "trust_generation": 1, "revoked": False,
        "state": {"workspace": workspace,
                   "trust": {"generation": 1, "head": "b" * 64}, "scopes": {}},
    }
    checkpoint["state_digest"] = p.digest(checkpoint["state"])

    monkeypatch.setattr(enrollment.qtc, "_validate_policy", lambda *_args, **_kwargs: {})
    monkeypatch.setattr(enrollment, "_sign_qtc_policy",
                        lambda body, _key, previous=None: {**body, "signature": "new"})
    monkeypatch.setattr(live_policy, "parse", lambda _raw: None)
    monkeypatch.setattr(enrollment, "require_complete_qli_policy", lambda _value: None)

    next_qli, next_qtc, reused = enrollment._fresh_anchor_policy_pair(
        qli, qtc, checkpoint, root_key=object())

    assert reused is False
    assert next_qli["anchor"]["checkpoint_digest"] == p.digest(checkpoint)
    assert next_qli["unchanged"] == qli["unchanged"]
    assert next_qtc["qli_policy_digest"] == p.digest(next_qli)
    assert next_qtc["resource_scope"]["qli_policy_digest"] == p.digest(next_qli)

    invalid = {**checkpoint, "transition": "activated"}
    with pytest.raises(enrollment.EnrollmentError, match="QTC_FRESH_ANCHOR_CHECKPOINT_INVALID"):
        enrollment._fresh_anchor_policy_pair(qli, qtc, invalid, root_key=object())

    malformed = {**checkpoint, "state": {"workspace": workspace, "trust": "not-an-object",
                                          "scopes": {}}}
    with pytest.raises(enrollment.EnrollmentError, match="QTC_FRESH_ANCHOR_CHECKPOINT_INVALID"):
        enrollment._fresh_anchor_policy_pair(qli, qtc, malformed, root_key=object())


def test_fresh_establishment_task_keeps_fixed_enrollment_entrypoint_no_argument():
    taskfile = (ROOT / "Taskfile.yml").read_text(encoding="utf-8")
    assert "lite:dev:qualification:fresh-establish" in taskfile
    assert "run-r01-live-qualification.py establish" in taskfile
    assert "lite:dev:qualification:fresh-qualify" in taskfile
    assert "/bootstrap/qli-enroll bind-fresh-anchor" not in taskfile
    source = (ROOT / "scripts/dev/lite/run-r01-live-qualification.py").read_text(encoding="utf-8")
    assert "FRESH_ANCHOR_ENTRYPOINT" in source
    assert '"bind-fresh-anchor", "--json"' in source
    assert "/bootstrap/qli-enroll" in source
    import json
    schema = json.loads((ROOT / "contracts/dev-storage/qtc-fresh-anchor-binding-state.schema.json").read_text())
    assert schema["properties"]["schema_version"]["const"] == (
        "pocketlab-lite.qtc-fresh-anchor-binding/v1")
    import qualification_trust_capsule as qtc
    assert "contracts/dev-storage/qtc-fresh-anchor-binding-state.schema.json" in qtc.REQUIRED_BUNDLE_FILES


def test_fresh_establishment_driver_composes_fixed_enrollment_bootstrap_and_binding(monkeypatch, tmp_path):
    calls = []

    def fixed(*arguments, enrollment=False):
        calls.append((arguments, enrollment))
        if enrollment:
            return 2, {"status": "ENROLLMENT_RECONCILIATION_REQUIRED",
                        "reason_codes": ["QTC_FRESH_ANCHOR_BOOTSTRAP_REQUIRED"]}
        return 0, {"status": "FRESH_ANCHOR_BOUND", "reason_codes": []}

    monkeypatch.setattr(driver, "_fixed_protected_result", fixed)
    monkeypatch.setattr(driver, "bootstrap_fresh", lambda _root: {
        "status": "P4_TRUST_BOOTSTRAPPED", "production_access": False,
        "qualification_execution": "not_started", "sanitized": True,
    })

    report = driver.establish_fresh(tmp_path)

    assert report["status"] == "FRESH_ESTABLISHMENT_COMPLETE"
    assert calls == [((), True), (("bind-fresh-anchor", "--json"), False)]
    assert report["qualification_execution"] == "not_started"


def test_fresh_establishment_driver_rejects_unrelated_enrollment_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(driver, "_fixed_protected_result", lambda **_kwargs: (
        2, {"status": "ENROLLMENT_BLOCKED", "reason_codes": ["QTC_POLICY_INVALID"]}))
    with pytest.raises(driver.Blocked, match="QTC_POLICY_INVALID"):
        driver.establish_fresh(tmp_path)


def test_fixed_enrollment_wrapper_is_consumed_without_bypassing_no_argument_entrypoint(monkeypatch):
    observed = {}

    class Result:
        returncode = 2
        stdout = "Status | ENROLLMENT_RECONCILIATION_REQUIRED\nReason codes | QTC_FRESH_ANCHOR_BOOTSTRAP_REQUIRED\n"
        stderr = ""

    def run(command, **kwargs):
        observed["command"] = command
        observed["kwargs"] = kwargs
        return Result()

    monkeypatch.setattr(driver.subprocess, "run", run)
    status, value = driver._fixed_protected_result(enrollment=True)

    assert status == 2
    assert value == {
        "status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "reason_codes": ["QTC_FRESH_ANCHOR_BOOTSTRAP_REQUIRED"],
    }
    assert observed["command"] == [
        "sudo", "-n", "/bin/sh", "-c",
        f"umask 077; exec {driver.FIXED_ENROLLMENT_ENTRYPOINT}",
    ]
    assert observed["kwargs"]["env"]["PYTHONDONTWRITEBYTECODE"] == "1"


def test_fresh_qualify_delegates_to_existing_guarded_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(driver, "establish_fresh", lambda _root: {
        "status": "FRESH_ESTABLISHMENT_COMPLETE", "production_access": False,
        "qualification_execution": "not_started", "sanitized": True,
    })
    monkeypatch.setattr(driver, "orchestrate", lambda _root: {
        "status": "complete", "execution_authorization": False,
        "production_access": False, "sanitized": True,
    })

    report = driver.fresh_qualify(tmp_path)

    assert report["status"] == "FRESH_QUALIFICATION_COMPLETE"
    assert report["establishment"]["status"] == "FRESH_ESTABLISHMENT_COMPLETE"
