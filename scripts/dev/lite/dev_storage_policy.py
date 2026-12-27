#!/usr/bin/env python3
"""P2 pure advisory policy. No producer lifecycle mutation or execution authority."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = ROOT / "contracts/dev-storage"
MAX_INPUT = 4 * 1024 * 1024
MAX_OUTPUT = 8 * 1024 * 1024
EVIDENCE_TYPES = {"routine_report", "failed_diagnostics", "lifecycle_metadata", "promoted_evidence", "security_evidence"}
MANAGED_TYPES = {"regenerable_scratch", "abandoned_scratch", "reusable_cache"}
SIGNAL_REASONS = {
    "active_lease": "ACTIVE_LEASE", "active_process": "ACTIVE_PROCESS",
    "process_identity_uncertain": "PROCESS_IDENTITY_UNCERTAIN",
    "active_process_group": "ACTIVE_PROCESS_GROUP", "shutdown_unresolved": "PROCESS_SHUTDOWN_UNRESOLVED",
    "checkpoint_present": "CHECKPOINT_PRESENT", "recovery_dependency": "RECOVERY_DEPENDENCY",
    "cleanup_unresolved": "CLEANUP_UNRESOLVED", "promoted": "PROMOTED_EVIDENCE",
    "release_reference": "RELEASE_REFERENCE", "operator_pin": "OPERATOR_PIN",
    "audit_hold": "AUDIT_HOLD", "investigation_hold": "INVESTIGATION_HOLD",
    "historical_exposure_hold": "HISTORICAL_EXPOSURE_HOLD", "reference_incomplete": "REFERENCES_INCOMPLETE",
    "destination_unqualified": "DESTINATION_UNQUALIFIED", "manifest_missing": "MANIFEST_MISSING",
    "receipt_missing": "RECEIPT_MISSING", "conflicting_evidence": "CONFLICTING_EVIDENCE",
    "metadata_incomplete": "METADATA_INCOMPLETE", "filesystem_uncertain": "FILESYSTEM_UNCERTAIN",
    "symlink_uncertain": "SYMLINK_UNCERTAIN", "mount_uncertain": "MOUNT_UNCERTAIN",
    "special_file_uncertain": "SPECIAL_FILE_UNCERTAIN",
}
REFERENCE_REASONS = {"consumer": "CONSUMER_REFERENCE_PRESENT", "ownership": "OWNERSHIP_REFERENCE",
                     "release": "RELEASE_REFERENCE", "recovery": "RECOVERY_DEPENDENCY",
                     "promotion": "PROMOTED_EVIDENCE", "pin": "OPERATOR_PIN",
                     "investigation": "INVESTIGATION_HOLD", "audit": "AUDIT_HOLD",
                     "dependency": "CONSUMER_REFERENCE_PRESENT"}


class PolicyError(ValueError):
    """Sanitized policy admission failure."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PolicyError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def bounded_structure(value, depth=0):
    if depth > 20:
        raise PolicyError("INPUT_DEPTH_LIMIT")
    if isinstance(value, dict):
        if len(value) > 512:
            raise PolicyError("INPUT_OBJECT_LIMIT")
        for item in value.values():
            bounded_structure(item, depth + 1)
    elif isinstance(value, list):
        if len(value) > 2048:
            raise PolicyError("INPUT_ARRAY_LIMIT")
        for item in value:
            bounded_structure(item, depth + 1)


def decode(raw):
    try:
        result = json.loads(raw, object_pairs_hook=reject_duplicates,
                            parse_constant=lambda _: (_ for _ in ()).throw(PolicyError("INVALID_JSON_NUMBER")))
        bounded_structure(result)
        return result
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise PolicyError("MALFORMED_JSON") from exc


def load_json(path, limit=MAX_INPUT):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise PolicyError("INPUT_NOT_REGULAR")
    with path.open("rb") as handle:
        from dev_storage_observation import remember
        remember(handle.fileno())
        raw = handle.read(limit + 1)
        remember(handle.fileno())
    if not raw or len(raw) > limit:
        raise PolicyError("INPUT_SIZE_LIMIT")
    return decode(raw)


def validate_schema(name, value):
    schema = load_json(CONTRACT / (name + ".schema.json"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = list(validator.iter_errors(value))
    if errors:
        if os.environ.get("P4_SCHEMA_DIAGNOSTICS") == "1":
            leaves = []

            def append_leaves(error):
                if error.context:
                    for child in error.context:
                        append_leaves(child)
                else:
                    leaves.append(error)

            for error in errors:
                append_leaves(error)
            for error in leaves[:16]:
                location = ".".join(str(item) for item in error.absolute_path)
                print("P4_SCHEMA_DIAGNOSTIC " + json.dumps({
                    "name": name,
                    "path": location,
                    "validator": error.validator,
                    "schema_path": ".".join(str(item) for item in error.absolute_schema_path),
                    "message": error.message[:240],
                    "context": [child.message[:160] for child in error.context[:8]],
                }, sort_keys=True), file=sys.stderr)
        raise PolicyError("SCHEMA_INVALID_" + name.upper().replace("-", "_"))


def instant(value):
    if not isinstance(value, str):
        raise PolicyError("TIMESTAMP_INVALID")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError
        return result.astimezone(timezone.utc)
    except ValueError as exc:
        raise PolicyError("TIMESTAMP_INVALID") from exc


def utc(value):
    return instant(value).isoformat().replace("+00:00", "Z")


def fresh(value, now, seconds):
    return value is not None and 0 <= (now - instant(value)).total_seconds() <= seconds


def safe_path(value):
    return (isinstance(value, str) and len(value) <= 512 and
            not value.startswith("/") and "\\" not in value and ":" not in value and
            all(re.fullmatch(r"[A-Za-z0-9_.@-]{1,128}", p) and p not in {".", ".."}
                for p in value.split("/")) and PurePosixPath(value).as_posix() == value)


def within(path, namespace):
    return path == namespace or path.startswith(namespace + "/")


def validate_registry(registry):
    validate_schema("producer-registry", registry)
    producers, namespaces = {}, {}
    for item in registry["producers"]:
        key = item["producer_id"]
        if key in producers:
            raise PolicyError("DUPLICATE_PRODUCER")
        producers[key] = item
        if len(set(item["schema_versions"])) != len(item["schema_versions"]):
            raise PolicyError("DUPLICATE_PRODUCER_SCHEMA")
        for namespace in item["namespaces"]:
            folded = namespace.casefold()
            if not safe_path(namespace) or folded in namespaces:
                raise PolicyError("AMBIGUOUS_OR_INVALID_NAMESPACE")
            # Hierarchical ownership is explicit: longest canonical namespace
            # wins. Case-only paths, even across a nested claim, are ambiguous.
            for other in namespaces:
                if within(folded, other) or within(other, folded):
                    if namespace != folded or namespaces[other][0] != other:
                        raise PolicyError("AMBIGUOUS_NAMESPACE_CASE")
            namespaces[folded] = (namespace, key)
    if "unknown" not in producers or producers["unknown"]["namespaces"]:
        raise PolicyError("UNKNOWN_PRODUCER_REQUIRED")
    return producers, namespaces


def validate_policy(policy, registry):
    validate_schema("policy", policy)
    producers, namespaces = validate_registry(registry)
    budget = policy["budgets"]
    if not (0 < budget["low_percent"] < budget["high_percent"] <= 100):
        raise PolicyError("WATERMARK_ORDER")
    if not (budget["host_preferred_bytes"] > budget["host_watch_bytes"] >
            budget["host_warning_bytes"] > budget["host_emergency_bytes"]):
        raise PolicyError("HOST_THRESHOLD_ORDER")
    if budget["large_reserve_bytes"] < max(budget["routine_reserve_bytes"], 16 * 1073741824):
        raise PolicyError("LARGE_RESERVE_TOO_SMALL")
    if budget["routine_reserve_bytes"] < 8 * 1073741824:
        raise PolicyError("ROUTINE_RESERVE_TOO_SMALL")
    return producers, namespaces


def owner_for(path, namespaces):
    # Select the longest case-folded namespace first. A noncanonical spelling
    # of a nested namespace must not fall through to its canonical parent.
    # This is lexical recognition only; it does not verify ownership.
    if not safe_path(path):
        return None
    matches = [(len(ns), canonical, owner)
               for ns, (canonical, owner) in namespaces.items()
               if within(path.casefold(), ns)]
    if not matches:
        return None
    _, canonical, owner = max(matches)
    return owner if within(path, canonical) else None


def artifact_id(row):
    return digest([row["producer_id"], row["producer_run_id"], row["logical_path"],
                   row["artifact_type"], row["source_identity"], row["manifest_schema"], row["record_type"]])


def retention_for(row, policy, now):
    anchor = row["retention_anchor"]
    threshold = policy["retention_days"][row["artifact_type"]]
    age = None
    if anchor is not None:
        elapsed = (now - instant(anchor)).total_seconds()
        if elapsed >= 0:
            age = int(elapsed // 86400)
    due = age >= threshold if age is not None and threshold is not None else None
    if row["existence"] == "absent":
        disposition = "absent"
    elif row["artifact_type"] == "successful_managed_scratch":
        disposition = "producer_owned"
    elif threshold is None:
        disposition = "hold"
    elif age is None:
        disposition = "incomplete"
    else:
        disposition = "review_due" if due else "not_due"
    return {"anchor": anchor, "age_days": age, "threshold_days": threshold,
            "review_due": due, "disposition": disposition}


def decide(row, policy, producers, namespaces, refs, now, duplicate_path=False):
    reasons, missing = set(), set()
    pid = row["producer_id"]
    producer = producers.get(pid, producers["unknown"])
    ident = artifact_id(row)
    valid_path = safe_path(row["logical_path"])
    owner = owner_for(row["logical_path"], namespaces) if valid_path else None
    if pid == "unknown" or pid not in producers or row["producer_state"] != "known":
        reasons.add("PRODUCER_UNKNOWN")
    if owner != pid or not valid_path or row["containment"] != "verified":
        reasons.add("PATH_CONTAINMENT_UNCERTAIN")
    if row["artifact_type"] not in producer["artifact_types"]:
        reasons.add("PRODUCER_ARTIFACT_TYPE_UNSUPPORTED")
    if producer["capability"] not in {"supported", "partial"}:
        reasons.add("PRODUCER_METADATA_INCOMPLETE")
    if row["ownership"] != "verified" or not row["source_identity"]:
        reasons.add("OWNERSHIP_UNRESOLVED")
    if row["manifest_schema"] not in producer["schema_versions"]:
        reasons.add("MANIFEST_UNSUPPORTED")
    if not fresh(row["observed_at"], now, policy["evidence_max_age_seconds"]):
        reasons.add("EVIDENCE_STALE")
    if duplicate_path:
        reasons.add("CONFLICTING_ARTIFACT_PATH")
    if row["record_type"] == "aggregate":
        reasons.add("AGGREGATE_NOT_ACTIONABLE")
    if row["existence"] == "unknown":
        reasons.add("EXISTENCE_UNKNOWN")
    for field, code in SIGNAL_REASONS.items():
        if row["signals"][field] is not False:
            reasons.add(code)
            if row["signals"][field] is None:
                missing.add(field)
    if not row["reference_complete"]:
        reasons.add("REFERENCES_INCOMPLETE")
        missing.add("reference_complete")
    if not row["evidence_refs"]:
        reasons.add("METADATA_INCOMPLETE")
        missing.add("evidence_refs")
    for ref in refs:
        reasons.add(REFERENCE_REASONS[ref["reference_type"]])
        if ref["confidence"] != "verified" or not fresh(ref["observed_at"], now, policy["evidence_max_age_seconds"]):
            reasons.add("REFERENCES_INCOMPLETE")
        # Review/expiry never silently retires a hold.
        if ref["review_at"] and instant(ref["review_at"]) <= now:
            reasons.add("REFERENCE_REVIEW_DUE")
    lifecycle = row["lifecycle_state"]
    if lifecycle in {"running", "prepared"}:
        reasons.add("ACTIVE_PRODUCER")
    if lifecycle in {"interrupted", "resumable", "recovery_required", "owner_review_required", "unknown"}:
        reasons.add("LIFECYCLE_" + lifecycle.upper())
    if row["producer_outcome"] in {"blocked", "cancelled", "interrupted", "unknown"}:
        reasons.add("OUTCOME_UNRESOLVED")
    if lifecycle == "completed" and row["producer_outcome"] != "success":
        reasons.add("CONFLICTING_EVIDENCE")
    if lifecycle == "failed" and row["producer_outcome"] != "failure":
        reasons.add("CONFLICTING_EVIDENCE")
    if row["sensitivity"] != "routine":
        reasons.add("SENSITIVITY_UNRESOLVED" if row["sensitivity"] == "unknown" else "SENSITIVE_ARTIFACT")
    # Registry sensitivity cannot be lowered by caller-supplied facts except
    # a producer-supported, explicitly routine scratch classification.
    # A fixed isolated derivative is the only routine exception for these
    # restricted producers. Raw source evidence remains restricted, and this
    # advisory classification never substitutes for exact operation authority.
    from dev_storage_profiles import COMPONENTS
    component = COMPONENTS.get(pid)
    isolated = (component is not None and row["manifest_schema"] == "pocketlab-lite.p4-component-summary/v1"
                and row["artifact_type"] == "regenerable_scratch"
                and re.fullmatch(re.escape(component[1]) + r"/[a-f0-9]{32}/summary\.json", row["logical_path"]) is not None)
    if (producer["sensitivity"] in {"restricted", "unknown"} and not isolated
            or (producer["sensitivity"] == "potentially_sensitive"
                and row["artifact_type"] not in {"successful_managed_scratch", "abandoned_scratch",
                                                  "regenerable_scratch", "reusable_cache"})):
        reasons.add("PRODUCER_RESTRICTED")
    if row["artifact_type"] in {"promoted_evidence", "security_evidence", "historical_archive",
                                "recovery_state", "unmanaged", "unknown", "interrupted"}:
        reasons.add("PROTECTED_ARTIFACT_TYPE")
    if row["storage_tier"] in {"optional_nas", "restricted_archive"}:
        reasons.add("DESTINATION_UNQUALIFIED")
    if row["artifact_type"] == "abandoned_scratch" and lifecycle != "abandoned_with_proof":
        reasons.add("ABANDONMENT_PROOF_REQUIRED")
    if row["storage_tier"] in {"protected_local", "independent_backup"}:
        reasons.add("PROTECTED_STORAGE_TIER")
    retention = retention_for(row, policy, now)
    if retention["disposition"] == "incomplete":
        reasons.add("RETENTION_ANCHOR_UNRESOLVED")
        missing.add("retention_anchor")
    if row["retention_anchor"] is not None and instant(row["retention_anchor"]) > now:
        reasons.add("RETENTION_ANCHOR_UNRESOLVED")
    if row["retention_anchor"] is not None and instant(row["retention_anchor"]) > instant(row["observed_at"]):
        reasons.add("CONFLICTING_EVIDENCE")
    if row["artifact_type"] in MANAGED_TYPES and not row["regeneration_verified"]:
        reasons.add("REGENERATION_UNRESOLVED")
    classification = "protected" if reasons else "retain"
    action = "preserve" if reasons else "no_action"
    tier = "protected_local" if reasons or row["artifact_type"] in EVIDENCE_TYPES else row["storage_tier"]
    if row["storage_tier"] in {"optional_nas", "restricted_archive", "independent_backup"}:
        # Keep the requested placement visible without authorizing fallback.
        tier = row["storage_tier"]
    elif row["artifact_type"] in {"historical_archive", "security_evidence"}:
        tier = "restricted_archive"
    elif row["artifact_type"] in {"promoted_evidence", "recovery_state"}:
        tier = "independent_backup"
    if "PRODUCER_UNKNOWN" in reasons or "OWNERSHIP_UNRESOLVED" in reasons:
        classification, action = "unknown", "investigate_ownership"
    elif any(x in reasons for x in {"RECOVERY_DEPENDENCY", "CHECKPOINT_PRESENT", "LIFECYCLE_RECOVERY_REQUIRED", "LIFECYCLE_RESUMABLE"}):
        action = "investigate_recovery_dependency"
    if row["existence"] == "absent":
        reasons.add("ARTIFACT_ALREADY_ABSENT")
        action = "no_action"
    elif not reasons and retention["review_due"]:
        if row["artifact_type"] in MANAGED_TYPES and lifecycle in {"completed", "abandoned_with_proof"}:
            classification, action = "disposable_candidate", "potential_disposal_review"
        elif row["artifact_type"] in EVIDENCE_TYPES or row["artifact_type"] == "qualification_environment":
            classification, action = "retain", "review"
        else:
            action = "review"
    elif not reasons and row["artifact_type"] == "reusable_cache":
        classification = "reusable_cache"
    if retention["review_due"]:
        reasons.add("RETENTION_REVIEW_DUE")
    if row["artifact_type"] == "successful_managed_scratch":
        reasons.add("PRODUCER_OWNED_CLEANUP")
        if row["existence"] != "absent":
            classification, action = "protected", "preserve"
    return {
        **{k: row[k] for k in ("producer_id", "producer_run_id", "record_type", "artifact_type",
                              "logical_path", "source_identity", "producer_state", "producer_outcome",
                              "lifecycle_state", "original_state", "existence", "ownership", "sensitivity", "measurement")},
        "artifact_id": ident, "producer_owner": producer["owner"], "protection": classification,
        "proposed_storage_tier": tier, "retention": retention, "advisory_action": action,
        "reason_codes": sorted(reasons), "missing_evidence": sorted(missing),
        "evidence_refs": sorted(set(row["evidence_refs"])),
        "reference_ids": sorted(ref["reference_id"] for ref in refs),
        "additional_reclaimable_bytes": 0 if row["existence"] == "absent" else None,
        "operator_approval_required": action != "no_action", "execution_authorization": False,
    }


def accounting_bucket(row):
    """Shared P2 allocation classification; measurement never changes it."""
    return ("persistent_evidence" if row["artifact_type"] in EVIDENCE_TYPES else
            "managed" if row["artifact_type"] in MANAGED_TYPES and row["protection"] not in {"unknown", "protected"}
            and row["proposed_storage_tier"] == "local_working" else "protected")


def accounting(decisions, now, freshness, complete):
    """Only disjoint, current exact allocation is included. Unknown is not zero."""
    buckets = {name: {"measured_bytes": 0, "measured_records": 0, "unmeasured_records": 0}
               for name in ("managed", "protected", "persistent_evidence")}
    present = [d for d in decisions if d["record_type"] == "exact" and d["existence"] != "absent"]
    conflicts = set()
    for i, first in enumerate(present):
        a = first["logical_path"].casefold()
        for second in present[i + 1:]:
            b = second["logical_path"].casefold()
            ai, bi = first["measurement"]["allocation_identity"], second["measurement"]["allocation_identity"]
            if within(a, b) or within(b, a) or (ai is not None and ai == bi):
                conflicts.update((first["artifact_id"], second["artifact_id"]))
    for row in present:
        bucket = accounting_bucket(row)
        out, m = buckets[bucket], row["measurement"]
        if (row["existence"] == "present" and m["measurement_status"] == "current"
                and m["measured_scope"] in {"exact", "subtree"} and m["allocated_bytes"] is not None
                and m["disjoint"] and m["allocation_identity"] is not None
                and fresh(m["observed_at"], now, freshness) and row["artifact_id"] not in conflicts):
            out["measured_bytes"] += m["allocated_bytes"]
            out["measured_records"] += 1
        else:
            out["unmeasured_records"] += 1
    complete = complete and not any(d["record_type"] == "aggregate" for d in decisions)
    for bucket in buckets.values():
        bucket["complete"] = complete and bucket["unmeasured_records"] == 0
        bucket["allocated_bytes"] = bucket["measured_bytes"] if bucket["complete"] else None
    return buckets


def assess_budget(policy, facts, decisions, now):
    b, age = policy["budgets"], policy["evidence_max_age_seconds"]
    result = accounting(decisions, now, age, facts["inventory_complete"])
    managed = result["managed"]
    used = managed["allocated_bytes"]
    percent = used * 100 // b["managed_bytes"] if used is not None else None
    managed.update({"budget_bytes": b["managed_bytes"], "percent_floor": percent,
                    "remaining_bytes": max(0, b["managed_bytes"] - used) if used is not None else None,
                    "pressure": ("unknown" if used is None else "high" if used * 100 >= b["managed_bytes"] * b["high_percent"]
                                 else "low" if used * 100 <= b["managed_bytes"] * b["low_percent"] else "between")})
    peak = facts["operation"]["estimated_peak_bytes"]
    reserve = b["large_reserve_bytes"] if facts["operation"]["kind"] == "large" else b["routine_reserve_bytes"]
    required = max(reserve, peak) if peak is not None else None
    for name in ("physical_host", "guest", "nas"):
        observation = facts["capacity"][name]
        value = None
        if (observation and observation["measurement_status"] == "current"
                and observation["confidence"] == "verified" and fresh(observation["observed_at"], now, age)):
            value = observation["free_bytes"]
        pressure = "unknown"
        if value is not None:
            if name == "physical_host":
                pressure = ("healthy" if value >= b["host_preferred_bytes"] else "watch" if value >= b["host_watch_bytes"]
                            else "warning" if value >= b["host_warning_bytes"] else "high" if value >= b["host_emergency_bytes"] else "critical")
            elif name == "guest":
                pressure = "healthy" if value >= b["guest_reserve_bytes"] else "high"
            elif b["nas_reserve_bytes"] is not None:
                pressure = "healthy" if value >= b["nas_reserve_bytes"] else "high"
        floor = b["host_emergency_bytes"] if name == "physical_host" else b["guest_reserve_bytes"] if name == "guest" else b["nas_reserve_bytes"]
        inode = None
        if value is not None and observation["inode_total"] and observation["inode_free"] is not None:
            if observation["inode_free"] <= observation["inode_total"]:
                inode = observation["inode_free"] * 100 // observation["inode_total"]
        result[name] = {"free_bytes": value, "pressure": pressure, "observation": observation,
                        "headroom_after_operation_bytes": value - floor - required if None not in (value, floor, required) else None,
                        "inode_free_percent_floor": inode,
                        "inode_pressure": "unknown" if inode is None else "high" if inode < b["inode_min_free_percent"] else "healthy"}
    result["nas"].update({"capability": policy["nas_capability"], "observed_capability": facts.get("nas_observation_state", "unvalidated"),
                          "budget_bytes": b["nas_budget_bytes"], "fallback_allowed": False})
    result["operation"] = {"estimated_peak_bytes": peak, "minimum_reserve_bytes": reserve,
                           "required_bytes": required, "reserve_accounting": "max(reserve, peak), not sum",
                           "assessment": "incomplete" if required is None or any(result[n]["headroom_after_operation_bytes"] is None for n in ("physical_host","guest"))
                           else "review_pressure" if any(result[n]["headroom_after_operation_bytes"] < 0 or result[n]["inode_pressure"] == "high" for n in ("physical_host","guest"))
                           else "headroom_observed_not_authorized"}
    result["execution_authorization"] = False
    return result


def evaluate(policy, registry, facts, evaluation_at):
    producers, namespaces = validate_policy(policy, registry)
    bounded_structure(facts)
    validate_schema("facts", facts)
    now = instant(evaluation_at)
    ids = {}
    paths = {}
    for row in facts["artifacts"]:
        ident = artifact_id(row)
        if ident in ids:
            raise PolicyError("DUPLICATE_ARTIFACT_ID")
        if not safe_path(row["logical_path"]):
            raise PolicyError("ARTIFACT_PATH_INVALID")
        m = row["measurement"]
        for field in ("artifact_count", "run_count", "apparent_bytes", "allocated_bytes"):
            if m[field] is not None and type(m[field]) is not int:
                raise PolicyError("MEASUREMENT_INTEGER_REQUIRED")
        if row["record_type"] == "exact" and m["artifact_count"] != 1:
            raise PolicyError("EXACT_ARTIFACT_COUNT_INVALID")
        if m["measurement_status"] in {"unmeasured", "not_applicable"} and (m["allocated_bytes"] is not None or m["apparent_bytes"] is not None):
            raise PolicyError("UNMEASURED_BYTES_INVALID")
        ids[ident] = row
        paths.setdefault(row["logical_path"].casefold(), []).append(ident)
    reference_ids = set()
    references = {ident: [] for ident in ids}
    for ref in facts["references"]:
        if ref["reference_id"] in reference_ids or ref["target_id"] not in ids:
            raise PolicyError("DUPLICATE_OR_UNRESOLVED_REFERENCE")
        reference_ids.add(ref["reference_id"])
        references[ref["target_id"]].append(ref)
    decisions = [decide(row, policy, producers, namespaces, references[ident], now,
                        len(paths[row["logical_path"].casefold()]) > 1)
                 for ident, row in sorted(ids.items())]
    at = utc(evaluation_at)
    policy_hash = digest({"policy": policy, "registry": registry})
    ordered_facts = {**facts, "artifacts": [ids[k] for k in sorted(ids)],
                     "references": sorted(facts["references"], key=lambda ref: ref["reference_id"])}
    report = {"schema_version": "pocketlab-lite.dev-storage-decision/v1", "policy_version": policy["schema_version"],
              "policy_digest": policy_hash, "evaluation_id": digest([policy_hash, at, ordered_facts]),
              "evaluation_at": at, "mode": "report-only", "execution_authorization": False,
              "decisions": decisions, "budget": assess_budget(policy, facts, decisions, now)}
    validate_schema("decision", report)
    if len(canonical(report)) > MAX_OUTPUT:
        raise PolicyError("OUTPUT_SIZE_LIMIT")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "evaluate", "explain", "observe"))
    parser.add_argument("--policy", type=Path, default=CONTRACT / "policy.json")
    parser.add_argument("--facts", type=Path)
    parser.add_argument("--manifest", action="append", default=[], help="Explicit repo-relative producer metadata path (observe only)")
    parser.add_argument("--at", help="Explicit timezone-aware evaluation timestamp")
    parser.add_argument("--artifact-id")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("json", "rich", "text"))
    formats.add_argument("--json", action="store_const", dest="format", const="json")
    parser.add_argument("--interactive", action="store_true")
    import sys as _sys
    selected = list(_sys.argv[1:] if argv is None else argv)
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        selected, task = task_args(selected, selection=None)
    args = parser.parse_args(selected)
    args.storage_task = task
    view = None
    if getattr(args, "format", None) != "json" and (task or getattr(args, "format", None)
                                                    or getattr(args, "interactive", False)):
        from storage_terminal import select
        view = select(args, review=True)
    args.format = args.format or "json"
    try:
        policy = load_json(args.policy)
        registry = load_json(CONTRACT / "producer-registry.json")
        validate_policy(policy, registry)
        if args.command == "validate":
            report = {"status": "configuration_valid", "policy_digest": digest({"policy": policy, "registry": registry}),
                      "execution_authorization": False}
        elif args.command == "observe":
            from dev_storage_adapters import observe_selected
            if not args.manifest or args.facts or not args.at:
                raise PolicyError("MANIFESTS_AND_EVALUATION_TIME_REQUIRED")
            report = evaluate(policy, registry, observe_selected(ROOT, args.manifest, args.at), args.at)
        else:
            if args.manifest or not args.facts or not args.at:
                raise PolicyError("FACTS_AND_EVALUATION_TIME_REQUIRED")
            report = evaluate(policy, registry, load_json(args.facts), args.at)
            if args.command == "explain":
                if not args.artifact_id:
                    raise PolicyError("ARTIFACT_ID_REQUIRED")
                selected = [d for d in report["decisions"] if d["artifact_id"] == args.artifact_id]
                if not selected:
                    raise PolicyError("ARTIFACT_ID_UNKNOWN")
                report = {**report, "decisions": selected}
        if view:
            view.show("Policy / " + args.command, report)
        elif args.format == "json" or args.command == "validate":
            print(json.dumps(report, sort_keys=True, indent=2))
        else:
            print("REPORT ONLY — execution_authorization=false")
            for row in report["decisions"]:
                print(row["artifact_id"], row["protection"], row["advisory_action"], ", ".join(row["reason_codes"]))
            print("Physical pressure:", report["budget"]["physical_host"]["pressure"],
                  "| guest:", report["budget"]["guest"]["pressure"], "| NAS:", report["budget"]["nas"]["capability"])
    except (PolicyError, OSError, TypeError, KeyError, ValueError) as exc:
        if view:
            view.show("Policy / " + args.command, {"status": "blocked",
                "reason_codes": [str(exc) if isinstance(exc, PolicyError) else type(exc).__name__]})
        parser.exit(2, "ERROR storage policy: " + (str(exc) if isinstance(exc, PolicyError) else type(exc).__name__) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
