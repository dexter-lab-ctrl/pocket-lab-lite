"""P5 bounded developer-only maintenance. P3/P4 remain effect and trust owners."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, nullcontext
from pathlib import Path
import os
import re
import sqlite3
import stat
import sys
import time
import uuid

import dev_storage_adapters as adapters
import dev_storage_accounting as accounting
import dev_storage_accounting_sqlite as accounting_db
import dev_storage_observation as observation
import dev_storage_capacity as capacity
import dev_storage_dependency_authority as dependencies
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
# The root scanner includes both P5-owned slots and separately owned R02/R04
# child domains.  It validates only child type and never adopts, parses or
# mutates records owned by another authority.
CHILD_DIRECTORIES = frozenset((
    "dirty", "admission", "r02-measurements", "r04", accounting_db.DIRECTORY,
))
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
            # The namespace is intentionally bounded. R04 owns its separate
            # child domain below the shared P5 root; validate only its type
            # here and leave its records to the R04 authority. Leave all other
            # unexpected entries and incomplete publication files untouched;
            # do not adopt them.
            with os.scandir(fd) as entries:
                for entry in entries:
                    if entry.name == ".next-" + LATEST:
                        _derived_temp(fd, entry.name)
                        continue
                    if entry.name not in {LATEST, OVERRIDE, *CHILD_DIRECTORIES}:
                        raise p.PolicyError("P5_PUBLICATION_UNCERTAIN")
                    if entry.name in CHILD_DIRECTORIES:
                        if not entry.is_dir(follow_symlinks=False):
                            raise p.PolicyError("P5_NAMESPACE_INVALID")
                    elif not entry.is_file(follow_symlinks=False):
                        raise p.PolicyError("P5_NAMESPACE_INVALID")
            yield repo, fd, workspace


def read_latest_detail(fd, workspace, policy_digest):
    """SQLite is authoritative for R01. Legacy JSON is migration context only."""
    value, storage_reason, present = accounting_db.read_publication(fd, deadline=time.monotonic() + 1.0)
    if value is not None:
        try:
            return validate_latest(value, workspace, policy_digest), storage_reason
        except (p.PolicyError, KeyError, TypeError, ValueError):
            return None, "P5_ACCOUNTING_LEDGER_UNAVAILABLE"
    if present or fd is None or not exists(fd, LATEST):
        return None, storage_reason
    try:
        value = record(fd, LATEST, "p5-maintenance-state", limit=LIMIT)
        return validate_latest(value, workspace, policy_digest), "P5_LEGACY_ACCOUNTING_STATE"
    except (OSError, p.PolicyError, KeyError, TypeError, ValueError):
        # Preserve the legacy convenience file. Never adopt its allocation
        # samples or cursor into a new proof-bearing generation.
        return None, "P5_LEGACY_ACCOUNTING_INVALID"


def read_latest(fd, workspace, policy_digest):
    return read_latest_detail(fd, workspace, policy_digest)[0]


def validate_latest(value, workspace, policy_digest):
    p.validate_schema("p5-maintenance-state", value)
    if (value["schema_version"] != VERSION or set(value) - {"enumeration", "allocation_ledger", "allocation_ref"} != {"schema_version", "workspace", "policy_digest", "summary", "cursor", "pressure_memory",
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
    ref = value.get("allocation_ref")
    if ref is not None and (ledger is not None or ref["publication"] != value["summary"]["run_id"]
            or ref["coverage_digest"] != p.digest(value.get("enumeration", {}))):
        raise p.PolicyError("P5_ACCOUNTING_RESULT_BINDING_INVALID")
    authority = ref or ledger
    projection = value["summary"].get("accounting")
    if authority is not None and (projection is None
            or projection["generation"] != authority["generation"]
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


ACCOUNTING_COVERAGES = frozenset({"unknown", "partial", "complete", "invalidated", "stale"})


def hysteresis(used, budget, previous=None):
    """Unknown never clears high pressure. Exact integer watermarks."""
    if type(used) is not int or used < 0:
        return "unknown"
    if used * 100 >= budget["managed_bytes"] * budget["high_percent"]:
        return "high"
    if used * 100 <= budget["managed_bytes"] * budget["low_percent"]:
        return "low"
    return "high" if previous == "high" else "between"


def bounded_pressure(used, budget, previous=None, *, coverage="complete"):
    """Convert an accounting projection into an advisory pressure state.

    The accounting contract exposes ``partial`` as a verified lower-bound
    projection, not a total.  Such a lower bound can establish high pressure
    at the integer high watermark, but it can never establish low pressure.
    ``unknown``, ``invalidated`` and ``stale`` remain unresolved.  These are
    existing accounting states; this helper does not create lifecycle or
    filesystem mutation authority.
    """
    if coverage not in ACCOUNTING_COVERAGES:
        return "unknown"
    if coverage == "complete":
        return hysteresis(used, budget, previous)
    if coverage == "partial" and type(used) is int and used >= 0:
        return "high" if used * 100 >= budget["managed_bytes"] * budget["high_percent"] else "unknown"
    return "unknown"


def pressure_memory(previous, now, policy, used, *, coverage="complete"):
    prior = previous or {}
    old = prior.get("pressure_memory")
    remembered = None
    if isinstance(old, dict) and old.get("state") in {"low", "high", "between"}:
        if p.fresh(old.get("observed_at"), p.instant(now), policy["evidence_max_age_seconds"]):
            remembered = old["state"]
    result = bounded_pressure(used, policy["budgets"], remembered, coverage=coverage)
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


def accounting_class(row, namespace, relative):
    """Select only the exact producer-owned candidate, never a suffix alias."""
    if (row["record_type"] != "exact" or row["existence"] != "present"
            or namespace not in inv.NAMESPACES
            or not re.fullmatch(r"[a-f0-9]{32}", row["producer_run_id"])):
        return None
    root = inv.NAMESPACES[namespace][0] + "/" + row["producer_run_id"]
    if relative != root + "/owner.json":
        return None
    spec = PLAN_CLASSES.get(namespace)
    if namespace in {"controller-summaries", "runtime-summaries"}:
        producer = {"controller-summaries": "qualification-controller",
                    "runtime-summaries": "coordinated-runtime"}[namespace]
        spec = (producer, profiles.COMPONENTS[producer][0], "/summary.json")
    if (spec and row["producer_id"] == spec[0]
            and row["logical_path"] == root + spec[2]
            and row["artifact_type"] == "regenerable_scratch"
            and row["lifecycle_state"] == "completed" and row["producer_outcome"] == "success"):
        return spec[1]
    if (namespace == "developer-packages" and row["producer_id"] == "source-packaging"
            and row["artifact_type"] == "historical_archive"
            and row["producer_outcome"] == "success"
            and row["logical_path"] == root + "/developer-source.tar.gz"):
        return profiles.PACKAGE_CLASS
    if (namespace == "cache-generations" and row["producer_id"] == "developer-tool-cache"
            and row["artifact_type"] == "reusable_cache" and row["logical_path"] == root):
        return profiles.CACHE_CLASS
    return None


def metadata_member(namespace, relative):
    parent, pattern, suffix = inv.NAMESPACES[namespace]
    if not p.safe_path(relative) or not relative.startswith(parent + "/"):
        return False
    name = relative[len(parent) + 1:]
    if suffix:
        if not name.endswith(suffix):
            return False
        name = name[:-len(suffix)]
    return "/" not in name and p.safe_path(name) and re.fullmatch(pattern, name) is not None


def observe(root, repo, config, previous, hints, policy, registry, at, *, deadline, workspace,
            ledger, review=False, watch=None):
    cursor = tuple(previous["cursor"]) if previous else (NAMES[0], None)
    enumeration = {name: dict(state) for name, state in (previous or {}).get("enumeration", {}).items()}
    seen = dict(previous["dirty_seen"]) if previous else {}
    extended_at = previous["extended_at"] if previous else None
    extended = not extended_at or not p.fresh(extended_at, p.instant(at), config["weekly_seconds"])
    max_names = len(NAMES) if extended else 4
    notes, rows, namespaces, measurements, reviewed_packages = [], [], {}, [], set()
    metadata, proofs, processed = {}, {}, set()
    prior_scopes = ((previous or {}).get("summary", {}).get("accounting") or {}).get("namespace_states", {})
    index = NAMES.index(cursor[0])
    forward_order = [NAMES[(index + i) % len(NAMES)] for i in range(len(NAMES))]
    # An exhausted, unchanged namespace needs no new discovery page.  The
    # current_scopes fence below still rechecks every namespace stamp before
    # projection/publication; a changed directory or dirty revision therefore
    # makes the scope eligible again on the next invocation.  Skipping these
    # stable empty scopes preserves the fixed page/attempt limits while
    # preventing them from starving namespaces that still have members or
    # queued invalidation work.
    order = [name for name in forward_order
             if (enumeration.get(name) is None
                 or not enumeration[name].get("exhausted", False)
                 or enumeration[name].get("revision") != hints.get(name, {}).get("revision")
                 or prior_scopes.get(name) not in {None, "enumerated"})][:max_names]
    dirty_order = [n for n in NAMES if n in hints and seen.get(n) != hints[n]["revision"]
                   and (p.instant(at) - p.instant(hints[n]["first_at"])).total_seconds() >= config["dirty_coalesce_seconds"]]
    measurement_attempts = 0
    measurement_limit = config["plan_limit"] if not review else max(1, config["plan_limit"] - 1)
    if not extended:
        order += [n for n in dirty_order if n not in order][:2]
    next_cursor = (cursor[0], None)

    def collect(name, relative, *, until=deadline):
        nonlocal measurement_attempts
        if (name, relative) in processed:
            return True
        if time.monotonic() >= until or len(rows) >= config["metadata_limit"]:
            return False
        if not metadata_member(name, relative):
            raise p.PolicyError("P5_ACCOUNTING_METADATA_BINDING_INVALID")
        with observation.capture(root, until) as raw_trace:
            facts = adapters.observe_selected(root, [relative], at)
        new_rows = facts["artifacts"] or [adapters.unknown(relative, at, "invalid")]
        if len(rows) + len(new_rows) > config["metadata_limit"]:
            notes.append(name + ":P5_METADATA_LIMIT")
            return False
        specs = {}
        package_review = False
        if name == "developer-packages":
            with observation.capture(root, until) as review_trace:
                try:
                    with relative_dir(repo, str(Path(relative).parent), private=True) as package_fd:
                        value = record(package_fd, "classification-review.json", "p4-package-classification", limit=16384)
                        package_review = any(value["body"]["run_id"] == row["producer_run_id"] for row in new_rows)
                except FileNotFoundError:
                    pass  # absence captured by the exact parent descriptor
                except (OSError, p.PolicyError, KeyError, TypeError):
                    review_trace.complete = False
            raw_trace.complete = raw_trace.complete and review_trace.complete and all(
                path not in raw_trace.paths or raw_trace.paths[path] == stamp
                for path, stamp in review_trace.paths.items())
            raw_trace.paths.update(review_trace.paths)
        for raw in new_rows:
            selected = accounting_class(raw, name, relative)
            # Do not hash an unreviewed historical archive merely to discover
            # that its mandatory classification review is absent.
            if selected == profiles.PACKAGE_CLASS and not package_review:
                selected = None
            if selected is not None:
                specs[p.artifact_id(raw)] = selected
        if measurement_attempts + len(specs) > measurement_limit:
            notes.append(name + ":P5_MEASUREMENT_BUDGET")
            return False
        local_proofs, local_measurements = {}, []
        for raw in new_rows:
            if time.monotonic() >= until:
                return False
            ident = p.artifact_id(raw)
            if ident in namespaces or ident in local_proofs:
                raise p.PolicyError("P5_DUPLICATE_ARTIFACT")
            evidence = {"paths": dict(raw_trace.paths), "complete": raw_trace.complete}
            if (name == "developer-packages" and not package_review
                    and raw["artifact_type"] == "historical_archive"
                    and raw["logical_path"].endswith("/developer-source.tar.gz")):
                # This is an explicitly protected historical archive until
                # an independently verified classification review exists.
                evidence["historical_only"] = True
            if ident in specs:
                measurement_attempts += 1
                try:
                    # Leave time for cursor verification even if one
                    # expensive artifact consumes its exact read budget.
                    exact_deadline = until - min(0.25, max(0.0, (until - time.monotonic()) * 0.10))
                    with observation.capture(root, exact_deadline) as trace:
                        manager = Manager(root, producer_id=raw["producer_id"], artifact_class=specs[ident])
                        decision, allocations = manager.accounting_observation(raw["producer_run_id"], at=at, deadline=exact_deadline)
                    same_path = decision["logical_path"] == raw["logical_path"]
                    # The cache adapter projects an owner-bound generation root;
                    # the exact cache authority narrows it to its payload.
                    if specs[ident] == profiles.CACHE_CLASS:
                        same_path = p.within(decision["logical_path"], raw["logical_path"]) and not same_path
                    if (decision["producer_id"] != raw["producer_id"]
                            or decision["producer_run_id"] != raw["producer_run_id"]
                            or not same_path or decision["execution_authorization"] is not False):
                        raise p.PolicyError("P5_EXACT_ACCOUNTING_BINDING_CHANGED")
                    compatible = all(path not in evidence["paths"] or evidence["paths"][path] == stamp
                                     for path, stamp in trace.paths.items())
                    evidence["paths"].update(trace.paths)
                    evidence.update(decision=decision, allocations=allocations,
                                    complete=evidence["complete"] and trace.complete and compatible)
                    measured = decision["measurement"]
                    if name in pressure.OWNER_SCHEMAS and measured["allocated_bytes"] is not None:
                        local_measurements.append({"artifact_id": ident, "path": decision["logical_path"],
                            "identity": measured["allocation_identity"], "allocated_bytes": measured["allocated_bytes"],
                            "apparent_bytes": measured["apparent_bytes"], "observed_at": measured["observed_at"]})
                except (OSError, p.PolicyError, KeyError, TypeError, ValueError) as exc:
                    notes.append(name + ":" + reason(exc))
                    # Exact failure is unresolved, not a permission to use
                    # the adapter's partial ownership as current authority.
                    evidence["complete"] = False
            local_proofs[ident] = evidence
        if time.monotonic() >= until:
            return False
        for raw in new_rows:
            ident = p.artifact_id(raw)
            namespaces[ident] = name
            metadata[ident] = relative
            proofs[ident] = local_proofs[ident]
            if package_review and raw["logical_path"].endswith("/developer-source.tar.gz"):
                reviewed_packages.add(ident)
        rows.extend(new_rows)
        measurements.extend(local_measurements)
        processed.add((name, relative))
        return True

    # Reserve part of the invocation for queued nested refreshes. Discovery
    # comes first so observations are never staged into a superseded scope.
    full_limit = measurement_limit
    # Review rows are advisory exact re-reads. They must not consume the
    # forward cursor's bounded page or leave it reopening the same prefix on
    # every assisted invocation. Keep the cooperative collection budget for
    # discovery and consume any remaining review work after the page.
    discovery_deadline = deadline

    for name in order:
        if time.monotonic() >= discovery_deadline or len(rows) >= config["metadata_limit"]:
            break
        revision = hints.get(name, {}).get("revision")
        prior_state = enumeration.get(name)
        page, state, end, eof, note = pagination.batch(
            repo, name, prior_state, revision, at,
            policy["evidence_max_age_seconds"], adapters.MAX_SELECTED, discovery_deadline)
        if name in forward_order:
            next_cursor = (NAMES[(NAMES.index(name) + 1) % len(NAMES)], None)
        if note:
            notes.append(name + ":" + note)
            if note != "P5_ENUMERATION_DEADLINE" or prior_state is None:
                enumeration.pop(name, None)
            seen.pop(name, None)
            continue
        row_start, measurement_start = len(rows), len(measurements)
        processed_before_page = set(processed)
        last = state["cursor"]
        consumed = True
        for member, relative in page:
            if not collect(name, relative, until=discovery_deadline):
                consumed = False
                break
            last = member
        initial = {k: v for k, v in state.items() if not k.startswith("_")}
        finalized = pagination.finalize(repo, name, state, end if consumed else last,
                                        consumed and eof, discovery_deadline)
        if finalized and state["exhausted"]:
            staged = {metadata[ident] for ident, ns in namespaces.items() if ns == name}
            try:
                pagination.verify_exhaustion(repo, name, state,
                    lambda relative: relative in staged or ledger.has_member(name, relative, state["generation"]),
                    discovery_deadline)
            except (OSError, p.PolicyError) as exc:
                finalized = False
                code = reason(exc)
                notes.append(name + ":" + code)
                if code == "P5_DIRECTORY_MEMBERSHIP_UNVERIFIED":
                    state = pagination._restart_lexical(state)
                    state["_restart"] = True
                elif code in {"P5_ENUMERATION_DEADLINE", "P5_ENUMERATION_INCOMPLETE", "P5_ACCOUNTING_DEADLINE"}:
                    state = {**initial, "exhausted": False, "membership_verified": False, "_retry": True}
        if not finalized:
            for row in rows[row_start:]:
                ident = p.artifact_id(row)
                namespaces.pop(ident, None)
                metadata.pop(ident, None)
                proofs.pop(ident, None)
                reviewed_packages.discard(ident)
            del rows[row_start:]
            del measurements[measurement_start:]
            processed.intersection_update(processed_before_page)
            if state.pop("_restart", False):
                # The old native generation is incompatible; no discarded
                # candidate or native cursor may be carried forward.
                enumeration[name] = state
                notes.append(name + ":P5_DIRECTORY_LEXICAL_RESTART")
            elif state.pop("_retry", False):
                enumeration[name] = state
            elif time.monotonic() >= discovery_deadline and prior_state is not None:
                enumeration[name] = prior_state
            else:
                enumeration.pop(name, None)
            seen.pop(name, None)
            notes.append(name + ":P5_NAMESPACE_CHANGED_OR_CURSOR_UNVERIFIED")
            continue
        if (prior_state and prior_state.get("exhausted")
                and prior_state.get("membership_verified")
                and prior_state.get("kind") in {"cookie", "lexical"}
                and state.get("kind") in {"cookie", "lexical"}
                and prior_state.get("stamp") != state.get("stamp")):
            # A changed ext4 namespace stamp normally invalidates the whole
            # membership generation.  A complete lexical census can safely
            # carry only metadata members that are still present into the new
            # generation; the reducer still reopens every retained proof, and
            # removed members remain on the old generation for exact absence
            # reconciliation.  Unsupported or concurrently changing roots
            # retain the ordinary conservative fresh-generation path.
            try:
                retained_members = pagination.membership_census(
                    repo, name, discovery_deadline)
            except (OSError, p.PolicyError):
                retained_members = None
            if retained_members is not None:
                new_members = ledger.rebase_namespace(
                    name, prior_state["generation"], state["generation"],
                    retained_members)
                if not new_members:
                    # The census is complete and every current member already
                    # has a retained observation.  No opaque cookie is needed
                    # after that proof: lexical exhaustion records the census
                    # itself, while removed members remain on the old scope.
                    state["kind"] = "lexical"
                    state["cursor"] = None
                    state["exhausted"] = True
                    state["membership_verified"] = True
                    state.pop("resume_anchor", None)
        enumeration[name] = state
        if state["exhausted"]:
            if revision is not None:
                seen[name] = revision
        else:
            notes.append(name + ":P5_SCOPE_UNRESOLVED")
            seen.pop(name, None)

    # Refresh only rows bound to the current namespace generations. Rows from
    # a superseded generation remain available to reconcile_absent(), but must
    # not be reintroduced as unknown observations before that fence runs.
    refresh = ledger.pending(config["plan_limit"], enumeration)
    if review:
        refresh += ledger.review_metadata(config["plan_limit"],
                                          tuple(PLAN_CLASSES) + ("developer-packages",),
                                          enumeration)

    # Restore the combined exact-attempt cap for the bounded refresh queue.
    measurement_limit = full_limit
    for name, relative in refresh:
        state = enumeration.get(name)
        if (state is None or state["revision"] != hints.get(name, {}).get("revision")
                or pagination.scope_stamp(repo, name) != state["stamp"]):
            continue
        if not collect(name, relative):
            break
    if extended:
        extended_at = at
    try:
        with observation.budget(deadline):
            raw_capacity = capacity.workspace_observation(root, at)
    except (OSError, p.PolicyError):
        platform_name = capacity.platform_kind()
        raw_capacity = {"platform": platform_name,
                        "physical_host_status": "unknown_required" if platform_name == "wsl2" else "not_applicable",
                        "source": None, "guest": None, "physical_host": None}
        notes.append("P5_CAPACITY_OBSERVATION_DEFERRED")
    if watch is not None:
        try:
            watch["volume"] = (raw_capacity.get("physical_host") or {}).get("volume_identity")
            watch["devices"] = [(p.digest({"device": os.fstat(repo).st_dev}), raw_capacity.get("source"))]
        except Exception:
            watch["partial"] = True
    archive_root = os.environ.get("POCKETLAB_DEV_ARCHIVE_ROOT")
    if archive_root and time.monotonic() < deadline:
        try:
            with absolute_dir(Path(archive_root)) as destination:
                raw_capacity["destination"] = capacity.observation(destination, at, "destination-filesystem")
                if watch is not None:
                    try:
                        watch["devices"].append((p.digest({"device": os.fstat(destination).st_dev}),
                                                 raw_capacity["destination"]))
                    except Exception:
                        watch["partial"] = True
        except (OSError, p.PolicyError):
            notes.append("P5_DESTINATION_CAPACITY_UNAVAILABLE")
    keys = ("free_bytes", "observed_at", "measurement_status", "origin", "scope", "confidence", "inode_total", "inode_free")
    def project(row, scope):
        return {**{k: row[k] for k in keys}, "scope": scope} if row else None
    facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": rows,
             "references": [], "inventory_complete": False,
             "capacity": {"physical_host": project(raw_capacity["physical_host"], "windows-backing-volume"),
                          "guest": project(raw_capacity["guest"], "wsl-guest"), "nas": None},
             "operation": {"kind": "routine", "estimated_peak_bytes": None}}
    decision = p.evaluate(policy, registry, facts, at)
    return (decision, safe_capacity(raw_capacity, policy, at), namespaces, notes,
            list(next_cursor), extended_at, seen, {p.artifact_id(row): row for row in rows},
            pressure.reduce_allocations(measurements), reviewed_packages, None, enumeration,
            metadata, proofs, measurement_attempts)

def run(root, repo, fd, workspace, config, policy, registry, policy_digest, *,
        mode, trigger, persist, view=None, watch=None):
    if mode not in MODES or (trigger == "scheduled" and mode != "observe"):
        raise p.PolicyError("P5_MODE_INVALID")
    if qualification_context() is not None:
        raise p.PolicyError("P5_TEST_AUTHORITY_FORBIDDEN")
    at = now_utc()
    started, cpu = time.monotonic(), time.process_time()
    deadline = started + config["observation_seconds"]
    previous, storage_reason = read_latest_detail(fd, workspace, policy_digest)
    with observation.budget(deadline):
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
    with observation.budget(deadline):
        binding_id = accounting.binding(workspace, source, policy_digest, config)
    try:
        with accounting_db.session(fd, persist=persist, deadline=deadline) as ledger:
            persisted = ledger.previous()
            if persisted is not None:
                previous = validate_latest(persisted, workspace, policy_digest)
                if previous and previous["summary"]["source"] != source:
                    previous = None
            if trigger == "scheduled" and previous and previous["last_scheduled_at"]:
                elapsed = (p.instant(at) - p.instant(previous["last_scheduled_at"])).total_seconds()
                if elapsed < config["daily_seconds"]:
                    summary.update(status="deferred", freshness="not_observed",
                                   reason_codes=["P5_SCHEDULE_COALESCED"], next_action="next_scheduled_observation")
                    p.validate_schema("p5-maintenance-result", summary)
                    return summary
            if trigger == "scheduled" and (ledger.recovered or storage_reason == "P5_ACCOUNTING_LEDGER_UNAVAILABLE") and not previous:
                summary.update(status="deferred", freshness="not_observed",
                               reason_codes=["P5_ACCOUNTING_RECOVERY_MANUAL_OBSERVATION_REQUIRED"])
                return summary
            ledger.bind(binding_id)
            if view:
                view.event("Ledger binding established", "verified")
            # Legacy samples and cursors cannot establish v2 authority.
            if not ledger.reused and previous:
                previous = {**previous, "enumeration": {}, "allocation_ledger": None,
                            "pressure_memory": None, "dirty_seen": {},
                            "cursor": [NAMES[0], None], "cursor_revision": None}
            result = run_observation(root, repo, fd, workspace, config, policy, registry, policy_digest,
                mode=mode, trigger=trigger, persist=persist, at=at, previous=previous, summary=summary,
                ledger=ledger, deadline=deadline, storage_reason=storage_reason, view=view, watch=watch)
        if persist and mode == "observe" and trigger in {"manual", "scheduled"}:
            try:
                if not ledger.published:
                    return result
                with observation.budget(deadline):
                    observation.tick()
                    from storage_observations import publish
                    rows = publish(Path(root), repo, result, int((time.monotonic() - started) * 1000),
                            int((time.process_time() - cpu) * 1000))
                    if watch is not None:
                        watch["rows"] = rows
            except Exception:
                # Derived history is optional and never participates in the transaction.
                if watch is not None:
                    watch["partial"] = True
            if watch is not None and ledger.published:
                watch["committed"] = result["run_id"]
        return result
    except (sqlite3.Error, accounting_db.LedgerCapacity, p.PolicyError) as exc:
        if isinstance(exc, sqlite3.Error):
            code = getattr(exc, "sqlite_errorcode", 0) & 255
            deferred = {sqlite3.SQLITE_FULL: "P5_ACCOUNTING_CAPACITY",
                        sqlite3.SQLITE_INTERRUPT: "P5_ACCOUNTING_DEADLINE",
                        sqlite3.SQLITE_BUSY: "P5_ACCOUNTING_LOCK_BUSY",
                        sqlite3.SQLITE_LOCKED: "P5_ACCOUNTING_LOCK_BUSY"}.get(code)
            if deferred is None:
                raise p.PolicyError("P5_ACCOUNTING_LEDGER_UNAVAILABLE") from exc
        else:
            deferred = str(exc)
            if deferred not in {"P5_ACCOUNTING_CAPACITY", "P5_ACCOUNTING_DEADLINE",
                                "P5_ACCOUNTING_LOCK_BUSY"}:
                raise
        # The transaction has unwound. Never publish a new cursor or
        # pressure value from rolled-back work; prior committed state remains
        # available through historical Status.
        summary.update(status="deferred", freshness="not_observed",
            managed_pressure="unknown", capacity=None, managed_observed_bytes=None,
            managed_allocated_bytes=None, derivative_allocations=None, accounting=None,
            candidates=[], counts={}, reason_codes=[deferred],
            next_action="review_protected_or_incomplete_scope")
        p.validate_schema("p5-maintenance-result", summary)
        return summary


def run_observation(root, repo, fd, workspace, config, policy, registry, policy_digest, *,
                    mode, trigger, persist, at, previous, summary, ledger, deadline, storage_reason, view=None, watch=None):
    # Reserve a cooperative publication/projection window rather than let a
    # single exact producer read consume the whole invocation.
    reserve = config["observation_seconds"] * 0.60
    collection_deadline = deadline - reserve
    with observation.budget(deadline):
        hints = read_dirty(fd, workspace)
    if view:
        view.event("Inspect dirty namespaces and capacity")
    with dependencies.accounting_scope(root, collection_deadline):
        decision, dimensions, namespaces, notes, cursor, extended_at, seen, raw_rows, measured, packages, cursor_revision, enumeration, metadata, proofs, measurement_attempts = observe(
            root, repo, config, previous, hints, policy, registry, at, deadline=collection_deadline,
            workspace=workspace, ledger=ledger, review=mode != "observe", watch=watch)
    if ledger.recovered:
        notes.append("P5_ACCOUNTING_LEDGER_REBUILT")
    elif storage_reason == "P5_LEGACY_ACCOUNTING_STATE":
        notes.append("P5_ACCOUNTING_LEGACY_REBUILT")
    summary.update(derivative_allocations=measured,
                   capacity=dimensions, reason_codes=sorted(set(notes))[:80])
    if view:
        view.event("Review returned candidates and protection reasons")
        # Keep only this bounded in-memory decision page. Do not enrich the
        # canonical result, ledger, plan or any persisted policy record.
        view.context["decision_page"] = decision.get("decisions", ())
    lifecycle_fence = None
    if mode != "observe":
        try:
            with observation.budget(collection_deadline):
                lifecycle_fence = fence(root)
                if not lifecycle_fence:
                    from dev_storage_reservation import status as reservation_status
                    if reservation_status(root)["state"] == "active":
                        lifecycle_fence = "P5_RESERVATION_UNRESOLVED"
        except (OSError, p.PolicyError) as exc:
            lifecycle_fence = reason(exc)
    if lifecycle_fence:
        summary["reason_codes"].append(lifecycle_fence)
    plans = []
    attempted = measurement_attempts
    for row in sorted(decision["decisions"], key=rank):
        namespace = namespaces[row["artifact_id"]]
        disposition, artifact_class = candidate(row, namespace, raw_rows[row["artifact_id"]], package_review=row["artifact_id"] in packages)
        reasons = list(row["reason_codes"])
        plan_id = None
        profile = None
        if disposition == "exact_review_required" and mode != "observe":
            if lifecycle_fence or attempted >= config["plan_limit"] or time.monotonic() >= collection_deadline:
                disposition = "deferred"
                reasons.append(lifecycle_fence or "P5_PLAN_BUDGET")
            else:
                attempted += 1
                try:
                    with observation.budget(collection_deadline):
                        plan, blocked, exact_decision = exact_plan(root, row, artifact_class, os.environ.get("POCKETLAB_DEV_ARCHIVE_ROOT"))
                    if plan:
                        plans.append(plan)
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
    unavailable = {note.split(":", 1)[0] for note in notes
                   if note.endswith(":P5_NAMESPACE_UNAVAILABLE")}
    with observation.budget(deadline):
        final_hints = read_dirty(fd, workspace)
    scopes = accounting.current_scopes(repo, enumeration, final_hints, now_utc(),
                                       policy["evidence_max_age_seconds"], deadline=deadline,
                                       unavailable=unavailable, renew=True)
    # Confirm absent stale allocations before inserting additional observations.
    if view:
        view.event("Reconcile ledger observations")
    ledger.reconcile_absent(enumeration, scopes, root, policy, registry, config["plan_limit"])
    capacity_exhausted = False
    try:
        ledger.merge(enumeration, decision["decisions"], namespaces, metadata, summary["run_id"], proofs)
    except accounting_db.LedgerCapacity:
        capacity_exhausted = True
        # The merge savepoint is rolled back. Never publish a cursor that
        # skipped the uncommitted page, and never claim low pressure.
        enumeration = {name: dict(state) for name, state in (previous or {}).get("enumeration", {}).items()}
        cursor = list((previous or {}).get("cursor", [NAMES[0], None]))
        seen = dict((previous or {}).get("dirty_seen", {}))
        extended_at = (previous or {}).get("extended_at")
    with observation.budget(deadline):
        final_hints = read_dirty(fd, workspace)
    scopes = accounting.current_scopes(repo, enumeration, final_hints, now_utc(),
                                       policy["evidence_max_age_seconds"], deadline=deadline,
                                       unavailable=unavailable, renew=True)
    for name, scope_state in scopes.items():
        if scope_state in {"invalidated", "stale"}:
            seen.pop(name, None)
    original_deadline = ledger.deadline
    ledger.deadline = deadline - min(3.0, config["observation_seconds"] * 0.15)
    try:
        if capacity_exhausted:
            projection = accounting.unknown({"generation": ledger.generation}, scopes, "P5_ACCOUNTING_CAPACITY")
        else:
            if view:
                view.event("Verify allocation identities")
            with observation.budget(ledger.deadline):
                prior = (previous or {}).get("summary", {}).get("accounting") or {}
                after = prior.get("proof_cursor") if ledger.reused and prior.get("generation") == ledger.generation else None
                projection = ledger.project(repo, enumeration, scopes, now_utc(), policy["evidence_max_age_seconds"],
                                            after=after, current_run_id=summary["run_id"])
    except p.PolicyError as exc:
        if str(exc) != "P5_ACCOUNTING_DEADLINE":
            raise
        projection = accounting.unknown({"generation": ledger.generation}, scopes, "P5_ACCOUNTING_DEADLINE")
    finally:
        ledger.deadline = original_deadline
    projection.setdefault("ledger_backend", "sqlite")
    lower_bound = projection.pop("managed_lower_bound")
    used = projection.pop("managed_allocated_bytes")
    # The metadata/dirty-revision fence is checked again after the stat proof
    # reduction; a changed generation cannot publish an earlier current sum.
    with observation.budget(deadline):
        final_hints = read_dirty(fd, workspace)
    final_scopes = accounting.current_scopes(repo, enumeration, final_hints, now_utc(),
        policy["evidence_max_age_seconds"], deadline=deadline, unavailable=unavailable, renew=True)
    for name, scope_state in final_scopes.items():
        if scope_state in {"invalidated", "stale", "deferred"}:
            seen.pop(name, None)
    try:
        with observation.budget(deadline):
            current_source = {"head": git(root, "rev-parse", "HEAD"),
                              "tree": git(root, "rev-parse", "HEAD^{tree}")}
            current_binding = accounting.binding(workspace, current_source, policy_digest, config)
    except (OSError, p.PolicyError):
        current_binding = None
    if final_scopes != scopes or current_binding != ledger.binding:
        projection = accounting.unknown({"generation": ledger.generation}, final_scopes, "P5_ACCOUNTING_INVALIDATED")
        projection.pop("managed_lower_bound")
        projection.pop("managed_allocated_bytes")
        projection["ledger_backend"] = "sqlite"
        lower_bound = used = None
    if used is None and lower_bound is not None and hysteresis(lower_bound, policy["budgets"]) == "high":
        used = lower_bound
    pressure_state, memory = pressure_memory(
        previous if ledger.reused else None, at, policy, used,
        coverage=projection.get("coverage", "unknown"))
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
                 "allocation_ref": ledger.reference(enumeration, summary["run_id"])}
        p.validate_schema("p5-maintenance-state", value)
        if view:
            view.event("Publish maintenance evidence")
        ledger.publish(value)
        if view:
            view.event("Maintenance evidence published", "completed")
    return summary


def dispatch(root, args):
    root = Path(root)
    view = getattr(args, "view", None)
    policy, registry, digest = policy_context()
    if view and args.command == "run":
        view.event("Storage policy loaded", "verified")
        view.event("Acquire maintenance coordination")
    write = args.command in {"run", "pause", "resume", "schedule-enable", "schedule-disable"}
    # Preview/status/export never create a namespace or any authority record.
    with domain(root, create=write, shared=not write) as (repo, fd, workspace):
        config = read_config(fd, workspace, digest)
        if view:
            view.context.update(config=config, workspace=workspace, budgets=policy.get("budgets", {}),
                                paused=config.get("paused"))
            if args.command == "run":
                view.event("Maintenance coordination acquired", "verified")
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
            latest, storage_reason = read_latest_detail(fd, workspace, digest)
            if args.command == "status":
                from dev_storage_reservation import status as reservation_status
                if latest:
                    if view:
                        view.context["last_scheduled_at"] = latest.get("last_scheduled_at")
                    at = now_utc()
                    status_deadline = time.monotonic() + 1.0
                    try:
                        with observation.budget(status_deadline):
                            source = {"head": git(root, "rev-parse", "HEAD"), "tree": git(root, "rev-parse", "HEAD^{tree}")}
                    except (OSError, p.PolicyError):
                        source = None
                    unavailable = {note.split(":", 1)[0] for note in latest["summary"]["reason_codes"]
                                   if note.endswith(":P5_NAMESPACE_UNAVAILABLE")}
                    scopes = accounting.current_scopes(repo, latest.get("enumeration", {}),
                        read_dirty(fd, workspace), at, policy["evidence_max_age_seconds"],
                        unavailable=unavailable, deadline=status_deadline)
                    ref = latest.get("allocation_ref")
                    invalid = (latest["summary"]["source"] != source
                               or latest["summary"]["config_digest"] != p.digest(config)
                               or ref is None
                               or source is None
                               or ref["binding"] != accounting.binding(workspace, source, digest, config)
                               or any(value == "invalidated" for value in scopes.values()))
                    # Status is a bounded cached read, not a proof sweep.
                    # Even a previously complete zero can change through a
                    # nested reference/metadata mutation. Retain historical
                    # samples but do not report an unverified current total.
                    stale = latest["summary"].get("accounting") is not None or (
                        not p.fresh(latest["summary"]["observed_at"], p.instant(at),
                                    policy["evidence_max_age_seconds"]))
                    if invalid or stale:
                        summary = latest["summary"]
                        summary.update(freshness="stale", managed_pressure="unknown",
                                       managed_observed_bytes=None, managed_allocated_bytes=None)
                        if summary.get("accounting") is not None:
                            summary["accounting"].update(coverage="invalidated" if invalid else "stale",
                                namespace_states=scopes, complete=False, pending_reconciliation=True,
                                reason="P5_ACCOUNTING_INVALIDATED" if invalid else "P5_ACCOUNTING_STALE")
                            for key in ("verified_protected_lower_bound", "verified_evidence_lower_bound"):
                                if key in summary["accounting"]:
                                    summary["accounting"][key] = None
                            for key in ("verified_records", "proof_members_checked"):
                                if key in summary["accounting"]:
                                    summary["accounting"][key] = 0
                return {"status": "paused" if config["paused"] else "ready_for_observation",
                        "schedule_enabled": config["schedule_enabled"],
                        "latest": latest["summary"] if latest else None,
                        "accounting_storage_reason": storage_reason,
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
        watch = {} if write and args.mode == "observe" else None
        result = run(root, repo, fd, workspace, config, policy, registry, digest,
                   mode=args.mode if args.command == "run" else "observe",
                   trigger=args.trigger if args.command == "run" else "preview", persist=write, view=view, watch=watch)
    # The coordinator domain and the accounting transaction have both exited.
    if watch and watch.get("committed") and watch["committed"] == result.get("run_id"):
        after_observe(root, result, watch, policy, workspace, digest, config, view)
    return result


def after_observe(root, result, watch, policy, workspace, digest, config, view):
    try:
        from storage_watch import publish
        code = publish(root, result, watch, policy, workspace, digest, config)
        if code in {"recorded", "duplicate", "cli_only"}:
            return
    except (Exception, KeyboardInterrupt) as exc:
        code = str(exc) if str(exc) in {"WATCH_CAPACITY", "WATCH_BUSY", "WATCH_UNSAFE",
                                       "WATCH_CORRUPT", "WATCH_INTERRUPTED"} else "WATCH_UNAVAILABLE"
    try:
        if view:
            view.field("Storage Watch", code, "warn")
        else:
            print("Storage Watch:", code, file=sys.stderr)
    except (Exception, KeyboardInterrupt):
        pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("--mode", choices=MODES, default="observe")
    runner.add_argument("--trigger", choices=("manual", "scheduled"), default="manual")
    def display_options(command):
        group = command.add_mutually_exclusive_group()
        group.add_argument("--format", choices=("json", "text", "rich"))
        group.add_argument("--json", dest="format", action="store_const", const="json")
        command.add_argument("--interactive", action="store_true")
    display_options(runner)
    for name in ("preview", "status", "pause", "resume", "schedule-enable", "schedule-disable", "schedule-status"):
        display_options(commands.add_parser(name))
    export = commands.add_parser("export-plan")
    export.add_argument("--plan-id", required=True)
    selected = list(sys.argv[1:] if argv is None else argv)
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        selected, task = task_args(selected, legacy="text" if selected[1:2] == ["run"] else "json")
    args = parser.parse_args(selected)
    args.storage_task = task
    view = None
    if (getattr(args, "trigger", None) != "scheduled" and getattr(args, "format", None) != "json"
            and (task or getattr(args, "format", None) or getattr(args, "interactive", False))):
        from storage_terminal import select
        view = select(args, review=args.command in {"preview", "status"})
    args.view = view
    try:
        result = dispatch(p.ROOT, args)
        if view:
            if args.command.startswith("schedule-") and result.get("scheduler_available"):
                from storage_console import schedule_details
                schedule_details(view, p.ROOT)
            view.show("Maintenance / " + args.command, result)
            if args.command == "status":
                from storage_watch_cli import headline
                headline(view, p.ROOT)
        elif getattr(args, "format", "json") == "text":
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
        error = {"status": "deferred" if busy else "error", "reason_codes": [code], "execution_authorization": False}
        if view:
            view.show("Maintenance / " + args.command, dict(error, status=(
                "busy" if busy else "interrupted" if isinstance(exc, KeyboardInterrupt) else "error")))
        else:
            print(p.canonical(error).decode())
        return 0 if busy else 2


if __name__ == "__main__":
    raise SystemExit(main())
