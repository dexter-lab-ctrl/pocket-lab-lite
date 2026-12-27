"""Bounded P5 R03 abandonment assessment and exact Owner-approved release.

This is deliberately separate from ordinary R03 terminal recovery.  It can
release only a reservation allowance whose producer-owned abandonment closure
or independently evidenced retrospective assessment is verified, and it never
claims that the producer completed.  A retrospective assessment is not a
producer closure and is accepted only when the exact historical root proves
that no producer effects were materialized.  The P5 admission slot remains the
accounting authority and the existing P3 sealed approval key is the only
accepted Owner-approval primitive.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import timedelta
import os
from pathlib import Path
import re
import stat
import uuid

import dev_storage_child_session as children
import dev_storage_p5_recovery as recovery
import dev_storage_policy as p
import dev_storage_reservation as reservations
from dev_storage_fs import identity
from dev_storage_receipts import atomic_record, exists, open_store, record
from dev_storage_tree import observe as observe_tree
from dev_storage_planning import now_utc


VERSION = "pocketlab-lite.dev-storage-r03-abandonment/v1"
CLOSURE_VERSION = "pocketlab-lite.dev-storage-r03-abandonment-closure/v1"
RETROSPECTIVE_VERSION = "pocketlab-lite.dev-storage-r03-abandonment-retrospective/v1"
PROPOSAL_VERSION = "pocketlab-lite.dev-storage-r03-abandonment-proposal/v1"
APPROVAL_VERSION = "pocketlab-lite.dev-storage-r03-abandonment-approval/v1"
RECEIPT_VERSION = "pocketlab-lite.dev-storage-r03-abandonment-receipt/v1"
CLOSURE = "p5-abandonment-closure.json"
APPROVAL_PURPOSE = "p5-r03-abandon-reservation-allowance"
MAX_APPROVAL_SECONDS = 2 * 60 * 60
ID = re.compile(r"^[a-f0-9]{32}$")
HEX64 = re.compile(r"^[a-f0-9]{64}$")
HEX40_64 = re.compile(r"^[a-f0-9]{40,64}$")


def _primary(code):
    return code if re.fullmatch(r"[A-Z][A-Z0-9_]{0,159}", str(code)) else "P5_R03_ABANDONMENT_EVIDENCE_UNCERTAIN"


def _read_private(path, *, limit=256 * 1024):
    path = Path(path)
    if not path.is_absolute():
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID")
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(path, flags)
    except OSError as exc:
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID") from exc
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) & 0o077
                or info.st_nlink != 1 or info.st_size > limit):
            raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID")
        return raw
    finally:
        os.close(fd)


def _module_identity():
    """Bind proposals to the checked-out implementation, not a command caller."""
    module_root = Path(__file__).resolve().parents[3]
    return {
        "module": VERSION,
        "source_head": reservations.git(module_root, "rev-parse", "HEAD"),
        "source_tree": reservations.git(module_root, "rev-parse", "HEAD^{tree}"),
    }


def _current_source(root):
    return {
        "head": reservations.git(root, "rev-parse", "HEAD"),
        "tree": reservations.git(root, "rev-parse", "HEAD^{tree}"),
        "policy_digest": p.digest(p.load_json(p.CONTRACT / "policy.json")),
    }


def _historical_objects_exist(root, value):
    for object_id, kind in ((value["source_head"], "commit"),
                            (value["source_tree"], "tree")):
        if not HEX40_64.fullmatch(object_id):
            raise p.PolicyError("P5_R03_ABANDONMENT_HISTORICAL_LINEAGE_INVALID")
        reservations.git(root, "cat-file", "-e", object_id + "^{" + kind + "}")


def _r04_fence(root, value):
    """Read R04 without enrolling or changing shared coordination."""
    import dev_storage_r04_coordination as r04
    if value.get("coordination") is not None:
        raise p.PolicyError("P5_R03_ABANDONMENT_COORDINATION_UNCERTAIN")
    observed = r04.status(root)
    if observed.get("status") == "blocked":
        raise p.PolicyError("P5_R03_ABANDONMENT_COORDINATION_UNCERTAIN")
    if observed.get("status") != "unenrolled":
        raise p.PolicyError("P5_R03_ABANDONMENT_R04_ENROLLED")
    return observed


def _p3_fence(root):
    try:
        reservations.fence_p3(root)
    except p.PolicyError as exc:
        if str(exc) == "P3_UNRESOLVED_OPERATION":
            raise p.PolicyError("P5_R03_ABANDONMENT_P3_ACTIVE") from exc
        raise


def _owner_files(fd):
    names = []
    with os.scandir(fd) as entries:
        for entry in entries:
            if not entry.is_file(follow_symlinks=False):
                raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
            names.append(entry.name)
    return sorted(names)


def _measure_run(fd):
    """Measure only the closed producer run root; unknown members fail closed."""
    names = _owner_files(fd)
    if set(names) != {"owner.json", CLOSURE}:
        raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
    return _measure_owner_allocation(fd)


def _measure_owner_allocation(fd):
    """Measure producer-owned material, excluding the protected closure record."""
    rows = []
    apparent = allocated = 0
    identities = []
    with _open_private_member(fd, "owner.json") as child:
        info = os.fstat(child)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
        rows.append({"name": "owner.json", "size": info.st_size,
                     "mode": stat.S_IMODE(info.st_mode)})
        apparent += info.st_size
        allocated += info.st_blocks * 512
        identities.append({"name": "owner.json", "identity": identity(child)})
    return {"scope": "producer-owner-record", "files": rows,
            "apparent_bytes": apparent, "allocated_bytes": allocated,
            "inode_count": len(rows), "allocation_identity": p.digest(identities)}


@contextmanager
def _open_private_member(parent_fd, name):
    """Small local wrapper that avoids accepting symlinked evidence members."""
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
        yield fd
    finally:
        os.close(fd)


def _measure_owner(fd, owner_digest):
    with _open_private_member(fd, "owner.json") as owner_fd:
        observed = observe_tree(owner_fd, "owner")
    return {"owner_digest": owner_digest, "members": observed["members"],
            "allocated_bytes": observed["allocated"],
            "apparent_bytes": observed["apparent"]}


def _wrapper_quiescent(value, closure=None):
    descriptor = value.get("recovery")
    if not isinstance(descriptor, dict):
        raise p.PolicyError("P5_R03_ABANDONMENT_HISTORICAL_LINEAGE_INVALID")
    if recovery.wrapper_active(value):
        raise p.PolicyError("P5_R03_ABANDONMENT_WRITER_ACTIVE")
    process = children.process(descriptor["pid"])
    if process is not None:
        raise p.PolicyError("P5_R03_ABANDONMENT_WRITER_ACTIVE")
    if closure is not None:
        if closure["quiescence"]["boot"] != children.boot_identity():
            raise p.PolicyError("P5_R03_ABANDONMENT_CLOSURE_CHANGED")
        if closure["quiescence"]["pid"] != descriptor["pid"]:
            raise p.PolicyError("P5_R03_ABANDONMENT_CLOSURE_CHANGED")


def _validate_closure(fd, value, owner):
    if not exists(fd, CLOSURE):
        raise p.PolicyError("P5_R03_ABANDONMENT_CLOSURE_MISSING")
    closure = record(fd, CLOSURE, "p5-r03-abandonment-closure")
    expected = {
        "schema_version": CLOSURE_VERSION,
        "record_type": "abandonment-closure",
        "reservation_id": value["reservation_id"],
        "producer_id": value["producer_id"],
        "run_id": value["recovery"]["run_id"],
        "workspace": value["workspace"],
        "owner_digest": p.digest(owner),
        "source_head": value["source_head"],
        "source_tree": value["source_tree"],
        "root_identity": p.digest(identity(fd)),
        "quiescence": closure.get("quiescence"),
        "effect_state": "none",
        "reference_state": "none",
        "holds": [],
        "captured_at": closure.get("captured_at"),
        "owner_measurement": closure.get("owner_measurement"),
        "retained_allocation": closure.get("retained_allocation"),
        "execution_authorization": False,
    }
    if closure != expected:
        raise p.PolicyError("P5_R03_ABANDONMENT_CLOSURE_CHANGED")
    p.instant(closure["captured_at"])
    _wrapper_quiescent(value, closure)
    if _measure_owner(fd, closure["owner_digest"]) != closure["owner_measurement"]:
        raise p.PolicyError("P5_R03_ABANDONMENT_CLOSURE_CHANGED")
    allocation = _measure_run(fd)
    if allocation != closure["retained_allocation"]:
        raise p.PolicyError("P5_R03_ABANDONMENT_CLOSURE_CHANGED")
    return closure


def _validate_retrospective(fd, value, owner):
    """Assess a legacy run without pretending that a producer wrote closure evidence.

    The only admissible legacy shape is a private run root containing the
    exact owner record and nothing else.  Current custody, source lineage,
    process identity, the producer lease and the P3/R04 fences are checked by
    the surrounding assessment.  This deliberately rejects an empty root,
    an owner statement with other material, and every uncertain filesystem
    shape.
    """
    names = _owner_files(fd)
    if names != ["owner.json"]:
        raise p.PolicyError("P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN")
    owner_digest = p.digest(owner)
    owner_measurement = _measure_owner(fd, owner_digest)
    retained = _measure_owner_allocation(fd)
    _wrapper_quiescent(value)
    evidence = {
        "schema_version": RETROSPECTIVE_VERSION,
        "record_type": "historical-retrospective-assessment",
        "reservation_id": value["reservation_id"],
        "producer_id": value["producer_id"],
        "run_id": value["recovery"]["run_id"],
        "workspace": value["workspace"],
        "owner_digest": owner_digest,
        "source_head": value["source_head"],
        "source_tree": value["source_tree"],
        "root_identity": p.digest(identity(fd)),
        "root_members": names,
        "quiescence": {"status": "verified", "boot": children.boot_identity(),
                       "pid": value["recovery"]["pid"]},
        "producer_closure": "absent",
        "terminal_receipt": "absent",
        "effect_state": "none",
        "reference_state": "none",
        "holds": [],
        "lease_state": "exclusive-unheld",
        "owner_measurement": owner_measurement,
        "retained_allocation": retained,
        "execution_authorization": False,
    }
    p.validate_schema("p5-r03-abandonment-retrospective", evidence)
    return evidence


def _read_historical_owner(fd, value, owner_adapter):
    """Read the original owner binding without applying the live source fence."""
    owner = record(fd, "owner.json", owner_adapter.schema)
    descriptor = value["recovery"]
    native = p.digest(identity(fd))
    if (owner["record_type"] != "owner"
            or owner["run_id"] != descriptor["run_id"]
            or owner["producer_id"] != value["producer_id"]
            or owner["workspace"] != value["workspace"]
            or owner["root_identity"] != native
            or p.instant(owner["created_at"]) < p.instant(value["created_at"])):
        raise p.PolicyError("P5_R03_ABANDONMENT_OWNER_CHANGED")
    if value["producer"] != "source-package":
        raise p.PolicyError("P5_R03_ABANDONMENT_PRODUCER_UNSUPPORTED")
    if (owner.get("source_commit"), owner.get("source_tree")) != (
            value["source_head"], value["source_tree"]):
        raise p.PolicyError("P5_R03_ABANDONMENT_OWNER_CHANGED")
    return p.digest(owner), native, owner


def _read_owner(root, fd, value):
    owner_adapter = recovery.adapter(value, root)
    with owner_adapter.open_run(root, value, shared=True) as owned:
        owner_digest, root_digest, owner = _read_historical_owner(owned, value, owner_adapter)
        descriptor = value["recovery"]
        if descriptor.get("owner_digest") is not None and (
                descriptor["owner_digest"], descriptor["root_digest"]) != (owner_digest, root_digest):
            raise p.PolicyError("P5_R03_ABANDONMENT_OWNER_CHANGED")
        if exists(owned, CLOSURE):
            return owner_digest, "producer_closure", _validate_closure(owned, value, owner)
        return owner_digest, "historical_retrospective", _validate_retrospective(owned, value, owner)


def _base_result(value, status, codes, *, proposal=None, evidence=None):
    row = {"schema_version": VERSION, "status": status,
           "reason_codes": [_primary(code) for code in codes],
           "execution_authorization": False,
           "successful_completion_established": False}
    if value is not None:
        row.update(reservation_id=value["reservation_id"], producer_id=value["producer_id"],
                   reservation_state=value["state"], reservation_digest=p.digest(value))
    if proposal is not None:
        row["proposal"] = proposal
    if evidence is not None:
        row["evidence"] = evidence
    p.validate_schema("p5-r03-abandonment-assessment", row)
    return row


def _proposal(value, owner_digest, evidence_kind, evidence_record, current, r04, retained,
              *, issued_at=None, expires_at=None):
    if issued_at is None:
        issued_at = p.utc(p.instant(now_utc()).isoformat())
    if expires_at is None:
        expires_at = p.utc((p.instant(issued_at) + timedelta(seconds=MAX_APPROVAL_SECONDS)).isoformat())
    if p.instant(expires_at) - p.instant(issued_at) != timedelta(seconds=MAX_APPROVAL_SECONDS):
        raise p.PolicyError("P5_R03_ABANDONMENT_PROPOSAL_EXPIRY_INVALID")
    body = {
        "schema_version": PROPOSAL_VERSION,
        "purpose": APPROVAL_PURPOSE,
        "reservation_id": value["reservation_id"],
        "reservation_digest": p.digest(value),
        "original": {
            "producer": value["producer"], "producer_id": value["producer_id"],
            "run_id": value["recovery"]["run_id"], "source_head": value["source_head"],
            "source_tree": value["source_tree"], "workspace": value["workspace"],
            "policy_digest": value["policy_digest"],
            "owner_digest": owner_digest,
            "closure_digest": (p.digest(evidence_record)
                               if evidence_kind == "producer_closure" else None),
            "evidence_kind": evidence_kind,
            "evidence_digest": p.digest(evidence_record),
        },
        "current": {"source_head": current["head"], "source_tree": current["tree"],
                    "policy_digest": current["policy_digest"],
                    "workspace": value["workspace"],
                    "source_changed": (value["source_head"], value["source_tree"])
                    != (current["head"], current["tree"]),
                    "policy_changed": value["policy_digest"] != current["policy_digest"]},
        "coordination": {"status": r04["status"], "state": r04["state"],
                         "execution_authorization": False},
        "accounting": {
            "release_bytes": value["peak_bytes"], "release_inodes": value["peak_inodes"],
            "retained_allocation": retained,
            "physical_reclamation_claim": False,
        },
        "negative_authorization": ["producer_completion", "artifact_retirement", "cleanup",
                                   "archive", "restore", "quarantine", "nas", "production"],
        "implementation": _module_identity(),
        "issued_at": issued_at,
        "expires_at": expires_at,
        "execution_authorization": False,
    }
    body["proposal_id"] = p.digest(body)
    p.validate_schema("p5-r03-abandonment-proposal", body)
    return body


def _eligible_facts(root, fd, value, *, allow_pending=False):
    if value is None:
        raise p.PolicyError("P5_R03_NO_RESERVATION")
    if value["state"] != "active":
        raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
    if value["producer"] != "source-package":
        raise p.PolicyError("P5_R03_ABANDONMENT_PRODUCER_UNSUPPORTED")
    if exists(fd, reservations.abandonment_receipt_name(value["reservation_id"])):
        raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
    if exists(fd, reservations.ABANDONMENT_PENDING) and not allow_pending:
        raise p.PolicyError("P5_R03_ABANDONMENT_PUBLICATION_UNCERTAIN")
    if exists(fd, ".next-reservation"):
        raise p.PolicyError("P5_R03_PENDING_PUBLICATION_UNCERTAIN")
    if "recovery" not in value:
        raise p.PolicyError("P5_R03_ABANDONMENT_HISTORICAL_LINEAGE_INVALID")
    current = _current_source(root)
    if value["policy_digest"] != current["policy_digest"]:
        raise p.PolicyError("P5_R03_ABANDONMENT_POLICY_CHANGED")
    _historical_objects_exist(root, value)
    r04 = _r04_fence(root, value)
    _p3_fence(root)
    owner_digest, evidence_kind, evidence_record = _read_owner(root, fd, value)
    retained = evidence_record["retained_allocation"]
    return {"owner_digest": owner_digest, "evidence_kind": evidence_kind,
            "evidence_record": evidence_record, "current": current, "r04": r04,
            "retained": retained}


def _assess_locked(root, fd, value, *, allow_pending=False):
    if value is None:
        return _base_result(None, "abandonment_blocked", ["P5_R03_NO_RESERVATION"])
    if value["state"] == "abandoned":
        verify_recorded_abandonment(fd, value)
        return _base_result(value, "already_abandoned", ["P5_R03_ALREADY_ABANDONED"])
    if value["state"] == "completed":
        return _base_result(value, "recoverable", ["P5_R03_ALREADY_SETTLED"])
    if value["state"] != "active":
        return _base_result(value, "abandonment_blocked", ["P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT"])
    if value["producer"] != "source-package":
        return _base_result(value, "abandonment_blocked", ["P5_R03_ABANDONMENT_PRODUCER_UNSUPPORTED"])
    facts = _eligible_facts(root, fd, value, allow_pending=allow_pending)
    proposal = _proposal(value, facts["owner_digest"], facts["evidence_kind"],
                         facts["evidence_record"], facts["current"], facts["r04"],
                         facts["retained"])
    evidence = {"owner_digest": facts["owner_digest"],
                "historical_source_verified": True,
                "evidence_kind": facts["evidence_kind"],
                "evidence_digest": p.digest(facts["evidence_record"]),
                "current_source": facts["current"], "r04": facts["r04"],
                "retained_allocation": facts["retained"]}
    return _base_result(value, "abandonment_eligible", ["P5_R03_ABANDONMENT_PROPOSAL_READY"],
                        proposal=proposal, evidence=evidence)


def assess(root, reservation_id=None):
    """Read-only exact reservation assessment; never creates a domain or record."""
    root = Path(root).absolute()
    value = None
    try:
        with reservations.gate(root, shared=True, allow_pending=True, coordination=False) as (fd, workspace):
            value = reservations.current(fd, workspace)
            if reservation_id is not None and (not ID.fullmatch(str(reservation_id))
                                               or value is None or value["reservation_id"] != reservation_id):
                raise p.PolicyError("P5_R03_RESERVATION_CHANGED")
            return _assess_locked(root, fd, value)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_R03_ABANDONMENT_EVIDENCE_UNCERTAIN"
        return _base_result(value, "abandonment_blocked", [code])


def proposal(root, reservation_id):
    """Alias for the read-only proposal path."""
    return assess(root, reservation_id)


def _load_approval(root, path, proposal_value, value, *, reservation_digest=None,
                   pending_receipt=None):
    try:
        envelope = p.decode(_read_private(path))
    except (OSError, ValueError, TypeError) as exc:
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID") from exc
    try:
        with open_store(root) as store:
            body = store.unseal(envelope)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        if isinstance(exc, p.PolicyError):
            raise
        raise p.PolicyError("P5_R03_ABANDONMENT_OWNER_AUTHORITY_MISSING") from exc
    try:
        p.validate_schema("p5-r03-abandonment-approval", body)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID") from exc
    expected_digest = reservation_digest or p.digest(value)
    if (set(body) != {"schema_version", "purpose", "proposal_id", "reservation_id",
                      "reservation_digest", "nonce", "approved_at", "expires_at",
                      "negative_authorization", "execution_authorization", "approval_id"}
            or body["schema_version"] != APPROVAL_VERSION
            or body["purpose"] != APPROVAL_PURPOSE
            or body["proposal_id"] != proposal_value["proposal_id"]
            or body["reservation_id"] != value["reservation_id"]
            or body["reservation_digest"] != expected_digest
            or not HEX64.fullmatch(body["nonce"])
            or body["negative_authorization"] != proposal_value["negative_authorization"]
            or body["execution_authorization"] is not False):
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID")
    if body["approval_id"] != p.digest({k: v for k, v in body.items() if k != "approval_id"}):
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID")
    try:
        approved = p.instant(body["approved_at"])
        expires = p.instant(body["expires_at"])
        issued = p.instant(proposal_value["issued_at"])
        proposal_expires = p.instant(proposal_value["expires_at"])
        now = p.instant(now_utc())
    except (ValueError, TypeError) as exc:
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID") from exc
    transaction_at = None
    if pending_receipt is not None:
        try:
            transaction_at = p.instant(pending_receipt["recorded_at"])
        except (ValueError, TypeError, KeyError) as exc:
            raise p.PolicyError("P5_R03_ABANDONMENT_PENDING_CONFLICT") from exc
    if (body["expires_at"] != proposal_value["expires_at"]
            or approved < issued or approved >= proposal_expires
            or expires <= approved or expires - approved > timedelta(seconds=MAX_APPROVAL_SECONDS)
            or expires != proposal_expires
            or (transaction_at or now) < approved
            or (transaction_at or now) >= expires
            or (pending_receipt is None and now >= expires)):
        raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_EXPIRED")
    return body


def verify_recorded_abandonment(fd, value):
    receipt_name = reservations.abandonment_receipt_name(value["reservation_id"])
    if value.get("state") != "abandoned" or not exists(fd, receipt_name):
        raise p.PolicyError("P5_R03_ABANDONMENT_PUBLICATION_UNCERTAIN")
    receipt = record(fd, receipt_name, "p5-r03-abandonment-receipt")
    before = {key: item for key, item in value.items()
              if key not in {"abandonment_digest", "state"}}
    before["state"] = "active"
    if (receipt["reservation_id"] != value["reservation_id"]
            or receipt["reservation_digest"] != p.digest(before)
            or receipt["successful_completion_established"] is not False
            or value.get("abandonment_digest") != p.digest(receipt)
            or receipt["released_bytes"] != value["peak_bytes"]
            or receipt["released_inodes"] != value["peak_inodes"]):
        raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
    return receipt


def _pending_record(fd, proposal_value):
    if not exists(fd, reservations.ABANDONMENT_PENDING):
        return None
    pending = record(fd, reservations.ABANDONMENT_PENDING, "p5-r03-abandonment-pending")
    expected = pending["expected_reservation"]
    receipt = pending["receipt"]
    p.validate_schema("p5-producer-reservation", expected)
    p.validate_schema("p5-r03-abandonment-receipt", receipt)
    if (expected["state"] != "abandoned"
            or expected["reservation_id"] != proposal_value["reservation_id"]
            or receipt["reservation_id"] != expected["reservation_id"]
            or receipt["proposal_id"] != proposal_value["proposal_id"]
            or expected.get("abandonment_digest") != p.digest(receipt)):
        raise p.PolicyError("P5_R03_ABANDONMENT_PENDING_CONFLICT")
    return pending


def _revalidate_proposal(root, fd, value, proposal_value, *, allow_pending=False):
    """Rebuild only from current evidence while preserving the proposal clock."""
    facts = _eligible_facts(root, fd, value, allow_pending=allow_pending)
    expected = _proposal(
        value, facts["owner_digest"], facts["evidence_kind"], facts["evidence_record"],
        facts["current"], facts["r04"], facts["retained"],
        issued_at=proposal_value["issued_at"], expires_at=proposal_value["expires_at"])
    if expected != proposal_value:
        raise p.PolicyError("P5_R03_ABANDONMENT_PROPOSAL_CHANGED")
    return facts


def execute(root, proposal_value, approval_path):
    """Revalidate and settle one exact proposal; caller supplies separate Owner approval."""
    root = Path(root).absolute()
    p.validate_schema("p5-r03-abandonment-proposal", proposal_value)
    if proposal_value.get("proposal_id") != p.digest({k: v for k, v in proposal_value.items() if k != "proposal_id"}):
        raise p.PolicyError("P5_R03_ABANDONMENT_PROPOSAL_CHANGED")
    with reservations.gate(root, allow_pending=True, coordination=False) as (fd, workspace):
        value = reservations.current(fd, workspace)
        if value is None or value["reservation_id"] != proposal_value["reservation_id"]:
            raise p.PolicyError("P5_R03_RESERVATION_CHANGED")
        receipt_name = reservations.abandonment_receipt_name(value["reservation_id"])
        pending = _pending_record(fd, proposal_value)
        if pending is None and value["state"] == "abandoned":
            receipt = verify_recorded_abandonment(fd, value)
            if (receipt["proposal_id"] != proposal_value["proposal_id"]
                    or receipt["reservation_digest"] != proposal_value["reservation_digest"]):
                raise p.PolicyError("P5_R03_ABANDONMENT_PROPOSAL_CHANGED")
            return {"status": "already_abandoned", "reason_codes": ["P5_R03_ALREADY_ABANDONED"],
                    "receipt": receipt, "execution_authorization": False}
        if value["state"] not in {"active", "abandoned"}:
            raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
        if pending is None:
            if value["state"] != "active":
                raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
            if exists(fd, receipt_name):
                raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
            _revalidate_proposal(root, fd, value, proposal_value)
            reservation_before = p.digest(value)
            expected_value = {**value, "state": "abandoned", "terminal_digest": None,
                              "abandonment_digest": None}
            approval = _load_approval(root, approval_path, proposal_value, value)
            receipt = {
                "schema_version": RECEIPT_VERSION,
                "reservation_id": value["reservation_id"],
                "reservation_digest": reservation_before,
                "proposal_id": proposal_value["proposal_id"],
                "approval_id": approval["approval_id"],
                "transaction_id": uuid.uuid4().hex,
                "producer_id": value["producer_id"],
                "producer_run_id": value["recovery"]["run_id"],
                "disposition": "abandoned",
                "successful_completion_established": False,
                "released_bytes": value["peak_bytes"],
                "released_inodes": value["peak_inodes"],
                "retained_allocation": proposal_value["accounting"]["retained_allocation"],
                "physical_reclamation_claim": False,
                "approval_purpose": APPROVAL_PURPOSE,
                "recorded_at": now_utc(),
                "execution_authorization": False,
            }
            p.validate_schema("p5-r03-abandonment-receipt", receipt)
            expected_value["abandonment_digest"] = p.digest(receipt)
            atomic_record(fd, reservations.ABANDONMENT_PENDING, {
                "schema_version": VERSION + "-pending",
                "expected_reservation": expected_value,
                "receipt": receipt,
                "execution_authorization": False,
            }, schema="p5-r03-abandonment-pending")
        else:
            expected_value = pending["expected_reservation"]
            receipt = pending["receipt"]
            reservation_before = receipt["reservation_digest"]
            if value == expected_value:
                pass
            elif value["state"] == "active":
                canonical_before = p.digest(value)
                canonical_expected = {**value, "state": "abandoned", "terminal_digest": None,
                                      "abandonment_digest": p.digest(receipt)}
                if (reservation_before != canonical_before
                        or expected_value != canonical_expected):
                    raise p.PolicyError("P5_R03_ABANDONMENT_PENDING_CONFLICT")
                _revalidate_proposal(root, fd, value, proposal_value, allow_pending=True)
            else:
                raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
            if receipt["reservation_digest"] != reservation_before:
                raise p.PolicyError("P5_R03_ABANDONMENT_PENDING_CONFLICT")
            approval = _load_approval(root, approval_path, proposal_value, value,
                                      reservation_digest=reservation_before,
                                      pending_receipt=receipt)
            if approval["approval_id"] != receipt["approval_id"]:
                raise p.PolicyError("P5_R03_ABANDONMENT_APPROVAL_INVALID")
        if value["state"] == "active":
            reservations.publish(fd, expected_value)
        if exists(fd, receipt_name):
            if record(fd, receipt_name, "p5-r03-abandonment-receipt") != receipt:
                raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
        else:
            atomic_record(fd, receipt_name, receipt,
                          schema="p5-r03-abandonment-receipt")
        if exists(fd, reservations.ABANDONMENT_PENDING):
            os.unlink(reservations.ABANDONMENT_PENDING, dir_fd=fd)
            os.fsync(fd)
        final = reservations.current(fd, workspace)
        if final != expected_value:
            raise p.PolicyError("P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT")
        return {"status": "abandoned", "reason_codes": ["P5_R03_ABANDONMENT_SETTLED"],
                "receipt": receipt, "execution_authorization": False}


def _print(row, view=None):
    if view:
        view.show("R03 / Abandonment", row)
    else:
        print(p.canonical(row).decode())
    return 0 if row.get("status") in {"abandonment_eligible", "already_abandoned", "abandoned"} else 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=p.ROOT)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("status", "proposal"):
        item = sub.add_parser(command)
        item.add_argument("--reservation")
        if command == "status":
            formats = item.add_mutually_exclusive_group()
            formats.add_argument("--format", choices=("json", "rich", "text"))
            formats.add_argument("--json", action="store_const", dest="format", const="json")
            item.add_argument("--interactive", action="store_true")
    execute_parser = sub.add_parser("execute")
    execute_parser.add_argument("--proposal", type=Path, required=True)
    execute_parser.add_argument("--approval", type=Path, required=True)
    import sys as _sys
    selected = list(_sys.argv[1:] if argv is None else argv)
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        selected, task = task_args(selected, selection="reservation")
    args = parser.parse_args(selected)
    args.storage_task = task
    view = None
    if getattr(args, "format", None) != "json" and (task or getattr(args, "format", None)
                                                    or getattr(args, "interactive", False)):
        from storage_terminal import select
        view = select(args, review=True)
    try:
        if args.command in {"status", "proposal"}:
            row = assess(args.root, args.reservation)
        else:
            proposal_value = p.load_json(args.proposal)
            row = execute(args.root, proposal_value, args.approval)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_R03_ABANDONMENT_EVIDENCE_UNCERTAIN"
        row = _base_result(None, "abandonment_blocked", [code])
    return _print(row, view)


if __name__ == "__main__":
    raise SystemExit(main())
