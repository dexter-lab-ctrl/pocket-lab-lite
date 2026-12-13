#!/usr/bin/env python3
"""Build and verify a current-source P4 C2-to-C3 handoff package.

This is intentionally separate from ``dev_storage_c3_custodian.py``.  The
custodian consumes the historically pinned C2 evidence set; this tool emits a
new, current-source development handoff after a fresh Standard qualification.
It never reconstructs historical records and never edits a journal.

Evidence filenames are deterministic and self-describing::

    Q8-008__browser-completion-summary-archive.signed.json
    Q9-003__browser-completion-summary-interruption-recovery.review.json

The package contains only bounded signed receipts, reviews, a quiesced
read-only journal snapshot and provenance metadata.  Raw producer workspaces
and private signing material remain outside the package.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tarfile
import tempfile

import dev_storage_case_evidence as cases
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, open_member, require_private
from dev_storage_qualification_preflight import contracts as preflight_contracts


SCHEMA = "p4-c2-c3-handoff"
HANDOFF_VERSION = "pocketlab-lite.p4-c2-c3-handoff/v1"
MANIFEST_NAME = "C2-C3-HANDOFF-MANIFEST.json"
MANIFEST_SHA_NAME = "C2-C3-HANDOFF-MANIFEST.sha256"
STATUS_NAME = "C2-C3-HANDOFF-STATUS.json"
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_FILES = 256
# These are additive C3 verifier contracts.  The owner-approved C2 package
# predates them; they must not change the C2 receipt/review contract that the
# package itself records.
C3_CURRENT_SOURCE_ADDITIVE_SCHEMA_NAMES = frozenset({
    "p4-c3-authority-report.schema.json",
    "p4-c3-independent-review.schema.json",
    "p4-c3-reconciliation.schema.json",
    "p4-c3-ten-boundary-matrix.schema.json",
    "p4-c3-trust-transport.schema.json",
})


def _now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _outside(path):
    path = Path(path)
    if (not path.is_absolute() or path == Path("/") or ".." in path.parts
            or path == p.ROOT or p.ROOT in path.parents):
        raise p.PolicyError("P4_C2_C3_HANDOFF_PATH_INVALID")
    return path


def _private_dir(path, *, create=False):
    path = _outside(path)
    if path.is_symlink():
        raise p.PolicyError("P4_C2_C3_HANDOFF_SYMLINK")
    if create and not path.exists():
        path.mkdir(mode=0o700, parents=False)
    if not path.is_dir():
        raise p.PolicyError("P4_C2_C3_HANDOFF_DIRECTORY_REQUIRED")
    with absolute_dir(path) as fd:
        require_private(fd)
    return path


def _read_bytes(path, limit=MAX_FILE_BYTES):
    path = _outside(path)
    if path.is_symlink() or not path.is_file():
        raise p.PolicyError("P4_C2_C3_HANDOFF_FILE_REQUIRED")
    with absolute_dir(path.parent) as parent:
        with open_member(parent, path.name, private=True) as fd:
            before = os.fstat(fd)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_size > limit):
                raise p.PolicyError("P4_C2_C3_HANDOFF_FILE_LIMIT")
            raw = bytearray()
            while len(raw) <= limit:
                chunk = os.read(fd, min(1024 * 1024, limit + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
            after = os.fstat(fd)
            if len(raw) > limit or before.st_ino != after.st_ino or before.st_size != after.st_size:
                raise p.PolicyError("P4_C2_C3_HANDOFF_SOURCE_CHANGED")
            return bytes(raw)


def _read_json(path, limit=MAX_FILE_BYTES):
    try:
        return p.decode(_read_bytes(path, limit))
    except p.PolicyError:
        raise
    except (UnicodeError, TypeError, ValueError) as exc:
        raise p.PolicyError("P4_C2_C3_HANDOFF_JSON_INVALID") from exc


def _relative(value, suffix=None):
    if (not isinstance(value, str) or len(value) > 512
            or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", value)
            or any(part in {".", ".."} for part in value.split("/"))):
        raise p.PolicyError("P4_C2_C3_HANDOFF_RELATIVE_PATH_INVALID")
    if suffix is not None and not value.endswith(suffix):
        raise p.PolicyError("P4_C2_C3_HANDOFF_RELATIVE_PATH_INVALID")
    return value


def _slug(value):
    value = re.sub(r"[^A-Za-z0-9]+", "-", str(value).lower()).strip("-")
    return value or "case"


def case_slug(case):
    """Return the stable human-readable suffix used for package filenames."""
    command = case.get("command") or []
    lane = next((part for part in command if part in {
        "docs", "browser", "validation", "package", "cache-github",
        "cache-pypi", "controller", "runtime"}), "producer")
    artifact = {
        "deterministic-completion-summary": "completion-summary",
        "sanitized-test-report-tree": "report-tree",
        "sanitized-validation-summary": "validation-summary",
        "developer-source-package": "source-package",
    }.get(case.get("artifact_class"), _slug(case.get("artifact_class", "artifact")))
    operation = (case.get("lifecycle") or {}).get("operation")
    if case["scenario_id"] == "Q4":
        label = f"{lane}-actual-publication"
    elif case["scenario_id"] == "Q9":
        label = f"{lane}-{artifact}-interruption-recovery"
    else:
        label = f"{lane}-{artifact}-{operation or 'qualification'}"
    return _slug(label)


def evidence_filename(case, suffix):
    return f"{case['case_id']}__{case_slug(case)}.{suffix}.json"


def _git(root, *args):
    result = subprocess.run(
        ["git", "-C", str(root), *args], stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, check=False, timeout=10,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1"},
    )
    if result.returncode or len(result.stdout) > 4096:
        raise p.PolicyError("P4_C2_C3_HANDOFF_SOURCE_IDENTITY_UNAVAILABLE")
    return result.stdout.decode().strip()


def source_identity(root=p.ROOT):
    root = Path(root)
    return {
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "branch": _git(root, "symbolic-ref", "--short", "HEAD"),
        "source_head": _git(root, "rev-parse", "HEAD"),
        "source_tree": _git(root, "rev-parse", "HEAD^{tree}"),
    }


def _current_cases(catalog):
    mapping = {row["case_id"]: row for row in catalog["cases"]}
    standard = next((row for row in catalog["assurance_profiles"]
                    if row.get("profile") == "standard"
                    and row.get("classification") == "STANDARD_REQUIRED"), None)
    if not standard or len(standard.get("case_ids", [])) != 22:
        raise p.PolicyError("P4_C2_C3_HANDOFF_STANDARD_CASE_SET_INVALID")
    if len(set(standard["case_ids"])) != 22 or any(case_id not in mapping for case_id in standard["case_ids"]):
        raise p.PolicyError("P4_C2_C3_HANDOFF_STANDARD_CASE_SET_INVALID")
    return {case_id: mapping[case_id] for case_id in standard["case_ids"]}


def _scope_for(catalog, binding):
    matches = [scope for scope in catalog["scopes"] if all(
        scope[key] == binding[key]
        for key in ("producer_id", "artifact_class", "capabilities", "profile_id"))]
    if len(matches) != 1:
        raise p.PolicyError("P4_C2_C3_HANDOFF_SCOPE_INVALID")
    return matches[0]


def _review_path(review_root, case_id):
    candidates = sorted(review_root.glob(case_id + "*.review.json"))
    if len(candidates) != 1:
        raise p.PolicyError("P4_C2_C3_HANDOFF_REVIEW_COUNT_INVALID")
    return candidates[0]


def _verify_receipt(case_id, receipt, key, expected_source, catalog):
    try:
        p.validate_schema("p4-qualification-case-receipt", receipt)
    except Exception as exc:
        raise p.PolicyError("P4_C2_C3_HANDOFF_RECEIPT_SCHEMA_INVALID") from exc
    body = receipt.get("body")
    if not isinstance(body, dict) or body.get("case_id") != case_id:
        raise p.PolicyError("P4_C2_C3_HANDOFF_RECEIPT_CASE_MISMATCH")
    cases._verify(key, receipt["signature"], body)
    if (body.get("source_head"), body.get("source_tree")) != (
            expected_source["source_head"], expected_source["source_tree"]):
        raise p.PolicyError("P4_C2_C3_HANDOFF_RECEIPT_SOURCE_MISMATCH")
    actual = _current_cases(catalog)[case_id]
    assurance = cases._case_assurance(actual, catalog)
    if (body.get("result") != "passed"
            or body.get("definition_digest") != p.digest(actual)
            or body.get("assurance_profile") != assurance["profile"]
            or body.get("assurance_classification") != assurance["classification"]
            or body.get("executor_id") != hashlib.sha256(bytes.fromhex(key)).hexdigest()
            or body.get("evidence_payload_digest") != p.digest(body.get("evidence_payload"))):
        raise p.PolicyError("P4_C2_C3_HANDOFF_RECEIPT_CONTENT_INVALID")
    reservation = body.get("managed_reservation")
    if (not isinstance(reservation, dict) or reservation.get("state") != "released"
            or not re.fullmatch(r"[a-f0-9]{32}", reservation.get("reservation_id", ""))):
        raise p.PolicyError("P4_C2_C3_HANDOFF_RESERVATION_MISSING")
    _scope_for(catalog, body["binding"])
    return body


def _verify_reviews(receipts, review_root, journal_path, expected_source, contract_digest):
    review_root = _private_dir(review_root)
    paths = sorted(review_root.glob("*.review.json"))
    if len(paths) != len(receipts):
        raise p.PolicyError("P4_C2_C3_HANDOFF_REVIEW_COUNT_INVALID")
    observed = {}
    for case_id, receipt in sorted(receipts.items()):
        path = _review_path(review_root, case_id)
        review = _read_json(path, 32 * 1024)
        allowed = {"repository", "branch", "source_head", "source_tree", "workspace",
                   "contracts_digest", "qualification_run_id", "executor_id", "producer_id",
                   "artifact_class", "capabilities", "profile_id", "standard_reservation_journal",
                   "allocation", "accounting_authority", "accounting_client_config"}
        required = {"repository", "branch", "source_head", "source_tree", "workspace",
                    "contracts_digest", "qualification_run_id", "executor_id", "producer_id",
                    "artifact_class", "capabilities", "profile_id"}
        if (not isinstance(review, dict) or not set(review).issuperset(required)
                or not set(review).issubset(allowed)):
            raise p.PolicyError("P4_C2_C3_HANDOFF_REVIEW_INVALID")
        body = receipt["body"]
        binding = body["binding"]
        for key, value in {
            "repository": binding["repository"], "source_head": body["source_head"],
            "source_tree": body["source_tree"], "workspace": binding["workspace"],
            "qualification_run_id": body["qualification_run_id"],
            "executor_id": body["executor_id"], "producer_id": binding["producer_id"],
            "artifact_class": binding["artifact_class"], "capabilities": binding["capabilities"],
            "profile_id": binding["profile_id"],
        }.items():
            if review.get(key) != value:
                raise p.PolicyError("P4_C2_C3_HANDOFF_REVIEW_BINDING_MISMATCH")
        if review.get("source_head") != expected_source["source_head"] or review.get("source_tree") != expected_source["source_tree"]:
            raise p.PolicyError("P4_C2_C3_HANDOFF_REVIEW_SOURCE_MISMATCH")
        if review.get("contracts_digest") != contract_digest:
            raise p.PolicyError("P4_C2_C3_HANDOFF_REVIEW_CONTRACT_MISMATCH")
        if review.get("standard_reservation_journal") != str(journal_path):
            raise p.PolicyError("P4_C2_C3_HANDOFF_REVIEW_JOURNAL_MISMATCH")
        observed[case_id] = {"source": str(path), "digest": p.digest(review),
                             "filename": evidence_filename(_current_case_by_id(receipt, case_id), "review")}
    return observed


def _current_case_by_id(receipt, case_id):
    # Only used for deterministic naming.  The full case definition is
    # checked by _verify_receipt; this small shape keeps the helper pure.
    body = receipt["body"]
    return {"case_id": case_id, "scenario_id": body["scenario_id"],
            "artifact_class": body["binding"]["artifact_class"],
            "command": [], "lifecycle": {}}


def _journal_rows(path, quiescence):
    path = _outside(path)
    quiescence = _read_json(quiescence, 64 * 1024)
    p.validate_schema("p4-c3-journal-quiescence", quiescence)
    raw = _read_bytes(path)
    if (quiescence["journal_path"] != str(path)
            or quiescence["writer_quiesced"] is not True
            or quiescence["journal_size"] != len(raw)
            or quiescence["journal_sha256"] != hashlib.sha256(raw).hexdigest()):
        raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_QUIESCENCE_INVALID")
    observed_sidecars = {}
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(path) + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            observed_sidecars[suffix] = {"suffix": suffix,
                                         "sha256": hashlib.sha256(_read_bytes(sidecar)).hexdigest(),
                                         "size": len(_read_bytes(sidecar))}
    if {row["suffix"]: row for row in quiescence["sidecars"]} != observed_sidecars:
        raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_SIDECAR_MISMATCH")
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        if (connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                or connection.execute("PRAGMA quick_check").fetchone()[0] != "ok"):
            raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_INTEGRITY_INVALID")
        metadata = connection.execute(
            "SELECT value FROM managed_metadata WHERE name='identity'").fetchone()
        if metadata is None or p.decode(metadata[0]) != {
                "profile": "standard",
                "schema_version": "pocketlab-lite.p4-standard-reservation-journal/v1"}:
            raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_IDENTITY_INVALID")
        rows = {}
        for reservation_id, state, binding_digest, binding, terminal in connection.execute(
                "SELECT reservation_id,state,binding_digest,binding,terminal FROM managed_reservations"):
            if reservation_id in rows:
                raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_DUPLICATE")
            rows[reservation_id] = {
                "reservation_id": reservation_id, "state": state,
                "binding_digest": binding_digest, "binding": p.decode(binding),
                "terminal": p.decode(terminal) if terminal else None,
            }
        return rows, quiescence
    finally:
        connection.close()


def _journal_binding_relation(catalog, receipt_case_id, receipt_binding, journal_binding):
    journal_case_id = journal_binding.get("case_id")
    if journal_case_id == receipt_case_id:
        return journal_case_id, "exact_case"
    candidates = []
    for candidate in catalog["cases"]:
        lifecycle = candidate.get("lifecycle") or {}
        if (lifecycle.get("recovery") != receipt_case_id
                or lifecycle.get("operation") != journal_binding.get("operation")
                or candidate.get("producer") != journal_binding.get("producer_id")
                or candidate.get("artifact_class") != journal_binding.get("artifact_class")
                or candidate.get("profile") != journal_binding.get("producer_profile")):
            continue
        candidates.append(candidate["case_id"])
    if len(candidates) != 1 or journal_case_id != candidates[0]:
        raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_BINDING_INVALID")
    return journal_case_id, "recovery_predecessor"


def _reconcile_journal(receipts, rows, catalog):
    if len(rows) != len(receipts):
        raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_ROW_COUNT_INVALID")
    mapped = set()
    result = []
    for case_id, receipt in sorted(receipts.items()):
        body = receipt["body"]
        reservation = body["managed_reservation"]
        rid = reservation["reservation_id"]
        row = rows.get(rid)
        if row is None or rid in mapped:
            raise p.PolicyError("P4_C2_C3_HANDOFF_RESERVATION_MAPPING_INVALID")
        mapped.add(rid)
        if (row["state"] != "released" or not isinstance(row["terminal"], dict)
                or p.digest(row["binding"]) != row["binding_digest"]
                or p.digest(row["terminal"]) != reservation["terminal_digest"]
                or row["terminal"].get("case_id") != case_id
                or row["terminal"].get("evidence_payload_digest") != body["evidence_payload_digest"]):
            raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_TERMINAL_INVALID")
        journal_binding_case_id, binding_relation = _journal_binding_relation(
            catalog, case_id, body["binding"], row["binding"])
        expected = {
            "qualification_run_id": body["qualification_run_id"],
            "executor_id": body["executor_id"], "source_head": body["source_head"],
            "source_tree": body["source_tree"], "workspace": body["binding"]["workspace"],
            "producer_id": body["binding"]["producer_id"],
            "artifact_class": body["binding"]["artifact_class"],
            "producer_profile": body["binding"]["profile_id"],
        }
        if any(row["binding"].get(key) != value for key, value in expected.items()):
            raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_BINDING_INVALID")
        result.append({"case_id": case_id, "reservation_id": rid,
                       "receipt_digest": p.digest(receipt), "state": "released",
                       "terminal_digest": reservation["terminal_digest"],
                       "journal_binding_case_id": journal_binding_case_id,
                       "binding_relation": binding_relation})
    if mapped != set(rows):
        raise p.PolicyError("P4_C2_C3_HANDOFF_JOURNAL_UNREFERENCED_ROW")
    return result


def _write_json(path, value):
    path = _outside(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists() or path.is_symlink():
        raise p.PolicyError("P4_C2_C3_HANDOFF_DESTINATION_CONFLICT")
    path.write_bytes(p.canonical(value))
    os.chmod(path, 0o600)


def _copy_bytes(data, path):
    path = _outside(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists() or path.is_symlink():
        raise p.PolicyError("P4_C2_C3_HANDOFF_DESTINATION_CONFLICT")
    path.write_bytes(data)
    os.chmod(path, 0o600)


def _digest_files(root, *, exclude):
    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(root).as_posix()
        if rel in exclude:
            continue
        if len(entries) >= MAX_FILES:
            raise p.PolicyError("P4_C2_C3_HANDOFF_FILE_COUNT_LIMIT")
        raw = path.read_bytes()
        if len(raw) > MAX_FILE_BYTES:
            raise p.PolicyError("P4_C2_C3_HANDOFF_FILE_LIMIT")
        entries.append({"path": rel, "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)})
    if sum(item["size"] for item in entries) > MAX_TOTAL_BYTES:
        raise p.PolicyError("P4_C2_C3_HANDOFF_TOTAL_SIZE_LIMIT")
    return entries


def _copy_input_json(source, destination, *, limit=64 * 1024):
    _copy_bytes(_read_bytes(source, limit), destination)


def _classifications(catalog, qualified_ids):
    status_by_id = {}
    for profile in catalog["assurance_profiles"]:
        classification = profile["classification"]
        for case_id in profile["case_ids"]:
            status_by_id[case_id] = {
                "case_id": case_id, "profile": profile["profile"],
                "classification": classification,
                "status": ("QUALIFIED_CURRENT_SOURCE_RECEIPT"
                           if case_id in qualified_ids else
                           "DEFERRED_OR_SEPARATE_EVIDENCE"),
            }
    if len(status_by_id) != len(catalog["cases"]):
        raise p.PolicyError("P4_C2_C3_HANDOFF_CLASSIFICATION_INVALID")
    for case_id in qualified_ids:
        status_by_id[case_id]["status"] = "QUALIFIED_CURRENT_SOURCE_RECEIPT"
    return {"schema_version": "pocketlab-lite.p4-c2-case-classification/v1",
            "counts": {
                classification: sum(row["classification"] == classification
                                     for row in status_by_id.values())
                for classification in sorted({row["classification"] for row in status_by_id.values()})
            },
            "cases": [status_by_id[key] for key in sorted(status_by_id)]}


def _metadata_digest_files(catalog, info=None):
    info = preflight_contracts() if info is None else info
    return {
        "schema_version": "pocketlab-lite.p4-c2-contract-digests/v1",
        "case_catalog_digest": p.digest(catalog),
        "policy_digest": info["policy_digest"],
        "registry_digest": info["registry_digest"],
        "scenario_catalog_digest": info["catalog_digest"],
        "contract_fingerprint": p.digest(info),
        "integration_digest": info["integration_digest"],
        "schema_digests": info["schema_digests"],
    }


def _validate_current_contract_metadata(package, current, current_info):
    """Accept the exact C2 metadata plus only additive current C3 schemas.

    The receipt package is bound to its own C2 integration digest.  Later
    handoff/verifier additions must not relabel those receipts as evidence
    from the later source, but they also must not make the package
    inadmissible merely because the repository now contains the additive C3
    contracts.  Reconstructing the original executable source is prohibited;
    this comparison instead uses the package's signed metadata and exact
    allowed additive names.
    """
    if (not isinstance(package, dict) or not isinstance(current, dict)
            or not isinstance(current_info, dict)):
        raise p.PolicyError("P4_C3_CURRENT_CONTRACT_METADATA_INVALID")
    stable = ("schema_version", "case_catalog_digest", "policy_digest",
              "registry_digest", "scenario_catalog_digest")
    if any(package.get(key) != current.get(key) for key in stable):
        raise p.PolicyError("P4_C3_CURRENT_CONTRACT_METADATA_MISMATCH")
    package_schemas = package.get("schema_digests")
    current_schemas = current.get("schema_digests")
    if not isinstance(package_schemas, dict) or not isinstance(current_schemas, dict):
        raise p.PolicyError("P4_C3_CURRENT_CONTRACT_METADATA_INVALID")
    if (set(package_schemas) - set(current_schemas)
            or any(current_schemas[name] != digest
                   for name, digest in package_schemas.items())
            or set(current_schemas) - set(package_schemas)
            - C3_CURRENT_SOURCE_ADDITIVE_SCHEMA_NAMES):
        raise p.PolicyError("P4_C3_CURRENT_CONTRACT_METADATA_MISMATCH")
    adjusted = dict(current_info)
    adjusted["schema_digests"] = {
        name: current_schemas[name] for name in package_schemas
    }
    adjusted["integration_digest"] = package.get("integration_digest")
    if p.digest(adjusted) != package.get("contract_fingerprint"):
        raise p.PolicyError("P4_C3_CURRENT_CONTRACT_METADATA_MISMATCH")


def _manifest_digest(manifest):
    body = dict(manifest)
    body.pop("manifest_digest", None)
    return p.digest(body)


def _validate_index(index, evidence_root, cases_by_id):
    if not isinstance(index, dict) or set(index) != set(cases_by_id):
        raise p.PolicyError("P4_C2_C3_HANDOFF_INDEX_INCOMPLETE")
    receipts = {}
    referenced = set()
    for case_id, entry in sorted(index.items()):
        if (not isinstance(entry, dict) or set(entry) != {"path", "public_key"}
                or not re.fullmatch(r"[a-f0-9]{64}", entry["public_key"])):
            raise p.PolicyError("P4_C2_C3_HANDOFF_INDEX_INVALID")
        relative = _relative(entry["path"], ".signed.json")
        if relative in referenced:
            raise p.PolicyError("P4_C2_C3_HANDOFF_INDEX_DUPLICATE")
        referenced.add(relative)
        receipt = _read_json(evidence_root / relative, 64 * 1024)
        receipts[case_id] = receipt
    actual = set()
    for path in evidence_root.rglob("*.signed.json"):
        if path.is_symlink() or not path.is_file():
            raise p.PolicyError("P4_C2_C3_HANDOFF_EVIDENCE_SYMLINK")
        actual.add(path.relative_to(evidence_root).as_posix())
    if actual != referenced:
        raise p.PolicyError("P4_C2_C3_HANDOFF_EVIDENCE_SET_MISMATCH")
    return receipts


def export(args):
    evidence_root = _private_dir(args.evidence_root)
    review_root = _private_dir(args.review_root)
    output = _private_dir(args.output, create=True)
    index = _read_json(args.index, 64 * 1024)
    catalog = cases.load_catalog()
    cases_by_id = _current_cases(catalog)
    source = source_identity()
    receipts = _validate_index(index, evidence_root, cases_by_id)
    for case_id, receipt in sorted(receipts.items()):
        _verify_receipt(case_id, receipt, index[case_id]["public_key"], source, catalog)
    identity_set = {(row["body"]["source_head"], row["body"]["source_tree"],
                     row["body"]["qualification_run_id"], row["body"]["binding"]["workspace"],
                     row["body"]["executor_id"]) for row in receipts.values()}
    if len(identity_set) != 1:
        raise p.PolicyError("P4_C2_C3_HANDOFF_IDENTITY_SET_INVALID")
    source_contracts = _metadata_digest_files(catalog)
    reviews = _verify_reviews(receipts, review_root, args.journal_snapshot, source,
                              source_contracts["contract_fingerprint"])
    rows, quiescence = _journal_rows(args.journal_snapshot, args.quiescence_record)
    reservation_rows = _reconcile_journal(receipts, rows, catalog)
    run_id = next(iter(identity_set))[2]
    workspace_id = next(iter(identity_set))[3]
    executor_id = next(iter(identity_set))[4]

    # Write the package with canonical, case-identifying names.  Raw producer
    # output, private keys and mutable qualification workspaces are excluded.
    output.mkdir(mode=0o700, exist_ok=True)
    _write_json(output / "public-key-index.json", {
        case_id: {"path": "receipts/" + evidence_filename(cases_by_id[case_id], "signed"),
                  "public_key": index[case_id]["public_key"]}
        for case_id in sorted(cases_by_id)})
    for case_id, case in sorted(cases_by_id.items()):
        _copy_input_json(evidence_root / index[case_id]["path"],
                         output / "receipts" / evidence_filename(case, "signed"))
        _copy_input_json(_review_path(review_root, case_id),
                         output / "reviews" / evidence_filename(case, "review"))
    _copy_input_json(args.journal_snapshot, output / "journal" / "standard-reservations.sqlite3",
                     limit=MAX_FILE_BYTES)
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(args.journal_snapshot) + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            _copy_input_json(sidecar, output / "journal" / ("standard-reservations.sqlite3" + suffix),
                             limit=MAX_FILE_BYTES)
    _copy_input_json(args.quiescence_record, output / "journal-quiescence.json")
    _write_json(output / "metadata" / "source.json", {
        "schema_version": "pocketlab-lite.p4-c2-source-identity/v1", **source,
        "qualification_kind": "NEW_CURRENT_SOURCE_C2_STANDARD",
        "historical_substitution": False, "original_custody": False})
    _write_json(output / "metadata" / "run.json", {
        "schema_version": "pocketlab-lite.p4-qualification-run/v1",
        "qualification_run_id": run_id, "workspace": workspace_id,
        "executor_id": executor_id, "case_count": len(receipts),
        "receipt_digests": {case_id: p.digest(receipt) for case_id, receipt in sorted(receipts.items())},
        "review_digests": {case_id: reviews[case_id]["digest"] for case_id in sorted(reviews)},
        "created_at": _now(), "development_only_signer": True})
    _write_json(output / "metadata" / "workspace.json", {
        "schema_version": "pocketlab-lite.p4-qualification-workspace/v1",
        "workspace_identity": workspace_id, "source_head": source["source_head"],
        "source_tree": source["source_tree"], "workspace_path_not_retained": True})
    _write_json(output / "metadata" / "catalog-policy-contract-digests.json", source_contracts)
    _write_json(output / "metadata" / "case-classification.json",
                _classifications(catalog, set(cases_by_id)))
    _write_json(output / "metadata" / "journal-reconciliation.json", {
        "schema_version": "pocketlab-lite.p4-standard-journal-reconciliation/v1",
        "row_count": len(rows), "receipt_count": len(receipts),
        "all_rows_released": all(row["state"] == "released" for row in rows.values()),
        "all_receipt_rows_match": True, "rows": reservation_rows})

    files = _digest_files(output, exclude={MANIFEST_NAME, MANIFEST_SHA_NAME})
    manifest_reservation_rows = [
        {key: row[key] for key in ("case_id", "reservation_id", "receipt_digest",
                                   "state", "terminal_digest")}
        for row in reservation_rows
    ]
    manifest = {
        "schema_version": HANDOFF_VERSION,
        "package_classification": "NEW_CURRENT_SOURCE_C2_QUALIFICATION",
        "historical_substitution": False, "original_custody": False,
        "created_at": _now(), "repository": source["repository"],
        "source": source, "qualification_run_id": run_id,
        "workspace_identity": workspace_id, "executor_id": executor_id,
        "case_ids": sorted(receipts), "case_count": len(receipts),
        "receipt_to_reservation": manifest_reservation_rows,
        "terminal_reservation_count": sum(row["state"] == "released" for row in reservation_rows),
        "review_count": len(reviews), "public_key_index": "public-key-index.json",
        "evidence_root_identity": p.digest(sorted(p.digest(receipt) for receipt in receipts.values())),
        "review_root_identity": p.digest(sorted(item["digest"] for item in reviews.values())),
        "journal_snapshot": "journal/standard-reservations.sqlite3",
        "journal_quiescence": "journal-quiescence.json",
        "contract_metadata": "metadata/catalog-policy-contract-digests.json",
        "case_classification": "metadata/case-classification.json",
        "files": files,
    }
    manifest["manifest_digest"] = _manifest_digest(manifest)
    p.validate_schema(SCHEMA, manifest)
    _write_json(output / MANIFEST_NAME, manifest)
    manifest_raw = _read_bytes(output / MANIFEST_NAME)
    _copy_bytes((hashlib.sha256(manifest_raw).hexdigest() + "  " + MANIFEST_NAME + "\n").encode(),
                output / MANIFEST_SHA_NAME)
    _write_json(output / STATUS_NAME, {
        "schema_version": "pocketlab-lite.p4-c2-c3-handoff-status/v1",
        "status": "READY_FOR_EXTERNAL_C3_REVIEW",
        "source_head": source["source_head"], "source_tree": source["source_tree"],
        "qualification_run_id": run_id, "workspace_identity": workspace_id,
        "receipt_count": len(receipts), "receipt_rows_released": len(reservation_rows),
        "review_count": len(reviews), "journal_verified": True,
        "historical_substitution": False, "original_custody": False,
        "development_only_signer": True,
        "enhanced_assurance": "DEFERRED — UNQUALIFIED — FAIL-CLOSED",
    })
    return {"status": "READY_FOR_EXTERNAL_C3_REVIEW", "output": str(output),
            "manifest": str(output / MANIFEST_NAME),
            "manifest_digest": manifest["manifest_digest"],
            "source_head": source["source_head"], "source_tree": source["source_tree"],
            "qualification_run_id": run_id, "workspace_identity": workspace_id,
            "receipt_count": len(receipts), "journal_rows": len(rows)}


def verify_package(root):
    root = _private_dir(root)
    manifest = _read_json(root / MANIFEST_NAME, 512 * 1024)
    p.validate_schema(SCHEMA, manifest)
    if _manifest_digest(manifest) != manifest["manifest_digest"]:
        raise p.PolicyError("P4_C2_C3_HANDOFF_MANIFEST_CHANGED")
    listed = {item["path"]: item for item in manifest["files"]}
    if len(listed) != len(manifest["files"]):
        raise p.PolicyError("P4_C2_C3_HANDOFF_MANIFEST_DUPLICATE")
    for path, item in listed.items():
        _relative(path)
        raw = _read_bytes(root / path)
        if {"sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)} != {
                "sha256": item["sha256"], "size": item["size"]}:
            raise p.PolicyError("P4_C2_C3_HANDOFF_FILE_CHANGED")
    status = _read_json(root / STATUS_NAME, 32 * 1024)
    if status.get("source_head") != manifest["source"]["source_head"]:
        raise p.PolicyError("P4_C2_C3_HANDOFF_STATUS_CHANGED")
    return {"status": "VERIFIED", "manifest_digest": manifest["manifest_digest"],
            "receipt_count": manifest["case_count"], "journal_rows": manifest["terminal_reservation_count"]}


def _package_journal_rows(root, manifest):
    journal_relative = _relative(manifest["journal_snapshot"])
    quiescence_relative = _relative(manifest["journal_quiescence"], ".json")
    journal = root / journal_relative
    quiescence = _read_json(root / quiescence_relative, 64 * 1024)
    p.validate_schema("p4-c3-journal-quiescence", quiescence)
    raw = _read_bytes(journal)
    if (quiescence["writer_quiesced"] is not True
            or quiescence["journal_size"] != len(raw)
            or quiescence["journal_sha256"] != hashlib.sha256(raw).hexdigest()):
        raise p.PolicyError("P4_C3_CURRENT_JOURNAL_QUIESCENCE_INVALID")
    observed_sidecars = {}
    for suffix in ("-wal", "-shm"):
        sidecar = root / (journal_relative + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            observed_sidecars[suffix] = {
                "suffix": suffix,
                "sha256": hashlib.sha256(_read_bytes(sidecar)).hexdigest(),
                "size": len(_read_bytes(sidecar)),
            }
    expected_sidecars = {row["suffix"]: row for row in quiescence["sidecars"]}
    if expected_sidecars != observed_sidecars:
        raise p.PolicyError("P4_C3_CURRENT_JOURNAL_SIDECAR_MISMATCH")
    # The quiescence record retains the source journal identity, but admission
    # reads only the sealed package copy.  It never follows that source path.
    if (not isinstance(quiescence["journal_path"], str)
            or not Path(quiescence["journal_path"]).is_absolute()):
        raise p.PolicyError("P4_C3_CURRENT_JOURNAL_SOURCE_IDENTITY_INVALID")
    connection = sqlite3.connect(f"file:{journal}?mode=ro", uri=True)
    try:
        if (connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                or connection.execute("PRAGMA quick_check").fetchone()[0] != "ok"):
            raise p.PolicyError("P4_C3_CURRENT_JOURNAL_INTEGRITY_INVALID")
        metadata = connection.execute(
            "SELECT value FROM managed_metadata WHERE name='identity'"
        ).fetchone()
        if metadata is None or p.decode(metadata[0]) != {
                "profile": "standard",
                "schema_version": "pocketlab-lite.p4-standard-reservation-journal/v1"}:
            raise p.PolicyError("P4_C3_CURRENT_JOURNAL_IDENTITY_INVALID")
        rows = {}
        for reservation_id, state, binding_digest, binding, terminal in connection.execute(
                "SELECT reservation_id,state,binding_digest,binding,terminal "
                "FROM managed_reservations"):
            if reservation_id in rows:
                raise p.PolicyError("P4_C3_CURRENT_JOURNAL_DUPLICATE")
            rows[reservation_id] = {
                "reservation_id": reservation_id,
                "state": state,
                "binding_digest": binding_digest,
                "binding": p.decode(binding),
                "terminal": p.decode(terminal) if terminal else None,
            }
        return rows, quiescence
    finally:
        connection.close()


def _validate_current_source_manifest(manifest, expected, case_ids):
    if manifest.get("manifest_digest") != expected["manifest_digest"]:
        raise p.PolicyError("P4_C3_CURRENT_MANIFEST_DIGEST_MISMATCH")
    if (manifest.get("repository") != "dexter-lab-ctrl/pocket-lab-lite"
            or manifest.get("package_classification") != "NEW_CURRENT_SOURCE_C2_QUALIFICATION"
            or manifest.get("historical_substitution") is not False
            or manifest.get("original_custody") is not False):
        raise p.PolicyError("P4_C3_CURRENT_SOURCE_CLASSIFICATION_INVALID")
    source = manifest.get("source") or {}
    for key in ("source_head", "source_tree"):
        if source.get(key) != expected[key]:
            raise p.PolicyError("P4_C3_CURRENT_SOURCE_IDENTITY_MISMATCH")
    if (manifest.get("qualification_run_id") != expected["qualification_run_id"]
            or manifest.get("workspace_identity") != expected["workspace_identity"]
            or manifest.get("executor_id") != expected["executor_id"]):
        raise p.PolicyError("P4_C3_CURRENT_RUN_IDENTITY_MISMATCH")
    if (manifest.get("case_ids") != sorted(case_ids)
            or manifest.get("case_count") != 22
            or manifest.get("review_count") != 22
            or manifest.get("terminal_reservation_count") != 22
            or manifest.get("public_key_index") != "public-key-index.json"
            or manifest.get("journal_snapshot") != "journal/standard-reservations.sqlite3"
            or manifest.get("journal_quiescence") != "journal-quiescence.json"):
        raise p.PolicyError("P4_C3_CURRENT_CASE_SET_INVALID")


def _validate_current_classification(catalog, value, qualified_ids):
    rows = {row["case_id"]: row for row in value["cases"]}
    if any(row["classification"] == "ENHANCED_REQUIRED"
           and row["status"] != "DEFERRED_OR_SEPARATE_EVIDENCE"
           for row in rows.values()):
        raise p.PolicyError("P4_C3_CURRENT_ENHANCED_DOWNGRADE")
    expected = _classifications(catalog, set(qualified_ids))
    if value != expected:
        raise p.PolicyError("P4_C3_CURRENT_CLASSIFICATION_MISMATCH")
    shared = [row for row in rows.values() if row["classification"] == "SHARED_REQUIRED"]
    if len(shared) != 15:
        raise p.PolicyError("P4_C3_CURRENT_SHARED_CLASSIFICATION_INVALID")
    if (rows["Q2-001"]["classification"] != "PROTECTED_REJECTION_REQUIRED"
            or rows["Q2-001"]["status"] != "DEFERRED_OR_SEPARATE_EVIDENCE"
            or rows["Q8-003"]["classification"] != "HISTORICAL_COMPATIBILITY"
            or rows["Q8-003"]["status"] != "DEFERRED_OR_SEPARATE_EVIDENCE"):
        raise p.PolicyError("P4_C3_CURRENT_PROTECTED_OR_HISTORICAL_CLASSIFICATION_INVALID")


def _validate_current_manifest_files(manifest, receipt_paths, review_paths):
    listed = {item["path"] for item in manifest["files"]}
    if len(listed) != len(manifest["files"]):
        raise p.PolicyError("P4_C3_CURRENT_MANIFEST_FILE_DUPLICATE")
    listed_receipts = {path for path in listed
                       if path.startswith("receipts/") and path.endswith(".signed.json")}
    listed_reviews = {path for path in listed
                      if path.startswith("reviews/") and path.endswith(".review.json")}
    if listed_receipts != set(receipt_paths) or listed_reviews != set(review_paths):
        raise p.PolicyError("P4_C3_CURRENT_EVIDENCE_SET_MISMATCH")


def _validate_current_public_key_index(index, case_ids):
    if set(index) != set(case_ids):
        raise p.PolicyError("P4_C3_CURRENT_PUBLIC_KEY_INDEX_INVALID")
    receipt_paths = set()
    for case_id in sorted(case_ids):
        entry = index[case_id]
        if (not isinstance(entry, dict) or set(entry) != {"path", "public_key"}
                or not re.fullmatch(r"[a-f0-9]{64}", entry["public_key"])):
            raise p.PolicyError("P4_C3_CURRENT_PUBLIC_KEY_INDEX_INVALID")
        relative = _relative(entry["path"], ".signed.json")
        if not relative.startswith("receipts/") or relative in receipt_paths:
            raise p.PolicyError("P4_C3_CURRENT_RECEIPT_PATH_INVALID")
        receipt_paths.add(relative)
    return receipt_paths


def admit_current_source(handoff_root, *, manifest_digest, manifest_file_sha256,
                         source_head, source_tree, qualification_run_id,
                         workspace_identity, executor_id, archive=None,
                         archive_sha256=None, historical_root=None):
    """Admit only the owner-approved current-source handoff into C3.

    This is a read-only admission boundary.  It accepts no signing key,
    service socket, operational trust reference or caller-controlled trust
    root, and it deliberately rejects any historical input path.
    """
    if historical_root is not None:
        raise p.PolicyError("P4_C3_CURRENT_HISTORICAL_INPUT_REJECTED")
    if (archive is None) != (archive_sha256 is None):
        raise p.PolicyError("P4_C3_CURRENT_ARCHIVE_DIGEST_REQUIRED")
    root = _private_dir(handoff_root)
    package_result = verify_package(root)
    manifest_raw = _read_bytes(root / MANIFEST_NAME, 512 * 1024)
    actual_manifest_file_sha256 = hashlib.sha256(manifest_raw).hexdigest()
    if actual_manifest_file_sha256 != manifest_file_sha256:
        raise p.PolicyError("P4_C3_CURRENT_MANIFEST_FILE_DIGEST_MISMATCH")
    sidecar = _read_bytes(root / MANIFEST_SHA_NAME, 4096)
    expected_sidecar = (actual_manifest_file_sha256 + "  " + MANIFEST_NAME + "\n").encode()
    if sidecar != expected_sidecar:
        raise p.PolicyError("P4_C3_CURRENT_MANIFEST_SIDECAR_INVALID")
    manifest = p.decode(manifest_raw)
    catalog = cases.load_catalog()
    cases_by_id = _current_cases(catalog)
    expected = {
        "manifest_digest": manifest_digest,
        "source_head": source_head,
        "source_tree": source_tree,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity,
        "executor_id": executor_id,
    }
    _validate_current_source_manifest(manifest, expected, cases_by_id)

    index = _read_json(root / manifest["public_key_index"], 64 * 1024)
    receipt_paths = _validate_current_public_key_index(index, cases_by_id)
    receipts = {}
    for case_id in sorted(cases_by_id):
        entry = index[case_id]
        relative = _relative(entry["path"], ".signed.json")
        receipts[case_id] = _read_json(root / relative, 64 * 1024)
        _verify_receipt(case_id, receipts[case_id], entry["public_key"],
                        manifest["source"], catalog)
    review_paths = set()
    for case_id in sorted(cases_by_id):
        candidates = sorted((root / "reviews").glob(case_id + "*.review.json"))
        if len(candidates) != 1 or candidates[0].is_symlink():
            raise p.PolicyError("P4_C3_CURRENT_REVIEW_SET_INVALID")
        relative = candidates[0].relative_to(root).as_posix()
        review_paths.add(relative)
    _validate_current_manifest_files(manifest, receipt_paths, review_paths)

    current_info = preflight_contracts()
    contract_metadata = _read_json(root / manifest["contract_metadata"], 64 * 1024)
    _validate_current_contract_metadata(
        contract_metadata, _metadata_digest_files(catalog, current_info), current_info)
    for receipt in receipts.values():
        binding = receipt["body"]["binding"]
        if any(binding.get(key) != contract_metadata[key]
               for key in ("integration_digest", "policy_digest", "registry_digest")):
            raise p.PolicyError("P4_C3_CURRENT_RECEIPT_CONTRACT_BINDING_INVALID")
    rows, quiescence = _package_journal_rows(root, manifest)
    reviews = _verify_reviews(receipts, root / "reviews",
                              Path(quiescence["journal_path"]), manifest["source"],
                              contract_metadata["contract_fingerprint"])
    reconciliation = _reconcile_journal(receipts, rows, catalog)
    expected_mapping = [
        {key: row[key] for key in ("case_id", "reservation_id", "receipt_digest",
                                   "state", "terminal_digest")}
        for row in reconciliation
    ]
    if manifest["receipt_to_reservation"] != expected_mapping:
        raise p.PolicyError("P4_C3_CURRENT_MANIFEST_JOURNAL_MAPPING_INVALID")
    journal_metadata = _read_json(root / "metadata/journal-reconciliation.json", 512 * 1024)
    expected_journal_metadata = {
        "schema_version": "pocketlab-lite.p4-standard-journal-reconciliation/v1",
        "row_count": 22, "receipt_count": 22, "all_rows_released": True,
        "all_receipt_rows_match": True, "rows": reconciliation,
    }
    if journal_metadata != expected_journal_metadata:
        raise p.PolicyError("P4_C3_CURRENT_JOURNAL_RECONCILIATION_INVALID")
    if not all(row["state"] == "released" for row in reconciliation):
        raise p.PolicyError("P4_C3_CURRENT_RELEASE_STATE_INVALID")
    for row in reconciliation:
        journal_row = rows[row["reservation_id"]]
        journal_case_id, binding_relation = _journal_binding_relation(
            catalog, row["case_id"], receipts[row["case_id"]]["body"]["binding"],
            journal_row["binding"])
        if (journal_case_id != row["journal_binding_case_id"]
                or binding_relation != row["binding_relation"]):
            raise p.PolicyError("P4_C3_CURRENT_RECOVERY_LINEAGE_INVALID")
        if binding_relation == "recovery_predecessor":
            if journal_case_id == row["case_id"]:
                raise p.PolicyError("P4_C3_CURRENT_RECOVERY_PREDECESSOR_INVALID")
        elif binding_relation != "exact_case" or journal_case_id != row["case_id"]:
            raise p.PolicyError("P4_C3_CURRENT_EXACT_BINDING_INVALID")

    run_metadata = _read_json(root / "metadata/run.json", 512 * 1024)
    if (run_metadata.get("qualification_run_id") != qualification_run_id
            or run_metadata.get("workspace") != workspace_identity
            or run_metadata.get("executor_id") != executor_id
            or run_metadata.get("case_count") != 22
            or run_metadata.get("development_only_signer") is not True
            or run_metadata.get("receipt_digests") != {
                case_id: p.digest(receipts[case_id]) for case_id in sorted(receipts)}
            or run_metadata.get("review_digests") != {
                case_id: reviews[case_id]["digest"] for case_id in sorted(reviews)}):
        raise p.PolicyError("P4_C3_CURRENT_RUN_METADATA_INVALID")
    source_metadata = _read_json(root / "metadata/source.json", 64 * 1024)
    if (source_metadata.get("repository") != manifest["repository"]
            or source_metadata.get("source_head") != source_head
            or source_metadata.get("source_tree") != source_tree
            or source_metadata.get("historical_substitution") is not False
            or source_metadata.get("original_custody") is not False):
        raise p.PolicyError("P4_C3_CURRENT_SOURCE_METADATA_INVALID")
    workspace_metadata = _read_json(root / "metadata/workspace.json", 64 * 1024)
    if (workspace_metadata.get("workspace_identity") != workspace_identity
            or workspace_metadata.get("source_head") != source_head
            or workspace_metadata.get("source_tree") != source_tree
            or workspace_metadata.get("workspace_path_not_retained") is not True):
        raise p.PolicyError("P4_C3_CURRENT_WORKSPACE_METADATA_INVALID")
    classifications = _read_json(root / manifest["case_classification"], 512 * 1024)
    _validate_current_classification(catalog, classifications, cases_by_id)
    status = _read_json(root / STATUS_NAME, 64 * 1024)
    if (status.get("status") != "READY_FOR_EXTERNAL_C3_REVIEW"
            or status.get("source_head") != source_head
            or status.get("source_tree") != source_tree
            or status.get("qualification_run_id") != qualification_run_id
            or status.get("workspace_identity") != workspace_identity
            or status.get("receipt_count") != 22
            or status.get("receipt_rows_released") != 22
            or status.get("review_count") != 22
            or status.get("journal_verified") is not True
            or status.get("historical_substitution") is not False
            or status.get("original_custody") is not False
            or status.get("development_only_signer") is not True
            or status.get("enhanced_assurance") != "DEFERRED — UNQUALIFIED — FAIL-CLOSED"):
        raise p.PolicyError("P4_C3_CURRENT_STATUS_INVALID")
    actual_archive_sha256 = None
    if archive is not None:
        archive_raw = _read_bytes(archive, MAX_TOTAL_BYTES)
        actual_archive_sha256 = hashlib.sha256(archive_raw).hexdigest()
        if actual_archive_sha256 != archive_sha256:
            raise p.PolicyError("P4_C3_CURRENT_ARCHIVE_DIGEST_MISMATCH")
    return {
        "status": "CURRENT_SOURCE_C3_ADMISSION_VERIFIED",
        "current_source_handoff_verified": True,
        "review_records_verified": True,
        "journal_verified": True,
        "receipt_count": 22,
        "released_reservation_count": 22,
        "recovery_lineage_verified": True,
        "source_head": source_head,
        "source_tree": source_tree,
        "qualification_run_id": qualification_run_id,
        "workspace_identity": workspace_identity,
        "executor_id": executor_id,
        "manifest_digest": manifest_digest,
        "manifest_file_sha256": actual_manifest_file_sha256,
        "archive_sha256": actual_archive_sha256,
        "original_custody": False,
        "historical_substitution": False,
        "enhanced_assurance": "DEFERRED — UNQUALIFIED — FAIL-CLOSED",
        "operational_trust": False,
        "new_trust_transport_verified": False,
        "ten_boundary_matrix_verified": False,
        "independent_review_verified": False,
    }


def archive(args):
    root = _private_dir(args.handoff_root)
    output = _outside(args.output)
    if output.exists() or output.is_symlink():
        raise p.PolicyError("P4_C2_C3_HANDOFF_ARCHIVE_CONFLICT")
    verify_package(root)
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with output.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:gz") as archive_file:
            for path in sorted(root.rglob("*")):
                if path.is_symlink() or not path.is_file():
                    continue
                info = tarfile.TarInfo(path.relative_to(root).as_posix())
                raw = path.read_bytes()
                info.size = len(raw)
                info.mode = 0o600
                info.mtime = 0
                archive_file.addfile(info, __import__("io").BytesIO(raw))
    os.chmod(output, 0o600)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    sha = output.with_name(output.name + ".sha256")
    _copy_bytes((digest + "  " + output.name + "\n").encode(), sha)
    return {"status": "ARCHIVED", "archive": str(output), "sha256": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    export_parser = sub.add_parser("export")
    export_parser.add_argument("--evidence-root", type=Path, required=True)
    export_parser.add_argument("--index", type=Path, required=True)
    export_parser.add_argument("--review-root", type=Path, required=True)
    export_parser.add_argument("--journal-snapshot", type=Path, required=True)
    export_parser.add_argument("--quiescence-record", type=Path, required=True)
    export_parser.add_argument("--output", type=Path, required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--handoff-root", type=Path, required=True)
    admit_parser = sub.add_parser("admit-current-source")
    admit_parser.add_argument("--handoff-root", type=Path, required=True)
    admit_parser.add_argument("--manifest-digest", required=True)
    admit_parser.add_argument("--manifest-file-sha256", required=True)
    admit_parser.add_argument("--archive", type=Path)
    admit_parser.add_argument("--archive-sha256")
    admit_parser.add_argument("--source-head", required=True)
    admit_parser.add_argument("--source-tree", required=True)
    admit_parser.add_argument("--qualification-run-id", required=True)
    admit_parser.add_argument("--workspace-identity", required=True)
    admit_parser.add_argument("--executor-id", required=True)
    admit_parser.add_argument("--historical-root", type=Path)
    qualify_parser = sub.add_parser(
        "qualify-current-source",
        help="Run the single read-only current-source C3 orchestration/verifier",
    )
    qualify_parser.add_argument("--handoff-root", type=Path, required=True)
    qualify_parser.add_argument("--manifest-digest", required=True)
    qualify_parser.add_argument("--manifest-file-sha256", required=True)
    qualify_parser.add_argument("--archive", type=Path)
    qualify_parser.add_argument("--archive-sha256")
    qualify_parser.add_argument("--handoff-source-head", required=True)
    qualify_parser.add_argument("--handoff-source-tree", required=True)
    qualify_parser.add_argument("--handoff-qualification-run-id", required=True)
    qualify_parser.add_argument("--handoff-workspace-identity", required=True)
    qualify_parser.add_argument("--handoff-executor-id", required=True)
    qualify_parser.add_argument("--evidence-root", type=Path, required=True)
    qualify_parser.add_argument("--source-head", required=True)
    qualify_parser.add_argument("--source-tree", required=True)
    qualify_parser.add_argument("--qualification-run-id", required=True)
    qualify_parser.add_argument("--workspace-identity", required=True)
    qualify_parser.add_argument("--executor-id", required=True)
    qualify_parser.add_argument("--service-public-key", required=True)
    qualify_parser.add_argument("--administrator-public-key", required=True)
    qualify_parser.add_argument("--reviewer-public-key", required=True)
    qualify_parser.add_argument("--output", type=Path)
    reviewer_parser = sub.add_parser(
        "review-current-source",
        help="Run the independent programmable C3 reviewer over the pre-review package",
    )
    reviewer_parser.add_argument("--handoff-root", type=Path, required=True)
    reviewer_parser.add_argument("--manifest-digest", required=True)
    reviewer_parser.add_argument("--manifest-file-sha256", required=True)
    reviewer_parser.add_argument("--archive", type=Path)
    reviewer_parser.add_argument("--archive-sha256")
    reviewer_parser.add_argument("--handoff-source-head", required=True)
    reviewer_parser.add_argument("--handoff-source-tree", required=True)
    reviewer_parser.add_argument("--handoff-qualification-run-id", required=True)
    reviewer_parser.add_argument("--handoff-workspace-identity", required=True)
    reviewer_parser.add_argument("--handoff-executor-id", required=True)
    reviewer_parser.add_argument("--evidence-root", type=Path, required=True)
    reviewer_parser.add_argument("--source-head", required=True)
    reviewer_parser.add_argument("--source-tree", required=True)
    reviewer_parser.add_argument("--qualification-run-id", required=True)
    reviewer_parser.add_argument("--workspace-identity", required=True)
    reviewer_parser.add_argument("--executor-id", required=True)
    reviewer_parser.add_argument("--service-public-key", required=True)
    reviewer_parser.add_argument("--administrator-public-key", required=True)
    reviewer_parser.add_argument("--reviewer-key-file", type=Path, required=True)
    reviewer_parser.add_argument("--reviewer-uid", type=int, required=True)
    reviewer_parser.add_argument("--authority-uid", type=int, required=True)
    reviewer_parser.add_argument("--output", type=Path, required=True)
    archive_parser = sub.add_parser("archive")
    archive_parser.add_argument("--handoff-root", type=Path, required=True)
    archive_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "export":
            result = export(args)
        elif args.command == "verify":
            result = verify_package(args.handoff_root)
        elif args.command == "admit-current-source":
            result = admit_current_source(
                args.handoff_root,
                manifest_digest=args.manifest_digest,
                manifest_file_sha256=args.manifest_file_sha256,
                source_head=args.source_head,
                source_tree=args.source_tree,
                qualification_run_id=args.qualification_run_id,
                workspace_identity=args.workspace_identity,
                executor_id=args.executor_id,
                archive=args.archive,
                archive_sha256=args.archive_sha256,
                historical_root=args.historical_root,
            )
        elif args.command == "qualify-current-source":
            from dev_storage_c3_authority import qualify_current_source, write_report
            result = qualify_current_source(
                args.handoff_root,
                args.evidence_root,
                manifest_digest=args.manifest_digest,
                manifest_file_sha256=args.manifest_file_sha256,
                archive=args.archive,
                archive_sha256=args.archive_sha256,
                handoff_source_head=args.handoff_source_head,
                handoff_source_tree=args.handoff_source_tree,
                handoff_qualification_run_id=args.handoff_qualification_run_id,
                handoff_workspace_identity=args.handoff_workspace_identity,
                handoff_executor_id=args.handoff_executor_id,
                source_head=args.source_head,
                source_tree=args.source_tree,
                qualification_run_id=args.qualification_run_id,
                workspace_identity=args.workspace_identity,
                executor_id=args.executor_id,
                service_public_key=args.service_public_key,
                administrator_public_key=args.administrator_public_key,
                reviewer_public_key=args.reviewer_public_key,
            )
            if args.output is not None:
                result = {**result, "report_path": write_report(result, args.output)}
        elif args.command == "review-current-source":
            from dev_storage_c3_reviewer import review_current_source
            result = review_current_source(
                args.handoff_root, args.evidence_root, args.output, args.reviewer_key_file,
                reviewer_uid=args.reviewer_uid, authority_uid=args.authority_uid,
                manifest_digest=args.manifest_digest,
                manifest_file_sha256=args.manifest_file_sha256,
                archive=args.archive, archive_sha256=args.archive_sha256,
                handoff_source_head=args.handoff_source_head,
                handoff_source_tree=args.handoff_source_tree,
                handoff_qualification_run_id=args.handoff_qualification_run_id,
                handoff_workspace_identity=args.handoff_workspace_identity,
                handoff_executor_id=args.handoff_executor_id,
                source_head=args.source_head, source_tree=args.source_tree,
                qualification_run_id=args.qualification_run_id,
                workspace_identity=args.workspace_identity,
                executor_id=args.executor_id,
                service_public_key=args.service_public_key,
                administrator_public_key=args.administrator_public_key,
            )
        else:
            result = archive(args)
        print(p.canonical(result).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error,
            subprocess.SubprocessError, p.PolicyError) as exc:
        detail = str(exc) or type(exc).__name__
        print("P4 C2-C3 handoff blocked:", detail, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
