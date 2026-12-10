"""Read only the 22 exact, historically closed Standard C2 signed receipts.

The pinned public reconciliation ledger supplies receipt digests; the explicit
index supplies relative paths and original public keys, never private keys.
This is historical receipt readback, not current-source qualification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import dev_storage_case_evidence as cases
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, relative_dir, require_private, read_bounded
from dev_storage_package_integrity import _git

CLOSURE_HEAD = "0da2d9506db3bb6b9654555f1f7722d2e4107524"
CLOSURE_TREE = "86bcfb434f0c02f3aec09a10f7b9ae4db4ab30e0"
SOURCE_HEAD = "3c30926389e370d1d5deb2a1a2431b70502abc47"
SOURCE_TREE = "a446557b64744ee7883d4f9e7bc0b3c705ff214f"


def closure(root):
    if _git(root, "rev-parse", CLOSURE_HEAD + "^{tree}", limit=4096).decode().strip() != CLOSURE_TREE:
        raise p.PolicyError("P4_C3_CLOSURE_SOURCE_CHANGED")
    ledger = p.decode(_git(root, "cat-file", "blob",
                      CLOSURE_HEAD + ":contracts/dev-storage/p4-source-reconciliation.json",
                      limit=cases.MAX_BUNDLE))
    entry = ledger["increment_8_c2_standard_closure"]
    digests = entry["actual_standard_case_results"]["receipt_digests"]
    if (entry["source_revision_validated"], entry["source_tree_validated"]) != (SOURCE_HEAD, SOURCE_TREE) or len(digests) != 22:
        raise p.PolicyError("P4_C3_CLOSURE_SOURCE_CHANGED")
    return digests


def read_relative(fd, path):
    if (not isinstance(path, str) or len(path) > 512
            or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", path)
            or any(part in {".", ".."} for part in path.split("/"))
            or not path.endswith(".signed.json")):
        raise p.PolicyError("P4_C3_EVIDENCE_PATH_INVALID")
    parent, _, name = path.rpartition("/")
    if not parent:
        return p.decode(read_bounded(fd, name, 64 * 1024))
    with relative_dir(fd, parent, private=True) as child:
        return p.decode(read_bounded(child, name, 64 * 1024))


def verify_retained(root, evidence_root, index):
    digests = closure(root)
    if not isinstance(index, dict) or set(index) != set(digests):
        raise p.PolicyError("P4_C3_RETAINED_INDEX_INCOMPLETE")
    evidence_root = Path(evidence_root)
    root = Path(root)
    if (not evidence_root.is_absolute() or evidence_root == root
            or evidence_root in root.parents
            or (root in evidence_root.parents and root / ".pocketlab-dev" / "tmp" not in evidence_root.parents)):
        raise p.PolicyError("P4_C3_EVIDENCE_ROOT_INVALID")
    observed = []
    paths = set()
    reservations = set()
    with absolute_dir(evidence_root) as fd:
        require_private(fd)
        for case_id, expected_digest in sorted(digests.items()):
            entry = index[case_id]
            if not isinstance(entry, dict) or set(entry) != {"path", "public_key"}:
                raise p.PolicyError("P4_C3_RETAINED_INDEX_INVALID")
            key = entry["public_key"]
            if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{64}", key):
                raise p.PolicyError("P4_C3_RETAINED_KEY_INVALID")
            if entry["path"] in paths:
                raise p.PolicyError("P4_C3_RETAINED_INDEX_INVALID")
            receipt = read_relative(fd, entry["path"])
            paths.add(entry["path"])
            if p.digest(receipt) != expected_digest:
                raise p.PolicyError("P4_C3_RETAINED_RECEIPT_CHANGED")
            row = receipt["body"]
            if (row["source_head"], row["source_tree"], row["case_id"]) != (SOURCE_HEAD, SOURCE_TREE, case_id):
                raise p.PolicyError("P4_C3_RETAINED_SOURCE_CHANGED")
            cases.validate_historical_schema(root, row, "p4-qualification-case-receipt", receipt)
            cases._verify(key, receipt["signature"], row)
            if row["executor_id"] != hashlib.sha256(bytes.fromhex(key)).hexdigest():
                raise p.PolicyError("P4_C3_RETAINED_KEY_INVALID")
            binding = row["binding"]
            catalog = cases.historical_contract(root, row, cases.CATALOG)
            cases.validate_historical_schema(root, row, "p4-qualification-case-catalog", catalog)
            case = next((item for item in catalog["cases"] if item["case_id"] == case_id), None)
            if (case is None or cases._case_assurance(case, catalog, historical=True)
                    != {"profile": "standard", "classification": "STANDARD_REQUIRED"}
                    or row.get("assurance_profile") != "standard"
                    or row.get("assurance_classification") != "STANDARD_REQUIRED"
                    or row["definition_digest"] != p.digest(case)
                    or row["scenario_id"] != case["scenario_id"]
                    or row["expected_outcome"] != case["expected_outcome"]
                    or row["result"] != "passed"
                    or case_id not in cases.required_cases(binding, catalog, historical=True)):
                raise p.PolicyError("P4_C3_RETAINED_CASE_CHANGED")
            reconstructed, profile = cases.historical_implementation_binding(root, row, include_profile=True)
            if (any(binding[k] != v for k, v in reconstructed.items())
                    or binding["contract_digest"] != cases.historical_schema_digest(root, row)
                    or binding["policy_digest"] != p.digest(cases.historical_contract(root, row, "policy.json"))
                    or binding["registry_digest"] != p.digest(cases.historical_contract(root, row, "producer-registry.json"))):
                raise p.PolicyError("P4_C3_RETAINED_CONTRACT_CHANGED")
            payload = row["evidence_payload"]
            reservation = row.get("managed_reservation", {})
            if (row["evidence_payload_digest"] != p.digest(payload)
                    or payload["exit_code"] != 0 or not payload["output_complete"]
                    or payload["elapsed_ms"] > case["resource_budget"]["seconds"] * 1000
                    or payload["output_bytes"] > case["resource_budget"]["output_bytes"]
                    or p.instant(row["started_at"]) > p.instant(row["completed_at"])
                    or reservation.get("state") != "released"
                    or reservation.get("reservation_id") in reservations
                    or not reservation.get("reservation_id")):
                raise p.PolicyError("P4_C3_RETAINED_TERMINAL_CHANGED")
            cases.verify_fixture(row, case, binding, historical=True,
                                 catalog=catalog, historical_profile=profile)
            if cases.lifecycle_lane(case) is None:
                cases.verify_resources(payload.get("resources"),
                    cases.resource_limits(case, historical=True, binding=binding,
                                          catalog=catalog, historical_profile=profile))
            reservations.add(reservation["reservation_id"])
            observed.append({"case_id": case_id, "receipt_digest": expected_digest,
                             "reservation_state": "released"})
    return {"historical_source_head": SOURCE_HEAD, "historical_source_tree": SOURCE_TREE,
            "verified_receipts": observed, "execution_authorization": False,
            "current_source_qualification": False, "journal_verified": False,
            "review_records_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    args = parser.parse_args()
    try:
        with absolute_dir(args.index.parent) as fd:
            require_private(fd)
            index = p.decode(read_bounded(fd, args.index.name, 64 * 1024))
        print(json.dumps(verify_retained(p.ROOT, args.evidence_root, index), sort_keys=True))
        return 0
    except (p.PolicyError, OSError, KeyError, TypeError, ValueError):
        print("P4_C3_RETAINED_READBACK_BLOCKED", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
