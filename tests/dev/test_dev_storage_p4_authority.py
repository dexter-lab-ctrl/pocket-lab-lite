"""Authored P4 summary authority regression fixtures. No live producer or NAS."""
from contextlib import ExitStack
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_summary_authority as summary
import dev_storage_profiles as profiles
import dev_storage_browser as browser
import dev_storage_case_evidence as case_evidence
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
    # The synthetic repository is not a P5 capacity/admission fixture. Keep
    # producer setup isolated; real P4 authority and P5 accounting are not mocked.
    import dev_storage_admission as admission
    def isolated_setup(root, producer, paths=(), *, scope=None, recovery=False):
        assert Path(root) == tmp_path
        return {"reservation_id": None, "execution_authorization": False}
    monkeypatch.setattr(admission, "require_if_selected", isolated_setup)
    (tmp_path / ".git").mkdir()
    initialize_repository_evidence(tmp_path, intent="initialize:repository-p3-evidence")
    # A synthetic test-only case catalog and Git identity. Actual receipt and
    # manifest cryptographic verification are exercised; no production scope
    # is marked complete and no real producer qualification is represented.
    monkeypatch.setattr(case_evidence, "source_identity", lambda root: ("a" * 40, "b" * 40))
    monkeypatch.setattr(case_evidence, "load_catalog", lambda: synthetic_case_catalog())
    monkeypatch.setattr(case_evidence, "historical_contract",
                        lambda root, body, name: synthetic_case_catalog() if name == case_evidence.CATALOG
                        else p.load_json(p.CONTRACT / name))
    # Explicitly synthetic Git-object boundary; cryptographic receipt checks remain real.
    monkeypatch.setattr(case_evidence, "validate_historical_schema",
                        lambda root, body, name, value: p.validate_schema(name, value))
    monkeypatch.setattr(case_evidence, "historical_schema_digest",
                        lambda root, body: body["binding"]["contract_digest"])
    def historical_binding(root, body, *, include_profile=False):
        binding = body["binding"]
        result = {k: binding[k] for k in ("integration_digest", "profile_digest")}
        return (result, profiles.PROFILES[binding["profile_id"]]) if include_profile else result
    monkeypatch.setattr(case_evidence, "historical_implementation_binding", historical_binding)
    from dev_storage_trust_anchor import Client
    import dev_storage_trust_anchor as anchor
    from dev_storage_anchor_service import Ledger, signed_response
    import sqlite3
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from dev_storage_fs import absolute_dir
    from dev_storage_authority import workspace_identity
    with absolute_dir(tmp_path) as fd:
        workspace = workspace_identity(tmp_path, fd)
    key = Ed25519PrivateKey.generate()
    connection = sqlite3.connect(":memory:")
    ledger = Ledger.initialize(connection, workspace)
    client = Client(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                    lambda request: signed_response(ledger, key, request))
    def approve_rotation(event, old):
        import dev_storage_anchor_service as service
        at = event["body"]["at"]
        monkeypatch.setattr(service, "now_utc", lambda: at)
        current = ledger.state()[0]
        review_body = {"schema_version": "pocketlab-lite.p4-anchor-rotation-review/v1",
                       "workspace": workspace, "previous_checkpoint": p.digest(current),
                       "old_public_key": old.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                       "event": event, "reviewed_at": at}
        review = {"body": review_body, "signature": key.sign(p.canonical(review_body)).hex()}
        return ledger.authorize_rotation(review, key, "authorize-reviewed-rotation:" + p.digest(review))
    client.approve_test_rotation = approve_rotation
    monkeypatch.setattr(anchor, "client_for", lambda root: client)
    monkeypatch.setattr(summary.activation, "now_utc", lambda: "2026-12-07T00:00:00Z")
    return tmp_path


def synthetic_case_catalog():
    groups = case_evidence.GROUPS
    case_ids = {
        group: (["Q4-005", "Q4-006"] if group == "Q4" else [group + "-999"])
        for group in groups
    }
    cases = [{"case_id": case_id, "scenario_id": group,
              "producer": "all", "artifact_class": "all", "capability": "all",
              "profile": "all", "fixture": "synthetic verifier fixture " + group,
              "requirements": ["P4.0"], "preconditions": "Synthetic isolated fixture only",
              "command": ["synthetic-fixture"], "expected_evidence": "Synthetic verifier input",
              "safety": "Test-only", "cleanup": "Fixture-owned only", "recovery": "Fixture only",
              "receipt_contract": "p4-qualification-case-receipt",
              "execution_status": "AUTHORED — NOT EXECUTED",
              "expected_outcome": "exit_zero",
              "resource_budget": {"seconds": 1, "output_bytes": 4096}}
             for group in groups for case_id in case_ids[group]]
    scopes = []
    for producer in profiles.REAL_PRODUCERS:
        for artifact_class in sorted(profiles.classes_for(producer)):
            profile = summary.activation.CLASS_PROFILES[artifact_class]
            for capability in (None, "archive", "restore"):
                scopes.append({"producer_id": producer, "artifact_class": artifact_class,
                    "capabilities": summary.activation.expected_scope(capability),
                    "profile_id": profile, "source_coverage": "complete",
                    "case_ids": [case["case_id"] for case in cases]})
    return {"schema_version": "pocketlab-lite.p4-qualification-case-catalog/v1",
            "status": "AUTHORED — NOT EXECUTED", "cases": cases, "scopes": scopes,
            "assurance_profiles": [{
                "profile": "enhanced", "classification": "ENHANCED_REQUIRED",
                "case_ids": [case["case_id"] for case in cases],
            }]}



def signed_evidence(repository, store, *, at=AT, nonce="a", private=None, capability=None, artifact_class="deterministic-completion-summary"):
    from datetime import timedelta
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    import hashlib

    if private is None:
        private = Ed25519PrivateKey.generate()
        key = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        key_id = hashlib.sha256(key).hexdigest()
        summary.trust_qualifier(repository, store, key.hex(), "trust-qualifier:" + key_id, at=at)
    else:
        key = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        key_id = hashlib.sha256(key).hexdigest()
    binding = summary._binding(repository, store, PID, capability, artifact_class)
    catalog = case_evidence.load_catalog()
    run_id = p.digest([nonce, binding, at])[:32]
    receipts = []
    for case in case_evidence.required_cases(binding, catalog).values():
        observed = {"exit_code": 0, "elapsed_ms": 1, "output_bytes": 0,
                    "output_digest": hashlib.sha256(b"").hexdigest(), "output_complete": True}
        # Synthetic signed-envelope unit fixture; not real qualification evidence.
        budget = case_evidence.resource_limits(case)
        cap = {"filesystem_identity": "d" * 64, "free_bytes": budget["free_bytes_reserve"],
               "free_inodes": budget["free_inode_reserve"]}
        observed["resources"] = {"schema_version": "pocketlab-lite.p4-case-resources/v1",
            "scope_identity": "e" * 64, "cpu_usec": 1, "peak_memory_bytes": 1,
            "peak_processes": 1, "oom_kills": 0, "process_limit_events": 0,
            "population_drained": True, "capacity_samples": 2,
            "capacity_before": [cap, cap], "capacity_minimum_sampled": [cap, cap],
            "temporary_peak_bytes": None, "archive_restore_peak_bytes": None,
            "filesystem_peak_status": "unavailable_shared_filesystem",
            "memory_limit_bytes": budget["memory_bytes"], "process_limit": budget["processes"]}
        row = {"schema_version": "pocketlab-lite.p4-qualification-case-receipt/v1",
               "binding": binding, "source_head": "a" * 40, "source_tree": "b" * 40,
               "qualification_run_id": run_id, "scenario_id": case["scenario_id"],
               "case_id": case["case_id"], "definition_digest": p.digest(case),
               "fixture_digest": p.digest(case["fixture"]), "executor_id": key_id,
               "assurance_profile": "enhanced",
               "assurance_classification": "ENHANCED_REQUIRED",
               "started_at": at, "completed_at": at, "result": "passed",
               "expected_outcome": "exit_zero", "evidence_payload": observed,
               "evidence_payload_digest": p.digest(observed),
               "previous_receipt": p.digest(receipts[-1]) if receipts else None}
        receipts.append({"body": row, "signature": private.sign(p.canonical(row)).hex()})
    rows = case_evidence.group_rows(receipts)
    body = {"schema_version": case_evidence.VERSION,
            "key_id": key_id, "binding": binding, "source_head": "a" * 40,
            "source_tree": "b" * 40, "qualification_run_id": run_id,
            "case_catalog_digest": p.digest(catalog), "executor_id": key_id,
            "issued_at": at, "expires_at": p.utc((p.instant(at) + timedelta(days=1)).isoformat()),
            "origin": "independent-qualification", "scenarios": rows, "manifest_digest": p.digest(rows)}
    envelope = {"body": body, "signature": private.sign(p.canonical(body)).hex()}
    bundle = {"schema_version": "pocketlab-lite.p4-qualification-case-bundle/v1",
              "qualification_run_id": run_id, "receipts": receipts}
    case_evidence.publish_bundle(store, envelope, bundle)
    return envelope, private


def test_new_summary_default_disabled_and_activation_is_specific(repository, monkeypatch):
    monkeypatch.setattr(summary, 'now_utc', lambda: AT)
    with browser.managed_run(repository) as (run, result):
        browser.children.run_child(run, result, [sys.executable, "-c", "pass"], cwd=repository, env={})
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
        browser.children.run_child(run, result, [sys.executable, "-c", "pass"], cwd=repository, env={})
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


def test_docs_source_run_requires_private_leaf_not_shared_parents(tmp_path):
    """P1A's shared evidence namespace may be 755; each run remains private."""
    from dev_storage_fs import absolute_dir

    run = "a" * 32
    leaf = tmp_path / ".pocketlab-dev" / "validation" / "docs-scratch" / "runs" / run
    leaf.mkdir(parents=True, mode=0o755)
    leaf.chmod(0o700)

    with absolute_dir(tmp_path) as root_fd, summary._private_docs_run(root_fd, run) as run_fd:
        assert os.fstat(run_fd).st_uid == os.geteuid()
        assert os.stat(leaf).st_mode & 0o077 == 0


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
        browser.children.run_child(run, result, [sys.executable, "-c", "pass"], cwd=repository, env={})
    authority = registered_authority(repository, PID)
    with open_store(repository) as store, lock(store.domain):
        status = authority.reference_status(store, run.name)
        assert status["state"] == "complete_empty"
        view = status["shared_reference"]
        assert view["body"]["external_reader_closure"] == "unproven"
        assert view["body"]["boundary"] == "registered-copy-only-derivative"
        assert view["digest"] == p.digest(view["body"])
        with pytest.raises(p.PolicyError, match="P4_EXPLICIT_HOLD_REQUIRED"):
            authority.reference_status(store, run.name, kind="pin", intent="wrong", at=AT)
        held = authority.reference_status(store, run.name, kind="pin",
            intent="hold:" + PID + ":" + run.name + ":pin", at=AT)
        assert held["state"] == "complete_with_references"
        assert "pin" in held["holds"]
        assert held["shared_reference"]["digest"] != view["digest"]
        assert held["shared_reference"]["body"]["holds"] == held["holds"]
        assert held["shared_reference"]["body"]["source_mutation_admitted"] is False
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
        browser.children.run_child(run, result, [sys.executable, "-c", "pass"], cwd=repository, env={})
    authority = registered_authority(repository, PID)
    (repository / authority.base / run.name / "reference-closure.json").unlink()
    with open_store(repository) as store, lock(store.domain):
        with pytest.raises(FileNotFoundError):
            authority.reference_status(store, run.name)


def test_browser_exception_after_success_does_not_publish_summary(repository):
    with pytest.raises(RuntimeError):
        with browser.managed_run(repository) as (run, result):
            browser.children.run_child(run, result, [sys.executable, "-c", "pass"], cwd=repository, env={})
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
        wrong_old = Ed25519PrivateKey.generate()
        bad_old = {**event, "old_signature": wrong_old.sign(p.canonical(body)).hex()}
        with pytest.raises(p.PolicyError, match="P4_TRUST_ROTATION_SIGNATURE_INVALID"):
            summary.rotate_qualifier(repository, store, bad_old, intent(bad_old), later)
        wrong_predecessor_body = {**body, "previous": "0" * 64}
        wrong_predecessor = {
            "body": wrong_predecessor_body,
            "old_signature": private.sign(p.canonical(wrong_predecessor_body)).hex(),
            "new_signature": replacement.sign(p.canonical(wrong_predecessor_body)).hex(),
        }
        with pytest.raises(p.PolicyError, match="P4_EXPLICIT_TRUST_ROTATION_REQUIRED"):
            summary.rotate_qualifier(repository, store, wrong_predecessor,
                                     intent(wrong_predecessor), later)
        with pytest.raises(p.PolicyError, match="P4_ANCHOR"):
            summary.rotate_qualifier(repository, store, event, intent(event), later)
        lifecycle.anchor.client_for(repository).approve_test_rotation(event, private)
        summary.rotate_qualifier(repository, store, event, intent(event), later)
        assert lifecycle.trust_status(store, repository)["generation"] == 2
        binding = summary._binding(repository, store, PID, "archive")
        assert lifecycle.historical_admission(store, repository, PID, binding, first["activation_id"], AT, capability="archive") == first["activation_id"]
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_BINDING_CHANGED"):
            lifecycle.admit(store, repository, PID, binding, later, capability="archive")
        revoked_replacement = Ed25519PrivateKey.generate()
        later_rotation = "2026-12-06T02:00:00Z"
        revoked_key = revoked_replacement.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
        revoked_body = lifecycle.rotation_binding(store, repository, revoked_key, later_rotation)
        revoked_event = {
            "body": revoked_body,
            "old_signature": private.sign(p.canonical(revoked_body)).hex(),
            "new_signature": revoked_replacement.sign(p.canonical(revoked_body)).hex(),
        }
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_ROTATION_REVIEW_INVALID"):
            lifecycle.anchor.client_for(repository).approve_test_rotation(revoked_event, private)
        assert lifecycle.trust_status(store, repository)["generation"] == 2
        retry = summary.rotate_qualifier(repository, store, event, intent(event), later)
        assert retry["rotation_id"] == p.digest(event)
        assert lifecycle.trust_status(store, repository)["generation"] == 2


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
        browser.children.run_child(run, result, [sys.executable, "-c", "pass"], cwd=repository, env={})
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


def test_digest_only_envelope_cannot_activate_new_scope(repository):
    with open_store(repository) as store, lock(store.domain):
        evidence, private = signed_evidence(repository, store)
        body = {key: value for key, value in evidence["body"].items()
                if key not in {"source_head", "source_tree", "qualification_run_id",
                               "case_catalog_digest", "executor_id"}}
        body["schema_version"] = "pocketlab-lite.p4-qualification-evidence/v1"
        legacy = {"body": body, "signature": private.sign(p.canonical(body)).hex()}
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CASE_RECEIPTS_REQUIRED"):
            summary.activate(repository, store, PID, legacy, "activate:" + PID + ":" + p.digest(legacy), AT)


def test_case_receipt_tamper_and_missing_cases_deny_activation(repository):
    with open_store(repository) as store, lock(store.domain):
        evidence, _ = signed_evidence(repository, store)
        bundle = case_evidence.load_bundle(store, evidence)
        intent = "activate:" + PID + ":" + p.digest(evidence)
        missing = {**bundle, "receipts": bundle["receipts"][:-1]}
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CASES_MISSING_OR_DUPLICATE"):
            summary.activate(repository, store, PID, evidence, intent, AT, case_bundle=missing)
        modified = {**bundle, "receipts": [
            {**bundle["receipts"][0], "signature": "0" * 128}, *bundle["receipts"][1:]]}
        with pytest.raises(p.PolicyError, match="P4_CASE_RECEIPT_SIGNATURE_INVALID"):
            summary.activate(repository, store, PID, evidence, intent, AT, case_bundle=modified)


def test_p4_activation_event_accepts_v2_envelope_shape():
    import jsonschema
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    schema = json.loads((root / "contracts/dev-storage/p4-activation-event.schema.json").read_text())
    alternatives = schema["properties"]["evidence"]["anyOf"]
    assert any(item.get("properties", {}).get("body", {}).get("properties", {}).get("schema_version", {}).get("const") == "pocketlab-lite.p4-qualification-evidence/v2" for item in alternatives)
    assert schema["allOf"][0]["else"]["properties"]["evidence"] == {"type": "object"}


@pytest.mark.parametrize("boundary", ["before-local-record", "after-local-record"])
def test_interrupted_rotation_resumes_only_exact_event(repository, monkeypatch, boundary):
    import dev_storage_activation as lifecycle
    import dev_storage_trust_anchor as anchor
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    with open_store(repository) as store, lock(store.domain):
        _, old = signed_evidence(repository, store)
        new = Ed25519PrivateKey.generate()
        at = "2026-12-06T01:00:00Z"
        body = lifecycle.rotation_binding(store, repository,
            new.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(), at)
        event = {"body": body, "old_signature": old.sign(p.canonical(body)).hex(),
                 "new_signature": new.sign(p.canonical(body)).hex()}
        intent = "rotate-qualifier:" + body["old_key_id"] + ":" + body["new_key_id"] + ":" + p.digest(event)
        anchor.client_for(repository).approve_test_rotation(event, old)
        def interrupt(*args, **kwargs):
            raise OSError("synthetic interruption")
        with monkeypatch.context() as patch:
            if boundary == "before-local-record":
                patch.setattr(lifecycle, "atomic_record", interrupt)
            else:
                patch.setattr(anchor.Client, "commit", interrupt)
            with pytest.raises(OSError, match="synthetic interruption"):
                lifecycle.rotate_trust(store, repository, event, intent, at)
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_OWNER_REVIEW_REQUIRED"):
            lifecycle.trust_status(store, repository)
        assert lifecycle.rotate_trust(store, repository, event, intent, at)["rotation_id"] == p.digest(event)
        assert lifecycle.trust_status(store, repository)["generation"] == 2


def test_r01_real_summary_accounting_without_activation(repository, monkeypatch):
    """Real summary publication, reference inspection and P2 classification.
    
    The repository fixture isolates Git identity, not the accounting authority.
    No signed qualification, activation, archive destination or plan is created.
    """
    import hashlib
    import time
    import dev_storage_dependency_authority as dependencies
    import dev_storage_references as references
    from dev_storage_execution import Manager
    from dev_storage_fs import relative_dir, require_private
    from dev_storage_activation import SUMMARY_CLASS
    monkeypatch.setattr(summary, "now_utc", lambda: AT)
    monkeypatch.setattr(browser, "now_utc", lambda: AT)
    with browser.managed_run(repository) as (run, result):
        browser.children.run_child(run, result, [sys.executable, "-c", "pass"],
                                   cwd=repository, env={})
    manager = Manager(repository, producer_id=PID, artifact_class=SUMMARY_CLASS)
    path = repository / manager.authority.base / run.name / "summary.json"

    def snapshot():
        return {str(f.relative_to(repository)): hashlib.sha256(f.read_bytes()).digest()
                for f in (repository / ".pocketlab-dev").rglob("*")
                if f.is_file() and not f.is_symlink()}

    def observe():
        before = snapshot()
        decision, allocations = manager.accounting_observation(
            run.name, at=AT, deadline=time.monotonic() + 30)
        assert snapshot() == before
        assert decision["execution_authorization"] is False
        assert decision["ownership"] == "verified"
        assert sum(item[1] for item in allocations) == path.stat().st_blocks * 512
        return decision

    assert p.accounting_bucket(observe()) == "protected"
    with open_store(repository) as store, lock(store.domain), ExitStack() as stack:
        owner = manager.authority.accounting_owner(stack, store, run.name)
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            manager.authority.admit(store)
    # Record bounded reference coverage through the existing census authority,
    # only inside this disposable fixture. It is not lifecycle admission.
    raw_owner = {k: v for k, v in owner.items() if k != "reference_closure"}
    dependencies.record_source_reference_coverage(repository, raw_owner, "r01-fixture", at=AT)
    assert p.accounting_bucket(observe()) == "managed"
    with dependencies.consumer_scope(repository, [raw_owner], "r01-fixture-reader", at=AT):
        assert p.accounting_bucket(observe()) == "protected"
    assert p.accounting_bucket(observe()) == "managed"
    with open_store(repository) as store, lock(store.domain):
        with relative_dir(store.root, manager.authority.base + "/" + run.name) as fd, lock(fd):
            require_private(fd)
            references.hold(store, fd, raw_owner, "audit",
                            "hold:" + PID + ":" + run.name + ":audit", AT)
    assert p.accounting_bucket(observe()) == "protected"
    # Only the test-owned hold is removed; accounting never performs this.
    (path.parent / "hold-audit.json").unlink()
    assert p.accounting_bucket(observe()) == "managed"
    path.write_bytes(b"fixture mutation")
    before = snapshot()
    with pytest.raises(p.PolicyError, match="P4_SUMMARY_PAYLOAD_CHANGED"):
        manager.accounting_observation(run.name, at=AT, deadline=time.monotonic() + 30)
    assert snapshot() == before


def _r01_assert_derivative(repository, producer, artifact_class, run, payload):
    """Real authority readback, synthetic test inputs, no lifecycle permission."""
    import hashlib
    import time
    import dev_storage_dependency_authority as dependencies
    import dev_storage_references as references
    from dev_storage_execution import Manager
    from dev_storage_fs import relative_dir, require_private
    from dev_storage_planning import now_utc

    manager = Manager(repository, producer_id=producer, artifact_class=artifact_class)

    def snapshot():
        return {str(f.relative_to(repository)): hashlib.sha256(f.read_bytes()).digest()
                for f in (repository / ".pocketlab-dev").rglob("*")
                if f.is_file() and not f.is_symlink()}

    def observe():
        before = snapshot()
        row, allocations = manager.accounting_observation(
            run, at=now_utc(), deadline=time.monotonic() + 30)
        assert snapshot() == before
        assert row["execution_authorization"] is False and row["ownership"] == "verified"
        members = [payload, *payload.rglob("*")] if payload.is_dir() else [payload]
        assert {entry[2] for entry in allocations} == {str(member.relative_to(repository)) for member in members}
        assert len({entry[0] for entry in allocations}) == len(members)
        assert sum(entry[1] for entry in allocations) == sum(member.stat().st_blocks * 512 for member in members)
        return row

    assert p.accounting_bucket(observe()) == "protected"
    with open_store(repository) as store, lock(store.domain, shared=True), ExitStack() as stack:
        owner = manager.authority.accounting_owner(stack, store, run)
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            manager.authority.admit(store)
    raw_owner = {k: v for k, v in owner.items() if k != "reference_closure"}
    dependencies.record_source_reference_coverage(repository, raw_owner, "r01-fixture")
    assert p.accounting_bucket(observe()) == "managed"
    with dependencies.consumer_scope(repository, [raw_owner], "r01-fixture-reader"):
        assert p.accounting_bucket(observe()) == "protected"
    assert p.accounting_bucket(observe()) == "managed"
    label = producer + (":" + artifact_class if artifact_class != "deterministic-completion-summary" else "")
    with open_store(repository) as store, lock(store.domain):
        with relative_dir(store.root, manager.authority.base + "/" + run) as fd, lock(fd):
            require_private(fd)
            references.hold(store, fd, raw_owner, "audit", "hold:" + label + ":" + run + ":audit", now_utc())
    assert p.accounting_bucket(observe()) == "protected"
    # Only disposable test data changes here; accounting never removes holds.
    (payload.parent / "hold-audit.json").unlink()
    assert p.accounting_bucket(observe()) == "managed"
    member = payload / "summary.json" if payload.is_dir() else payload
    member.write_bytes(b"changed fixture")
    before = snapshot()
    with pytest.raises(p.PolicyError):
        manager.accounting_observation(run, at=now_utc(), deadline=time.monotonic() + 30)
    assert snapshot() == before


def _r01_projection(directory, producer, run, project):
    import json
    import dev_storage_report_authority as report
    value = {"schema_version": report.PROJECTION, "producer_id": producer,
             "run_id": run, "outcome": "passed",
             "rows": [{"test_id": "a" * 64, "project": project, "status": "passed", "retry": 0}]}
    target = directory / report.PROJECTION_NAME
    target.write_text(json.dumps(value))
    target.chmod(0o600)


def test_r01_real_browser_report_accounting(repository, monkeypatch):
    import dev_storage_report_authority as report
    monkeypatch.setattr(report, "reject_tracked", lambda path: None)
    with browser.managed_run(repository) as (owned, result):
        _r01_projection(owned / "reports", PID, owned.name, "mocked-desktop")
        browser.children.run_child(owned, result, [sys.executable, "-c", "pass"],
                                   cwd=repository, env={})
    path = repository / report.BASES[PID] / owned.name / "report"
    _r01_assert_derivative(repository, PID, "sanitized-test-report-tree", owned.name, path)


@pytest.mark.parametrize("artifact_class", ["deterministic-completion-summary", "sanitized-test-report-tree"])
def test_r01_real_docs_derivative_accounting(repository, monkeypatch, artifact_class):
    # The fixture replaces Git identity only and runs a harmless contained child;
    # this is not an execution of the full Playwright documentation suite.
    import docs_scratch_lifecycle as docs
    import dev_storage_child_session as children
    import dev_storage_report_authority as report
    monkeypatch.setattr(report, "reject_tracked", lambda path: None)
    monkeypatch.setattr(docs, "_git_identity", lambda root: {
        "repository": "dexter-lab-ctrl/pocket-lab-lite", "repository_root": str(root), "head_sha": "a" * 40})
    monkeypatch.setattr(docs, "_tracked_paths_under", lambda root, path: False)
    manifest = docs.create_run(repository, scratch_root=repository / ".pocketlab-dev/tmp",
                               require_child_containment=True)
    run = manifest["run_id"]
    owned = Path(manifest["persistent_evidence_path"])
    manifest_path = Path(manifest["manifest_path"])
    docs.update_server_ownership(manifest_path, "owned")
    _r01_projection(owned / "reports", docs.PRODUCER, run, "docs-desktop")
    result = {}
    assert children.run_child(owned, result, [sys.executable, "-c", "pass"], cwd=repository, env={}) == 0
    receipt = docs.finalize_run(manifest_path, outcome="success", exit_code=0)
    assert receipt["cleanup"]["removed_owned_scratch"] is True
    if artifact_class == "deterministic-completion-summary":
        summary.publish_completion_summary(repository, docs.PRODUCER, run)
        base = registered_authority(repository, docs.PRODUCER, artifact_class=artifact_class).base
        path = repository / base / run / "summary.json"
    else:
        report.publish_report_tree(repository, docs.PRODUCER, run)
        path = repository / report.BASES[docs.PRODUCER] / run / "report"
    _r01_assert_derivative(repository, docs.PRODUCER, artifact_class, run, path)


@pytest.mark.parametrize("producer", sorted(profiles.COMPONENTS))
def test_r01_real_component_derivative_accounting(repository, monkeypatch, producer):
    # Exercise real publication/readback of component derivatives, with
    # fixture-only upstream observations. No qualification or runtime is launched.
    import dev_storage_component_authority as components
    import dev_storage_protected as protected
    import dev_storage_runtime_provenance as runtime
    from dev_storage_fs import absolute_dir, relative_dir
    from dev_storage_receipts import atomic_record
    from dev_storage_planning import now_utc
    monkeypatch.setattr(components, "reject_tracked", lambda path: None)
    monkeypatch.setattr(runtime, "reject_tracked", lambda path: None)
    artifact_class, base, source_base = profiles.COMPONENTS[producer]
    upstream = "a" * (32 if producer == "security-assurance" else 24)
    if producer == "security-assurance":
        at = now_utc()
        receipt = protected.validation_receipt({"source_commit": "b" * 40, "exit_code": 0,
                                                 "started_at": at, "ended_at": at})
        with absolute_dir(repository) as root, relative_dir(root, source_base, create=True, private=True) as fd:
            atomic_record(fd, upstream + ".json", receipt, schema="p4-validation-receipt")
        run = components.publish(repository, producer, upstream)
    elif producer == "qualification-controller":
        run_root = repository / "fixture-controller"
        run_root.mkdir(mode=0o700)
        marker = protected.publish_root_owner(run_root, producer, upstream, "b" * 40)
        run = components.publish_controller(repository, {
            "run_id": upstream, "candidate_sha": "b" * 40, "baseline_sha": "c" * 40,
            "production_execution": False, "p4_storage_owner_digest": marker, "run_root": str(run_root),
            "cleanup": {"status": "PASS", "root_removed": False, "run_owned_services_stopped": True,
                        "candidate_review_services_stopped": True, "trust_services_stopped": True,
                        "runtime_services_stopped": True, "assurance_key_removed": True}})
    else:
        # The runtime provenance publisher requires a distinct non-nested root.
        import tempfile
        with tempfile.TemporaryDirectory(prefix="r01-runtime-", dir=repository.parent) as temporary:
            root = Path(temporary)
            marker = protected.publish_root_owner(root, producer, upstream, "b" * 40, keep_root=True)
            owner = runtime.publish_start(repository, root, upstream, "b" * 40, "c" * 40, marker, True)
            runtime.publish_terminal(repository, upstream, owner, {
                "run_id": upstream, "candidate_sha": "b" * 40, "p4_storage_owner_digest": marker,
                "p4_keep_root": True, "status": "BLOCKED",
                "cleanup": {"status": "PASS", "root_removed": False, "run_owned_services_stopped": True}},
                root_removed=False)
            run = components.component_id(producer, upstream)
            _r01_assert_derivative(repository, producer, artifact_class, run, repository / base / run / "summary.json")
        return
    _r01_assert_derivative(repository, producer, artifact_class, run, repository / base / run / "summary.json")


def _r01_real_git(repository, files):
    """Create pinned Git objects in the disposable fixture, not the dev checkout."""
    import subprocess
    assert repository == p.ROOT
    (repository / ".gitignore").write_text(".pocketlab-dev/\n")
    for name, content in files.items():
        target = repository / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repository), *args], timeout=15)
    git("init", "-q")
    git("add", ".")
    git("-c", "user.name=R01 fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "isolated fixture")
    assert not git("status", "--porcelain")


def _r01_state_snapshot(repository):
    import hashlib
    return {str(f.relative_to(repository)): hashlib.sha256(f.read_bytes()).digest()
            for f in (repository / ".pocketlab-dev").rglob("*")
            if f.is_file() and not f.is_symlink()}


def test_r01_real_cache_payload_accounting(repository, monkeypatch):
    """Actual producer, replacement lineage and accounting; fixture-only fetch."""
    import hashlib
    import json
    import time
    import dev_storage_cache_generation as generation
    import dev_storage_cache_payload as payload
    import dev_storage_cache_authority as cache
    from dev_storage_execution import Manager
    from dev_storage_planning import now_utc

    _r01_real_git(repository, {"fixture.txt": "isolated source\n"})
    monkeypatch.setattr(generation.tools, "is_termux", lambda: False)
    monkeypatch.setattr(generation.tools, "arch_id", lambda: "amd64")
    monkeypatch.setattr(generation.tools, "load_meta", lambda: {"tools": [
        {"id": "fixture", "version": "1", "install": {"method": "github-release",
         "asset_regex": {"amd64": "asset"}, "tag": "v1"}}]})
    data = b"isolated cache test payload"
    expected = hashlib.sha256(data).hexdigest()
    def fetch(tool, root, arch, offline, *, managed=False):
        assert managed
        path = root / tool["id"] / tool["version"] / arch / "asset"
        if not offline:
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            (path.parent / "verified.json").write_text(json.dumps({
                "asset_name": "asset", "sha256": expected, "release_tag": "v1"}))
        assert path.read_bytes() == data
        return path, expected
    monkeypatch.setattr(generation.tools, "github_release", fetch)
    old, replacement = [generation.regenerate(repository, "fixture",
        intent=generation.INTENT + "fixture")["run_id"] for _ in range(2)]
    manager = Manager(repository, producer_id="developer-tool-cache",
                      artifact_class=profiles.CACHE_CLASS)
    def observe(run):
        before = _r01_state_snapshot(repository)
        try:
            return manager.accounting_observation(run, at=now_utc(),
                                                  deadline=time.monotonic() + 30)
        finally:
            assert _r01_state_snapshot(repository) == before
    # Unbound generations cannot acquire exact accounting authority.
    with pytest.raises((p.PolicyError, FileNotFoundError)):
        observe(old)
    comparison = payload.compare_runs(repository, old, replacement)
    with open_store(repository) as store, lock(store.domain):
        cache.bind_replacement(store, repository, old, replacement,
                               intent="bind-cache-replacement:" + p.digest(comparison), at=now_utc())
    decision, allocations = observe(old)
    assert decision["ownership"] == "verified"
    assert decision["execution_authorization"] is False
    # Unknown readers and replacement lineage still protect even proven bytes.
    assert p.accounting_bucket(decision) == "protected"
    leaf = repository / generation.NAMESPACE / old / "fixture/1/amd64"
    members = [leaf, *leaf.rglob("*")]
    assert {a[2] for a in allocations} == {str(x.relative_to(repository)) for x in members}
    assert len({a[0] for a in allocations}) == len(members)
    assert sum(a[1] for a in allocations) == sum(x.stat().st_blocks * 512 for x in members)
    with pytest.raises((p.PolicyError, FileNotFoundError)):
        observe(replacement)
    (leaf / "asset").write_bytes(b"changed fixture")
    with pytest.raises(p.PolicyError):
        observe(old)


def test_r01_real_reviewed_package_accounting(repository, monkeypatch):
    """Actual tracked archive and SBOM; independently signed fixture review only."""
    import hashlib
    import json
    import shutil
    import time
    import dev_storage_package_producer as producer
    import dev_storage_package_authority as package
    import dev_storage_dependency_authority as dependencies
    from dev_storage_execution import Manager
    from dev_storage_fs import relative_dir
    from dev_storage_planning import now_utc
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    if shutil.which("syft") is None:
        pytest.skip("Actual package fixture requires Syft")
    manifest = {"name": "r01-fixture", "version": "1.0.0",
                "dependencies": {"lodash": "4.17.21"}}
    lockfile = {"name": "r01-fixture", "version": "1.0.0", "lockfileVersion": 3,
                "requires": True, "packages": {"": manifest, "node_modules/lodash":
                {"version": "4.17.21", "resolved": "https://registry.npmjs.org/lodash/-/lodash-4.17.21.tgz"}}}
    _r01_real_git(repository, {"package.json": json.dumps(manifest),
        "package-lock.json": json.dumps(lockfile), "scripts/dev/release-dry-run.sh": "# fixture\n",
        "scripts/dev/lite/release_artifact_check.py": "# fixture\n"})
    monkeypatch.setattr(summary.activation, "now_utc", now_utc)
    result = producer.create(repository, intent=producer.INTENT)
    assert result["outcome"] == "completed" and result["sbom_association"] == "validated"
    run = result["run_id"]
    manager = Manager(repository, producer_id="source-packaging",
                      artifact_class=profiles.PACKAGE_CLASS)
    def observe():
        before = _r01_state_snapshot(repository)
        try:
            return manager.accounting_observation(run, at=now_utc(),
                                                  deadline=time.monotonic() + 30)
        finally:
            assert _r01_state_snapshot(repository) == before
    with pytest.raises((p.PolicyError, FileNotFoundError)):
        observe()
    # Independent test-only Ed25519 classification, never a qualification receipt.
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    key_id = hashlib.sha256(bytes.fromhex(public)).hexdigest()
    with open_store(repository) as store, lock(store.domain):
        summary.trust_qualifier(repository, store, public, "trust-qualifier:" + key_id, at=now_utc())
        with relative_dir(store.root, package.NAMESPACE + "/" + run, private=True) as fd:
            owner = package.observe_package(repository, store.root, fd, run)
        body = {"schema_version": package.REVIEW_VERSION, "producer_id": package.PRODUCER,
                "workspace": owner["workspace"], "run_id": run,
                "source_commit": owner["source_commit"], "source_tree": owner["source_tree"],
                "owner_digest": p.digest(owner), "source_digest": owner["source_digest"],
                "archive_digest": owner["payload_digest"], "sensitivity": "routine",
                "copy_only": True, "promotion_supported": False,
                "key_id": key_id, "public_key": public, "reviewed_at": now_utc()}
        review = {"body": body, "signature": key.sign(p.canonical(body)).hex()}
        manager.authority.publish_classification(
            store, run, review, "review-package:" + run + ":" + p.digest(review))
    decision, allocations = observe()
    assert decision["ownership"] == "verified" and decision["execution_authorization"] is False
    assert p.accounting_bucket(decision) == "protected"
    archive = repository / package.NAMESPACE / run / producer.ARCHIVE
    assert len(allocations) == 1 and allocations[0][2] == str(archive.relative_to(repository))
    assert allocations[0][1] == archive.stat().st_blocks * 512
    dependencies.record_source_reference_coverage(repository, owner, "r01-fixture")
    assert p.accounting_bucket(observe()[0]) == "managed"
    with dependencies.consumer_scope(repository, [owner], "r01-fixture-reader"):
        assert p.accounting_bucket(observe()[0]) == "protected"
    assert p.accounting_bucket(observe()[0]) == "managed"
    # Missing activation is independent of a valid classification and trust.
    with open_store(repository) as store, lock(store.domain, shared=True):
        with pytest.raises(p.PolicyError, match="P4_PRODUCER_ACTIVATION_REQUIRED"):
            manager.authority.admit(store)
    review_file = archive.parent / package.REVIEW
    review_file.write_bytes(p.canonical({**review, "signature": "0" * 128}))
    with pytest.raises(p.PolicyError):
        observe()
