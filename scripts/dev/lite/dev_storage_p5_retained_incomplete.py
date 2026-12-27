"""Exact Owner-approved accounting for a materialized incomplete package.

This path is intentionally separate from successful R03 recovery and from the
historical no-effect abandonment disposition.  It proves that one stopped
source-package run remains privately held, verifies the immutable
``protected_incomplete`` terminal and all materialized evidence, records the
complete retained allocation, and releases only the unused P5 allowance.
It never changes the original terminal or claims producer success.
"""
from __future__ import annotations

import argparse
from datetime import timedelta
import os
from pathlib import Path
import re
import stat

import dev_storage_child_session as children
import dev_storage_dependency_authority as dependencies
import dev_storage_p5_recovery as recovery
import dev_storage_policy as p
import dev_storage_r04_coordination as r04
import dev_storage_reservation as reservations
from dev_storage_fs import absolute_dir, identity, open_member, relative_dir, require_private
from dev_storage_planning import now_utc
from dev_storage_receipts import atomic_record, exists, open_store, record
from dev_storage_package_integrity import verify_archive


VERSION = "pocketlab-lite.dev-storage-r03-retained-incomplete/v1"
RETAINED_RECORD_VERSION = "pocketlab-lite.p5-r03-retained-incomplete/v1"
PROPOSAL_VERSION = "pocketlab-lite.p5-r03-retained-incomplete-proposal/v1"
APPROVAL_VERSION = "pocketlab-lite.p5-r03-retained-incomplete-approval/v1"
RECEIPT_VERSION = "pocketlab-lite.p5-r03-retained-incomplete-receipt/v1"
PENDING_VERSION = "pocketlab-lite.dev-storage-r03-retained-incomplete-pending/v1"
APPROVAL_PURPOSE = "p5-r03-retain-incomplete-reservation-allowance"
RETAINED = "p5-retained-incomplete.json"
MAX_APPROVAL_SECONDS = 2 * 60 * 60
ID = re.compile(r"^[a-f0-9]{32}$")
HEX64 = re.compile(r"^[a-f0-9]{64}$")
ALLOWED_MEMBERS = {
    "owner.json", "developer-source.tar.gz", "pocketlab-source-provenance.json",
    "sbom-association.json", "terminal.json", ".developer-source.tar.gz.lock",
    ".sbom.spdx.json.lock", RETAINED,
}


def _private_bytes(path, limit=256 * 1024):
    path = Path(path)
    if not path.is_absolute():
        raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
    except OSError as exc:
        raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID") from exc
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) & 0o077 or info.st_nlink != 1
                or info.st_size > limit):
            raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID")
        return raw
    finally:
        os.close(fd)


def _module_identity():
    root = Path(__file__).resolve().parents[3]
    return {"module": VERSION,
            "source_head": reservations.git(root, "rev-parse", "HEAD"),
            "source_tree": reservations.git(root, "rev-parse", "HEAD^{tree}")}


def _r02_bound_reservation(root, value):
    """Reuse the immutable admission binding for the retained R02 sample.

    R03 owner binding and R04 settlement add lifecycle metadata to the local
    reservation.  R02 is intentionally bound to the exact admission identity,
    so passing the later reservation object directly would look like a binding
    change and silently lose the retained-incomplete sample.  Reuse is allowed
    only when the existing R02 record independently matches every immutable
    admission field and contains a valid original R03 digest.  Missing or
    mismatched telemetry remains advisory-incomplete; this helper never
    invents a binding.
    """
    if value.get("r03_binding_digest") is not None:
        return value
    try:
        import dev_storage_r02_measurement as r02
        prior = r02._read_latest(root)
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError):
        return value
    fields = ("reservation_id", "workspace", "producer", "producer_id", "scope",
              "source_head", "source_tree", "policy_digest")
    if (not isinstance(prior, dict)
            or any(prior.get(field) != value.get(field) for field in fields)):
        return value
    digest = prior.get("r03_binding_digest")
    if not isinstance(digest, str) or not HEX64.fullmatch(digest):
        return value
    return {**value, "r03_binding_digest": digest}


def _current_source(root):
    return {"head": reservations.git(root, "rev-parse", "HEAD"),
            "tree": reservations.git(root, "rev-parse", "HEAD^{tree}"),
            "policy_digest": p.digest(p.load_json(p.CONTRACT / "policy.json"))}


def _quiescence(value):
    descriptor = value.get("recovery") or {}
    if recovery.wrapper_active(value):
        raise p.PolicyError("P5_R03_RETAINED_WRITER_ACTIVE")
    process = children.process(descriptor.get("pid"))
    if process is not None and not process.get("zombie"):
        raise p.PolicyError("P5_R03_RETAINED_WRITER_ACTIVE")
    return {"status": "verified", "boot": descriptor["boot"],
            "pid": descriptor["pid"], "start_ticks": descriptor["start_ticks"]}


def _historical_source(root, value):
    """Prove the reservation's source objects still exist without a live fence.

    Retained-incomplete disposition is specifically the recovery path for a
    stopped run whose checkout or policy has since moved on.  The original
    binding remains immutable; current source identity is recorded as a
    difference, never substituted for it.
    """
    original = {"source_head": value["source_head"],
                "source_tree": value["source_tree"],
                "policy_digest": value["policy_digest"]}
    try:
        reservations.git(root, "cat-file", "-e", value["source_head"] + "^{commit}")
        reservations.git(root, "cat-file", "-e", value["source_tree"] + "^{tree}")
        current = _current_source(root)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_R03_RETAINED_HISTORICAL_LINEAGE_INVALID") from exc
    return {"original": original, "current": current,
            "changed": original != {"source_head": current["head"],
                                    "source_tree": current["tree"],
                                    "policy_digest": current["policy_digest"]}}


def _historical_owner(fd, value, schema):
    """Validate the original owner/root binding without requiring current HEAD."""
    owner = record(fd, "owner.json", schema)
    descriptor = value["recovery"]
    native = p.digest(identity(fd))
    if (owner["record_type"] != "owner"
            or owner["run_id"] != descriptor["run_id"]
            or owner["producer_id"] != value["producer_id"]
            or owner["workspace"] != value["workspace"]
            or owner["root_identity"] != native
            or p.instant(owner["created_at"]) < p.instant(value["created_at"])
            or (owner.get("source_commit"), owner.get("source_tree"))
            != (value["source_head"], value["source_tree"])
            or descriptor.get("owner_digest") != p.digest(owner)
            or descriptor.get("root_digest") != native):
        raise p.PolicyError("P5_R03_RETAINED_OWNER_CHANGED")
    return owner


def _inventory(fd):
    """Measure every retained root member without following links."""
    rows = []
    seen = set()
    apparent = allocated = 0
    root_info = os.fstat(fd)
    if (not stat.S_ISDIR(root_info.st_mode) or root_info.st_uid != os.geteuid()
            or stat.S_IMODE(root_info.st_mode) & 0o077):
        raise p.PolicyError("P5_R03_RETAINED_CUSTODY_UNCERTAIN")
    root_identity = identity(fd)
    seen.add((root_info.st_dev, root_info.st_ino, root_identity["mount"]))
    allocated += root_info.st_blocks * 512
    apparent += root_info.st_size
    rows.append({"name": ".", "type": "directory", "size": root_info.st_size,
                 "allocated": root_info.st_blocks * 512, "identity": p.digest(root_identity)})
    with os.scandir(fd) as entries:
        items = list(entries)
    if len(items) > 32:
        raise p.PolicyError("P5_R03_RETAINED_ALLOCATION_UNCERTAIN")
    for entry in sorted(items, key=lambda item: item.name):
        if entry.name not in ALLOWED_MEMBERS or entry.is_symlink():
            raise p.PolicyError("P5_R03_RETAINED_ALLOCATION_UNCERTAIN")
        # The retained record is control evidence published after the package
        # material.  It is verified separately and is deliberately excluded
        # from the allowance release calculation, keeping that calculation
        # stable across crash recovery and receipt publication.
        if entry.name == RETAINED:
            continue
        with open_member(fd, entry.name, private=True) as child:
            info = os.fstat(child)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077):
                raise p.PolicyError("P5_R03_RETAINED_CUSTODY_UNCERTAIN")
            bound = identity(child)
            key = (info.st_dev, info.st_ino, bound["mount"])
            if key in seen:
                raise p.PolicyError("P5_R03_RETAINED_ALLOCATION_UNCERTAIN")
            seen.add(key)
            apparent += info.st_size
            allocated += info.st_blocks * 512
            rows.append({"name": entry.name, "type": "file", "size": info.st_size,
                         "allocated": info.st_blocks * 512,
                         "identity": p.digest(bound)})
    rows.sort(key=lambda row: row["name"])
    return {"scope": "source-package-run-root", "apparent_bytes": apparent,
            "allocated_bytes": allocated, "inode_count": len(rows),
            "entry_count": len(rows), "inventory_digest": p.digest(rows)}


def _terminal_material(root, fd, value):
    from dev_storage_artifact_recovery import PackageOwner
    import release_source_sbom as sbom
    from dev_storage_package_producer import ARCHIVE, PROVENANCE

    owner_adapter = PackageOwner(root)
    owner = _historical_owner(fd, value, owner_adapter.schema)
    terminal = record(fd, "terminal.json", owner_adapter.schema)
    if (terminal["record_type"] != "terminal"
            or terminal["run_id"] != value["recovery"]["run_id"]
            or terminal["producer_id"] != value["producer_id"]
            or terminal["schema_version"] != owner["schema_version"]
            or terminal["owner_digest"] != value["recovery"]["owner_digest"]
            or terminal["outcome"] != "protected_incomplete"
            or p.instant(terminal["completed_at"]) < p.instant(owner["created_at"])
            or terminal["sbom_association"] != "skipped"):
        raise p.PolicyError("P5_R03_RETAINED_TERMINAL_UNPROVEN")
    provenance = record(fd, PROVENANCE)
    association = record(fd, "sbom-association.json")
    if (sbom.verify_association(Path(root) / owner_adapter.namespace / value["recovery"]["run_id"] / ARCHIVE,
                                Path(root) / owner_adapter.namespace / value["recovery"]["run_id"] / PROVENANCE)
            != "skipped"):
        raise p.PolicyError("P5_R03_RETAINED_SBOM_DISPOSITION_CHANGED")
    verify_archive(root, fd, ARCHIVE, provenance)
    if (terminal["archive_digest"] != provenance.get("archive_sha256")
            or terminal["provenance_digest"] != p.digest(provenance)
            or terminal["association_digest"] != p.digest(association)
            or terminal["selection_digest"] != provenance.get("selection", {}).get("selection_sha256")
            or association.get("status") != "skipped"
            or association.get("reason") != "SYFT_UNAVAILABLE"):
        raise p.PolicyError("P5_R03_RETAINED_EVIDENCE_CHANGED")
    return owner, terminal, provenance, association


def _reference_disposition(root, owner):
    try:
        view = dependencies.target_status(root, owner)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_R03_RETAINED_REFERENCE_UNCERTAIN") from exc
    if any(view.get(key) for key in (
            "relations", "active_references", "retained_references", "incoming_references",
            "unresolved_transactions", "conflicting_references")):
        raise p.PolicyError("P5_R03_RETAINED_REFERENCE_OR_HOLD_PRESENT")
    return {"publication": "not_published", "holds": [],
            "dependency_snapshot_digest": p.digest(view)}


def _read_material(root, value, *, require_retained=False):
    _quiescence(value)
    adapter = recovery.adapter(value, root)
    with adapter.open_run(root, value, shared=False) as owned:
        source_binding = _historical_source(root, value)
        if exists(owned, "p5-owner-terminal.json") or exists(owned, "p5-recovery-ready.json"):
            raise p.PolicyError("P5_R03_RETAINED_FINALIZATION_CONFLICT")
        owner, terminal, provenance, association = _terminal_material(root, owned, value)
        allocation = _inventory(owned)
        if require_retained and not exists(owned, RETAINED):
            raise p.PolicyError("P5_R03_RETAINED_EVIDENCE_MISSING")
        retained = record(owned, RETAINED, "p5-r03-retained-incomplete") if exists(owned, RETAINED) else None
        reference = _reference_disposition(root, owner)
        core = {
            "reservation_id": value["reservation_id"],
            "workspace": value["workspace"],
            "run_id": value["recovery"]["run_id"],
            "producer_id": value["producer_id"],
            "owner_digest": p.digest(owner),
            "root_identity": p.digest(identity(owned)),
            "terminal_digest": p.digest(terminal),
            "terminal_outcome": terminal["outcome"],
            "archive_digest": terminal["archive_digest"],
            "provenance_digest": terminal["provenance_digest"],
            "association_digest": terminal["association_digest"],
            "sbom_association": terminal["sbom_association"],
            "reference_disposition": reference,
            "quiescence": {"status": "verified", "boot": value["recovery"]["boot"],
                            "pid": value["recovery"]["pid"],
                            "start_ticks": value["recovery"]["start_ticks"]},
            "retained_allocation": allocation,
            "source_binding": source_binding,
        }
        if retained is not None:
            if retained.get("core_digest") != p.digest(core):
                raise p.PolicyError("P5_R03_RETAINED_EVIDENCE_CHANGED")
        return core, owner, terminal, retained


def _facts(root, fd, value, *, allow_pending=False):
    if value is None:
        raise p.PolicyError("P5_R03_NO_RESERVATION")
    if value.get("state") != "active":
        raise p.PolicyError("P5_R03_RETAINED_SETTLEMENT_CONFLICT")
    if value.get("producer") != "source-package" or "recovery" not in value:
        raise p.PolicyError("P5_R03_RETAINED_PRODUCER_UNSUPPORTED")
    if exists(fd, reservations.retained_receipt_name(value["reservation_id"])):
        raise p.PolicyError("P5_R03_RETAINED_SETTLEMENT_CONFLICT")
    if exists(fd, reservations.RETAINED_PENDING) and not allow_pending:
        raise p.PolicyError("P5_R03_RETAINED_PUBLICATION_UNCERTAIN")
    if exists(fd, reservations.ABANDONMENT_PENDING) or exists(fd, ".next-reservation"):
        raise p.PolicyError("P5_R03_RETAINED_PUBLICATION_UNCERTAIN")
    if not isinstance(value.get("coordination"), dict):
        raise p.PolicyError("P5_R03_RETAINED_COORDINATION_UNCERTAIN")
    reservations.fence_p3(root)
    coordination = r04.status(root)
    if (coordination.get("status") != "ready"
            or coordination.get("transaction_id") != value["coordination"]["transaction_id"]
            or coordination.get("state") not in {"local_published", "executing", "interrupted", "settlement_pending"}):
        raise p.PolicyError("P5_R03_RETAINED_COORDINATION_UNCERTAIN")
    if exists(fd, RETAINED) and not allow_pending:
        raise p.PolicyError("P5_R03_RETAINED_PUBLICATION_UNCERTAIN")
    core, owner, terminal, retained = _read_material(root, value)
    if core["retained_allocation"]["allocated_bytes"] > value["peak_bytes"] \
            or core["retained_allocation"]["inode_count"] > value["peak_inodes"]:
        raise p.PolicyError("P5_R03_RETAINED_ALLOCATION_EXCEEDS_RESERVATION")
    release_bytes = value["peak_bytes"] - core["retained_allocation"]["allocated_bytes"]
    release_inodes = value["peak_inodes"] - core["retained_allocation"]["inode_count"]
    return {"core": core, "owner": owner, "terminal": terminal, "retained": retained,
            "current": _current_source(root), "coordination": coordination,
            "release_bytes": release_bytes, "release_inodes": release_inodes}


def _proposal(value, facts, *, issued_at=None, expires_at=None):
    if issued_at is None:
        issued_at = p.utc(p.instant(now_utc()).isoformat())
    if expires_at is None:
        expires_at = p.utc((p.instant(issued_at) + timedelta(seconds=MAX_APPROVAL_SECONDS)).isoformat())
    if p.instant(expires_at) - p.instant(issued_at) != timedelta(seconds=MAX_APPROVAL_SECONDS):
        raise p.PolicyError("P5_R03_RETAINED_PROPOSAL_EXPIRY_INVALID")
    negative = ["producer_completion", "cleanup", "archive", "restore", "quarantine",
                "nas", "production", "assisted_maintenance", "automatic_maintenance"]
    body = {
        "schema_version": PROPOSAL_VERSION, "purpose": APPROVAL_PURPOSE,
        "reservation_id": value["reservation_id"], "reservation_digest": p.digest(value),
        "terminal_digest": facts["core"]["terminal_digest"],
        "evidence_digest": p.digest(facts["core"]),
        "coordination": {"transaction_id": value["coordination"]["transaction_id"],
                         "state": facts["coordination"]["state"],
                         "execution_authorization": False},
        "accounting": {"release_bytes": facts["release_bytes"],
                       "release_inodes": facts["release_inodes"],
                       "retained_allocation": facts["core"]["retained_allocation"],
                       "physical_reclamation_claim": False},
        "negative_authorization": negative, "implementation": _module_identity(),
        "issued_at": issued_at, "expires_at": expires_at,
        "execution_authorization": False,
    }
    body["proposal_id"] = p.digest(body)
    p.validate_schema("p5-r03-retained-incomplete-proposal", body)
    return body


def _base(value, status, codes, *, proposal_value=None, evidence=None):
    row = {"schema_version": VERSION, "status": status,
           "reason_codes": list(codes), "execution_authorization": False,
           "successful_completion_established": False}
    if value is not None:
        row.update(reservation_id=value["reservation_id"], producer_id=value["producer_id"],
                   reservation_state=value["state"])
    if proposal_value is not None:
        row["proposal"] = proposal_value
    if evidence is not None:
        row["evidence"] = evidence
    return row


def assess(root, reservation_id=None):
    root = Path(root).absolute()
    value = None
    try:
        with reservations.gate(root, shared=True, allow_pending=True, coordination=False) as (fd, workspace):
            value = reservations.current(fd, workspace)
            if reservation_id is not None and (not ID.fullmatch(str(reservation_id))
                                               or value is None
                                               or value["reservation_id"] != reservation_id):
                raise p.PolicyError("P5_R03_RESERVATION_CHANGED")
            if value is None:
                return _base(None, "retained_incomplete_blocked", ["P5_R03_NO_RESERVATION"])
            if value["state"] == "retained_incomplete":
                _verify_recorded_retained_locked(root, fd, workspace, value)
                return _base(value, "already_retained_incomplete",
                             ["P5_R03_ALREADY_RETAINED_INCOMPLETE"])
            if value["state"] != "active":
                return _base(value, "retained_incomplete_blocked",
                             ["P5_R03_RETAINED_SETTLEMENT_CONFLICT"])
            facts = _facts(root, fd, value)
            proposal_value = _proposal(value, facts)
            evidence = {"terminal_digest": facts["core"]["terminal_digest"],
                        "evidence_digest": p.digest(facts["core"]),
                        "coordination": facts["coordination"],
                        "retained_allocation": facts["core"]["retained_allocation"],
                        "released_bytes": facts["release_bytes"],
                        "released_inodes": facts["release_inodes"],
                        "reference_disposition": facts["core"]["reference_disposition"]}
            return _base(value, "retained_incomplete_eligible",
                         ["P5_R03_RETAINED_PROPOSAL_READY"],
                         proposal_value=proposal_value, evidence=evidence)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_R03_RETAINED_EVIDENCE_UNCERTAIN"
        return _base(value, "retained_incomplete_blocked", [code])


def _load_approval(root, path, proposal_value, value, *, reservation_digest=None,
                   pending_receipt=None):
    try:
        envelope = p.decode(_private_bytes(path))
        with open_store(root) as store:
            body = store.unseal(envelope)
        p.validate_schema("p5-r03-retained-incomplete-approval", body)
    except p.PolicyError:
        raise
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID") from exc
    expected_digest = reservation_digest or p.digest(value)
    if (body["purpose"] != APPROVAL_PURPOSE
            or body["proposal_id"] != proposal_value["proposal_id"]
            or body["reservation_id"] != value["reservation_id"]
            or body["reservation_digest"] != expected_digest
            or body["negative_authorization"] != proposal_value["negative_authorization"]
            or body["execution_authorization"] is not False
            or body["approval_id"] != p.digest({k: v for k, v in body.items() if k != "approval_id"})):
        raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID")
    try:
        approved = p.instant(body["approved_at"])
        expires = p.instant(body["expires_at"])
        issued = p.instant(proposal_value["issued_at"])
        proposal_expires = p.instant(proposal_value["expires_at"])
        now = p.instant(now_utc())
        transaction_at = (p.instant(pending_receipt["recorded_at"])
                          if pending_receipt is not None else now)
    except (ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID") from exc
    if (body["expires_at"] != proposal_value["expires_at"]
            or approved < issued or approved >= proposal_expires
            or expires <= approved or expires - approved > timedelta(seconds=MAX_APPROVAL_SECONDS)
            or expires != proposal_expires or transaction_at < approved
            or transaction_at >= expires or pending_receipt is None and now >= expires):
        raise p.PolicyError("P5_R03_RETAINED_APPROVAL_EXPIRED")
    return body


def _pending(fd, proposal_value):
    if not exists(fd, reservations.RETAINED_PENDING):
        return None
    pending = record(fd, reservations.RETAINED_PENDING,
                     "p5-r03-retained-incomplete-pending")
    p.validate_schema("p5-producer-reservation", pending["expected_reservation"])
    p.validate_schema("p5-r03-retained-incomplete-receipt", pending["receipt"])
    p.validate_schema("p5-r03-retained-incomplete", pending["retained_record"])
    if (pending["expected_reservation"]["reservation_id"] != proposal_value["reservation_id"]
            or pending["receipt"]["reservation_id"] != proposal_value["reservation_id"]
            or pending["receipt"]["proposal_id"] != proposal_value["proposal_id"]
            or pending["evidence_digest"] != pending["receipt"]["evidence_digest"]
            or pending["retained_record"]["core_digest"] != pending["evidence_digest"]):
        raise p.PolicyError("P5_R03_RETAINED_PENDING_CONFLICT")
    return pending


def _verify_recorded_retained_locked(root, fd, workspace, value):
    if value.get("state") != "retained_incomplete":
        raise p.PolicyError("P5_R03_RETAINED_SETTLEMENT_CONFLICT")
    receipt_name = reservations.retained_receipt_name(value["reservation_id"])
    current = reservations.current(fd, workspace)
    if current != value or not exists(fd, receipt_name):
        raise p.PolicyError("P5_R03_RETAINED_PUBLICATION_UNCERTAIN")
    receipt = record(fd, receipt_name, "p5-r03-retained-incomplete-receipt")
    if (value.get("retained_digest") != p.digest(receipt)
            or receipt["terminal_digest"] != value["terminal_digest"]
            or receipt["released_bytes"] != value["released_bytes"]
            or receipt["released_inodes"] != value["released_inodes"]):
        raise p.PolicyError("P5_R03_RETAINED_SETTLEMENT_CONFLICT")
    core, _, terminal, retained = _read_material(root, value, require_retained=True)
    if (retained is None or retained["terminal_digest"] != p.digest(terminal)
            or retained["retained_allocation"] != core["retained_allocation"]
            or retained["released_allowance"] != {"bytes": value["released_bytes"],
                                                   "inodes": value["released_inodes"]}
            or retained.get("approval_id") != receipt["approval_id"]
            or retained.get("proposal_id") != receipt["proposal_id"]
            or retained.get("reservation_before_digest") != receipt["reservation_digest"]
            or receipt["evidence_digest"] != p.digest(core)
            or p.digest(core) != retained.get("core_digest")):
        raise p.PolicyError("P5_R03_RETAINED_EVIDENCE_CHANGED")
    return receipt


def verify_recorded_retained(root, value, *, fd=None, workspace=None):
    """Verify the exact retained receipt and evidence without mutating state."""
    root = Path(root).absolute()
    if fd is not None:
        return _verify_recorded_retained_locked(root, fd, workspace or value["workspace"], value)
    with reservations.gate(root, shared=True, allow_pending=True, coordination=False) as (owned, bound):
        return _verify_recorded_retained_locked(root, owned, bound, value)


def _retained_record(value, proposal_value, approval, facts):
    core = facts["core"]
    record_value = {
        "schema_version": RETAINED_RECORD_VERSION,
        "record_type": "retained-incomplete",
        "reservation_id": value["reservation_id"],
        "reservation_before_digest": p.digest(value),
        "workspace": value["workspace"],
        "run_id": value["recovery"]["run_id"],
        "producer_id": value["producer_id"],
        "owner_digest": core["owner_digest"],
        "root_identity": core["root_identity"],
        "terminal_digest": core["terminal_digest"],
        "core_digest": p.digest(core),
        "terminal_outcome": core["terminal_outcome"],
        "archive_digest": core["archive_digest"],
        "provenance_digest": core["provenance_digest"],
        "association_digest": core["association_digest"],
        "sbom_association": core["sbom_association"],
        "reference_disposition": core["reference_disposition"],
        "source_binding": core["source_binding"],
        "quiescence": core["quiescence"],
        "retained_allocation": core["retained_allocation"],
        "released_allowance": {"bytes": facts["release_bytes"],
                               "inodes": facts["release_inodes"]},
        "proposal_id": proposal_value["proposal_id"],
        "approval_id": approval["approval_id"],
        "transaction_id": value["coordination"]["transaction_id"],
        "recorded_at": now_utc(),
        "successful_completion_established": False,
        "execution_authorization": False,
    }
    p.validate_schema("p5-r03-retained-incomplete", record_value)
    return record_value


def _settle_coordination(root, value, receipt):
    """Finish R04 only after the local retained reservation is durable."""
    r04.update_local_intent(root, value, state="retained_incomplete")
    settled = r04.settle_retained_incomplete(root, value["coordination"]["transaction_id"])
    final = {**value, "coordination": {**value["coordination"],
                                       "state": "retained_incomplete"}}
    r04.update_local_intent(root, final, state="retained_incomplete")
    r04.retire_obsolete_intents(root)
    return {"status": "retained_incomplete",
            "reason_codes": ["P5_R03_RETAINED_INCOMPLETE_SETTLED"],
            "receipt": receipt, "coordination": settled,
            "execution_authorization": False,
            "successful_completion_established": False}


def execute(root, proposal_value, approval_path):
    root = Path(root).absolute()
    p.validate_schema("p5-r03-retained-incomplete-proposal", proposal_value)
    if proposal_value["proposal_id"] != p.digest({k: v for k, v in proposal_value.items()
                                                    if k != "proposal_id"}):
        raise p.PolicyError("P5_R03_RETAINED_PROPOSAL_CHANGED")
    with reservations.gate(root, shared=True, allow_pending=True, coordination=False) as (check_fd, check_workspace):
        checked = reservations.current(check_fd, check_workspace)
    if checked is not None and checked["state"] == "retained_incomplete":
        receipt = verify_recorded_retained(root, checked)
        if receipt["proposal_id"] != proposal_value["proposal_id"]:
            raise p.PolicyError("P5_R03_RETAINED_PROPOSAL_CHANGED")
        return _settle_coordination(root, checked, receipt)
    coordination = None
    final = None
    with reservations.gate(root, allow_pending=True, coordination=False) as (fd, workspace):
        value = reservations.current(fd, workspace)
        if value is None or value["reservation_id"] != proposal_value["reservation_id"]:
            raise p.PolicyError("P5_R03_RESERVATION_CHANGED")
        receipt_name = reservations.retained_receipt_name(value["reservation_id"])
        if value["state"] == "retained_incomplete":
            receipt = _verify_recorded_retained_locked(root, fd, workspace, value)
            raise p.PolicyError("P5_R03_RETAINED_PUBLICATION_UNCERTAIN")
        if value["state"] != "active":
            raise p.PolicyError("P5_R03_RETAINED_SETTLEMENT_CONFLICT")
        facts = _facts(root, fd, value, allow_pending=True)
        expected_proposal = _proposal(value, facts,
                                      issued_at=proposal_value["issued_at"],
                                      expires_at=proposal_value["expires_at"])
        if expected_proposal != proposal_value:
            raise p.PolicyError("P5_R03_RETAINED_PROPOSAL_CHANGED")
        pending = _pending(fd, proposal_value)
        if pending is None:
            if exists(fd, RETAINED):
                raise p.PolicyError("P5_R03_RETAINED_PUBLICATION_UNCERTAIN")
            approval = _load_approval(root, approval_path, proposal_value, value)
            retained_record = _retained_record(value, proposal_value, approval, facts)
            receipt = {
                "schema_version": RECEIPT_VERSION,
                "reservation_id": value["reservation_id"],
                "reservation_digest": p.digest(value),
                "proposal_id": proposal_value["proposal_id"],
                "approval_id": approval["approval_id"],
                "transaction_id": value["coordination"]["transaction_id"],
                "producer_id": value["producer_id"],
                "producer_run_id": value["recovery"]["run_id"],
                "disposition": "retained_incomplete",
                "successful_completion_established": False,
                "terminal_digest": facts["core"]["terminal_digest"],
                "evidence_digest": p.digest(facts["core"]),
                "released_bytes": facts["release_bytes"],
                "released_inodes": facts["release_inodes"],
                "retained_allocation": facts["core"]["retained_allocation"],
                "physical_reclamation_claim": False,
                "approval_purpose": APPROVAL_PURPOSE,
                "recorded_at": now_utc(), "execution_authorization": False,
            }
            p.validate_schema("p5-r03-retained-incomplete-receipt", receipt)
            expected_value = {**value, "state": "retained_incomplete",
                              "terminal_digest": facts["core"]["terminal_digest"],
                              "retained_digest": p.digest(receipt),
                              "retained_allocation": facts["core"]["retained_allocation"],
                              "released_bytes": facts["release_bytes"],
                              "released_inodes": facts["release_inodes"],
                              "coordination": {**value["coordination"],
                                               "state": "retained_incomplete"}}
            p.validate_schema("p5-producer-reservation", expected_value)
            atomic_record(fd, reservations.RETAINED_PENDING, {
                "schema_version": PENDING_VERSION,
                "expected_reservation": expected_value,
                "receipt": receipt,
                "retained_record": retained_record,
                "evidence_digest": p.digest(facts["core"]),
                "execution_authorization": False,
            }, schema="p5-r03-retained-incomplete-pending")
            adapter = recovery.adapter(value, root)
            with adapter.open_run(root, value, shared=False) as owned:
                if exists(owned, RETAINED):
                    if record(owned, RETAINED, "p5-r03-retained-incomplete") != retained_record:
                        raise p.PolicyError("P5_R03_RETAINED_EVIDENCE_CHANGED")
                else:
                    atomic_record(owned, RETAINED, retained_record,
                                  schema="p5-r03-retained-incomplete")
            reservations.publish(fd, expected_value)
        else:
            expected_value = pending["expected_reservation"]
            receipt = pending["receipt"]
            retained_record = pending["retained_record"]
            approval = _load_approval(root, approval_path, proposal_value, value,
                                      reservation_digest=receipt["reservation_digest"],
                                      pending_receipt=receipt)
            if approval["approval_id"] != receipt["approval_id"]:
                raise p.PolicyError("P5_R03_RETAINED_APPROVAL_INVALID")
            if (retained_record["approval_id"] != approval["approval_id"]
                    or retained_record["proposal_id"] != proposal_value["proposal_id"]
                    or retained_record["core_digest"] != p.digest(facts["core"])
                    or facts["retained"] is not None and facts["retained"] != retained_record):
                raise p.PolicyError("P5_R03_RETAINED_PENDING_CONFLICT")
            adapter = recovery.adapter(value, root)
            with adapter.open_run(root, value, shared=False) as owned:
                if exists(owned, RETAINED):
                    if record(owned, RETAINED, "p5-r03-retained-incomplete") != retained_record:
                        raise p.PolicyError("P5_R03_RETAINED_EVIDENCE_CHANGED")
                else:
                    atomic_record(owned, RETAINED, retained_record,
                                  schema="p5-r03-retained-incomplete")
        if exists(fd, receipt_name):
            if record(fd, receipt_name, "p5-r03-retained-incomplete-receipt") != receipt:
                raise p.PolicyError("P5_R03_RETAINED_SETTLEMENT_CONFLICT")
        else:
            atomic_record(fd, receipt_name, receipt,
                          schema="p5-r03-retained-incomplete-receipt")
        if exists(fd, reservations.RETAINED_PENDING):
            os.unlink(reservations.RETAINED_PENDING, dir_fd=fd)
            os.fsync(fd)
        final = reservations.current(fd, workspace)
        if final != expected_value:
            raise p.PolicyError("P5_R03_RETAINED_SETTLEMENT_CONFLICT")
        coordination = final["coordination"]
        from dev_storage_admission import _observe_r02, notify_many
        r02_binding = _r02_bound_reservation(root, value)
        _observe_r02(root, "source-package", r02_binding,
                     scope=value["recovery"]["run_id"],
                     event="retained_incomplete")
        notify_many(root, "developer-packages")
    return _settle_coordination(root, final, receipt)


def _print(row, view=None):
    if view:
        view.show("R03 / Retained incomplete", row)
    else:
        print(p.canonical(row).decode())
    return 0 if row.get("status") in {"retained_incomplete_eligible", "already_retained_incomplete", "retained_incomplete"} else 2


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
            row = execute(args.root, p.load_json(args.proposal), args.approval)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        code = str(exc) if isinstance(exc, p.PolicyError) else "P5_R03_RETAINED_EVIDENCE_UNCERTAIN"
        row = _base(None, "retained_incomplete_blocked", [code])
    return _print(row, view)


if __name__ == "__main__":
    raise SystemExit(main())
