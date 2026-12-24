#!/usr/bin/env python3
"""Pocket Lab Lite Autonomous Qualification Trust Capsule (QTC).

This module is the small source-owned boundary between the unprivileged QL-I
executor and independently administered qualification infrastructure.  It
does not grant authority from the checkout.  The provisioning policy,
approved-bundle record, service identities and candidate eligibility record
are all external protected inputs.  The administrator service exposes one
fixed reconciliation operation; it never accepts a command, executable path,
destination or arbitrary environment from a candidate.

The functions in this file are deliberately usable by a future protected
installation and by read-only host discovery.  This implementation session
does not invoke the administrator service, create identities, install units,
write keys, change namespaces/cgroups/firewalls or start services.
"""
from __future__ import annotations

import argparse
import ast
import base64
from datetime import datetime, timedelta, timezone
import grp
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shutil
import socket
import sqlite3
import stat
import struct
import subprocess
import sys
import tempfile
import time
from typing import Any

import dev_storage_policy as p
from dev_storage_r01_live_policy import load as load_qli_policy
from dev_storage_r01_live_policy import require_complete_qli_policy


VERSION = "pocketlab-lite.qtc/v1"
POLICY_VERSION = "pocketlab-lite.qtc-provisioning-policy/v1"
BUNDLE_VERSION = "pocketlab-lite.qtc-trusted-bundle/v1"
REQUEST_VERSION = "pocketlab-lite.qtc-admin-request/v1"
RESPONSE_VERSION = "pocketlab-lite.qtc-admin-response/v1"
DELEGATED_REQUEST_VERSION = "pocketlab-lite.qtc-delegated-request/v1"
DELEGATED_RESPONSE_VERSION = "pocketlab-lite.qtc-delegated-response/v1"
REPOSITORY = "dexter-lab-ctrl/pocket-lab-lite"
BRANCH = "feat/dev-storage-p5-automated-maintenance"
MAX_RECORD = 512 * 1024
MAX_MESSAGE = 96 * 1024
SOCKET_TIMEOUT = 5
# Candidate publication performs an independent trusted-bundle and artifact
# observation verification on the administrator side. That bounded work can
# legitimately exceed the short transport timeout used by ordinary requests;
# keep the longer limit specific to this fixed operation.
ADMIN_CANDIDATE_TIMEOUT = 30
# Containment refresh starts a bounded oneshot observer through systemd.  Its
# service-side start bound is 30 seconds, so the client needs a slightly larger
# transport window to receive the already-recorded response instead of
# misclassifying a successful refresh as unavailable.
ADMIN_CONTAINMENT_TIMEOUT = 35
FRESHNESS_SKEW_SECONDS = 5
CONTAINMENT_PROBE_ID = "qtc-containment-fixed-v1"
SERVICE_READINESS_TIMEOUT = 30.0

TRUST_ROOT = Path("/opt/pocketlab-qualification")
APPROVED_BUNDLE_ROOT = TRUST_ROOT / "approved"
INTERPRETER_PATH = Path("/usr/bin/python3")
STATE_ROOT = Path("/var/lib/pocketlab-qualification")
RUN_ROOT = Path("/run/pocketlab-qualification")
POLICY_PATH = Path("/etc/pocketlab-lite/qtc-provisioning.json")
RUN_ENV_PATH = Path("/etc/pocketlab-lite/qtc-run.env")
DEFAULT_ADMIN_SOCKET = RUN_ROOT / "admin.sock"
DELEGATED_AUTHORITY_SOCKET = RUN_ROOT / "delegated-authority" / "authority.sock"
APPROVAL_RECORD_PATH = Path("/etc/pocketlab-lite/qtc-approved-bundle.json")
CANDIDATE_RECORD_PATH = Path("/etc/pocketlab-lite/qtc-candidate-eligibility.json")
# The producer reviewer owns this non-secret integrity record.  Keeping it in
# the reviewer state directory avoids granting the reviewer write access to
# /etc while still allowing the delegated authority to read the signed result.
ARTIFACT_MANIFEST_PATH = STATE_ROOT / "producer-reviewer" / "artifact-manifest.json"
CONTAINMENT_NETNS_PATH = Path("/run/netns/pocketlab-qualification")
CONTAINMENT_LAUNCHER_SOCKET = RUN_ROOT / "containment-launcher.sock"
SERVICE_UNIT_TRANSITION_STATE = TRUST_ROOT / "service-unit-transition.json"

REQUIRED_BUNDLE_FILES = (
    "scripts/dev/lite/qualification_host_setup.py",
    "scripts/dev/lite/qualification_os_prerequisites.py",
    "scripts/dev/lite/qualification_host_admin.py",
    "scripts/dev/lite/qualification_host_enrollment.py",
    "scripts/dev/lite/qualification_dependency_provenance.py",
    "scripts/dev/lite/qli-enroll",
    "scripts/dev/lite/qualification_delegated_authority.py",
    "scripts/dev/lite/qualification_trust_capsule.py",
    "scripts/dev/lite/qualification_cli.py",
    "scripts/dev/lite/qualification_containment_observer.py",
    "scripts/dev/lite/qualification_containment_launcher.py",
    "scripts/dev/lite/qualification_service_entrypoints.py",
    "scripts/dev/lite/qualification_containment_enforcement.py",
    "scripts/dev/lite/qualification_independent_authority.py",
    "scripts/dev/lite/qualification_runtime_readback.py",
    "scripts/dev/lite/qualification_producer_review.py",
    "scripts/dev/lite/qualification_egress.py",
    "scripts/dev/lite/qualification_p5_authorization.py",
    "scripts/dev/lite/run-p5-qualification.py",
    "scripts/dev/lite/dev_storage_p5_qualification_runner.py",
    # The fixed P5 runner executes these reviewed source-owned lanes from the
    # protected checkout.  Keep the lane files in the bundle instead of
    # shipping a runner whose first request can only fail on missing tests.
    "tests/dev/test_dev_storage_p5_policy.py",
    "tests/dev/test_dev_storage_p5_admission.py",
    "tests/dev/test_dev_storage_p5_orchestration.py",
    "tests/dev/test_dev_storage_p5_scheduler.py",
    "tests/dev/test_dev_storage_p5_accounting.py",
    "tests/dev/test_dev_storage_p5_sqlite.py",
    "scripts/dev/lite/qualification_credentials.py",
    "scripts/dev/lite/qualification_anchor.py",
    "scripts/dev/lite/dev_storage_policy.py",
    "scripts/dev/lite/dev_storage_fs.py",
    "scripts/dev/lite/dev_storage_observation.py",
    "scripts/dev/lite/dev_storage_receipts.py",
    "scripts/dev/lite/dev_storage_planning.py",
    "scripts/dev/lite/dev_storage_inventory.py",
    "scripts/dev/lite/dev_storage_adapters.py",
    "scripts/dev/lite/dev_storage_trust_anchor.py",
    "scripts/dev/lite/dev_storage_anchor_service.py",
    "scripts/dev/lite/dev_storage_r01_live_policy.py",
    "scripts/dev/lite/dev_storage_case_resources.py",
    "scripts/dev/lite/dev_storage_r01_live_scope.py",
    "scripts/dev/lite/dev_storage_r01_live_status.py",
    # P5 lanes use the existing P4/P5 maintenance graph and its fixed
    # integration digest.  These are reviewed inputs to that graph, not a
    # second execution or privilege mechanism.
    "scripts/dev/lite/docs_scratch_lifecycle.py",
    "scripts/dev/lite/dev_storage_manager.py",
    "scripts/dev/lite/run-docs-tests.py",
    "scripts/dev/lite/dev_storage_browser.py",
    "scripts/dev/lite/dev_storage_producers.py",
    "scripts/dev/lite/dev_storage_p4_qualification.py",
    "scripts/dev/lite/dev_storage_case_runner.py",
    "scripts/dev/lite/dev_storage_synthetic_case.py",
    "scripts/dev/lite/dev_storage_run_quiescence.py",
    "scripts/dev/lite/run-coordinated-runtime-qualification.py",
    "scripts/dev/lite/dev_storage_retained_reports.py",
    "scripts/dev/lite/validation_evidence.py",
    "scripts/dev/lite/qualification_controller.py",
    "scripts/dev/lite/dev_storage_real_lifecycle_case.py",
    "scripts/dev/lite/dev_storage_controller_case.py",
    "scripts/dev/lite/security_assurance_report.py",
    # The P5 maintenance graph reaches these reviewed helpers through the
    # controller/reporting path.  Keep the complete local-import closure in
    # the protected bundle so enrollment cannot publish a runner that fails
    # only after the protected process imports its first lane dependency.
    "scripts/dev/lite/harness.py",
    "scripts/dev/lite/qualification_machine_controller.py",
    "scripts/dev/lite/qualification_trust_bootstrap.py",
    "scripts/dev/lite/security_assurance.py",
    "scripts/dev/lite/security_assurance_report_core.py",
    "scripts/dev/lite/security_assurance_toolchain.py",
    "scripts/dev/lite/qualification_ql_i.py",
    "scripts/dev/lite/redaction_check.py",
    "scripts/dev/lite/security_assurance_runtime_tunnel.py",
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
    "contracts/dev-storage/p5-maintenance.schema.json",
    "contracts/dev-storage/p5-maintenance-result.schema.json",
    "contracts/dev-storage/p5-maintenance-state.schema.json",
    "contracts/dev-storage/p5-maintenance-dirty.schema.json",
    "contracts/dev-storage/p5-producer-reservation.schema.json",
    "contracts/dev-storage/policy.schema.json",
    "contracts/dev-storage/producer-registry.schema.json",
    # The protected C3 service validates the first P4 trust checkpoint during
    # the source-owned fresh P3/P4 bootstrap.  Keep its schema in the reviewed
    # bundle; otherwise the service can start successfully but reject the
    # first legitimate bootstrap transition as an opaque request failure.
    "contracts/dev-storage/p4-trust-anchor-checkpoint.schema.json",
    "contracts/dev-storage/qtc-candidate-eligibility.schema.json",
    "contracts/dev-storage/qtc-artifact-observation.schema.json",
    "contracts/dev-storage/qtc-containment-observation.schema.json",
    "contracts/dev-storage/qtc-credential-lifecycle.schema.json",
    "contracts/dev-storage/qtc-enrollment-plan.schema.json",
    "contracts/dev-storage/qtc-enrollment-state.schema.json",
    "contracts/dev-storage/qtc-fresh-anchor-binding-state.schema.json",
    "contracts/dev-storage/p5-qualification-run.schema.json",
    "contracts/dev-storage/p5-qualification-preparation.schema.json",
    "contracts/dev-storage/p5-qualification-authorization.schema.json",
    "contracts/dev-storage/qtc-upgrade-contract.schema.json",
    "contracts/dev-storage/qtc-upgrade-state.schema.json",
    "contracts/dev-storage/qtc-host-readiness.schema.json",
    "contracts/dev-storage/qtc-producer-review-attestation.schema.json",
    "contracts/dev-storage/qtc-provisioning-policy.schema.json",
    "contracts/dev-storage/qtc-source-traceability.json",
    "contracts/dev-storage/qtc-source-traceability.schema.json",
    "contracts/dev-storage/qtc-trusted-bundle.schema.json",
    "contracts/dev-storage/qtc-trusted-installation-manifest.json",
    "services/systemd/pocketlab-qualification-signer.service",
    "services/systemd/pocketlab-qualification-runtime-observer.service",
    "services/systemd/pocketlab-qualification-producer-reviewer.service",
    "services/systemd/pocketlab-qualification-c3.service",
    "services/systemd/pocketlab-qualification-credential-custodian.service",
    "services/systemd/pocketlab-qualification-delegated-authority.service",
    "services/systemd/pocketlab-qualification-containment-observer.service",
    "services/systemd/pocketlab-qualification-containment-launcher.service",
    "services/systemd/pocketlab-qualification-containment-launcher.socket",
    "services/systemd/pocketlab-qualification-admin.service",
    # Complete local import closure for the fixed producer/reviewer graph.
    "scripts/dev/lite/dev_storage_accounting.py",
    "scripts/dev/lite/dev_storage_accounting_authority.py",
    "scripts/dev/lite/dev_storage_accounting_client.py",
    "scripts/dev/lite/dev_storage_accounting_enforcement.py",
    "scripts/dev/lite/dev_storage_accounting_journal.py",
    "scripts/dev/lite/dev_storage_accounting_protocol.py",
    "scripts/dev/lite/dev_storage_accounting_sqlite.py",
    "scripts/dev/lite/dev_storage_accounting_transport.py",
    "scripts/dev/lite/dev_storage_accounting_trust.py",
    "scripts/dev/lite/dev_storage_activation.py",
    "scripts/dev/lite/dev_storage_actual_accounting.py",
    "scripts/dev/lite/dev_storage_admission.py",
    "scripts/dev/lite/dev_storage_allocation.py",
    "scripts/dev/lite/dev_storage_allocation_fs.py",
    "scripts/dev/lite/dev_storage_archive.py",
    "scripts/dev/lite/dev_storage_assurance.py",
    "scripts/dev/lite/dev_storage_authority.py",
    "scripts/dev/lite/dev_storage_cache_authority.py",
    "scripts/dev/lite/dev_storage_cache_coordination.py",
    "scripts/dev/lite/dev_storage_cache_generation.py",
    "scripts/dev/lite/dev_storage_cache_payload.py",
    "scripts/dev/lite/dev_storage_capacity.py",
    "scripts/dev/lite/dev_storage_case_evidence.py",
    "scripts/dev/lite/dev_storage_child_session.py",
    "scripts/dev/lite/dev_storage_component_authority.py",
    "scripts/dev/lite/dev_storage_consumer_census.py",
    "scripts/dev/lite/dev_storage_dependency_authority.py",
    "scripts/dev/lite/dev_storage_execution.py",
    "scripts/dev/lite/dev_storage_lifecycle_effects.py",
    "scripts/dev/lite/dev_storage_maintenance.py",
    "scripts/dev/lite/dev_storage_package_authority.py",
    "scripts/dev/lite/dev_storage_package_integrity.py",
    "scripts/dev/lite/dev_storage_package_producer.py",
    "scripts/dev/lite/dev_storage_pagination.py",
    "scripts/dev/lite/dev_storage_pressure.py",
    "scripts/dev/lite/dev_storage_profiles.py",
    "scripts/dev/lite/dev_storage_protected.py",
    "scripts/dev/lite/dev_storage_provider.py",
    "scripts/dev/lite/dev_storage_pypi_generation.py",
    "scripts/dev/lite/dev_storage_qualification_authority.py",
    "scripts/dev/lite/dev_storage_qualification_preflight.py",
    "scripts/dev/lite/dev_storage_real_case.py",
    "scripts/dev/lite/dev_storage_recovery.py",
    "scripts/dev/lite/dev_storage_references.py",
    "scripts/dev/lite/dev_storage_report_authority.py",
    "scripts/dev/lite/dev_storage_reservation.py",
    "scripts/dev/lite/dev_storage_runtime_provenance.py",
    "scripts/dev/lite/dev_storage_schedule.py",
    "scripts/dev/lite/dev_storage_summary_authority.py",
    "scripts/dev/lite/dev_storage_tree.py",
    "scripts/dev/lite/documentation_security_tools.py",
    "scripts/dev/lite/release_source_package.py",
    "scripts/dev/lite/release_source_sbom.py",
)

SERVICE_NAMES = (
    "signer",
    "runtime_observer",
    "producer_reviewer",
    "c3",
    "credential_custodian",
    "containment_observer",
    "delegated_authority",
    "administrator",
)

SERVICE_UNITS = {
    "signer": "pocketlab-qualification-signer.service",
    "runtime_observer": "pocketlab-qualification-runtime-observer.service",
    "producer_reviewer": "pocketlab-qualification-producer-reviewer.service",
    "c3": "pocketlab-qualification-c3.service",
    "credential_custodian": "pocketlab-qualification-credential-custodian.service",
    "containment_observer": "pocketlab-qualification-containment-observer.service",
    "delegated_authority": "pocketlab-qualification-delegated-authority.service",
    "administrator": "pocketlab-qualification-admin.service",
}

AUXILIARY_UNITS = (
    "pocketlab-qualification-containment-launcher.service",
    "pocketlab-qualification-containment-launcher.socket",
)

SERVICE_ACCOUNTS = {
    "signer": "pocketlab-qualification-signer",
    "runtime_observer": "pocketlab-qualification-runtime-observer",
    "producer_reviewer": "pocketlab-qualification-producer-reviewer",
    "c3": "pocketlab-qualification-c3",
    "credential_custodian": "pocketlab-qualification-credential-custodian",
    "containment_observer": "pocketlab-qualification-containment-observer",
    "delegated_authority": "pocketlab-qualification-delegated-authority",
    "administrator": "pocketlab-qualification-admin",
}

PATH_NAMES = (
    "trusted_root",
    "state_root",
    "run_root",
    "admin_socket",
    "bundle_record",
    "candidate_record",
    "containment_record",
    "credential_state",
    "delegated_state",
    "approved_bundle_root",
)

POLICY_KEYS = {
    "schema_version",
    "repository",
    "branch",
    "environment",
    "qli_policy_digest",
    "policy_revision",
    "authority_epoch",
    "delegation_revision",
    "expires_at",
    "revoked",
    "administrator",
    "root_of_trust",
    "delegated_authority",
    "executor_uid",
    "paths",
    "services",
    "allowed_actions",
    "candidate_eligibility",
    "containment",
    "resource_scope",
    "production_access",
    "qualification_execution",
    "signature",
    "sanitized",
}

BUNDLE_KEYS = {
    "schema_version",
    "bundle_version",
    "source_identity",
    "file_digests",
    "file_metadata",
    "dependencies",
    "dependency_provenance",
    "native_prerequisites",
    "source_materialization",
    "interpreter",
    "architecture",
    "entrypoints",
    "policy_revision",
    "authority_epoch",
    "approved_at",
    "expires_at",
    "revoked",
    "approver_key_id",
    "approver_public_key",
    "independent_approval",
    "production_access",
    "signature",
}

BUNDLE_FILE_METADATA_KEYS = {
    "file_type", "git_mode", "installed_owner", "installed_group",
    "installed_mode", "protected_destination", "entrypoint", "sha256",
}

CANDIDATE_KEYS = {
    "schema_version",
    "repository",
    "branch",
    "candidate_commit",
    "candidate_tree",
    "baseline_commit",
    "workspace_identity",
    "artifact_digests",
    "trusted_bundle_digest",
    "policy_revision",
    "authority_epoch",
    "delegation_revision",
    "environment",
    "expires_at",
    "revoked",
    "production_access",
    "qualification_execution",
    "approver_key_id",
    "delegation_scope_digest",
    "artifact_manifest_digest",
    "signature",
}

ARTIFACT_MANIFEST_KEYS = {
    "schema_version", "repository", "branch", "candidate_commit", "candidate_tree",
    "baseline_commit", "artifact_digests", "trusted_bundle_digest", "policy_revision",
    "authority_epoch", "delegation_revision", "observed_at", "fresh_until",
    "observer_key_id", "observation_digest", "signature", "production_access",
    "qualification_execution", "sanitized",
}

CONTAINMENT_KEYS = {
    "schema_version",
    "observation_id",
    "run_id",
    "host_identity",
    "network_namespace",
    "network_namespace_path",
    "cgroup_identity",
    "launcher_sha256",
    "enforcement_config_sha256",
    "policy_digest",
    "qli_policy_digest",
    "observed_at",
    "fresh_until",
    "freshness_seconds",
    "allowed_hosts",
    "destination_bindings",
    "observation_level",
    "behavioral_evidence",
    "child_processes_contained",
    "dns_contained",
    "redirects_contained",
    "production_access",
    "resource_scope_digest",
    "observer_uid",
    "observer_key_id",
    "signature",
    "sanitized",
}

CONTAINMENT_BEHAVIORAL_KEYS = {
    "status", "probe_id", "run_id", "qtc_policy_digest", "qli_policy_digest",
    "network_namespace", "cgroup_identity", "resource_scope_digest",
    "destination_bindings_digest", "observed_at", "structural_readback_digest",
    "child_processes_contained", "descendants_contained", "approved_connectivity",
    "dns_contained", "redirects_contained", "destination_restriction",
    "host_isolation", "production_isolation", "resource_scope_observed",
    "evidence_dimensions",
}

CONTAINMENT_DIMENSION_KEYS = {
    "configured_policy": {
        "allowed_hosts_digest", "destination_bindings_digest", "network_namespace",
        "production_access", "egress_policy_digest",
    },
    "application_behavior": {
        "approved_destination_reached", "redirect_rejected",
        "unapproved_destination_rejected", "sanitized_environment",
    },
    "effective_native_enforcement": {
        "status", "reason", "destination_denial_observed", "dns_denial_observed",
        "production_route_denial_observed",
    },
}

ROOT_OF_TRUST_KEYS = {
    "key_id", "public_key", "custody", "private_key_access", "offline_after_enrollment"
}

DELEGATED_AUTHORITY_KEYS = {
    "key_id", "public_key", "purpose", "scope_digest", "issued_by", "expires_at", "revoked",
    "service_uid", "socket", "unit",
}

REVIEWER_ATTESTATION_KEYS = {
    "schema_version", "case_id", "run_id", "source_commit", "source_tree",
    "draft_digest", "artifact_digest", "resource_observation_digest",
    "preservation_digest", "reviewer_identity", "reviewer_key_id", "observed_at",
    "production_access", "signature", "sanitized",
}


class QTCError(ValueError):
    """Sanitized fail-closed QTC disposition."""


def _fail(code: str) -> None:
    raise QTCError(code)


def _utc(at: datetime | None = None) -> str:
    return (at or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")


def _instant(value: object) -> datetime:
    if not isinstance(value, str):
        _fail("QTC_TIMESTAMP_INVALID")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise QTCError("QTC_TIMESTAMP_INVALID") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        _fail("QTC_TIMESTAMP_INVALID")
    return parsed.astimezone(timezone.utc)


def _hex(value: object, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def _name(value: object, code: str = "QTC_IDENTIFIER_INVALID") -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:@/-]{1,200}", value):
        _fail(code)
    return value


def _b64decode(value: object, code: str) -> bytes:
    if not isinstance(value, str) or len(value) > 2048:
        _fail(code)
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (TypeError, ValueError) as exc:
        raise QTCError(code) from exc


def _signed_body(value: dict) -> dict:
    return {key: item for key, item in value.items() if key != "signature"}


def _verify_signature(value: dict, public_key: str, *, code: str) -> None:
    if not _hex(public_key, 64):
        _fail(code)
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(
            _b64decode(value.get("signature"), code), p.canonical(_signed_body(value)))
    except QTCError:
        raise
    except ImportError as exc:
        raise QTCError("QTC_SIGNATURE_VERIFICATION_UNAVAILABLE") from exc
    except Exception as exc:
        raise QTCError(code) from exc


def _canonical_ip_values(values: list[str]) -> list[str]:
    return sorted(values, key=lambda value: (
        ipaddress.ip_address(value).version, ipaddress.ip_address(value)))


def _destination_bindings(value: object) -> dict:
    """Validate the administrator-resolved destination and DNS binding."""
    required = {"allowed_hosts", "ipv4", "ipv6", "dns_servers", "digest"}
    if not isinstance(value, dict) or set(value) != required:
        _fail("QTC_CONTAINMENT_BINDINGS_INVALID")
    hosts = value["allowed_hosts"]
    if (not isinstance(hosts, list) or not hosts or hosts != sorted(set(hosts))
            or any(not isinstance(item, str) or not re.fullmatch(r"[a-z0-9.-]{1,253}", item)
                   for item in hosts)):
        _fail("QTC_CONTAINMENT_BINDINGS_INVALID")
    normalized = {}
    for key, version in (("ipv4", 4), ("ipv6", 6), ("dns_servers", None)):
        items = value[key]
        if not isinstance(items, list):
            _fail("QTC_CONTAINMENT_BINDINGS_INVALID")
        normalized_items = []
        for item in items:
            if not isinstance(item, str):
                _fail("QTC_CONTAINMENT_BINDINGS_INVALID")
            try:
                parsed = ipaddress.ip_address(item)
            except ValueError as exc:
                raise QTCError("QTC_CONTAINMENT_BINDINGS_INVALID") from exc
            if version is not None and parsed.version != version:
                _fail("QTC_CONTAINMENT_BINDINGS_INVALID")
            normalized_items.append(str(parsed))
        if (len(normalized_items) != len(set(normalized_items))
                or normalized_items != _canonical_ip_values(normalized_items)):
            _fail("QTC_CONTAINMENT_BINDINGS_INVALID")
        normalized[key] = normalized_items
    if not normalized["ipv4"] and not normalized["ipv6"]:
        _fail("QTC_CONTAINMENT_BINDINGS_EMPTY")
    expected = {"allowed_hosts": hosts, **normalized}
    if value["digest"] != p.digest(expected):
        _fail("QTC_CONTAINMENT_BINDINGS_DIGEST_INVALID")
    return {**expected, "digest": value["digest"]}


def _regular(path: Path, *, owner: int | None = None, private: bool = False,
             code: str = "QTC_CUSTODY_INVALID") -> os.stat_result:
    if not path.is_absolute() or path.is_symlink():
        _fail(code)
    try:
        info = path.lstat()
    except OSError as exc:
        raise QTCError(code) from exc
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        _fail(code)
    if owner is not None and info.st_uid != owner:
        _fail(code)
    mask = 0o077 if private else 0o022
    if stat.S_IMODE(info.st_mode) & mask:
        _fail(code)
    return info


def _directory(path: Path, *, owner: int | None = None,
               code: str = "QTC_CUSTODY_INVALID") -> os.stat_result:
    if not path.is_absolute() or path.is_symlink():
        _fail(code)
    try:
        info = path.stat()
    except OSError as exc:
        raise QTCError(code) from exc
    if not stat.S_ISDIR(info.st_mode) or info.st_nlink < 2:
        _fail(code)
    if owner is not None and info.st_uid != owner:
        _fail(code)
    if stat.S_IMODE(info.st_mode) & 0o022:
        _fail(code)
    return info


def _read_record(path: Path, *, owner: int | None = None, private: bool = False,
                 code: str = "QTC_RECORD_INVALID") -> dict:
    _regular(path, owner=owner, private=private, code=code)
    try:
        raw = path.read_bytes()
        if not raw or len(raw) > MAX_RECORD:
            _fail("QTC_RECORD_SIZE_INVALID")
        value = p.decode(raw)
    except QTCError:
        raise
    except (OSError, TypeError, ValueError) as exc:
        raise QTCError(code) from exc
    if not isinstance(value, dict):
        _fail(code)
    return value


def _safe_relative(value: object) -> bool:
    return (isinstance(value, str) and 1 <= len(value) <= 240 and
            not value.startswith("/") and "\\" not in value and
            all(part not in {"", ".", ".."} and re.fullmatch(r"[A-Za-z0-9_.@-]{1,120}", part)
                for part in value.split("/")))


def _local_imports(path: Path, bundle_root: Path) -> set[str]:
    """Return local Python modules statically reachable from one bundle file."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (OSError, UnicodeError, SyntaxError) as exc:
        raise QTCError("QTC_BUNDLE_DEPENDENCY_GRAPH_INVALID") from exc
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module)
            if node.module == "scripts.dev.lite":
                names.update(node.module + "." + alias.name for alias in node.names)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id == "__import__" and node.args
              and isinstance(node.args[0], ast.Constant)
              and isinstance(node.args[0].value, str)):
            names.add(node.args[0].value)
    relatives = set()
    for name in names:
        parts = name.split(".")
        if parts[:3] == ["scripts", "dev", "lite"]:
            relative = "/".join(parts[3:]) + ".py"
        else:
            relative = parts[0] + ".py"
        candidate = "scripts/dev/lite/" + relative
        if relative and (bundle_root / candidate).is_file():
            relatives.add(candidate)
    return relatives


def _verify_bundle_dependency_closure(bundle_root: Path, file_digests: dict) -> None:
    """Fail closed when a protected bundle omits a reachable local module."""
    declared = set(file_digests)
    pending = [bundle_root / relative for relative in declared
               if relative.startswith("scripts/dev/lite/") and relative.endswith(".py")]
    seen: set[Path] = set()
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        for relative in _local_imports(path, bundle_root):
            if relative not in declared:
                raise QTCError("QTC_BUNDLE_DEPENDENCY_CLOSURE_INCOMPLETE")
            candidate = bundle_root / relative
            if candidate not in seen:
                pending.append(candidate)


def _validate_source_materialization(value: object, source: dict) -> dict:
    required = {"schema_version", "format", "relative_path", "sha256", "size",
                "source_identity", "head"}
    expected_source = {"repository": source["repository"], "branch": BRANCH,
                       "commit": source["commit"], "tree": source["tree"]}
    if (not isinstance(value, dict) or set(value) != required
            or value["schema_version"] != "pocketlab-lite.qtc-source-materialization/v1"
            or value["format"] != "git-bundle"
            or value["relative_path"] != "source-materialization/reviewed-source.bundle"
            or not _hex(value["sha256"], 64) or type(value["size"]) is not int
            or value["size"] <= 0 or value["source_identity"] != expected_source
            or value["head"] != source["commit"]):
        _fail("QTC_SOURCE_MATERIALIZATION_INVALID")
    return value


def _validate_dependency_provenance(record: dict) -> None:
    dependencies = record.get("dependencies")
    provenance = record.get("dependency_provenance")
    if (not isinstance(dependencies, list) or not isinstance(provenance, list)
            or len(dependencies) != len(provenance)):
        _fail("QTC_DEPENDENCY_PROVENANCE_INVALID")
    expected = []
    for item in dependencies:
        if (not isinstance(item, dict) or set(item) != {"name", "version", "digest"}
                or not _name(item["name"]) or not _name(item["version"])
                or not _hex(item["digest"], 64)):
            _fail("QTC_BUNDLE_DEPENDENCIES_INVALID")
        expected.append(item["name"])
    observed = []
    for item in provenance:
        if (not isinstance(item, dict) or set(item) != {"identity", "provenance"}
                or not isinstance(item["identity"], dict)
                or not isinstance(item["provenance"], dict)):
            _fail("QTC_DEPENDENCY_PROVENANCE_INVALID")
        identity = item["identity"]
        if (set(identity) != {"name", "version", "digest"}
                or identity["name"] not in expected
                or not _name(identity["version"]) or not _hex(identity["digest"], 64)
                or item["provenance"].get("schema_version")
                != "pocketlab-lite.qtc-dependency-provenance/v1"):
            _fail("QTC_DEPENDENCY_PROVENANCE_INVALID")
        if identity not in dependencies:
            _fail("QTC_DEPENDENCY_PROVENANCE_INVALID")
        observed.append(identity["name"])
    if sorted(observed) != sorted(expected) or len(set(observed)) != len(observed):
        _fail("QTC_DEPENDENCY_PROVENANCE_INVALID")
    for item in provenance:
        name = item["identity"]["name"]
        current = _dependency_observation(name)
        if current != item:
            _fail("QTC_DEPENDENCY_CHANGED")


def _outside(path: Path, root: Path) -> bool:
    try:
        return path.is_absolute() and not path.resolve(strict=False).is_relative_to(root.resolve(strict=False))
    except OSError:
        return False


def _path_digest(path: Path) -> str:
    return hashlib.sha256(os.fsencode(str(path))).hexdigest()


def _file_digest(path: Path) -> str:
    _regular(path, code="QTC_BUNDLE_FILE_CUSTODY_INVALID")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(128 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _trusted_interpreter() -> tuple[Path, str]:
    """Resolve the fixed system interpreter without accepting a writable link."""
    current = INTERPRETER_PATH
    seen: set[Path] = set()
    for _ in range(8):
        if current in seen or not current.is_absolute() or not current.is_relative_to(Path("/usr")):
            _fail("QTC_INTERPRETER_CUSTODY_INVALID")
        seen.add(current)
        try:
            info = current.lstat()
        except OSError as exc:
            raise QTCError("QTC_INTERPRETER_UNAVAILABLE") from exc
        if info.st_uid != 0 or info.st_nlink != 1:
            _fail("QTC_INTERPRETER_CUSTODY_INVALID")
        if stat.S_ISLNK(info.st_mode):
            target = os.readlink(current)
            current = (current.parent / target).resolve(strict=False)
            continue
        _regular(current, owner=0, code="QTC_INTERPRETER_CUSTODY_INVALID")
        return current, _file_digest(current)
    _fail("QTC_INTERPRETER_CUSTODY_INVALID")


def _architecture() -> str:
    return {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(
        platform.machine().lower(), "unsupported")


DEPENDENCY_NAMES = ("cryptography", "jsonschema")
NATIVE_PREREQUISITES = (
    ("git", Path("/usr/bin/git"), True),
    ("systemctl", Path("/usr/bin/systemctl"), True),
    ("ip", Path("/usr/sbin/ip"), True),
    ("nft", Path("/usr/sbin/nft"), True),
    ("nsenter", Path("/usr/bin/nsenter"), True),
)


def _dependency_observation(name: str) -> dict:
    """Collect dependency evidence through the fixed system interpreter."""
    if name not in DEPENDENCY_NAMES:
        _fail("QTC_DEPENDENCY_SCOPE_INVALID")
    module_root = Path(__file__).resolve().parent
    code = (
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import qualification_dependency_provenance as provenance\n"
        "print(json.dumps(provenance.collect_local(sys.argv[2]), sort_keys=True, "
        "separators=(',', ':'), ensure_ascii=True))\n"
    )
    try:
        _trusted_interpreter()
        result = subprocess.run(
            [str(INTERPRETER_PATH), "-I", "-B", "-c", code, str(module_root), name],
            check=True, timeout=30, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONNOUSERSITE": "1"},
        )
        value = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, TypeError, ValueError,
            UnicodeError, json.JSONDecodeError) as exc:
        raise QTCError("QTC_DEPENDENCY_UNAVAILABLE:" + name) from exc
    identity = value.get("identity") if isinstance(value, dict) else None
    provenance = value.get("provenance") if isinstance(value, dict) else None
    if (not isinstance(identity, dict) or set(identity) != {"name", "version", "digest"}
            or identity["name"] != name or not _name(identity["version"])
            or not _hex(identity["digest"], 64) or not isinstance(provenance, dict)
            or provenance.get("schema_version") != "pocketlab-lite.qtc-dependency-provenance/v1"):
        _fail("QTC_DEPENDENCY_PROVENANCE_INVALID:" + name)
    return {"identity": identity, "provenance": provenance}


def _dependency_identity(name: str) -> dict:
    return _dependency_observation(name)["identity"]


def _dependency_provenance(name: str) -> dict:
    return _dependency_observation(name)["provenance"]


def _native_prerequisites() -> list[dict]:
    """Inventory only the fixed native tools used by the protected path."""
    observed = []
    for name, lexical, required in NATIVE_PREREQUISITES:
        current = lexical
        chain = []
        seen: set[Path] = set()
        status = "verified"
        reason = ""
        resolved = None
        digest = None
        try:
            for _ in range(8):
                if current in seen or not current.is_absolute() or not current.is_relative_to(Path("/usr")):
                    status, reason = "invalid", "DEPENDENCY_PATH_UNSUPPORTED"
                    break
                seen.add(current)
                info = current.lstat()
                chain.append({"path": str(current), "uid": info.st_uid,
                              "mode": stat.S_IMODE(info.st_mode),
                              "type": "symlink" if stat.S_ISLNK(info.st_mode) else "regular"})
                if stat.S_ISLNK(info.st_mode):
                    current = (current.parent / os.readlink(current)).resolve(strict=False)
                    continue
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                        or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
                    status, reason = "invalid", "DEPENDENCY_CUSTODY_INVALID"
                    break
                resolved = str(current)
                digest = _file_digest(current)
                break
            else:
                status, reason = "invalid", "DEPENDENCY_CUSTODY_INVALID"
        except FileNotFoundError:
            status, reason = "missing", "DEPENDENCY_NOT_INSTALLED"
        except (OSError, QTCError):
            status, reason = "invalid", "DEPENDENCY_CUSTODY_INVALID"
        item = {"name": name, "path": str(lexical), "required": required,
                "status": status, "reason": reason, "resolved_path": resolved,
                "sha256": digest, "chain": chain}
        observed.append(item)
    return observed


def _validate_native_prerequisites(value: object, *, require_verified: bool = False) -> list[dict]:
    if (not isinstance(value, list) or len(value) != len(NATIVE_PREREQUISITES)
            or [item.get("name") for item in value if isinstance(item, dict)]
            != [item[0] for item in NATIVE_PREREQUISITES]):
        _fail("QTC_NATIVE_PREREQUISITES_INVALID")
    for item, (name, lexical, required) in zip(value, NATIVE_PREREQUISITES):
        if (not isinstance(item, dict)
                or set(item) != {"name", "path", "required", "status", "reason",
                                  "resolved_path", "sha256", "chain"}
                or item["name"] != name or item["path"] != str(lexical)
                or item["required"] is not required
                or item["status"] not in {"verified", "missing", "invalid"}
                or not isinstance(item["reason"], str)
                or (item["status"] == "verified"
                    and (not isinstance(item["resolved_path"], str)
                         or not _hex(item["sha256"], 64)))
                or (item["status"] != "verified"
                    and (item["resolved_path"] is not None or item["sha256"] is not None))
                or not isinstance(item["chain"], list)
                or (item["status"] == "verified" and not item["chain"])):
            _fail("QTC_NATIVE_PREREQUISITES_INVALID")
        if require_verified and (item["required"] and item["status"] != "verified"):
            _fail("QTC_NATIVE_PREREQUISITE_UNAVAILABLE:" + name)
    return value


def _validate_bundle_file_metadata(metadata: object, relative: str,
                                   *, owner: int) -> None:
    if (not isinstance(metadata, dict) or set(metadata) != BUNDLE_FILE_METADATA_KEYS
            or metadata["file_type"] != "regular"
            or metadata["git_mode"] not in {"100644", "100755"}
            or metadata["installed_owner"] != owner
            or metadata["installed_group"] != "root"
            or metadata["installed_mode"] not in {"0644", "0755"}
            or metadata["git_mode"] == "100755" and metadata["installed_mode"] != "0755"
            or metadata["git_mode"] == "100644" and metadata["installed_mode"] != "0644"
            or metadata["entrypoint"] != (relative == "scripts/dev/lite/qli-enroll")
            or not _hex(metadata["sha256"], 64)
            or not isinstance(metadata["protected_destination"], str)
            or Path(metadata["protected_destination"]) != (
                TRUST_ROOT / "bootstrap" / "source" / relative)):
        _fail("QTC_BUNDLE_FILE_METADATA_INVALID")


def source_identity(root: Path, *, allow_non_owner: bool = False) -> dict:
    """Read candidate identity without treating it as an approval.

    The fixed qualification checkout is intentionally owned by the executor,
    but its administrator-side observers still need to inspect its Git
    identity. Callers may opt into Git's exact-path ``safe.directory``
    exception only after independently validating that fixed path's custody.
    """
    root = Path(root).expanduser().resolve(strict=True)
    try:
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        def git(*args: str) -> str:
            command = ["git"]
            if allow_non_owner:
                command.extend(["-c", "safe.directory=" + str(root)])
            command.extend(["-C", str(root), *args])
            result = subprocess.run(command,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    text=True, check=True, timeout=10, env=env)
            return result.stdout.strip()
        remote = git("config", "--get", "remote.origin.url").removesuffix(".git")
        if remote == "git@github.com:" + REPOSITORY:
            remote = "https://github.com/" + REPOSITORY
        return {
            "repository": remote,
            "branch": git("symbolic-ref", "--short", "HEAD"),
            "commit": git("rev-parse", "HEAD"),
            "tree": git("rev-parse", "HEAD^{tree}"),
            "dirty": bool(git("status", "--porcelain", "--untracked-files=normal")),
        }
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"repository": None, "branch": None, "commit": None, "tree": None, "dirty": None}


def _host_identity() -> str:
    try:
        machine_id = Path("/etc/machine-id").read_text(encoding="ascii").strip()
        hostname = Path("/proc/sys/kernel/hostname").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError) as exc:
        raise QTCError("QTC_HOST_IDENTITY_UNAVAILABLE") from exc
    if not re.fullmatch(r"[0-9a-fA-F]{32}", machine_id) or not hostname:
        _fail("QTC_HOST_IDENTITY_UNAVAILABLE")
    return hashlib.sha256((machine_id.lower() + "\0" + hostname).encode("utf-8")).hexdigest()


def _namespace_identity() -> dict:
    try:
        info = os.stat("/proc/self/ns/net")
    except OSError as exc:
        raise QTCError("QTC_NETWORK_NAMESPACE_UNAVAILABLE") from exc
    return {"device": info.st_dev, "inode": info.st_ino}


def _cgroup_identity(path: Path) -> str:
    try:
        info = _directory(path)
        return p.digest({"device": info.st_dev, "inode": info.st_ino,
                         "mode": stat.S_IMODE(info.st_mode), "path": str(path)})
    except QTCError:
        raise
    except OSError as exc:
        raise QTCError("QTC_CGROUP_UNAVAILABLE") from exc


def _policy_paths(policy: dict) -> dict[str, Path]:
    paths = policy.get("paths")
    if not isinstance(paths, dict) or set(paths) != set(PATH_NAMES):
        _fail("QTC_POLICY_PATHS_INVALID")
    result = {}
    for name in PATH_NAMES:
        value = paths.get(name)
        if not isinstance(value, str) or not value.startswith("/") or ".." in Path(value).parts:
            _fail("QTC_POLICY_PATHS_INVALID")
        result[name] = Path(value)
    if result["admin_socket"] != DEFAULT_ADMIN_SOCKET:
        _fail("QTC_ADMIN_ENDPOINT_INVALID")
    if not _outside(result["trusted_root"], Path.home()) or result["trusted_root"] != TRUST_ROOT:
        _fail("QTC_TRUST_ROOT_INVALID")
    if result["state_root"] != STATE_ROOT or result["run_root"] != RUN_ROOT:
        _fail("QTC_STATE_ROOT_INVALID")
    if result["delegated_state"] != STATE_ROOT / "delegated":
        _fail("QTC_DELEGATION_STATE_SCOPE_INVALID")
    for name in ("bundle_record", "candidate_record", "containment_record", "credential_state", "delegated_state"):
        if name in {"bundle_record", "candidate_record"} and result[name] in {
                APPROVAL_RECORD_PATH, CANDIDATE_RECORD_PATH}:
            continue
        parent = result["trusted_root"] if name == "bundle_record" else (
            result["run_root"] if name == "containment_record" else result["state_root"])
        if result[name].is_relative_to(parent):
            continue
        _fail("QTC_POLICY_PATHS_INVALID")
    if result["bundle_record"] != APPROVAL_RECORD_PATH:
        _fail("QTC_BUNDLE_RECORD_SCOPE_INVALID")
    if result["candidate_record"] != CANDIDATE_RECORD_PATH:
        _fail("QTC_CANDIDATE_RECORD_SCOPE_INVALID")
    if result["approved_bundle_root"] != APPROVED_BUNDLE_ROOT:
        _fail("QTC_APPROVED_BUNDLE_SCOPE_INVALID")
    return result


def _validate_services(policy: dict, qli_policy: dict) -> dict:
    services = policy.get("services")
    if not isinstance(services, dict) or set(services) != set(SERVICE_NAMES):
        _fail("QTC_SERVICE_POLICY_INVALID")
    qli_authority = qli_policy.get("authority") or {}
    qli_c3 = qli_policy.get("c3") or {}
    qli_credentials = qli_policy.get("credentials") or {}
    expected = {
        "signer": (qli_authority.get("signer_service_uid"), qli_authority.get("signer_socket")),
        "runtime_observer": (qli_authority.get("runtime_observer_service_uid"), qli_authority.get("runtime_observer_socket")),
        "c3": (qli_c3.get("service_uid"), qli_c3.get("socket")),
        "credential_custodian": (qli_credentials.get("service_uid"), qli_credentials.get("socket")),
        "delegated_authority": (policy.get("delegated_authority", {}).get("service_uid"),
                                policy.get("delegated_authority", {}).get("socket")),
    }
    expected_keys = {
        "signer": qli_authority.get("evidence_public_key"),
        "runtime_observer": qli_authority.get("runtime_observer_public_key"),
        "c3": qli_c3.get("public_key"),
        "credential_custodian": qli_credentials.get("reviewer_public_key"),
        "delegated_authority": policy.get("delegated_authority", {}).get("public_key"),
        "administrator": policy.get("administrator", {}).get("public_key"),
    }
    uids = []
    result = {}
    for name in SERVICE_NAMES:
        value = services[name]
        if not isinstance(value, dict) or set(value) != {"uid", "socket", "unit", "enabled", "public_key"}:
            _fail("QTC_SERVICE_POLICY_INVALID")
        if (type(value["uid"]) is not int or value["uid"] < 0
                or (name != "administrator" and value["uid"] == 0)
                or value["uid"] in uids):
            _fail("QTC_SERVICE_IDENTITY_INVALID")
        if not isinstance(value["socket"], str) or not Path(value["socket"]).is_absolute():
            _fail("QTC_SERVICE_ENDPOINT_INVALID")
        if name == "administrator" and Path(value["socket"]) != DEFAULT_ADMIN_SOCKET:
            _fail("QTC_ADMIN_ENDPOINT_INVALID")
        if name == "delegated_authority" and Path(value["socket"]) != DELEGATED_AUTHORITY_SOCKET:
            _fail("QTC_DELEGATED_ENDPOINT_INVALID")
        if value["unit"] != SERVICE_UNITS[name] or type(value["enabled"]) is not bool:
            _fail("QTC_SERVICE_POLICY_INVALID")
        if not _hex(value["public_key"], 64):
            _fail("QTC_SERVICE_KEY_PIN_INVALID")
        if name in expected and (value["uid"], value["socket"]) != expected[name]:
            _fail("QTC_SERVICE_BINDING_INVALID")
        if name in expected_keys and value["public_key"] != expected_keys[name]:
            _fail("QTC_SERVICE_KEY_BINDING_INVALID")
        if name == "administrator" and value["uid"] != policy["administrator"]["uid"]:
            _fail("QTC_ADMINISTRATOR_IDENTITY_INVALID")
        uids.append(value["uid"])
        result[name] = {**value, "socket_path_digest": _path_digest(Path(value["socket"]))}
    if len(set(uids)) != len(uids) or policy["executor_uid"] in uids:
        _fail("QTC_SERVICE_IDENTITY_INVALID")
    return result


def _validate_containment(policy: dict, qli_policy: dict) -> dict:
    value = policy.get("containment")
    required = {"launcher", "launcher_sha256", "enforcement_config_sha256", "attestation_path",
                "observer_public_key", "observer_key_id", "cgroup_parent", "allowed_hosts",
                "network_namespace", "network_namespace_path", "cgroup_identity", "max_response_bytes", "freshness_seconds",
                "resource_scope_digest", "destination_bindings"}
    if not isinstance(value, dict) or set(value) != required:
        _fail("QTC_CONTAINMENT_POLICY_INVALID")
    for key in ("launcher_sha256", "enforcement_config_sha256", "observer_public_key", "cgroup_identity",
                "resource_scope_digest"):
        length = 64 if key != "observer_public_key" else 64
        if not _hex(value[key], length):
            _fail("QTC_CONTAINMENT_POLICY_INVALID")
    for key in ("launcher", "attestation_path", "cgroup_parent", "network_namespace_path"):
        if not isinstance(value[key], str) or not Path(value[key]).is_absolute() or ".." in Path(value[key]).parts:
            _fail("QTC_CONTAINMENT_POLICY_INVALID")
    if Path(value["network_namespace_path"]) != CONTAINMENT_NETNS_PATH:
        _fail("QTC_CONTAINMENT_NAMESPACE_PATH_INVALID")
    if (not isinstance(value["network_namespace"], dict)
            or set(value["network_namespace"]) != {"device", "inode"}
            or type(value["network_namespace"]["device"]) is not int
            or type(value["network_namespace"]["inode"]) is not int
            or value["network_namespace"]["device"] <= 0
            or value["network_namespace"]["inode"] <= 0):
        _fail("QTC_CONTAINMENT_POLICY_INVALID")
    if (not isinstance(value["allowed_hosts"], list) or not value["allowed_hosts"]
            or any(not isinstance(host, str) or not re.fullmatch(r"[a-z0-9.-]{1,253}", host)
                   for host in value["allowed_hosts"])
            or type(value["max_response_bytes"]) is not int or value["max_response_bytes"] <= 0
            or type(value["freshness_seconds"]) is not int or not 1 <= value["freshness_seconds"] <= 900):
        _fail("QTC_CONTAINMENT_POLICY_INVALID")
    bindings = _destination_bindings(value["destination_bindings"])
    if bindings["allowed_hosts"] != sorted(value["allowed_hosts"]):
        _fail("QTC_CONTAINMENT_BINDINGS_SCOPE_INVALID")
    qli_egress = qli_policy.get("egress") or {}
    if (value["launcher"] != qli_egress.get("launcher")
            or value["launcher_sha256"] != qli_egress.get("launcher_sha256")
            or value["attestation_path"] != qli_egress.get("attestation_path")
            or value["network_namespace"] != qli_egress.get("network_namespace")
            or value["cgroup_identity"] != qli_egress.get("cgroup_identity")
            or sorted(value["allowed_hosts"]) != sorted(qli_egress.get("allowed_hosts", []))
            or qli_egress.get("destination_bindings") != bindings):
        _fail("QTC_CONTAINMENT_QLI_BINDING_INVALID")
    resource_scope = policy.get("resource_scope") or {}
    expected_resource_scope = {
        "memory_bytes": resource_scope.get("memory_bytes"),
        "processes": resource_scope.get("processes"),
        "cpu_max": resource_scope.get("cpu_max"),
    }
    if (None in expected_resource_scope.values()
            or value["resource_scope_digest"] != p.digest(expected_resource_scope)):
        _fail("QTC_CONTAINMENT_RESOURCE_BINDING_INVALID")
    return {**value, "destination_bindings": bindings}


def _validate_candidate_policy(policy: dict) -> dict:
    value = policy.get("candidate_eligibility")
    required = {"approval_record", "baseline_commit", "require_clean", "environment",
                "production_access", "qualification_execution", "artifact_manifest"}
    if not isinstance(value, dict) or set(value) != required:
        _fail("QTC_CANDIDATE_POLICY_INVALID")
    if (not isinstance(value["approval_record"], str)
            or Path(value["approval_record"]) != CANDIDATE_RECORD_PATH
            or Path(value["artifact_manifest"]) != ARTIFACT_MANIFEST_PATH
            or not isinstance(value["baseline_commit"], str) or not _hex(value["baseline_commit"], 40)
            or value["environment"] != "development-only" or value["require_clean"] is not True
            or value["production_access"] is not False or value["qualification_execution"] != "not_started"):
        _fail("QTC_CANDIDATE_POLICY_INVALID")
    return value


def _artifact_manifest(qli_policy: dict, policy: dict, checked: dict,
                       *, source: dict | None = None,
                       artifacts: dict | None = None) -> tuple[dict, str]:
    """Read an independently observed, protected artifact digest manifest."""
    path = Path(checked["candidate"]["artifact_manifest"])
    if path != ARTIFACT_MANIFEST_PATH or not _outside(path, Path.home()):
        _fail("QTC_ARTIFACT_MANIFEST_SCOPE_INVALID")
    reviewer_uid = checked["services"]["producer_reviewer"]["uid"]
    if _regular(path, code="QTC_ARTIFACT_OBSERVATION_CUSTODY_INVALID").st_uid not in {
            0, reviewer_uid}:
        _fail("QTC_ARTIFACT_OBSERVATION_CUSTODY_INVALID")
    value = _read_record(path, code="QTC_ARTIFACT_OBSERVATION_REQUIRED")
    if set(value) != ARTIFACT_MANIFEST_KEYS or value["schema_version"] != "pocketlab-lite.qtc-artifact-observation/v1":
        _fail("QTC_ARTIFACT_OBSERVATION_INVALID")
    approved_record, _ = _bundle_record(policy, checked)
    approved_digest = p.digest(approved_record)
    if (value["repository"] != REPOSITORY or value["branch"] != BRANCH
            or value["baseline_commit"] != checked["candidate"]["baseline_commit"]
            or value["trusted_bundle_digest"] != approved_digest
            or value["policy_revision"] != policy["policy_revision"]
            or value["authority_epoch"] != policy["authority_epoch"]
            or value["delegation_revision"] != policy["delegation_revision"]
            or value["production_access"] is not False
            or value["qualification_execution"] != "not_started"
            or value["sanitized"] is not True
            or value["observer_key_id"] != checked["services"]["producer_reviewer"]["unit"]):
        _fail("QTC_ARTIFACT_OBSERVATION_BINDING_INVALID")
    if source is not None and (value["candidate_commit"] != source.get("commit")
                               or value["candidate_tree"] != source.get("tree")):
        _fail("QTC_ARTIFACT_SOURCE_BINDING_INVALID")
    if (not isinstance(value["artifact_digests"], dict) or not value["artifact_digests"]
            or set(value["artifact_digests"]) - set(approved_record["file_digests"])
            or any(not _safe_relative(name) or not _hex(digest, 64)
                   for name, digest in value["artifact_digests"].items())):
        _fail("QTC_ARTIFACT_DIGESTS_INVALID")
    if artifacts is not None and value["artifact_digests"] != artifacts:
        _fail("QTC_ARTIFACT_DIGESTS_CHANGED")
    observed = _instant(value["observed_at"])
    fresh_until = _instant(value["fresh_until"])
    now = datetime.now(timezone.utc)
    if observed > now + timedelta(seconds=FRESHNESS_SKEW_SECONDS) or fresh_until <= now \
            or fresh_until - observed > timedelta(minutes=15 + 1):
        _fail("QTC_ARTIFACT_OBSERVATION_STALE")
    body = {key: item for key, item in value.items()
            if key not in {"signature", "observation_digest"}}
    if value["observation_digest"] != p.digest(body):
        _fail("QTC_ARTIFACT_OBSERVATION_DIGEST_INVALID")
    _verify_signature(value, checked["services"]["producer_reviewer"]["public_key"],
                      code="QTC_ARTIFACT_OBSERVATION_SIGNATURE_INVALID")
    return value, p.digest(value)


def request_artifact_observation(qli_policy: dict, qli_digest: str,
                                 policy: dict, checked: dict, source: dict,
                                 artifacts: dict, bundle: dict) -> tuple[dict, str]:
    """Obtain the signed artifact fact from the fixed independent reviewer.

    The request contains only names from the protected bundle manifest.  The
    reviewer reopens and hashes those administrator-owned files; the caller's
    digest values are compared with the returned signed observation only after
    that independent readback has completed.
    """
    if (not isinstance(source, dict) or source.get("commit") is None
            or source.get("tree") is None or not isinstance(artifacts, dict)
            or not artifacts or set(artifacts) - set(bundle.get("file_digests", {}))
            or any(not _safe_relative(name) for name in artifacts)):
        _fail("QTC_DELEGATED_ARTIFACTS_INVALID")
    reviewer = checked["services"]["producer_reviewer"]
    request = {
        "schema_version": "pocketlab-lite.qtc-artifact-observation-request/v1",
        "operation": "observe-artifacts",
        "request_id": hashlib.sha256(os.urandom(32)).hexdigest()[:32],
        # The producer reviewer is a QL-I service.  Its service entrypoint
        # is deliberately initialized from the signed QL-I policy, while the
        # caller still uses the QTC policy for artifact and bundle binding.
        "policy_digest": qli_digest,
        "repository": REPOSITORY,
        "branch": BRANCH,
        "source_commit": source["commit"],
        "source_tree": source["tree"],
        "baseline_commit": checked["candidate"]["baseline_commit"],
        "trusted_bundle_digest": bundle["approval_digest"],
        "artifact_names": sorted(artifacts),
        "production_access": False,
    }
    response = _socket_exchange(Path(reviewer["socket"]), request,
                                expected_uid=reviewer["uid"])
    expected = {"schema_version", "status", "request_id", "manifest_digest",
                "artifact_digests", "production_access", "sanitized"}
    if (set(response) != expected
            or response["schema_version"] != "pocketlab-lite.qtc-artifact-observation-response/v1"
            or response["status"] != "observed"
            or response["request_id"] != request["request_id"]
            or response["artifact_digests"] != artifacts
            or response["production_access"] is not False
            or response["sanitized"] is not True):
        _fail("QTC_ARTIFACT_OBSERVATION_RESPONSE_INVALID")
    manifest, manifest_digest = _artifact_manifest(
        qli_policy, policy, checked, source=source, artifacts=artifacts)
    if response["manifest_digest"] != manifest_digest:
        _fail("QTC_ARTIFACT_OBSERVATION_BINDING_INVALID")
    return manifest, manifest_digest


def delegation_scope(policy: dict) -> str:
    """Return the fixed, non-expanding scope that a delegated issuer may use."""
    return p.digest({
        "repository": policy.get("repository"),
        "branch": policy.get("branch"),
        "environment": policy.get("environment"),
        "purpose": "candidate-eligibility",
        "operations": ["candidate-eligibility"],
        "production_access": False,
        "qualification_execution": "not_started",
    })


def _validate_policy(policy: dict, qli_policy: dict, qli_digest: str, *, verify_signature: bool = True) -> dict:
    if not isinstance(policy, dict) or set(policy) != POLICY_KEYS:
        _fail("QTC_POLICY_FIELDS_INVALID")
    if policy["schema_version"] != POLICY_VERSION or policy["repository"] != REPOSITORY:
        _fail("QTC_POLICY_IDENTITY_INVALID")
    if policy["branch"] != BRANCH or policy["environment"] != "development-only":
        _fail("QTC_POLICY_SCOPE_INVALID")
    for key in ("policy_revision", "authority_epoch", "delegation_revision"):
        _name(policy[key], "QTC_POLICY_REVISION_INVALID")
    if policy["qli_policy_digest"] != qli_digest:
        _fail("QTC_QLI_POLICY_CHANGED")
    if policy["revoked"] is not False:
        _fail("QTC_POLICY_REVOKED")
    if _instant(policy["expires_at"]) <= datetime.now(timezone.utc):
        _fail("QTC_POLICY_EXPIRED")
    if policy["production_access"] is not False or policy["qualification_execution"] != "not_started":
        _fail("QTC_PRODUCTION_SCOPE_INVALID")
    administrator = policy.get("administrator")
    if (not isinstance(administrator, dict)
            or set(administrator) != {"uid", "public_key", "key_id"}
            or administrator["uid"] != 0
            or not _hex(administrator["public_key"], 64)):
        _fail("QTC_ADMINISTRATOR_IDENTITY_INVALID")
    root = policy.get("root_of_trust")
    if (not isinstance(root, dict) or set(root) != ROOT_OF_TRUST_KEYS
            or root["key_id"] != administrator["key_id"]
            or root["public_key"] != administrator["public_key"]
            or root["custody"] != "owner-controlled"
            or root["private_key_access"] != "administrator-only"
            or root["offline_after_enrollment"] is not True):
        _fail("QTC_ROOT_OF_TRUST_INVALID")
    delegated = policy.get("delegated_authority")
    if (not isinstance(delegated, dict) or set(delegated) != DELEGATED_AUTHORITY_KEYS
            or not _name(delegated["key_id"], "QTC_DELEGATION_ID_INVALID")
            or not _hex(delegated["public_key"], 64)
            or delegated["key_id"] == administrator["key_id"]
            or delegated["public_key"] == administrator["public_key"]
            or delegated["purpose"] != "candidate-eligibility"
            or delegated["scope_digest"] != delegation_scope(policy)
            or delegated["issued_by"] != administrator["key_id"]
            or type(delegated["service_uid"]) is not int or delegated["service_uid"] <= 0
            or not isinstance(delegated["socket"], str) or not Path(delegated["socket"]).is_absolute()
            or delegated["unit"] != SERVICE_UNITS["delegated_authority"]
            or delegated["revoked"] is not False
            or _instant(delegated["expires_at"]) <= datetime.now(timezone.utc)
            or _instant(delegated["expires_at"]) > _instant(policy["expires_at"])):
        _fail("QTC_DELEGATED_AUTHORITY_INVALID")
    c3 = qli_policy.get("c3") or {}
    if c3.get("administrator_public_key") != administrator["public_key"]:
        _fail("QTC_ADMINISTRATOR_PIN_INVALID")
    paths = _policy_paths(policy)
    services = _validate_services(policy, qli_policy)
    containment = _validate_containment(policy, qli_policy)
    if services["containment_observer"]["public_key"] != containment["observer_public_key"]:
        _fail("QTC_CONTAINMENT_KEY_PIN_INVALID")
    candidate = _validate_candidate_policy(policy)
    actions = policy.get("allowed_actions")
    allowed = {"ensure_directories", "ensure_service_identities", "install_approved_bundle",
               "publish_service_units", "enable_approved_services", "start_approved_services",
               "establish_containment", "refresh_containment_observation"}
    if not isinstance(actions, list) or not actions or not set(actions).issubset(allowed):
        _fail("QTC_ALLOWED_ACTIONS_INVALID")
    resource_scope = policy.get("resource_scope")
    if not isinstance(resource_scope, dict) or not resource_scope or any(
            not isinstance(key, str) or not isinstance(value, (int, str, bool))
            for key, value in resource_scope.items()):
        _fail("QTC_RESOURCE_SCOPE_INVALID")
    if verify_signature:
        _verify_signature(policy, administrator["public_key"], code="QTC_POLICY_SIGNATURE_INVALID")
    return {"paths": paths, "services": services, "containment": containment, "candidate": candidate,
            "administrator": administrator, "root_of_trust": root,
            "delegated_authority": delegated, "resource_scope": resource_scope}


def load_provisioning_policy(qli_policy: dict, qli_digest: str, root: Path | None = None,
                             *, allow_administrator: bool = False) -> tuple[dict, str, dict]:
    """Load the fixed external policy; never accept a checkout-selected path."""
    require_complete_qli_policy(qli_policy)
    root = Path(root).expanduser().resolve(strict=True) if root is not None else None
    if root is not None and not _outside(POLICY_PATH, root):
        _fail("QTC_POLICY_SCOPE_INVALID")
    policy = _read_record(POLICY_PATH, code="QTC_INITIAL_TRUST_REQUIRED")
    administrator = policy.get("administrator") if isinstance(policy, dict) else None
    owner = administrator.get("uid") if isinstance(administrator, dict) else None
    if type(owner) is not int:
        _fail("QTC_ADMINISTRATOR_IDENTITY_INVALID")
    info = _regular(POLICY_PATH, owner=owner, code="QTC_POLICY_CUSTODY_INVALID")
    if info.st_uid == os.geteuid() and not allow_administrator:
        _fail("QTC_POLICY_CUSTODY_INVALID")
    if stat.S_IMODE(info.st_mode) & 0o022:
        _fail("QTC_POLICY_CUSTODY_INVALID")
    checked = _validate_policy(policy, qli_policy, qli_digest)
    return policy, p.digest(policy), checked


def _bundle_record(policy: dict, checked: dict) -> tuple[dict, Path]:
    paths = checked["paths"]
    record = _read_record(paths["bundle_record"], owner=checked["administrator"]["uid"],
                          code="QTC_TRUSTED_INSTALLATION_REQUIRED")
    if set(record) != BUNDLE_KEYS or record["schema_version"] != BUNDLE_VERSION:
        _fail("QTC_BUNDLE_RECORD_INVALID")
    if (record["policy_revision"] != policy["policy_revision"]
            or record["authority_epoch"] != policy["authority_epoch"]
            or record["independent_approval"] is not True
            or record["revoked"] is not False
            or record["production_access"] is not False
            or not _hex(record["approver_public_key"], 64)
            or record["approver_public_key"] != checked["administrator"]["public_key"]):
        _fail("QTC_BUNDLE_APPROVAL_INVALID")
    if _instant(record["expires_at"]) <= datetime.now(timezone.utc):
        _fail("QTC_BUNDLE_APPROVAL_EXPIRED")
    if record["architecture"] != _architecture():
        _fail("QTC_BUNDLE_ARCHITECTURE_UNSUPPORTED")
    source = record["source_identity"]
    if (not isinstance(source, dict) or set(source) != {"repository", "commit", "tree"}
            or source["repository"] != REPOSITORY or not _hex(source["commit"], 40)
            or not _hex(source["tree"], 40)):
        _fail("QTC_BUNDLE_SOURCE_IDENTITY_INVALID")
    _validate_source_materialization(record["source_materialization"], source)
    entrypoints = record["entrypoints"]
    if (not isinstance(entrypoints, dict) or set(entrypoints) != set(SERVICE_NAMES)
            or any(entrypoints[name] != SERVICE_UNITS[name] for name in SERVICE_NAMES)):
        _fail("QTC_BUNDLE_ENTRYPOINTS_INVALID")
    file_digests = record["file_digests"]
    if (not isinstance(file_digests, dict)
            or set(REQUIRED_BUNDLE_FILES) - set(file_digests)
            or set(file_digests) != set(REQUIRED_BUNDLE_FILES)
            or any(not _safe_relative(path) or not _hex(digest, 64)
                   for path, digest in file_digests.items())):
        _fail("QTC_BUNDLE_MANIFEST_INVALID")
    file_metadata = record["file_metadata"]
    if (not isinstance(file_metadata, dict)
            or set(file_metadata) != set(REQUIRED_BUNDLE_FILES)):
        _fail("QTC_BUNDLE_FILE_METADATA_INVALID")
    for relative in REQUIRED_BUNDLE_FILES:
        _validate_bundle_file_metadata(file_metadata[relative], relative,
                                        owner=checked["administrator"]["uid"])
    _validate_dependency_provenance(record)
    _validate_native_prerequisites(record["native_prerequisites"], require_verified=True)
    if record["native_prerequisites"] != _native_prerequisites():
        _fail("QTC_NATIVE_PREREQUISITE_CHANGED")
    interpreter = record["interpreter"]
    if (not isinstance(interpreter, dict) or set(interpreter) != {"path", "resolved_path", "sha256"}
            or interpreter["path"] != str(INTERPRETER_PATH)
            or not isinstance(interpreter["resolved_path"], str)
            or not Path(interpreter["resolved_path"]).is_absolute()
            or not _hex(interpreter["sha256"], 64)):
        _fail("QTC_INTERPRETER_BINDING_INVALID")
    resolved_path, resolved_digest = _trusted_interpreter()
    if (interpreter["resolved_path"] != str(resolved_path)
            or interpreter["sha256"] != resolved_digest):
        _fail("QTC_INTERPRETER_CHANGED")
    _verify_signature(record, record["approver_public_key"], code="QTC_BUNDLE_SIGNATURE_INVALID")
    version = record["bundle_version"]
    if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9_.:@/-]{1,160}", version):
        _fail("QTC_BUNDLE_VERSION_INVALID")
    bundle_root = paths["trusted_root"] / "versions" / version
    return record, bundle_root


def verify_trusted_bundle(policy: dict, checked: dict) -> dict:
    """Verify protected code and the external approval record independently."""
    record, bundle_root = _bundle_record(policy, checked)
    _directory(checked["paths"]["trusted_root"], owner=checked["administrator"]["uid"],
               code="QTC_TRUST_ROOT_CUSTODY_INVALID")
    _directory(bundle_root, owner=checked["administrator"]["uid"],
               code="QTC_TRUSTED_INSTALLATION_REQUIRED")
    current = checked["paths"]["trusted_root"] / "current"
    if (not current.is_symlink() or current.lstat().st_uid != checked["administrator"]["uid"]
            or current.resolve(strict=True) != bundle_root.resolve(strict=True)):
        _fail("QTC_ACTIVE_BUNDLE_POINTER_INVALID")
    observed = {}
    observed_paths = set()
    for relative, expected in record["file_digests"].items():
        path = bundle_root / relative
        if not path.is_relative_to(bundle_root) or path.is_symlink():
            _fail("QTC_BUNDLE_FILE_SCOPE_INVALID")
        parent = path.parent
        while parent != bundle_root:
            _directory(parent, owner=checked["administrator"]["uid"],
                       code="QTC_BUNDLE_DIRECTORY_CUSTODY_INVALID")
            if not parent.is_relative_to(bundle_root) or parent == parent.parent:
                _fail("QTC_BUNDLE_FILE_SCOPE_INVALID")
            parent = parent.parent
        _regular(path, owner=checked["administrator"]["uid"],
                 code="QTC_BUNDLE_FILE_CUSTODY_INVALID")
        metadata = record["file_metadata"][relative]
        if stat.S_IMODE(path.stat().st_mode) != int(metadata["installed_mode"], 8):
            _fail("QTC_BUNDLE_FILE_MODE_MISMATCH")
        actual = _file_digest(path)
        if actual != expected:
            _fail("QTC_BUNDLE_FILE_DIGEST_MISMATCH")
        observed[relative] = actual
        observed_paths.add(path)
    for current, directories, files in os.walk(bundle_root, topdown=True, followlinks=False):
        current_path = Path(current)
        if current_path.is_symlink():
            _fail("QTC_BUNDLE_DIRECTORY_CUSTODY_INVALID")
        for name in directories:
            path = current_path / name
            if path.is_symlink():
                _fail("QTC_BUNDLE_DIRECTORY_CUSTODY_INVALID")
        for name in files:
            path = current_path / name
            if path not in observed_paths:
                _fail("QTC_BUNDLE_UNAPPROVED_FILE")
    _verify_bundle_dependency_closure(bundle_root, record["file_digests"])
    identity = {
        "schema_version": BUNDLE_VERSION,
        "bundle_version": record["bundle_version"],
        "source_identity": record["source_identity"],
        "file_digests": observed,
        "file_metadata": record["file_metadata"],
        "dependencies": record["dependencies"],
        "dependency_provenance": record["dependency_provenance"],
        "native_prerequisites": record["native_prerequisites"],
        "source_materialization": record["source_materialization"],
        "interpreter": record["interpreter"],
        "architecture": record["architecture"],
        "entrypoints": record["entrypoints"],
        "policy_revision": record["policy_revision"],
        "authority_epoch": record["authority_epoch"],
        "approver_key_id": record["approver_key_id"],
        "approval_digest": p.digest(record),
        "bundle_root_digest": _path_digest(bundle_root),
        "execution_authorization": False,
        "production_access": False,
        "sanitized": True,
    }
    return identity


def _service_observation(policy: dict, checked: dict) -> dict:
    observed = {}
    missing = []
    invalid = []
    for name, service in checked["services"].items():
        socket_path = Path(service["socket"])
        try:
            info = socket_path.lstat()
            parent = socket_path.parent.stat()
            valid = (stat.S_ISSOCK(info.st_mode) and info.st_uid == service["uid"]
                     and stat.S_ISDIR(parent.st_mode) and parent.st_nlink >= 2
                     and parent.st_uid == service["uid"] and not (stat.S_IMODE(parent.st_mode) & 0o022))
        except OSError:
            missing.append(name)
            observed[name] = {"state": "MISSING", "unit": service["unit"],
                              "socket_path_digest": service["socket_path_digest"]}
            continue
        if not valid:
            invalid.append(name)
            state = "DRIFTED"
        else:
            state = "VALID"
        observed[name] = {"state": state, "unit": service["unit"],
                          "socket_path_digest": service["socket_path_digest"],
                          "uid": service["uid"], "socket_inode": info.st_ino}
    return {"services": observed, "missing": sorted(missing), "invalid": sorted(invalid),
            "status": "VALID" if not missing and not invalid else "BLOCKED",
            "execution_authorization": False, "production_access": False, "sanitized": True}


def _independent_service_protocol_observation(policy: dict, checked: dict) -> dict:
    """Perform bounded read-only observations across the existing service owners."""
    from qualification_anchor import discover as discover_anchor, read_transition_view
    from qualification_credentials import discover as discover_credentials
    from qualification_independent_authority import discover as discover_authority

    root = Path(policy["checkout"])
    authority = discover_authority(policy, root)
    credentials = discover_credentials(policy, root)
    anchor = discover_anchor(policy, root)
    # This is the C3 service's existing read-only operation.  It may return a
    # pending or empty state during first establishment; the service boundary
    # must still be reachable and the result must not be treated as success.
    transition = read_transition_view(policy, root)
    current = transition.get("current")
    pending = transition.get("pending")
    if current is None and pending is None:
        checkpoint_status = "INITIALIZED_EMPTY"
        first_checkpoint_required = True
    elif current is None and pending is not None:
        checkpoint_status = "PENDING"
        first_checkpoint_required = False
    else:
        checkpoint_status = "COMMITTED"
        first_checkpoint_required = False
    expected_pins = {
        "signer": policy["authority"]["evidence_public_key"],
        "runtime_observer": policy["authority"]["runtime_observer_public_key"],
        "c3": policy["c3"]["public_key"],
        "credential_custodian": policy["credentials"]["reviewer_public_key"],
        # The first four pins are QL-I bindings.  Delegated authority and
        # administrator are QTC bindings returned by the validated policy
        # readback in ``checked``.  Passing the QL-I policy here previously
        # raised KeyError for a complete enrollment rather than performing
        # the intended signed protocol observation.
        "delegated_authority": checked["services"]["delegated_authority"]["public_key"],
        "administrator": checked["services"]["administrator"]["public_key"],
    }
    observed_pins = {name: checked["services"][name]["public_key"]
                     for name in expected_pins}
    if observed_pins != expected_pins:
        raise QTCError("QTC_SERVICE_KEY_PIN_AGREEMENT_INVALID")
    return {
        "status": "READY",
        "policy_digest": p.digest(policy),
        "policy_agreement": True,
        "key_pin_agreement": True,
        "ledger_accessibility": True,
        "authority": authority,
        "credentials": credentials,
        "anchor": anchor,
        "transition": {"status": transition.get("status"),
                        "pending": pending is not None,
                        "current_observed": isinstance(current, dict),
                        "checkpoint_status": checkpoint_status,
                        "first_checkpoint_required": first_checkpoint_required},
        "execution_authorization": False,
        "production_access": False,
        "sanitized": True,
    }


def _service_readiness(policy: dict, checked: dict, *, include_administrator: bool = False,
                       protocol_policy: dict | None = None, runner=None,
                       protocol_observer=None) -> dict:
    """Read back active units, endpoint custody, policy pins and fixed protocols."""
    runner = runner or subprocess.run
    protocol_observer = protocol_observer or _independent_service_protocol_observation
    protocol_policy = policy if protocol_policy is None else protocol_policy
    names = [name for name in SERVICE_NAMES if name != "containment_observer"]
    if not include_administrator:
        names = [name for name in names if name != "administrator"]
    units = [SERVICE_UNITS[name] for name in names] + list(AUXILIARY_UNITS)
    observed = {}
    try:
        for unit in units:
            result = runner(["systemctl", "is-active", unit], check=False, timeout=20,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
            state = (result.stdout or "").strip()
            if result.returncode != 0 or state != "active":
                if unit == AUXILIARY_UNITS[0]:
                    socket_result = runner(["systemctl", "is-active", AUXILIARY_UNITS[1]],
                                           check=False, timeout=20, stdout=subprocess.PIPE,
                                           stderr=subprocess.DEVNULL, text=True,
                                           env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
                    socket_state = (socket_result.stdout or "").strip()
                    if socket_result.returncode == 0 and socket_state == "active":
                        observed[unit] = "socket-activated"
                        continue
                raise QTCError("QTC_SERVICE_NOT_ACTIVE:" + unit)
            observed[unit] = "active"
    except (OSError, subprocess.SubprocessError) as exc:
        raise QTCError("QTC_SERVICE_READBACK_UNAVAILABLE") from exc
    for name in names:
        service = checked["services"][name]
        path = Path(service["socket"])
        try:
            info = path.lstat()
            parent = path.parent.stat()
        except OSError as exc:
            raise QTCError("QTC_SERVICE_ENDPOINT_NOT_READY:" + name) from exc
        if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != service["uid"]
                or stat.S_IMODE(info.st_mode) != 0o660
                or not stat.S_ISDIR(parent.st_mode) or parent.st_nlink < 2
                or parent.st_uid != service["uid"]
                or stat.S_IMODE(parent.st_mode) & 0o022):
            raise QTCError("QTC_SERVICE_ENDPOINT_CUSTODY_INVALID:" + name)
    launcher = CONTAINMENT_LAUNCHER_SOCKET
    try:
        info = launcher.lstat()
        launcher_parent = launcher.parent.stat()
    except OSError as exc:
        raise QTCError("QTC_LAUNCHER_SOCKET_NOT_READY") from exc
    administrator_uid = int(checked["administrator"]["uid"])
    if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != administrator_uid
            or stat.S_IMODE(info.st_mode) != 0o660
            or not stat.S_ISDIR(launcher_parent.st_mode) or launcher_parent.st_nlink < 2
            or launcher_parent.st_uid != administrator_uid
            or stat.S_IMODE(launcher_parent.st_mode) & 0o022):
        raise QTCError("QTC_LAUNCHER_SOCKET_NOT_READY")
    protocol = protocol_observer(protocol_policy, checked)
    if (not isinstance(protocol, dict) or protocol.get("status") != "READY"
            or protocol.get("policy_agreement") is not True
            or protocol.get("key_pin_agreement") is not True
            or protocol.get("ledger_accessibility") is not True):
        raise QTCError("QTC_SERVICE_PROTOCOL_READBACK_UNPROVED")
    return {"status": "READY", "units": observed,
            "endpoints": sorted(names), "launcher": "ready",
            "protocol": protocol,
            "execution_authorization": False, "production_access": False,
            "sanitized": True}


def _validate_candidate_record(qli_policy: dict, policy: dict, checked: dict,
                               record: dict, *, current_source: dict | None = None,
                               bundle_digest: str | None = None,
                               allow_expired: bool = False,
                               signature_code: str = "QTC_CANDIDATE_SIGNATURE_INVALID") -> dict:
    if set(record) != CANDIDATE_KEYS or record["schema_version"] != "pocketlab-lite.qtc-candidate-eligibility/v1":
        _fail("QTC_CANDIDATE_RECORD_INVALID")
    source_mismatch = current_source is not None and (
        record["candidate_commit"] != current_source.get("commit")
        or record["candidate_tree"] != current_source.get("tree")
        or current_source.get("dirty") is not False)
    bundle_mismatch = bundle_digest is not None and record["trusted_bundle_digest"] != bundle_digest
    if (record["repository"] != REPOSITORY or record["branch"] != BRANCH
            or not _hex(record["candidate_commit"], 40)
            or not _hex(record["candidate_tree"], 40)
            or not _hex(record["baseline_commit"], 40)
            or record["workspace_identity"] != qli_policy["workspace"]
            or not isinstance(record["artifact_digests"], dict)
            or not record["artifact_digests"]
            or any(not isinstance(name, str) or not _hex(digest, 64)
                   for name, digest in record["artifact_digests"].items())
            or not _hex(record["trusted_bundle_digest"], 64)
            or record["environment"] != "development-only"
            or record["policy_revision"] != policy["policy_revision"]
            or record["authority_epoch"] != policy["authority_epoch"]
            or record["delegation_revision"] != policy["delegation_revision"]
            or record["baseline_commit"] != checked["candidate"]["baseline_commit"]
            or record["approver_key_id"] != checked["delegated_authority"]["key_id"]
            or record["delegation_scope_digest"] != checked["delegated_authority"]["scope_digest"]
            or not _hex(record["artifact_manifest_digest"], 64)
            or record["revoked"] is not False or record["production_access"] is not False
            or record["qualification_execution"] != "not_started"
            or source_mismatch or bundle_mismatch):
        _fail("QTC_CANDIDATE_RECORD_SCOPE_INVALID")
    if not allow_expired and _instant(record["expires_at"]) <= datetime.now(timezone.utc):
        _fail("QTC_CANDIDATE_AUTHORITY_EXPIRED")
    if checked["delegated_authority"]["revoked"] is not False:
        _fail("QTC_DELEGATION_REVOKED")
    _verify_signature(record, checked["delegated_authority"]["public_key"],
                      code=signature_code)
    manifest_source = current_source or {
        "commit": record["candidate_commit"],
        "tree": record["candidate_tree"],
    }
    _, manifest_digest = _artifact_manifest(
        qli_policy, policy, checked, source=manifest_source,
        artifacts=record["artifact_digests"])
    if record["artifact_manifest_digest"] != manifest_digest:
        _fail("QTC_ARTIFACT_OBSERVATION_BINDING_INVALID")
    return record


def _validate_expired_candidate_record_for_replacement(
        qli_policy: dict, policy: dict, checked: dict, record: dict) -> None:
    """Validate only the immutable boundary of an expired candidate record.

    Candidate eligibility is a replaceable operational record.  A policy
    revision or trusted-bundle upgrade can leave the previous record expired
    and bound to the prior revision, so validating that record against the new
    policy would prevent the newly delegated record from being installed.  We
    still require the old record to be well-shaped, expired, signed by the
    currently pinned delegated authority, and bound to the same repository,
    workspace, baseline, authority epoch and delegation scope.  Candidate,
    bundle, artifact and policy-revision fields are intentionally not reused;
    the replacement record is validated independently before this path is
    reached.
    """
    if (set(record) != CANDIDATE_KEYS
            or record["schema_version"] != "pocketlab-lite.qtc-candidate-eligibility/v1"):
        _fail("QTC_CANDIDATE_RECORD_INVALID")
    if (record["repository"] != REPOSITORY
            or record["branch"] != BRANCH
            or not _hex(record["candidate_commit"], 40)
            or not _hex(record["candidate_tree"], 40)
            or not _hex(record["baseline_commit"], 40)
            or record["workspace_identity"] != qli_policy["workspace"]
            or not isinstance(record["artifact_digests"], dict)
            or not record["artifact_digests"]
            or any(not isinstance(name, str) or not _hex(digest, 64)
                   for name, digest in record["artifact_digests"].items())
            or not _hex(record["trusted_bundle_digest"], 64)
            or not _hex(record["artifact_manifest_digest"], 64)
            or record["environment"] != "development-only"
            or record["authority_epoch"] != policy["authority_epoch"]
            or record["delegation_revision"] != policy["delegation_revision"]
            or record["baseline_commit"] != checked["candidate"]["baseline_commit"]
            or record["approver_key_id"] != checked["delegated_authority"]["key_id"]
            or record["delegation_scope_digest"] != checked["delegated_authority"]["scope_digest"]
            or record["revoked"] is not False
            or record["production_access"] is not False
            or record["qualification_execution"] != "not_started"):
        _fail("QTC_CANDIDATE_RECORD_SCOPE_INVALID")
    if _instant(record["expires_at"]) > datetime.now(timezone.utc):
        _fail("QTC_CANDIDATE_RECORD_ACTIVE")
    if checked["delegated_authority"]["revoked"] is not False:
        _fail("QTC_DELEGATION_REVOKED")
    _verify_signature(record, checked["delegated_authority"]["public_key"],
                      code="QTC_CANDIDATE_SIGNATURE_INVALID")


def _candidate_record(qli_policy: dict, policy: dict, checked: dict) -> dict:
    path = Path(checked["candidate"]["approval_record"])
    if not _outside(path, Path.home()):
        _fail("QTC_CANDIDATE_RECORD_SCOPE_INVALID")
    record = _read_record(path, owner=checked["administrator"]["uid"],
                          code="QTC_CANDIDATE_NOT_ELIGIBLE")
    return _validate_candidate_record(qli_policy, policy, checked, record)


def authorize_candidate(root: Path, qli_policy: dict, qli_digest: str, policy: dict,
                        checked: dict, bundle_identity: dict,
                        candidate_claims: dict | None = None) -> dict:
    """Evaluate exact-source eligibility; never writes the standing policy."""
    source = source_identity(root)
    if (source["repository"] not in {REPOSITORY, "https://github.com/" + REPOSITORY}
            or source["branch"] != BRANCH or source["dirty"] is not False
            or not _hex(source["commit"], 40) or not _hex(source["tree"], 40)):
        return {"status": "CANDIDATE_NOT_ELIGIBLE", "source": source,
                "reason_codes": ["QTC_EXACT_SOURCE_OR_CLEAN_WORKTREE_REQUIRED"],
                "execution_authorization": False, "production_access": False, "sanitized": True}
    try:
        record = _candidate_record(qli_policy, policy, checked)
    except QTCError as exc:
        replaceable = {
            "QTC_CANDIDATE_NOT_ELIGIBLE", "QTC_CANDIDATE_RECORD_INVALID",
            "QTC_CANDIDATE_RECORD_SCOPE_INVALID", "QTC_CANDIDATE_AUTHORITY_EXPIRED",
            "QTC_ARTIFACT_OBSERVATION_BINDING_INVALID",
        }
        if candidate_claims is not None and str(exc) in replaceable:
            try:
                if str(exc) in {"QTC_CANDIDATE_AUTHORITY_EXPIRED",
                                "QTC_ARTIFACT_OBSERVATION_BINDING_INVALID"}:
                    path = Path(checked["candidate"]["approval_record"])
                    expired = _read_record(
                        path, owner=checked["administrator"]["uid"],
                        code="QTC_CANDIDATE_RECORD_INVALID")
                    _validate_expired_candidate_record_for_replacement(
                        qli_policy, policy, checked, expired)
                record = request_candidate_authorization(
                    qli_policy, qli_digest, policy, checked, source,
                    bundle_identity, candidate_claims)
            except QTCError as delegated_exc:
                return {"status": "CANDIDATE_NOT_ELIGIBLE", "source": source,
                        "reason_codes": [str(delegated_exc)],
                        "execution_authorization": False, "production_access": False,
                        "sanitized": True}
        else:
            return {"status": "CANDIDATE_NOT_ELIGIBLE", "source": source,
                    "reason_codes": [str(exc)], "execution_authorization": False,
                    "production_access": False, "sanitized": True}
    if (record["candidate_commit"] != source["commit"] or record["candidate_tree"] != source["tree"]
            or record["trusted_bundle_digest"] != bundle_identity["approval_digest"]):
        return {"status": "CANDIDATE_NOT_ELIGIBLE", "source": source,
                "reason_codes": ["QTC_CANDIDATE_SOURCE_BINDING_INVALID"],
                "execution_authorization": False, "production_access": False, "sanitized": True}
    return {"status": "ELIGIBLE", "source": source,
            "candidate_commit": source["commit"], "candidate_tree": source["tree"],
            "baseline_commit": record["baseline_commit"],
            "eligibility_digest": p.digest(record),
            "policy_revision": policy["policy_revision"],
            "authority_epoch": policy["authority_epoch"],
            "delegation_revision": policy["delegation_revision"],
            "execution_authorization": False, "production_access": False, "sanitized": True}


def request_candidate_authorization(qli_policy: dict, qli_digest: str, policy: dict,
                                    checked: dict, source: dict, bundle_identity: dict,
                                    claims: dict) -> dict:
    """Ask only the fixed delegated issuer for an exact-source claim."""
    if not isinstance(claims, dict) or set(claims) != {"artifact_digests"}:
        _fail("QTC_DELEGATED_CLAIMS_INVALID")
    artifacts = claims["artifact_digests"]
    if (not isinstance(artifacts, dict) or not artifacts
            or any(not isinstance(name, str) or not _hex(value, 64)
                   for name, value in artifacts.items())):
        _fail("QTC_DELEGATED_ARTIFACTS_INVALID")
    service = checked["services"]["delegated_authority"]
    request = {
        "schema_version": DELEGATED_REQUEST_VERSION,
        "request_id": hashlib.sha256(os.urandom(32)).hexdigest()[:32],
        "policy_digest": p.digest(policy),
        "repository": REPOSITORY,
        "branch": BRANCH,
        "candidate_source": source,
        "baseline_commit": checked["candidate"]["baseline_commit"],
        "artifact_digests": artifacts,
        "trusted_bundle_digest": bundle_identity["approval_digest"],
        "production_access": False,
        "qualification_execution": "not_started",
    }
    response = _socket_exchange(Path(service["socket"]), request, expected_uid=service["uid"])
    expected = {"schema_version", "status", "request_id", "policy_digest", "record",
                "execution_authorization", "production_access", "sanitized"}
    if (set(response) != expected or response["schema_version"] != DELEGATED_RESPONSE_VERSION
            or response["request_id"] != request["request_id"]
            or response["policy_digest"] != request["policy_digest"]
            or response["status"] != "ELIGIBLE"
            or response["execution_authorization"] is not False
            or response["production_access"] is not False
            or response["sanitized"] is not True):
        _fail("QTC_DELEGATED_RESPONSE_INVALID")
    record = response["record"]
    if not isinstance(record, dict) or set(record) != CANDIDATE_KEYS:
        _fail("QTC_DELEGATED_RESPONSE_INVALID")
    if (record["candidate_commit"] != source["commit"]
            or record["candidate_tree"] != source["tree"]
            or record["artifact_digests"] != artifacts):
        _fail("QTC_DELEGATED_SOURCE_BINDING_INVALID")
    _validate_candidate_record(qli_policy, policy, checked, record,
                               current_source=source,
                               bundle_digest=bundle_identity["approval_digest"],
                               signature_code="QTC_DELEGATED_SIGNATURE_INVALID")
    publish_candidate_authorization(qli_policy, qli_digest, policy, checked, source, record)
    return record


def _containment_record(policy: dict, checked: dict) -> dict:
    path = checked["paths"]["containment_record"]
    return _read_record(path, owner=checked["services"]["containment_observer"]["uid"],
                        code="QTC_CONTAINMENT_UNPROVED")


def _validate_containment_dimensions(value: object, *, require_native_observed: bool = True) -> dict:
    if not isinstance(value, dict) or set(value) != set(CONTAINMENT_DIMENSION_KEYS):
        _fail("QTC_CONTAINMENT_EVIDENCE_DIMENSIONS_INVALID")
    configured = value["configured_policy"]
    application = value["application_behavior"]
    native = value["effective_native_enforcement"]
    if (not isinstance(configured, dict)
            or set(configured) != CONTAINMENT_DIMENSION_KEYS["configured_policy"]
            or not _hex(configured["allowed_hosts_digest"], 64)
            or not _hex(configured["destination_bindings_digest"], 64)
            or not isinstance(configured["network_namespace"], dict)
            or configured["production_access"] is not False
            or not _hex(configured["egress_policy_digest"], 64)
            or not isinstance(application, dict)
            or set(application) != CONTAINMENT_DIMENSION_KEYS["application_behavior"]
            or any(type(application[key]) is not bool
                   for key in CONTAINMENT_DIMENSION_KEYS["application_behavior"])
            or not isinstance(native, dict)
            or set(native) != CONTAINMENT_DIMENSION_KEYS["effective_native_enforcement"]
            or native["status"] not in {"observed", "not_observed"}
            or not isinstance(native["reason"], str) or not native["reason"]
            or any(type(native[key]) is not bool for key in (
                "destination_denial_observed", "dns_denial_observed",
                "production_route_denial_observed"))
            or (native["status"] == "not_observed"
                and any(native[key] is not False for key in (
                    "destination_denial_observed", "dns_denial_observed",
                    "production_route_denial_observed")))
            or (require_native_observed
                and (native["status"] != "observed"
                     or any(native[key] is not True for key in (
                         "destination_denial_observed", "dns_denial_observed",
                         "production_route_denial_observed"))))):
        _fail("QTC_CONTAINMENT_EVIDENCE_DIMENSIONS_INVALID")
    return value


def verify_containment(policy: dict, checked: dict, qli_digest: str, run_id: str,
                       *, now: datetime | None = None,
                       require_local_identity: bool = True) -> dict:
    """Verify fresh, independently signed, exact-run containment evidence."""
    if not _hex(run_id, 32):
        _fail("QTC_RUN_ID_INVALID")
    value = _containment_record(policy, checked)
    if set(value) != CONTAINMENT_KEYS or value["schema_version"] != "pocketlab-lite.qtc-containment-observation/v1":
        _fail("QTC_CONTAINMENT_OBSERVATION_INVALID")
    behavioral = value["behavioral_evidence"]
    if (not isinstance(behavioral, dict)
            or set(behavioral) != CONTAINMENT_BEHAVIORAL_KEYS
            or behavioral["status"] != "observed"
            or behavioral["probe_id"] != CONTAINMENT_PROBE_ID
            or not _hex(value["run_id"], 32)
            or not _hex(behavioral["run_id"], 32)
            or not _hex(behavioral["structural_readback_digest"], 64)
            or any(behavioral[key] is not True for key in (
                "child_processes_contained", "descendants_contained",
                "approved_connectivity", "dns_contained", "redirects_contained",
                "destination_restriction", "host_isolation", "production_isolation",
                "resource_scope_observed"))):
        _fail("QTC_CONTAINMENT_BEHAVIORAL_EVIDENCE_INVALID")
    try:
        p.validate_schema("qtc-containment-observation", value)
    except (p.PolicyError, TypeError, ValueError) as exc:
        raise QTCError("QTC_CONTAINMENT_OBSERVATION_INVALID") from exc
    _verify_signature(value, checked["containment"]["observer_public_key"],
                      code="QTC_CONTAINMENT_SIGNATURE_INVALID")
    if value["run_id"] != run_id or behavioral["run_id"] != run_id:
        _fail("QTC_CONTAINMENT_RUN_BINDING_INVALID")
    if (behavioral["qtc_policy_digest"] != value["policy_digest"]
            or behavioral["qli_policy_digest"] != qli_digest
            or behavioral["network_namespace"] != value["network_namespace"]
            or behavioral["cgroup_identity"] != value["cgroup_identity"]
            or behavioral["resource_scope_digest"] != value["resource_scope_digest"]
            or behavioral["destination_bindings_digest"] != p.digest(value["destination_bindings"])
            or behavioral["observed_at"] != value["observed_at"]
            or not _hex(behavioral["structural_readback_digest"], 64)
            or any(behavioral[key] is not True for key in (
                "child_processes_contained", "descendants_contained",
                "approved_connectivity", "dns_contained", "redirects_contained",
                "destination_restriction", "host_isolation", "production_isolation",
                "resource_scope_observed"))):
        _fail("QTC_CONTAINMENT_BEHAVIORAL_EVIDENCE_INVALID")
    dimensions = _validate_containment_dimensions(behavioral["evidence_dimensions"])
    configured = dimensions["configured_policy"]
    application = dimensions["application_behavior"]
    if (configured["allowed_hosts_digest"] != p.digest(sorted(value["allowed_hosts"]))
            or configured["destination_bindings_digest"] != p.digest(value["destination_bindings"])
            or configured["network_namespace"] != value["network_namespace"]
            or any(application[key] is not True for key in application)):
        _fail("QTC_CONTAINMENT_EVIDENCE_DIMENSIONS_INVALID")
    if (value["policy_digest"] != p.digest(policy)
            or value["qli_policy_digest"] != qli_digest
            or value["host_identity"] != _host_identity()
            or (require_local_identity and value["network_namespace"] != _namespace_identity())
            or value["network_namespace"] != checked["containment"]["network_namespace"]
            or value["network_namespace_path"] != checked["containment"]["network_namespace_path"]
            or value["observer_uid"] != checked["services"]["containment_observer"]["uid"]
            or value["launcher_sha256"] != checked["containment"]["launcher_sha256"]
            or value["enforcement_config_sha256"] != checked["containment"]["enforcement_config_sha256"]
            or value["cgroup_identity"] != checked["containment"]["cgroup_identity"]
            or (require_local_identity
                and _cgroup_identity(Path(checked["containment"]["cgroup_parent"]))
                    != value["cgroup_identity"])
            or value["resource_scope_digest"] != checked["containment"]["resource_scope_digest"]
            or _destination_bindings(value["destination_bindings"])
                != checked["containment"]["destination_bindings"]
            or value["observation_level"] != "behaviorally_observed"
            or value["child_processes_contained"] is not True
            or value["dns_contained"] is not True or value["redirects_contained"] is not True
            or value["production_access"] is not False
            or sorted(value["allowed_hosts"]) != sorted(checked["containment"]["allowed_hosts"])):
        _fail("QTC_CONTAINMENT_BINDING_INVALID")
    observed_at = _instant(value["observed_at"])
    fresh_until = _instant(value["fresh_until"])
    current = now or datetime.now(timezone.utc)
    freshness = checked["containment"]["freshness_seconds"]
    if (value["freshness_seconds"] != freshness or observed_at > current + timedelta(seconds=FRESHNESS_SKEW_SECONDS)
            or fresh_until <= current or (current - observed_at).total_seconds() > freshness
            or fresh_until - observed_at > timedelta(seconds=freshness + FRESHNESS_SKEW_SECONDS)):
        _fail("QTC_CONTAINMENT_OBSERVATION_STALE")
    return {"status": "FRESH_AND_RUN_BOUND", "observation_id": value["observation_id"],
            "run_id": run_id, "observed_at": value["observed_at"], "fresh_until": value["fresh_until"],
            "network_namespace": value["network_namespace"], "cgroup_identity": value["cgroup_identity"],
            "launcher_sha256": value["launcher_sha256"],
            "destination_bindings": value["destination_bindings"],
            "observation_digest": p.digest(value), "production_access": False,
            "execution_authorization": False, "sanitized": True}


def verify_reviewer_attestation_record(qli_policy: dict, run_id: str, case: str,
                                       attestation: object) -> dict:
    """Verify the independent producer reviewer proof before evidence signing."""
    if case not in {"Q4-005", "Q4-006"} or not _hex(run_id, 32):
        _fail("QTC_REVIEWER_SCOPE_INVALID")
    require_complete_qli_policy(qli_policy)
    qli_digest = p.digest(qli_policy)
    policy, _, checked = load_provisioning_policy(qli_policy, qli_digest,
                                                  Path(qli_policy["checkout"]))
    if not isinstance(attestation, dict) or set(attestation) != REVIEWER_ATTESTATION_KEYS:
        _fail("QTC_REVIEWER_ATTESTATION_INVALID")
    if (attestation["schema_version"] != "pocketlab-lite.qtc-producer-review-attestation/v1"
            or attestation["case_id"] != case or attestation["run_id"] != run_id
            or attestation["source_commit"] != qli_policy["source_head"]
            or attestation["source_tree"] != qli_policy["source_tree"]
            or attestation["reviewer_identity"] != "qtc-producer-reviewer"
            or attestation["reviewer_key_id"] != checked["services"]["producer_reviewer"]["unit"]
            or attestation["production_access"] is not False or attestation["sanitized"] is not True):
        _fail("QTC_REVIEWER_ATTESTATION_BINDING_INVALID")
    for key in ("draft_digest", "artifact_digest", "resource_observation_digest", "preservation_digest"):
        if not _hex(attestation[key], 64):
            _fail("QTC_REVIEWER_ATTESTATION_INVALID")
    observed_at = _instant(attestation["observed_at"])
    now = datetime.now(timezone.utc)
    if observed_at > now + timedelta(seconds=FRESHNESS_SKEW_SECONDS) or (now - observed_at).total_seconds() > 15 * 60:
        _fail("QTC_REVIEWER_ATTESTATION_STALE")
    _verify_signature(attestation, checked["services"]["producer_reviewer"]["public_key"],
                      code="QTC_REVIEWER_ATTESTATION_SIGNATURE_INVALID")
    return {"status": "INDEPENDENT_REVIEWER_VERIFIED", "case_id": case, "run_id": run_id,
            "attestation_digest": p.digest(attestation),
            "reviewer_identity": attestation["reviewer_identity"],
            "production_access": False, "execution_authorization": False, "sanitized": True}


def verify_reviewer_attestation(qli_policy: dict, binding: dict, claims: dict) -> dict:
    """Signer-side bridge: bind reviewer proof to the exact evidence request."""
    attestation = claims.get("reviewer_attestation") if isinstance(claims, dict) else None
    result = verify_reviewer_attestation_record(
        qli_policy, binding.get("qualification_run_id"), claims.get("case_id"), attestation)
    if (attestation.get("source_commit") != binding.get("candidate_commit")
            or attestation.get("source_tree") != binding.get("candidate_tree")
            or attestation.get("run_id") != claims.get("run_id")
            or attestation.get("artifact_digest") != claims.get("artifact_digest")):
        _fail("QTC_REVIEWER_ATTESTATION_BINDING_INVALID")
    return result


def require_run_containment(qli_policy: dict, run_id: str, *,
                            require_local_identity: bool = True) -> dict:
    """Admission hook used by the QL-I child launcher."""
    require_complete_qli_policy(qli_policy)
    qli_digest = p.digest(qli_policy)
    policy, _, checked = load_provisioning_policy(qli_policy, qli_digest,
                                                  Path(qli_policy["checkout"]))
    try:
        return verify_containment(policy, checked, qli_digest, run_id,
                                  require_local_identity=require_local_identity)
    except QTCError as exc:
        if str(exc) not in {"QTC_CONTAINMENT_UNPROVED", "QTC_CONTAINMENT_OBSERVATION_STALE",
                            "QTC_CONTAINMENT_BINDING_INVALID", "QTC_CONTAINMENT_RUN_BINDING_INVALID",
                            "QTC_CONTAINMENT_SIGNATURE_INVALID",
                            # A signed observation from the prior approved
                            # software generation can fail these checks before
                            # the policy/run binding checks below are reached.
                            # It is safe to refresh it only through the fixed
                            # administrator boundary; the replacement record
                            # is still fully signed and re-verified below.
                            "QTC_CONTAINMENT_BEHAVIORAL_EVIDENCE_INVALID",
                            "QTC_CONTAINMENT_EVIDENCE_DIMENSIONS_INVALID"}:
            raise
        request_containment_observation(qli_policy, qli_digest, run_id)
        return verify_containment(policy, checked, qli_digest, run_id,
                                  require_local_identity=require_local_identity)


def _state(path: Path) -> str:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return "MISSING"
    except OSError:
        return "UNKNOWN"
    if path.is_symlink() or stat.S_IMODE(info.st_mode) & 0o022:
        return "DRIFTED"
    if stat.S_ISDIR(info.st_mode):
        return "VALID" if info.st_nlink >= 2 else "DRIFTED"
    if stat.S_ISREG(info.st_mode):
        return "VALID" if info.st_nlink == 1 else "DRIFTED"
    if stat.S_ISSOCK(info.st_mode):
        return "VALID"
    return "UNKNOWN"


def reconciliation_plan(policy: dict, checked: dict, *, bundle: dict | None,
                        services: dict, containment: str) -> dict:
    actions = []
    states = {
        "trusted_installation": "VALID" if bundle is not None else "MISSING",
        "services": services["status"],
        "containment": containment,
        "policy": "VALID",
        "persistent_state": _state(checked["paths"]["state_root"]),
        "transient_state": _state(checked["paths"]["run_root"]),
    }
    if states["trusted_installation"] == "MISSING":
        actions.append("install_approved_bundle")
    if services["missing"]:
        actions.extend(["ensure_directories", "publish_service_units", "enable_approved_services",
                        "start_approved_services"])
    if containment != "VALID":
        actions.append("refresh_containment_observation")
    if states["persistent_state"] == "MISSING" or states["transient_state"] == "MISSING":
        actions.append("ensure_directories")
    for action in actions:
        if action not in policy["allowed_actions"]:
            return {"status": "BLOCKED", "reason_codes": ["QTC_ACTION_NOT_AUTHORIZED"],
                    "states": states, "actions": [], "execution_authorization": False,
                    "production_access": False, "sanitized": True}
    blocked = services["invalid"] or any(state in {"DRIFTED", "UNKNOWN"} for state in states.values())
    if blocked:
        return {"status": "BLOCKED", "reason_codes": ["QTC_UNKNOWN_OR_DRIFTED_INFRASTRUCTURE"],
                "states": states, "actions": [], "execution_authorization": False,
                "production_access": False, "sanitized": True}
    return {"status": "VALID" if not actions else "REPAIRABLE", "reason_codes": [],
            "states": states, "actions": sorted(set(actions)), "execution_authorization": False,
            "production_access": False, "sanitized": True}


def discover(root: Path, qli_policy: dict | None = None) -> dict:
    """Read-only QTC readiness and reconciliation observation."""
    root = Path(root).expanduser().resolve(strict=True)
    report: dict[str, Any] = {
        "schema_version": "pocketlab-lite.qtc-host-readiness/v1",
        "observed_at": _utc(), "status": "INITIAL_TRUST_REQUIRED", "reason_codes": [],
        "trusted_installation": {}, "standing_policy": {}, "services": {},
        "candidate_eligibility": {}, "containment": {"status": "not_observed"},
        "resource_scope": {}, "reconciliation": {"status": "not_planned", "actions": []},
        "execution_authorization": False, "production_access": False,
        "qualification_execution": "not_started", "sanitized": True,
    }
    if qli_policy is None:
        try:
            from dev_storage_r01_live_policy import load
            qli_policy, qli_digest = load()
        except (OSError, ValueError, TypeError, KeyError) as exc:
            report["reason_codes"] = ["QTC_QLI_POLICY_REQUIRED", str(exc) or "QLI_POLICY_REQUIRED"]
            from qualification_cli import with_guidance
            return with_guidance(report)
    else:
        qli_digest = p.digest(qli_policy)
    try:
        require_complete_qli_policy(qli_policy)
        policy, policy_digest, checked = load_provisioning_policy(qli_policy, qli_digest, root)
        report["standing_policy"] = {
            "status": "AUTHORIZED", "digest": policy_digest,
            "revision": policy["policy_revision"], "authority_epoch": policy["authority_epoch"],
            "delegation_revision": policy["delegation_revision"],
            "administrator_key_id": checked["administrator"]["key_id"],
            "root_key_id": checked["root_of_trust"]["key_id"],
            "delegated_authority_key_id": checked["delegated_authority"]["key_id"],
            "delegated_authority_scope_digest": checked["delegated_authority"]["scope_digest"],
        }
        try:
            bundle = verify_trusted_bundle(policy, checked)
            report["trusted_installation"] = {"status": "VALID", **bundle}
        except QTCError as exc:
            bundle = None
            report["trusted_installation"] = {"status": "BLOCKED", "reason_code": str(exc),
                                               "execution_authorization": False, "sanitized": True}
        services = _service_observation(policy, checked)
        report["services"] = services
        report["resource_scope"] = checked["resource_scope"]
        if bundle is not None:
            report["candidate_eligibility"] = authorize_candidate(
                root, qli_policy, qli_digest, policy, checked, bundle)
        else:
            report["candidate_eligibility"] = {"status": "BLOCKED", "reason_codes": ["QTC_TRUSTED_INSTALLATION_REQUIRED"],
                                                "execution_authorization": False, "production_access": False,
            "sanitized": True}

        containment_status = ("STRUCTURAL_OBSERVATION_REQUIRES_BEHAVIORAL_PROBE"
                              if _state(checked["paths"]["containment_record"]) == "VALID"
                              else "RUN_BOUND_OBSERVATION_REQUIRED")
        report["containment"] = {"status": containment_status,
                                 "record_path_digest": _path_digest(checked["paths"]["containment_record"]),
                                 "required_run_bound_observation": True,
                                 "execution_authorization": False, "production_access": False,
                                 "sanitized": True}
        plan = reconciliation_plan(policy, checked, bundle=bundle, services=services,
                                   containment=containment_status)
        report["reconciliation"] = plan
        blockers = []
        if report["trusted_installation"].get("status") != "VALID":
            blockers.append(report["trusted_installation"].get("reason_code", "QTC_TRUSTED_INSTALLATION_REQUIRED"))
        if services["status"] != "VALID":
            blockers.append("QTC_INDEPENDENT_SERVICE_UNAVAILABLE")
        if report["candidate_eligibility"].get("status") != "ELIGIBLE":
            blockers.extend(report["candidate_eligibility"].get("reason_codes", ["QTC_CANDIDATE_NOT_ELIGIBLE"]))
        if plan["status"] == "BLOCKED":
            blockers.extend(plan["reason_codes"])
        report["reason_codes"] = sorted(set(blockers))
        report["status"] = "READY_FOR_QUALIFICATION" if not report["reason_codes"] else (
            "HOST_PREPARATION_BLOCKED" if plan["status"] != "VALID" else "CANDIDATE_NOT_ELIGIBLE")
    except QTCError as exc:
        report["reason_codes"] = [str(exc)]
        report["status"] = "INITIAL_TRUST_REQUIRED" if str(exc).startswith("QTC_INITIAL_TRUST") else "HOST_PREPARATION_BLOCKED"
    from qualification_cli import with_guidance
    return with_guidance(report)


def _atomic_write(path: Path, value: dict, *, owner: int, mode: int = 0o600) -> None:
    _directory(path.parent, owner=owner, code="QTC_STATE_CUSTODY_INVALID")
    fd, temporary = tempfile.mkstemp(prefix=".qtc-", dir=str(path.parent))
    temporary_path = Path(temporary)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(p.canonical(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        if owner != os.geteuid():
            os.chown(path, owner, -1)
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        temporary_path.unlink(missing_ok=True)
        raise


def _reconcile_service_endpoint_parent(parent: Path, service_uid: int,
                                       executor_gid: int,
                                       endpoint_gid: int | None = None) -> bool:
    """Give only the fixed peer group traversal to one service directory."""
    target_gid = executor_gid if endpoint_gid is None else int(endpoint_gid)
    info = _directory(parent, owner=service_uid,
                      code="QTC_SERVICE_ENDPOINT_CUSTODY_INVALID")
    if info.st_gid not in {0, int(service_uid), executor_gid, target_gid}:
        _fail("QTC_SERVICE_ENDPOINT_CUSTODY_INVALID")
    if info.st_gid == target_gid and stat.S_IMODE(info.st_mode) == 0o750:
        return False
    os.chown(parent, int(service_uid), target_gid)
    os.chmod(parent, 0o750)
    return True


def _ensure_directories(policy: dict, checked: dict) -> list[str]:
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    try:
        executor_uid = int(policy["executor_uid"])
        executor_gid = pwd.getpwuid(executor_uid).pw_gid
    except (KeyError, TypeError, ValueError, OverflowError):
        _fail("QTC_EXECUTOR_IDENTITY_INVALID")
    changed = []
    for name in ("trusted_root", "state_root", "run_root"):
        path = checked["paths"][name]
        if path.exists() or path.is_symlink():
            _directory(path, owner=os.geteuid(), code="QTC_PATH_CUSTODY_INVALID")
        else:
            # Service-side policy and bundle readback use O_DIRECTORY opens and
            # Python's fixed sibling-module importer.  The protected roots are
            # root-owned and non-writable, but service identities still need
            # read/execute traversal rather than execute-only traversal.
            path.mkdir(mode=0o755, parents=True)
            changed.append(name)
    for name, service in checked["services"].items():
        parent = Path(service["socket"]).parent
        # The fixed administrator endpoint lives directly below RUN_ROOT,
        # whose root-owned 0755 custody is intentional.  Every other service
        # endpoint must be traversable by its fixed protocol peer so the
        # operation-specific signed request can reach the service.  Most
        # endpoints use executor-group traversal; the producer reviewer is
        # reached by the delegated authority and therefore uses that fixed
        # service group.  Root remains the only caller admitted to the C3
        # administrative read branch; this changes filesystem reachability,
        # not the SO_PEERCRED authorization contract.
        endpoint_gid = executor_gid
        if name == "producer_reviewer":
            try:
                endpoint_gid = grp.getgrnam(
                    SERVICE_ACCOUNTS["delegated_authority"]).gr_gid
            except KeyError:
                _fail("QTC_PRODUCER_REVIEWER_DELEGATED_GROUP_INVALID")
        if parent == checked["paths"]["run_root"]:
            continue
        if parent.exists() or parent.is_symlink():
            if _reconcile_service_endpoint_parent(parent, int(service["uid"]),
                                                  executor_gid, endpoint_gid):
                changed.append(name + "_socket_parent_peer_access")
        else:
            parent.mkdir(mode=0o750, parents=True)
            os.chown(parent, int(service["uid"]), endpoint_gid)
            changed.append(name + "_socket_parent")
    containment_parent = checked["paths"]["containment_record"].parent
    if containment_parent.exists() or containment_parent.is_symlink():
        _directory(containment_parent, owner=checked["services"]["containment_observer"]["uid"],
                   code="QTC_CONTAINMENT_CUSTODY_INVALID")
    else:
        containment_parent.mkdir(mode=0o750, parents=True)
        os.chown(containment_parent, checked["services"]["containment_observer"]["uid"], -1)
        changed.append("containment_observation_parent")
    keys_parent = checked["paths"]["state_root"] / "keys"
    if keys_parent.exists() or keys_parent.is_symlink():
        _directory(keys_parent, owner=os.geteuid(), code="QTC_KEY_DIRECTORY_CUSTODY_INVALID")
    else:
        keys_parent.mkdir(mode=0o711, parents=False)
        changed.append("key_directory")
    credential_parent = checked["paths"]["credential_state"].parent
    if credential_parent.exists() or credential_parent.is_symlink():
        _directory(credential_parent, owner=checked["services"]["credential_custodian"]["uid"],
                   code="QTC_CREDENTIAL_STATE_CUSTODY_INVALID")
    else:
        credential_parent.mkdir(mode=0o750, parents=True)
        os.chown(credential_parent, checked["services"]["credential_custodian"]["uid"], -1)
        changed.append("credential_state_parent")
    delegated_parent = checked["paths"]["delegated_state"]
    if delegated_parent.exists() or delegated_parent.is_symlink():
        _directory(delegated_parent, owner=checked["services"]["delegated_authority"]["uid"],
                   code="QTC_DELEGATION_STATE_CUSTODY_INVALID")
    else:
        delegated_parent.mkdir(mode=0o750, parents=True)
        os.chown(delegated_parent, checked["services"]["delegated_authority"]["uid"], -1)
        changed.append("delegated_state_parent")
    artifact_parent = ARTIFACT_MANIFEST_PATH.parent
    reviewer_uid = checked["services"]["producer_reviewer"]["uid"]
    if artifact_parent.exists() or artifact_parent.is_symlink():
        _directory(artifact_parent, owner=reviewer_uid,
                   code="QTC_ARTIFACT_OBSERVATION_PARENT_INVALID")
    else:
        artifact_parent.mkdir(mode=0o755, parents=True)
        os.chown(artifact_parent, reviewer_uid, -1)
        changed.append("artifact_observation_parent")
    return changed


def _establish_containment(qli_policy: dict, policy: dict, checked: dict) -> list[str]:
    """Establish or reuse only the fixed native QTC containment boundary."""
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    import qualification_containment_enforcement as enforcement
    containment = checked["containment"]
    resource_scope = policy.get("resource_scope") or {}
    try:
        observed = enforcement.establish(
            allowed_hosts=containment["allowed_hosts"],
            dns_servers=containment["destination_bindings"]["dns_servers"],
            executor_uid=qli_policy["executor_uid"],
            resource_scope={
                "memory_bytes": resource_scope.get("memory_bytes", 1024 * 1024 * 1024),
                "processes": resource_scope.get("processes", 128),
                "cpu_max": resource_scope.get("cpu_max", "90000 100000"),
            },
            expected_bindings=containment["destination_bindings"],
        )
    except (OSError, ValueError, TypeError) as exc:
        raise QTCError("QTC_CONTAINMENT_ESTABLISHMENT_FAILED") from exc
    if (observed["namespace"] != containment["network_namespace"]
            or observed["cgroup"]["identity"] != containment["cgroup_identity"]
            or observed["bindings"] != containment["destination_bindings"]):
        _fail("QTC_CONTAINMENT_BINDING_INVALID")
    return ["containment_established_or_reused"]


def _service_accounts(policy: dict, checked: dict) -> list[str]:
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    changed = []
    for name in SERVICE_NAMES:
        service = checked["services"][name]
        account_name = SERVICE_ACCOUNTS[name]
        if name == "administrator":
            try:
                account = pwd.getpwuid(service["uid"])
            except KeyError as exc:
                raise QTCError("QTC_ADMINISTRATOR_IDENTITY_REQUIRED") from exc
            if account.pw_uid != service["uid"]:
                _fail("QTC_ADMINISTRATOR_IDENTITY_INVALID")
            continue
        try:
            account = pwd.getpwuid(service["uid"])
        except KeyError:
            if "ensure_service_identities" not in policy["allowed_actions"]:
                _fail("QTC_SERVICE_IDENTITY_REQUIRED")
            try:
                named = pwd.getpwnam(account_name)
            except KeyError:
                named = None
            if named is not None:
                _fail("QTC_SERVICE_IDENTITY_NAME_CONFLICT")
            try:
                subprocess.run(
                    ["/usr/sbin/useradd", "--system", "--uid", str(service["uid"]),
                     "--home-dir", "/nonexistent", "--shell", "/usr/sbin/nologin",
                     "--no-create-home", account_name],
                    check=True, timeout=20, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
                )
            except (OSError, subprocess.SubprocessError) as exc:
                raise QTCError("QTC_SERVICE_IDENTITY_ESTABLISHMENT_FAILED") from exc
            account = pwd.getpwuid(service["uid"])
            changed.append(name + "_established")
        if (account.pw_uid != service["uid"] or account.pw_name != account_name
                or account.pw_shell not in {"/usr/sbin/nologin", "/bin/false"}):
            _fail("QTC_SERVICE_IDENTITY_INVALID")
    return changed


def _install_approved_bundle(policy: dict, checked: dict, bundle: dict) -> list[str]:
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    record, _ = _bundle_record(policy, checked)
    source_root = checked["paths"]["approved_bundle_root"] / record["bundle_version"]
    _directory(source_root, owner=os.geteuid(), code="QTC_APPROVED_BUNDLE_UNAVAILABLE")
    for relative, expected in record["file_digests"].items():
        source = source_root / relative
        if _file_digest(source) != expected:
            _fail("QTC_APPROVED_BUNDLE_CHANGED")
    versions = checked["paths"]["trusted_root"] / "versions"
    versions.mkdir(mode=0o755, parents=True, exist_ok=True)
    target = versions / record["bundle_version"]
    if target.exists() or target.is_symlink():
        _directory(target, owner=os.geteuid(), code="QTC_BUNDLE_VERSION_CONFLICT")
        effects = ["trusted_bundle_reused"]
    else:
        temporary = versions / (record["bundle_version"] + ".installing")
        if temporary.exists() or temporary.is_symlink():
            _fail("QTC_ACTIVE_TRANSACTION")
        temporary.mkdir(mode=0o755)
        try:
            for relative in record["file_digests"]:
                source = source_root / relative
                destination = temporary / relative
                destination.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
                _regular(source, owner=os.geteuid(), code="QTC_APPROVED_BUNDLE_CUSTODY_INVALID")
                metadata = record["file_metadata"][relative]
                if stat.S_IMODE(source.stat().st_mode) != int(metadata["installed_mode"], 8):
                    _fail("QTC_APPROVED_BUNDLE_MODE_MISMATCH")
                shutil.copyfile(source, destination)
                os.chmod(destination, int(metadata["installed_mode"], 8))
                os.chown(destination, int(metadata["installed_owner"]),
                         pwd.getpwnam(metadata["installed_group"]).pw_gid)
                if _file_digest(destination) != record["file_digests"][relative]:
                    _fail("QTC_BUNDLE_INSTALL_DIGEST_MISMATCH")
            # Every protected bundle directory is root-owned and non-writable.
            # Read permission is nevertheless required by service identities
            # for safe O_DIRECTORY traversal and fixed Python import closure.
            for current, directories, _files in os.walk(temporary, topdown=True,
                                                        followlinks=False):
                current_path = Path(current)
                info = current_path.lstat()
                if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                        or info.st_nlink < 2):
                    _fail("QTC_BUNDLE_DIRECTORY_CUSTODY_INVALID")
                os.chmod(current_path, 0o755)
            os.replace(temporary, target)
            effects = ["trusted_bundle_installed"]
        except BaseException:
            shutil.rmtree(temporary, ignore_errors=True)
            raise
    active_transaction = checked["paths"]["state_root"] / "active-qualification.json"
    if active_transaction.exists() or active_transaction.is_symlink():
        _fail("QTC_ACTIVE_TRANSACTION")
    current = checked["paths"]["trusted_root"] / "current"
    previous = None
    prior_active = None
    active_record_path = checked["paths"]["trusted_root"] / "active-version.json"
    if active_record_path.exists() and not active_record_path.is_symlink():
        try:
            prior_active = _read_record(active_record_path, owner=os.geteuid())
        except QTCError:
            prior_active = None
    if current.exists() or current.is_symlink():
        if not current.is_symlink() or current.lstat().st_uid != os.geteuid():
            _fail("QTC_ACTIVE_BUNDLE_POINTER_INVALID")
        previous = (prior_active.get("previous_bundle") if current.resolve(strict=True) == target.resolve(strict=True)
                    and isinstance(prior_active, dict) else str(current.resolve(strict=True)))
        if current.resolve(strict=True) != target.resolve(strict=True):
            temporary_link = checked["paths"]["trusted_root"] / ".current.installing"
            if temporary_link.exists() or temporary_link.is_symlink():
                _fail("QTC_ACTIVE_TRANSACTION")
            os.symlink(target, temporary_link)
            os.replace(temporary_link, current)
            effects.append("trusted_bundle_pointer_updated")
    else:
        os.symlink(target, current)
        effects.append("trusted_bundle_pointer_created")
    active_record = active_record_path
    desired_record = {"bundle_version": record["bundle_version"],
                      "approval_digest": p.digest(record), "previous_bundle": previous,
                      "rollback_preserved": True, "sanitized": True}
    current_record = None
    if active_record.exists() and not active_record.is_symlink():
        try:
            current_record = _read_record(active_record, owner=os.geteuid())
        except QTCError:
            current_record = None
    if current_record != desired_record:
        _atomic_write(active_record, desired_record, owner=os.geteuid())
        effects.append("active_version_record_updated")
    return effects


def _previous_approved_unit(checked: dict, unit: str) -> Path | None:
    """Resolve only the immediately previous root-owned approved unit."""
    active_record_path = checked["paths"]["trusted_root"] / "active-version.json"
    if not active_record_path.exists() or active_record_path.is_symlink():
        return None
    record = _read_record(active_record_path, owner=os.geteuid())
    previous = record.get("previous_bundle")
    if previous is None:
        return None
    if not isinstance(previous, str):
        _fail("QTC_SERVICE_UNIT_TRANSITION_INVALID")
    versions = checked["paths"]["trusted_root"] / "versions"
    previous_root = Path(previous)
    if (not previous_root.is_absolute() or previous_root.parent != versions
            or previous_root.is_symlink() or not previous_root.is_dir()):
        _fail("QTC_SERVICE_UNIT_TRANSITION_INVALID")
    source = previous_root / "services/systemd" / unit
    if source.is_symlink() or not source.is_file():
        _fail("QTC_SERVICE_UNIT_TRANSITION_INVALID")
    _regular(source, owner=os.geteuid(), code="QTC_SERVICE_UNIT_TRANSITION_INVALID")
    return source


def _atomic_copy_unit(source: Path, destination: Path,
                      *, expected_destination: os.stat_result | None = None) -> None:
    fd, temporary = tempfile.mkstemp(prefix="." + destination.name + ".qtc-",
                                     dir=str(destination.parent))
    temporary_path = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as stream, source.open("rb") as input_stream:
            shutil.copyfileobj(input_stream, stream)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise
    try:
        if expected_destination is not None:
            observed = destination.lstat()
            if ((observed.st_dev, observed.st_ino, observed.st_mtime_ns)
                    != (expected_destination.st_dev, expected_destination.st_ino,
                        expected_destination.st_mtime_ns)):
                _fail("QTC_SERVICE_UNIT_DRIFTED")
        os.chmod(temporary_path, 0o644)
        os.chown(temporary_path, 0, -1)
        os.replace(temporary_path, destination)
        directory_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def _record_unit_transition(value: dict) -> None:
    if SERVICE_UNIT_TRANSITION_STATE.exists() or SERVICE_UNIT_TRANSITION_STATE.is_symlink():
        existing = _read_record(SERVICE_UNIT_TRANSITION_STATE, owner=os.geteuid())
        if existing.get("schema_version") != "pocketlab-lite.qtc-service-unit-transition/v1":
            _fail("QTC_SERVICE_UNIT_TRANSITION_INVALID")
        history = existing.get("history")
        if history is None:
            # The first v1 writer stored one valid transition summary without
            # the later bounded-history field.  Accept that exact legacy shape
            # and migrate it through the same atomic write used for current
            # records; never hand-edit or silently bless an incomplete record.
            legacy_summary = existing.get("summary")
            if (existing.get("status") != "PUBLISHED"
                    or not isinstance(existing.get("target_bundle"), str)
                    or not isinstance(legacy_summary, dict)
                    or existing.get("production_access") is not False
                    or existing.get("qualification_execution") != "not_started"
                    or existing.get("sanitized") is not True):
                _fail("QTC_SERVICE_UNIT_TRANSITION_INVALID")
            history = [legacy_summary]
        if (not isinstance(history, list)
                or any(not isinstance(item, dict) for item in history)):
            _fail("QTC_SERVICE_UNIT_TRANSITION_INVALID")
        value = dict(value)
        value["history"] = [*history[-15:], value.get("summary", {})]
    _atomic_write(SERVICE_UNIT_TRANSITION_STATE, value, owner=os.geteuid(), mode=0o600)


def _publish_units(policy: dict, checked: dict, bundle: dict) -> list[str]:
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    unit_root = Path("/etc/systemd/system")
    _directory(unit_root, owner=0, code="QTC_SYSTEMD_ROOT_UNAVAILABLE")
    bundle_root = checked["paths"]["trusted_root"] / "versions" / bundle["bundle_version"]
    unit_source_root = bundle_root / "services/systemd"
    changed = []
    replaced = []
    units = list(SERVICE_UNITS.values()) + list(AUXILIARY_UNITS)
    for unit in units:
        source = unit_source_root / unit
        if not source.is_file() or source.is_symlink():
            _fail("QTC_SERVICE_UNIT_MISSING")
        _regular(source, owner=os.geteuid(), code="QTC_SERVICE_UNIT_CUSTODY_INVALID")
        destination = unit_root / unit
        if destination.exists() or destination.is_symlink():
            _regular(destination, owner=0, code="QTC_SERVICE_UNIT_CUSTODY_INVALID")
            current_digest = _file_digest(destination)
            desired_digest = _file_digest(source)
            if current_digest == desired_digest:
                continue
            previous = _previous_approved_unit(checked, unit)
            if previous is None or _file_digest(previous) != current_digest:
                _fail("QTC_SERVICE_UNIT_DRIFTED")
            _atomic_copy_unit(source, destination, expected_destination=destination.lstat())
            changed.append(unit)
            replaced.append({"unit": unit, "from": str(previous), "to": str(source)})
            continue
        _atomic_copy_unit(source, destination)
        changed.append(unit)

    if changed:
        _record_unit_transition({
            "schema_version": "pocketlab-lite.qtc-service-unit-transition/v1",
            "status": "PUBLISHED",
            "target_bundle": bundle["bundle_version"],
            "summary": {"replaced": replaced, "created": [
                unit for unit in changed if unit not in {item["unit"] for item in replaced}
            ]},
            "production_access": False,
            "qualification_execution": "not_started",
            "sanitized": True,
        })
    launcher_dropin = unit_root / (AUXILIARY_UNITS[1] + ".d")
    if launcher_dropin.exists() or launcher_dropin.is_symlink():
        _directory(launcher_dropin, owner=0, code="QTC_LAUNCHER_SOCKET_CUSTODY_INVALID")
    else:
        launcher_dropin.mkdir(mode=0o755)
        os.chown(launcher_dropin, 0, -1)
    try:
        observer_name = SERVICE_ACCOUNTS["containment_observer"]
        pwd.getpwnam(observer_name)
    except (KeyError, TypeError, ValueError) as exc:
        raise QTCError("QTC_LAUNCHER_EXECUTOR_IDENTITY_REQUIRED") from exc
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", observer_name):
        _fail("QTC_LAUNCHER_EXECUTOR_IDENTITY_INVALID")
    override = launcher_dropin / "10-executor-custody.conf"
    desired = ("[Socket]\n"
               "SocketUser=root\n"
               "SocketGroup=" + observer_name + "\n"
               "SocketMode=0660\n").encode("ascii")
    if override.exists() or override.is_symlink():
        _regular(override, owner=0, code="QTC_LAUNCHER_SOCKET_CUSTODY_INVALID")
        if override.read_bytes() != desired:
            _fail("QTC_LAUNCHER_SOCKET_CUSTODY_INVALID")
    else:
        fd, temporary = tempfile.mkstemp(prefix=".qtc-launcher-", dir=str(launcher_dropin))
        temporary_path = Path(temporary)
        try:
            os.fchmod(fd, 0o644)
            with os.fdopen(fd, "wb") as stream:
                stream.write(desired)
                stream.flush()
                os.fsync(stream.fileno())
            os.chown(temporary_path, 0, -1)
            os.replace(temporary_path, override)
        except BaseException:
            temporary_path.unlink(missing_ok=True)
            raise
        changed.append("pocketlab-qualification-containment-launcher.socket.d/10-executor-custody.conf")
    return changed


def _prepare_service_endpoint_for_start(name: str, checked: dict) -> str:
    """Remove only a provably stale fixed socket before a supported start."""
    services = checked.get("services") if isinstance(checked, dict) else None
    service = services.get(name) if isinstance(services, dict) else None
    if not isinstance(service, dict):
        _fail("QTC_SERVICE_ENDPOINT_INVALID")
    path = Path(service["socket"])
    expected_uid = int(service["uid"])
    if (not path.is_absolute() or path.is_symlink()
            or not path.is_relative_to(RUN_ROOT)):
        _fail("QTC_SERVICE_ENDPOINT_INVALID")
    parent = path.parent
    try:
        root_info = RUN_ROOT.lstat()
        parent_info = parent.lstat()
    except OSError as exc:
        raise QTCError("QTC_SERVICE_ENDPOINT_PARENT_INVALID") from exc
    if (not stat.S_ISDIR(root_info.st_mode) or root_info.st_nlink < 2
            or stat.S_IMODE(root_info.st_mode) & 0o022
            or parent.is_symlink()
            or not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_nlink < 2
            or parent_info.st_uid != expected_uid
            or stat.S_IMODE(parent_info.st_mode) & 0o022):
        _fail("QTC_SERVICE_ENDPOINT_PARENT_INVALID")
    if not path.exists() and not path.is_symlink():
        return "absent"
    try:
        info = path.lstat()
    except OSError as exc:
        raise QTCError("QTC_SERVICE_ENDPOINT_STATE_UNKNOWN") from exc
    if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != expected_uid
            or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o660):
        _fail("QTC_SERVICE_ENDPOINT_CUSTODY_INVALID")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
            stream.settimeout(0.5)
            stream.connect(str(path))
        return "live"
    except ConnectionRefusedError:
        pass
    except FileNotFoundError:
        return "absent"
    except OSError as exc:
        raise QTCError("QTC_SERVICE_ENDPOINT_STATE_UNKNOWN") from exc
    try:
        current = path.lstat()
    except OSError as exc:
        raise QTCError("QTC_SERVICE_ENDPOINT_STATE_UNKNOWN") from exc
    if ((current.st_dev, current.st_ino, current.st_mtime_ns)
            != (info.st_dev, info.st_ino, info.st_mtime_ns)):
        _fail("QTC_SERVICE_ENDPOINT_STATE_UNKNOWN")
    path.unlink()
    directory_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return "stale_removed"


def _wait_for_service_readiness(policy: dict, checked: dict, *,
                                include_administrator: bool = False,
                                protocol_policy: dict | None = None) -> dict:
    deadline = time.monotonic() + SERVICE_READINESS_TIMEOUT
    last_error = None
    while True:
        try:
            return _service_readiness(
                policy, checked, include_administrator=include_administrator,
                protocol_policy=protocol_policy)
        except QTCError as exc:
            last_error = exc
            code = str(exc)
            transient = code.startswith((
                "QTC_SERVICE_NOT_ACTIVE:",
                "QTC_SERVICE_ENDPOINT_NOT_READY:",
                "QTC_LAUNCHER_SOCKET_NOT_READY",
            ))
            if not transient or time.monotonic() >= deadline:
                raise
            time.sleep(0.25)
    raise last_error  # pragma: no cover


def _start_services(policy: dict, checked: dict, protocol_policy: dict,
                    *, restart_existing: bool = False) -> list[str]:
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    allowed = [AUXILIARY_UNITS[1]] + [SERVICE_UNITS[name] for name in SERVICE_NAMES
                                      if name not in {"administrator", "containment_observer"}]
    service_names = [name for name in SERVICE_NAMES
                     if name not in {"administrator", "containment_observer"}]
    try:
        # A restart cannot safely follow a live-endpoint probe.  systemd may
        # stop the old process without unlinking its fixed socket, and the new
        # process must fail closed on that leftover inode.  Stop the approved
        # restart set first, then let the custody-checked reconciler classify
        # and remove only endpoints that are now provably stale.
        if restart_existing:
            for unit in allowed:
                subprocess.run(["systemctl", "stop", unit], check=True, timeout=20,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
        endpoint_states = {
            name: _prepare_service_endpoint_for_start(name, checked)
            for name in service_names
        }
        subprocess.run(["systemctl", "daemon-reload"], check=True, timeout=20,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
        if "enable_approved_services" in policy["allowed_actions"]:
            subprocess.run(["systemctl", "enable", *allowed], check=True, timeout=20,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
        action = "restart" if restart_existing else "start"
        for unit in allowed:
            subprocess.run(["systemctl", action, unit], check=True, timeout=20,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"})
        _wait_for_service_readiness(policy, checked, protocol_policy=protocol_policy)
    except (OSError, subprocess.SubprocessError) as exc:
        raise QTCError("QTC_SERVICE_START_FAILED") from exc
    effects = (["approved_services_enabled"]
               if "enable_approved_services" in policy["allowed_actions"] else [])
    effects.append("approved_services_restarted" if restart_existing
                   else "approved_services_started")
    effects.extend("stale_endpoint_removed:" + name for name, state in endpoint_states.items()
                   if state == "stale_removed")
    return effects + allowed


def reconcile(qli_policy: dict, qli_digest: str, *, apply: bool = False,
              restart_services: bool = False) -> dict:
    """Reconcile only the fixed approved operation from the protected boundary."""
    policy, policy_digest, checked = load_provisioning_policy(
        qli_policy, qli_digest, allow_administrator=True)
    if not apply:
        return discover(Path(qli_policy["checkout"]), qli_policy)
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    active_transaction = checked["paths"]["state_root"] / "active-qualification.json"
    if active_transaction.exists() or active_transaction.is_symlink():
        _fail("QTC_ACTIVE_TRANSACTION")
    try:
        bundle = verify_trusted_bundle(policy, checked)
    except QTCError as exc:
        code = str(exc)
        current = checked["paths"]["trusted_root"] / "current"
        if code == "QTC_TRUSTED_INSTALLATION_REQUIRED":
            bundle = None
        elif code == "QTC_ACTIVE_BUNDLE_POINTER_INVALID" and not (current.exists() or current.is_symlink()):
            bundle = None
        else:
            raise
    try:
        if bundle is None:
            record, _ = _bundle_record(policy, checked)
            bundle = {"bundle_version": record["bundle_version"],
                      "approval_digest": p.digest(record)}
    except QTCError:
        raise
    effects = []
    effects.extend(_service_accounts(policy, checked))
    effects.extend(_ensure_directories(policy, checked))
    if "establish_containment" in policy["allowed_actions"]:
        effects.extend(_establish_containment(qli_policy, policy, checked))
    if bundle is None:
        _fail("QTC_TRUSTED_INSTALLATION_REQUIRED")
    if "bundle_root_digest" not in bundle:
        effects.extend(_install_approved_bundle(policy, checked, bundle))
        bundle = verify_trusted_bundle(policy, checked)
    if "publish_service_units" in policy["allowed_actions"]:
        effects.extend(_publish_units(policy, checked, bundle))
    if "start_approved_services" in policy["allowed_actions"]:
        effects.extend(_start_services(
            policy, checked, qli_policy, restart_existing=restart_services))
    return {"schema_version": VERSION, "status": "RECONCILED", "policy_digest": policy_digest,
            "effects": sorted(set(effects)), "trusted_bundle": bundle,
            "execution_authorization": False, "production_access": False, "sanitized": True}


def _recv_exact(stream: socket.socket, size: int) -> bytes | None:
    """Read one complete frame header from a stream socket."""
    data = bytearray()
    while len(data) < size:
        chunk = stream.recv(size - len(data))
        if not chunk:
            return None
        data.extend(chunk)
    return bytes(data)


def _socket_exchange(path: Path, request: dict, *, expected_uid: int,
                     timeout: float | None = None) -> dict:
    if not path.is_absolute() or path.is_symlink() or len(os.fsencode(path)) >= 104:
        _fail("QTC_ADMIN_ENDPOINT_INVALID")
    try:
        info = path.lstat()
        parent = path.parent.lstat()
        if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != expected_uid
                or stat.S_IMODE(info.st_mode) != 0o660
                or not stat.S_ISDIR(parent.st_mode) or parent.st_nlink < 2
                or parent.st_uid != expected_uid or stat.S_IMODE(parent.st_mode) & 0o022):
            _fail("QTC_ADMIN_ENDPOINT_CUSTODY_INVALID")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
            stream.settimeout(SOCKET_TIMEOUT if timeout is None else timeout)
            stream.connect(str(path))
            _, uid, _ = struct.unpack("3i", stream.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
            if uid != expected_uid:
                _fail("QTC_ADMIN_PEER_INVALID")
            raw = p.canonical(request)
            if len(raw) > MAX_MESSAGE:
                _fail("QTC_ADMIN_MESSAGE_LIMIT")
            stream.sendall(struct.pack("!I", len(raw)) + raw)
            header = _recv_exact(stream, 4)
            if header is None:
                _fail("QTC_ADMIN_RESPONSE_INVALID")
            size = struct.unpack("!I", header)[0]
            if not 0 < size <= MAX_MESSAGE:
                _fail("QTC_ADMIN_MESSAGE_LIMIT")
            data = bytearray()
            while len(data) < size:
                chunk = stream.recv(size - len(data))
                if not chunk:
                    _fail("QTC_ADMIN_RESPONSE_INVALID")
                data.extend(chunk)
            value = p.decode(bytes(data))
            if not isinstance(value, dict):
                _fail("QTC_ADMIN_RESPONSE_INVALID")
            return value
    except QTCError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        raise QTCError("QTC_ADMIN_UNAVAILABLE") from exc


def publish_candidate_authorization(qli_policy: dict, qli_digest: str,
                                    policy: dict, checked: dict,
                                    source: dict, record: dict) -> dict:
    """Persist one delegated exact-source record through the fixed admin boundary."""
    if not isinstance(record, dict) or set(record) != CANDIDATE_KEYS:
        _fail("QTC_DELEGATED_RESPONSE_INVALID")
    request = {
        "schema_version": REQUEST_VERSION,
        "operation": "publish-candidate-eligibility",
        "request_id": hashlib.sha256(os.urandom(32)).hexdigest()[:32],
        "policy_digest": p.digest(policy),
        "repository": REPOSITORY,
        "branch": BRANCH,
        "candidate_source": source,
        "candidate_record": record,
        "production_access": False,
    }
    response = _socket_exchange(
        checked["paths"]["admin_socket"], request,
        expected_uid=checked["administrator"]["uid"],
        timeout=ADMIN_CANDIDATE_TIMEOUT,
    )
    expected = {"schema_version", "status", "request_id", "policy_digest",
                "plan_digest", "effects", "execution_authorization",
                "production_access", "sanitized"}
    if (set(response) != expected or response["schema_version"] != RESPONSE_VERSION
            or response["request_id"] != request["request_id"]
            or response["policy_digest"] != request["policy_digest"]
            or response["status"] != "CANDIDATE_ELIGIBILITY_PUBLISHED"
            or response["execution_authorization"] is not False
            or response["production_access"] is not False
            or response["sanitized"] is not True):
        _fail("QTC_ADMIN_RESPONSE_INVALID")
    return response


def request_reconciliation(qli_policy: dict, qli_digest: str) -> dict:
    """Request the one fixed admin operation; no candidate path or command crosses the socket."""
    policy, policy_digest, checked = load_provisioning_policy(qli_policy, qli_digest,
                                                              Path(qli_policy["checkout"]))
    request = {"schema_version": REQUEST_VERSION, "operation": "reconcile",
               "request_id": hashlib.sha256(os.urandom(32)).hexdigest()[:32],
               "policy_digest": policy_digest, "repository": REPOSITORY, "branch": BRANCH,
               "candidate_source": source_identity(
                   Path(qli_policy["checkout"]), allow_non_owner=True),
               "production_access": False}
    response = _socket_exchange(
        checked["paths"]["admin_socket"], request,
        expected_uid=checked["administrator"]["uid"],
    )
    if (set(response) != {"schema_version", "status", "request_id", "policy_digest",
                          "plan_digest", "effects", "execution_authorization", "production_access", "sanitized"}
            or response["schema_version"] != RESPONSE_VERSION or response["request_id"] != request["request_id"]
            or response["policy_digest"] != policy_digest or response["execution_authorization"] is not False
            or response["production_access"] is not False or response["sanitized"] is not True):
        _fail("QTC_ADMIN_RESPONSE_INVALID")
    return response


def request_containment_observation(qli_policy: dict, qli_digest: str, run_id: str) -> dict:
    """Ask the fixed administrator boundary for one run-scoped observation."""
    if not _hex(run_id, 32):
        _fail("QTC_RUN_ID_INVALID")
    policy, policy_digest, checked = load_provisioning_policy(
        qli_policy, qli_digest, Path(qli_policy["checkout"]))
    request = {"schema_version": REQUEST_VERSION, "operation": "refresh-containment",
               "request_id": hashlib.sha256(os.urandom(32)).hexdigest()[:32],
               "policy_digest": policy_digest, "repository": REPOSITORY, "branch": BRANCH,
               "run_id": run_id, "candidate_source": source_identity(
                   Path(qli_policy["checkout"]), allow_non_owner=True),
               "production_access": False}
    response = _socket_exchange(
        checked["paths"]["admin_socket"], request,
        expected_uid=checked["administrator"]["uid"],
        timeout=ADMIN_CONTAINMENT_TIMEOUT,
    )
    if (set(response) != {"schema_version", "status", "request_id", "policy_digest",
                          "plan_digest", "effects", "execution_authorization",
                          "production_access", "sanitized"}
            or response["schema_version"] != RESPONSE_VERSION
            or response["request_id"] != request["request_id"]
            or response["policy_digest"] != policy_digest
            or response["execution_authorization"] is not False
            or response["production_access"] is not False
            or response["sanitized"] is not True):
        _fail("QTC_ADMIN_RESPONSE_INVALID")
    return response


def _publish_candidate_record(qli_policy: dict, policy: dict, checked: dict,
                              record: dict) -> list[str]:
    """Atomically retain one delegated record without replacing unknown state."""
    path = Path(checked["candidate"]["approval_record"])
    if path != CANDIDATE_RECORD_PATH or path.is_symlink():
        _fail("QTC_CANDIDATE_RECORD_SCOPE_INVALID")
    if path.exists():
        existing = _read_record(path, owner=checked["administrator"]["uid"],
                                code="QTC_CANDIDATE_RECORD_INVALID")
        try:
            _validate_candidate_record(qli_policy, policy, checked, existing,
                                       allow_expired=True)
        except QTCError as exc:
            if str(exc) not in {"QTC_CANDIDATE_RECORD_SCOPE_INVALID",
                                "QTC_ARTIFACT_OBSERVATION_BINDING_INVALID"}:
                raise
            _validate_expired_candidate_record_for_replacement(
                qli_policy, policy, checked, existing)
        if existing == record:
            return ["candidate_eligibility_reused"]
        if _instant(existing["expires_at"]) > datetime.now(timezone.utc):
            _fail("QTC_CANDIDATE_RECORD_ACTIVE")
    # Candidate eligibility is integrity-protected but intentionally
    # non-secret: the executor and delegated service must be able to read the
    # administrator-owned record without gaining write custody.
    _atomic_write(path, record, owner=checked["administrator"]["uid"], mode=0o644)
    return ["candidate_eligibility_published"]


def _reload_admin_state(initial_checked: dict, endpoint: Path) -> tuple[dict, str, dict, str, dict]:
    """Reload current protected policy before each administrator request.

    Enrollment can atomically advance the QL-I/QTC policy and approved bundle
    while this administrator process remains alive. Admission must use the
    current protected state, but it must never follow a changed administrator
    identity or state/socket destination.
    """
    live_qli_policy, live_qli_digest = load_qli_policy()
    require_complete_qli_policy(live_qli_policy)
    live_policy, live_policy_digest, live_checked = load_provisioning_policy(
        live_qli_policy, live_qli_digest, allow_administrator=True)
    if (live_checked["paths"]["admin_socket"] != endpoint
            or live_checked["paths"]["state_root"] != initial_checked["paths"]["state_root"]
            or live_checked["administrator"]["uid"] != initial_checked["administrator"]["uid"]
            or live_checked["administrator"]["public_key"]
            != initial_checked["administrator"]["public_key"]
            or live_checked["administrator"]["uid"] != os.geteuid()):
        _fail("QTC_ADMIN_POLICY_CHANGED")
    return (live_qli_policy, live_qli_digest, live_policy,
            live_policy_digest, live_checked)


def serve_admin(qli_policy: dict, qli_digest: str) -> None:
    """Serve only the fixed reconciliation request from the protected bundle."""
    policy, policy_digest, checked = load_provisioning_policy(
        qli_policy, qli_digest, allow_administrator=True)
    if os.geteuid() != checked["administrator"]["uid"]:
        _fail("QTC_ADMINISTRATOR_UID_REQUIRED")
    path = checked["paths"]["admin_socket"]
    initial_checked = checked
    _directory(path.parent, owner=os.geteuid(), code="QTC_ADMIN_ENDPOINT_CUSTODY_INVALID")
    if path.exists() or path.is_symlink():
        _fail("QTC_ADMIN_ENDPOINT_EXISTS")
    ledger_path = checked["paths"]["state_root"] / "admin-requests.sqlite3"
    _directory(ledger_path.parent, owner=os.geteuid(), code="QTC_STATE_CUSTODY_INVALID")
    with sqlite3.connect(ledger_path) as ledger:
        ledger.execute("CREATE TABLE IF NOT EXISTS qtc_requests (request_id TEXT PRIMARY KEY, request_digest TEXT NOT NULL, response TEXT NOT NULL)")
        columns = {row[1] for row in ledger.execute("PRAGMA table_info(qtc_requests)")}
        if "request_digest" not in columns:
            ledger.execute("ALTER TABLE qtc_requests ADD COLUMN request_digest TEXT")
        ledger.commit()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(path))
        os.chown(path, checked["administrator"]["uid"], int(qli_policy["executor_uid"]))
        os.chmod(path, 0o660)
        listener.listen(4)
        while True:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(SOCKET_TIMEOUT)
                try:
                    _, uid, _ = struct.unpack("3i", connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                    if uid != int(qli_policy["executor_uid"]):
                        continue
                    (live_qli_policy, live_qli_digest, live_policy,
                     live_policy_digest, live_checked) = _reload_admin_state(
                        initial_checked, path)
                    if uid != int(live_qli_policy["executor_uid"]):
                        continue
                    qli_policy, qli_digest = live_qli_policy, live_qli_digest
                    policy, policy_digest, checked = (
                        live_policy, live_policy_digest, live_checked)
                    header = _recv_exact(connection, 4)
                    if header is None:
                        continue
                    size = struct.unpack("!I", header)[0]
                    if not 0 < size <= MAX_MESSAGE:
                        continue
                    data = bytearray()
                    while len(data) < size:
                        chunk = connection.recv(size - len(data))
                        if not chunk:
                            raise QTCError("QTC_ADMIN_REQUEST_INVALID")
                        data.extend(chunk)
                    request = p.decode(bytes(data))
                    common = {"schema_version", "operation", "request_id", "policy_digest",
                              "repository", "branch", "candidate_source", "production_access"}
                    operation = request.get("operation") if isinstance(request, dict) else None
                    extra = {"run_id"} if operation == "refresh-containment" else (
                        {"candidate_record"} if operation == "publish-candidate-eligibility" else set())
                    expected = common | extra
                    if (not isinstance(request, dict)
                            or set(request) != expected
                            or request["schema_version"] != REQUEST_VERSION
                            or request["operation"] not in {"reconcile", "refresh-containment",
                                                             "publish-candidate-eligibility"}
                            or not _hex(request["request_id"], 32)
                            or request["policy_digest"] != policy_digest
                            or request["repository"] != REPOSITORY or request["branch"] != BRANCH
                            or request["candidate_source"] != source_identity(
                                Path(qli_policy["checkout"]), allow_non_owner=True)
                            or (request["operation"] == "refresh-containment"
                                and not _hex(request.get("run_id"), 32))
                            or (request["operation"] == "publish-candidate-eligibility"
                                and (not isinstance(request.get("candidate_record"), dict)
                                     or set(request["candidate_record"]) != CANDIDATE_KEYS))
                            or request["production_access"] is not False):
                        raise QTCError("QTC_ADMIN_REQUEST_INVALID")
                    with sqlite3.connect(ledger_path) as database:
                        request_digest = p.digest(request)
                        prior = database.execute("SELECT request_digest,response FROM qtc_requests WHERE request_id=?",
                                                 (request["request_id"],)).fetchone()
                        if prior is not None:
                            if prior[0] != request_digest:
                                raise QTCError("QTC_ADMIN_REQUEST_REPLAY")
                            response = json.loads(prior[1])
                        else:
                            if request["operation"] == "refresh-containment":
                                if "refresh_containment_observation" not in policy["allowed_actions"]:
                                    raise QTCError("QTC_ACTION_NOT_AUTHORIZED")
                                environment = RUN_ENV_PATH
                                if environment.exists() or environment.is_symlink():
                                    raise QTCError("QTC_ACTIVE_TRANSACTION")
                                parent = environment.parent
                                _directory(parent, owner=os.geteuid(), code="QTC_POLICY_PARENT_INVALID")
                                fd, temporary = tempfile.mkstemp(prefix=".qtc-run-", dir=str(parent))
                                temporary_path = Path(temporary)
                                try:
                                    os.fchmod(fd, 0o600)
                                    with os.fdopen(fd, "w", encoding="ascii") as stream:
                                        stream.write("POCKETLAB_QLI_RUN_ID=" + request["run_id"] + "\n")
                                        stream.flush()
                                        os.fsync(stream.fileno())
                                    os.replace(temporary_path, environment)
                                    subprocess.run(
                                        ["systemctl", "start", SERVICE_UNITS["containment_observer"]],
                                        check=True, timeout=30, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL,
                                        env={"PATH": "/usr/bin:/bin", "SYSTEMD_COLORS": "0"},
                                    )
                                except (OSError, subprocess.SubprocessError) as exc:
                                    raise QTCError("QTC_CONTAINMENT_REFRESH_FAILED") from exc
                                finally:
                                    if temporary_path.exists() or temporary_path.is_symlink():
                                        temporary_path.unlink()
                                    if environment.is_file() and not environment.is_symlink():
                                        environment.unlink()
                                result = {"status": "CONTAINMENT_REFRESHED",
                                          "effects": ["containment_observation_refreshed"]}
                            elif request["operation"] == "publish-candidate-eligibility":
                                bundle = verify_trusted_bundle(policy, checked)
                                source = source_identity(
                                    Path(qli_policy["checkout"]), allow_non_owner=True)
                                record = request["candidate_record"]
                                _validate_candidate_record(
                                    qli_policy, policy, checked, record,
                                    current_source=source,
                                    bundle_digest=bundle["approval_digest"])
                                result = {
                                    "status": "CANDIDATE_ELIGIBILITY_PUBLISHED",
                                    "effects": _publish_candidate_record(
                                        qli_policy, policy, checked, record),
                                }
                            else:
                                result = reconcile(qli_policy, qli_digest, apply=True)
                            response = {"schema_version": RESPONSE_VERSION, "status": result["status"],
                                        "request_id": request["request_id"], "policy_digest": policy_digest,
                                        "plan_digest": p.digest(result), "effects": result["effects"],
                                        "execution_authorization": False, "production_access": False,
                                        "sanitized": True}
                            database.execute("INSERT INTO qtc_requests(request_id,request_digest,response) VALUES(?,?,?)",
                                             (request["request_id"], request_digest,
                                              json.dumps(response, sort_keys=True)))
                            database.commit()
                    raw = p.canonical(response)
                    connection.sendall(struct.pack("!I", len(raw)) + raw)
                except (QTCError, OSError, TypeError, ValueError, KeyError, sqlite3.Error):
                    continue


def render(value: dict) -> None:
    from qualification_cli import render_snapshot
    render_snapshot(value, title="Autonomous Qualification Trust Capsule",
                    subtitle="Readiness and independent-authority observation", rows=(
        ("Status", value.get("status", "BLOCKED")),
        ("Standing authority", value.get("standing_policy", {}).get("status", "not established")),
        ("Trusted installation", value.get("trusted_installation", {}).get("status", "not established")),
        ("Independent services", value.get("services", {}).get("status", "not established")),
        ("Candidate eligibility", value.get("candidate_eligibility", {}).get("status", "not established")),
        ("Containment", value.get("containment", {}).get("status", "not observed")),
        ("Reason codes", ", ".join(value.get("reason_codes") or []) or "none"),
    ))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("discover", "request-reconcile", "serve"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        root = Path(__file__).resolve().parents[3]
        from dev_storage_r01_live_policy import load
        qli_policy, qli_digest = load()
        if args.command == "discover":
            result = discover(root, qli_policy)
        elif args.command == "request-reconcile":
            result = request_reconciliation(qli_policy, qli_digest)
        else:
            serve_admin(qli_policy, qli_digest)
            return 0
    except (QTCError, OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        result = {"schema_version": VERSION, "status": "BLOCKED",
                  "reason_codes": [str(exc) or "QTC_BLOCKED"],
                  "execution_authorization": False, "production_access": False, "sanitized": True}
        from qualification_cli import with_guidance
        result = with_guidance(result)
    if args.json:
        print(p.canonical(result).decode())
    else:
        render(result)
    return 0 if result.get("status") == "READY_FOR_QUALIFICATION" else 2


if __name__ == "__main__":
    raise SystemExit(main())
