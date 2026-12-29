"""Workspace-scoped durable Standard application admission, not a quota.

One high-impact producer at a time is deliberately conservative: no competing
unconsumed reservations need to be estimated from sampled filesystem deltas.
An interrupted reservation remains active, even after the process has exited.
Only an exact producer terminal may complete it. P4 qualification journals,
signing and P3 approvals remain separate.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
from pathlib import Path
import os
import re
import uuid

import dev_storage_policy as p
import dev_storage_capacity as capacity
from dev_storage_adapters import LocalObservation
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private, open_member
from dev_storage_planning import now_utc
from dev_storage_qualification_preflight import git
from dev_storage_receipts import atomic_record, exists, lock, open_store, record
from dev_storage_accounting_enforcement import standard_admission

DOMAIN = ".pocketlab-dev/storage-p5/admission"
SLOT = "reservation.json"
VERSION = "pocketlab-lite.dev-storage-producer-reservation/v1"
GIB = 1024 ** 3

# R03 abandonment uses the same admission directory and lock as ordinary
# terminal settlement.  These files are deliberately part of the closed
# publication set; an unknown entry still fences the reservation.
ABANDONMENT_RECEIPT_PREFIX = "abandonment-receipt-"
ABANDONMENT_PENDING = ".next-abandonment"
RETAINED_RECEIPT_PREFIX = "retained-incomplete-receipt-"
RETAINED_PENDING = ".next-retained-incomplete"


def abandonment_receipt_name(reservation_id):
    if not re.fullmatch(r"[a-f0-9]{32}", str(reservation_id)):
        raise p.PolicyError("P5_RESERVATION_ID_INVALID")
    return ABANDONMENT_RECEIPT_PREFIX + reservation_id + ".json"


def retained_receipt_name(reservation_id):
    if not re.fullmatch(r"[a-f0-9]{32}", str(reservation_id)):
        raise p.PolicyError("P5_RESERVATION_ID_INVALID")
    return RETAINED_RECEIPT_PREFIX + reservation_id + ".json"

# Code-owned conservative *planning allowances*, not measured maxima or quotas.
# Include working/staging/output overhead, not only the final P4 artifact.
# Review these envelopes during independent qualification. No CLI peak override.
PEAKS = {
    "docs": (8 * GIB, 200_000),
    "browser": (8 * GIB, 200_000),
    "qualification-controller": (24 * GIB, 600_000),
    "coordinated-runtime": (16 * GIB, 400_000),
    "release-dry-run": (16 * GIB, 300_000),
    "source-package": (10 * GIB, 100_000),
    "cache-generation": (8 * GIB, 200_000),
}

# Entry points use short, stable admission aliases so that older wrappers do
# not have to carry the full registry spelling.  The durable reservation must
# nevertheless retain the exact registered identity (or the explicit
# non-registry release-dry-run boundary) for owner readback.  Keeping this
# mapping in one source location prevents a caller from substituting one
# Playwright or cache route for another merely because their peak envelope is
# shared.
CANONICAL_PRODUCERS = {
    "docs": "pocketlab-lite.docs-playwright",
    "browser": "browser-tests",
    "qualification-controller": "qualification-controller",
    "coordinated-runtime": "coordinated-runtime",
    "release-dry-run": "release-dry-run",
    "source-package": "source-packaging",
    "cache-generation": "developer-tool-cache",
}


def canonical_producer(producer):
    try:
        return CANONICAL_PRODUCERS[producer]
    except (KeyError, TypeError) as exc:
        raise p.PolicyError("P5_PRODUCER_ID_UNSUPPORTED") from exc


@contextmanager
def gate(root, *, create=False, shared=False, allow_pending=False, coordination=True,
         resume_rollover=False):
    root = Path(root).absolute()
    if coordination:
        from dev_storage_r04_coordination import is_enrolled, require_enrolled_coordinator
        if is_enrolled(root):
            require_enrolled_coordinator(root, resume_rollover=resume_rollover)
    LocalObservation(root)
    with absolute_dir(root) as repo:
        workspace = workspace_identity(root, repo)
        if create:
            reject_tracked(root / DOMAIN)
        with ExitStack() as stack:
            try:
                fd = stack.enter_context(relative_dir(repo, DOMAIN, create=create))
            except FileNotFoundError:
                if create:
                    raise
                yield None, workspace
                return
            require_private(fd)
            stack.enter_context(lock(fd, shared=shared))
            with os.scandir(fd) as entries:
                allowed = {SLOT}
                if allow_pending:
                    allowed.update({".next-reservation", ABANDONMENT_PENDING, RETAINED_PENDING})
                for item in entries:
                    valid_receipt = re.fullmatch(
                        r"(?:abandonment-receipt|retained-incomplete-receipt)-[a-f0-9]{32}\.json",
                        item.name)
                    if ((item.name not in allowed and valid_receipt is None)
                            or not item.is_file(follow_symlinks=False)):
                        raise p.PolicyError("P5_RESERVATION_PUBLICATION_UNCERTAIN")
            yield fd, workspace


def current(fd, workspace):
    if fd is None or not exists(fd, SLOT):
        return None
    value = record(fd, SLOT, "p5-producer-reservation", limit=32768)
    if value["workspace"] != workspace:
        raise p.PolicyError("P5_RESERVATION_WORKSPACE_CHANGED")
    if value.get("producer_id") != canonical_producer(value.get("producer")):
        raise p.PolicyError("P5_RESERVATION_PRODUCER_ID_INVALID")
    if value["state"] == "active" and value["terminal_digest"] is not None:
        raise p.PolicyError("P5_RESERVATION_STATE_INVALID")
    if value["state"] == "completed" and value["terminal_digest"] is None:
        raise p.PolicyError("P5_RESERVATION_STATE_INVALID")
    if value["state"] == "abandoned" and (
            value["terminal_digest"] is not None
            or not isinstance(value.get("abandonment_digest"), str)):
        raise p.PolicyError("P5_RESERVATION_STATE_INVALID")
    if value["state"] == "retained_incomplete" and (
            not isinstance(value.get("terminal_digest"), str)
            or not isinstance(value.get("retained_digest"), str)
            or not isinstance(value.get("retained_allocation"), dict)
            or type(value.get("released_bytes")) is not int
            or type(value.get("released_inodes")) is not int):
        raise p.PolicyError("P5_RESERVATION_STATE_INVALID")
    if value["state"] in {"active", "completed", "retained_incomplete"} and value.get("abandonment_digest") is not None:
        raise p.PolicyError("P5_RESERVATION_STATE_INVALID")
    if value["state"] in {"active", "completed", "abandoned"} and value.get("retained_digest") is not None:
        raise p.PolicyError("P5_RESERVATION_STATE_INVALID")
    if "coordination" in value:
        p.validate_schema("p5-r04-local-link", value["coordination"])
    if "recovery" in value:
        from dev_storage_p5_recovery import validate_descriptor
        validate_descriptor(value)
    return value


def publish(fd, value):
    p.validate_schema("p5-producer-reservation", value)
    if exists(fd, SLOT):
        record(fd, SLOT, "p5-producer-reservation", limit=32768)
    name = ".next-reservation"
    if exists(fd, name):
        raise p.PolicyError("P5_RESERVATION_PUBLICATION_UNCERTAIN")
    atomic_record(fd, name, value, limit=32768)
    os.replace(name, SLOT, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


def status(root):
    """Only bounded sanitized coordination facts; never release on observation."""
    coordinated = None
    from dev_storage_r04_coordination import is_enrolled, require_enrolled_coordinator, status as r04_status
    if is_enrolled(root):
        require_enrolled_coordinator(root)
        coordinated = r04_status(root)
        if coordinated.get("status") == "blocked":
            raise p.PolicyError(coordinated["reason_codes"][0])
    with gate(root, shared=True, coordination=False if coordinated is not None else True) as (fd, workspace):
        value = current(fd, workspace)
        if value is None:
            result = {"state": "none", "execution_authorization": False}
        else:
            result = {k: value[k] for k in ("state", "reservation_id", "producer", "producer_id",
                "created_at", "peak_bytes", "peak_inodes", "execution_authorization")}
            if value.get("abandonment_digest") is not None:
                result["abandonment_digest"] = value["abandonment_digest"]
            if value.get("retained_digest") is not None:
                result.update(retained_digest=value["retained_digest"],
                              released_bytes=value["released_bytes"],
                              released_inodes=value["released_inodes"],
                              retained_allocation=value["retained_allocation"])
        if coordinated is not None:
            result["coordination"] = coordinated
        return result


def path_scope(paths):
    paths = sorted({str(Path(path).absolute()) for path in paths})
    if not paths or len(paths) > 16 or any(".." in Path(path).parts for path in paths):
        raise p.PolicyError("P5_PRODUCER_PATH_SCOPE_INVALID")
    return p.digest(paths)


def existing_ancestor(path):
    path = Path(path).absolute()
    if ".." in path.parts:
        raise p.PolicyError("P5_PRODUCER_PATH_SCOPE_INVALID")
    # Never resolve a link into another authority boundary.
    for part in (path, *path.parents):
        if part.is_symlink():
            raise p.PolicyError("P5_PRODUCER_PATH_SYMLINK")
    while not path.exists() and path != path.parent:
        path = path.parent
    if path == Path("/") or not path.is_dir():
        raise p.PolicyError("P5_PRODUCER_PATH_UNPROVEN")
    LocalObservation(path)
    return path


def observations(root, paths, at):
    """Separate actual filesystem and backing-volume observations; never sum."""
    grouped = {}
    physical = {}
    platform = capacity.platform_kind()
    if platform not in {"linux", "wsl2"}:
        raise p.PolicyError("P5_PLATFORM_UNSUPPORTED")
    for candidate in sorted({str(Path(root).absolute()), *[str(Path(x).absolute()) for x in paths]}):
        path = existing_ancestor(candidate)
        with absolute_dir(path) as fd:
            sample = capacity.observation(fd, at, "producer-filesystem")
            if (sample is None or capacity.read_only(fd) is not False
                    or not sample.get("inode_total") or sample.get("inode_free") is None):
                raise p.PolicyError("P5_PRODUCER_CAPACITY_UNPROVEN")
            # Device identity groups same filesystem; mount aliases are not
            # counted as additional capacity.
            key = p.digest({"device": identity(fd)["device"]})
            row = grouped.get(key)
            if row is not None:
                row["free_bytes"] = min(row["free_bytes"], sample["free_bytes"])
                row["free_inodes"] = min(row["free_inodes"], sample["inode_free"])
                row["total_inodes"] = max(row["total_inodes"], sample["inode_total"])
            else:
                grouped[key] = {"filesystem_identity": key, "free_bytes": sample["free_bytes"],
                    "free_inodes": sample["inode_free"], "total_inodes": sample["inode_total"]}
        if platform == "wsl2":
            # Resolve each distinct mapping via the existing P3 Windows adapter.
            mode, windows, distro = capacity._physical_mapping(path)
            mapping = (mode, windows[:3] if windows else distro)
            if mapping not in physical:
                host = capacity.observe_windows_physical(str(path), at=at)
                if (host.get("measurement_status") != "current" or host.get("confidence") != "verified"
                        or not p.fresh(host.get("observed_at"), p.instant(at), 60)
                        or type(host.get("free_bytes")) is not int):
                    raise p.PolicyError("P5_PHYSICAL_CAPACITY_UNPROVEN")
                physical[mapping] = host
    return platform, list(grouped.values()), list(physical.values())


def reserve_floor(b, peak, platform):
    floor = b["large_reserve_bytes"] if peak > b["routine_reserve_bytes"] else b["routine_reserve_bytes"]
    if platform == "wsl2":
        floor = max(floor, b["guest_reserve_bytes"])
    return floor


def assess(root, producer, paths, *, active=None, recheck=False, stage=None, measurement=None, details=None):
    if producer not in PEAKS:
        raise p.PolicyError("P5_PRODUCER_PEAK_UNPROVEN")
    if active and active["state"] == "active" and not recheck:
        return {"status": "blocked", "reason_codes": ["P5_RESERVATION_UNRESOLVED"],
                "reservation_created": False, "execution_authorization": False}
    coordinated = bool(active and active.get("coordination"))
    if coordinated:
        # R02 stage envelopes are advisory until independently qualified for
        # this coordinated route. Never let a sampled demand replace the
        # original code-owned full planning peak.
        stage = None
        measurement = None
    policy = p.load_json(p.CONTRACT / "policy.json")
    p.validate_policy(policy, p.load_json(p.CONTRACT / "producer-registry.json"))
    b = policy["budgets"]
    peak, inodes = PEAKS[producer]
    required_bytes, required_inodes = peak, inodes
    admission_mode = "full-peak"
    at = now_utc()
    platform, rows, hosts = observations(root, paths, at)
    floor = reserve_floor(b, peak, platform)
    reasons = []
    if stage is not None or measurement is not None:
        from dev_storage_r02_measurement import stage_demand
        demand = stage_demand(producer, stage, active or {}, measurement,
                              peak_bytes=peak, peak_inodes=inodes)
        required_bytes = demand["required_bytes"]
        required_inodes = demand["required_inodes"]
        admission_mode = demand["admission_mode"]
        reasons.extend(demand["reason_codes"])
    if recheck:
        # We cannot attribute consumed allocation to a process without P4
        # Enhanced accounting. Recheck the full allowance conservatively.
        # No stale reservation credit and no double counting other producers:
        # the single slot forbids them.
        if sorted(row["filesystem_identity"] for row in rows) != active["filesystems"]:
            raise p.PolicyError("P5_RESERVATION_FILESYSTEM_CHANGED")
    for row in rows:
        inode_floor = (row["total_inodes"] * b["inode_min_free_percent"] + 99) // 100
        if details is not None:
            details.append({"boundary": "filesystem", "free_bytes": row["free_bytes"],
                            "free_inodes": row["free_inodes"], "reserve_bytes": floor,
                            "reserve_inodes": inode_floor})
        standard_admission([row], required_bytes=required_bytes, required_inodes=required_inodes,
                           protected_free_bytes=floor, protected_free_inodes=inode_floor,
                           outstanding_bytes=0, outstanding_inodes=0)
    for host in hosts:
        # Physical backing remains a full-peak demand until an independently
        # bounded host-side envelope exists.  Guest sampling never reduces it.
        if details is not None:
            details.append({"boundary": "physical", "free_bytes": host["free_bytes"],
                            "reserve_bytes": b["host_emergency_bytes"]})
        remaining = host["free_bytes"] - peak
        if remaining < b["host_emergency_bytes"]:
            raise p.PolicyError("P5_PHYSICAL_CAPACITY_INSUFFICIENT")
        if remaining < b["host_preferred_bytes"]:
            reasons.append("P5_PHYSICAL_PREFERRED_TARGET")
    if platform == "wsl2" and not hosts:
        raise p.PolicyError("P5_PHYSICAL_CAPACITY_UNPROVEN")
    return {"status": "warning" if reasons else "proceed", "reason_codes": sorted(set(reasons)),
            "filesystems": sorted(row["filesystem_identity"] for row in rows),
            "peak_bytes": peak, "peak_inodes": inodes,
            "required_bytes": required_bytes, "required_inodes": required_inodes,
            "admission_mode": admission_mode, "stage": stage, "observed_at": at,
            "reservation_created": False, "execution_authorization": False,
            "guarantee": "serialized_managed_application_admission_only"}


def fence_p3(root):
    try:
        with open_store(root) as store, lock(store.domain, shared=True):
            store.require_clear()
    except FileNotFoundError:
        # No P3 domain yet. P3 apply takes the P5 gate before its own lock.
        pass


def slot_fingerprint(workspace, previous):
    """Bind a proposed new controller run to the actual predecessor under this lock."""
    return p.digest([workspace, previous])


def _check_predecessor(expected, workspace, previous):
    if expected is not None and expected != slot_fingerprint(workspace, previous):
        raise p.PolicyError("P5_RESERVATION_PREDECESSOR_CHANGED")


def _reserve_legacy(root, producer, paths, *, scope=None, recovery=False, predecessor=None):
    root = Path(root).absolute()
    paths = tuple(paths)
    path_scope(paths)
    with gate(root, create=True) as (fd, workspace):
        old = current(fd, workspace)
        _check_predecessor(predecessor, workspace, old)
        if old and old["state"] == "active":
            raise p.PolicyError("P5_RESERVATION_UNRESOLVED")
        fence_p3(root)
        decision = assess(root, producer, paths, active=old)
        if decision["status"] == "blocked":
            raise p.PolicyError("P5_RESERVATION_UNRESOLVED")
        token = uuid.uuid4().hex
        value = {"schema_version": VERSION, "reservation_id": token, "workspace": workspace,
                 "producer": producer, "producer_id": canonical_producer(producer),
                 "scope": p.digest(scope or token), "paths": path_scope(paths),
                 "source_head": git(root, "rev-parse", "HEAD"),
                 "source_tree": git(root, "rev-parse", "HEAD^{tree}"),
                 "policy_digest": p.digest(p.load_json(p.CONTRACT / "policy.json")),
                 "created_at": decision["observed_at"], "filesystems": decision["filesystems"],
                 "peak_bytes": decision["peak_bytes"], "peak_inodes": decision["peak_inodes"],
                 "state": "active", "terminal_digest": None, "execution_authorization": False}
        if recovery:
            from dev_storage_p5_recovery import new_descriptor
            value["recovery"] = new_descriptor(value, scope)
        publish(fd, value)
        result = {**decision, "reservation_id": token, "reservation_created": True,
                  "workspace": value["workspace"], "scope": value["scope"],
                  "source_head": value["source_head"], "source_tree": value["source_tree"],
                  "policy_digest": value["policy_digest"], "producer_id": value["producer_id"]}
        if "recovery" in value:
            from dev_storage_p5_recovery import binding_digest
            result["r03_binding_digest"] = binding_digest(value)
        else:
            result["r03_binding_digest"] = None
        return result


def _reserve_coordinated(root, producer, paths, *, scope=None, recovery=False, predecessor=None):
    """Publish R04 before the existing local P5 reservation, never after it."""
    import dev_storage_r04_coordination as r04

    root = Path(root).absolute()
    paths = tuple(paths)
    path_scope(paths)
    # This read-only local check prevents activating shared coordination on top
    # of an unresolved local reservation.  The second check below closes the
    # publication race without ever clearing either claim.
    with gate(root, shared=True, allow_pending=True, coordination=False) as (fd, workspace):
        old = current(fd, workspace)
        _check_predecessor(predecessor, workspace, old)
        if old and old["state"] == "active":
            raise p.PolicyError("P5_R04_LOCAL_RESERVATION_UNRESOLVED")
    fence_p3(root)
    decision = assess(root, producer, paths, active=old)
    if decision["status"] == "blocked":
        raise p.PolicyError("P5_RESERVATION_UNRESOLVED")
    token = uuid.uuid4().hex
    source_head = git(root, "rev-parse", "HEAD")
    source_tree = git(root, "rev-parse", "HEAD^{tree}")
    policy_digest = p.digest(p.load_json(p.CONTRACT / "policy.json"))
    value = {"schema_version": VERSION, "reservation_id": token,
             "workspace": workspace, "producer": producer,
             "producer_id": canonical_producer(producer),
             "scope": p.digest(scope or token), "paths": path_scope(paths),
             "source_head": source_head, "source_tree": source_tree,
             "policy_digest": policy_digest, "created_at": decision["observed_at"],
             "filesystems": decision["filesystems"], "peak_bytes": decision["peak_bytes"],
             "peak_inodes": decision["peak_inodes"], "state": "active",
             "terminal_digest": None, "execution_authorization": False}
    if recovery:
        from dev_storage_p5_recovery import new_descriptor
        value["recovery"] = new_descriptor(value, scope)
    r04.require_enrolled_coordinator(root, resume_rollover=True)
    r04.write_local_intent(root, value)
    try:
        shared = r04.prepare(root, producer=producer, scope=value["scope"],
                             local_reservation_id=token, source_head=source_head,
                             source_tree=source_tree, policy_digest=policy_digest,
                             filesystems=value["filesystems"])
    except p.PolicyError as exc:
        if str(exc) == "P5_R04_SHARED_SLOT_BUSY":
            r04.retire_refused_intent(root, token)
        raise
    value["coordination"] = {
        "schema_version": r04.LOCAL_LINK_VERSION,
        "domain_id": shared["domain_id"],
        "transaction_id": shared["transaction_id"],
        "state": "local_published",
    }
    # The shared prepared claim remains durable if anything in this local
    # publication fails.  No exception path deletes or force-clears it.
    with gate(root, create=True, coordination=False) as (fd, workspace):
        old = current(fd, workspace)
        _check_predecessor(predecessor, workspace, old)
        if old and old["state"] == "active":
            raise p.PolicyError("P5_R04_LOCAL_RESERVATION_UNRESOLVED")
        fence_p3(root)
        publish(fd, value)
    linked = r04.link_local(root, shared["transaction_id"])
    r04.update_local_intent(root, {**value, "coordination": value["coordination"]},
                            state="local_published")
    result = {**decision, "reservation_id": token, "reservation_created": True,
              "workspace": value["workspace"], "scope": value["scope"],
              "source_head": source_head, "source_tree": source_tree,
              "policy_digest": policy_digest, "producer_id": value["producer_id"],
              "r04_transaction_id": linked["transaction_id"],
              "r04_domain_id": linked["domain_id"]}
    if "recovery" in value:
        from dev_storage_p5_recovery import binding_digest
        result["r03_binding_digest"] = binding_digest(value)
    else:
        result["r03_binding_digest"] = None
    result["coordination"] = value["coordination"]
    return result


def reserve(root, producer, paths, *, scope=None, recovery=False, predecessor=None):
    from dev_storage_r04_coordination import is_enrolled
    options = {} if predecessor is None else {"predecessor": predecessor}
    if is_enrolled(root):
        return _reserve_coordinated(root, producer, paths, scope=scope, recovery=recovery, **options)
    return _reserve_legacy(root, producer, paths, scope=scope, recovery=recovery, **options)


def exact(value, producer, token, scope):
    if (not value or value["state"] != "active" or value["producer"] != producer
            or value.get("producer_id") != canonical_producer(producer)
            or value["reservation_id"] != token or value["scope"] != p.digest(scope or token)):
        raise p.PolicyError("P5_RESERVATION_BINDING_INVALID")


def recheck(root, producer, token, paths, *, scope=None, stage=None, measurement=None):
    with gate(root, shared=True, resume_rollover=True) as (fd, workspace):
        value = current(fd, workspace)
        exact(value, producer, token, scope)
        if (value["paths"] != path_scope(paths)
                or value["source_head"] != git(root, "rev-parse", "HEAD")
                or value["source_tree"] != git(root, "rev-parse", "HEAD^{tree}")
                or value["policy_digest"] != p.digest(p.load_json(p.CONTRACT / "policy.json"))):
            raise p.PolicyError("P5_RESERVATION_SOURCE_CHANGED")
        result = assess(root, producer, paths, active=value, recheck=True,
                        stage=stage, measurement=measurement)
    coordination = value.get("coordination")
    if coordination is not None:
        from dev_storage_r04_coordination import mark_executing
        mark_executing(root, coordination["transaction_id"])
        import dev_storage_r04_coordination as r04
        r04.update_local_intent(root, value, state="executing")
    return result


def complete(root, producer, token, terminal, *, scope=None):
    """Internal producer terminal callback; no public generic release command."""
    if token is None:
        return
    if not isinstance(terminal, dict) or not terminal:
        raise p.PolicyError("P5_RESERVATION_TERMINAL_REQUIRED")
    coordination = None
    with gate(root, resume_rollover=True) as (fd, workspace):
        value = current(fd, workspace)
        exact(value, producer, token, scope)
        if producer != "release-dry-run" and terminal.get("run_id") != scope:
            raise p.PolicyError("P5_RESERVATION_TERMINAL_RUN_CHANGED")
        if "recovery" in value:
            from dev_storage_p5_recovery import settle_locked
            settle_locked(root, fd, value, normal_terminal=terminal)
        else:
            value.update(state="completed", terminal_digest=p.digest(terminal))
            publish(fd, value)
        coordination = value.get("coordination")
    if coordination is not None:
        import dev_storage_r04_coordination as r04
        with gate(root, shared=True, coordination=False) as (fd, workspace):
            completed = current(fd, workspace)
        r04.update_local_intent(root, completed, state="completed")
        from dev_storage_r04_coordination import settle
        settle(root, coordination["transaction_id"])
        settled = {**completed,
                   "coordination": {**coordination, "state": "completed"}}
        r04.update_local_intent(root, settled, state="completed")
        r04.retire_obsolete_intents(root)


@contextmanager
def lifecycle_guard(root, *, operation_id=None):
    """Lock order: P5 admission, P3 domain, then existing producer locks."""
    from dev_storage_qualification_authority import current as qualification
    if Path(root) != p.ROOT or qualification() is not None:
        yield
        return
    from dev_storage_r04_coordination import is_enrolled, lifecycle as coordinated_lifecycle
    if is_enrolled(root):
        with coordinated_lifecycle(root, operation_id=operation_id):
            yield
        return
    with gate(root, create=True) as (fd, workspace):
        value = current(fd, workspace)
        if value and value["state"] == "active":
            raise p.PolicyError("P5_RESERVATION_UNRESOLVED")
        yield


P4_LANES = {
    "docs": ("docs", "pocketlab-lite.docs-playwright"),
    "browser": ("browser", "browser-tests"),
    "qualification-controller": ("controller", "qualification-controller"),
    "coordinated-runtime": ("runtime", "coordinated-runtime"),
    "source-package": ("package", "source-packaging"),
    "cache-generation": (("cache-github", "cache-pypi"), "developer-tool-cache"),
}


def qualification_reservation(root, producer, paths):
    """Reuse an existing exact P4 Standard accounting reservation.

    The environment locates evidence only. It cannot create a reservation or
    grant lifecycle authority. The independent case runner retains ownership
    of the journal and terminal transition.
    """
    import sqlite3
    from dev_storage_accounting_journal import MANAGED_JOURNAL_VERSION
    from dev_storage_accounting_enforcement import _mount_type
    from dev_storage_qualification_preflight import preflight
    transport = os.environ.get("POCKETLAB_P4_STANDARD_RESERVATION")
    if transport is None:
        return None
    if len(transport) > 4096 or producer not in P4_LANES:
        raise p.PolicyError("P5_P4_RESERVATION_TRANSPORT_INVALID")
    try:
        envelope = p.decode(transport.encode("ascii"))
        if set(envelope) != {"journal", "reservation_id"}:
            raise p.PolicyError("P5_P4_RESERVATION_TRANSPORT_INVALID")
        journal = Path(envelope["journal"])
        token = envelope["reservation_id"]
        lanes, producer_id = P4_LANES[producer]
        lane = os.environ.get("POCKETLAB_P4_REAL_CASE")
        if (lane not in ((lanes,) if isinstance(lanes, str) else lanes)
                or not root.name.startswith("pocketlab-p4-qualification-")
                or not journal.is_absolute() or journal.is_relative_to(root)
                or not re.fullmatch(r"[a-f0-9]{32}", token)):
            raise p.PolicyError("P5_P4_RESERVATION_SCOPE_INVALID")
        with absolute_dir(root) as root_fd:
            require_private(root_fd)
        source = preflight(root, os.environ["POCKETLAB_P4_EXPECTED_HEAD"],
            os.environ["POCKETLAB_P4_EXPECTED_BRANCH"],
            expected_tree=os.environ["POCKETLAB_P4_EXPECTED_TREE"],
            expected_workspace=os.environ["POCKETLAB_P4_EXPECTED_WORKSPACE"],
            expected_contracts=os.environ["POCKETLAB_P4_EXPECTED_CONTRACTS"])
        with absolute_dir(journal.parent) as fd:
            require_private(fd)
            with ExitStack() as stack:
                handles = [stack.enter_context(open_member(fd, journal.name, private=True))]
                # The writer has already initialized WAL and shared memory.
                # A missing/unsafe sidecar is not an invitation to create one.
                for suffix in ("-wal", "-shm"):
                    handles.append(stack.enter_context(open_member(fd, journal.name + suffix, private=True)))
                connection = sqlite3.connect(journal.as_uri() + "?mode=ro", uri=True, timeout=1)
                try:
                    connection.execute("PRAGMA query_only=ON")
                    metadata = connection.execute("SELECT value FROM managed_metadata WHERE name='identity'").fetchone()
                    row = connection.execute(
                        "SELECT state,binding_digest,binding,boundaries,expires_at FROM managed_reservations WHERE reservation_id=?",
                        (token,)).fetchone()
                finally:
                    connection.close()
                for handle, name in zip(handles, (journal.name, journal.name + "-wal", journal.name + "-shm")):
                    with open_member(fd, name, private=True) as again:
                        if identity(handle) != identity(again):
                            raise p.PolicyError("P5_P4_RESERVATION_JOURNAL_CHANGED")
        if (not metadata or p.decode(metadata[0].encode()) !=
                {"schema_version": MANAGED_JOURNAL_VERSION, "profile": "standard"}
                or not row or row[0] != "executing"
                or p.instant(row[4]) <= p.instant(now_utc())):
            raise p.PolicyError("P5_P4_RESERVATION_NOT_ACTIVE")
        binding = p.decode(row[2].encode())
        boundaries = p.decode(row[3].encode())
        if (p.digest(binding) != row[1] or binding.get("workspace") != source["workspace"]
                or binding.get("source_head") != source["source_head"]
                or binding.get("source_tree") != source["source_tree"]
                or binding.get("producer_id") != producer_id
                or binding.get("case_id") != os.environ.get("POCKETLAB_P4_CASE_ID")
                or binding.get("assurance_profile") != "standard"):
            raise p.PolicyError("P5_P4_RESERVATION_BINDING_INVALID")
        known = {item["filesystem_identity"] for item in boundaries
                 if item.get("required_bytes", 0) > 0 and item.get("required_inodes", 0) > 0}
        if known != set(binding["filesystem_identities"]):
            raise p.PolicyError("P5_P4_RESERVATION_BOUNDARIES_INVALID")
        for path in [root, *paths]:
            ancestor = existing_ancestor(path)
            with absolute_dir(ancestor) as fd:
                mount, fs_type = _mount_type(ancestor)
                observed = p.digest({"device": identity(fd)["device"], "mount": mount, "filesystem_type": fs_type})
                if observed not in known:
                    raise p.PolicyError("P5_P4_RESERVATION_FILESYSTEM_UNCOVERED")
        return {"producer": producer, "status": "proceed", "reason_codes": [],
                "reservation_id": None, "qualification_reservation_id": token,
                "reservation_created": False, "execution_authorization": False,
                "guarantee": "existing_p4_standard_development_reservation"}
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, p.PolicyError):
            raise
        raise p.PolicyError("P5_P4_RESERVATION_UNAVAILABLE") from exc
