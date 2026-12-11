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


def _metadata_digest_files(catalog):
    info = preflight_contracts()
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
    archive_parser = sub.add_parser("archive")
    archive_parser.add_argument("--handoff-root", type=Path, required=True)
    archive_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "export":
            result = export(args)
        elif args.command == "verify":
            result = verify_package(args.handoff_root)
        else:
            result = archive(args)
        print(p.canonical(result).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error,
            subprocess.SubprocessError, p.PolicyError) as exc:
        print("P4 C2-C3 handoff blocked:", type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
