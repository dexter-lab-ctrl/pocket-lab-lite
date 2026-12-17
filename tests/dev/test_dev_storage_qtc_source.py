"""Bounded QTC source regressions.

These checks inspect source contracts and fail-closed seams without installing
QTC, changing protected state or executing qualification workloads. Protected
runtime and QL-V evidence remain separately deferred.
"""
from __future__ import annotations

import ast
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts/dev/lite") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_trust_capsule as qtc
import qualification_host_setup as host_setup
import qualification_producer_review as producer_review


def _source(name: str) -> str:
    return (ROOT / "scripts/dev/lite" / name).read_text(encoding="utf-8")


def test_bundle_approval_is_external_and_not_candidate_generated():
    assert qtc.APPROVAL_RECORD_PATH == Path("/etc/pocketlab-lite/qtc-approved-bundle.json")
    assert qtc.CANDIDATE_RECORD_PATH == Path("/etc/pocketlab-lite/qtc-candidate-eligibility.json")
    source = _source("qualification_trust_capsule.py")
    assert "candidate_claims" in source
    assert "independent_approval" in source
    assert "_verify_signature(record, record[\"approver_public_key\"]" in source
    assert "_trusted_interpreter" in source
    assert "QTC_DEPENDENCY_CHANGED" in source
    assert "QTC_ADMIN_REQUEST_REPLAY" in source


def test_reconciliation_plan_is_change_only():
    source = _source("qualification_trust_capsule.py")
    assert "def reconciliation_plan" in source
    assert "sorted(set(actions))" in source
    assert "trusted_bundle_reused" in source
    assert "QTC_ACTIVE_TRANSACTION" in source
    assert "QTC_ACTION_NOT_AUTHORIZED" in source


def test_discovery_blocks_drift():
    source = _source("qualification_trust_capsule.py")
    assert 'return "DRIFTED"' in source
    assert 'return "UNKNOWN"' in source
    assert "QTC_UNKNOWN_OR_DRIFTED_INFRASTRUCTURE" in source


def test_admin_request_has_fixed_shape():
    tree = ast.parse(_source("qualification_trust_capsule.py"))
    names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    assert {"request_reconciliation", "serve_admin", "reconcile"} <= names
    source = _source("qualification_host_admin.py")
    assert "arbitrary" in source.lower()
    assert "sudo" not in source.lower()
    assert "shell=True" not in source


def test_policy_binds_qli_identity_and_service_keys():
    source = _source("qualification_trust_capsule.py")
    assert "QTC_QLI_POLICY_CHANGED" in source
    assert "QTC_SERVICE_KEY_BINDING_INVALID" in source
    assert "QTC_CONTAINMENT_QLI_BINDING_INVALID" in source


def test_repeated_setup_preserves_state_and_pointer():
    source = _source("qualification_trust_capsule.py")
    assert "trusted_bundle_reused" in source
    assert "rollback_preserved" in source
    assert "QTC_ACTIVE_TRANSACTION" in source
    assert "os.replace(temporary_link, current)" in source


def test_repeated_setup_preserves_state():
    source = _source("qualification_trust_capsule.py")
    assert "trusted_bundle_reused" in source
    assert "rollback_preserved" in source
    assert "active-version.json" in source


def test_interrupted_install_blocks_uncertain_state():
    source = _source("qualification_trust_capsule.py")
    assert ".installing" in source
    assert "QTC_ACTIVE_TRANSACTION" in source
    assert "shutil.rmtree(temporary" in source


def test_service_drift_is_blocked():
    source = _source("qualification_trust_capsule.py")
    assert "QTC_UNKNOWN_OR_DRIFTED_INFRASTRUCTURE" in source
    assert "QTC_ACTIVE_BUNDLE_POINTER_INVALID" in source
    assert "QTC_SERVICE_UNIT_DRIFTED" in source


def test_signer_is_service_owned():
    source = _source("qualification_service_entrypoints.py")
    assert 'command == "signer"' in source
    assert "qualification_independent_authority import serve" in source
    assert "pocketlab-qualification-signer.service" in _source("qualification_trust_capsule.py")


def test_runtime_observer_is_separate():
    source = _source("qualification_service_entrypoints.py")
    assert 'command == "runtime-observer"' in source
    assert "qualification_runtime_readback import serve" in source
    assert "runtime_observer_service_uid" in _source("qualification_independent_authority.py")


def test_candidate_self_approval_is_rejected():
    source = _source("qualification_trust_capsule.py")
    assert "independent_approval" in source
    assert "QTC_CANDIDATE_SOURCE_BINDING_INVALID" in source
    assert "QTC_POLICY_SIGNATURE_INVALID" in source
    assert "candidate_claims" in source
    assert "delegation_scope_digest" in source
    assert "publish-candidate-eligibility" in source
    assert "candidate_eligibility_published" in source


def test_stale_containment_is_rejected():
    assert "QTC_CONTAINMENT_OBSERVATION_STALE" in _source("qualification_trust_capsule.py")
    assert "QTC_CONTAINMENT_BINDING_INVALID" in _source("qualification_trust_capsule.py")
    assert "QTC_RUN_ID_REQUIRED" in _source("qualification_egress.py")


def test_containment_readback_binds_fixed_namespace_and_effective_rules():
    enforcement = _source("qualification_containment_enforcement.py")
    observer = _source("qualification_containment_observer.py")
    unit = (ROOT / "services/systemd/pocketlab-qualification-containment-observer.service").read_text(encoding="utf-8")
    assert "QTC_NFTABLES_OUTPUT_FAIL_CLOSED" in enforcement
    assert "QTC_NFTABLES_DNS_FAIL_CLOSED" in enforcement
    assert "QTC_NFTABLES_SCOPE_BINDING_INVALID" in enforcement
    assert "namespace_path" in observer
    assert "expected_digest=containment[\"enforcement_config_sha256\"]" in observer
    assert "NetworkNamespacePath=/run/netns/pocketlab-qualification" in unit
    assert "RestrictAddressFamilies=AF_UNIX AF_NETLINK" in unit


def test_reviewer_attestation_is_required_before_evidence_signing():
    source = _source("qualification_independent_authority.py")
    assert "verify_reviewer_attestation" in source
    assert "QLI_AUTHORITY_REVIEWER_OBSERVATION_INVALID" in source
    assert "reviewer_attestation" in producer_review.claims.__code__.co_varnames


def test_reviewer_attestation_is_run_bound():
    source = _source("qualification_trust_capsule.py")
    assert 'value["run_id"] != run_id' in source
    assert 'attestation["source_commit"] != qli_policy["source_head"]' in source
    assert 'attestation.get("artifact_digest") != claims.get("artifact_digest")' in source


def test_custodian_requires_signed_review_and_durable_replay():
    source = _source("qualification_credentials.py")
    assert "QLI_CREDENTIAL_REVIEW_SIGNATURE_INVALID" in source
    assert "qtc_credential_operations" in source
    assert "QLI_CREDENTIAL_OPERATION_REPLAY" in source
    assert "QLI_CREDENTIAL_STATE_UNINITIALIZED" in source


def test_launcher_rejects_unapproved_child():
    source = _source("qualification_containment_launcher.py")
    assert "QLI_LAUNCHER_SCRIPT_DENIED" in source
    assert "QLI_LAUNCHER_MODULE_DENIED" in source
    assert "QLI_LAUNCHER_ROOT_DENIED" in source
    assert "ProxyHandler({})" in source
    assert "_NoRedirect" in source


def test_resource_scope_is_bound():
    source = _source("qualification_trust_capsule.py")
    assert "resource_scope_digest" in source
    assert "child_processes_contained" in source
    assert "dns_contained" in source
    assert "redirects_contained" in source


def test_c3_is_reused():
    source = _source("qualification_service_entrypoints.py")
    assert "dev_storage_anchor_service import open_database, serve" in source
    assert "qualification_anchor.py" in _source("qualification_trust_capsule.py")


def test_protected_state_is_not_disposable():
    source = _source("qualification_trust_capsule.py")
    docs = (ROOT / "docs/development/developer-qualification-trust-capsule.md").read_text(encoding="utf-8")
    assert "active-qualification.json" in source
    assert "historical evidence" in docs
    assert "must not rewind persistent ledgers" in docs


def test_production_scope_is_denied():
    for name in ("qualification_trust_capsule.py", "qualification_containment_launcher.py",
                 "qualification_credentials.py", "qualification_host_admin.py"):
        source = _source(name)
        assert "production_access" in source
        assert "False" in source
    assert "Server Phone" not in _source("qualification_host_admin.py")


def test_setup_is_non_effectful():
    tree = ast.parse(_source("qualification_host_setup.py"))
    prepare = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                   and node.name == "prepare_unprivileged")
    calls = [node for node in ast.walk(prepare) if isinstance(node, ast.Call)]
    assert not any(isinstance(call.func, ast.Attribute) and call.func.attr in {"run", "Popen", "system"}
                   for call in calls)
    assert "qualification execution" not in _source("qualification_host_setup.py").lower()


def test_traceability_is_deferred_and_complete():
    matrix = json.loads((ROOT / "contracts/dev-storage/qtc-source-traceability.json").read_text())
    assert matrix["qualification_execution"] == "DEFERRED_EXECUTION"
    assert [row["id"] for row in matrix["acceptance"]] == [f"QTC-G{i:02d}" for i in range(1, 25)]
    assert all(row["source_disposition"] != "PASS" for row in matrix["acceptance"])
    assert [row["id"] for row in matrix["ote_first_enrollment"]] == [f"OTE-F0{i}" for i in range(1, 7)]
    assert all(row["source_disposition"] == "SOURCE_IMPLEMENTED_UNVALIDATED"
               for row in matrix["ote_first_enrollment"])


def test_handover_keeps_execution_deferred():
    taskfile = (ROOT / "Taskfile.yml").read_text(encoding="utf-8")
    assert "lite:dev:qualification:regression:qtc" in taskfile
    assert "test_dev_storage_qtc_source.py" in taskfile
    assert '"qualification_execution": "not_started"' in _source("qualification_trust_capsule.py")
