"""Independent P4 case-receipt verification, not a qualification result.

A signed parent manifest is insufficient without each authenticated case
receipt. Incomplete canonical scope coverage denies new authority.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta
import re

import dev_storage_policy as p
from dev_storage_fs import relative_dir
from dev_storage_receipts import atomic_record, exists, record

CATALOG = "p4-qualification-cases.json"
DIRECTORY = "p4-qualification-case-evidence"
MAX_BUNDLE = 1024 * 1024
VERSION = "pocketlab-lite.p4-qualification-evidence/v2"
GROUPS = tuple("Q" + str(i) for i in range(13))


def load_catalog():
    value = p.load_json(p.CONTRACT / CATALOG)
    p.validate_schema("p4-qualification-case-catalog", value)
    return value


def required_cases(expected, catalog):
    rows = catalog["cases"]
    cases = {row["case_id"]: row for row in rows}
    if len(cases) != len(rows) or any(
            row["case_id"].split("-")[0] != row["scenario_id"] for row in rows):
        raise p.PolicyError("P4_QUALIFICATION_CASE_CATALOG_INVALID")
    matching = [scope for scope in catalog["scopes"] if all(
        scope[key] == expected[key] for key in
        ("producer_id", "artifact_class", "capabilities", "profile_id"))]
    if len(matching) != 1 or matching[0]["source_coverage"] != "complete":
        raise p.PolicyError("P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE")
    ids = matching[0]["case_ids"]
    if len(ids) != len(set(ids)) or any(i not in cases for i in ids):
        raise p.PolicyError("P4_QUALIFICATION_CASE_CATALOG_INVALID")
    required = {i: cases[i] for i in ids}
    if set(row["scenario_id"] for row in required.values()) != set(GROUPS):
        raise p.PolicyError("P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE")
    for row in required.values():
        if any(row[key] not in {"all", expected[field]} for key, field in
               (("producer", "producer_id"), ("artifact_class", "artifact_class"),
                ("profile", "profile_id"))) or (
                row["capability"] != "all" and row["capability"] not in expected["capabilities"]):
            raise p.PolicyError("P4_QUALIFICATION_CASE_SCOPE_MISMATCH")
    return required


def source_identity(root):
    from dev_storage_qualification_preflight import git
    return git(root, "rev-parse", "HEAD"), git(root, "rev-parse", "HEAD^{tree}")


def _verify(key, signature, body):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise p.PolicyError("P4_QUALIFICATION_VERIFIER_UNAVAILABLE") from exc
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
            bytes.fromhex(signature), p.canonical(body))
    except (InvalidSignature, ValueError, TypeError) as exc:
        raise p.PolicyError("P4_CASE_RECEIPT_SIGNATURE_INVALID") from exc


def group_rows(receipts):
    groups = {group: [] for group in GROUPS}
    for receipt in receipts:
        body = receipt["body"]
        if body["result"] != "passed" or body["scenario_id"] not in groups:
            raise p.PolicyError("P4_CASE_QUALIFICATION_NOT_PASSED")
        groups[body["scenario_id"]].append(
            {"case_id": body["case_id"], "receipt_digest": p.digest(receipt)})
    if any(not rows for rows in groups.values()):
        raise p.PolicyError("P4_QUALIFICATION_CASES_MISSING_OR_DUPLICATE")
    return [{"scenario_id": group, "result": "passed",
             "evidence_digest": p.digest(sorted(groups[group], key=lambda row: row["case_id"]))}
            for group in GROUPS]


def verify_bundle(root, envelope, bundle, expected, trust, at, *, historical=False):
    if not isinstance(bundle, dict) or len(p.canonical(bundle)) >= MAX_BUNDLE:
        raise p.PolicyError("P4_CASE_BUNDLE_LIMIT")
    p.validate_schema("p4-qualification-case-bundle", bundle)
    body = envelope["body"]
    catalog = load_catalog()
    if body["schema_version"] != VERSION or body["case_catalog_digest"] != p.digest(catalog):
        raise p.PolicyError("P4_QUALIFICATION_CASE_CATALOG_CHANGED")
    if body["executor_id"] != trust["key_id"]:
        raise p.PolicyError("P4_CASE_EXECUTOR_UNTRUSTED")
    if (body["source_head"], body["source_tree"]) != source_identity(root):
        raise p.PolicyError("P4_CASE_SOURCE_CHANGED")
    if body["qualification_run_id"] != bundle["qualification_run_id"]:
        raise p.PolicyError("P4_CASE_RUN_CHANGED")
    required = required_cases(expected, catalog)
    receipts = bundle["receipts"]
    ids = [row["body"]["case_id"] for row in receipts]
    if len(ids) != len(set(ids)) or set(ids) != set(required):
        raise p.PolicyError("P4_QUALIFICATION_CASES_MISSING_OR_DUPLICATE")
    issued = p.instant(body["issued_at"])
    now = p.instant(at)
    prior = None
    for receipt in receipts:
        row = receipt["body"]
        case = required[row["case_id"]]
        _verify(trust["key"], receipt["signature"], row)
        if (row["binding"] != expected or row["source_head"] != body["source_head"]
                or row["source_tree"] != body["source_tree"]
                or row["qualification_run_id"] != body["qualification_run_id"]
                or row["executor_id"] != body["executor_id"]
                or row["scenario_id"] != case["scenario_id"]
                or row["definition_digest"] != p.digest(case)
                or row["fixture_digest"] != p.digest(case["fixture"])
                or row["previous_receipt"] != prior):
            raise p.PolicyError("P4_CASE_RECEIPT_BINDING_CHANGED")
        started, completed = p.instant(row["started_at"]), p.instant(row["completed_at"])
        if not started <= completed <= issued <= now or issued - started > timedelta(days=7):
            raise p.PolicyError("P4_CASE_RECEIPT_CHRONOLOGY_INVALID")
        observation = row["evidence_payload"]
        if row["evidence_payload_digest"] != p.digest(observation):
            raise p.PolicyError("P4_CASE_EVIDENCE_PAYLOAD_CHANGED")
        if (row["expected_outcome"] != case["expected_outcome"]
                or row["result"] != "passed" or observation["exit_code"] != 0
                or not observation["output_complete"]
                or observation["elapsed_ms"] > case["resource_budget"]["seconds"] * 1000
                or observation["output_bytes"] > case["resource_budget"]["output_bytes"]):
            raise p.PolicyError("P4_CASE_QUALIFICATION_NOT_PASSED")
        prior = p.digest(receipt)
    if body["scenarios"] != group_rows(receipts) or body["manifest_digest"] != p.digest(body["scenarios"]):
        raise p.PolicyError("P4_QUALIFICATION_CASE_MANIFEST_CHANGED")
    return p.digest(bundle)


def load_bundle(store, envelope):
    name = p.digest(envelope) + ".json"
    try:
        with store.directory(DIRECTORY) as fd:
            return record(fd, name, "p4-qualification-case-bundle", limit=MAX_BUNDLE)
    except FileNotFoundError as exc:
        raise p.PolicyError("P4_QUALIFICATION_CASE_RECEIPTS_REQUIRED") from exc


def publish_bundle(store, envelope, bundle):
    # Caller has verified the exact signed envelope and every case while
    # holding the existing domain lock. Publication itself grants no authority.
    name = p.digest(envelope) + ".json"
    with relative_dir(store.domain, DIRECTORY, create=True, private=True) as fd:
        if exists(fd, name):
            if record(fd, name, "p4-qualification-case-bundle", limit=MAX_BUNDLE) != bundle:
                raise p.PolicyError("P4_QUALIFICATION_CASE_BUNDLE_CONFLICT")
        else:
            atomic_record(fd, name, bundle, schema="p4-qualification-case-bundle", limit=MAX_BUNDLE)
