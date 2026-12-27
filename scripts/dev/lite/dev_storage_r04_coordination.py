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
LOCAL_INTENT_PREFIX = "intent-"
LOCAL_INTENT_SUFFIX = ".json"
LOCAL_INTENT_VERSION = "pocketlab-lite.dev-storage-r04-local-intent/v1"
DOMAIN_META = "domain.json"
DOMAIN_SLOT = "reservation.json"
DOMAIN_NEXT = ".next-coordination"
HISTORY = "history"
HISTORY_COMPACTION = "compaction.json"
HISTORY_NEXT = ".next-history-rollover"
HISTORY_COMPACTION_VERSION = "pocketlab-lite.dev-storage-r04-history-compaction/v1"
HISTORY_ROLLOVER_VERSION = "pocketlab-lite.dev-storage-r04-history-rollover/v1"
HISTORY_COMPACTION_NEXT = ".next-" + HISTORY_COMPACTION
MEMBERS = "members"
MAX_HISTORY = 128
MAX_LOCAL_INTENTS = 256
MAX_MEMBERS = 1024
STATES = {"prepared", "local_published", "executing", "interrupted",
          "settlement_pending", "completed", "retained_incomplete"}
TERMINAL_STATES = {"completed", "retained_incomplete"}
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


def _local_intent_names(fd):
    intents = []
    for item in os.scandir(fd):
        if item.name == LOCAL_SLOT and item.is_file(follow_symlinks=False):
            continue
        if re.fullmatch(r"intent-[a-f0-9]{32}\.json", item.name) \
                and item.is_file(follow_symlinks=False):
            intents.append(item.name)
            continue
        _error("P5_R04_PUBLICATION_UNCERTAIN")
    return intents


def _scan_local(fd):
    intents = _local_intent_names(fd)
    if len(intents) > MAX_LOCAL_INTENTS:
        _error("P5_R04_LOCAL_INTENT_BOUND")


def _history_record_names(history, *, allow_pending_rollover=False):
    names = []
    for item in os.scandir(history):
        if item.name == HISTORY_NEXT:
            if allow_pending_rollover and item.is_file(follow_symlinks=False):
                continue
            _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        if item.name == HISTORY_COMPACTION_NEXT:
            if allow_pending_rollover and item.is_file(follow_symlinks=False):
                continue
            _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        if item.name == HISTORY_COMPACTION:
            if not item.is_file(follow_symlinks=False):
                _error("P5_R04_HISTORY_UNCERTAIN")
            continue
        if re.fullmatch(r"[a-f0-9]{32}\.json", item.name):
            if not item.is_file(follow_symlinks=False):
                _error("P5_R04_HISTORY_UNCERTAIN")
            names.append(item.name)
            continue
        _error("P5_R04_HISTORY_UNCERTAIN")
    return sorted(names)


def _validate_history(history, meta, *, allow_pending_rollover=False):
    names = _history_record_names(history, allow_pending_rollover=allow_pending_rollover)
    pending_capacity = 1 if allow_pending_rollover and exists(history, HISTORY_NEXT) else 0
    if len(names) > MAX_HISTORY + pending_capacity:
        _error("P5_R04_HISTORY_UNCERTAIN")
    for name in names:
        try:
            value = record(history, name, "p5-r04-coordination")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise p.PolicyError("P5_R04_HISTORY_UNCERTAIN") from exc
        if value["domain_id"] != meta["domain_id"]:
            _error("P5_R04_HISTORY_CONFLICT")
        if value["state"] not in TERMINAL_STATES:
            _error("P5_R04_HISTORY_PROTECTED")
    if exists(history, HISTORY_COMPACTION):
        try:
            compacted = record(history, HISTORY_COMPACTION,
                               "p5-r04-history-compaction")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise p.PolicyError("P5_R04_HISTORY_UNCERTAIN") from exc
        if compacted["domain_id"] != meta["domain_id"]:
            _error("P5_R04_HISTORY_CONFLICT")
    return names


def _replace_record(fd, name, value, *, schema):
    temporary = ".next-" + name
    if exists(fd, temporary):
        _error("P5_R04_PUBLICATION_UNCERTAIN")
    atomic_record(fd, temporary, value, schema=schema)
    os.replace(temporary, name, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


def _scan_local_intent(root, reservation_id, *, enforce_bound=True):
    if not isinstance(reservation_id, str) or not re.fullmatch(r"[a-f0-9]{32}", reservation_id):
        _error("P5_R04_BINDING_INVALID")
    name = LOCAL_INTENT_PREFIX + reservation_id + LOCAL_INTENT_SUFFIX
    root = Path(root).absolute()
    try:
        with absolute_dir(root) as repo:
            with relative_dir(repo, LOCAL_DOMAIN) as fd:
                require_private(fd)
                with lock(fd, shared=True):
                    if enforce_bound:
                        _scan_local(fd)
                    if not exists(fd, name):
                        return None
                    value = record(fd, name, "p5-r04-local-intent")
                    p.validate_schema("p5-producer-reservation", value["reservation"])
                    if value["reservation_id"] != value["reservation"]["reservation_id"]:
                        _error("P5_R04_PUBLICATION_UNCERTAIN")
                    return value
    except FileNotFoundError:
        return None


def _write_or_update_intent(root, value, *, state, transaction_id=None):
    import dev_storage_authority as authority
    root = Path(root).absolute()
    reservation_id = value["reservation_id"]
    name = LOCAL_INTENT_PREFIX + reservation_id + LOCAL_INTENT_SUFFIX
    authority.reject_tracked(root / LOCAL_DOMAIN)
    intent = {"schema_version": LOCAL_INTENT_VERSION,
              "reservation_id": reservation_id,
              "transaction_id": transaction_id,
              "state": state,
              "reservation": value,
              "execution_authorization": False}
    p.validate_schema("p5-r04-local-intent", intent)
    _retire_obsolete_intents(root)
    with absolute_dir(root) as repo:
        with relative_dir(repo, LOCAL_DOMAIN, create=True) as fd:
            require_private(fd)
            with lock(fd):
                _scan_local(fd)
                if exists(fd, name):
                    old = record(fd, name, "p5-r04-local-intent")
                    if old["reservation_id"] != reservation_id:
                        _error("P5_R04_PUBLICATION_UNCERTAIN")
                _replace_record(fd, name, intent, schema="p5-r04-local-intent")


def write_local_intent(root, value):
    """Persist exact local publication intent before a shared claim exists."""
    if is_enrolled(root):
        require_enrolled_coordinator(root, resume_rollover=True)
    existing = _scan_local_intent(root, value["reservation_id"], enforce_bound=False)
    if existing is not None:
        if existing["reservation"] != value and existing["state"] != "completed":
            _error("P5_R04_PUBLICATION_INTENT_CONFLICT")
        if existing["state"] != "completed":
            _error("P5_R04_PUBLICATION_UNCERTAIN")
    _write_or_update_intent(root, value, state="prepared")


def update_local_intent(root, value, *, state):
    """Retain the exact local payload as crash-recovery evidence."""
    existing = _scan_local_intent(root, value["reservation_id"], enforce_bound=False)
    if existing is None:
        _error("P5_R04_PUBLICATION_INTENT_MISSING")
    ignored = {"coordination", "state", "terminal_digest", "retained_digest",
               "retained_allocation", "released_bytes", "released_inodes",
               "abandonment_digest"}
    old_payload = {key: item for key, item in existing["reservation"].items()
                   if key not in ignored}
    new_payload = {key: item for key, item in value.items() if key not in ignored}
    if (old_payload != new_payload
            and {key: item for key, item in old_payload.items() if key != "recovery"}
            != {key: item for key, item in new_payload.items() if key != "recovery"}):
        _error("P5_R04_PUBLICATION_INTENT_CONFLICT")
    transaction_id = (value.get("coordination") or {}).get("transaction_id")
    _write_or_update_intent(root, value, state=state, transaction_id=transaction_id)


def _intent_is_obsolete(value, completed_transactions):
    reservation = value.get("reservation")
    link = reservation.get("coordination") if isinstance(reservation, dict) else None
    if (value.get("state") not in TERMINAL_STATES or not isinstance(reservation, dict)
            or reservation.get("state") not in TERMINAL_STATES
            or not isinstance(reservation.get("terminal_digest"), str)
            or not isinstance(value.get("transaction_id"), str)
            or not isinstance(link, dict)
            or link.get("transaction_id") != value["transaction_id"]):
        return False
    # A completed coordination link is the local proof that this intent was
    # written after shared settlement. The coordinator record is an
    # additional proof for older intents whose link state predates this rule.
    return (link.get("state") in TERMINAL_STATES
            or value["transaction_id"] in completed_transactions)


def _completed_shared_transactions():
    completed = set()
    with _open_state(_state_path(), create=False) as state:
        if state is None:
            return completed
        with lock(state, shared=True):
            _scan_domain(state)
            current = _slot(state)
            if current is not None and current.get("state") in TERMINAL_STATES:
                completed.add(current["transaction_id"])
            with relative_dir(state, HISTORY, private=True) as history:
                for name in _history_record_names(history):
                    value = record(history, name, "p5-r04-coordination")
                    if value.get("state") in TERMINAL_STATES:
                        completed.add(value["transaction_id"])
    return completed


def _retire_obsolete_intents(root):
    """Retire only completed intents with durable settlement proof."""
    completed_transactions = _completed_shared_transactions()
    root = Path(root).absolute()
    try:
        with absolute_dir(root) as repo:
            with relative_dir(repo, LOCAL_DOMAIN) as fd:
                require_private(fd)
                with lock(fd):
                    obsolete = []
                    for name in _local_intent_names(fd):
                        try:
                            value = record(fd, name, "p5-r04-local-intent")
                            p.validate_schema("p5-producer-reservation", value["reservation"])
                        except (OSError, ValueError, TypeError, KeyError) as exc:
                            raise p.PolicyError("P5_R04_PUBLICATION_UNCERTAIN") from exc
                        if _intent_is_obsolete(value, completed_transactions):
                            obsolete.append(name)
                    for name in obsolete:
                        os.unlink(name, dir_fd=fd)
                    if obsolete:
                        os.fsync(fd)
    except FileNotFoundError:
        return


def retire_obsolete_intents(root):
    """Retire only local intents with already verified terminal settlement."""
    _retire_obsolete_intents(root)


def retire_refused_intent(root, reservation_id):
    """Remove only an intent refused before any local/shared publication."""
    if not isinstance(reservation_id, str) or not re.fullmatch(r"[a-f0-9]{32}", reservation_id):
        _error("P5_R04_BINDING_INVALID")
    name = LOCAL_INTENT_PREFIX + reservation_id + LOCAL_INTENT_SUFFIX
    with _open_state(_state_path(), create=False) as state:
        if state is not None:
            with lock(state, shared=True):
                current = _slot(state)
                if current is not None and current.get("local_reservation_id") == reservation_id:
                    _error("P5_R04_PUBLICATION_UNCERTAIN")
    root = Path(root).absolute()
    try:
        with absolute_dir(root) as repo:
            with relative_dir(repo, LOCAL_DOMAIN) as fd:
                require_private(fd)
                with lock(fd):
                    _local_intent_names(fd)
                    if not exists(fd, name):
                        return False
                    value = record(fd, name, "p5-r04-local-intent")
                    reservation = value.get("reservation")
                    if (value.get("state") != "prepared"
                            or value.get("transaction_id") is not None
                            or not isinstance(reservation, dict)
                            or reservation.get("state") != "active"
                            or reservation.get("coordination") is not None):
                        _error("P5_R04_PUBLICATION_UNCERTAIN")
                    os.unlink(name, dir_fd=fd)
                    os.fsync(fd)
                    return True
    except FileNotFoundError:
        return False


def _read_enrollment(root):
    root = Path(root).absolute()
    try:
        with absolute_dir(root) as repo:
            with relative_dir(repo, LOCAL_DOMAIN) as fd:
                require_private(fd)
                with lock(fd, shared=True):
                    _local_intent_names(fd)
                    if not exists(fd, LOCAL_SLOT):
                        return None
                    value = record(fd, LOCAL_SLOT, "p5-r04-enrollment")
                    return value
    except FileNotFoundError:
        return None


def is_enrolled(root):
    """Read the local enrollment marker only; never creates coordinator state."""
    return _read_enrollment(root) is not None


def _scan_domain(fd, *, allow_empty=False, allow_pending_rollover=False):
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
    meta = record(fd, DOMAIN_META, "p5-r04-coordination-domain")
    with relative_dir(fd, HISTORY, private=True) as history:
        _validate_history(history, meta, allow_pending_rollover=allow_pending_rollover)
    with relative_dir(fd, MEMBERS, private=True) as members:
        member_names = [item.name for item in os.scandir(members)]
        if len(member_names) > MAX_MEMBERS or any(
                not re.fullmatch(r"[a-f0-9]{64}\.json", name) for name in member_names):
            _error("P5_R04_MEMBER_DIRECTORY_UNCERTAIN")
    return meta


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
        validate_enrollment(root, resume_rollover=True)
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


def validate_enrollment(root, *, resume_rollover=False):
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
        with lock(fd, shared=not resume_rollover):
            meta = _scan_domain(fd, allow_pending_rollover=resume_rollover)
            _validate_domain(meta, fd, expected=marker)
            with relative_dir(fd, MEMBERS) as members:
                name = _member_name(marker["workspace"])
                if not exists(members, name):
                    _error("P5_R04_ENROLLMENT_RECORD_MISSING")
                if record(members, name, "p5-r04-enrollment") != marker:
                    _error("P5_R04_ENROLLMENT_BINDING_INVALID")
            if resume_rollover:
                _resume_history_rollover(fd)
    return marker


def require_enrolled_coordinator(root, *, resume_rollover=False):
    """Fail closed for an enrolled workspace when shared state is unavailable."""
    return validate_enrollment(root, resume_rollover=resume_rollover)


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


def _protected_history(value):
    """Only compact completed records with no recovery authority or hold."""
    return (value.get("state") == "retained_incomplete"
            or value.get("state") != "completed"
            or value.get("terminal_digest") is None
            or (value.get("producer") == "p3-lifecycle"
                and not re.fullmatch(r"[a-f0-9]{64}", str(value.get("p3_operation_id"))))
            or (value.get("producer") != "p3-lifecycle"
                and value.get("local_binding_digest") is None))


def _history_summary(value):
    summary = {"transaction_id": value["transaction_id"],
            "record_digest": p.digest(value),
            "terminal_digest": value["terminal_digest"],
            "workspace": value["workspace"],
            "producer": value["producer"],
            "source_head": value["source_head"],
            "source_tree": value["source_tree"],
            "policy_digest": value["policy_digest"]}
    if value.get("retained_digest") is not None:
        summary["retained_digest"] = value["retained_digest"]
    if value.get("settlement_disposition") is not None:
        summary["settlement_disposition"] = value["settlement_disposition"]
    return summary


def _next_compaction(existing, domain_id, rows):
    summaries = sorted((_history_summary(row) for row in rows),
                       key=lambda item: item["transaction_id"])
    if existing is None:
        generation, count, prior = 1, 0, None
    else:
        generation = existing["generation"] + 1
        count, prior = existing["compacted_count"], existing["digest_chain"]
    chain = p.digest({"prior": prior, "records": summaries})
    return {"schema_version": HISTORY_COMPACTION_VERSION,
            "domain_id": domain_id,
            "generation": generation,
            "compacted_count": count + len(summaries),
            "first_transaction_id": (existing["first_transaction_id"] if existing is not None
                                      else summaries[0]["transaction_id"]),
            "last_transaction_id": summaries[-1]["transaction_id"],
            "digest_chain": chain,
            "execution_authorization": False}


def _publish_compaction(history, previous, target):
    """Atomically publish the next verified compaction generation."""
    temporary = HISTORY_COMPACTION_NEXT
    try:
        if exists(history, temporary):
            staged = record(history, temporary, "p5-r04-history-compaction")
            if staged != target:
                _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        else:
            atomic_record(history, temporary, target, schema="p5-r04-history-compaction")
        current = (record(history, HISTORY_COMPACTION, "p5-r04-history-compaction")
                   if exists(history, HISTORY_COMPACTION) else None)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_R04_HISTORY_ROLLOVER_UNCERTAIN") from exc
    if current == target:
        if exists(history, temporary):
            os.unlink(temporary, dir_fd=history)
            os.fsync(history)
        return
    if current != previous:
        _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
    os.replace(temporary, HISTORY_COMPACTION, src_dir_fd=history, dst_dir_fd=history)
    os.fsync(history)


def _resume_history_rollover(fd):
    """Finish only the exact durable rollover intent left by this coordinator."""
    with relative_dir(fd, HISTORY, private=True) as history:
        if not exists(history, HISTORY_NEXT):
            return False
        try:
            marker = record(history, HISTORY_NEXT, "p5-r04-history-rollover")
            meta = record(fd, DOMAIN_META, "p5-r04-coordination-domain")
            p.validate_schema("p5-r04-coordination", marker["new_record"])
            p.validate_schema("p5-r04-history-compaction", marker["compaction"])
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise p.PolicyError("P5_R04_HISTORY_ROLLOVER_UNCERTAIN") from exc
        if marker["domain_id"] != meta["domain_id"] \
                or marker["new_record"]["domain_id"] != meta["domain_id"] \
                or marker["compaction"]["domain_id"] != meta["domain_id"]:
            _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        previous = marker.get("previous_compaction")
        if previous is not None:
            try:
                p.validate_schema("p5-r04-history-compaction", previous)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                raise p.PolicyError("P5_R04_HISTORY_ROLLOVER_UNCERTAIN") from exc
            if previous["domain_id"] != meta["domain_id"]:
                _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
            if (marker["compaction"]["generation"] != previous["generation"] + 1
                    or marker["compaction"]["compacted_count"] <= previous["compacted_count"]
                    or marker["compaction"]["first_transaction_id"] != previous["first_transaction_id"]):
                _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
            if marker["compaction"]["compacted_count"] != previous["compacted_count"] + len(marker["evicted"]):
                _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        elif marker["compaction"]["generation"] != 1:
            _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        if previous is None and marker["compaction"]["compacted_count"] != len(marker["evicted"]):
            _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        new_record = marker["new_record"]
        new_name = new_record["transaction_id"] + ".json"
        if exists(history, new_name):
            if record(history, new_name, "p5-r04-coordination") != new_record:
                _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        else:
            atomic_record(history, new_name, new_record, schema="p5-r04-coordination")
        _publish_compaction(history, previous, marker["compaction"])
        for item in marker["evicted"]:
            name = item["transaction_id"] + ".json"
            if name == new_name:
                _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
            if exists(history, name):
                value = record(history, name, "p5-r04-coordination")
                if p.digest(value) != item["record_digest"] or value["state"] not in TERMINAL_STATES \
                        or _protected_history(value):
                    _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
                os.unlink(name, dir_fd=history)
                os.fsync(history)
        os.unlink(HISTORY_NEXT, dir_fd=history)
        os.fsync(history)
        return True


def _archive_completed(fd, old):
    _resume_history_rollover(fd)
    with relative_dir(fd, HISTORY, private=True) as history:
        meta = record(fd, DOMAIN_META, "p5-r04-coordination-domain")
        names = _validate_history(history, meta)
        name = old["transaction_id"] + ".json"
        if exists(history, name):
            if record(history, name, "p5-r04-coordination") != old:
                _error("P5_R04_HISTORY_CONFLICT")
            return
        required = len(names) + 1 - MAX_HISTORY
        if required <= 0:
            atomic_record(history, name, old, schema="p5-r04-coordination")
            return
        rows = {item_name[:-5]: record(history, item_name, "p5-r04-coordination")
                for item_name in names}
        candidates = [row for row in rows.values() if not _protected_history(row)]
        candidates.sort(key=lambda row: (p.instant(row["updated_at"]), row["transaction_id"]))
        if len(candidates) < required:
            _error("P5_R04_HISTORY_PROTECTED")
        evicted = candidates[:required]
        prior = record(history, HISTORY_COMPACTION,
                       "p5-r04-history-compaction") if exists(history, HISTORY_COMPACTION) else None
        compaction = _next_compaction(prior, meta["domain_id"], evicted)
        marker = {"schema_version": HISTORY_ROLLOVER_VERSION,
                  "domain_id": meta["domain_id"],
                  "new_record": old,
                  "evicted": [{"transaction_id": row["transaction_id"],
                               "record_digest": p.digest(row)} for row in evicted],
                  "previous_compaction": prior,
                  "compaction": compaction,
                  "execution_authorization": False}
        p.validate_schema("p5-r04-history-rollover", marker)
        if exists(history, HISTORY_NEXT):
            _error("P5_R04_HISTORY_ROLLOVER_UNCERTAIN")
        atomic_record(history, HISTORY_NEXT, marker, schema="p5-r04-history-rollover")
    _resume_history_rollover(fd)


def _intent_matches_shared(intent, shared):
    if intent is None:
        _error("P5_R04_PUBLICATION_INTENT_MISSING")
    if intent["transaction_id"] not in {None, shared["transaction_id"]}:
        _error("P5_R04_PUBLICATION_INTENT_CONFLICT")
    value = intent["reservation"]
    p.validate_schema("p5-producer-reservation", value)
    expected = {"reservation_id": shared["local_reservation_id"],
                "workspace": shared["workspace"],
                "producer": shared["producer"],
                "producer_id": shared["producer_id"],
                "scope": shared["scope"],
                "source_head": shared["source_head"],
                "source_tree": shared["source_tree"],
                "policy_digest": shared["policy_digest"],
                "filesystems": shared["filesystems"]}
    for key, expected_value in expected.items():
        if value.get(key) != expected_value:
            _error("P5_R04_BINDING_INVALID")
    if value.get("coordination") is not None:
        link = value["coordination"]
        if link.get("domain_id") != shared["domain_id"] \
                or link.get("transaction_id") != shared["transaction_id"]:
            _error("P5_R04_PUBLICATION_INTENT_CONFLICT")
    return value


def _current_source_matches(root, shared):
    import dev_storage_reservation as reservations
    if (reservations.git(root, "rev-parse", "HEAD") != shared["source_head"]
            or reservations.git(root, "rev-parse", "HEAD^{tree}") != shared["source_tree"]
            or p.digest(p.load_json(p.CONTRACT / "policy.json")) != shared["policy_digest"]):
        _error("P5_R04_SOURCE_OR_POLICY_CHANGED")


def _recover_local_publication(root, shared):
    """Resume only a prepared/local-published claim with an exact intent."""
    if shared["state"] not in {"prepared", "local_published", "settlement_pending"}:
        _error("P5_R04_LOCAL_LINK_MISSING")
    intent = _scan_local_intent(root, shared["local_reservation_id"])
    value = _intent_matches_shared(intent, shared)
    _current_source_matches(root, shared)
    if shared["state"] == "settlement_pending":
        retained = shared.get("settlement_disposition") == "retained_incomplete"
        expected_state = "retained_incomplete" if retained else "completed"
        if (intent["state"] != expected_state or value["state"] != expected_state
                or not value.get("terminal_digest")
                or retained and not value.get("retained_digest")):
            _error("P5_R04_LOCAL_SETTLEMENT_UNPROVEN")
    elif intent["state"] not in {"prepared", "local_published"} \
            or value["state"] != "active":
        _error("P5_R04_PUBLICATION_INTENT_CONFLICT")
    link = value.get("coordination") or {
        "schema_version": LOCAL_LINK_VERSION,
        "domain_id": shared["domain_id"],
        "transaction_id": shared["transaction_id"],
        "state": ("retained_incomplete" if value["state"] == "retained_incomplete"
                  else "completed" if value["state"] == "completed" else "local_published")}
    if (link["domain_id"] != shared["domain_id"]
            or link["transaction_id"] != shared["transaction_id"]):
        _error("P5_R04_PUBLICATION_INTENT_CONFLICT")
    value = {**value, "coordination": link}
    import dev_storage_reservation as reservations
    current = _local_reservation(root)
    if current is None:
        reservations.fence_p3(root)
        with reservations.gate(root, create=True, coordination=False) as (fd, workspace):
            if reservations.current(fd, workspace) is None:
                reservations.publish(fd, value)
            else:
                current = reservations.current(fd, workspace)
                if current != value:
                    _error("P5_R04_LOCAL_LINK_MISMATCH")
    else:
        if current != value:
            _error("P5_R04_LOCAL_LINK_MISMATCH")
    if shared["state"] == "settlement_pending":
        if shared.get("settlement_disposition") == "retained_incomplete":
            return settle_retained_incomplete(root, shared["transaction_id"])
        return settle(root, shared["transaction_id"])
    linked = link_local(root, shared["transaction_id"])
    update_local_intent(root, value, state=("retained_incomplete"
                        if value["state"] == "retained_incomplete"
                        else "completed" if value["state"] == "completed"
                        else "local_published"))
    return linked


def prepare(root, *, producer, scope, local_reservation_id, source_head,
            source_tree, policy_digest, filesystems):
    """Publish a prepared shared claim before local P5 publication."""
    marker = validate_enrollment(root, resume_rollover=True)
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
            _resume_history_rollover(fd)
            meta = _validate_domain(_scan_domain(fd), fd, expected=marker)
            old = _slot(fd)
            if old is not None and old["state"] not in TERMINAL_STATES:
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
                "p3_operation_id": None,
                "execution_authorization": False,
            }
            _replace(fd, value)
            return value


def link_local(root, transaction_id):
    marker = validate_enrollment(root, resume_rollover=True)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] in TERMINAL_STATES:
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
    marker = validate_enrollment(root, resume_rollover=True)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] in TERMINAL_STATES:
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
    marker = validate_enrollment(root, resume_rollover=True)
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
    marker = validate_enrollment(root, resume_rollover=True)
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


def _retained_settlement_pending(root, transaction_id):
    marker = validate_enrollment(root, resume_rollover=True)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] == "retained_incomplete":
                return value
            if value["state"] == "completed":
                _error("P5_R04_TERMINAL_CONFLICT")
            local = _read_and_validate_local(root, value)
            if (local["state"] != "retained_incomplete"
                    or not local.get("terminal_digest")
                    or not local.get("retained_digest")):
                _error("P5_R04_LOCAL_SETTLEMENT_UNPROVEN")
            if value.get("terminal_digest") not in {None, local["terminal_digest"]}:
                _error("P5_R04_TERMINAL_CONFLICT")
            if value.get("retained_digest") not in {None, local["retained_digest"]}:
                _error("P5_R04_TERMINAL_CONFLICT")
            updated = {**value, "state": "settlement_pending",
                       "settlement_disposition": "retained_incomplete",
                       "updated_at": now_utc(),
                       "local_binding_digest": _local_identity(local),
                       "r03_binding_digest": _r03_digest(local),
                       "terminal_digest": local["terminal_digest"],
                       "retained_digest": local["retained_digest"]}
            _replace(fd, updated)
            return updated


def _finish_retained_settlement(root, transaction_id):
    marker = validate_enrollment(root, resume_rollover=True)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd):
            value = _check_slot(_slot(fd), marker, transaction_id)
            if value["state"] == "retained_incomplete":
                return value
            if (value["state"] != "settlement_pending"
                    or value.get("settlement_disposition") != "retained_incomplete"):
                _error("P5_R04_TRANSITION_INVALID")
            local = _read_and_validate_local(root, value)
            if (local["state"] != "retained_incomplete"
                    or local.get("terminal_digest") != value["terminal_digest"]
                    or local.get("retained_digest") != value["retained_digest"]):
                _error("P5_R04_TERMINAL_CONFLICT")
            updated = {**value, "state": "retained_incomplete", "updated_at": now_utc()}
            _replace(fd, updated)
            return updated


def settle_retained_incomplete(root, transaction_id):
    """Settle an explicitly retained artifact without claiming success."""
    pending = _retained_settlement_pending(root, transaction_id)
    if pending["state"] == "retained_incomplete":
        return pending
    return _finish_retained_settlement(root, transaction_id)


def reconcile(root, transaction_id):
    """Use exact R03 recovery, then settle the shared claim idempotently."""
    marker = validate_enrollment(root, resume_rollover=True)
    with _open_state(_state_path(), create=False) as current_fd:
        if current_fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(current_fd, shared=True):
            current = _slot(current_fd)
    if (current is not None and current.get("transaction_id") == transaction_id
            and current.get("producer") == "p3-lifecycle"):
        return reconcile_lifecycle(root, transaction_id)
    with _open_state(_state_path(), create=False) as fd:
        if fd is None:
            _error("P5_R04_COORDINATOR_UNAVAILABLE")
        with lock(fd, shared=True):
            value = _slot(fd)
            if value is None or value.get("transaction_id") != transaction_id:
                with relative_dir(fd, HISTORY, private=True) as history:
                    name = transaction_id + ".json" if re.fullmatch(r"[a-f0-9]{32}", str(transaction_id)) else None
                    if name is not None and exists(history, name):
                        return record(history, name, "p5-r04-coordination")
                    if exists(history, HISTORY_COMPACTION):
                        _error("P5_R04_TRANSACTION_OUTSIDE_REPLAY_WINDOW")
                _check_slot(value, marker, transaction_id)
            _check_slot(value, marker, transaction_id)
    if value["state"] in TERMINAL_STATES:
        return value
    local = _local_reservation(root)
    if local is None or local.get("reservation_id") != value.get("local_reservation_id"):
        if value["state"] in {"prepared", "local_published", "settlement_pending"}:
            return _recover_local_publication(root, value)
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
    if local["state"] == "retained_incomplete":
        return settle_retained_incomplete(root, transaction_id)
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


def _authoritative_p3_receipt(root, value):
    operation_id = value.get("p3_operation_id")
    if not isinstance(operation_id, str) or not re.fullmatch(r"[a-f0-9]{64}", operation_id):
        _error("P5_R04_P3_OPERATION_BINDING_MISSING")
    try:
        from dev_storage_receipts import open_store
        with open_store(root) as store, lock(store.domain, shared=True):
            receipt = store.read_effective_receipt(operation_id)
            if store.active()["operation_id"] is not None:
                _error("P5_R04_P3_QUIESCENCE_UNPROVEN")
    except p.PolicyError:
        raise
    except (FileNotFoundError, OSError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_R04_P3_RECEIPT_UNCERTAIN") from exc
    if (not isinstance(receipt, dict) or receipt.get("operation_id") != operation_id
            or receipt.get("outcome") != "completed"
            or receipt.get("verification") != "verified"
            or receipt.get("recovery_required") is not False):
        _error("P5_R04_P3_TERMINAL_UNPROVEN")
    return receipt


def begin_lifecycle(root, *, operation_id=None):
    """Durably serialize an enrolled P3 lifecycle operation."""
    if operation_id is not None and (not isinstance(operation_id, str)
                                     or not re.fullmatch(r"[a-f0-9]{64}", operation_id)):
        _error("P5_R04_P3_OPERATION_BINDING_INVALID")
    marker = validate_enrollment(root, resume_rollover=True)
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
            _resume_history_rollover(fd)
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
                "terminal_digest": None,
                "p3_operation_id": operation_id,
                "execution_authorization": False,
            }
            _replace(fd, value)
            return value


def finish_lifecycle(root, transaction_id):
    marker = validate_enrollment(root, resume_rollover=True)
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
            try:
                receipt = _authoritative_p3_receipt(root, value)
            except p.PolicyError:
                updated = {**value, "state": "interrupted", "updated_at": now_utc()}
                _replace(fd, updated)
                return updated
            updated = {**value, "state": "completed",
                       "terminal_digest": p.digest(receipt), "updated_at": now_utc()}
            _replace(fd, updated)
            return updated


def interrupt_lifecycle(root, transaction_id):
    marker = validate_enrollment(root, resume_rollover=True)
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


def reconcile_lifecycle(root, transaction_id):
    """Complete an interrupted P3 claim only from its exact terminal receipt."""
    marker = validate_enrollment(root, resume_rollover=True)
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
            _current_source_matches(root, value)
            receipt = _authoritative_p3_receipt(root, value)
            updated = {**value, "state": "completed", "terminal_digest": p.digest(receipt),
                       "updated_at": now_utc()}
            _replace(fd, updated)
            return updated


@contextmanager
def lifecycle(root, *, operation_id=None):
    value = begin_lifecycle(root, operation_id=operation_id)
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
    status_cli = sub.add_parser("status")
    formats = status_cli.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("json", "rich", "text"))
    formats.add_argument("--json", action="store_const", dest="format", const="json")
    status_cli.add_argument("--interactive", action="store_true")
    sub.add_parser("enroll")
    reconcile_parser = sub.add_parser("reconcile")
    reconcile_parser.add_argument("--transaction", required=True)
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
            value = status(p.ROOT)
        elif args.command == "enroll":
            value = enroll(p.ROOT)
        else:
            value = reconcile(p.ROOT, args.transaction)
        if view:
            view.show("R04 / Workspace coordination", value)
        else:
            print(p.canonical(value).decode())
        return 2 if value.get("status") == "blocked" else 0
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_R04_COORDINATOR_ERROR"
        error = {"status": "blocked", "reason_codes": [code],
                           "execution_authorization": False}
        if view:
            view.show("R04 / Workspace coordination", error)
        else:
            print(p.canonical(error).decode())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
