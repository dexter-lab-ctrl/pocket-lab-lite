"""Bounded sampled producer measurement for P5 R02.

R02 is deliberately separate from the immutable P5 admission slot.  This
module records a small, private transition history and exposes a pure stage
envelope decision.  It never authorizes execution, settles a reservation, or
scans a shared cache, a workspace, or an arbitrary temporary directory.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import os
import re
import stat
import time
import uuid
from pathlib import Path

import dev_storage_capacity as capacity
import dev_storage_policy as p
from dev_storage_fs import (absolute_dir, identity, mount_id, open_member, read_bounded,
                            relative_dir, require_private)
from dev_storage_planning import now_utc
from dev_storage_receipts import atomic_bytes, atomic_record, exists, lock, record


DOMAIN = ".pocketlab-dev/storage-p5/r02-measurements"
SLOT = "latest.json"
VERSION = "pocketlab-lite.dev-storage-r02-measurement/v1"
HISTORY = "history"
PENDING = ".next-rollover"
ROLLOVER_SUFFIX = ".rollover.json"
ROLLOVER_VERSION = "pocketlab-lite.dev-storage-r02-measurement-rollover/v1"
ROLLOVER_PENDING_VERSION = "pocketlab-lite.dev-storage-r02-measurement-rollover-pending/v1"
ROLLOVER_REASON = "P5_R02_HISTORICAL_SETTLEMENT_VERIFIED"
PEAK_SEMANTICS = "sampled_transition_high_water"
MAX_SAMPLES = 16
MAX_ENTRIES = 8192
MAX_DEPTH = 16
MAX_SECONDS = 1.5
MAX_RECORD = 256 * 1024
MAX_HISTORY = 128
GIB = 1024 ** 3

PRODUCERS = frozenset({
    "docs", "browser", "source-package", "cache-generation",
    "qualification-controller", "coordinated-runtime", "release-dry-run",
})

# These are closed, source-owned stage identifiers.  A caller cannot submit a
# byte or inode envelope.  ``bounded`` is false where the producer's current
# ownership contract does not expose a replayable exact run root at the
# admission boundary; those stages intentionally fall back to the R01/P5
# conservative peak.
STAGE_ENVELOPES = {
    "docs:finalization": {"producer": "docs", "bytes": 64 * 1024 ** 2, "inodes": 32_000, "bounded": True},
    "browser:finalization": {"producer": "browser", "bytes": 64 * 1024 ** 2, "inodes": 32_000, "bounded": True},
    "source-package:publication": {"producer": "source-package", "bytes": 128 * 1024 ** 2, "inodes": 32_000, "bounded": True},
    "cache-generation:github-publication": {"producer": "cache-generation", "bytes": 128 * 1024 ** 2, "inodes": 32_000, "bounded": True},
    "cache-generation:pypi-publication": {"producer": "cache-generation", "bytes": 128 * 1024 ** 2, "inodes": 32_000, "bounded": True},
    "qualification-controller:finalization": {"producer": "qualification-controller", "bytes": 0, "inodes": 0, "bounded": False},
    "coordinated-runtime:finalization": {"producer": "coordinated-runtime", "bytes": 0, "inodes": 0, "bounded": False},
    "release-dry-run:publication": {"producer": "release-dry-run", "bytes": 128 * 1024 ** 2, "inodes": 32_000, "bounded": True},
}

CANONICAL_PRODUCERS = {
    "docs": "pocketlab-lite.docs-playwright",
    "browser": "browser-tests",
    "qualification-controller": "qualification-controller",
    "coordinated-runtime": "coordinated-runtime",
    "release-dry-run": "release-dry-run",
    "source-package": "source-packaging",
    "cache-generation": "developer-tool-cache",
}

_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}$")
_HEX = re.compile(r"^[a-f0-9]{32}$")
_DIGEST = re.compile(r"^[a-f0-9]{64}$")
_ROLLOVER_HISTORY_NAME = re.compile(r"^[a-f0-9]{32}(?:\.rollover)?\.json$")
_BINDING_KEYS = ("reservation_id", "workspace", "producer", "producer_id", "scope",
                 "source_head", "source_tree", "policy_digest", "r03_binding_digest")


def _reason(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,159}", value) else "P5_R02_MEASUREMENT_UNAVAILABLE"


def _safe_run_id(scope, producer):
    value = scope[0] if producer == "release-dry-run" and isinstance(scope, list) and scope else scope
    if isinstance(value, str) and _RUN_ID.fullmatch(value):
        return value
    return None


def _candidate_roots(root, producer, scope):
    """Return only canonical producer-owned run roots; never use caller paths."""
    root = Path(root).absolute()
    run = _safe_run_id(scope, producer)
    if run is None:
        return []
    candidates = {
        "browser": root / ".pocketlab-dev/browser-runs" / run,
        "source-package": root / ".pocketlab-dev/releases/p4-developer-packages" / run,
        "cache-generation": root / ".pocketlab-dev/tools/p4-cache-generations" / run,
        "qualification-controller": root / ".pocketlab-dev/qualification-runs" / run,
        "docs": root / ".pocketlab-dev/validation/docs-scratch/runs" / run,
        "release-dry-run": root / ".pocketlab-dev/releases" / run,
    }
    # The coordinated runner creates a random private root below the system
    # temporary directory and removes it at terminal cleanup.  It is therefore
    # intentionally not guessed or recursively discovered by R02.
    candidate = candidates.get(producer)
    if candidate is None:
        return []
    for component in (candidate, *candidate.parents):
        if component.exists() and component.is_symlink():
            return []
    return [candidate] if candidate.is_dir() else []


def _add_object(info, seen, records, counters, logical, mount):
    key = (info.st_dev, info.st_ino, mount)
    if key in seen:
        counters["overlap"] = True
        return
    seen.add(key)
    counters["apparent"] += int(info.st_size)
    counters["allocated"] += int(info.st_blocks) * 512
    counters["inodes"] += 1
    records.append([logical, mount, int(info.st_size), int(info.st_blocks), int(info.st_mode), int(info.st_nlink)])


def _measure_fd(fd, root_fd, *, logical, depth, deadline, seen, records, counters):
    if time.monotonic() > deadline:
        counters["reasons"].add("P5_R02_MEASUREMENT_LIMIT")
        return
    if depth > MAX_DEPTH or counters["entries"] >= MAX_ENTRIES:
        counters["reasons"].add("P5_R02_MEASUREMENT_LIMIT")
        return
    info = os.fstat(fd)
    native_mount = mount_id(fd)
    if info.st_dev != os.fstat(root_fd).st_dev or native_mount != mount_id(root_fd):
        counters["reasons"].add("P5_R02_MOUNT_BOUNDARY")
        return
    counters["entries"] += 1
    if not stat.S_ISDIR(info.st_mode) and info.st_nlink != 1:
        counters["reasons"].add("P5_R02_HARDLINK_AMBIGUITY")
    _add_object(info, seen, records, counters, logical, native_mount)
    if not stat.S_ISDIR(info.st_mode):
        return
    try:
        # Consume one directory entry at a time.  Do not materialize or sort a
        # directory listing: the global entry and deadline fences must be
        # checked before another member is opened or retained.
        with os.scandir(fd) as entries:
            for item in entries:
                counters["enumerated"] += 1
                if (counters["enumerated"] > MAX_ENTRIES
                        or counters["entries"] >= MAX_ENTRIES
                        or time.monotonic() > deadline):
                    counters["reasons"].add("P5_R02_MEASUREMENT_LIMIT")
                    return
                name = item.name
                if not isinstance(name, str) or not name or "/" in name or name in {".", ".."}:
                    counters["reasons"].add("P5_R02_MEMBER_INVALID")
                    continue
                try:
                    before = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    if stat.S_ISLNK(before.st_mode):
                        counters["reasons"].add("P5_R02_SYMLINK_UNFOLLOWED")
                        continue
                    is_dir = stat.S_ISDIR(before.st_mode)
                    with open_member(fd, name, directory=is_dir, metadata_only=True) as child:
                        after = os.fstat(child)
                        if not is_dir and after.st_nlink != 1:
                            counters["reasons"].add("P5_R02_HARDLINK_AMBIGUITY")
                        _measure_fd(child, root_fd, logical=logical + "/" + name, depth=depth + 1,
                                    deadline=deadline, seen=seen, records=records, counters=counters)
                except (OSError, p.PolicyError):
                    counters["reasons"].add("P5_R02_MEMBER_UNAVAILABLE")
    except OSError:
        counters["reasons"].add("P5_R02_DIRECTORY_UNREADABLE")


def _measure_roots(roots):
    started = time.monotonic()
    deadline = started + MAX_SECONDS
    counters = {"entries": 0, "enumerated": 0, "apparent": 0, "allocated": 0, "inodes": 0,
                "overlap": False, "reasons": set()}
    seen, records, root_identities, filesystems = set(), [], [], []
    for root in roots:
        if time.monotonic() > deadline:
            counters["reasons"].add("P5_R02_MEASUREMENT_LIMIT")
            break
        try:
            with absolute_dir(root) as fd:
                bound = identity(fd)
                root_identities.append(p.digest(bound))
                filesystems.append(p.digest({"device": bound["device"], "mount": bound["mount"]}))
                _measure_fd(fd, fd, logical=".", depth=0, deadline=deadline, seen=seen,
                            records=records, counters=counters)
        except (OSError, p.PolicyError):
            counters["reasons"].add("P5_R02_ROOT_UNAVAILABLE")
    complete = not counters["reasons"]
    return {
        "status": "complete" if complete else "incomplete",
        "apparent_bytes": counters["apparent"] if records else None,
        "allocated_bytes": counters["allocated"] if records else None,
        "unique_inodes": counters["inodes"] if records else None,
        "entries": counters["entries"],
        "root_count": len(root_identities),
        "root_identities": sorted(root_identities),
        "filesystem_identities": sorted(set(filesystems)),
        "fingerprint": p.digest(records) if records else None,
        "reasons": sorted(counters["reasons"] | ({"P5_R02_OVERLAP_OR_HARDLINK"} if counters["overlap"] else set())),
        "elapsed_ms": min(60_000, int((time.monotonic() - started) * 1000)),
    }


def _capacity(root, at):
    try:
        raw = capacity.workspace_observation(root, at)
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError) as exc:
        return {"platform": capacity.platform_kind(), "guest": None, "physical_host": None,
                "physical_host_status": "unknown_required", "reason_code": _reason(str(exc))}
    def row(value):
        if not isinstance(value, dict):
            return None
        return {key: value.get(key) for key in (
            "free_bytes", "inode_total", "inode_free", "observed_at", "measurement_status",
            "confidence", "filesystem", "mode", "volume_identity", "backing_identity")}
    return {"platform": raw.get("platform"), "guest": row(raw.get("guest") or raw.get("source")),
            "physical_host": row(raw.get("physical_host")),
            "physical_host_status": raw.get("physical_host_status"),
            "reason_code": raw.get("physical_host_error")}


def _sample(at, event, measured):
    return {"at": p.utc(at), "event": event, **measured}


def _binding(root, producer, reservation, scope):
    if producer not in PRODUCERS or not isinstance(reservation, dict):
        raise p.PolicyError("P5_R02_BINDING_UNAVAILABLE")
    token = reservation.get("reservation_id")
    if not isinstance(token, str) or not _HEX.fullmatch(token):
        raise p.PolicyError("P5_R02_BINDING_UNAVAILABLE")
    expected = {
        "workspace": reservation.get("workspace"), "producer": producer,
        "producer_id": CANONICAL_PRODUCERS[producer], "scope": reservation.get("scope"),
        "source_head": reservation.get("source_head"), "source_tree": reservation.get("source_tree"),
        "policy_digest": reservation.get("policy_digest"), "reservation_id": token,
        "r03_binding_digest": reservation.get("r03_binding_digest"),
    }
    if any(not isinstance(value, str) for key, value in expected.items()
           if key != "r03_binding_digest"):
        raise p.PolicyError("P5_R02_BINDING_UNAVAILABLE")
    if expected["r03_binding_digest"] is not None and not _DIGEST.fullmatch(expected["r03_binding_digest"]):
        raise p.PolicyError("P5_R02_BINDING_INVALID")
    if not _DIGEST.fullmatch(expected["workspace"]) or not _DIGEST.fullmatch(expected["scope"]):
        raise p.PolicyError("P5_R02_BINDING_INVALID")
    if not re.fullmatch(r"[a-f0-9]{40,64}", expected["source_head"]) or not re.fullmatch(r"[a-f0-9]{40,64}", expected["source_tree"]):
        raise p.PolicyError("P5_R02_BINDING_INVALID")
    if not _DIGEST.fullmatch(expected["policy_digest"]):
        raise p.PolicyError("P5_R02_BINDING_INVALID")
    expected_scope = p.digest(scope or token)
    if expected["scope"] != expected_scope:
        raise p.PolicyError("P5_R02_BINDING_CHANGED")
    return expected | {"root": str(Path(root).absolute())}


def _binding_view(value):
    return {key: value.get(key) for key in _BINDING_KEYS}


def _binding_changed(old, new):
    return any(
        old.get(key) != new.get(key)
        and not (key == "r03_binding_digest" and old.get(key) is None)
        for key in _BINDING_KEYS
    )


def _raw_sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def _require_history(history):
    count = 0
    with os.scandir(history) as entries:
        for item in entries:
            count += 1
            if count > MAX_HISTORY * 2:
                raise p.PolicyError("P5_R02_HISTORY_CAPACITY")
            if not _ROLLOVER_HISTORY_NAME.fullmatch(item.name) \
                    or not item.is_file(follow_symlinks=False):
                raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")


def _require_only_slot(domain):
    """Reject uncertain publication contents while allowing bounded history."""
    with os.scandir(domain) as entries:
        for item in entries:
            if item.name == SLOT:
                if not item.is_file(follow_symlinks=False):
                    raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")
                continue
            if item.name == PENDING:
                if not item.is_file(follow_symlinks=False):
                    raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")
                continue
            if item.name == HISTORY:
                if not item.is_dir(follow_symlinks=False):
                    raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")
                with relative_dir(domain, HISTORY, private=True) as history:
                    _require_history(history)
                continue
            if item.name.startswith(".partial-"):
                raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")
            raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")


def _write_latest_locked(domain, value):
    temporary = ".partial-" + uuid.uuid4().hex
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=domain)
    try:
        raw = p.canonical(value) + b"\n"
        if len(raw) > MAX_RECORD:
            raise p.PolicyError("P5_R02_RECORD_LIMIT")
        pending = memoryview(raw)
        while pending:
            written = os.write(descriptor, pending)
            if written <= 0:
                raise OSError("R02 record write made no progress")
            pending = pending[written:]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.replace(temporary, SLOT, src_dir_fd=domain, dst_dir_fd=domain)
    os.fsync(domain)


def _write_latest(root, value):
    with absolute_dir(root) as repo:
        # Existing P5/P4 parents may predate R02 and are not necessarily
        # private themselves.  The R02 leaf is the custody boundary.
        with relative_dir(repo, DOMAIN, create=True) as domain:
            require_private(domain)
            with lock(domain):
                _require_only_slot(domain)
                _write_latest_locked(domain, value)


def _read_latest(root):
    try:
        with absolute_dir(root) as repo:
            try:
                with relative_dir(repo, DOMAIN) as domain:
                    require_private(domain)
                    with lock(domain, shared=True):
                        _require_only_slot(domain)
                        try:
                            value = record(domain, SLOT, "p5-r02-measurement", limit=MAX_RECORD)
                        except FileNotFoundError:
                            return None
                        return value
            except FileNotFoundError:
                return None
    except FileNotFoundError:
        return None


def _read_pending(root):
    try:
        with absolute_dir(root) as repo:
            with relative_dir(repo, DOMAIN) as domain:
                require_private(domain)
                with lock(domain, shared=True):
                    _require_only_slot(domain)
                    if not exists(domain, PENDING):
                        return None
                    return record(domain, PENDING,
                                  "p5-r02-measurement-rollover-pending", limit=MAX_RECORD)
    except FileNotFoundError:
        return None


def _historical_error(code="P5_R02_HISTORICAL_SETTLEMENT_UNPROVEN"):
    raise p.PolicyError(code)


def _read_retained_receipt(root, historical):
    import dev_storage_reservation as reservations

    try:
        with reservations.gate(root, shared=True, allow_pending=True,
                               coordination=False) as (fd, _workspace):
            if fd is None:
                _historical_error()
            name = reservations.retained_receipt_name(historical["reservation_id"])
            if not exists(fd, name):
                _historical_error()
            receipt = record(fd, name, "p5-r03-retained-incomplete-receipt")
    except (OSError, KeyError, TypeError, ValueError, p.PolicyError) as exc:
        if isinstance(exc, p.PolicyError) and str(exc) == "P5_R02_HISTORICAL_SETTLEMENT_UNPROVEN":
            raise
        _historical_error()
    if (receipt["reservation_id"] != historical["reservation_id"]
            or receipt["producer_id"] != historical["producer_id"]
            or receipt["producer_run_id"] != historical.get("run_id")
            or receipt["disposition"] != "retained_incomplete"
            or receipt["execution_authorization"] is not False
            or receipt["successful_completion_established"] is not False
            or receipt["physical_reclamation_claim"] is not False):
        _historical_error("P5_R02_HISTORICAL_BINDING_CHANGED")
    return name, receipt


def _read_r04_terminal(root, receipt):
    import dev_storage_r04_coordination as r04

    transaction_id = receipt.get("transaction_id")
    if not isinstance(transaction_id, str) or not _HEX.fullmatch(transaction_id):
        _historical_error()
    state = r04.status(root)
    if (state.get("status") != "ready"
            or state.get("transaction_id") == transaction_id
            and state.get("state") not in {"completed", "retained_incomplete"}):
        _historical_error()
    try:
        value = r04.reconcile(root, transaction_id)
    except (OSError, KeyError, TypeError, ValueError, p.PolicyError):
        _historical_error()
    if (not isinstance(value, dict)
            or value.get("transaction_id") != transaction_id
            or value.get("state") != "retained_incomplete"
            or value.get("local_reservation_id") != receipt["reservation_id"]
            or value.get("terminal_digest") != receipt["terminal_digest"]
            or value.get("retained_digest") != p.digest(receipt)
            or value.get("execution_authorization") is not False):
        _historical_error("P5_R02_HISTORICAL_BINDING_CHANGED")
    return value


def _verify_historical_settlement(root, historical, raw):
    try:
        decoded = p.decode(raw)
        p.validate_schema("p5-r02-measurement", decoded)
    except (OSError, KeyError, TypeError, ValueError, p.PolicyError):
        _historical_error("P5_R02_HISTORICAL_MEASUREMENT_INVALID")
    if decoded != historical:
        _historical_error("P5_R02_HISTORICAL_MEASUREMENT_CHANGED")
    if historical.get("event") not in {"admission", "transition", "stage_recheck"}:
        _historical_error("P5_R02_HISTORICAL_STATE_UNSUPPORTED")
    receipt_name, receipt = _read_retained_receipt(root, historical)
    coordination = _read_r04_terminal(root, receipt)
    for key in ("reservation_id", "workspace", "producer", "producer_id", "scope",
                "source_head", "source_tree", "policy_digest"):
        coordinated_key = "local_reservation_id" if key == "reservation_id" else key
        if coordination.get(coordinated_key) != historical[key]:
            _historical_error("P5_R02_HISTORICAL_BINDING_CHANGED")
    core = {
        "schema_version": ROLLOVER_VERSION,
        "historical_reservation_id": historical["reservation_id"],
        "historical_binding": _binding_view(historical),
        "historical_measurement_digest": p.digest(historical),
        "historical_measurement_bytes_sha256": _raw_sha256(raw),
        "historical_sequence": historical["sequence"],
        "historical_event": historical["event"],
        "r03_receipt_name": receipt_name,
        "r03_receipt_digest": p.digest(receipt),
        "r03_disposition": receipt["disposition"],
        "r04_transaction_id": coordination["transaction_id"],
        "r04_record_name": coordination["transaction_id"] + ".json",
        "r04_record_digest": p.digest(coordination),
        "r04_state": coordination["state"],
        "r04_terminal_digest": coordination["terminal_digest"],
        "r04_r03_binding_digest": coordination["r03_binding_digest"],
        "reason_code": ROLLOVER_REASON,
        "execution_authorization": False,
    }
    core["disposition_id"] = p.digest({key: value for key, value in core.items()
                                        if key != "schema_version"})
    p.validate_schema("p5-r02-measurement-rollover", core)
    return core


def _same_rollover_core(left, right):
    keys = ("disposition_id", "historical_reservation_id", "historical_binding",
            "historical_measurement_digest", "historical_measurement_bytes_sha256",
            "historical_sequence", "historical_event", "r03_receipt_name",
            "r03_receipt_digest", "r03_disposition", "r04_transaction_id",
            "r04_record_name", "r04_record_digest", "r04_state",
            "r04_terminal_digest", "r04_r03_binding_digest", "reason_code",
            "execution_authorization")
    return all(left.get(key) == right.get(key) for key in keys)


def _publish_rollover_evidence(domain, core, raw):
    with relative_dir(domain, HISTORY, create=True, private=True) as history:
        _require_history(history)
        measurement_name = core["historical_reservation_id"] + ".json"
        if exists(history, measurement_name):
            if read_bounded(history, measurement_name, MAX_RECORD) != raw:
                _historical_error("P5_R02_HISTORICAL_MEASUREMENT_CHANGED")
        else:
            atomic_bytes(history, measurement_name, raw, limit=MAX_RECORD)
        disposition_name = core["historical_reservation_id"] + ROLLOVER_SUFFIX
        if exists(history, disposition_name):
            existing = record(history, disposition_name,
                              "p5-r02-measurement-rollover", limit=MAX_RECORD)
            if not _same_rollover_core(existing, core):
                _historical_error("P5_R02_ROLLOVER_CONFLICT")
        else:
            atomic_record(history, disposition_name, core,
                          schema="p5-r02-measurement-rollover", limit=MAX_RECORD)
        _require_history(history)


def _resume_rollover_locked(root, domain, pending):
    new_record = pending["new_record"]
    p.validate_schema("p5-r02-measurement", new_record)
    historical_name = pending["historical_reservation_id"] + ".json"
    historical_raw = None
    try:
        with relative_dir(domain, HISTORY, private=True) as history:
            if exists(history, historical_name):
                historical_raw = read_bounded(history, historical_name, MAX_RECORD)
    except FileNotFoundError:
        pass
    if historical_raw is None:
        # The pending marker is published before the historical copy.  If the
        # process stops in any window before that copy is durable, the latest
        # slot must still contain the exact historical record. Reconstruct from
        # that slot and let the normal digest/binding checks below prove it
        # before publishing history.
        historical_raw = read_bounded(domain, SLOT, MAX_RECORD)
        if (_raw_sha256(historical_raw) != pending["historical_measurement_bytes_sha256"]
                or p.digest(p.decode(historical_raw)) != pending["historical_measurement_digest"]):
            _historical_error("P5_R02_HISTORICAL_MEASUREMENT_MISSING")
    historical = p.decode(historical_raw)
    verified = _verify_historical_settlement(root, historical, historical_raw)
    if not _same_rollover_core(verified, pending):
        _historical_error("P5_R02_ROLLOVER_CONFLICT")
    _publish_rollover_evidence(domain, verified, historical_raw)
    latest_raw = read_bounded(domain, SLOT, MAX_RECORD)
    latest = p.decode(latest_raw)
    p.validate_schema("p5-r02-measurement", latest)
    if latest != new_record:
        if (p.digest(latest) != pending["historical_measurement_digest"]
                or _raw_sha256(latest_raw) != pending["historical_measurement_bytes_sha256"]):
            _historical_error("P5_R02_ROLLOVER_CONFLICT")
        _write_latest_locked(domain, new_record)
    if exists(domain, PENDING):
        os.unlink(PENDING, dir_fd=domain)
        os.fsync(domain)
    return new_record


def _resume_rollover(root, binding):
    pending = _read_pending(root)
    if pending is None:
        return None
    if _binding_view(pending["new_record"]) != _binding_view(binding):
        raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")
    with absolute_dir(root) as repo:
        with relative_dir(repo, DOMAIN) as domain:
            require_private(domain)
            with lock(domain):
                _require_only_slot(domain)
                current = record(domain, PENDING,
                                 "p5-r02-measurement-rollover-pending", limit=MAX_RECORD)
                if current != pending:
                    raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")
                return _resume_rollover_locked(root, domain, pending)


def _rollover(root, historical, new_record):
    with absolute_dir(root) as repo:
        with relative_dir(repo, DOMAIN, create=True) as domain:
            require_private(domain)
            with lock(domain):
                _require_only_slot(domain)
                latest_raw = read_bounded(domain, SLOT, MAX_RECORD)
                latest = p.decode(latest_raw)
                p.validate_schema("p5-r02-measurement", latest)
                if latest != historical:
                    raise p.PolicyError("P5_R02_ROLLOVER_CONFLICT")
                core = _verify_historical_settlement(root, historical, latest_raw)
                pending = {**core, "schema_version": ROLLOVER_PENDING_VERSION,
                           "new_record": new_record}
                p.validate_schema("p5-r02-measurement-rollover-pending", pending)
                if exists(domain, PENDING):
                    old_pending = record(domain, PENDING,
                                         "p5-r02-measurement-rollover-pending", limit=MAX_RECORD)
                    if old_pending != pending:
                        raise p.PolicyError("P5_R02_PUBLICATION_UNCERTAIN")
                else:
                    atomic_record(domain, PENDING, pending,
                                  schema="p5-r02-measurement-rollover-pending",
                                  limit=MAX_RECORD)
                return _resume_rollover_locked(root, domain, pending)


def _new_record(binding, producer, scope, event, measured, cap, stage=None):
    sample = _sample(now_utc(), event, measured)
    return {
        "schema_version": VERSION, "state": ("retained_incomplete" if event == "retained_incomplete"
                                               else "observed" if measured["status"] == "complete" else "incomplete"),
        "reservation_id": binding["reservation_id"], "workspace": binding["workspace"],
        "producer": producer, "producer_id": binding["producer_id"], "scope": binding["scope"],
        "source_head": binding["source_head"], "source_tree": binding["source_tree"],
        "policy_digest": binding["policy_digest"],
        "r03_binding_digest": binding.get("r03_binding_digest"),
        "run_id": _safe_run_id(scope, producer), "updated_at": sample["at"],
        "event": event, "sequence": 1, "baseline": sample if measured["status"] == "complete" else None,
        "current": sample, "high_water": {
            "apparent_bytes": measured["apparent_bytes"] if measured["status"] == "complete" else None,
            "allocated_bytes": measured["allocated_bytes"] if measured["status"] == "complete" else None,
            "unique_inodes": measured["unique_inodes"] if measured["status"] == "complete" else None,
            "incremental_bytes": 0 if measured["status"] == "complete" else None,
            "incremental_inodes": 0 if measured["status"] == "complete" else None,
        },
        "samples": [sample], "capacity": cap,
        "coverage": {"status": "single-sample" if measured["status"] == "complete" else "incomplete", "sample_count": 1},
        "limitations": ["sampled_not_continuous", "external_writers_not_excluded", "open_unlinked_not_observed", "shared_extents_not_attributed"],
        "reason_codes": measured["reasons"] or (["P5_R02_ROOT_NOT_ESTABLISHED"] if not measured["root_count"] else []),
        "stage": stage, "stage_demand": None,
        "execution_authorization": False,
    }


def _update_record(old, binding, producer, scope, event, measured, cap, stage):
    immutable = ("reservation_id", "workspace", "producer", "producer_id", "scope",
                 "source_head", "source_tree", "policy_digest", "r03_binding_digest")
    if old is not None:
        changed = any(
            old.get(key) != binding.get(key)
            and not (key == "r03_binding_digest" and old.get(key) is None)
            for key in immutable
        )
        if changed:
            # The single latest slot is reusable only after the previous run
            # published its terminal transition.  Never replace active or
            # partially observed evidence with a new run's record.
            if old.get("event") not in {"terminal", "retained_incomplete"} \
                    or old.get("reservation_id") == binding.get("reservation_id"):
                raise p.PolicyError("P5_R02_BINDING_CHANGED")
            old = None
    if old is None:
        value = _new_record(binding, producer, scope, event, measured, cap, stage)
    else:
        value = dict(old)
        sample = _sample(now_utc(), event, measured)
        value.update(state=("retained_incomplete" if event == "retained_incomplete"
                            else "observed" if measured["status"] == "complete" else "incomplete"),
                     updated_at=sample["at"], event=event, sequence=int(old.get("sequence", 0)) + 1,
                     current=sample, capacity=cap, run_id=_safe_run_id(scope, producer), stage=stage)
        samples = list(old.get("samples") or []) + [sample]
        value["samples"] = samples[-MAX_SAMPLES:]
        complete_samples = [item for item in value["samples"] if item.get("status") == "complete"]
        if old.get("baseline") is None and measured["status"] == "complete":
            value["baseline"] = sample
        baseline = value.get("baseline")
        if measured["status"] == "complete":
            value["high_water"] = {
                "apparent_bytes": max(int((old.get("high_water") or {}).get("apparent_bytes") or 0), measured["apparent_bytes"]),
                "allocated_bytes": max(int((old.get("high_water") or {}).get("allocated_bytes") or 0), measured["allocated_bytes"]),
                "unique_inodes": max(int((old.get("high_water") or {}).get("unique_inodes") or 0), measured["unique_inodes"]),
                "incremental_bytes": max(int((old.get("high_water") or {}).get("incremental_bytes") or 0), max(0, measured["allocated_bytes"] - int((baseline or sample).get("allocated_bytes") or measured["allocated_bytes"]))),
                "incremental_inodes": max(int((old.get("high_water") or {}).get("incremental_inodes") or 0), max(0, measured["unique_inodes"] - int((baseline or sample).get("unique_inodes") or measured["unique_inodes"]))),
            }
        value["coverage"] = {"status": "complete" if len(complete_samples) >= 2 else ("single-sample" if complete_samples else "incomplete"), "sample_count": len(value["samples"])}
        value["reason_codes"] = sorted(set(measured["reasons"] + (["P5_R02_ROOT_NOT_ESTABLISHED"] if not measured["root_count"] else [])))
    if value.get("r03_binding_digest") is None:
        value["r03_binding_digest"] = binding.get("r03_binding_digest")
    if stage is not None:
        value["stage"] = stage
    p.validate_schema("p5-r02-measurement", value)
    return value


def observe(root, producer, reservation, paths=(), *, scope=None, stage=None, event="transition"):
    """Record one bounded sample.  The caller may treat all errors as advisory."""
    if event not in {"admission", "transition", "stage_recheck", "terminal", "retained_incomplete"}:
        raise p.PolicyError("P5_R02_EVENT_INVALID")
    binding = _binding(root, producer, reservation, scope)
    replayed = _resume_rollover(root, binding)
    if replayed is not None:
        return replayed
    roots = _candidate_roots(root, producer, scope)
    measured = _measure_roots(roots) if roots else {
        "status": "incomplete", "apparent_bytes": None, "allocated_bytes": None,
        "unique_inodes": None, "entries": 0, "root_count": 0, "root_identities": [],
        "filesystem_identities": [], "fingerprint": None, "reasons": ["P5_R02_ROOT_NOT_ESTABLISHED"], "elapsed_ms": 0,
    }
    cap = _capacity(Path(root).absolute(), now_utc())
    old = _read_latest(root)
    if old is not None:
        p.validate_schema("p5-r02-measurement", old)
    if (old is not None and _binding_changed(old, binding)
            and old.get("reservation_id") != binding.get("reservation_id")
            and old.get("event") not in {"terminal", "retained_incomplete"}):
        value = _new_record(binding, producer, scope, event, measured, cap, stage)
        if stage is not None:
            from dev_storage_reservation import PEAKS
            value["stage_demand"] = stage_demand(producer, stage, binding, value,
                                                  peak_bytes=PEAKS[producer][0],
                                                  peak_inodes=PEAKS[producer][1])
            p.validate_schema("p5-r02-measurement", value)
        return _rollover(root, old, value)
    value = _update_record(old, binding, producer, scope, event, measured, cap, stage)
    if stage is not None:
        from dev_storage_reservation import PEAKS
        value["stage_demand"] = stage_demand(producer, stage, binding, value,
                                              peak_bytes=PEAKS[producer][0],
                                              peak_inodes=PEAKS[producer][1])
        p.validate_schema("p5-r02-measurement", value)
    _write_latest(root, value)
    return value


def stage_demand(producer, stage, reservation, measurement, *, peak_bytes, peak_inodes):
    """Return a source-owned stage bound, or the original full peak.

    R02 samples are advisory evidence.  They can only participate in a
    source-owned stage envelope after the complete current record, all
    retained samples, freshness, stage and R03 binding have been revalidated.
    Any uncertainty returns the original demand so an advisory observer
    failure cannot strand an otherwise valid R03 settlement.
    """
    full = {"required_bytes": peak_bytes, "required_inodes": peak_inodes,
            "admission_mode": "full-peak-fallback", "reason_codes": [],
            "measurement_role": "advisory"}
    if stage is None:
        return full
    envelope = STAGE_ENVELOPES.get(stage)
    if envelope is None:
        return {**full, "reason_codes": ["P5_R02_STAGE_UNKNOWN"]}
    if envelope["producer"] != producer:
        return {**full, "reason_codes": ["P5_R02_STAGE_PRODUCER_MISMATCH"]}
    if not envelope["bounded"]:
        return {**full, "reason_codes": ["P5_R02_STAGE_NOT_REPLAYABLE"]}
    if not isinstance(measurement, dict):
        return {**full, "reason_codes": ["P5_R02_MEASUREMENT_INCOMPLETE"]}
    try:
        p.validate_schema("p5-r02-measurement", measurement)
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError):
        return {**full, "reason_codes": ["P5_R02_MEASUREMENT_INVALID"]}
    binding_keys = ("reservation_id", "workspace", "producer", "producer_id", "scope",
                    "source_head", "source_tree", "policy_digest", "r03_binding_digest")
    if (measurement.get("producer") != producer
            or any(measurement.get(key) != reservation.get(key) for key in binding_keys)):
        return {**full, "reason_codes": ["P5_R02_BINDING_CHANGED"]}
    coverage = measurement.get("coverage") or {}
    current = measurement.get("current") or {}
    baseline = measurement.get("baseline") or {}
    high = measurement.get("high_water") or {}
    samples = measurement.get("samples") or []
    if (coverage.get("status") != "complete" or coverage.get("sample_count", 0) < 2
            or measurement.get("state") != "observed"
            or len(samples) < 2 or any(item.get("status") != "complete" for item in samples)
            or current.get("status") != "complete" or baseline.get("status") != "complete"
            or not all(type(high.get(key)) is int and high[key] >= 0 for key in ("incremental_bytes", "incremental_inodes"))):
        return {**full, "reason_codes": ["P5_R02_MEASUREMENT_INCOMPLETE"]}
    if measurement.get("stage") != stage:
        return {**full, "reason_codes": ["P5_R02_STAGE_MISMATCH"]}
    if measurement.get("reason_codes") or any(item.get("reasons") for item in samples):
        reasons = set(measurement.get("reason_codes") or [])
        for item in samples:
            reasons.update(item.get("reasons") or [])
        return {**full, "reason_codes": sorted(reasons) or ["P5_R02_MEASUREMENT_UNCERTAIN"]}
    try:
        policy = p.load_json(p.CONTRACT / "policy.json")
        max_age = policy["evidence_max_age_seconds"]
        if type(max_age) is not int or max_age < 0:
            raise p.PolicyError("P5_R02_FRESHNESS_UNPROVEN")
        now = p.instant(now_utc())
        if (measurement.get("updated_at") != current.get("at")
                or not all(p.fresh(timestamp, now, max_age)
                           for timestamp in (measurement.get("updated_at"),
                                             baseline.get("at"), current.get("at")))):
            return {**full, "reason_codes": ["P5_R02_MEASUREMENT_STALE"]}
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError):
        return {**full, "reason_codes": ["P5_R02_MEASUREMENT_STALE"]}
    bytes_required = min(peak_bytes, max(1, high["incremental_bytes"] + envelope["bytes"]))
    inodes_required = min(peak_inodes, max(1, high["incremental_inodes"] + envelope["inodes"]))
    return {"required_bytes": bytes_required, "required_inodes": inodes_required,
            "admission_mode": "stage-envelope", "reason_codes": ["P5_R02_STAGE_ENVELOPE_APPLIED"],
            "measurement_role": "advisory", "bound_source": "closed-source-owned-stage-envelope"}


def status(root, *, display_details=False):
    """Read-only, sanitized status; never creates the R02 domain."""
    try:
        value = _read_latest(root)
        if value is None:
            return {"state": "none", "execution_authorization": False}
        result = {key: value.get(key) for key in ("state", "producer", "producer_id", "reservation_id", "updated_at", "event", "sequence", "coverage", "reason_codes", "stage", "stage_demand", "execution_authorization")}
        if display_details:
            result.update(run_id=value.get("run_id"), high_water=value.get("high_water"),
                          source_commit=value.get("source_head"))
        return result
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError) as exc:
        return {"state": "refused", "reason_codes": [_reason(str(exc))], "execution_authorization": False}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("status", "measurement", "admission"))
    cli.add_argument("--producer", choices=sorted(PRODUCERS), default="docs")
    formats = cli.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("json", "rich", "text"))
    formats.add_argument("--json", action="store_const", dest="format", const="json")
    cli.add_argument("--interactive", action="store_true")
    import sys as _sys
    selected = list(_sys.argv[1:] if argv is None else argv)
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        selected, task = task_args(selected, selection=None)
    args = cli.parse_args(selected)
    args.storage_task = task
    view = None
    if getattr(args, "format", None) != "json" and (task or getattr(args, "format", None)
                                                    or getattr(args, "interactive", False)):
        from storage_terminal import select
        view = select(args, review=True)
    try:
        if args.command == "status":
            value = status(p.ROOT, display_details=True) if view else status(p.ROOT)
        elif args.command == "measurement":
            value = {"status": "blocked", "reason_codes": ["P5_R02_CLI_READ_ONLY"], "execution_authorization": False}
        else:
            value = {"status": "blocked", "reason_codes": ["P5_R02_CLI_READ_ONLY"], "execution_authorization": False}
        if view:
            view.show("R02 / Producer measurement", value)
        else:
            print(p.canonical(value).decode())
        return 0
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError) as exc:
        error = {"status": "blocked", "reason_codes": [_reason(str(exc))], "execution_authorization": False}
        if view:
            view.show("R02 / Producer measurement", error)
        else:
            print(p.canonical(error).decode())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
