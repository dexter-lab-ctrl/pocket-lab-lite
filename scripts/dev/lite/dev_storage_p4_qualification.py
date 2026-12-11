#!/usr/bin/env python3
"""Prepare the exact P4 Stage 2C Standard case selection.

This command is a bounded, read-only qualification preflight.  It resolves
the current catalog, source identity and contract fingerprint, and emits the
case inventory that a separately authorized Stage 2C runner must execute.  It
never runs a producer, lifecycle operation, recovery action or Enhanced case.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import dev_storage_assurance as assurance
import dev_storage_case_evidence as cases
import dev_storage_policy as p
import dev_storage_qualification_preflight as preflight


WORKSTREAMS = ("c4", "c5", "c6", "c4-c6")
SHARED_CLASSIFICATIONS = frozenset({
    "SHARED_REQUIRED", "PROTECTED_REJECTION_REQUIRED", "HISTORICAL_COMPATIBILITY",
})
C5_PRODUCERS = frozenset({
    "pocketlab-lite.docs-playwright", "browser-tests", "security-assurance",
})
C6_PRODUCERS = frozenset({"source-packaging"})


def _indexed(catalog):
    return assurance.validate_catalog(catalog)


def _selected(case, profile, workstream):
    if profile != assurance.STANDARD:
        return False
    classification = assurance.for_case(case)["classification"]
    producer = case.get("producer")
    if workstream == "c4":
        return classification in SHARED_CLASSIFICATIONS
    if workstream == "c5":
        return classification in SHARED_CLASSIFICATIONS or producer in C5_PRODUCERS
    if workstream == "c6":
        return classification in SHARED_CLASSIFICATIONS or producer in C6_PRODUCERS
    return True


def selection(catalog, workstream):
    if workstream not in WORKSTREAMS:
        raise p.PolicyError("P4_STAGE2B_WORKSTREAM_INVALID")
    indexed = _indexed(catalog)
    rows = [row for row in catalog["cases"] if _selected(
        row, indexed[row["case_id"]]["profile"], workstream)]
    if not rows:
        raise p.PolicyError("P4_STAGE2C_CASE_SELECTION_EMPTY")
    enhanced = [row["case_id"] for row in catalog["cases"]
                if indexed[row["case_id"]]["profile"] == assurance.ENHANCED]
    selected_ids = [row["case_id"] for row in rows]
    if len(selected_ids) != len(set(selected_ids)) or any(
            indexed[case_id]["profile"] == assurance.ENHANCED for case_id in selected_ids):
        raise p.PolicyError("P4_STAGE2C_ENHANCED_CASE_SELECTED")
    return rows, indexed, enhanced


def build_plan(catalog, workstream, *, source_head, source_tree, contract_digest):
    rows, indexed, enhanced = selection(catalog, workstream)
    standard_ids = [row["case_id"] for row in catalog["cases"]
                    if indexed[row["case_id"]]["profile"] == assurance.STANDARD]
    if len(standard_ids) != 39 or len(enhanced) != 20:
        raise p.PolicyError("P4_ASSURANCE_CATALOG_COUNTS_CHANGED")
    case_rows = []
    for row in rows:
        profile = indexed[row["case_id"]]
        case_rows.append({
            "case_id": row["case_id"],
            "scenario_id": row["scenario_id"],
            "producer": row["producer"],
            "artifact_class": row["artifact_class"],
            "capability": row["capability"],
            "profile": row["profile"],
            "assurance_profile": profile["profile"],
            "assurance_classification": profile["classification"],
            "command": row["command"],
            "fixture": row["fixture"],
            "preconditions": row["preconditions"],
            "expected_outcome": row["expected_outcome"],
            "expected_evidence": row["expected_evidence"],
            "resource_budget": row["resource_budget"],
            "safety": row["safety"],
            "cleanup": row["cleanup"],
            "recovery": row["recovery"],
            "receipt_contract": row["receipt_contract"],
            "actual_execution": False,
        })
    plan = {
        "schema_version": "pocketlab-lite.p4-stage2c-selection/v1",
        "status": "PREPARED_FOR_STAGE2C_NOT_EXECUTED",
        "workstream": workstream,
        "source": {"head": source_head, "tree": source_tree},
        "contract_digest": contract_digest,
        "catalog_digest": p.digest(catalog),
        "case_catalog_digest": p.digest(cases.load_catalog()),
        "case_count": len(case_rows),
        "receipt_count_expected": len(case_rows),
        "case_ids": [row["case_id"] for row in case_rows],
        "cases": case_rows,
        "catalog_counts": {"total": len(catalog["cases"]),
                           "standard": len(standard_ids),
                           "enhanced": len(enhanced)},
        "enhanced_excluded": enhanced,
        "authority": {
            "execution_authorization": False,
            "operational_trust": False,
            "qualification_granted": False,
            "automated_reviewer": "development-only; not an independent human or operational authority",
        },
        "stage2c_prerequisites": [
            "independently reviewed exact source, contract and workspace identity",
            "separately approved isolated Dev-PC fixture and source-bound review context",
            "case receipts, resource observations, independent effects and journal reconciliation",
            "formal aggregate verification after all selected cases complete",
        ],
        "formal_qualification": "NOT_EXECUTED",
    }
    p.validate_schema("p4-stage2c-selection", plan)
    return plan


def _source_identity(root):
    head = preflight.git(root, "rev-parse", "HEAD")
    tree = preflight.git(root, "rev-parse", "HEAD^{tree}")
    if preflight.git(root, "status", "--porcelain", "--untracked-files=all"):
        raise p.PolicyError("P4_STAGE2C_SOURCE_NOT_CLEAN")
    return head, tree


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workstream", choices=WORKSTREAMS, required=True)
    parser.add_argument("--root", type=Path,
                        default=Path(__file__).resolve().parents[3])
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve()
        if root != p.ROOT:
            raise p.PolicyError("P4_STAGE2C_REPOSITORY_REQUIRED")
        source_head, source_tree = _source_identity(root)
        catalog = cases.load_catalog()
        observed = preflight.contracts()
        plan = build_plan(catalog, args.workstream,
                          source_head=source_head, source_tree=source_tree,
                          contract_digest=p.digest(observed))
        print(json.dumps(plan, ensure_ascii=True, sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, p.PolicyError,
            ImportError, AttributeError) as exc:
        print("P4 Stage 2C selection blocked: " + str(exc)[:160], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
