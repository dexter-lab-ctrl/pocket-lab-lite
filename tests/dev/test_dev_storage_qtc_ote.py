"""Focused source regressions for QTC first-enrollment closure.

These tests deliberately avoid protected installation, service management,
network changes, credential creation and qualification execution.  They prove
that the source contains the fixed owner boundary and the independent
readback seams required by OTE-F01 through OTE-F06.
"""
from __future__ import annotations

import ast
from pathlib import Path
import json
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
LITE = ROOT / "scripts/dev/lite"
sys.path.insert(0, str(LITE))

import qualification_host_enrollment as enrollment
import qualification_containment_enforcement as containment
import dev_storage_r01_live_policy as live_policy
import qualification_trust_capsule as qtc
import dev_storage_policy as policy


def _source(name: str) -> str:
    return (LITE / name).read_text(encoding="utf-8")


def test_fresh_enrollment_constructs_qli_before_publishing_qtc_policy():
    source = _source("qualification_host_enrollment.py")
    assert 'if qli_policy is None:' in source
    assert "_initial_qli_policy" in source
    assert "require_complete_qli_policy(qli_policy)" in source
    assert 'qtc._write_json' not in source
    assert source.index("_initial_qli_policy") < source.index("_initial_policy")
    enroll_body = source[source.index("def enroll") :]
    assert enroll_body.index('if qli_policy is None:') < enroll_body.index("_initial_policy")


def test_first_enrollment_has_explicit_root_reuse_and_no_generic_regeneration():
    source = _source("qualification_host_enrollment.py")
    assert "def _fresh_trust_state" in source
    assert "QTC_ADMINISTRATOR_ROOT_REQUIRED_FOR_EXISTING_STATE" in source
    assert "allow_create=fresh" in source
    assert "QTC_KEY_DESTINATION_CONFLICT" in source
    assert "os.O_NOFOLLOW" in source
    assert "QTC_ENROLLMENT_PLAN_CHANGED" in source


def test_reenrollment_reverifies_protected_readiness_before_reuse(monkeypatch, tmp_path):
    source = _source("qualification_host_enrollment.py")
    assert "_reverify_existing_enrollment" in source
    calls = []
    plan = {"source_identity": {"commit": "a" * 40, "tree": "b" * 40}}
    existing = {"policy_revision": "qtc-revision"}
    qli_policy = {"source_head": "a" * 40, "source_tree": "b" * 40,
                  "checkout": str(ROOT)}
    protected_policy = {"policy_revision": "qtc-revision"}
    checked = {"services": {}}

    qli_path = tmp_path / "r01-live-qualification.json"
    qli_path.write_text("fixture", encoding="utf-8")
    monkeypatch.setattr(enrollment, "QLI_POLICY_PATH", qli_path)
    monkeypatch.setattr(enrollment, "load", lambda: (qli_policy, "c" * 64))
    monkeypatch.setattr(enrollment, "require_complete_qli_policy", lambda value: calls.append("qli"))
    monkeypatch.setattr(enrollment.qtc, "load_provisioning_policy",
                        lambda *args, **kwargs: (protected_policy, "d" * 64, checked))
    monkeypatch.setattr(enrollment.qtc, "verify_trusted_bundle",
                        lambda *args, **kwargs: calls.append("bundle"))
    monkeypatch.setattr(enrollment.qtc, "_service_readiness",
                        lambda *args, **kwargs: calls.append("readiness") or {
                            "status": "READY", "units": {"fixture": "active"},
                            "endpoints": ["fixture"], "protocol": {"status": "READY"},
                        })

    result = enrollment._reverify_existing_enrollment(plan, existing)
    assert result["status"] == "READY"
    assert calls == ["qli", "bundle", "readiness"]
    assert result["production_access"] is False
    assert result["qualification_execution"] == "not_started"


def test_enrollment_transaction_preserves_uncertain_effects_and_excludes_replay():
    source = _source("qualification_host_enrollment.py")
    assert "fcntl.flock" in source
    assert "fcntl.LOCK_EX | fcntl.LOCK_NB" in source
    assert "QTC_ENROLLMENT_CONCURRENT" in source
    assert "QTC_ENROLLMENT_RECONCILIATION_REQUIRED" in source
    assert "temporary" in source
    assert "unknown state blocks" in source


def test_native_containment_binds_destinations_dns_and_descendant_cgroup():
    enforcement = _source("qualification_containment_enforcement.py")
    launcher = _source("qualification_containment_launcher.py")
    observer = _source("qualification_containment_observer.py")
    assert '"netns", "add"' in enforcement
    assert "nft" in enforcement and "policy drop" in enforcement
    assert "destination_bindings" in enforcement
    assert "cgroup.events" in enforcement
    assert "cgroup.procs" in launcher
    assert "Descendants inherit membership" in launcher
    assert "NetworkNamespacePath" in (
        ROOT / "services/systemd/pocketlab-qualification-containment-observer.service"
    ).read_text(encoding="utf-8")
    assert "namespace_path=None" in observer
    observer_service = (
        ROOT / "services/systemd/pocketlab-qualification-containment-observer.service"
    ).read_text(encoding="utf-8")
    assert "CapabilityBoundingSet=CAP_NET_ADMIN" in observer_service
    assert "AmbientCapabilities=CAP_NET_ADMIN" in observer_service
    assert "CapabilityBoundingSet=CAP_SYS_ADMIN" not in observer_service
    assert "AmbientCapabilities=CAP_SYS_ADMIN" not in observer_service
    launcher_service = (ROOT / "services/systemd/pocketlab-qualification-containment-launcher.service").read_text(
        encoding="utf-8"
    )
    launcher_socket = (ROOT / "services/systemd/pocketlab-qualification-containment-launcher.socket").read_text(
        encoding="utf-8"
    )
    assert "NetworkNamespacePath=/run/netns/pocketlab-qualification" in launcher_service
    assert "ExecStart=/usr/bin/python3 -B /opt/pocketlab-qualification/current/scripts/dev/lite/qualification_containment_launcher.py serve" in launcher_service
    assert "CapabilityBoundingSet=CAP_DAC_OVERRIDE CAP_SETUID CAP_SETGID" in launcher_service
    assert "AmbientCapabilities=CAP_SETUID" in launcher_service
    assert "AmbientCapabilities=CAP_SETUID CAP_SETGID" not in launcher_service
    assert "CAP_NET_ADMIN" not in launcher_service
    assert "CAP_SYS_ADMIN" not in launcher_service
    assert "ListenStream=/run/pocketlab-qualification/containment-launcher.sock" in launcher_socket
    assert "SO_PEERCRED" in launcher


def test_containment_upgrade_adds_fixed_egress_path_and_migrates_dns_output():
    source = _source("qualification_containment_enforcement.py")
    assert 'HOST_LINK = "pocketlab-qtc0"' in source
    assert 'NAMESPACE_LINK = "pocketlab-qtc1"' in source
    assert '"-d", "link", "show"' in source
    assert 'ip_forward=1' in source
    assert "masquerade" in source
    assert "QTC_CONTAINMENT_NETWORK_LINK_PARTIAL" in source
    assert "QTC_CONTAINMENT_NETWORK_LINK_PAIR_INVALID" in source
    assert "QTC_NFTABLES_DNS_MIGRATION_FAILED" in source
    assert "QTC_NFTABLES_DNS_OUTPUT_SCOPE_INVALID" in source
    assert "QTC_CONTAINMENT_NETWORK_LINK_CLEANUP_FAILED" in source


def test_containment_ruleset_requires_dns_allow_in_final_output_chain():
    allowed_hosts = ["fixture.example"]
    bindings = {
        "allowed_hosts": allowed_hosts,
        "ipv4": ["192.0.2.10"],
        "ipv6": [],
        "dns_servers": ["192.0.2.53"],
    }
    bindings["digest"] = policy.digest(bindings)
    comments = {
        containment.OUTPUT_CHAIN: {
            "pocketlab-qtc-allowed-hosts:" + policy.digest(allowed_hosts),
            "pocketlab-qtc-destination-bindings:" + policy.digest(allowed_hosts),
        },
        containment.DNS_CHAIN: {"pocketlab-qtc-dns-contained"},
    }
    value = {"nftables": [
        {"table": {"family": "inet", "name": containment.TABLE}},
        {"chain": {"family": "inet", "table": containment.TABLE,
                    "name": containment.OUTPUT_CHAIN, "hook": "output", "policy": "drop"}},
        {"chain": {"family": "inet", "table": containment.TABLE,
                    "name": containment.DNS_CHAIN, "hook": "output", "policy": "drop"}},
        *({"set": {"family": "inet", "table": containment.TABLE, "name": name,
                    "elem": elements}} for name, elements in (
            (containment.ALLOWED_SET, ["192.0.2.10"]),
            (containment.ALLOWED_IPV4_SET, ["192.0.2.10"]),
            (containment.ALLOWED_IPV6_SET, []),
            (containment.DNS_SET, ["192.0.2.53"]),
            (containment.DNS_IPV6_SET, []),
        )),
        *({"rule": {"family": "inet", "table": containment.TABLE,
                     "chain": chain, "comment": comment}}
          for chain, values in comments.items() for comment in values),
    ]}
    with pytest.raises(containment.EnforcementError, match="QTC_NFTABLES_DNS_OUTPUT_SCOPE_INVALID"):
        containment._validate_ruleset(value, allowed_hosts=allowed_hosts,
                                      expected_bindings=bindings,
                                      require_output_dns=True)


def test_native_binary_validation_follows_bounded_root_owned_usr_symlinks():
    containment._root_binary(containment.IP, "QTC_IP_UNAVAILABLE")
    containment._root_binary(containment.SLEEP, "QTC_SLEEP_UNAVAILABLE")
    source = _source("qualification_containment_enforcement.py")
    assert "os.readlink(current)" in source
    assert "current.is_relative_to(Path(\"/usr\"))" in source


def test_native_command_does_not_pass_input_and_stdin_together(monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        assert not ("input" in kwargs and "stdin" in kwargs)
        return SimpleNamespace(stdout=b"")

    monkeypatch.setattr(containment.subprocess, "run", fake_run)

    containment._native_command(["/bin/true"], input_bytes=b"fixture")
    containment._native_command(["/bin/true"])

    assert "input" in calls[0][1]
    assert "stdin" not in calls[0][1]
    assert calls[1][1]["stdin"] is containment.subprocess.DEVNULL


def test_namespace_parent_is_fixed_and_created_only_under_verified_runtime_root():
    source = _source("qualification_containment_enforcement.py")
    assert "def _ensure_namespace_parent" in source
    assert "parent.mkdir(mode=0o755)" in source
    assert "root = parent.parent" in source
    assert "QTC_CONTAINMENT_NAMESPACE_CUSTODY_INVALID" in source


def test_empty_native_address_sets_have_valid_nft_syntax():
    source = _source("qualification_containment_enforcement.py")
    assert "def set_definition" in source
    assert "if items else \"\"" in source


def test_nsenter_uses_equals_form_for_fixed_network_namespace():
    source = _source("qualification_containment_enforcement.py")
    assert '"--net=" + str(namespace_path)' in source
    assert '"--net=" + str(NAMESPACE_PATH)' in source


def test_resolved_bindings_use_validator_ip_order_and_digest(monkeypatch):
    addresses = ["185.199.111.154", "20.250.119.67", "151.101.0.223"]
    monkeypatch.setattr(
        containment.socket, "getaddrinfo",
        lambda *_args, **_kwargs: [
            (None, None, None, None, (address, 443)) for address in addresses
        ],
    )
    bindings = containment.destination_bindings(
        ["fixture.example"], ["192.0.2.53"]
    )
    assert bindings["ipv4"] == [
        "20.250.119.67", "151.101.0.223", "185.199.111.154"
    ]
    assert containment._bindings_from_policy(bindings) == bindings
    sets = {
        containment.ALLOWED_IPV4_SET: {"elem": list(reversed(bindings["ipv4"]))},
        containment.ALLOWED_IPV6_SET: {"elem": []},
        containment.DNS_SET: {"elem": bindings["dns_servers"]},
        containment.DNS_IPV6_SET: {"elem": []},
    }
    assert containment._semantic_bindings(sets, bindings) == bindings


def test_owner_upgrade_uses_fixed_protected_publisher_boundary():
    source = _source("qualification_host_enrollment.py")
    assert "UPGRADE_BOOTSTRAP_ROOT = PROTECTED_BOOTSTRAP_ROOT / \"publisher-upgrade\"" in source
    assert "UPGRADE_INPUT_ROOT" in source
    assert "UPGRADE_PUBLISHER_ENTRYPOINT" in source
    assert "authorize-upgrade" in source
    assert "upgrade-approved-package" in source


def test_qli_authority_schema_comparison_does_not_hash_mutable_sets():
    source = _source("dev_storage_r01_live_policy.py")
    assert "if set(authority) not in (legacy_keys, current_keys):" in source
    assert "if set(authority) not in {legacy_keys, current_keys}:" not in source
    assert "if set(egress) not in (legacy_egress_keys, extended_egress_keys," in source
    assert "if set(egress) not in {legacy_egress_keys, extended_egress_keys," not in source


def test_qli_binding_digest_uses_numeric_ip_canonicalization():
    assert live_policy._canonical_ip_values([
        "185.199.111.154", "20.250.119.67", "151.101.0.223"
    ]) == ["20.250.119.67", "151.101.0.223", "185.199.111.154"]


def test_containment_resource_and_scope_digests_are_cross_bound():
    source = _source("qualification_trust_capsule.py")
    assert "QTC_CONTAINMENT_RESOURCE_BINDING_INVALID" in source
    assert 'resource_scope_digest' in source
    assert 'QTC_CONTAINMENT_SCOPE_BINDING_INVALID' in _source(
        "qualification_containment_enforcement.py"
    )
    assert 'QTC_CGROUP_ACTIVE_TRANSACTION' in _source(
        "qualification_containment_enforcement.py"
    )


def test_artifact_digests_require_independent_reviewer_observation():
    qtc = _source("qualification_trust_capsule.py")
    delegated = _source("qualification_delegated_authority.py")
    reviewer = _source("qualification_producer_review.py")
    assert "request_artifact_observation" in qtc
    assert "qtc-artifact-observation-request/v1" in reviewer
    assert "qtc-artifact-observation-response/v1" in qtc
    assert "qtc._artifact_manifest" not in delegated
    assert "qtc.request_artifact_observation" in delegated
    assert "verify_trusted_bundle" in reviewer
    assert "artifact_names" in reviewer
    assert "qtc._atomic_write(qtc.ARTIFACT_MANIFEST_PATH" in reviewer
    assert "observer_key_id" in qtc


def test_artifact_observation_uses_qli_policy_digest_for_reviewer_admission():
    source = _source("qualification_trust_capsule.py")
    assert '"policy_digest": qli_digest' in source


def test_producer_reviewer_artifact_observation_has_freshness_time_support():
    source = _source("qualification_producer_review.py")
    assert "from datetime import datetime, timedelta, timezone" in source


def test_artifact_manifest_contract_is_fixed_to_reviewer_state():
    schema = json.loads(
        (ROOT / "contracts/dev-storage/qtc-artifact-observation.schema.json").read_text()
    )
    assert schema["properties"]["schema_version"]["const"] == (
        "pocketlab-lite.qtc-artifact-observation/v1"
    )
    policy = json.loads(
        (ROOT / "contracts/dev-storage/qtc-provisioning-policy.schema.json").read_text()
    )
    assert policy["properties"]["candidate_eligibility"]["properties"]["artifact_manifest"]["const"] == (
        "/var/lib/pocketlab-qualification/producer-reviewer/artifact-manifest.json"
    )


def test_service_socket_keeps_peer_uid_boundary_for_reviewer_operation():
    source = _source("qualification_producer_review.py")
    unit = (ROOT / "services/systemd/pocketlab-qualification-producer-reviewer.service").read_text(
        encoding="utf-8"
    )
    assert "uid not in" in source
    assert "uid != int(checked[\"services\"][\"delegated_authority\"][\"uid\"])" in source
    assert "grp.getgrnam" in source
    assert "delegated_group.gr_gid" in source
    assert "SupplementaryGroups=pocketlab-qualification-delegated-authority" in unit
    assert "RestrictAddressFamilies=AF_UNIX" in unit


def test_delegated_authority_socket_uses_executor_group_acl_and_peer_uid():
    source = _source("qualification_delegated_authority.py")
    unit = (ROOT / "services/systemd/pocketlab-qualification-delegated-authority.service").read_text(
        encoding="utf-8"
    )
    assert "import pwd" in source
    assert "def _executor_gid(executor_uid: int) -> int:" in source
    assert "os.chown(path, service[\"uid\"], executor_gid)" in source
    assert "uid != int(live_qli_policy[\"executor_uid\"]):" in source
    assert "QTC_DELEGATED_EXECUTOR_BINDING_CHANGED" in source
    assert "SupplementaryGroups=dj" in unit
    assert "CapabilityBoundingSet=" in unit
    assert "SO_PEERCRED" in source


def test_delegated_authority_accepts_canonical_https_repository_identity():
    source = _source("qualification_delegated_authority.py")
    assert '"https://github.com/" + qtc.REPOSITORY' in source
    assert 'source["commit"] != actual["commit"]' in source
    assert 'source["tree"] != actual["tree"]' in source
    assert "source != actual" not in source


def test_service_unit_transition_migrates_valid_legacy_v1_record(monkeypatch, tmp_path):
    transition = tmp_path / "service-unit-transition.json"
    legacy_summary = {"replaced": [{"unit": "legacy.service"}], "created": []}
    transition.write_bytes(json.dumps({
        "schema_version": "pocketlab-lite.qtc-service-unit-transition/v1",
        "status": "PUBLISHED",
        "target_bundle": "qtc-legacy",
        "summary": legacy_summary,
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }, separators=(",", ":")).encode())
    monkeypatch.setattr(qtc, "SERVICE_UNIT_TRANSITION_STATE", transition)

    qtc._record_unit_transition({
        "schema_version": "pocketlab-lite.qtc-service-unit-transition/v1",
        "status": "PUBLISHED",
        "target_bundle": "qtc-current",
        "summary": {"replaced": [], "created": ["current.service"]},
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    })

    migrated = json.loads(transition.read_text())
    assert migrated["history"] == [legacy_summary, {"replaced": [], "created": ["current.service"]}]


def test_service_unit_transition_rejects_incomplete_legacy_record(monkeypatch, tmp_path):
    transition = tmp_path / "service-unit-transition.json"
    transition.write_text(json.dumps({
        "schema_version": "pocketlab-lite.qtc-service-unit-transition/v1",
        "status": "PUBLISHED",
        "target_bundle": "qtc-legacy",
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }))
    monkeypatch.setattr(qtc, "SERVICE_UNIT_TRANSITION_STATE", transition)

    with pytest.raises(qtc.QTCError, match="QTC_SERVICE_UNIT_TRANSITION_INVALID"):
        qtc._record_unit_transition({"summary": {}})


def test_all_python_service_units_disable_bytecode_and_user_imports():
    for path in sorted((ROOT / "services/systemd").glob("*.service")):
        text = path.read_text(encoding="utf-8")
        if "ExecStart=/usr/bin/python3" not in text:
            continue
        assert "ExecStart=/usr/bin/python3 -B " in text
        assert "Environment=PYTHONDONTWRITEBYTECODE=1" in text
        assert "Environment=PYTHONNOUSERSITE=1" in text


def test_initial_custody_has_role_specific_ledgers_and_keys():
    enrollment = _source("qualification_host_enrollment.py")
    credentials = _source("qualification_credentials.py")
    c3 = _source("dev_storage_anchor_service.py")
    signer = _source("qualification_independent_authority.py")
    delegated = _source("qualification_delegated_authority.py")
    assert "initialize_state_as_administrator" in enrollment
    assert "initialize_database_as_administrator" in enrollment
    assert "initialize_ledger_as_administrator" in enrollment
    assert "qtc_credential_operations" in credentials
    assert "CREATE TABLE qtc_delegated_requests" in delegated
    assert "CREATE TABLE IF NOT EXISTS" in c3
    assert "ledger.sqlite3" in signer or "initialize_ledger_as_administrator" in signer


def test_cli_exposes_owner_and_reconciliation_phases_without_claiming_readiness():
    cli = _source("qualification_cli.py")
    enrollment = _source("qualification_host_enrollment.py")
    assert "ENROLLMENT_PREPARED" in cli or "ENROLLMENT_PREPARED" in enrollment
    assert "INDEPENDENT_REVIEW_REQUIRED" in cli
    assert "OWNER_AUTHORIZATION_REQUIRED" in cli
    assert "ENROLLMENT_IN_PROGRESS" in cli
    assert "ENROLLMENT_RECONCILIATION_REQUIRED" in cli
    assert "READY_FOR_QUALIFICATION" in cli or "READY_FOR_QUALIFICATION" in enrollment
    assert "sudo /opt/pocketlab-qualification/bootstrap/qli-enroll" in cli


def test_setup_and_enrollment_do_not_start_qualification():
    setup = _source("qualification_host_setup.py")
    enrollment = _source("qualification_host_enrollment.py")
    assert '"qualification_execution": "not_started"' in setup
    assert '"qualification_execution": "not_started"' in enrollment
    assert "run-r01-live-qualification" not in enrollment
    assert "native runtime promotion" not in setup.lower()


def test_exact_staging_manifest_binds_package_dependency_and_owner_review():
    enrollment = _source("qualification_host_enrollment.py")
    manifest = json.loads(
        (ROOT / "contracts/dev-storage/qtc-trusted-installation-manifest.json").read_text()
    )
    assert "_protected_staging" in enrollment
    assert '"dependencies": plan["bundle"]["dependencies"]' in enrollment
    assert "owner_reviewed" in enrollment
    assert manifest["staging_origin"] == "independently-reviewed-owner-controlled-protected-staging"
    assert manifest["owner_review"] == "staging-manifest-owner_reviewed-must-be-true-before-qli-enroll"
    assert "qtc._trusted_interpreter()" in enrollment
    assert "QTC_TRUSTED_INTERPRETER_REQUIRED" in enrollment


def test_required_bundle_includes_artifact_observation_contract_and_service_unit():
    qtc = _source("qualification_trust_capsule.py")
    manifest = json.loads(
        (ROOT / "contracts/dev-storage/qtc-trusted-installation-manifest.json").read_text()
    )
    assert "contracts/dev-storage/qtc-artifact-observation.schema.json" in qtc
    assert "contracts/dev-storage/qtc-artifact-observation.schema.json" in manifest["required_files"]
    assert "services/systemd/pocketlab-qualification-producer-reviewer.service" in manifest["required_files"]
    assert "services/systemd/pocketlab-qualification-containment-launcher.service" in manifest["required_files"]
    assert "services/systemd/pocketlab-qualification-containment-launcher.socket" in manifest["required_files"]


def test_administrator_service_can_reconcile_only_the_fixed_containment_cgroup():
    unit = (ROOT / "services/systemd/pocketlab-qualification-admin.service").read_text(encoding="utf-8")
    assert "ProtectControlGroups=yes" in unit
    assert "/sys/fs/cgroup/pocketlab-qualification" in unit
    assert "RestrictNamespaces=net" in unit
    assert "RestrictAddressFamilies=AF_UNIX AF_NETLINK" in unit
    assert "CapabilityBoundingSet=CAP_CHOWN CAP_DAC_OVERRIDE CAP_FOWNER CAP_SETUID CAP_SETGID CAP_NET_ADMIN CAP_SYS_ADMIN" in unit
