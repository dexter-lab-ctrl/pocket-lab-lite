"""Shared R01 accounting helpers and legacy JSON migration compatibility.

Live P5 accounting is implemented by dev_storage_accounting_sqlite. The
original JSON reducer remains for legacy-format interpretation and regression
fixtures only; its samples cannot be imported as current SQLite evidence.
"""
from __future__ import annotations

from collections import defaultdict
import time
import uuid

import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_pagination as pagination
import dev_storage_inventory as inv
import dev_storage_adapters as adapters

VERSION = "pocketlab-lite.dev-storage-accounting/v1"
MAX_RECORDS = 4096
MAX_BYTES = 2 * 1024 * 1024
CHUNK = 256


def binding(workspace, source, policy_digest, config):
    from dev_storage_summary_authority import _integration_digest
    return p.digest([VERSION, workspace, source, policy_digest, p.digest(config),
                     p.digest(profiles.PROFILES), p.digest(inv.NAMESPACES), _integration_digest()])


def new(binding_id):
    return {"schema_version": VERSION, "binding": binding_id,
            "generation": uuid.uuid4().hex, "scopes": {}, "capacity_exhausted": False,
            "reconcile_after": None}


def records(ledger):
    for name, chunks in ledger["scopes"].items():
        for chunk in chunks:
            for row in chunk:
                yield name, row


def current_scopes(repo, enumeration, hints, at, age, *, deadline=None, unavailable=(), renew=False):
    """Bounded membership/freshness fence, not a nested-content snapshot."""
    result = {}
    for name in sorted(inv.NAMESPACES):
        state = enumeration.get(name)
        if deadline is not None and time.monotonic() >= deadline:
            result[name] = "deferred"
        elif state is None:
            result[name] = "unavailable" if name in unavailable else "not_observed"
        elif (state["revision"] != hints.get(name, {}).get("revision")
              or pagination.scope_stamp(repo, name) != state["stamp"]):
            result[name] = "invalidated"
        elif p.instant(at) < p.instant(state["observed_at"]) or (
                not renew and not p.fresh(state["observed_at"], p.instant(at), age)):
            result[name] = "stale"
        else:
            if renew:
                state["observed_at"] = at
            result[name] = "enumerated" if state["exhausted"] else "partial"
    return result


def artifact(row, scope, run_id, *, exact=False):
    """Only sanitized adapter/P2 fields; never raw producer metadata."""
    m = row["measurement"]
    logical = row["logical_path"]
    if not p.safe_path(logical):
        raise p.PolicyError("P5_ACCOUNTING_PATH_INVALID")
    measured = (row["record_type"] == "exact" and row["existence"] == "present"
                and m["measurement_status"] == "current" and m["disjoint"]
                and m["measured_scope"] in {"exact", "subtree"}
                and type(m["allocated_bytes"]) is int and m["allocated_bytes"] >= 0
                and m["allocation_identity"] is not None)
    relevant = (row["artifact_type"] in p.MANAGED_TYPES
                or row["artifact_type"] == "unknown"
                or (row["producer_id"] == "source-packaging"
                    and logical.endswith("/developer-source.tar.gz")))
    unresolved = (relevant and row["existence"] != "absent"
                  and (row["record_type"] != "exact" or row["existence"] != "present"
                       or row["ownership"] != "verified" or not measured
                       or row["protection"] == "unknown"))
    return {"artifact_id": row["artifact_id"], "path": logical,
            "producer": row["producer_id"], "run": p.digest(row["producer_run_id"]),
            "source": p.digest(row["source_identity"]), "proof": p.digest([
                row["reason_codes"], row["evidence_refs"], row["reference_ids"],
                row["missing_evidence"], row["lifecycle_state"], row["sensitivity"]]),
            "class": row["artifact_type"], "protection": row["protection"],
            "bucket": p.accounting_bucket(row), "existence": row["existence"],
            "relevant": relevant, "unresolved": unresolved, "exact": exact,
            "scope": scope, "run_id": run_id, "observed_at": m["observed_at"],
            "identity": m["allocation_identity"] if measured else None,
            "allocated": m["allocated_bytes"] if measured else None,
            "apparent": m["apparent_bytes"] if measured else None}


def _chunks(rows):
    return [rows[i:i + CHUNK] for i in range(0, len(rows), CHUNK)]


def merge(previous, binding_id, enumeration, decisions, namespaces, run_id, exact_rows):
    """Replace by namespace/path/run; never append a duplicate page.

    Superseded coverage remains explicitly unresolved until observed again.
    An unavailable/missing metadata page cannot prove artifact deletion.
    """
    ledger = previous if previous and previous.get("binding") == binding_id else new(binding_id)
    if ledger.get("schema_version") != VERSION:
        ledger = new(binding_id)
    existing = defaultdict(dict)
    for name, row in records(ledger):
        existing[name][(row["path"].casefold(), row["producer"], row["run"])] = row
    seen = set()
    for row in decisions:
        name = namespaces[row["artifact_id"]]
        if name not in enumeration:
            continue
        replacement = exact_rows.get(row["logical_path"], row)
        item = artifact(replacement, enumeration[name]["generation"], run_id,
                        exact=replacement is not row)
        key = (item["path"].casefold(), item["producer"], item["run"])
        if (name, key) in seen:
            # Conflicting rows from a single observation are not silently
            # replaced by whichever adapter returned last.
            item.update(relevant=True, unresolved=True, identity=None,
                        allocated=None, apparent=None)
        seen.add((name, key))
        existing[name][key] = item
    ordered = {name: _chunks([items[k] for k in sorted(items)])
               for name, items in sorted(existing.items())}
    candidate = {**ledger, "scopes": ordered}
    if sum(len(items) for items in existing.values()) > MAX_RECORDS or len(p.canonical(candidate)) > MAX_BYTES:
        # Preserve previous records and fail closed; never evict a current
        # contribution and assert completeness. Rebuild after owner review.
        return {**ledger, "capacity_exhausted": True}
    return candidate


def reconcile_absent(ledger, enumeration, scopes, root, policy, registry, limit, deadline):
    """Bounded derived-record retirement only after independent absence.

    A vanished metadata record alone does not remove its artifact allocation.
    Reconciliation never opens payloads or unlinks producer files.
    """
    _, namespaces = p.validate_policy(policy, registry)
    pending = []
    for name, row in records(ledger):
        if time.monotonic() >= deadline:
            return ledger
        if (scopes.get(name) == "enumerated"
                and row["scope"] != enumeration[name]["generation"]
                and row["relevant"] and row["existence"] != "absent"):
            pending.append((p.digest([name, row["path"], row["producer"], row["run"]]), name, row))
    if not pending:
        return ledger
    pending.sort(key=lambda item: item[0])
    after = ledger.get("reconcile_after")
    ordered = [item for item in pending if after is None or item[0] > after]
    ordered += [item for item in pending if after is not None and item[0] <= after]
    try:
        obs = adapters.LocalObservation(root)
    except (OSError, p.PolicyError):
        return ledger
    remove = set()
    cursor = after
    for key, name, row in ordered[:limit]:
        if time.monotonic() >= deadline:
            break
        cursor = key
        logical = row["path"]
        if (not p.safe_path(logical) or row["producer"] == "unknown"
                or p.owner_for(logical, namespaces) != row["producer"]):
            continue
        existence, containment = obs.existence(logical)
        if existence == "absent" and containment == "verified":
            remove.add(key)
    retained = defaultdict(list)
    for name, row in records(ledger):
        key = p.digest([name, row["path"], row["producer"], row["run"]])
        if key not in remove:
            retained[name].append(row)
    return {**ledger, "scopes": {name: _chunks(rows) for name, rows in sorted(retained.items())},
            "reconcile_after": cursor}


def conflicts(items):
    """Root/path/ancestor conflicts, in O(n log n), including other buckets.

    Filesystem walkers reject hardlinked descendants and mount crossings;
    top-level identity alone is not evidence for an arbitrary subtree.
    """
    bad = set()
    identities = defaultdict(list)
    paths = defaultdict(list)
    for i, row in enumerate(items):
        if row["existence"] == "absent":
            continue
        paths[row["path"].casefold()].append(i)
        if row["identity"] is not None:
            identities[row["identity"]].append(i)
    for indexes in identities.values():
        if len(indexes) > 1:
            bad.update(indexes)
    # Exact ancestor lookup avoids lexical-prefix ordering pitfalls such as
    # a, a-b, a/child. Paths are bounded by the P2 safe-path contract.
    for path, indexes in paths.items():
        if len(indexes) > 1:
            bad.update(indexes)
        parts = path.split("/")
        for n in range(1, len(parts)):
            parent = "/".join(parts[:n])
            if parent in paths:
                bad.update(indexes)
                bad.update(paths[parent])
    return bad


def project(ledger, enumeration, scopes, run_id, at, age, deadline):
    """Sampled cross-page totals are not asserted as current lower bounds.

    A current managed contribution requires a same-invocation observation.
    This is deliberately conservative until a cross-invocation P4 reference
    and descendant freshness fence exists.
    """
    items = []
    stale_relevant = 0
    for name, row in records(ledger):
        if time.monotonic() >= deadline:
            return unknown(ledger, scopes, "P5_ACCOUNTING_DEADLINE")
        if (scopes.get(name) not in {"enumerated", "partial"}
                or row["scope"] != enumeration[name]["generation"]
                or not p.fresh(row["observed_at"], p.instant(at), age)):
            stale_relevant += int(row["relevant"] and row["existence"] != "absent")
            continue
        items.append(row)
    if time.monotonic() >= deadline:
        return unknown(ledger, scopes, "P5_ACCOUNTING_DEADLINE")
    bad = conflicts(items)
    sampled = {"managed": 0, "protected": 0, "persistent_evidence": 0}
    counts = dict.fromkeys(sampled, 0)
    current = current_count = unresolved = 0
    for i, row in enumerate(items):
        if time.monotonic() >= deadline:
            return unknown(ledger, scopes, "P5_ACCOUNTING_DEADLINE")
        measured = row["allocated"] is not None and i not in bad
        if measured:
            sampled[row["bucket"]] += row["allocated"]
            counts[row["bucket"]] += 1
        if row["relevant"] and row["existence"] != "absent":
            if (row["unresolved"] or i in bad or row["run_id"] != run_id
                    or (row["bucket"] == "managed" and not measured)):
                unresolved += 1
        if measured and row["bucket"] == "managed" and row["run_id"] == run_id:
            current += row["allocated"]
            current_count += 1
    # Only a fully covered, reconciled scope can establish low pressure.
    # Until missing metadata and non-current authority can be independently
    # reconciled, such records remain blockers rather than assumed absent.
    complete = (not ledger["capacity_exhausted"] and not stale_relevant
                and not unresolved and not any(items[i]["relevant"] for i in bad)
                and set(scopes) == set(inv.NAMESPACES)
                and all(s == "enumerated" for s in scopes.values()))
    lower = current if current_count or complete else None
    return {"schema_version": VERSION, "generation": ledger["generation"],
            "coverage": "complete" if complete else "partial" if items else "unknown",
            "complete": complete, "namespace_states": scopes,
            "measured_records": sum(counts.values()), "excluded_records": len(bad),
            "unresolved_records": unresolved + stale_relevant,
            "sampled_managed_bytes": sampled["managed"] if counts["managed"] else None,
            "sampled_protected_bytes": sampled["protected"] if counts["protected"] else None,
            "sampled_evidence_bytes": sampled["persistent_evidence"] if counts["persistent_evidence"] else None,
            "pending_reconciliation": not complete, "reason": (
                "P5_ACCOUNTING_CAPACITY" if ledger["capacity_exhausted"] else
                None if complete else "P5_ACCOUNTING_COVERAGE_INCOMPLETE"),
            "managed_allocated_bytes": current if complete else None,
            "managed_lower_bound": lower}


def unknown(ledger, scopes, reason):
    return {"schema_version": VERSION, "generation": ledger["generation"],
            "coverage": "unknown", "complete": False, "namespace_states": scopes,
            "measured_records": 0, "excluded_records": 0, "unresolved_records": None,
            "sampled_managed_bytes": None, "sampled_protected_bytes": None,
            "sampled_evidence_bytes": None, "pending_reconciliation": True,
            "reason": reason, "managed_allocated_bytes": None, "managed_lower_bound": None}
