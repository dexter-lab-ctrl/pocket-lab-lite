"""P5 bounded developer-only maintenance. P3/P4 remain effect and trust owners."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, nullcontext
from pathlib import Path
import os
import re
import stat
import sys
import time
import uuid

import dev_storage_adapters as adapters
import dev_storage_accounting as accounting
import dev_storage_capacity as capacity
import dev_storage_inventory as inv
import dev_storage_pagination as pagination
import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_pressure as pressure
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_execution import Manager
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private, stat_key
from dev_storage_planning import now_utc, admit_plan
from dev_storage_qualification_authority import current as qualification_context
from dev_storage_qualification_preflight import git
from dev_storage_receipts import atomic_record, exists, lock, open_store, reason, record

DOMAIN = ".pocketlab-dev/storage-p5"
LATEST = "latest.json"
OVERRIDE = "local.json"
LIMIT = 4 * 1024**2
MODES = ("observe", "assisted", "automatic")
VERSION = "pocketlab-lite.dev-storage-maintenance/v1"
RESULT = "pocketlab-lite.dev-storage-maintenance-result/v1"
NAMES = tuple(sorted(inv.NAMESPACES))
# Only fixed existing P4 derivatives; never infer authority from a path.
PLAN_CLASSES = {
    "docs-summaries": ("pocketlab-lite.docs-playwright", "deterministic-completion-summary", "/summary.json"),
    "browser-summaries": ("browser-tests", "deterministic-completion-summary", "/summary.json"),
    "docs-report-trees": ("pocketlab-lite.docs-playwright", "sanitized-test-report-tree", "/report"),
    "browser-report-trees": ("browser-tests", "sanitized-test-report-tree", "/report"),
    "validation-summaries": ("security-assurance", profiles.COMPONENTS["security-assurance"][0], "/summary.json"),
}
ENHANCED = {"controller-summaries", "runtime-summaries", "cache-generations"}
PROTECTION_OVERRIDES = {
    "OWNERSHIP_UNRESOLVED", "REFERENCES_INCOMPLETE", "PROCESS_IDENTITY_UNCERTAIN",
    "REGENERATION_UNRESOLVED", "RETENTION_REVIEW_DUE",
}


def load_defaults():
    config = p.load_json(p.CONTRACT / "p5-maintenance.json")
    p.validate_schema("p5-maintenance", config)
    if config["paused"] or config["schedule_enabled"]:
        raise p.PolicyError("P5_UNSAFE_COMMITTED_DEFAULT")
    return config


def policy_context():
    policy = p.load_json(p.CONTRACT / "policy.json")
    registry = p.load_json(p.CONTRACT / "producer-registry.json")
    p.validate_policy(policy, registry)
    return policy, registry, p.digest({"policy": policy, "registry": registry})


def read_config(fd, workspace, policy_digest):
    defaults = load_defaults()
    if fd is None or not exists(fd, OVERRIDE):
        return defaults
    envelope = record(fd, OVERRIDE, limit=16384)
    if (set(envelope) != {"schema_version", "workspace", "policy_digest", "config"}
            or envelope["schema_version"] != VERSION
            or envelope["workspace"] != workspace
            or envelope["policy_digest"] != policy_digest):
        raise p.PolicyError("P5_CONFIG_BINDING_INVALID")
    config = envelope["config"]
    p.validate_schema("p5-maintenance", config)
    if any(config[k] > defaults[k] for k in ("metadata_limit", "plan_limit", "observation_seconds")):
        raise p.PolicyError("P5_CONFIG_LIMIT_ESCALATION")
    return config


def replace_record(fd, name, value, *, limit=LIMIT):
    """Replace only our private bounded convenience slot under its directory lease."""
    if exists(fd, name):
        record(fd, name, limit=limit)  # reject links, wrong ownership, invalid or oversized records
    temporary = ".next-" + name
    if exists(fd, temporary):
        raise p.PolicyError("P5_PUBLICATION_UNCERTAIN")
    atomic_record(fd, temporary, value, limit=limit)
    os.replace(temporary, name, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


def _derived_temp(fd, name):
    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) & 0o077 or info.st_nlink != 1):
        raise p.PolicyError("P5_PUBLICATION_UNCERTAIN")
    return info


def publish_latest(fd, value):
    """Recover only our exact derived temporary slot; preserve other evidence.

    The caller holds the exclusive P5 directory lease. An interrupted write
    leaves the previous latest.json intact. A subsequent writer may replace
    its own private convenience temporary file, never a producer artifact.
    """
    if exists(fd, LATEST):
        record(fd, LATEST, limit=LIMIT)
    raw = p.canonical(value) + b"\n"
    if len(raw) > LIMIT:
        raise p.PolicyError("P5_ACCOUNTING_CAPACITY")
    temp = ".next-" + LATEST
    if exists(fd, temp):
        before = _derived_temp(fd, temp)
        if stat_key(before) != stat_key(_derived_temp(fd, temp)):
            raise p.PolicyError("P5_PUBLICATION_UNCERTAIN")
        os.unlink(temp, dir_fd=fd)
        os.fsync(fd)
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=fd)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    _derived_temp(fd, temp)
    os.replace(temp, LATEST, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


@contextmanager
def domain(root, *, create=False, shared=False):
    adapters.LocalObservation(root)
    with absolute_dir(root) as repo:
        workspace = workspace_identity(root, repo)
        if create:
            reject_tracked(Path(root) / DOMAIN)
        # Only catch missing domain at entry; a missing member inside the caller
        # must not be mistaken for an absent maintenance namespace.
        from contextlib import ExitStack
        with ExitStack() as stack:
            try:
                fd = stack.enter_context(relative_dir(repo, DOMAIN, create=create))
            except FileNotFoundError:
                if create:
                    raise
                yield repo, None, workspace
                return
            require_private(fd)
            stack.enter_context(lock(fd, shared=shared))
            # The namespace is intentionally bounded. Leave unexpected entries
            # and incomplete publication files untouched; do not adopt them.
            with os.scandir(fd) as entries:
                for entry in entries:
                    if entry.name == ".next-" + LATEST:
                        _derived_temp(fd, entry.name)
                        continue
                    if entry.name not in {LATEST, OVERRIDE, "dirty", "admission"}:
                        raise p.PolicyError("P5_PUBLICATION_UNCERTAIN")
                    if entry.name in {"dirty", "admission"}:
                        if not entry.is_dir(follow_symlinks=False):
                            raise p.PolicyError("P5_NAMESPACE_INVALID")
                    elif not entry.is_file(follow_symlinks=False):
                        raise p.PolicyError("P5_NAMESPACE_INVALID")
            yield repo, fd, workspace


def read_latest(fd, workspace, policy_digest):
    if fd is None or not exists(fd, LATEST):
        return None
    value = record(fd, LATEST, "p5-maintenance-state", limit=LIMIT)
    if (value["schema_version"] != VERSION or set(value) - {"enumeration", "allocation_ledger"} != {"schema_version", "workspace", "policy_digest", "summary", "cursor", "pressure_memory",
                       "extended_at", "dirty_seen", "plans", "last_scheduled_at", "cursor_revision"}
            or value["workspace"] != workspace):
        raise p.PolicyError("P5_STATE_BINDING_INVALID")
    if value["summary"].get("workspace") != workspace or value["summary"].get("policy_digest") != value["policy_digest"]:
        raise p.PolicyError("P5_RESULT_BINDING_INVALID")
    if value["policy_digest"] != policy_digest:
        return None  # old evidence is non-authoritative; never reuse its cursor or pressure
    p.validate_schema("p5-maintenance-result", value["summary"])
    cursor = value["cursor"]
    if (not isinstance(cursor, list) or len(cursor) != 2 or cursor[0] not in NAMES
            or (cursor[1] is not None and not p.safe_path(cursor[1]))):
        raise p.PolicyError("P5_CURSOR_INVALID")
    if not set(value.get("enumeration", {})) <= set(NAMES):
        raise p.PolicyError("P5_CURSOR_INVALID")
    ledger = value.get("allocation_ledger")
    if ledger is not None and (not set(ledger["scopes"]) <= set(NAMES)
            or sum(1 for _ in accounting.records(ledger)) > accounting.MAX_RECORDS
            or len(p.canonical(ledger)) > accounting.MAX_BYTES
            or any(not p.safe_path(row["path"]) for _, row in accounting.records(ledger))):
        raise p.PolicyError("P5_ACCOUNTING_CAPACITY")
    projection = value["summary"].get("accounting")
    if ledger is not None and (projection is None
            or projection["generation"] != ledger["generation"]
            or set(projection["namespace_states"]) != set(NAMES)
            or projection["complete"] != (projection["coverage"] == "complete")
            or (projection["complete"] and (value["summary"].get("managed_allocated_bytes") is None
                 or value["summary"]["managed_allocated_bytes"] != value["summary"]["managed_observed_bytes"]))
            or (not projection["complete"] and (value["summary"].get("managed_allocated_bytes") is not None
                 or value["summary"]["managed_pressure"] in {"low", "between"}))):
        raise p.PolicyError("P5_ACCOUNTING_RESULT_BINDING_INVALID")
    if not isinstance(value["dirty_seen"], dict) or not set(value["dirty_seen"]) <= set(NAMES):
        raise p.PolicyError("P5_STATE_BINDING_INVALID")
    if not isinstance(value["plans"], list) or len(value["plans"]) > 10:
        raise p.PolicyError("P5_STATE_BINDING_INVALID")
    expected = {row["plan_id"]: row for row in value["summary"]["candidates"] if row["plan_id"]}
    if len(expected) != len(value["plans"]):
        raise p.PolicyError("P5_PLAN_BINDING_INVALID")
    for plan in value["plans"]:
        admit_plan(plan)
        row = expected.pop(plan["plan_id"], None)
        if (row is None or plan["policy_digest"] != policy_digest
                or row["producer_id"] != plan["producer_id"]
                or row["run_identity"] != p.digest(plan["producer_run_id"])
                or row["profile"] != plan["details"]["profile"]
                or plan["action"] != "archive" or plan["destination"]["provider"] != "local"):
            raise p.PolicyError("P5_PLAN_BINDING_INVALID")
    if expected:
        raise p.PolicyError("P5_PLAN_BINDING_INVALID")
    counts = {}
    for row in value["summary"]["candidates"]:
        disposition = row["disposition"]
        counts[disposition] = counts.get(disposition, 0) + 1
        if (row["plan_id"] is not None) != (disposition == "pending_approval"):
            raise p.PolicyError("P5_PLAN_BINDING_INVALID")
    if counts != value["summary"]["counts"]:
        raise p.PolicyError("P5_RESULT_BINDING_INVALID")
    return value


def hysteresis(used, budget, previous=None):
    """Unknown never clears high pressure. Exact integer watermarks."""
    if type(used) is not int or used < 0:
        return "unknown"
    if used * 100 >= budget["managed_bytes"] * budget["high_percent"]:
        return "high"
    if used * 100 <= budget["managed_bytes"] * budget["low_percent"]:
        return "low"
    return "high" if previous == "high" else "between"


def pressure_memory(previous, now, policy, used):
    prior = previous or {}
    old = prior.get("pressure_memory")
    remembered = None
    if isinstance(old, dict) and old.get("state") in {"low", "high", "between"}:
        if p.fresh(old.get("observed_at"), p.instant(now), policy["evidence_max_age_seconds"]):
            remembered = old["state"]
    result = hysteresis(used, policy["budgets"], remembered)
    return result, (old if result == "unknown" and remembered else
                    None if result == "unknown" else {"state": result, "observed_at": now})


def safe_capacity(raw, policy, at):
    """Project separate dimensions; never expose the Windows drive or raw paths."""
    b = policy["budgets"]
    out = {"platform": raw["platform"], "physical_host_status": raw["physical_host_status"]}
    for name in ("source", "guest", "physical_host", "destination"):
        row = raw.get(name)
        valid = (row is not None and row.get("measurement_status") == "current"
                 and row.get("confidence") == "verified"
                 and p.fresh(row.get("observed_at"), p.instant(at), policy["evidence_max_age_seconds"]))
        free = row.get("free_bytes") if valid else None
        if type(free) is not int or free < 0:
            free = None
        inode = None
        if valid and type(row.get("inode_total")) is int and type(row.get("inode_free")) is int:
            if 0 <= row["inode_free"] <= row["inode_total"] and row["inode_total"] > 0:
                inode = row["inode_free"] * 100 // row["inode_total"]
        band = "unknown"
        if free is not None:
            if name == "physical_host":
                band = ("normal" if free >= b["host_preferred_bytes"] else
                        "watch" if free >= b["host_watch_bytes"] else
                        "warning" if free >= b["host_warning_bytes"] else
                        "high" if free >= b["host_emergency_bytes"] else "critical")
            else:
                floor = b["guest_reserve_bytes"] if name == "guest" else b["routine_reserve_bytes"]
                band = "normal" if free >= floor else "high"
        elif name == "physical_host" and raw["physical_host_status"] == "not_applicable":
            band = "not_applicable"
        elif name == "guest" and raw["platform"] == "linux":
            band = "not_applicable"
        inode_pressure = "unknown" if inode is None else ("high" if inode < b["inode_min_free_percent"] else "normal")
        if band == "not_applicable":
            inode_pressure = "not_applicable"
        out[name] = {"free_bytes": free, "inode_free_percent_floor": inode, "pressure": band,
                     "inode_pressure": inode_pressure}
    out["nas"] = {"free_bytes": None, "pressure": "disabled", "inode_free_percent_floor": None,
                  "inode_pressure": "disabled"}
    return out


def metadata_page(repo, namespace, after, limit, deadline):
    """Enumerate a bounded producer index, not the producer payload trees."""
    parent, pattern, suffix = inv.NAMESPACES[namespace]
    found = []
    try:
        with relative_dir(repo, parent) as fd, os.scandir(fd) as entries:
            for index, entry in enumerate(entries):
                if index >= inv.MAX_ENUM or time.monotonic() >= deadline:
                    return [], False, "P5_ENUMERATION_INCOMPLETE"
                if (re.fullmatch(pattern, entry.name) and p.safe_path(entry.name)
                        and (not suffix or entry.is_dir(follow_symlinks=False))):
                    if after is None or entry.name > after:
                        found.append(entry.name)
    except FileNotFoundError:
        return [], True, None
    except (OSError, p.PolicyError):
        return [], False, "P5_NAMESPACE_UNAVAILABLE"
    found.sort()
    return [(name, parent + "/" + name + suffix) for name in found[:limit]], len(found) <= limit, None


def read_dirty(fd, workspace):
    if fd is None:
        return {}
    try:
        with relative_dir(fd, "dirty", private=True) as dirty, lock(dirty, shared=True):
            if not exists(dirty, "hints.json"):
                return {}
            body = record(dirty, "hints.json", "p5-maintenance-dirty", limit=16384)
            if body.get("workspace") != workspace or body.get("schema_version") != VERSION or set(body) != {"schema_version", "workspace", "hints"}:
                raise p.PolicyError("P5_DIRTY_BINDING_INVALID")
            hints = body["hints"]
            if not isinstance(hints, dict) or not set(hints) <= set(NAMES):
                raise p.PolicyError("P5_DIRTY_BINDING_INVALID")
            for hint in hints.values():
                if (set(hint) != {"revision", "first_at", "last_at"}
                        or not re.fullmatch(r"[a-f0-9]{32}", hint["revision"])):
                    raise p.PolicyError("P5_DIRTY_BINDING_INVALID")
                p.instant(hint["first_at"])
                p.instant(hint["last_at"])
            return hints
    except FileNotFoundError:
        return {}


def notify(root, namespace):
    """Best-effort producer metadata signal; never starts maintenance.

    No main P5 lock is acquired here. Producer lock ordering is unchanged.
    A missing hint never proves completeness; periodic observation still runs.
    """
    if namespace not in NAMES:
        raise p.PolicyError("P5_NAMESPACE_INVALID")
    try:
        with absolute_dir(root) as repo, relative_dir(repo, DOMAIN) as fd:
            require_private(fd)
            workspace = workspace_identity(root, repo)
            with relative_dir(fd, "dirty", private=True) as dirty, lock(dirty, timeout=0):
                body = record(dirty, "hints.json", "p5-maintenance-dirty", limit=16384) if exists(dirty, "hints.json") else {"schema_version": VERSION, "workspace": workspace, "hints": {}}
                if body.get("workspace") != workspace or body.get("schema_version") != VERSION or set(body) != {"schema_version", "workspace", "hints"}:
                    return False
                old = body["hints"].get(namespace)
                at = now_utc()
                first = old["first_at"] if old and p.fresh(old["last_at"], p.instant(at), 60) else at
                body["hints"][namespace] = {"revision": uuid.uuid4().hex, "first_at": first, "last_at": at}
                p.validate_schema("p5-maintenance-dirty", body)
                replace_record(dirty, "hints.json", body, limit=16384)
                return True
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError):
        return False


def rank(row):
    m = row["measurement"]
    size = m["allocated_bytes"] if m["measurement_status"] == "current" and m["disjoint"] else None
    age = row["retention"]["age_days"]
    threshold = row["retention"]["threshold_days"]
    overdue = age - threshold if age is not None and threshold is not None else -1
    return (0 if row["artifact_type"] in p.MANAGED_TYPES else 1,
            -overdue, size is None, -(size or 0), row["artifact_id"])


def candidate(row, namespace, raw=None, *, package_review=False):
    if row["record_type"] != "exact" or row["existence"] != "present":
        return "protected", None
    if namespace in ENHANCED:
        return "deferred_enhanced", None
    spec = PLAN_CLASSES.get(namespace)
    if (namespace == "developer-packages" and package_review
            and row["producer_id"] == "source-packaging"
            and row["producer_outcome"] == "success"
            and row["logical_path"].endswith("/developer-source.tar.gz")):
        # Metadata presence only requests P4's independent classification,
        # activation, dependency and retention checks; no historical adoption.
        return "exact_review_required", profiles.PACKAGE_CLASS
    # P2 deliberately projects these fixed derivatives as partially owned.
    # Unknown signals may be re-observed by exact P4 authority for a proposal,
    # but explicit holds, active state and unknown containment cannot be waived.
    unknown = {p.SIGNAL_REASONS[k] for k, v in (raw or {}).get("signals", {}).items() if v is None}
    explicit = {k for k, v in (raw or {}).get("signals", {}).items() if v is True}
    if (spec and raw and raw["containment"] in {"verified", "uncertain"}
            and explicit <= {"reference_incomplete", "process_identity_uncertain"}
            and row["producer_id"] == spec[0] and row["logical_path"].endswith(spec[2])
            and row["artifact_type"] == "regenerable_scratch"
            and row["lifecycle_state"] == "completed" and row["sensitivity"] == "routine"
            and row["retention"]["review_due"] is True
            and set(row["reason_codes"]) <= PROTECTION_OVERRIDES | unknown | {"PROTECTED_STORAGE_TIER", "PATH_CONTAINMENT_UNCERTAIN"}):
        # This is a request for exact authority re-evaluation, not a P2
        # override. Manager.plan must independently prove the entire contract.
        return "exact_review_required", spec[1]
    if row["protection"] in {"unknown", "protected"}:
        return "protected", None
    if row["retention"]["review_due"] is True:
        return "review_eligible", None
    return "retain", None


def fence(root):
    try:
        with open_store(root) as store, lock(store.domain, shared=True):
            store.require_clear()
        return None
    except FileNotFoundError:
        return "P5_AUTHORITY_DOMAIN_UNAVAILABLE"
    except p.PolicyError as exc:
        return reason(exc)


def exact_plan(root, row, artifact_class, archive_root):
    if qualification_context() is not None:
        raise p.PolicyError("P5_TEST_AUTHORITY_FORBIDDEN")
    if not archive_root:
        raise p.PolicyError("P5_LOCAL_ARCHIVE_NOT_CONFIGURED")
    # Use P3's code-owned authority, not the partial inventory identity.
    manager = Manager(root, archive_root=Path(archive_root), provider="local",
                      producer_id=row["producer_id"], artifact_class=artifact_class)
    at = now_utc()
    plan, resource, exact_decision = manager.review_plan(row["producer_run_id"], "archive", at=at)
    if (plan.get("producer_id") != row["producer_id"] or plan.get("producer_run_id") != row["producer_run_id"]
            or plan.get("logical_path") != row["logical_path"]):
        raise p.PolicyError("P5_EXACT_SELECTION_CHANGED")
    if (exact_decision["producer_id"] != row["producer_id"]
            or exact_decision["producer_run_id"] != row["producer_run_id"]
            or exact_decision["logical_path"] != row["logical_path"]
            or exact_decision["measurement"]["allocation_identity"] != plan["details"]["source_root"]):
        raise p.PolicyError("P5_EXACT_ACCOUNTING_BINDING_CHANGED")
    if plan["reasons"]:
        return None, plan["reasons"], None
    checked = manager.preview(plan, digest=plan["plan_id"])
    if checked["status"] != "review_only":
        return None, checked.get("reason_codes", ["P5_PLAN_NOT_ADMITTED"]), None
    capacity.admit(resource, at=now_utc())
    # Capacity observations do not grant authority. P3 rechecks at actual apply.
    return plan, [], exact_decision


def observe(root, repo, config, previous, hints, policy, registry, at, *, deadline, workspace):
    cursor = tuple(previous["cursor"]) if previous else (NAMES[0], None)
    enumeration = dict((previous or {}).get("enumeration", {}))
    seen = dict(previous["dirty_seen"]) if previous else {}
    extended_at = previous["extended_at"] if previous else None
    extended = not extended_at or not p.fresh(extended_at, p.instant(at), config["weekly_seconds"])
    max_names = len(NAMES) if extended else 4
    notes, rows, namespaces, measurements, reviewed_packages = [], [], {}, [], set()
    # Start at the durable cursor for fairness. Coalesced dirty hints occupy
    # spare namespace slots, never replace the forward cursor.
    index = NAMES.index(cursor[0])
    forward_order = [NAMES[(index + i) % len(NAMES)] for i in range(max_names)]
    order = list(forward_order)
    dirty_order = [n for n in NAMES if n in hints and seen.get(n) != hints[n]["revision"]
                   and (p.instant(at) - p.instant(hints[n]["first_at"])).total_seconds() >= config["dirty_coalesce_seconds"]]
    measurement_attempts = 0
    if not extended:
        order += [n for n in dirty_order if n not in order][:2]
    next_cursor = (cursor[0], None)
    next_revision = None
    for name in order:
        if time.monotonic() >= deadline or len(rows) >= config["metadata_limit"]:
            break
        revision = hints.get(name, {}).get("revision")
        page, state, end, eof, note = pagination.batch(
            repo, name, enumeration.get(name), revision, at,
            policy["evidence_max_age_seconds"], adapters.MAX_SELECTED, deadline)
        # Advance the round-robin pointer even if a namespace is large or
        # unavailable. Each namespace has its own durable continuation.
        if name in forward_order:
            next_cursor = (NAMES[(NAMES.index(name) + 1) % len(NAMES)], None)
        if note:
            notes.append(name + ":" + note)
            enumeration.pop(name, None)
            seen.pop(name, None)
            continue
        row_start, measurement_start = len(rows), len(measurements)
        last = state["cursor"]
        consumed = True
        for member, relative in page:
            if time.monotonic() >= deadline:
                consumed = False
                break
            facts = adapters.observe_selected(root, [relative], at)
            new_rows = facts["artifacts"]
            eligible_count = sum(name in pressure.OWNER_SCHEMAS
                and row["artifact_type"] == "regenerable_scratch"
                and row["existence"] == "present" for row in new_rows)
            if (measurement_attempts + eligible_count > config["plan_limit"]
                    or time.monotonic() >= deadline):
                notes.append(name + ":P5_MEASUREMENT_BUDGET")
                consumed = False
                break
            if len(rows) + len(new_rows) > config["metadata_limit"]:
                # A smaller local limit may not fit a multi-row producer.
                # Report rather than silently discard some of its observations.
                notes.append(name + ":P5_METADATA_LIMIT")
                consumed = False
                break
            for row in new_rows:
                ident = p.artifact_id(row)
                if ident in namespaces:
                    raise p.PolicyError("P5_DUPLICATE_ARTIFACT")
                namespaces[ident] = name
                if (name in pressure.OWNER_SCHEMAS and row["artifact_type"] == "regenerable_scratch"
                        and row["existence"] == "present"
                        and measurement_attempts < config["plan_limit"]):
                    measurement_attempts += 1
                    item = pressure.derivative_measure(repo, workspace, row, name, deadline)
                    if item is not None:
                        measurements.append(item)
                if name == "developer-packages" and row["logical_path"].endswith("/developer-source.tar.gz"):
                    try:
                        with relative_dir(repo, str(Path(relative).parent), private=True) as package_fd:
                            review = record(package_fd, "classification-review.json", "p4-package-classification", limit=16384)
                            if review["body"]["run_id"] == row["producer_run_id"]:
                                reviewed_packages.add(ident)
                    except (OSError, p.PolicyError, KeyError, TypeError):
                        pass
            rows.extend(new_rows)
            last = member
        if pagination.scope_stamp(repo, name) != state["stamp"]:
            # Neither the page nor its cursor describes a stable namespace.
            for row in rows[row_start:]:
                ident = p.artifact_id(row)
                namespaces.pop(ident, None)
                reviewed_packages.discard(ident)
            del rows[row_start:]
            del measurements[measurement_start:]
            enumeration.pop(name, None)
            seen.pop(name, None)
            notes.append(name + ":P5_NAMESPACE_CHANGED")
            continue
        state["cursor"] = end if consumed else last
        state["exhausted"] = consumed and eof
        enumeration[name] = state
        if state["exhausted"]:
            if revision is not None:
                seen[name] = revision
        else:
            notes.append(name + ":P5_SCOPE_UNRESOLVED")
            seen.pop(name, None)
    if extended:
        # Record the attempt, not a claim of completed inventory. Cursor continues.
        extended_at = at
    raw = capacity.workspace_observation(root, at)
    archive_root = os.environ.get("POCKETLAB_DEV_ARCHIVE_ROOT")
    if archive_root and time.monotonic() < deadline:
        try:
            with absolute_dir(Path(archive_root)) as destination:
                raw["destination"] = capacity.observation(destination, at, "destination-filesystem")
        except (OSError, p.PolicyError):
            notes.append("P5_DESTINATION_CAPACITY_UNAVAILABLE")
    # Preserve native Linux applicability and sanitize extra Windows fields
    # before feeding the strict existing P2 fact contract.
    keys = ("free_bytes", "observed_at", "measurement_status", "origin", "scope", "confidence", "inode_total", "inode_free")
    def project(row, scope):
        return {**{k: row[k] for k in keys}, "scope": scope} if row else None
    facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": rows,
             "references": [], "inventory_complete": False,
             "capacity": {"physical_host": project(raw["physical_host"], "windows-backing-volume"),
                          "guest": project(raw["guest"], "wsl-guest"), "nas": None},
             "operation": {"kind": "routine", "estimated_peak_bytes": None}}
    # Attach only current non-overlapping stat observations to P2 facts.
    # Ownership, references, tiers and other protection signals remain intact.
    selected, _ = pressure.disjoint_allocations(measurements)
    measured_by_id = {item["artifact_id"]: item for item in selected}
    for row in rows:
        item = measured_by_id.get(p.artifact_id(row))
        if item is not None:
            row["measurement"].update(apparent_bytes=item["apparent_bytes"],
                allocated_bytes=item["allocated_bytes"], measured_scope="subtree",
                measurement_status="current", allocation_identity=item["identity"],
                disjoint=True, reason=None)
    decision = p.evaluate(policy, registry, facts, at)
    return decision, safe_capacity(raw, policy, at), namespaces, notes, list(next_cursor), extended_at, seen, {p.artifact_id(row): row for row in rows}, pressure.reduce_allocations(measurements), reviewed_packages, next_revision, enumeration


def run(root, repo, fd, workspace, config, policy, registry, policy_digest, *,
        mode, trigger, persist):
    if mode not in MODES or (trigger == "scheduled" and mode != "observe"):
        raise p.PolicyError("P5_MODE_INVALID")
    if qualification_context() is not None:
        raise p.PolicyError("P5_TEST_AUTHORITY_FORBIDDEN")
    at = now_utc()
    previous = read_latest(fd, workspace, policy_digest)
    source = {"head": git(root, "rev-parse", "HEAD"), "tree": git(root, "rev-parse", "HEAD^{tree}")}
    if previous and previous["summary"]["source"] != source:
        previous = None  # current source never inherits an old cursor or pressure observation
    if previous and previous["summary"]["config_digest"] != p.digest(config):
        previous = {**previous, "enumeration": {}, "allocation_ledger": None, "pressure_memory": None,
                    "dirty_seen": {}, "cursor": [NAMES[0], None], "cursor_revision": None}
    summary = {"schema_version": RESULT, "run_id": uuid.uuid4().hex, "mode": mode,
               "trigger": trigger, "workspace": workspace, "source": source,
               "policy_digest": policy_digest, "config_digest": p.digest(config),
               "observed_at": at, "freshness": "current", "managed_pressure": "unknown",
               "capacity": None, "inventory_complete": False, "managed_observed_bytes": None,
               "derivative_allocations": None, "accounting": None, "managed_allocated_bytes": None,
               "candidates": [],
               "counts": {}, "reason_codes": [], "status": "no_work",
               "execution_authorization": False, "operational_trust": False,
               "qualification_granted": False, "effects": [], "operation_ids": [], "receipt_ids": [],
               "next_action": "review"}
    if config["paused"] or (trigger == "scheduled" and not config["schedule_enabled"]):
        summary.update(status="deferred", reason_codes=["P5_PAUSED" if config["paused"] else "P5_SCHEDULE_DISABLED"],
                       freshness="not_observed", next_action="resume_or_run_manually")
        p.validate_schema("p5-maintenance-result", summary)
        return summary
    if trigger == "scheduled" and previous and previous["last_scheduled_at"]:
        elapsed = (p.instant(at) - p.instant(previous["last_scheduled_at"])).total_seconds()
        if elapsed < config["daily_seconds"]:
            summary.update(status="deferred", freshness="not_observed",
                           reason_codes=["P5_SCHEDULE_COALESCED"], next_action="next_scheduled_observation")
            p.validate_schema("p5-maintenance-result", summary)
            return summary
    deadline = time.monotonic() + config["observation_seconds"]
    hints = read_dirty(fd, workspace)
    decision, dimensions, namespaces, notes, cursor, extended_at, seen, raw_rows, measured, packages, cursor_revision, enumeration = observe(
        root, repo, config, previous, hints, policy, registry, at, deadline=deadline, workspace=workspace)
    summary.update(derivative_allocations=measured,
                   capacity=dimensions, reason_codes=sorted(set(notes)))
    lifecycle_fence = fence(root) if mode != "observe" else None
    if mode != "observe" and not lifecycle_fence:
        from dev_storage_reservation import status as reservation_status
        if reservation_status(root)["state"] == "active":
            lifecycle_fence = "P5_RESERVATION_UNRESOLVED"
    if lifecycle_fence:
        summary["reason_codes"].append(lifecycle_fence)
    plans = []
    exact_observations = {}
    attempted = 0
    for row in sorted(decision["decisions"], key=rank):
        namespace = namespaces[row["artifact_id"]]
        disposition, artifact_class = candidate(row, namespace, raw_rows[row["artifact_id"]], package_review=row["artifact_id"] in packages)
        reasons = list(row["reason_codes"])
        plan_id = None
        profile = None
        if disposition == "exact_review_required" and mode != "observe":
            if lifecycle_fence or attempted >= config["plan_limit"] or time.monotonic() >= deadline:
                disposition = "deferred"
                reasons.append(lifecycle_fence or "P5_PLAN_BUDGET")
            else:
                attempted += 1
                try:
                    plan, blocked, exact_decision = exact_plan(root, row, artifact_class, os.environ.get("POCKETLAB_DEV_ARCHIVE_ROOT"))
                    if plan:
                        plans.append(plan)
                        exact_observations[row["logical_path"]] = exact_decision
                        plan_id, disposition = plan["plan_id"], "pending_approval"
                        profile = plan["details"]["profile"]
                    else:
                        disposition = "deferred"
                        reasons.extend(blocked)
                except (OSError, p.PolicyError, ValueError, KeyError, TypeError) as exc:
                    disposition = "deferred"
                    reasons.append(reason(exc))
        summary["candidates"].append({"artifact_id": row["artifact_id"], "producer_id": row["producer_id"],
            "run_identity": p.digest(row["producer_run_id"]), "artifact_class": artifact_class,
            "disposition": disposition, "reason_codes": sorted(set(reasons)), "plan_id": plan_id,
            "profile": profile})
        summary["counts"][disposition] = summary["counts"].get(disposition, 0) + 1
    # Ledger and cursors share one atomic convenience publication. An exact
    # P4 row replaces its partial adapter row; it does not create a new item.
    binding_id = accounting.binding(workspace, source, policy_digest, config)
    ledger = accounting.merge((previous or {}).get("allocation_ledger"), binding_id,
        enumeration, decision["decisions"], namespaces, summary["run_id"], exact_observations)
    unavailable = {note.split(":", 1)[0] for note in notes
                   if note.endswith(":P5_NAMESPACE_UNAVAILABLE")}
    final_hints = read_dirty(fd, workspace)
    scopes = accounting.current_scopes(repo, enumeration, final_hints, now_utc(),
                                       policy["evidence_max_age_seconds"], deadline=deadline,
                                       unavailable=unavailable)
    ledger = accounting.reconcile_absent(ledger, enumeration, scopes, root, policy, registry,
        config["plan_limit"], deadline)
    # Recheck the advisory revision after absence reconciliation. No new
    # revision is acknowledged by an earlier page.
    final_hints = read_dirty(fd, workspace)
    scopes = accounting.current_scopes(repo, enumeration, final_hints, now_utc(),
                                       policy["evidence_max_age_seconds"], deadline=deadline,
                                       unavailable=unavailable)
    for name, scope_state in scopes.items():
        if scope_state in {"invalidated", "stale"}:
            seen.pop(name, None)
    projection = accounting.project(ledger, enumeration, scopes, summary["run_id"],
                                    now_utc(), policy["evidence_max_age_seconds"], deadline)
    lower_bound = projection.pop("managed_lower_bound")
    used = projection.pop("managed_allocated_bytes")
    if used is None and lower_bound is not None and hysteresis(lower_bound, policy["budgets"]) == "high":
        used = lower_bound
    prior_ledger = (previous or {}).get("allocation_ledger")
    compatible = (prior_ledger is not None and prior_ledger["binding"] == binding_id
                  and prior_ledger["generation"] == ledger["generation"]
                  and all(state not in {"stale", "invalidated"} for state in scopes.values())
                  and all((previous or {}).get("enumeration", {}).get(name, {}).get("generation")
                          == state["generation"] for name, state in enumeration.items()))
    pressure_state, memory = pressure_memory(previous if compatible else None, at, policy, used)
    summary.update(accounting=projection, managed_allocated_bytes=(
        lower_bound if projection["complete"] else None), managed_pressure=pressure_state,
        managed_observed_bytes=lower_bound)
    if projection["reason"] is not None:
        summary["reason_codes"].append(projection["reason"])
    if lifecycle_fence == "P3_UNRESOLVED_OPERATION":
        summary.update(status="recovery_required", next_action="use_existing_p3_recovery")
    elif lifecycle_fence == "P5_RESERVATION_UNRESOLVED":
        summary.update(status="deferred", next_action="review_producer_reservation_and_existing_cleanup")
    elif mode == "automatic":
        # No current narrow, independently qualified standing authorization
        # exists. A config bit, Standard receipt or activation alone is not it.
        summary.update(status="blocked", next_action="review_only")
        summary["reason_codes"].append("P5_STANDING_AUTHORIZATION_UNSUPPORTED")
    elif plans:
        summary.update(status="pending_approval", next_action="export_exact_plan_then_use_p3_approve_apply")
    elif summary["candidates"] or summary["reason_codes"]:
        summary.update(status="deferred", next_action="review_protected_or_incomplete_scope")
    p.validate_schema("p5-maintenance-result", summary)
    if persist:
        value = {"schema_version": VERSION, "workspace": workspace, "policy_digest": policy_digest, "summary": summary,
                 "cursor": cursor, "pressure_memory": memory, "extended_at": extended_at,
                 "dirty_seen": seen, "plans": plans,
                 "last_scheduled_at": at if trigger == "scheduled" else (previous or {}).get("last_scheduled_at"),
                 "cursor_revision": cursor_revision, "enumeration": enumeration,
                 "allocation_ledger": ledger}
        p.validate_schema("p5-maintenance-state", value)
        publish_latest(fd, value)
    return summary


def dispatch(root, args):
    root = Path(root)
    policy, registry, digest = policy_context()
    write = args.command in {"run", "pause", "resume", "schedule-enable", "schedule-disable"}
    # Preview/status/export never create a namespace or any authority record.
    with domain(root, create=write, shared=not write) as (repo, fd, workspace):
        config = read_config(fd, workspace, digest)
        if args.command.startswith("schedule-"):
            from dev_storage_schedule import schedule
            def persist_enabled(enabled):
                config["schedule_enabled"] = enabled
                replace_record(fd, OVERRIDE, {"schema_version": VERSION, "workspace": workspace,
                    "policy_digest": digest, "config": config}, limit=16384)
            return schedule(root, workspace, args.command.removeprefix("schedule-"),
                            enabled=config["schedule_enabled"], persist_enabled=persist_enabled)
        if args.command in {"pause", "resume"}:
            config["paused"] = args.command == "pause"
            replace_record(fd, OVERRIDE, {"schema_version": VERSION, "workspace": workspace,
                "policy_digest": digest, "config": config}, limit=16384)
            return {"status": "paused" if config["paused"] else "resumed", "execution_authorization": False}
        if args.command in {"status", "export-plan"}:
            latest = read_latest(fd, workspace, digest)
            if args.command == "status":
                from dev_storage_reservation import status as reservation_status
                if latest:
                    at = now_utc()
                    source = {"head": git(root, "rev-parse", "HEAD"), "tree": git(root, "rev-parse", "HEAD^{tree}")}
                    unavailable = {note.split(":", 1)[0] for note in latest["summary"]["reason_codes"]
                                   if note.endswith(":P5_NAMESPACE_UNAVAILABLE")}
                    scopes = accounting.current_scopes(repo, latest.get("enumeration", {}),
                        read_dirty(fd, workspace), at, policy["evidence_max_age_seconds"],
                        unavailable=unavailable)
                    ledger = latest.get("allocation_ledger")
                    invalid = (latest["summary"]["source"] != source
                               or latest["summary"]["config_digest"] != p.digest(config)
                               or ledger is None
                               or ledger["binding"] != accounting.binding(workspace, source, digest, config)
                               or any(value == "invalidated" for value in scopes.values()))
                    stale = (not p.fresh(latest["summary"]["observed_at"], p.instant(at),
                                         policy["evidence_max_age_seconds"])
                             or any(value == "stale" for value in scopes.values()))
                    # Until exact per-artifact proof can be revalidated in a
                    # bounded generation, cached nonzero current allocation
                    # is historical. Status never repeats P4 review or scans.
                    cached_measurement = latest["summary"].get("managed_observed_bytes")
                    stale = stale or (cached_measurement is not None and cached_measurement > 0)
                    if invalid or stale:
                        summary = latest["summary"]
                        summary.update(freshness="stale", managed_pressure="unknown",
                                       managed_observed_bytes=None, managed_allocated_bytes=None)
                        if summary.get("accounting") is not None:
                            summary["accounting"].update(coverage="invalidated" if invalid else "stale",
                                namespace_states=scopes, complete=False, pending_reconciliation=True,
                                reason="P5_ACCOUNTING_INVALIDATED" if invalid else "P5_ACCOUNTING_STALE")
                return {"status": "paused" if config["paused"] else "ready_for_observation",
                        "schedule_enabled": config["schedule_enabled"],
                        "latest": latest["summary"] if latest else None,
                        "producer_reservation": reservation_status(root) if fd is not None else {"state": "none", "execution_authorization": False},
                        "execution_authorization": False}
            if not latest:
                raise p.PolicyError("P5_PLAN_NOT_FOUND")
            from dev_storage_reservation import status as reservation_status
            if reservation_status(root)["state"] == "active":
                raise p.PolicyError("P5_RESERVATION_UNRESOLVED")
            from dev_storage_planning import admit_plan
            for plan in latest["plans"]:
                if plan["plan_id"] == args.plan_id:
                    admit_plan(plan, at=now_utc(), expected=args.plan_id)
                    if latest["summary"]["source"] != {"head": git(root, "rev-parse", "HEAD"),
                                                         "tree": git(root, "rev-parse", "HEAD^{tree}")}:
                        raise p.PolicyError("P5_SOURCE_CHANGED")
                    if not os.environ.get("POCKETLAB_DEV_ARCHIVE_ROOT"):
                        raise p.PolicyError("P5_LOCAL_ARCHIVE_NOT_CONFIGURED")
                    selected = next(row for row in latest["summary"]["candidates"] if row["plan_id"] == args.plan_id)
                    manager = Manager(root, archive_root=Path(os.environ["POCKETLAB_DEV_ARCHIVE_ROOT"]),
                                      provider="local", producer_id=plan["producer_id"],
                                      artifact_class=selected["artifact_class"])
                    if manager.preview(plan, digest=args.plan_id)["status"] != "review_only":
                        raise p.PolicyError("P5_PLAN_NOT_ADMITTED")
                    return plan
            raise p.PolicyError("P5_PLAN_NOT_FOUND")
        if write:
            with relative_dir(fd, "dirty", create=True, private=True):
                pass
        return run(root, repo, fd, workspace, config, policy, registry, digest,
                   mode=args.mode if args.command == "run" else "observe",
                   trigger=args.trigger if args.command == "run" else "preview", persist=write)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("--mode", choices=MODES, default="observe")
    runner.add_argument("--trigger", choices=("manual", "scheduled"), default="manual")
    runner.add_argument("--format", choices=("json", "text"), default="json")
    for name in ("preview", "status", "pause", "resume", "schedule-enable", "schedule-disable", "schedule-status"):
        commands.add_parser(name)
    export = commands.add_parser("export-plan")
    export.add_argument("--plan-id", required=True)
    try:
        args = parser.parse_args(argv)
        result = dispatch(p.ROOT, args)
        if getattr(args, "format", "json") == "text":
            print(f"P5 {result.get('mode', '')}: {result.get('status', 'unknown')}")
            print("Managed pressure:", result.get("managed_pressure", "unknown"))
            print("Candidates:", len(result.get("candidates", [])))
            for name in ("source", "guest", "physical_host", "destination", "nas"):
                row = (result.get("capacity") or {}).get(name, {})
                print(name + ":", row.get("pressure", "unknown"),
                      "free bytes:", row.get("free_bytes", "unknown"))
            print("Current managed allocation:", result.get("managed_allocated_bytes"))
            print("Verified managed lower bound:", result.get("managed_observed_bytes"))
            print("Accounting coverage:", (result.get("accounting") or {}).get("coverage", "unknown"))
            print("Execution authorization: false")
            for candidate in result.get("candidates", []):
                print(candidate["artifact_id"], candidate["producer_id"], candidate["disposition"],
                      candidate["plan_id"] or "-", ",".join(candidate["reason_codes"]))
            print("Reasons:", ",".join(result.get("reason_codes", [])))
            print("Next:", result.get("next_action", "review"))
        else:
            print(p.canonical(result).decode())
        return 3 if result.get("status") == "recovery_required" else 2 if result.get("status") == "blocked" else 0
    except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
        code = reason(exc)
        busy = code == "P3_LOCK_BUSY"
        print(p.canonical({"status": "deferred" if busy else "error", "reason_codes": [code], "execution_authorization": False}).decode())
        return 0 if busy else 2


if __name__ == "__main__":
    raise SystemExit(main())
