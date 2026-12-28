"""P3 bounded read-only orchestration of the qualified P2 adapters."""
from __future__ import annotations

import os
from pathlib import Path
import re

import dev_storage_adapters as adapters
import dev_storage_policy as policy
from dev_storage_fs import absolute_dir, relative_dir, measure

NAMESPACES = {
    "validation-summaries": (".pocketlab-dev/validation/p4-validation-summaries", r"[a-f0-9]{32}", "/owner.json"),
    "controller-summaries": (".pocketlab-dev/qualification-components/summaries", r"[a-f0-9]{32}", "/owner.json"),
    "runtime-summaries": (".pocketlab-dev/validation/coordinated-runtime/p4-summaries", r"[a-f0-9]{32}", "/owner.json"),
    "docs-report-trees": (adapters.DOCS + "/p4-report-trees", r"[a-f0-9]{32}", "/owner.json"),
    "browser-report-trees": (".pocketlab-dev/browser-report-trees", r"[a-f0-9]{32}", "/owner.json"),
    "docs-summaries": (adapters.DOCS + "/p4-summaries", r"[a-f0-9]{32}", "/owner.json"),
    "browser-summaries": (".pocketlab-dev/browser-summaries", r"[a-f0-9]{32}", "/owner.json"),
    "validation-receipts": (".pocketlab-dev/validation/p4-receipts", r"[a-f0-9]{32}\.json", ""),
    "cache-generations": (".pocketlab-dev/tools/p4-cache-generations", r"[a-f0-9]{32}", "/owner.json"),
    "tool-receipts": (".pocketlab-dev/tools/documentation-security/receipts", r"[A-Za-z0-9_.-]+\.json", ""),
    "browser": (".pocketlab-dev/browser-runs", r"[a-f0-9]{32}", "/owner.json"),
    "docs": (adapters.DOCS + "/manifests", r"[a-f0-9]{32}\.json", ""),
    "qualification": (adapters.QUAL, r"[A-Za-z0-9_.-]+", "/qualification-run.json"),
    "coordinated-runs": (".pocketlab-dev/validation/coordinated-runtime/runs", r"[a-f0-9]{24}", "/owner.json"),
    "coordinated": (".pocketlab-dev/validation", r"coordinated-runtime-[a-f0-9]{40,64}", "/coordinated-runtime-preflight.json"),
    "developer-packages": (adapters.RELEASES + "/p4-developer-packages", r"[a-f0-9]{32}", "/owner.json"),
    "releases": (adapters.RELEASES, r"[A-Za-z0-9_.-]+", "/pocketlab-source-provenance.json"),
}
# Separate from enumerable P3 artifacts and the bound P2 policy digest.
# These owners can never supply a retirement candidate.
DERIVED = {
    "storage-insights": ("observations.json", ".next-observations.json"),
    "storage-watch": ("alerts.sqlite3", "alerts.sqlite3-journal"),
}
MAX_ENUM = 256


def select_metadata(root, namespaces=(), explicit=()):
    if explicit:
        if namespaces or len(explicit) > adapters.MAX_SELECTED or len(set(explicit)) != len(explicit):
            raise policy.PolicyError("P3_SELECTION_LIMIT")
        if any(not policy.safe_path(p) for p in explicit):
            raise policy.PolicyError("P3_PATH_INVALID")
        return sorted(explicit), []
    if len(set(namespaces)) != len(namespaces) or any(n not in NAMESPACES for n in namespaces):
        raise policy.PolicyError("P3_NAMESPACE_INVALID")
    paths, notes = [], []
    # LocalObservation first prevents enumeration of a remote/unrecognized root.
    adapters.LocalObservation(root)
    with absolute_dir(Path(root).absolute()) as repo:
        for namespace in sorted(namespaces or NAMESPACES):
            parent, pattern, suffix = NAMESPACES[namespace]
            selected = []
            try:
                with relative_dir(repo, parent) as fd, os.scandir(fd) as entries:
                    for index, entry in enumerate(entries):
                        if index >= MAX_ENUM:
                            selected = []
                            notes.append(namespace + ":P3_ENUMERATION_LIMIT")
                            break
                        if re.fullmatch(pattern, entry.name) and policy.safe_path(entry.name):
                            if suffix and not entry.is_dir(follow_symlinks=False):
                                continue
                            selected.append(parent + "/" + entry.name + suffix)
            except (OSError, policy.PolicyError):
                notes.append(namespace + ":P3_NAMESPACE_UNAVAILABLE")
            paths.extend(selected)
    if len(paths) > adapters.MAX_SELECTED:
        notes.append("P3_SELECTION_TRUNCATED")
    return sorted(paths)[:adapters.MAX_SELECTED], sorted(notes)


def observe(root, *, at, manifests=(), namespaces=(), measure_selected=False):
    policy.instant(at)
    selected, notes = select_metadata(root, namespaces, manifests)
    if selected:
        facts = adapters.observe_selected(root, selected, at)
    else:
        facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": [],
                 "references": [], "capacity": {"physical_host": None, "guest": None, "nas": None},
                 "inventory_complete": False, "operation": {"kind": "routine", "estimated_peak_bytes": None}}
    observations = {}
    if measure_selected:
        # Do not measure unknown, aggregate or restricted qualification/release
        # trees. Their producer authority and content boundary are incomplete.
        eligible = [row for row in facts["artifacts"] if row["record_type"] == "exact"
                    and row["existence"] == "present"
                    and row["producer_id"] == "pocketlab-lite.docs-playwright"]
        with absolute_dir(Path(root).absolute()) as repo:
            for row in eligible:
                relative = row["logical_path"]
                overlaps = any(other is not row and
                               (policy.within(relative.casefold(), other["logical_path"].casefold())
                                or policy.within(other["logical_path"].casefold(), relative.casefold()))
                               for other in eligible)
                item = measure(repo, relative) if not overlaps else {
                    "complete": False, "apparent_bytes": None, "allocated_bytes": None,
                    "fingerprint": None, "entries": 0, "reason": "P3_OVERLAPPING_ROOTS"}
                observations[policy.artifact_id(row)] = item
                # Measurement does not elevate producer containment/ownership.
                if item["complete"]:
                    row["measurement"].update(apparent_bytes=item["apparent_bytes"],
                        allocated_bytes=item["allocated_bytes"], measured_scope="subtree",
                        measurement_status="current", allocation_identity=item["fingerprint"],
                        disjoint=False, reason="P3_DISJOINT_ALLOCATION_UNPROVEN")
    return selected, notes, facts, observations


def inventory(root, *, at, manifests=(), namespaces=(), measure_selected=False):
    selected, notes, facts, measurements = observe(root, at=at, manifests=manifests,
        namespaces=namespaces, measure_selected=measure_selected)
    config = policy.load_json(policy.CONTRACT / "policy.json")
    registry = policy.load_json(policy.CONTRACT / "producer-registry.json")
    report = policy.evaluate(config, registry, facts, at)
    # Unsupported selection paths are not reproduced in evidence.
    selected = [path if any(re.fullmatch(re.escape(parent) + "/" + pattern + re.escape(suffix), path)
                            for parent, pattern, suffix in NAMESPACES.values()) else "unknown/" + policy.digest(path)
                for path in selected]
    result = {"schema_version": "pocketlab-lite.dev-storage-inventory/v1",
            "observation_id": policy.digest([selected, facts, measurements]),
            "observed_at": policy.utc(at), "selected_metadata": selected,
            "scope_notes": notes, "inventory_complete": False,
            "registry_digest": policy.digest(registry), "policy_digest": report["policy_digest"],
            "decision_digest": policy.digest(report), "decision": report,
            "measurements": measurements, "execution_authorization": False}
    policy.validate_schema("p3-inventory", result)
    return result


def explain(inventory_record, artifact_id):
    rows = [row for row in inventory_record["decision"]["decisions"]
            if row["artifact_id"] == artifact_id]
    if len(rows) != 1:
        raise policy.PolicyError("P3_ARTIFACT_NOT_SELECTED")
    row = rows[0]
    return {"artifact": row, "measurement": inventory_record["measurements"].get(artifact_id),
            "operation_supported": False, "execution_authorization": False,
            "admission_reasons": ["P3_PRODUCER_COORDINATION_UNPROVEN",
                                  "P3_REFERENCE_AUTHORITY_INCOMPLETE"],
            "approval_required_for_mutation": True}
