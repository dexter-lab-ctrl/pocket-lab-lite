"""Authored P4 summary authority regression fixtures. No live producer or NAS."""
from contextlib import ExitStack
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_summary_authority as summary
import dev_storage_profiles as profiles
import dev_storage_browser as browser
from dev_storage_authority import initialize_repository_evidence, registered_authority
from dev_storage_receipts import open_store, lock

AT = "2026-12-06T00:00:00Z"
PID = "browser-tests"


@pytest.fixture
def repository(tmp_path, monkeypatch):
    # Isolated synthetic repository identity. No production or historical data.
    monkeypatch.setattr(p, "ROOT", tmp_path)
    monkeypatch.setattr(summary, "reject_tracked", lambda path: None)
    monkeypatch.setattr("dev_storage_authority.reject_tracked", lambda path: None)
    monkeypatch.setattr(browser, "reject_tracked", lambda path: None)
    monkeypatch.setattr(browser, "_git_identity", lambda root: {"head_sha": "a" * 40})
    (tmp_path / ".git").mkdir()
    initialize_repository_evidence(tmp_path, intent="initialize:repository-p3-evidence")
    return tmp_path


def signed_evidence(repository, store, *, at=AT, nonce="a", private=None, capability=None, artifact_class="deterministic-completion-summary"):
    from datetime import timedelta
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    import hashlib

    if private is None:
        private = Ed25519PrivateKey.generate()
        key = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        key_id = hashlib.sha256(key).hexdigest()
        summary.trust_qualifier(repository, store, key.hex(), "trust-qualifier:" + key_id)
    else:
        key = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        key_id = hashlib.sha256(key).hexdigest()
    rows = [{"scenario_id": "Q" + str(i), "result": "passed", "evidence_digest": p.digest([nonce, i])} for i in range(13)]
    body = {"schema_version": "pocketlab-lite.p4-qualification-evidence/v1",
            "key_id": key_id, "binding": summary._binding(repository, store, PID, capability, artifact_class),
            "issued_at": at, "expires_at": p.utc((p.instant(at) + timedelta(days=1)).isoformat()),
            "origin": "independent-qualification", "scenarios": rows, "manifest_digest": p.digest(rows)}
    return {"body": body, "signature": private.sign(p.canonical(body)).hex()}, private


def test_new_summary_default_disabled_and_activation_is_specific(repository, monkeypatch):
    monkeypatch.setattr(summary, 'now_utc', lambda: AT)
    with browser.managed_run(repository) as (run, result):
        result["exit_code"] = 0
    authority = registered_authority(repository, PID)
    with open_store(repository) as store, lock(store.domain):
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            authority.owner(store, run.name)
        with pytest.raises(p.PolicyError, match="P4_SIGNED_QUALIFICATION_REQUIRED"):
            summary.activate(repository, store, PID, "a" * 64, "wrong", AT)
        evidence, _ = signed_evidence(repository, store)
        with pytest.raises(p.PolicyError, match="P4_EXPLICIT_ACTIVATION_REQUIRED"):
            summary.activate(repository, store, PID, evidence, "wrong", AT)
        activation = summary.activate(repository, store, PID, evidence,
                                      "activate:" + PID + ":" + p.digest(evidence), AT)
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            registered_authority(repository, "pocketlab-lite.docs-playwright").admit(store)
        owner = authority.owner(store, run.name)
        with ExitStack() as stack:
            authority.coordinate(stack, store)
            source = authority.source(stack, store, owner)
            facts, refs = authority.facts(owner, source, browser.now_utc())
            assert facts["reference_complete"] is True and refs == []
            assert source["snapshot"]["members"] == authority.members(owner)
            assert authority.capabilities == {"archive", "restore", "recover"}
            with pytest.raises(p.PolicyError, match="P4_SUMMARY_QUARANTINE_UNSUPPORTED"):
                authority.source(stack, store, owner, quarantine=True)
        summary.revoke(repository, store, PID, activation["activation_id"],
                       "revoke:" + PID + ":" + activation["activation_id"], AT)
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            authority.admit(store)


def test_changed_summary_and_copied_owner_fail_closed(repository, monkeypatch):
    monkeypatch.setattr(summary, 'now_utc', lambda: AT)
    with browser.managed_run(repository) as (run, result):
        result["exit_code"] = 0
    with open_store(repository) as store, lock(store.domain):
        evidence, _ = signed_evidence(repository, store)
        summary.activate(repository, store, PID, evidence,
                         "activate:" + PID + ":" + p.digest(evidence), AT)
        authority = registered_authority(repository, PID)
        owner = authority.owner(store, run.name)
        path = repository / authority.base / run.name / "summary.json"
        path.write_bytes(b"changed")
        with ExitStack() as stack, pytest.raises(p.PolicyError, match="P4_SUMMARY_PAYLOAD_CHANGED"):
            authority.source(stack, store, owner)


def test_profiles_bind_exact_small_shape_and_deny_larger_execution():
    members = [{"name": "summary.json", "type": "file", "size": 256, "sha256": "a" * 64}]
    value = profiles.select(PID, members)
    profiles.admit(PID, members, value)
    with pytest.raises(p.PolicyError, match="P4_PROFILE_AUTHORITY_UNSUPPORTED"):
        profiles.admit(PID, members, profiles.binding(profiles.COMPRESSED))
    with pytest.raises(p.PolicyError, match="P4_PROFILE_SHAPE_UNSUPPORTED"):
        profiles.select(PID, [{**members[0], "size": 4097}])
    large = profiles.preflight(profiles.COMPRESSED, member_count=1,
        largest_file=3 * profiles.GIB, total_bytes=3 * profiles.GIB,
        inventory_bytes=256, depth=0, path_length=30)
    assert large["execution_authorization"] is False
    assert large["reasons"] == ["P4_PROFILE_SYNTHETIC_SCOPE_ONLY"]
    oversized = profiles.preflight(profiles.COMPRESSED, member_count=1,
        largest_file=5 * profiles.GIB, total_bytes=5 * profiles.GIB,
        inventory_bytes=256, depth=0, path_length=30)
    assert "P4_PROFILE_MAX_FILE_BYTES" in oversized["reasons"]


@pytest.mark.parametrize("command", ["approve", "apply"])
def test_cli_binds_existing_plan_to_exact_producer_run_action(command):
    import dev_storage_manager as cli

    plan = {"producer_id": PID, "producer_run_id": "a" * 32,
            "action": "archive", "destination": {"reference": None}}
    base = [command, "--producer-id", PID, "--producer-run-id", "a" * 32]
    cli.bind_plan_selection(plan, cli.parser().parse_args(base))
    for flags, code in [
        (["--producer-run-id", "b" * 32], "P4_PLAN_RUN_MISMATCH"),
        (["--producer-id", "pocketlab-lite.docs-playwright"], "P4_PLAN_PRODUCER_MISMATCH"),
        (["--action", "restore"], "P4_PLAN_ACTION_MISMATCH"),
        (["--reference", "c" * 64], "P4_PLAN_REFERENCE_MISMATCH"),
    ]:
        with pytest.raises(p.PolicyError, match=code):
            cli.bind_plan_selection(plan, cli.parser().parse_args(base + flags))
    with pytest.raises(p.PolicyError, match="P4_PRODUCER_RUN_REQUIRED"):
        cli.bind_plan_selection(plan, cli.parser().parse_args([command, "--producer-id", PID]))


def test_signed_evidence_expiry_renewal_and_replay(repository, monkeypatch):
    monkeypatch.setattr(summary, "now_utc", lambda: AT)
    with open_store(repository) as store, lock(store.domain):
        evidence, private = signed_evidence(repository, store)
        bad = {**evidence, "signature": "0" * 128}
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_SIGNATURE_INVALID"):
            summary.activate(repository, store, PID, bad, "activate:" + PID + ":" + p.digest(bad), AT)
        first = summary.activate(repository, store, PID, evidence, "activate:" + PID + ":" + p.digest(evidence), AT)
        authority = registered_authority(repository, PID)
        assert authority.admit(store) == first["activation_id"]
        later = "2026-12-06T01:00:00Z"
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_EVIDENCE_REPLAY"):
            summary.activate(repository, store, PID, evidence,
                "renew:" + PID + ":" + first["activation_id"] + ":" + p.digest(evidence), later,
                previous=first["activation_id"])
        fresh, _ = signed_evidence(repository, store, at=later, nonce="b", private=private)
        renewed = summary.activate(repository, store, PID, fresh,
            "renew:" + PID + ":" + first["activation_id"] + ":" + p.digest(fresh), later,
            previous=first["activation_id"])
        monkeypatch.setattr(summary, "now_utc", lambda: later)
        assert authority.admit(store) == renewed["activation_id"]
        monkeypatch.setattr(summary, "now_utc", lambda: "2026-12-08T00:00:00Z")
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_EXPIRED_OR_FUTURE"):
            authority.admit(store)


def test_v3_restore_destination_is_producer_scoped_and_legacy_unchanged():
    import dev_storage_planning as planning
    run = "a" * 32
    version = "pocketlab-lite.dev-storage-plan/v3"
    assert planning.restore_target(PID, run, version=version) != planning.restore_target("pocketlab-lite.docs-playwright", run, version=version)
    assert planning.restore_target(PID, run, version="pocketlab-lite.dev-storage-plan/v2") == run + ".payload"
    assert planning.authority_binding(PID, run, "b" * 64)["activation_id"] == "b" * 64


def test_historical_activation_after_revocation_only_for_original_time(repository, monkeypatch):
    import dev_storage_activation as lifecycle
    monkeypatch.setattr(summary, "now_utc", lambda: AT)
    with open_store(repository) as store, lock(store.domain):
        evidence, _ = signed_evidence(repository, store)
        first = summary.activate(repository, store, PID, evidence,
            "activate:" + PID + ":" + p.digest(evidence), AT)
        later = "2026-12-06T01:00:00Z"
        summary.revoke(repository, store, PID, first["activation_id"],
            "revoke:" + PID + ":" + first["activation_id"], later)
        expected = summary._binding(repository, store, PID)
        assert lifecycle.historical_admission(store, repository, PID, expected, first["activation_id"], AT) == first["activation_id"]
        with pytest.raises(p.PolicyError, match="P4_RECOVERY_ACTIVATION_INVALID"):
            lifecycle.historical_admission(store, repository, PID, expected, first["activation_id"], later)
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            registered_authority(repository, PID).admit(store)


def test_summary_reference_contract_and_hold(repository, monkeypatch):
    monkeypatch.setattr(summary, "now_utc", lambda: AT)
    with browser.managed_run(repository) as (run, result):
        result["exit_code"] = 0
    authority = registered_authority(repository, PID)
    with open_store(repository) as store, lock(store.domain):
        status = authority.reference_status(store, run.name)
        assert status["state"] == "complete_empty"
        with pytest.raises(p.PolicyError, match="P4_EXPLICIT_HOLD_REQUIRED"):
            authority.reference_status(store, run.name, kind="pin", intent="wrong", at=AT)
        held = authority.reference_status(store, run.name, kind="pin",
            intent="hold:" + PID + ":" + run.name + ":pin", at=AT)
        assert held["state"] == "complete_with_references"
        assert "pin" in held["holds"]
        assert authority.reference_status(store, run.name)["holds"] == held["holds"]
        evidence, _ = signed_evidence(repository, store)
        summary.activate(repository, store, PID, evidence, "activate:" + PID + ":" + p.digest(evidence), AT)
        owner = authority.owner(store, run.name)
        with ExitStack() as stack:
            source = authority.source(stack, store, owner)
            facts, _ = authority.facts(owner, source, AT)
            assert facts["signals"]["operator_pin"] is True
        (repository / authority.base / run.name / "unexpected").write_text("unknown")
        with pytest.raises(p.PolicyError, match="P4_REFERENCE_SCOPE_UNCERTAIN"):
            authority.owner(store, run.name)


def test_missing_reference_closure_does_not_adopt_previous_summary(repository):
    with browser.managed_run(repository) as (run, result):
        result["exit_code"] = 0
    authority = registered_authority(repository, PID)
    (repository / authority.base / run.name / "reference-closure.json").unlink()
    with open_store(repository) as store, lock(store.domain):
        with pytest.raises(FileNotFoundError):
            authority.reference_status(store, run.name)


def test_browser_exception_after_success_does_not_publish_summary(repository):
    with pytest.raises(RuntimeError):
        with browser.managed_run(repository) as (run, result):
            result["exit_code"] = 0
            raise RuntimeError("synthetic interruption")
    assert not (repository / summary.PRODUCERS[PID] / run.name).exists()


def test_independent_capability_and_class_admission(repository, monkeypatch):
    import dev_storage_activation as lifecycle
    monkeypatch.setattr(summary, "now_utc", lambda: AT)
    with open_store(repository) as store, lock(store.domain):
        evidence, private = signed_evidence(repository, store, capability="archive")
        first = summary.activate(repository, store, PID, evidence,
            "activate:" + PID + ":archive:" + p.digest(evidence), AT, capability="archive")
        authority = registered_authority(repository, PID)
        with authority.operation("archive"):
            assert authority.admit(store) == first["activation_id"]
        with authority.operation("restore"), pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            authority.admit(store)
        report = registered_authority(repository, PID, artifact_class=lifecycle.REPORT_CLASS)
        with report.operation("archive"), pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            report.admit(store)
        restore, _ = signed_evidence(repository, store, private=private, capability="restore", nonce="r")
        second = summary.activate(repository, store, PID, restore,
            "activate:" + PID + ":restore:" + p.digest(restore), AT, capability="restore")
        summary.revoke(repository, store, PID, first["activation_id"],
            "revoke:" + PID + ":archive:" + first["activation_id"], AT, capability="archive")
        with authority.operation("restore"):
            assert authority.admit(store) == second["activation_id"]
        with authority.operation("archive"), pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            authority.admit(store)


def test_dual_signed_rotation_retains_historical_generation(repository):
    import dev_storage_activation as lifecycle
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    with open_store(repository) as store, lock(store.domain):
        evidence, private = signed_evidence(repository, store, capability="archive")
        first = summary.activate(repository, store, PID, evidence,
            "activate:" + PID + ":archive:" + p.digest(evidence), AT, capability="archive")
        replacement = Ed25519PrivateKey.generate()
        later = "2026-12-06T01:00:00Z"
        key = replacement.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
        body = lifecycle.rotation_binding(store, repository, key, later)
        event = {"body": body, "old_signature": private.sign(p.canonical(body)).hex(),
                 "new_signature": replacement.sign(p.canonical(body)).hex()}
        bad = {**event, "new_signature": "0" * 128}
        def intent(item):
            return "rotate-qualifier:" + body["old_key_id"] + ":" + body["new_key_id"] + ":" + p.digest(item)
        with pytest.raises(p.PolicyError, match="P4_TRUST_ROTATION_SIGNATURE_INVALID"):
            summary.rotate_qualifier(repository, store, bad, intent(bad), later)
        summary.rotate_qualifier(repository, store, event, intent(event), later)
        assert lifecycle.trust_status(store, repository)["generation"] == 2
        binding = summary._binding(repository, store, PID, "archive")
        assert lifecycle.historical_admission(store, repository, PID, binding, first["activation_id"], AT, capability="archive") == first["activation_id"]
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_BINDING_CHANGED"):
            lifecycle.admit(store, repository, PID, binding, later, capability="archive")
        with pytest.raises(p.PolicyError, match="P4_TRUST_ROTATION_REPLAY_OR_CLOCK"):
            summary.rotate_qualifier(repository, store, event, intent(event), later)


def test_report_derivative_requires_separate_activation_and_exact_tree(repository, monkeypatch):
    import json
    import dev_storage_report_authority as report
    import dev_storage_activation as lifecycle
    import dev_storage_planning as planning
    monkeypatch.setattr(report, "reject_tracked", lambda path: None)
    monkeypatch.setattr(summary, "now_utc", lambda: AT)
    with browser.managed_run(repository) as (run, result):
        projection = {"schema_version": report.PROJECTION, "producer_id": PID,
                      "run_id": run.name, "outcome": "passed",
                      "rows": [{"test_id": "a" * 64, "project": "mocked-desktop", "status": "passed", "retry": 0}]}
        path = run / "reports" / report.PROJECTION_NAME
        path.write_text(json.dumps(projection))
        path.chmod(0o600)
        result["exit_code"] = 0
    authority = registered_authority(repository, PID, artifact_class=lifecycle.REPORT_CLASS)
    with open_store(repository) as store, lock(store.domain):
        assert authority.reference_status(store, run.name)["state"] == "complete_empty"
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            authority.admit(store)
        evidence, _ = signed_evidence(repository, store, capability="archive", artifact_class=lifecycle.REPORT_CLASS)
        label = PID + ":" + lifecycle.REPORT_CLASS + ":archive"
        summary.activate(repository, store, PID, evidence, "activate:" + label + ":" + p.digest(evidence), AT,
                         capability="archive", artifact_class=lifecycle.REPORT_CLASS)
        with authority.operation("archive"), ExitStack() as stack:
            authority.coordinate(stack, store)
            owner = authority.owner(store, run.name)
            source = authority.source(stack, store, owner)
            assert profiles.select(PID, source["snapshot"]["members"], profiles.TREE) == profiles.binding(profiles.TREE)
            assert len(source["snapshot"]["members"]) == 3
            assert authority.facts(owner, source, AT)[0]["measurement"]["measured_scope"] == "subtree"
            version = "pocketlab-lite.dev-storage-plan/v3"
            assert planning.restore_target(PID, run.name, version=version, profile=profiles.TREE) != planning.restore_target(PID, run.name, version=version)
        payload = repository / authority.base / run.name / "report" / ("test-" + "a" * 64 + "-0.json")
        payload.write_text("changed")
        with authority.operation("archive"), ExitStack() as stack:
            owner = authority.owner(store, run.name)
            with pytest.raises(p.PolicyError, match="P4_REPORT_PAYLOAD_CHANGED"):
                authority.source(stack, store, owner)
