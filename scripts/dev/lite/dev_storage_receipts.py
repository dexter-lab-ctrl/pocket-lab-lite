"""P3 private, no-clobber local evidence store. Final receipts are immutable."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import hmac
import os
import re
import secrets
import stat
import uuid

import dev_storage_policy as p
import dev_storage_observation as observation
from dev_storage_fs import (absolute_dir, component, identity, open_member, read_bounded,
                            relative_dir, rename_noreplace, require_private, same_mount, descriptor_lease)
from dev_storage_planning import admit_plan, check_id

DOMAIN = ".pocketlab-dev/storage-p3"
MAX_SHARD_INSPECT = 4096
MAX_QUERY_INSPECT = 1024
INDEX_VERSION = 'pocketlab-lite.dev-storage-index/v2'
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


def atomic_record(fd, name, value, *, schema=None, limit=MAX_RECORD):
    if schema:
        p.validate_schema(schema, value)
    atomic_bytes(fd, name, p.canonical(value) + b"\n", limit=limit)


def record(fd, name, schema=None, *, limit=MAX_RECORD):
    value = p.decode(read_bounded(fd, name, limit))
    if not isinstance(value, dict):
        raise p.PolicyError("P3_RECORD_INVALID")
    if schema:
        p.validate_schema(schema, value)
    return value


@contextmanager
def lock(fd, *, shared=False, timeout=LOCK_SECONDS, cancelled=None):
    """Existing receipt/producer lock domain; optionally coordinate readers."""
    with descriptor_lease(fd, shared=shared, timeout=observation.remaining(timeout), cancelled=cancelled):
        yield


def exists(fd, name):
    component(name)
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
        if observation.active():
            with open_member(fd, name, directory=stat.S_ISDIR(info.st_mode), metadata_only=True):
                pass
        return True
    except FileNotFoundError:
        observation.missing(fd)
        return False


def ids(fd):
    values = []
    with os.scandir(fd) as entries:
        for index, entry in enumerate(entries):
            if index >= MAX_SHARD_INSPECT:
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
            approval = {"schema_version": APPROVAL_VERSION.replace("/v1", "/v2") if plan["action"] == "recover" else APPROVAL_VERSION, "plan_id": plan_id,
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

    def seal(self, body):
        mac = hmac.new(self.key(), p.canonical(body), hashlib.sha256).hexdigest()
        return {"body": body, "mac": mac}

    def unseal(self, envelope):
        if (not isinstance(envelope, dict) or set(envelope) != {"body", "mac"}
                or not isinstance(envelope["mac"], str)
                or not hmac.compare_digest(self.seal(envelope["body"])["mac"], envelope["mac"])):
            raise p.PolicyError("P3_EVIDENCE_PROVENANCE_INVALID")
        return envelope["body"]

    def active(self):
        body = self.unseal(record(self.domain, "active.json"))
        if (set(body) != {"version", "domain", "operation_id", "run", "approval_id"}
                or body["version"] != INDEX_VERSION
                or body["domain"] != p.digest(identity(self.domain))):
            raise p.PolicyError("P3_INDEX_UNCERTAIN")
        if body["operation_id"] is None:
            if body["run"] is not None or body["approval_id"] is not None:
                raise p.PolicyError("P3_INDEX_UNCERTAIN")
        else:
            check_id(body["operation_id"])
            check_id(body["approval_id"])
            if not isinstance(body["run"], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", body["run"]):
                raise p.PolicyError("P3_INDEX_UNCERTAIN")
        return body

    def _write_active(self, oid, run, approval_id):
        body = {"version": INDEX_VERSION, "domain": p.digest(identity(self.domain)),
                "operation_id": oid, "run": run, "approval_id": approval_id}
        # The mutable pointer is not historical evidence. Journal/receipt
        # records remain immutable. Replace only under the domain lock.
        temporary = ".partial-active-" + uuid.uuid4().hex
        atomic_record(self.domain, temporary, self.seal(body))
        os.replace(temporary, "active.json", src_dir_fd=self.domain, dst_dir_fd=self.domain)
        os.fsync(self.domain)

    def begin(self, plan, approval):
        if self.active()["operation_id"] is not None:
            raise p.PolicyError("P3_UNRESOLVED_OPERATION")
        oid, run = plan["plan_id"], plan["producer_run_id"]
        # Durable fence BEFORE any operation directory/index/side effect.
        self._write_active(oid, run, approval["approval_id"])

    def require_clear(self, *, exclude=None):
        active = self.active()
        if active["operation_id"] is not None and active["operation_id"] != exclude:
            raise p.PolicyError("P3_UNRESOLVED_OPERATION")

    def finish(self, plan, approval, receipt):
        oid, run = plan["plan_id"], plan["producer_run_id"]
        active = self.active()
        if (active["operation_id"] != oid or active["run"] != run
                or active["approval_id"] != approval["approval_id"]):
            raise p.PolicyError("P3_INDEX_UNCERTAIN")
        if receipt["recovery_required"]:
            return
        if self.read_receipt(oid) != receipt:
            raise p.PolicyError("P3_RECEIPT_BINDING_INVALID")
        if receipt["outcome"] == "completed" and plan["action"] in {"quarantine", "retire", "restore"}:
            self.publish_lineage(run, plan["action"], oid, receipt)
        self._write_active(None, None, None)

    @staticmethod
    def lineage_slot(producer, run, profile=None):
        if producer == "p3-qualification-fixture":
            return run
        key = [producer, run]
        if profile not in {None, "p4-small-completion-summary/v1"}:
            key.append(profile)
        return "p4-" + p.digest(key)

    def publish_lineage(self, run, action, oid, receipt):
        component(run)
        check_id(oid)
        if action not in {"quarantine", "retire", "restore"}:
            raise p.PolicyError("P3_LINEAGE_INVALID")
        _, plan = self.load_approval(oid)
        if plan["producer_run_id"] != run or plan["action"] != action:
            raise p.PolicyError("P3_LINEAGE_CONFLICT")
        scoped = plan["schema_version"] == "pocketlab-lite.dev-storage-plan/v3"
        producer = plan["producer_id"]
        profile = (plan.get("details", {}).get("profile") or {}).get("profile_id")
        slot = self.lineage_slot(producer, run, profile) if scoped else run
        # Older P4 records used a producer/run-only slot. Preserve matching
        # historical records; never let another class's record grant authority.
        prior = self.lineage(run, action, producer=producer, profile=profile)
        if prior is not None:
            if prior != (oid, receipt):
                raise p.PolicyError("P3_LINEAGE_CONFLICT")
            return
        with self.directory("lineage") as index:
            with relative_dir(index, slot, create=True, private=True) as fd:
                name = action + ".json"
                body = {"operation_id": oid, "run": run, "action": action,
                        "receipt_digest": p.digest(receipt)}
                if scoped:
                    body["producer_id"] = producer
                if exists(fd, name):
                    if self.unseal(record(fd, name)) != body:
                        raise p.PolicyError("P3_LINEAGE_CONFLICT")
                else:
                    atomic_record(fd, name, self.seal(body))

    def lineage(self, run, action, *, producer="p3-qualification-fixture", profile=None):
        component(run)
        if action not in {"quarantine", "retire", "restore"}:
            raise p.PolicyError("P3_LINEAGE_INVALID")
        scoped = producer != "p3-qualification-fixture"
        slot = self.lineage_slot(producer, run, profile)
        legacy = self.lineage_slot(producer, run)
        found = []
        for candidate in dict.fromkeys((slot, legacy)):
            try:
                with self.directory("lineage/" + candidate) as fd:
                    body = self.unseal(record(fd, action + ".json"))
            except FileNotFoundError:
                continue
            keys = {"operation_id", "run", "action", "receipt_digest"} | ({"producer_id"} if scoped else set())
            if (set(body) != keys or (scoped and body["producer_id"] != producer)
                    or body["run"] != run or body["action"] != action):
                raise p.PolicyError("P3_LINEAGE_CONFLICT")
            oid = check_id(body["operation_id"])
            receipt = self.read_effective_receipt(oid)
            _, plan = self.load_approval(oid)
            if (receipt is None or p.digest(receipt) != body["receipt_digest"]
                    or plan["producer_run_id"] != run or plan["action"] != action
                    or plan["producer_id"] != producer
                    or receipt["outcome"] != "completed" or receipt["recovery_required"]):
                raise p.PolicyError("P3_LINEAGE_CONFLICT")
            actual = (plan.get("details", {}).get("profile") or {}).get("profile_id")
            if scoped and actual != profile:
                if candidate == legacy:
                    continue
                raise p.PolicyError("P3_LINEAGE_CONFLICT")
            found.append((oid, receipt))
        if len(found) > 1 and found[0] != found[1]:
            raise p.PolicyError("P3_LINEAGE_CONFLICT")
        return found[0] if found else None

    @contextmanager
    def operation(self, operation_id, *, create=False):
        check_id(operation_id)
        with self.directory("operations") as parent:
            if create:
                active = self.active()
                if active["operation_id"] != operation_id:
                    raise p.PolicyError("P3_INDEX_UNCERTAIN")
                if exists(parent, operation_id):
                    raise p.PolicyError("P3_OPERATION_ID_CONFLICT")
                with relative_dir(parent, "p-" + operation_id[:2], create=True, private=True) as shard:
                    os.mkdir(operation_id, 0o700, dir_fd=shard)
                    os.fsync(shard)
                    with relative_dir(shard, operation_id, private=True) as fd:
                        atomic_record(fd, "index.json", self.seal(active))
                        self.publish_artifact_index(active)
                        yield fd
                return
            # Explicit read-only compatibility for legacy flat records.
            legacy = exists(parent, operation_id)
            relative = "p-" + operation_id[:2] + "/" + operation_id
            if legacy:
                try:
                    with relative_dir(parent, "p-" + operation_id[:2]) as shard:
                        if exists(shard, operation_id):
                            raise p.PolicyError("P3_OPERATION_ID_CONFLICT")
                except FileNotFoundError:
                    pass
                relative = operation_id
            with relative_dir(parent, relative, private=True) as fd:
                if not legacy:
                    body = self.unseal(record(fd, "index.json"))
                    approval, plan = self.load_approval(operation_id)
                    if (body != {"version": INDEX_VERSION, "domain": p.digest(identity(self.domain)),
                                "operation_id": operation_id, "run": plan["producer_run_id"],
                                "approval_id": approval["approval_id"]}):
                        raise p.PolicyError("P3_INDEX_UNCERTAIN")
                    self.verify_artifact_index(body)
                yield fd

    def operation_exists(self, operation_id):
        check_id(operation_id)
        with self.directory("operations") as fd:
            if exists(fd, operation_id):
                return True
            try:
                with relative_dir(fd, "p-" + operation_id[:2], private=True) as shard:
                    return exists(shard, operation_id)
            except FileNotFoundError:
                return False

    def operation_ids(self, *, cursor=None):
        """Primary sharded journal layout, not a derived list of authority."""
        with self.directory("operations") as parent:
            legacy = []
            prefixes = set()
            with os.scandir(parent) as children:
                for index, entry in enumerate(children):
                    if index >= MAX_SHARD_INSPECT:
                        raise p.PolicyError("P3_HISTORY_BOUND")
                    if re.fullmatch(r"p-[a-f0-9]{2}", entry.name) and entry.is_dir(follow_symlinks=False):
                        prefixes.add(entry.name[2:])
                    elif re.fullmatch(r"[a-f0-9]{64}", entry.name) and entry.is_dir(follow_symlinks=False):
                        legacy.append(entry.name)
                    else:
                        raise p.PolicyError("P3_INDEX_UNCERTAIN")
            prefixes.update(x[:2] for x in legacy)
            for prefix in sorted(prefixes):
                if cursor is not None and prefix < cursor[:2]:
                    continue
                values = [x for x in legacy if x.startswith(prefix)]
                try:
                    with relative_dir(parent, "p-" + prefix, private=True) as shard:
                        values.extend(ids(shard))
                except FileNotFoundError:
                    pass
                if len(values) != len(set(values)) or any(not x.startswith(prefix) for x in values):
                    raise p.PolicyError("P3_INDEX_UNCERTAIN")
                for oid in sorted(values):
                    if cursor is None or oid > cursor:
                        yield oid

    def publish_artifact_index(self, active):
        run, oid = component(active["run"]), check_id(active["operation_id"])
        with self.directory("by-artifact") as root:
            with relative_dir(root, run + "/p-" + oid[:2], create=True, private=True) as fd:
                name = oid + ".json"
                if exists(fd, name):
                    if self.unseal(record(fd, name)) != active:
                        raise p.PolicyError("P3_INDEX_UNCERTAIN")
                else:
                    atomic_record(fd, name, self.seal(active))

    def verify_artifact_index(self, body):
        oid, run = check_id(body["operation_id"]), component(body["run"])
        with self.directory("by-artifact/" + run + "/p-" + oid[:2]) as fd:
            if self.unseal(record(fd, oid + ".json")) != body:
                raise p.PolicyError("P3_INDEX_UNCERTAIN")

    def artifact_operations(self, run, *, cursor=None):
        component(run)
        try:
            with self.directory("by-artifact/" + run) as root:
                prefixes = []
                with os.scandir(root) as entries:
                    for entry in entries:
                        if len(prefixes) >= 256 or not re.fullmatch(r"p-[a-f0-9]{2}", entry.name) or not entry.is_dir(follow_symlinks=False):
                            raise p.PolicyError("P3_INDEX_UNCERTAIN")
                        prefixes.append(entry.name)
                for prefix in sorted(prefixes):
                    if cursor and prefix[2:] < cursor[:2]:
                        continue
                    with relative_dir(root, prefix, private=True) as shard:
                        names = []
                        with os.scandir(shard) as entries:
                            for entry in entries:
                                if len(names) >= MAX_SHARD_INSPECT or not re.fullmatch(r"[a-f0-9]{64}\.json", entry.name) or not entry.is_file(follow_symlinks=False):
                                    raise p.PolicyError("P3_INDEX_UNCERTAIN")
                                names.append(entry.name[:-5])
                        for oid in sorted(names):
                            if not oid.startswith(prefix[2:]):
                                raise p.PolicyError("P3_INDEX_UNCERTAIN")
                            if cursor is None or oid > cursor:
                                yield oid
        except FileNotFoundError:
            # An active operation cannot disappear through a missing derived
            # index. Exact lookup also requires the primary/index association.
            active = self.active()
            if active["run"] == run:
                raise p.PolicyError("P3_INDEX_UNCERTAIN")
            return

    def unstarted_index(self, oid):
        """Read-only, bounded proof that an interrupted creation had no effects."""
        active = self.active()
        if active["operation_id"] != oid:
            raise p.PolicyError("P3_INDEX_UNCERTAIN")
        with self.directory("operations") as parent:
            with relative_dir(parent, "p-" + oid[:2] + "/" + oid, private=True) as fd:
                with os.scandir(fd) as entries:
                    names = []
                    for entry in entries:
                        if len(names) >= 4:
                            raise p.PolicyError("P3_INDEX_UNCERTAIN")
                        names.append(entry.name)
                if set(names) - {"index.json"}:
                    raise p.PolicyError("P3_INDEX_UNCERTAIN")
                if "index.json" in names and self.unseal(record(fd, "index.json")) != active:
                    raise p.PolicyError("P3_INDEX_UNCERTAIN")
                return {"index_present": "index.json" in names, "identity": p.digest(identity(fd))}

    @contextmanager
    def repair_unstarted_index(self, oid, expected):
        if self.unstarted_index(oid) != expected:
            raise p.PolicyError("P3_INDEX_UNCERTAIN")
        active = self.active()
        with self.directory("operations/p-" + oid[:2] + "/" + oid) as fd:
            if not expected["index_present"]:
                atomic_record(fd, "index.json", self.seal(active))
            self.publish_artifact_index(active)
            yield fd

    def read_effective_receipt(self, oid):
        from dev_storage_recovery import effective_receipt
        return effective_receipt(self, oid)

    def state(self, fd, plan, approval, state, at, *, effects=(), reasons=()):
        payload = {"schema_version": OPERATION_VERSION, "operation_id": plan["plan_id"],
                   "plan_id": plan["plan_id"], "approval_id": approval["approval_id"],
                   "artifact_id": plan["artifact_id"], "action": plan["action"], "state": state,
                   "recorded_at": p.utc(at), "reason_codes": sorted(set(reasons)),
                   "effects": list(effects)}
        atomic_record(fd, state + ".auth.json", self.seal({"operation_id": plan["plan_id"], "digest": p.digest(payload)}))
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
        atomic_record(fd, "receipt.auth.json", self.seal({"operation_id": plan["plan_id"], "digest": p.digest(payload)}))
        atomic_record(fd, "receipt.json", payload, schema="p3-receipt")
        return payload

    def read_receipt(self, operation_id):
        with self.operation(operation_id) as fd:
            if not exists(fd, "receipt.json"):
                return None
            value = record(fd, "receipt.json", "p3-receipt")
            _, admitted_plan = self.load_approval(operation_id)
            if "details" in admitted_plan and self.unseal(record(fd, "receipt.auth.json")) != {"operation_id": operation_id, "digest": p.digest(value)}:
                raise p.PolicyError("P3_RECEIPT_PROVENANCE_INVALID")
            if value["outcome"] == "completed":
                expected = {"archive": "archive_verified", "quarantine": "quarantined",
                            "retire": "completed", "restore": "completed"}[value["action"]]
                if (not exists(fd, expected + ".json")
                        or any(exists(fd, state + ".json") for state in ("recovery_required", "interrupted", "failed", "blocked"))):
                    raise p.PolicyError("P3_RECEIPT_STATE_CONFLICT")
                stage = record(fd, expected + ".json", "p3-operation")
                if "details" in admitted_plan:
                    if self.unseal(record(fd, expected + ".auth.json")) != {"operation_id": operation_id, "digest": p.digest(stage)}:
                        raise p.PolicyError("P3_JOURNAL_PROVENANCE_INVALID")
                    from dev_storage_recovery import read_checkpoint
                    admitted_approval, _ = self.load_approval(operation_id)
                    effect = read_checkpoint(self, fd, admitted_plan, admitted_approval, "effect", required=True)
                    if effect != {"source_after": value["source_after"], "archive_digest": value["archive_digest"]}:
                        raise p.PolicyError("P3_RECEIPT_EFFECT_CONFLICT")
                if (stage["operation_id"] != operation_id or stage["state"] != expected
                        or stage["effects"] != value["effects"] or stage["approval_id"] != value["approval_id"]):
                    raise p.PolicyError("P3_RECEIPT_STATE_CONFLICT")
        approval, plan = self.load_approval(operation_id)
        if (value["operation_id"] != operation_id or value["plan_id"] != operation_id
                or value["approval_id"] != approval["approval_id"]
                or value["artifact_id"] != plan["artifact_id"] or value["action"] != plan["action"]
                or value["destination"] != plan["destination"]
                or value["policy_digest"] != plan["policy_digest"]
                or value["registry_digest"] != plan["registry_digest"]
                or value["source_before"] != plan["source"]["fingerprint"]):
            raise p.PolicyError("P3_RECEIPT_BINDING_INVALID")
        return value

    def journal(self, operation_id):
        approval, plan = self.load_approval(operation_id)
        states = []
        with self.operation(operation_id) as fd:
            for name in ("approved", "revalidating", "executing", "archive_verified",
                         "quarantined", "completed", "blocked", "failed", "interrupted", "recovery_required"):
                if exists(fd, name + ".json"):
                    row = record(fd, name + ".json", "p3-operation")
                    if "details" in plan and self.unseal(record(fd, name + ".auth.json")) != {"operation_id": operation_id, "digest": p.digest(row)}:
                        raise p.PolicyError("P3_JOURNAL_PROVENANCE_INVALID")
                    if (row["operation_id"] != operation_id or row["plan_id"] != operation_id or row["state"] != name
                            or row["artifact_id"] != plan["artifact_id"] or row["approval_id"] != approval["approval_id"]
                            or row["action"] != plan["action"]):
                        raise p.PolicyError("P3_JOURNAL_BINDING_INVALID")
                    states.append(row)
        names = {row["state"] for row in states}
        if ("executing" in names and not {"approved", "revalidating"} <= names) or ("blocked" in names and "executing" in names):
            raise p.PolicyError("P3_JOURNAL_STATE_CONFLICT")
        return states

    def history(self, *, limit=20, cursor=None, outcome=None, run=None, producer=None):
        if not 1 <= limit <= MAX_HISTORY:
            raise p.PolicyError("P3_HISTORY_LIMIT")
        if cursor is not None:
            check_id(cursor)
        allowed = {"completed", "blocked", "failed", "interrupted", "recovery_required"}
        if outcome is not None and outcome not in allowed:
            raise p.PolicyError("P3_OUTCOME_INVALID")
        rows = []
        last = cursor
        more = False
        try:
            active_id = self.active()["operation_id"]
        except FileNotFoundError:
            if exists(self.domain, "by-artifact") or exists(self.domain, "lineage"):
                raise p.PolicyError("P3_INDEX_UNCERTAIN")
            active_id = None  # legacy read-only history
        # The primary journal is authoritative. A derived run index cannot
        # hide an operation from an artifact-filtered page.
        if run is not None:
            component(run)
        ids_to_read = self.operation_ids(cursor=cursor)
        for inspected, oid in enumerate(ids_to_read):
            if inspected >= MAX_QUERY_INSPECT or len(rows) >= limit:
                more = True
                break
            last = oid
            try:
                if run is not None or producer is not None:
                    selected = self.load_approval(oid)[1]
                    if ((run is not None and selected["producer_run_id"] != run)
                            or (producer is not None and selected["producer_id"] != producer)):
                        continue
                receipt = self.read_effective_receipt(oid)
                item = receipt if receipt is not None else {
                    "operation_id": oid, "outcome": "recovery_required",
                    "reason_codes": ["P3_FINAL_RECEIPT_MISSING"], "recovery_required": True}
            except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                item = {"operation_id": oid, "outcome": "recovery_required",
                        "reason_codes": ["P3_EVIDENCE_UNCERTAIN"], "recovery_required": True}
            if oid == active_id and not item["recovery_required"]:
                item = {**item, "outcome": "recovery_required", "recovery_required": True,
                        "reason_codes": ["P3_INDEX_FINALIZATION_PENDING"]}
            if outcome is None or item["outcome"] == outcome:
                rows.append(item)
        return {"records": rows,
                "next_cursor": last if more else None,
                "ordering": "operation_id_ascending", "execution_authorization": False}


@contextmanager
def open_store(root):
    with absolute_dir(root) as repo, relative_dir(repo, DOMAIN) as domain:
        yield Store(repo, domain)


def initialize_domain(domain, *, qualification=False):
    """Initialize only a newly created private domain; no adoption or repair."""
    require_private(domain)
    atomic_bytes(domain, "approval-key", secrets.token_bytes(32), limit=32)
    for name in ("approvals", "operations", "lineage", "by-artifact"):
        os.mkdir(name, 0o700, dir_fd=domain)
    if qualification:
        for name in ("fixtures", "quarantine", "restores"):
            os.mkdir(name, 0o700, dir_fd=domain)
    os.fsync(domain)
    store = Store(domain, domain)
    # Identity of the evidence domain, not the workspace, is used for fencing.
    body = {"version": INDEX_VERSION, "domain": p.digest(identity(domain)),
            "operation_id": None, "run": None, "approval_id": None}
    atomic_record(domain, "active.json", store.seal(body))
