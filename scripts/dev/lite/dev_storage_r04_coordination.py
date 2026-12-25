"""P5 R04 trusted-local shared admission coordination.

The coordinator is deliberately small: one durable slot per user-local
coordination domain, with an explicit enrollment record in each participating
checkout.  It is a serialization and linkage layer only.  P5 capacity,
producer ownership, R03 terminal settlement and P3 accounting remain the
authorities for their respective decisions.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import os
import platform
import re
import socket
import uuid

import dev_storage_capacity as capacity
import dev_storage_policy as p
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
from dev_storage_planning import now_utc
from dev_storage_receipts import atomic_record, exists, lock, record


VERSION = "pocketlab-lite.dev-storage-r04-coordination/v1"
DOMAIN_VERSION = "pocketlab-lite.dev-storage-r04-domain/v1"
ENROLLMENT_VERSION = "pocketlab-lite.dev-storage-r04-enrollment/v1"
LOCAL_LINK_VERSION = "pocketlab-lite.dev-storage-r04-local-link/v1"
STATE_COMPONENTS = "pocket-lab-lite/r04"
LOCAL_DOMAIN = ".pocketlab-dev/storage-p5/r04"
LOCAL_SLOT = "enrollment.json"
DOMAIN_META = "domain.json"
DOMAIN_SLOT = "reservation.json"
DOMAIN_NEXT = ".next-coordination"
HISTORY = "history"
MEMBERS = "members"
MAX_HISTORY = 128
MAX_MEMBERS = 1024
STATES = {"prepared", "local_published", "executing", "interrupted",
          "settlement_pending", "completed"}
PRODUCER_IDS = {
    "docs": "pocketlab-lite.docs-playwright",
    "browser": "browser-tests",
    "qualification-controller": "qualification-controller",
    "coordinated-runtime": "coordinated-runtime",
    "release-dry-run": "release-dry-run",
    "source-package": "source-packaging",
    "cache-generation": "developer-tool-cache",
    "p3-lifecycle": "p3-lifecycle",
}


def _error(code):
    raise p.PolicyError(code)


def _path_digest(path):
    return p.digest(str(Path(path).absolute()))


def _state_path():
    configured = os.environ.get("XDG_STATE_HOME")
    if configured is None:
        base = Path.home() / ".local" / "state"
    elif configured:
        base = Path(configured).expanduser()
    else:
        _error("P5_R04_COORDINATOR_PATH_INVALID")
    try:
        base = Path(os.path.abspath(os.fspath(base)))
    except (TypeError, ValueError, OSError) as exc:
        raise p.PolicyError("P5_R04_COORDINATOR_PATH_INVALID") from exc
    if (not base.is_absolute() or ".." in base.parts
            or any(part in {"", "."} for part in base.parts)):
        _error("P5_R04_COORDINATOR_PATH_INVALID")
    target = base / STATE_COMPONENTS
    for part in (target, *target.parents):
        if part.is_symlink():
            _error("P5_R04_COORDINATOR_PATH_ALIAS")
    return target


@contextmanager
def _open_state(path, *, create=False):
    """Open the configured state directory without following aliases."""
    path = Path(path)
    if path.exists():
        if not path.is_dir():
            _error("P5_R04_COORDINATOR_CUSTODY_INVALID")
        with absolute_dir(path) as fd:
            require_private(fd)
            yield fd
        return
    if not create:
        yield None
        return
    missing = []
    probe = path
    while not probe.exists() and probe != probe.parent:
        missing.append(probe.name)
        probe = probe.parent
    if not probe.is_dir() or probe.is_symlink():
        _error("P5_R04_COORDINATOR_CUSTODY_INVALID")
    with absolute_dir(probe) as parent:
        relative = "/".join(reversed(missing))
        if relative:
            with relative_dir(parent, relative, create=True) as fd:
                require_private(fd)
                yield fd
        else:
            require_private(parent)
            yield parent


def _owner_environment_digest():
    try:
        uname = platform.uname()
        values = {
            "uid": os.geteuid(),
            "gid": os.getegid(),
            "platform": capacity.platform_kind(),
            "node": socket.gethostname(),
            "system": uname.system,
            "release": uname.release,
            "machine": uname.machine,
            "wsl_distribution": os.environ.get("WSL_DISTRO_NAME"),
        }
    except (AttributeError, OSError, TypeError, ValueError) as exc:
        raise p.PolicyError("P5_R04_OWNER_ENVIRONMENT_UNAVAILABLE") from exc
    return p.digest(values)


def _workspace_info(root):
    root = Path(root).absolute()
    with absolute_dir(root) as repo:
        root_identity = identity(repo)
        return {
            "workspace": workspace_identity(root, repo),
            "workspace_path_digest": _path_digest(root),
            "workspace_root_identity_digest": p.digest(root_identity),
        }


def _scan_local(fd):
    for item in os.scandir(fd):
        if item.name != LOCAL_SLOT or not item.is_file(follow_symlinks=False):
            _error("P5_R04_PUBLICATION_UNCERTAIN")


def _read_enrollment(root):
    root = Path(root).absolute()
    try:
        with absolute_dir(root) as repo:
            with relative_dir(repo, LOCAL_DOMAIN) as fd:
                require_private(fd)
                with lock(fd, shared=True):
                    _scan_local(fd)
                    if not exists(fd, LOCAL_SLOT):
                        return None
                    value = record(fd, LOCAL_SLOT, "p5-r04-enrollment")
                    return value
    except FileNotFoundError:
        return None


def is_enrolled(root):
    """Read the local enrollment marker only; never creates coordinator state."""
    return _read_enrollment(root) is not None


def _scan_domain(fd, *, allow_empty=False):
    names = []
    for item in os.scandir(fd):
        names.append(item.name)
        if item.name in {HISTORY, MEMBERS}:
            if not item.is_dir(follow_symlinks=False):
                _error("P5_R04_COORDINATOR_CUSTODY_INVALID")
        elif item.name in {DOMAIN_META, DOMAIN_SLOT}:
            if not item.is_file(follow_symlinks=False):
                _error("P5_R04_PUBLICATION_UNCERTAIN")
        else:
            _error("P5_R04_PUBLICATION_UNCERTAIN")
    if allow_empty and not names:
        return None
    if DOMAIN_META not in names:
        _error("P5_R04_COORDINATOR_STATE_UNCERTAIN")
    if HISTORY not in names or MEMBERS not in names:
        _error("P5_R04_COORDINATOR_STATE_UNCERTAIN")
    with relative_dir(fd, HISTORY, private=True) as history:
        history_names = [item.name for item in os.scandir(history)]
        if len(history_names) > MAX_HISTORY or any(
                not re.fullmatch(r"[a-f0-9]{32}\.json", name) for name in history_names):
            _error("P5_R04_HISTORY_UNCERTAIN")
    with relative_dir(fd, MEMBERS, private=True) as members:
        member_names = [item.name for item in os.scandir(members)]
        if len(member_names) > MAX_MEMBERS or any(
                not re.fullmatch(r"[a-f0-9]{64}\.json", name) for name in member_names):
            _error("P5_R04_MEMBER_DIRECTORY_UNCERTAIN")
    return record(fd, DOMAIN_META, "p5-r04-coordination-domain")


def _validate_domain(meta, fd, *, expected=None):
    p.validate_schema("p5-r04-coordination-domain", meta)
    actual_path = _path_digest(_state_path().parent.parent)
    # The configured path digest is deliberately lexical.  An alias or a
    # changed XDG_STATE_HOME must not silently select the same inode or a new
    # competing domain.
    if meta["state_path_digest"] != actual_path:
        _error("P5_R04_COORDINATOR_IDENTITY_CHANGED")
    actual_identity = p.digest(identity(fd))
    if meta["state_identity_digest"] != actual_identity:
        _error("P5_R04_COORDINATOR_IDENTITY_CHANGED")
    if meta["owner_uid"] != os.geteuid() or meta["owner_environment_digest"] != _owner_environment_digest():
        _error("P5_R04_OWNER_ENVIRONMENT_CHANGED")
    expected_domain = p.digest({
        "owner_environment_digest": meta["owner_environment_digest"],
        "owner_uid": meta["owner_uid"],
        "state_identity_digest": meta["state_identity_digest"],
        "state_path_digest": meta["state_path_digest"],
    })
    if meta["domain_id"] != expected_domain:
        _error("P5_R04_COORDINATOR_IDENTITY_CHANGED")
    if expected is not None:
        for key in ("domain_id", "owner_environment_digest", "state_path_digest",
                    "state_identity_digest"):
            if meta[key] != expected[key]:
                _error("P5_R04_ENROLLMENT_BINDING_INVALID")
    return meta


def _create_domain(fd):
    state_path = _state_path()
    meta = {
        "schema_version": DOMAIN_VERSION,
        "domain_id": p.digest({
            "owner_environment_digest": _owner_environment_digest(),
            "owner_uid": os.geteuid(),
            "state_identity_digest": p.digest(identity(fd)),
            "state_path_digest": _path_digest(state_path.parent.parent),
        }),
        "owner_uid": os.geteuid(),
        "owner_environment_digest": _owner_environment_digest(),
        "state_path_digest": _path_digest(state_path.parent.parent),
        "state_identity_digest": p.digest(identity(fd)),
        "created_at": now_utc(),
        "execution_authorization": False,
    }
    p.validate_schema("p5-r04-coordination-domain", meta)
    with relative_dir(fd, HISTORY, create=True, private=True):
        pass
    with relative_dir(fd, MEMBERS, create=True, private=True):
        pass
    atomic_record(fd, DOMAIN_META, meta, schema="p5-r04-coordination-domain")
    return meta


def _member_name(workspace):
    if not isinstance(workspace, str) or len(workspace) != 64:
        _error("P5_R04_WORKSPACE_INVALID")
    return workspace + ".json"


def _local_reservation(root):
    """Read the local P5 slot without invoking the R04 enrollment guard."""
    import dev_storage_reservation as reservations
    with reservations.gate(root, shared=True, allow_pending=True, coordination=False) as (fd, workspace):
        if fd is None:
            return None
        if exists(fd, ".next-reservation"):
            _error("P5_R04_LOCAL_PUBLICATION_UNCERTAIN")
        return reservations.current(fd, workspace)


def _assert_no_local_reservation(root):
    value = _local_reservation(root)
    if value is not None and value.get("state") == "active":
        _error("P5_R04_LOCAL_RESERVATION_UNRESOLVED")


def _write_local_enrollment(root, value):
    import dev_storage_authority as authority
    from dev_storage_receipts import lock as receipt_lock
    root = Path(root).absolute()
    authority.reject_tracked(root / LOCAL_DOMAIN)
    with absolute_dir(root) as repo:
        with relative_dir(repo, LOCAL_DOMAIN, create=True) as fd:
            require_private(fd)
            with receipt_lock(fd):
                _scan_local(fd)
                old = record(fd, LOCAL_SLOT, "p5-r04-enrollment") if exists(fd, LOCAL_SLOT) else None
                if old is not None and old != value:
                    _error("P5_R04_ENROLLMENT_BINDING_INVALID")
                if old is None:
                    atomic_record(fd, LOCAL_SLOT, value, schema="p5-r04-enrollment")


def enroll(root):
    """Explicitly enroll one checkout; never adopts an unresolved local slot."""
    root = Path(root).absolute()
    old = _read_enrollment(root)
    if old is not None:
        validate_enrollment(root)
        return old
    info = _workspace_info(root)
    _assert_no_local_reservation(root)
    state_path = _state_path()
    with _open_state(state_path, create=True) as fd:
        require_private(fd)
        with lock(fd):
            meta = _scan_domain(fd, allow_empty=True)
            if meta is None:
                meta = _create_domain(fd)
            else:
                _validate_domain(meta, fd)
            marker = {
                "schema_version": ENROLLMENT_VERSION,
                **info,
                "domain_id": meta["domain_id"],
                "owner_environment_digest": meta["owner_environment_digest"],
                "state_path_digest": meta["state_path_digest"],
                "state_identity_digest": meta["state_identity_digest"],
                "enrolled_at": now_utc(),
                "execution_authorization": False,
            }
            p.validate_schema("p5-r04-enrollment", marker)
            with relative_dir(fd, MEMBERS, private=True) as members:
                name = _member_name(info["workspace"])
                old_member = record(members, name, "p5-r04-enrollment") if exists(members, name) else None
                if old_member is not None:
                    # A crash after member publication but before the local
                    # marker is durable may be retried only with the exact
                    # same identity.  This is recovery of one publication,
                    # not adoption of another workspace's record.
                    for key in ("workspace", "workspace_path_digest",
                                "workspace_root_identity_digest", "domain_id",
                                "owner_environment_digest", "state_path_digest",
                                "state_identity_digest"):
                        if old_member[key] != marker[key]:
                            _error("P5_R04_ENROLLMENT_BINDING_INVALID")
                    marker = old_member
                else:
                    atomic_record(members, name, marker, schema="p5-r04-enrollment")
            # The final activation check is after the coordinator identity is
            # durable, but before the local enrollment marker is published.
            _assert_no_local_reservation(root)
            _write_local_enrollment(root, marker)
            return marker


def validate_enrollment(root):
    marker = _read_enrollment(root)
    if marker is None:
        _error("P5_R04_WORKSPACE_NOT_ENROLLED")
    p.validate_schema("p5-r04-enrollment", marker)
    info = _workspace_info(root)
    if any(marker[key] != info[key] for key in
           ("workspace", "workspace_path_digest", "workspace_root_identity_digest")):
        _error("P5_R04_WORKSPACE_CHANGED")
    state_path = _state_path()
    if marker["state_path_digest"] != _path_digest(state_path.parent.parent):
        _error("P5_R04_COORDINATOR_IDENTITY_CHANGED")
    with _open_state(state_path, create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        require_private(fd)
        with lock(fd, shared=True):
            meta = _scan_domain(fd)
            _validate_domain(meta, fd, expected=marker)
            with relative_dir(fd, MEMBERS) as members:
                name = _member_name(marker["workspace"])
                if not exists(members, name):
                    _error("P5_R04_ENROLLMENT_RECORD_MISSING")
                if record(members, name, "p5-r04-enrollment") != marker:
                    _error("P5_R04_ENROLLMENT_BINDING_INVALID")
    return marker


def require_enrolled_coordinator(root):
    """Fail closed for an enrolled workspace when shared state is unavailable."""
    return validate_enrollment(root)


def _replace(fd, value):
    p.validate_schema("p5-r04-coordination", value)
    if exists(fd, DOMAIN_NEXT):
        _error("P5_R04_PUBLICATION_UNCERTAIN")
    atomic_record(fd, DOMAIN_NEXT, value, schema="p5-r04-coordination")
    os.replace(DOMAIN_NEXT, DOMAIN_SLOT, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


def _slot(fd):
    if not exists(fd, DOMAIN_SLOT):
        return None
    value = record(fd, DOMAIN_SLOT, "p5-r04-coordination")
    if value["domain_id"] is None:
        _error("P5_R04_COORDINATOR_STATE_UNCERTAIN")
    return value


def _check_slot(value, marker, transaction_id=None, *, same_workspace=True):
    if value is None:
        _error("P5_R04_SHARED_SLOT_MISSING")
    p.validate_schema("p5-r04-coordination", value)
    if (value["domain_id"] != marker["domain_id"]
            or (same_workspace and value["workspace"] != marker["workspace"])):
        _error("P5_R04_BINDING_INVALID")
    if (PRODUCER_IDS.get(value["producer"]) != value["producer_id"]
            or value["resource_digest"] != p.digest(value["filesystems"])
            or value["owner_environment_digest"] != marker["owner_environment_digest"]):
        _error("P5_R04_BINDING_INVALID")
    if transaction_id is not None and value["transaction_id"] != transaction_id:
        _error("P5_R04_TRANSACTION_CHANGED")
    return value


def _local_identity(value):
    keys = ("reservation_id", "workspace", "producer", "producer_id", "scope",
            "paths", "source_head", "source_tree", "policy_digest", "filesystems",
            "peak_bytes", "peak_inodes", "coordination")
    return p.digest({key: value.get(key) for key in keys})


def _r03_digest(value):
    if "recovery" not in value:
        return None
    import dev_storage_p5_recovery as recovery
    return recovery.binding_digest(value)


def _read_and_validate_local(root, shared, *, require_active=False):
    local = _local_reservation(root)
    if local is None:
        _error("P5_R04_LOCAL_LINK_MISSING")
    if local["reservation_id"] != shared["local_reservation_id"]:
        _error("P5_R04_LOCAL_LINK_MISMATCH")
    if local["workspace"] != shared["workspace"] or local["producer"] != shared["producer"]:
        _error("P5_R04_BINDING_INVALID")
    if local["producer_id"] != shared["producer_id"]:
        _error("P5_R04_BINDING_INVALID")
    if local["scope"] != shared["scope"] or local["source_head"] != shared["source_head"] \
            or local["source_tree"] != shared["source_tree"] \
            or local["policy_digest"] != shared["policy_digest"] \
            or local["filesystems"] != shared["filesystems"]:
        _error("P5_R04_BINDING_INVALID")
    link = local.get("coordination")
    if not isinstance(link, dict) or link.get("domain_id") != shared["domain_id"] \
            or link.get("transaction_id") != shared["transaction_id"]:
        _error("P5_R04_LOCAL_LINK_MISMATCH")
    if require_active and local["state"] != "active":
        _error("P5_R04_LOCAL_SETTLEMENT_UNPROVEN")
    return local


def _archive_completed(fd, old):
    with relative_dir(fd, HISTORY, private=True) as history:
        names = []
        for item in os.scandir(history):
            if not item.is_file(follow_symlinks=False) or not item.name.endswith(".json"):
                _error("P5_R04_HISTORY_UNCERTAIN")
            names.append(item.name)
        if len(names) >= MAX_HISTORY:
            _error("P5_R04_HISTORY_BOUND")
        name = old["transaction_id"] + ".json"
        if exists(history, name):
            if record(history, name, "p5-r04-coordination") != old:
                _error("P5_R04_HISTORY_CONFLICT")
        else:
            atomic_record(history, name, old, schema="p5-r04-coordination")


def prepare(root, *, producer, scope, local_reservation_id, source_head,
            source_tree, policy_digest, filesystems):
    """Publish a prepared shared claim before local P5 publication."""
    marker = validate_enrollment(root)
    if producer not in PRODUCER_IDS or producer == "p3-lifecycle":
        _error("P5_R04_PRODUCER_UNSUPPORTED")
    if not isinstance(scope, str) or len(scope) != 64 or not isinstance(local_reservation_id, str) \
            or len(local_reservation_id) != 32:
        _error("P5_R04_BINDING_INVALID")
    if not isinstance(filesystems, list) or not filesystems:
        _error("P5_R04_RESOURCE_IDENTITY_INVALID")
    info = _workspace_info(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            meta = _validate_domain(_scan_domain(fd), fd, expected=marker)
            old = _slot(fd)
            if old is not None and old["state"] != "completed":
                _error("P5_R04_SHARED_SLOT_BUSY")
            if old is not None:
                _archive_completed(fd, old)
            transaction_id = uuid.uuid4().hex
            now = now_utc()
            value = {
                "schema_version": VERSION,
                "transaction_id": transaction_id,
                "domain_id": meta["domain_id"],
                "state": "prepared",
                **info,
                "owner_environment_digest": meta["owner_environment_digest"],
                "producer": producer,
                "producer_id": PRODUCER_IDS[producer],
                "scope": scope,
                "local_reservation_id": local_reservation_id,
                "source_head": source_head,
                "source_tree": source_tree,
                "policy_digest": policy_digest,
                "filesystems": sorted(filesystems),
                "resource_digest": p.digest(sorted(filesystems)),
                "created_at": now,
                "updated_at": now,
                "local_binding_digest": None,
                "r03_binding_digest": None,
                "terminal_digest": None,
                "execution_authorization": False,
            }
            _replace(fd, value)
            return value


def link_local(root, transaction_id):
    marker = validate_enrollment(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] == "completed":
                return value
            if value["state"] not in {"prepared", "local_published", "executing"}:
                _error("P5_R04_TRANSITION_INVALID")
            local = _read_and_validate_local(root, value, require_active=True)
            updated = {
                **value,
                "state": "local_published" if value["state"] == "prepared" else value["state"],
                "updated_at": now_utc(),
                "local_binding_digest": _local_identity(local),
                "r03_binding_digest": _r03_digest(local),
            }
            _replace(fd, updated)
            return updated


def mark_executing(root, transaction_id):
    marker = validate_enrollment(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] == "completed":
                return value
            if value["state"] not in {"local_published", "executing", "interrupted"}:
                _error("P5_R04_TRANSITION_INVALID")
            local = _read_and_validate_local(root, value, require_active=True)
            updated = {**value, "state": "executing", "updated_at": now_utc(),
                       "local_binding_digest": _local_identity(local),
                       "r03_binding_digest": _r03_digest(local)}
            _replace(fd, updated)
            return updated


def _settlement_pending(root, transaction_id):
    marker = validate_enrollment(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] == "completed":
                return value
            local = _read_and_validate_local(root, value)
            if local["state"] != "completed" or not local.get("terminal_digest"):
                _error("P5_R04_LOCAL_SETTLEMENT_UNPROVEN")
            if value["terminal_digest"] not in {None, local["terminal_digest"]}:
                _error("P5_R04_TERMINAL_CONFLICT")
            updated = {**value, "state": "settlement_pending", "updated_at": now_utc(),
                       "local_binding_digest": _local_identity(local),
                       "r03_binding_digest": _r03_digest(local),
                       "terminal_digest": local["terminal_digest"]}
            _replace(fd, updated)
            return updated


def _finish_settlement(root, transaction_id):
    marker = validate_enrollment(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] == "completed":
                return value
            if value["state"] != "settlement_pending":
                _error("P5_R04_TRANSITION_INVALID")
            local = _read_and_validate_local(root, value)
            if local["state"] != "completed" or local.get("terminal_digest") != value["terminal_digest"]:
                _error("P5_R04_TERMINAL_CONFLICT")
            updated = {**value, "state": "completed", "updated_at": now_utc()}
            _replace(fd, updated)
            return updated


def settle(root, transaction_id):
    """Settle only after the local authoritative reservation is completed."""
    pending = _settlement_pending(root, transaction_id)
    if pending["state"] == "completed":
        return pending
    return _finish_settlement(root, transaction_id)


def reconcile(root, transaction_id):
    """Use exact R03 recovery, then settle the shared claim idempotently."""
    marker = validate_enrollment(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd, shared=True):
            value = _check_slot(_slot(fd), marker, transaction_id)
    local = _local_reservation(root)
    if local is None or local.get("reservation_id") != value.get("local_reservation_id"):
        _error("P5_R04_LOCAL_LINK_MISSING")
    if local["state"] == "active":
        if "recovery" not in local:
            _error("P5_R04_LOCAL_SETTLEMENT_UNPROVEN")
        import dev_storage_p5_recovery as recovery
        observed = recovery.inspect(root)
        if observed.get("status") == "terminal_ready":
            recovery.reconcile(root, local["reservation_id"])
        elif observed.get("status") != "completed":
            _error("P5_R04_LOCAL_SETTLEMENT_UNPROVEN")
    return settle(root, transaction_id)


def _read_slot_status(root, marker):
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd, shared=True):
            meta = _validate_domain(_scan_domain(fd), fd, expected=marker)
            value = _slot(fd)
            if value is not None:
                _check_slot(value, marker, same_workspace=False)
            return meta, value


def status(root):
    """Bounded read-only status; never creates, settles or clears state."""
    try:
        marker = _read_enrollment(root)
        if marker is None:
            return {"status": "unenrolled", "state": "none",
                    "reason_codes": ["P5_R04_WORKSPACE_NOT_ENROLLED"],
                    "execution_authorization": False}
        marker = validate_enrollment(root)
        meta, value = _read_slot_status(root, marker)
        result = {"status": "ready", "state": "none" if value is None else value["state"],
                  "domain_id": meta["domain_id"], "workspace": marker["workspace"],
                  "reason_codes": ["P5_R04_NO_ACTIVE_SLOT" if value is None else
                                   "P5_R04_SLOT_PRESENT"],
                  "execution_authorization": False}
        if value is not None:
            result.update(transaction_id=value["transaction_id"], producer_id=value["producer_id"],
                          local_reservation_id=value["local_reservation_id"])
        return result
    except (OSError, ValueError, TypeError, KeyError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_R04_COORDINATOR_UNAVAILABLE"
        return {"status": "blocked", "state": "unknown", "reason_codes": [code],
                "execution_authorization": False}


def begin_lifecycle(root):
    """Durably serialize an enrolled P3 lifecycle operation."""
    marker = validate_enrollment(root)
    _assert_no_local_reservation(root)
    info = _workspace_info(root)
    from dev_storage_qualification_preflight import git
    source_head = git(root, "rev-parse", "HEAD")
    source_tree = git(root, "rev-parse", "HEAD^{tree}")
    with absolute_dir(Path(root).absolute()) as repo:
        filesystem = p.digest({"device": identity(repo)["device"]})
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            meta = _validate_domain(_scan_domain(fd), fd, expected=marker)
            old = _slot(fd)
            if old is not None and old["state"] != "completed":
                _error("P5_R04_SHARED_SLOT_BUSY")
            if old is not None:
                _archive_completed(fd, old)
            transaction_id = uuid.uuid4().hex
            now = now_utc()
            value = {
                "schema_version": VERSION, "transaction_id": transaction_id,
                "domain_id": meta["domain_id"], "state": "executing", **info,
                "owner_environment_digest": meta["owner_environment_digest"],
                "producer": "p3-lifecycle", "producer_id": "p3-lifecycle",
                "scope": p.digest(["p3-lifecycle", transaction_id]),
                "local_reservation_id": None, "source_head": source_head,
                "source_tree": source_tree,
                "policy_digest": p.digest(p.load_json(p.CONTRACT / "policy.json")),
                "filesystems": [filesystem], "resource_digest": p.digest([filesystem]),
                "created_at": now, "updated_at": now,
                "local_binding_digest": None, "r03_binding_digest": None,
                "terminal_digest": None, "execution_authorization": False,
            }
            _replace(fd, value)
            return value


def finish_lifecycle(root, transaction_id):
    marker = validate_enrollment(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["producer"] != "p3-lifecycle":
                _error("P5_R04_BINDING_INVALID")
            if value["state"] == "completed":
                return value
            if value["state"] not in {"executing", "interrupted"}:
                _error("P5_R04_TRANSITION_INVALID")
            from dev_storage_qualification_preflight import git
            if git(root, "rev-parse", "HEAD") != value["source_head"] \
                    or git(root, "rev-parse", "HEAD^{tree}") != value["source_tree"]:
                _error("P5_R04_SOURCE_CHANGED")
            terminal = p.digest({"transaction_id": transaction_id, "outcome": "completed",
                                 "execution_authorization": False})
            updated = {**value, "state": "completed", "terminal_digest": terminal,
                       "updated_at": now_utc()}
            _replace(fd, updated)
            return updated


def interrupt_lifecycle(root, transaction_id):
    marker = validate_enrollment(root)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["producer"] != "p3-lifecycle":
                _error("P5_R04_BINDING_INVALID")
            if value["state"] == "completed":
                return value
            if value["state"] not in {"executing", "interrupted"}:
                _error("P5_R04_TRANSITION_INVALID")
            updated = {**value, "state": "interrupted", "updated_at": now_utc()}
            _replace(fd, updated)
            return updated


@contextmanager
def lifecycle(root):
    value = begin_lifecycle(root)
    try:
        yield value
    except BaseException:
        try:
            interrupt_lifecycle(root, value["transaction_id"])
        except Exception:
            pass
        raise
    else:
        finish_lifecycle(root, value["transaction_id"])


def main(argv=None):
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    sub.add_parser("enroll")
    reconcile_parser = sub.add_parser("reconcile")
    reconcile_parser.add_argument("--transaction", required=True)
    args = cli.parse_args(argv)
    try:
        if args.command == "status":
            value = status(p.ROOT)
        elif args.command == "enroll":
            value = enroll(p.ROOT)
        else:
            value = reconcile(p.ROOT, args.transaction)
        print(p.canonical(value).decode())
        return 2 if value.get("status") == "blocked" else 0
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_R04_COORDINATOR_ERROR"
        print(p.canonical({"status": "blocked", "reason_codes": [code],
                           "execution_authorization": False}).decode())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
