#!/usr/bin/env python3
"""Fixed-purpose Owner authorization for the P5 development qualification.

This module is deliberately narrower than the QTC software-installation
approval.  It binds one short-lived, exact qualification run to the already
enrolled source, policies, trusted bundle, delegated candidate record and
run-bound containment observation.  It does not create trust, change policy,
or grant production access.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import os
from pathlib import Path
import re
import stat
import tempfile
from typing import Any

import dev_storage_policy as p
from dev_storage_r01_live_policy import load as load_qli, require_complete_qli_policy
import qualification_trust_capsule as qtc


ROOT = Path(__file__).resolve().parents[3]
VERSION = "pocketlab-lite.p5-qualification-authorization/v1"
PREPARATION_VERSION = "pocketlab-lite.p5-qualification-preparation/v1"
AUTHORIZATION_SCHEMA = "p5-qualification-authorization"
PREPARATION_SCHEMA = "p5-qualification-preparation"
SCOPE = "p5-development-storage-framework"
OWNER_KEY_ID = "qtc-enrollment-owner-v1"
OWNER_PUBLIC_KEY_PATH = Path("/etc/pocketlab-lite/qtc-owner-approval.pub")
MAX_LIFETIME_SECONDS = 2 * 60 * 60
RUN_ID_RE = re.compile(r"^[a-f0-9]{32}$")
UPGRADE_STATE_PATH = Path("/etc/pocketlab-lite/qtc-upgrade-state.json")
ENROLLMENT_STATE_PATH = Path("/var/lib/pocketlab-qualification/enrollment-state.json")

# These are the only qualification lanes the source-owned runner may execute.
# The lane files are repository-owned and are not caller-selected paths.
P5_LANES = (
    "policy",
    "admission",
    "orchestration",
    "scheduler",
    "accounting",
    "sqlite",
)
P5_LANE_FILES = {
    "policy": ("tests/dev/test_dev_storage_p5_policy.py",),
    "admission": ("tests/dev/test_dev_storage_p5_admission.py",),
    "orchestration": ("tests/dev/test_dev_storage_p5_orchestration.py",),
    "scheduler": ("tests/dev/test_dev_storage_p5_scheduler.py",),
    "accounting": ("tests/dev/test_dev_storage_p5_accounting.py",),
    "sqlite": ("tests/dev/test_dev_storage_p5_sqlite.py",),
}


class P5AuthorizationError(ValueError):
    """Sanitized failure from the fixed qualification authorization seam."""


def _utc(value: datetime | None = None) -> str:
    return (value or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")


def _instant(value: object) -> datetime:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise P5AuthorizationError("P5_AUTHORIZATION_TIMESTAMP_INVALID") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise P5AuthorizationError("P5_AUTHORIZATION_TIMESTAMP_INVALID")
    return parsed.astimezone(timezone.utc)


def _hex(value: object, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def _paths(qli_policy: dict) -> dict[str, Path]:
    evidence = Path(qli_policy.get("evidence_root", ""))
    if (not evidence.is_absolute() or evidence.is_symlink() or not evidence.is_dir()
            or evidence.is_relative_to(Path("/mnt"))
            or evidence.is_relative_to(Path("/data"))):
        raise P5AuthorizationError("P5_EVIDENCE_ROOT_INVALID")
    root = evidence / "p5-qualification"
    runs = root / "runs"
    return {"root": root, "preparation": root / "preparation.json",
            "authorization": root / "authorization.json", "runs": runs}


def _private_directory(path: Path, *, owner: int) -> None:
    if path.is_symlink() or not path.is_dir():
        raise P5AuthorizationError("P5_AUTHORIZATION_DIRECTORY_INVALID")
    info = path.lstat()
    if (info.st_uid != owner or not stat.S_ISDIR(info.st_mode)
            or info.st_nlink < 2 or stat.S_IMODE(info.st_mode) & 0o077):
        raise P5AuthorizationError("P5_AUTHORIZATION_DIRECTORY_CUSTODY_INVALID")


def ensure_paths(qli_policy: dict) -> dict[str, Path]:
    paths = _paths(qli_policy)
    executor_uid = qli_policy["executor_uid"]
    evidence = Path(qli_policy["evidence_root"])
    evidence_info = evidence.lstat()
    if (evidence_info.st_uid != executor_uid or stat.S_IMODE(evidence_info.st_mode) & 0o077):
        raise P5AuthorizationError("P5_EVIDENCE_ROOT_CUSTODY_INVALID")
    if paths["root"].exists() or paths["root"].is_symlink():
        _private_directory(paths["root"], owner=executor_uid)
    else:
        if os.geteuid() != executor_uid:
            raise P5AuthorizationError("P5_AUTHORIZATION_DIRECTORY_REQUIRED")
        paths["root"].mkdir(mode=0o700)
    if paths["runs"].exists() or paths["runs"].is_symlink():
        _private_directory(paths["runs"], owner=executor_uid)
    else:
        if os.geteuid() != executor_uid:
            raise P5AuthorizationError("P5_AUTHORIZATION_DIRECTORY_REQUIRED")
        paths["runs"].mkdir(mode=0o700)
    return paths


def _read_json(path: Path, *, code: str) -> dict:
    if path.is_symlink() or not path.is_file():
        raise P5AuthorizationError(code)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) & 0o022 or info.st_size > 512 * 1024):
        raise P5AuthorizationError(code)
    try:
        value = p.decode(path.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise P5AuthorizationError(code) from exc
    if not isinstance(value, dict):
        raise P5AuthorizationError(code)
    return value


def _atomic_json(path: Path, value: dict, *, mode: int) -> None:
    parent = path.parent
    _private_directory(parent, owner=parent.stat().st_uid)
    if path.is_symlink():
        raise P5AuthorizationError("P5_AUTHORIZATION_DESTINATION_INVALID")
    descriptor, temporary = tempfile.mkstemp(prefix=".p5-", dir=str(parent))
    temporary_path = Path(temporary)
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(p.canonical(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        directory_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary_path.unlink(missing_ok=True)
        raise


@contextmanager
def _authorization_lock(root: Path):
    descriptor = os.open(root / ".lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        os.close(descriptor)
        raise P5AuthorizationError("P5_AUTHORIZATION_ALREADY_RUNNING") from exc
    try:
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _context(root: Path) -> dict[str, Any]:
    root = Path(root).expanduser().resolve(strict=True)
    qli_policy, qli_digest = load_qli()
    require_complete_qli_policy(qli_policy)
    # This fixed helper is invoked through the protected root-owned entrypoint
    # for Owner signing and verification.  Root must be able to perform the
    # same read-only policy binding as the enrolled administrator; the policy
    # loader still validates owner, mode, schema, signature and all bindings.
    qtc_policy, qtc_digest, checked = qtc.load_provisioning_policy(
        qli_policy, qli_digest, root, allow_administrator=True)
    bundle = qtc.verify_trusted_bundle(qtc_policy, checked)
    source = qtc.source_identity(root, allow_non_owner=True)
    if (source["repository"] not in {qtc.REPOSITORY, "https://github.com/" + qtc.REPOSITORY}
            or source["branch"] != qtc.BRANCH or source["dirty"] is not False
            or source["commit"] != qli_policy["source_head"]
            or source["tree"] != qli_policy["source_tree"]):
        raise P5AuthorizationError("P5_SOURCE_BINDING_INVALID")
    if (bundle["source_identity"]["commit"] != source["commit"]
            or bundle["source_identity"]["tree"] != source["tree"]):
        raise P5AuthorizationError("P5_BUNDLE_SOURCE_BINDING_INVALID")
    return {"root": root, "qli_policy": qli_policy, "qli_digest": qli_digest,
            "qtc_policy": qtc_policy, "qtc_digest": qtc_digest,
            "checked": checked, "bundle": bundle, "source": source,
            "paths": ensure_paths(qli_policy)}


def _base_binding(context: dict[str, Any], run_id: str, candidate_digest: str,
                  containment_digest: str, *, expires_at: str) -> dict:
    if not RUN_ID_RE.fullmatch(run_id):
        raise P5AuthorizationError("P5_RUN_ID_INVALID")
    if not _hex(candidate_digest, 64) or not _hex(containment_digest, 64):
        raise P5AuthorizationError("P5_PREPARATION_BINDING_INVALID")
    qli = context["qli_policy"]
    qtc_policy = context["qtc_policy"]
    return {
        "authorization_id": run_id,
        "run_id": run_id,
        "scope": SCOPE,
        "repository": context["source"]["repository"],
        "branch": context["source"]["branch"],
        "source_commit": context["source"]["commit"],
        "source_tree": context["source"]["tree"],
        "workspace": qli["workspace"],
        "qli_policy_digest": context["qli_digest"],
        "qtc_policy_digest": context["qtc_digest"],
        "trusted_bundle_digest": context["bundle"]["approval_digest"],
        "candidate_eligibility_digest": candidate_digest,
        "containment_observation_digest": containment_digest,
        "policy_revision": qtc_policy["policy_revision"],
        "authority_epoch": qtc_policy["authority_epoch"],
        "delegation_revision": qtc_policy["delegation_revision"],
        "anchor_sequence": qli["anchor"]["sequence"],
        "anchor_checkpoint_digest": qli["anchor"]["checkpoint_digest"],
        "lanes": list(P5_LANES),
        "prepared_at": _utc(),
        "expires_at": expires_at,
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }


def _validate_base(value: dict, context: dict[str, Any], *, candidate_digest: str,
                   containment_digest: str, preparation: dict | None = None) -> None:
    if (value.get("scope") != SCOPE or value.get("repository") != context["source"]["repository"]
            or value.get("branch") != context["source"]["branch"]
            or value.get("source_commit") != context["source"]["commit"]
            or value.get("source_tree") != context["source"]["tree"]
            or value.get("workspace") != context["qli_policy"]["workspace"]
            or value.get("qli_policy_digest") != context["qli_digest"]
            or value.get("qtc_policy_digest") != context["qtc_digest"]
            or value.get("trusted_bundle_digest") != context["bundle"]["approval_digest"]
            or value.get("candidate_eligibility_digest") != candidate_digest
            or value.get("containment_observation_digest") != containment_digest
            or value.get("policy_revision") != context["qtc_policy"]["policy_revision"]
            or value.get("authority_epoch") != context["qtc_policy"]["authority_epoch"]
            or value.get("delegation_revision") != context["qtc_policy"]["delegation_revision"]
            or value.get("anchor_sequence") != context["qli_policy"]["anchor"]["sequence"]
            or value.get("anchor_checkpoint_digest") != context["qli_policy"]["anchor"]["checkpoint_digest"]
            or value.get("lanes") != list(P5_LANES)
            or value.get("production_access") is not False
            or value.get("qualification_execution") != "not_started"
            or value.get("sanitized") is not True):
        raise P5AuthorizationError("P5_AUTHORIZATION_BINDING_INVALID")
    if preparation is not None and value.get("preparation_digest") != p.digest(preparation):
        raise P5AuthorizationError("P5_PREPARATION_DIGEST_INVALID")
    try:
        prepared = _instant(value["prepared_at"])
        expires = _instant(value["expires_at"])
    except KeyError as exc:
        raise P5AuthorizationError("P5_AUTHORIZATION_TIMESTAMP_INVALID") from exc
    if expires <= prepared or expires - prepared > timedelta(seconds=MAX_LIFETIME_SECONDS + 5):
        raise P5AuthorizationError("P5_AUTHORIZATION_LIFETIME_INVALID")


def _preparation_digest(value: dict) -> str:
    """Digest the unsigned preparation body without a self-referential field."""
    return p.digest({key: item for key, item in value.items()
                     if key != "preparation_digest"})


def _validate_schema(name: str, value: dict, code: str) -> None:
    try:
        p.validate_schema(name, value)
    except p.PolicyError as exc:
        raise P5AuthorizationError(code) from exc


def _validate_expired_preparation_for_retirement(value: dict) -> None:
    """Validate an expired unsigned preparation without current-state rebinding.

    A preparation may legitimately outlive the software/policy context that
    created it.  Retirement preserves that historical evidence; it must not
    make the old binding eligible for execution or require it to match the
    replacement context.  The replacement preparation is still validated
    against the current context by ``prepare`` and ``authorize``.
    """
    _validate_schema("p5-qualification-preparation", value,
                     "P5_PREPARATION_SCHEMA_INVALID")
    if (value.get("authorization_id") != value.get("run_id")
            or value.get("repository") not in {
                "dexter-lab-ctrl/pocket-lab-lite",
                "https://github.com/dexter-lab-ctrl/pocket-lab-lite",
            }
            or value.get("branch") != "feat/dev-storage-p5-automated-maintenance"
            or value.get("scope") != SCOPE
            or value.get("production_access") is not False
            or value.get("qualification_execution") != "not_started"
            or value.get("sanitized") is not True
            or value.get("lanes") != list(P5_LANES)
            or not _hex(value.get("source_commit"), 40)
            or not _hex(value.get("source_tree"), 40)
            or not _hex(value.get("workspace"), 64)
            or not _hex(value.get("qli_policy_digest"), 64)
            or not _hex(value.get("qtc_policy_digest"), 64)
            or not _hex(value.get("trusted_bundle_digest"), 64)
            or not _hex(value.get("candidate_eligibility_digest"), 64)
            or not _hex(value.get("containment_observation_digest"), 64)
            or not isinstance(value.get("policy_revision"), str)
            or not isinstance(value.get("authority_epoch"), str)
            or not isinstance(value.get("delegation_revision"), str)
            or not _hex(value.get("anchor_checkpoint_digest"), 64)
            or type(value.get("anchor_sequence")) is not int
            or value.get("anchor_sequence") < 1):
        raise P5AuthorizationError("P5_PREPARATION_BINDING_INVALID")
    try:
        prepared = _instant(value["prepared_at"])
        expires = _instant(value["expires_at"])
    except (KeyError, P5AuthorizationError) as exc:
        raise P5AuthorizationError("P5_PREPARATION_TIMESTAMP_INVALID") from exc
    if (expires <= prepared
            or expires - prepared > timedelta(seconds=MAX_LIFETIME_SECONDS + 5)):
        raise P5AuthorizationError("P5_PREPARATION_LIFETIME_INVALID")


def _upgrade_transition_matches(context: dict[str, Any]) -> bool:
    """Return true only for a completed source-owned software transition.

    A signed P5 run from an older runtime must never be silently replaced.  It
    may be retired only after the protected upgrade state proves that the
    current source and trusted bundle were installed by a completed upgrade.
    """
    path = UPGRADE_STATE_PATH
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022
                or info.st_size > 512 * 1024):
            return False
        # The protected transaction record is intentionally root-private.  The
        # executor-side P5 preparation must not weaken that custody merely to
        # retire a stale run.  Use the signed, root-owned enrolled policy and
        # enrollment record as the read-only completion proof when the record
        # is not readable in the executor context.
        if not os.access(path, os.R_OK):
            return _completed_enrollment_transition_matches(context)
        state = p.decode(path.read_bytes())
    except (OSError, ValueError, TypeError):
        return False
    if not isinstance(state, dict) or state.get("status") != "COMPLETED":
        return False
    if (state.get("production_access") is not False
            or state.get("qualification_execution") != "not_started"):
        return False
    replacement = state.get("replacement")
    if not isinstance(replacement, dict):
        return False
    return (replacement.get("source_commit") == context["source"]["commit"]
            and replacement.get("source_tree") == context["source"]["tree"])


def _completed_enrollment_transition_matches(context: dict[str, Any]) -> bool:
    """Verify completion through the executor-readable protected readback.

    ``qtc-upgrade-state.json`` is deliberately root-private, while P5
    preparation runs as the configured executor.  A successful enrollment
    writes an executor-readable, root-owned record and a signed QTC policy.
    Require both policy revisions to carry the same upgrade plan prefix and
    require every enrollment phase to be complete before retiring historical
    P5 authorization evidence.
    """
    path = ENROLLMENT_STATE_PATH
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022
                or info.st_size > 512 * 1024 or not os.access(path, os.R_OK)):
            return False
        state = p.decode(path.read_bytes())
    except (OSError, ValueError, TypeError):
        return False
    if (not isinstance(state, dict)
            or state.get("schema_version") != "pocketlab-lite.qtc-enrollment/v1"
            or state.get("status") != "ENROLLED"
            or state.get("production_access") is not False
            or state.get("qualification_execution") != "not_started"
            or state.get("reason_codes") != []
            or not isinstance(state.get("plan_id"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", state["plan_id"])
            or state.get("policy_revision")
            != "qtc-enrolled-" + state["plan_id"][:16]):
        return False
    phases = state.get("phases")
    if (not isinstance(phases, dict)
            or set(phases) != {f"0{i}_{name}" for i, name in (
                (1, "trust"), (2, "qli_policy"), (3, "containment"),
                (4, "identities"), (5, "custody"), (6, "delegation"),
                (7, "readiness"))}
            or any(not isinstance(value, dict)
                   or value.get("status") not in {"REUSED", "CREATED", "TRANSITIONED", "READY"}
                   for value in phases.values())
            or phases["07_readiness"].get("status") != "READY"):
        return False
    qli_revision = context["qli_policy"].get("policy_revision")
    qtc_revision = context["qtc_policy"].get("policy_revision")
    return (state["policy_revision"] == qtc_revision
            and qli_revision == "qli-upgrade-" + state["plan_id"][:16]
            and context["source"]["commit"] == context["qli_policy"].get("source_head")
            and context["source"]["tree"] == context["qli_policy"].get("source_tree"))


def _validate_historical_authorization(preparation: dict, authorization: dict) -> None:
    """Validate old signed P5 evidence before moving it out of active scope."""
    _validate_expired_preparation_for_retirement(preparation)
    _validate_schema(AUTHORIZATION_SCHEMA, authorization,
                     "P5_AUTHORIZATION_SCHEMA_INVALID")
    if (authorization.get("status") != "OWNER_APPROVED"
            or authorization.get("run_id") != preparation.get("run_id")
            or authorization.get("authorization_id") != preparation.get("run_id")
            or authorization.get("preparation_digest") != _preparation_digest(preparation)
            or authorization.get("owner_key_id") != OWNER_KEY_ID
            or authorization.get("owner_public_key") != _owner_pin()
            or authorization.get("production_access") is not False
            or authorization.get("qualification_execution") != "not_started"
            or authorization.get("sanitized") is not True):
        raise P5AuthorizationError("P5_HISTORICAL_AUTHORIZATION_INVALID")
    try:
        prepared = _instant(authorization["prepared_at"])
        expires = _instant(authorization["expires_at"])
        if expires <= prepared or expires - prepared > timedelta(seconds=MAX_LIFETIME_SECONDS + 5):
            raise P5AuthorizationError("P5_AUTHORIZATION_LIFETIME_INVALID")
        qtc._verify_signature(authorization, authorization["owner_public_key"],
                              code="P5_HISTORICAL_AUTHORIZATION_SIGNATURE_INVALID")
    except qtc.QTCError as exc:
        raise P5AuthorizationError(str(exc)) from exc
    except KeyError as exc:
        raise P5AuthorizationError("P5_HISTORICAL_AUTHORIZATION_INVALID") from exc


def retire_superseded_authorization(context: dict[str, Any], paths: dict[str, Path]) -> bool:
    """Retain a failed run's signed approval before preparing a new runtime run.

    The active P5 authorization is intentionally never overwritten.  This
    narrow transition applies only when the authorization no longer matches
    the current source, the protected upgrade is complete, and the old run is
    terminally failed.  Both original files are moved byte-for-byte under the
    old run directory and fsynced before the caller creates a new preparation.
    """
    with _authorization_lock(paths["root"]):
        authorization_path = paths["authorization"]
        preparation_path = paths["preparation"]
        if not authorization_path.exists() and not preparation_path.exists():
            return False
        if not authorization_path.exists() or not preparation_path.exists():
            raise P5AuthorizationError("P5_AUTHORIZATION_HISTORY_INCOMPLETE")
        preparation = _read_json(preparation_path, code="P5_PREPARATION_INVALID")
        authorization = _read_json(authorization_path, code="P5_AUTHORIZATION_INVALID")
        try:
            _validate_base(
                authorization, context,
                candidate_digest=authorization.get("candidate_eligibility_digest", ""),
                containment_digest=authorization.get("containment_observation_digest", ""),
            )
        except P5AuthorizationError as exc:
            if str(exc) != "P5_AUTHORIZATION_BINDING_INVALID":
                raise
        else:
            # A failed run can retain a valid immutable Owner approval while
            # its short-lived delegated candidate record is renewed or
            # expires before the retry.  Treat only that explicitly observed
            # candidate transition as stale runtime metadata.  Do not retire
            # an approval for a changed source, policy, trust anchor,
            # containment observation, signature or unknown candidate error.
            candidate = qtc.authorize_candidate(
                context["root"], context["qli_policy"], context["qli_digest"],
                context["qtc_policy"], context["checked"], context["bundle"],
                candidate_claims=None)
            reasons = candidate.get("reason_codes", []) if isinstance(candidate, dict) else []
            candidate_changed = (
                candidate.get("status") == "ELIGIBLE"
                and candidate.get("eligibility_digest")
                != authorization.get("candidate_eligibility_digest")
            )
            candidate_expired = (
                candidate.get("status") == "CANDIDATE_NOT_ELIGIBLE"
                and reasons == ["QTC_CANDIDATE_AUTHORITY_EXPIRED"]
            )
            if not (candidate_changed or candidate_expired):
                return False
        if not _upgrade_transition_matches(context):
            raise P5AuthorizationError("P5_AUTHORIZATION_BINDING_INVALID")
        _validate_historical_authorization(preparation, authorization)
        run_id = preparation.get("run_id")
        if not RUN_ID_RE.fullmatch(str(run_id)):
            raise P5AuthorizationError("P5_RUN_ID_INVALID")
        retired = paths["runs"] / str(run_id)
        if retired.is_symlink() or not retired.is_dir():
            raise P5AuthorizationError("P5_AUTHORIZATION_HISTORY_INVALID")
        _private_directory(retired, owner=paths["root"].stat().st_uid)
        state_path = retired / "run-state.json"
        state = _read_json(state_path, code="P5_AUTHORIZATION_HISTORY_INVALID")
        if state.get("status") != "FAILED":
            raise P5AuthorizationError("P5_AUTHORIZATION_ACTIVE")
        retained_preparation = retired / "preparation.superseded.json"
        retained_authorization = retired / "authorization.superseded.json"
        if (retained_preparation.exists() or retained_preparation.is_symlink()
                or retained_authorization.exists() or retained_authorization.is_symlink()):
            raise P5AuthorizationError("P5_AUTHORIZATION_HISTORY_CONFLICT")
        moved = []
        try:
            os.replace(authorization_path, retained_authorization)
            moved.append((retained_authorization, authorization_path))
            os.replace(preparation_path, retained_preparation)
            moved.append((retained_preparation, preparation_path))
            for directory in (retired, paths["root"]):
                descriptor = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
        except BaseException:
            for source, target in reversed(moved):
                if source.exists() and not target.exists():
                    os.replace(source, target)
            raise
        return True


def retire_expired_preparation(context: dict[str, Any], paths: dict[str, Path]) -> bool:
    """Retire one stale, unsigned preparation so a fresh run can be prepared.

    The old preparation is retained byte-for-byte under its run directory.  A
    signed authorization, an existing run directory, malformed state, or an
    unchanged live preparation is a preserve-and-stop condition.  A live
    preparation whose source/policy/bundle binding no longer matches the
    enrolled runtime is superseded by a software transition and is retained
    separately from an expired preparation.
    """
    with _authorization_lock(paths["root"]):
        preparation_path = paths["preparation"]
        if not preparation_path.exists():
            return False
        if paths["authorization"].exists():
            return False
        preparation = _read_json(preparation_path, code="P5_PREPARATION_INVALID")
        _validate_expired_preparation_for_retirement(preparation)
        if preparation.get("preparation_digest") != _preparation_digest(preparation):
            raise P5AuthorizationError("P5_PREPARATION_DIGEST_INVALID")
        expired = _instant(preparation["expires_at"]) <= datetime.now(timezone.utc)
        stale = False
        if not expired:
            try:
                _validate_base(
                    preparation, context,
                    candidate_digest=preparation.get("candidate_eligibility_digest", ""),
                    containment_digest=preparation.get("containment_observation_digest", ""),
                )
            except P5AuthorizationError as exc:
                if str(exc) != "P5_AUTHORIZATION_BINDING_INVALID":
                    raise
                stale = True
        if not expired and not stale:
            return False
        run_id = preparation.get("run_id")
        if not RUN_ID_RE.fullmatch(str(run_id)):
            raise P5AuthorizationError("P5_RUN_ID_INVALID")
        retired = paths["runs"] / str(run_id)
        if retired.exists() or retired.is_symlink():
            raise P5AuthorizationError("P5_PREPARATION_CONFLICT")
        retired.mkdir(mode=0o700)
        target = retired / (
            "preparation.expired.json" if expired else "preparation.superseded.json")
        try:
            _private_directory(retired, owner=os.geteuid())
            os.replace(preparation_path, target)
            for directory in (retired, paths["runs"], paths["root"]):
                descriptor = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
        except BaseException:
            if not preparation_path.exists() and target.exists():
                os.replace(target, preparation_path)
            try:
                retired.rmdir()
            except OSError:
                pass
            raise
        return True


def prepare(root: Path, run_id: str, candidate: dict, containment: dict) -> dict:
    """Write one fixed pending qualification binding; never grants execution."""
    context = _context(root)
    candidate_digest = candidate.get("eligibility_digest") if isinstance(candidate, dict) else None
    containment_digest = containment.get("observation_digest") if isinstance(containment, dict) else None
    if (candidate.get("status") != "ELIGIBLE" or not isinstance(candidate_digest, str)
            or containment.get("status") != "FRESH_AND_RUN_BOUND"
            or not isinstance(containment_digest, str)):
        raise P5AuthorizationError("P5_QUALIFICATION_PREREQUISITES_REQUIRED")
    paths = context["paths"]
    expires = _utc(datetime.now(timezone.utc) + timedelta(seconds=MAX_LIFETIME_SECONDS))
    unsigned = _base_binding(context, run_id, candidate_digest, containment_digest,
                             expires_at=expires)
    unsigned["schema_version"] = PREPARATION_VERSION
    unsigned["preparation_digest"] = _preparation_digest(unsigned)
    _validate_base(unsigned, context, candidate_digest=candidate_digest,
                   containment_digest=containment_digest)
    _validate_schema("p5-qualification-preparation", unsigned,
                     "P5_PREPARATION_SCHEMA_INVALID")
    with _authorization_lock(paths["root"]):
        if paths["preparation"].exists() or paths["authorization"].exists():
            existing = (_read_json(paths["preparation"], code="P5_PREPARATION_INVALID")
                        if paths["preparation"].exists() else None)
            if existing != unsigned:
                raise P5AuthorizationError("P5_PREPARATION_CONFLICT")
            if paths["authorization"].exists():
                verified = verify(root, expected_run_id=run_id)
                return {"status": "P5_QUALIFICATION_PREPARED_REUSED", **verified["summary"]}
            return {"status": "P5_QUALIFICATION_PREPARED_REUSED", **_summary(unsigned)}
        _atomic_json(paths["preparation"], unsigned, mode=0o600)
        return {"status": "P5_QUALIFICATION_PREPARED", **_summary(unsigned)}


def _summary(value: dict) -> dict:
    return {"run_id": value["run_id"], "scope": value["scope"],
            "source_commit": value["source_commit"], "source_tree": value["source_tree"],
            "qli_policy_digest": value["qli_policy_digest"],
            "qtc_policy_digest": value["qtc_policy_digest"],
            "trusted_bundle_digest": value["trusted_bundle_digest"],
            "candidate_eligibility_digest": value["candidate_eligibility_digest"],
            "containment_observation_digest": value["containment_observation_digest"],
            "expires_at": value["expires_at"], "production_access": False,
            "qualification_execution": "not_started", "sanitized": True}


def _owner_pin() -> str:
    try:
        info = OWNER_PUBLIC_KEY_PATH.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != 0
                or stat.S_IMODE(info.st_mode) & 0o022):
            raise OSError
        public = OWNER_PUBLIC_KEY_PATH.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError) as exc:
        raise P5AuthorizationError("P5_OWNER_KEY_PIN_INVALID") from exc
    if not _hex(public, 64):
        raise P5AuthorizationError("P5_OWNER_KEY_PIN_INVALID")
    return public


def authorize(root: Path, owner_public_key: Path, private_key: Path) -> dict:
    """Sign the fixed pending binding with the existing Owner key."""
    context = _context(root)
    paths = context["paths"]
    with _authorization_lock(paths["root"]):
        preparation = _read_json(paths["preparation"], code="P5_PREPARATION_REQUIRED")
        if preparation.get("schema_version") != PREPARATION_VERSION:
            raise P5AuthorizationError("P5_PREPARATION_INVALID")
        _validate_base(preparation, context,
                       candidate_digest=preparation.get("candidate_eligibility_digest", ""),
                       containment_digest=preparation.get("containment_observation_digest", ""))
        if _instant(preparation["expires_at"]) <= datetime.now(timezone.utc):
            raise P5AuthorizationError("P5_AUTHORIZATION_EXPIRED")
        candidate = qtc.authorize_candidate(
            context["root"], context["qli_policy"], context["qli_digest"],
            context["qtc_policy"], context["checked"], context["bundle"], candidate_claims=None)
        if (candidate.get("status") != "ELIGIBLE"
                or candidate.get("eligibility_digest") != preparation["candidate_eligibility_digest"]):
            raise P5AuthorizationError("P5_CANDIDATE_BINDING_CHANGED")
        containment = qtc.verify_containment(
            context["qtc_policy"], context["checked"], context["qli_digest"],
            preparation["run_id"], require_local_identity=False)
        if containment["observation_digest"] != preparation["containment_observation_digest"]:
            raise P5AuthorizationError("P5_CONTAINMENT_BINDING_CHANGED")
        if paths["authorization"].exists():
            verified = verify(root, expected_run_id=preparation["run_id"])
            return {"status": "P5_QUALIFICATION_AUTHORIZATION_REUSED", **verified["summary"]}
        try:
            from qualification_host_enrollment import _read_owner_signing_key
            key, public = _read_owner_signing_key(owner_public_key, private_key, owner=os.geteuid())
        except Exception as exc:
            if isinstance(exc, P5AuthorizationError):
                raise
            raise P5AuthorizationError("P5_OWNER_SIGNING_KEY_INVALID") from exc
        if public != _owner_pin():
            raise P5AuthorizationError("P5_OWNER_KEY_CONTINUITY_INVALID")
        body = {key: value for key, value in preparation.items() if key != "schema_version"}
        body["schema_version"] = VERSION
        body["status"] = "OWNER_APPROVED"
        body["approved_at"] = _utc()
        body["owner_key_id"] = OWNER_KEY_ID
        body["owner_public_key"] = public
        body["signature"] = ""
        body["signature"] = base64.urlsafe_b64encode(
            key.sign(p.canonical(qtc._signed_body(body)))).decode("ascii").rstrip("=")
        _validate_schema("p5-qualification-authorization", body,
                         "P5_AUTHORIZATION_SCHEMA_INVALID")
        _atomic_json(paths["authorization"], body, mode=0o644)
        return {"status": "P5_QUALIFICATION_AUTHORIZATION_PREPARED", **_summary(body),
                "authorization_digest": p.digest(body), "approved_at": body["approved_at"]}


def verify(root: Path, *, expected_run_id: str | None = None) -> dict:
    """Verify the signed authorization and current exact protected bindings."""
    context = _context(root)
    paths = context["paths"]
    value = _read_json(paths["authorization"], code="P5_AUTHORIZATION_REQUIRED")
    preparation = _read_json(paths["preparation"], code="P5_PREPARATION_REQUIRED")
    if value.get("schema_version") != VERSION or value.get("status") != "OWNER_APPROVED":
        raise P5AuthorizationError("P5_AUTHORIZATION_INVALID")
    if expected_run_id is not None and value.get("run_id") != expected_run_id:
        raise P5AuthorizationError("P5_AUTHORIZATION_RUN_MISMATCH")
    if not RUN_ID_RE.fullmatch(str(value.get("run_id", ""))):
        raise P5AuthorizationError("P5_RUN_ID_INVALID")
    _validate_base(value, context,
                   candidate_digest=value.get("candidate_eligibility_digest", ""),
                   containment_digest=value.get("containment_observation_digest", ""))
    if (preparation.get("schema_version") != PREPARATION_VERSION
            or value.get("preparation_digest") != _preparation_digest(preparation)):
        raise P5AuthorizationError("P5_PREPARATION_DIGEST_INVALID")
    _validate_schema("p5-qualification-preparation", preparation,
                     "P5_PREPARATION_SCHEMA_INVALID")
    _validate_schema("p5-qualification-authorization", value,
                     "P5_AUTHORIZATION_SCHEMA_INVALID")
    if value.get("owner_key_id") != OWNER_KEY_ID or value.get("owner_public_key") != _owner_pin():
        raise P5AuthorizationError("P5_OWNER_KEY_CONTINUITY_INVALID")
    if _instant(value.get("expires_at")) <= datetime.now(timezone.utc):
        raise P5AuthorizationError("P5_AUTHORIZATION_EXPIRED")
    try:
        qtc._verify_signature(value, value["owner_public_key"],
                              code="P5_AUTHORIZATION_SIGNATURE_INVALID")
    except qtc.QTCError as exc:
        raise P5AuthorizationError(str(exc)) from exc
    candidate = qtc.authorize_candidate(
        context["root"], context["qli_policy"], context["qli_digest"],
        context["qtc_policy"], context["checked"], context["bundle"], candidate_claims=None)
    if (candidate.get("status") != "ELIGIBLE"
            or candidate.get("eligibility_digest") != value["candidate_eligibility_digest"]):
        raise P5AuthorizationError("P5_CANDIDATE_BINDING_CHANGED")
    try:
        containment = qtc.verify_containment(
            context["qtc_policy"], context["checked"], context["qli_digest"],
            value["run_id"], require_local_identity=False)
    except qtc.QTCError as exc:
        raise P5AuthorizationError(str(exc)) from exc
    if containment["observation_digest"] != value["containment_observation_digest"]:
        raise P5AuthorizationError("P5_CONTAINMENT_BINDING_CHANGED")
    return {"authorization": value, "context": context,
            "summary": {**_summary(value), "authorization_digest": p.digest(value),
                        "status": "OWNER_AUTHORIZATION_VERIFIED"}}


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("authorize", "verify"))
    parser.add_argument("--owner-public-key")
    parser.add_argument("--private-key")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "authorize":
            if not args.owner_public_key or not args.private_key:
                raise P5AuthorizationError("P5_OWNER_SIGNING_ARGUMENTS_REQUIRED")
            result = authorize(ROOT, Path(args.owner_public_key), Path(args.private_key))
        else:
            if args.owner_public_key or args.private_key:
                raise P5AuthorizationError("P5_AUTHORIZATION_ARGUMENTS_INVALID")
            result = verify(ROOT)["summary"]
    except (P5AuthorizationError, qtc.QTCError, OSError, ValueError, TypeError, KeyError) as exc:
        result = {"status": "P5_AUTHORIZATION_BLOCKED", "reason_codes": [str(exc)],
                  "production_access": False, "qualification_execution": "not_started",
                  "sanitized": True}
    if args.json:
        print(p.canonical(result).decode())
    else:
        print(result.get("status", "P5_AUTHORIZATION_BLOCKED"))
    return 0 if result.get("status") in {
        "P5_QUALIFICATION_AUTHORIZATION_PREPARED",
        "P5_QUALIFICATION_AUTHORIZATION_REUSED",
        "OWNER_AUTHORIZATION_VERIFIED",
    } else 2


if __name__ == "__main__":
    raise SystemExit(main())
