"""Closed reference contract for new deterministic summaries only.

This is not a global filesystem reference index. No raw report, package, cache
or historical artifact inherits this contract. Copy-only operations leave the
upstream terminal evidence and original summary intact. All supported writers
and lifecycle mutations serialize on the summary namespace lock. Same-UID
out-of-protocol modification is outside the trusted developer workspace model.
"""
from __future__ import annotations

import os

import dev_storage_policy as p
from dev_storage_receipts import atomic_record, record

VERSION = "pocketlab-lite.p4-summary-reference-closure/v1"
NAME = "reference-closure.json"
HOLDS = {"pin": "operator_pin", "audit": "audit_hold", "investigation": "investigation_hold"}
BOUNDARY = "isolated-summary-copy-only-v1"
REPORT_BOUNDARY = "isolated-report-tree-copy-only-v1"
REPORT_VERSION = "pocketlab-lite.p4-report-reference-closure/v1"
REPORT_PROFILE = "p4-generated-tree/v1"
PACKAGE_PROFILE = "p4-managed-compressed-package/v1"
PACKAGE_VERSION = "pocketlab-lite.p4-package-reference-closure/v1"
PACKAGE_FILES = {"owner.json", "terminal.json", "developer-source.tar.gz", "pocketlab-source-provenance.json",
                 "sbom-association.json", "sbom.spdx.json", ".developer-source.tar.gz.lock", ".sbom.spdx.json.lock"}


def expected(owner):
    if owner["profile"] == PACKAGE_PROFILE:
        return {"schema_version": PACKAGE_VERSION, "producer_id": "source-packaging",
                "run_id": owner["run_id"], "owner_digest": p.digest(owner),
                "boundary": "isolated-developer-package-copy-only-v1",
                "registered_sources": ["producer-terminal-provenance", "package-namespace-lock",
                                       "manager-exact-plan-lineage", "operator-hold-records",
                                       "independent-package-classification"],
                "source_mutation_supported": False}
    report = owner["profile"] == REPORT_PROFILE
    return {"schema_version": REPORT_VERSION if report else VERSION, "producer_id": owner["producer_id"],
            "run_id": owner["run_id"], "owner_digest": p.digest(owner),
            "boundary": REPORT_BOUNDARY if report else BOUNDARY, "registered_sources": [
                "producer-terminal-provenance", "summary-namespace-lock",
                "manager-exact-plan-lineage", "operator-hold-records"],
            "source_mutation_supported": False}


def publish(fd, owner):
    atomic_record(fd, NAME, expected(owner), schema="p4-summary-reference-closure")


def inspect(store, fd, owner):
    # Closed membership: unexpected paths cannot be silently ignored. No
    # recursive traversal and no inference from an empty or missing directory.
    closure = record(fd, NAME, "p4-summary-reference-closure")
    if closure != expected(owner):
        raise p.PolicyError("P4_REFERENCE_CLOSURE_CHANGED")
    report = owner["profile"] == REPORT_PROFILE
    payload = "report" if report else "summary.json"
    package = owner["profile"] == PACKAGE_PROFILE
    base = (PACKAGE_FILES | {NAME}) if package else {"owner.json", payload, NAME}
    allowed = base | {"hold-" + kind + ".json" for kind in HOLDS}
    if package:
        allowed.add("classification-review.json")
    seen = set()
    with os.scandir(fd) as entries:
        for entry in entries:
            if entry.name not in allowed or not (entry.is_dir(follow_symlinks=False) if report and entry.name == payload else entry.is_file(follow_symlinks=False)):
                raise p.PolicyError("P4_REFERENCE_SCOPE_UNCERTAIN")
            if package:
                from dev_storage_fs import open_member
                with open_member(fd, entry.name, private=True):
                    pass
            seen.add(entry.name)
    if not base <= seen:
        raise p.PolicyError("P4_REFERENCE_CLOSURE_INCOMPLETE")
    active = {}
    for kind in sorted(HOLDS):
        name = "hold-" + kind + ".json"
        if name in seen:
            body = store.unseal(record(fd, name))
            if (set(body) != {"schema_version", "owner_digest", "kind", "recorded_at"}
                    or body["schema_version"] != "pocketlab-lite.p4-summary-hold/v1"
                    or body["owner_digest"] != p.digest(owner) or body["kind"] != kind):
                raise p.PolicyError("P4_REFERENCE_HOLD_INVALID")
            p.instant(body["recorded_at"])
            active[kind] = p.digest(body)
    return {"state": "complete_with_references" if active else "complete_empty",
            "contract_digest": p.digest(closure), "holds": active}


def hold(store, fd, owner, kind, intent, at):
    label = owner["producer_id"] + (":" + owner["artifact_class"] if "artifact_class" in owner else ":sanitized-test-report-tree" if owner["profile"] == REPORT_PROFILE else "")
    if kind not in HOLDS or intent != "hold:" + label + ":" + owner["run_id"] + ":" + kind:
        raise p.PolicyError("P4_EXPLICIT_HOLD_REQUIRED")
    current = inspect(store, fd, owner)
    if kind not in current["holds"]:
        body = {"schema_version": "pocketlab-lite.p4-summary-hold/v1",
                "owner_digest": p.digest(owner), "kind": kind, "recorded_at": p.utc(at)}
        atomic_record(fd, "hold-" + kind + ".json", store.seal(body))
    return inspect(store, fd, owner)
