"""P3 private, no-clobber local evidence store. Final receipts are immutable."""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import hashlib
import hmac
import os
import re
import secrets
import stat
import time
import uuid

import dev_storage_policy as p
from dev_storage_fs import (absolute_dir, component, identity, open_member, read_bounded,
                            relative_dir, rename_noreplace, require_private, same_mount)
from dev_storage_planning import admit_plan, check_id

DOMAIN = ".pocketlab-dev/storage-p3"
MAX_OPERATIONS = 1024
MAX_RECORD = 256 * 1024
MAX_HISTORY = 100
LOCK_SECONDS = 1.0
APPROVAL_VERSION = "pocketlab-lite.dev-storage-approval/v1"
OPERATION_VERSION = "pocketlab-lite.dev-storage-operation/v1"
RECEIPT_VERSION = "pocketlab-lite.dev-storage-receipt/v1"


def reason(exc):
    value = str(exc) if isinstance(exc, p.PolicyError) else ""
    return value if re.fullmatch(r"[A-Z][A-Z0-9_]{0,159}", value) else (
        "P3_INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "P3_OPERATION_ERROR")


def atomic_bytes(fd, name, raw, *, limit=MAX_RECORD):
    component(name)
    if not raw or len(raw) > limit:
        raise p.PolicyError("P3_RECORD_LIMIT")
    temporary = ".partial-" + uuid.uuid4().hex
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    descriptor = os.open(temporary, flags, 0o600, dir_fd=fd)
    # Leave uncertain partial evidence rather than deleting an unknown file.
    with os.fdopen(descriptor, "wb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    rename_noreplace(fd, temporary, fd, name)
    os.fsync(fd)


def atomic_record(fd, name, value, *, schema=None):
    if schema:
        p.validate_schema(schema, value)
    atomic_bytes(fd, name, p.canonical(value) + b"\n")


def record(fd, name, schema=None):
    value = p.decode(read_bounded(fd, name, MAX_RECORD))
    if not isinstance(value, dict):
        raise p.PolicyError("P3_RECORD_INVALID")
    if schema:
        p.validate_schema(schema, value)
    return value


@contextmanager
def lock(fd):
    """Lock an already-open private directory; never expire another owner's lock."""
    deadline = time.monotonic() + LOCK_SECONDS
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise p.PolicyError("P3_LOCK_BUSY")
            time.sleep(0.025)
    try:
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)


def exists(fd, name):
    component(name)
    try:
        os.stat(name, dir_fd=fd, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


def ids(fd):
    values = []
    with os.scandir(fd) as entries:
        for index, entry in enumerate(entries):
            if index >= MAX_OPERATIONS:
                raise p.PolicyError("P3_HISTORY_BOUND")
            if re.fullmatch(r"[a-f0-9]{64}", entry.name):
                if not entry.is_dir(follow_symlinks=False):
                    raise p.PolicyError("P3_OPERATION_RECORD_UNSAFE")
                values.append(entry.name)
            elif not entry.name.startswith(".partial-"):
                raise p.PolicyError("P3_UNKNOWN_OPERATION_RECORD")
    return sorted(values)


class Store:
    def __init__(self, root_fd, domain_fd):
        self.root = root_fd
        self.domain = domain_fd
        require_private(domain_fd)
        same_mount(domain_fd, root_fd)

    @contextmanager
    def directory(self, name):
        with relative_dir(self.domain, name, private=True) as fd:
            yield fd

    def stable(self):
        with relative_dir(self.root, DOMAIN) as current:
            require_private(current)
            if identity(current) != identity(self.domain):
                raise p.PolicyError("P3_DOMAIN_CHANGED")

    def key(self):
        raw = read_bounded(self.domain, "approval-key", 32)
        if len(raw) != 32:
            raise p.PolicyError("P3_APPROVAL_KEY_INVALID")
        return raw

    def _mac(self, approval, plan):
        return hmac.new(self.key(), p.canonical({"approval": approval, "plan": plan}),
                        hashlib.sha256).hexdigest()

    def issue_approval(self, plan, at, intent):
        plan_id = plan["plan_id"]
        admit_plan(plan, at=at, expected=plan_id)
        if intent != "authorize:" + plan["action"] + ":" + plan_id:
            raise p.PolicyError("P3_EXPLICIT_INTENT_REQUIRED")
        if plan["reasons"]:
            raise p.PolicyError("P3_PLAN_BLOCKED")
        with self.directory("approvals") as fd:
            name = plan_id + ".json"
            if exists(fd, name):
                approval, old = self.load_approval(plan_id, at=at)
                if old != plan:
                    raise p.PolicyError("P3_APPROVAL_CONFLICT")
                return approval
            approval = {"schema_version": APPROVAL_VERSION, "plan_id": plan_id,
                        "artifact_id": plan["artifact_id"], "action": plan["action"],
                        "destination": plan["destination"], "operator_uid": os.geteuid(),
                        "approved_at": p.utc(at), "expires_at": plan["expires_at"],
                        "intent": "explicit-exact-plan"}
            approval["approval_id"] = p.digest(approval)
            p.validate_schema("p3-approval", approval)
            atomic_record(fd, name, {"approval": approval, "plan": plan,
                                     "mac": self._mac(approval, plan)})
            return approval

    def load_approval(self, plan_id, *, at=None, approval_id=None):
        check_id(plan_id)
        with self.directory("approvals") as fd:
            envelope = record(fd, plan_id + ".json")
        if set(envelope) != {"approval", "plan", "mac"}:
            raise p.PolicyError("P3_APPROVAL_ENVELOPE_INVALID")
        approval, plan = envelope["approval"], envelope["plan"]
        p.validate_schema("p3-approval", approval)
        admit_plan(plan, at=at, expected=plan_id)
        mac = envelope["mac"]
        if not isinstance(mac, str) or not hmac.compare_digest(mac, self._mac(approval, plan)):
            raise p.PolicyError("P3_APPROVAL_PROVENANCE_INVALID")
        actual = p.digest({k: v for k, v in approval.items() if k != "approval_id"})
        if (approval["approval_id"] != actual
                or (approval_id is not None and check_id(approval_id) != actual)
                or approval["plan_id"] != plan_id
                or approval["artifact_id"] != plan["artifact_id"]
                or approval["action"] != plan["action"]
                or approval["destination"] != plan["destination"]
                or approval["operator_uid"] != os.geteuid()
                or approval["expires_at"] != plan["expires_at"]
                or not p.instant(plan["created_at"]) <= p.instant(approval["approved_at"]) < p.instant(plan["expires_at"])):
            raise p.PolicyError("P3_APPROVAL_BINDING_INVALID")
        if at is not None and p.instant(at) < p.instant(approval["approved_at"]):
            raise p.PolicyError("P3_APPROVAL_FUTURE")
        return approval, plan

    @contextmanager
    def operation(self, operation_id, *, create=False):
        check_id(operation_id)
        with self.directory("operations") as parent:
            if create:
                if len(ids(parent)) >= MAX_OPERATIONS:
                    raise p.PolicyError("P3_HISTORY_BOUND")
                os.mkdir(operation_id, 0o700, dir_fd=parent)
                os.fsync(parent)
            with relative_dir(parent, operation_id, private=True) as fd:
                yield fd

    def operation_exists(self, operation_id):
        check_id(operation_id)
        with self.directory("operations") as fd:
            return exists(fd, operation_id)

    def operation_ids(self):
        with self.directory("operations") as fd:
            return ids(fd)

    def state(self, fd, plan, approval, state, at, *, effects=(), reasons=()):
        payload = {"schema_version": OPERATION_VERSION, "operation_id": plan["plan_id"],
                   "plan_id": plan["plan_id"], "approval_id": approval["approval_id"],
                   "artifact_id": plan["artifact_id"], "action": plan["action"], "state": state,
                   "recorded_at": p.utc(at), "reason_codes": sorted(set(reasons)),
                   "effects": list(effects)}
        atomic_record(fd, state + ".json", payload, schema="p3-operation")
        return payload

    def receipt(self, fd, plan, approval, outcome, at, *, effects=(), reasons=(),
                before=None, after=None, archive_digest=None, verified=False):
        payload = {"schema_version": RECEIPT_VERSION, "operation_id": plan["plan_id"],
                   "plan_id": plan["plan_id"], "approval_id": approval["approval_id"],
                   "artifact_id": plan["artifact_id"], "action": plan["action"],
                   "policy_digest": plan["policy_digest"], "registry_digest": plan["registry_digest"],
                   "destination": plan["destination"], "source_before": before,
                   "source_after": after, "archive_digest": archive_digest,
                   "outcome": outcome, "reason_codes": sorted(set(reasons)), "effects": list(effects),
                   "verification": "verified" if verified else "not_applicable" if outcome == "blocked" else "unverified",
                   "recorded_at": p.utc(at), "actual_reclaimed_bytes": None,
                   "measurement_complete": False,
                   "recovery_required": outcome in {"interrupted", "recovery_required"}}
        atomic_record(fd, "receipt.json", payload, schema="p3-receipt")
        return payload

    def read_receipt(self, operation_id):
        with self.operation(operation_id) as fd:
            if not exists(fd, "receipt.json"):
                return None
            value = record(fd, "receipt.json", "p3-receipt")
            if value["outcome"] == "completed":
                expected = {"archive": "archive_verified", "quarantine": "quarantined",
                            "retire": "completed", "restore": "completed"}[value["action"]]
                if (not exists(fd, expected + ".json")
                        or any(exists(fd, state + ".json") for state in ("recovery_required", "interrupted", "failed", "blocked"))):
                    raise p.PolicyError("P3_RECEIPT_STATE_CONFLICT")
                stage = record(fd, expected + ".json", "p3-operation")
                if (stage["operation_id"] != operation_id or stage["state"] != expected
                        or stage["effects"] != value["effects"] or stage["approval_id"] != value["approval_id"]):
                    raise p.PolicyError("P3_RECEIPT_STATE_CONFLICT")
        approval, plan = self.load_approval(operation_id)
        if (value["operation_id"] != operation_id or value["plan_id"] != operation_id
                or value["approval_id"] != approval["approval_id"]
                or value["artifact_id"] != plan["artifact_id"] or value["action"] != plan["action"]
                or value["destination"] != plan["destination"]
                or value["policy_digest"] != plan["policy_digest"]
                or value["registry_digest"] != plan["registry_digest"]):
            raise p.PolicyError("P3_RECEIPT_BINDING_INVALID")
        return value

    def journal(self, operation_id):
        _, plan = self.load_approval(operation_id)
        states = []
        with self.operation(operation_id) as fd:
            for name in ("approved", "revalidating", "executing", "archive_verified",
                         "quarantined", "completed", "blocked", "failed", "interrupted", "recovery_required"):
                if exists(fd, name + ".json"):
                    row = record(fd, name + ".json", "p3-operation")
                    if row["operation_id"] != operation_id or row["state"] != name or row["artifact_id"] != plan["artifact_id"]:
                        raise p.PolicyError("P3_JOURNAL_BINDING_INVALID")
                    states.append(row)
        return states

    def history(self, *, limit=20, cursor=None, outcome=None):
        if not 1 <= limit <= MAX_HISTORY:
            raise p.PolicyError("P3_HISTORY_LIMIT")
        if cursor is not None:
            check_id(cursor)
        allowed = {"completed", "blocked", "failed", "interrupted", "recovery_required"}
        if outcome is not None and outcome not in allowed:
            raise p.PolicyError("P3_OUTCOME_INVALID")
        rows = []
        for oid in self.operation_ids():
            if cursor is not None and oid <= cursor:
                continue
            try:
                receipt = self.read_receipt(oid)
                item = receipt if receipt is not None else {
                    "operation_id": oid, "outcome": "recovery_required",
                    "reason_codes": ["P3_FINAL_RECEIPT_MISSING"], "recovery_required": True}
            except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                item = {"operation_id": oid, "outcome": "recovery_required",
                        "reason_codes": ["P3_EVIDENCE_UNCERTAIN"], "recovery_required": True}
            if outcome is None or item["outcome"] == outcome:
                rows.append(item)
                if len(rows) > limit:
                    break
        return {"records": rows[:limit],
                "next_cursor": rows[limit - 1]["operation_id"] if len(rows) > limit else None,
                "ordering": "operation_id_ascending", "execution_authorization": False}


@contextmanager
def open_store(root):
    with absolute_dir(root) as repo, relative_dir(repo, DOMAIN) as domain:
        yield Store(repo, domain)
