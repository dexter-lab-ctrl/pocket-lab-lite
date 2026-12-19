#!/usr/bin/env python3
"""Shared QL-I bindings, durable run state, and source gate vocabulary."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import secrets
from typing import Any

import dev_storage_policy as p
from dev_storage_r01_live_policy import require_complete_qli_policy


VERSION = "pocketlab-lite.qli-run-state/v1"
RUN_ID_RE = re.compile(r"^[a-f0-9]{32}$")
OPERATION_RE = re.compile(r"^[a-f0-9]{32}$")
STAGES = (
    "host", "authority", "runtime_prepare", "github", "pypi", "anchor", "anchor_transition",
    "runtime_promotion", "runtime_recovery", "reconcile", "credentials", "cleanup",
)
STAGE_PREREQUISITES = {
    "host": (),
    "authority": ("host",),
    "github": ("host", "authority"),
    "pypi": ("host", "authority"),
    "anchor": ("host", "authority", "github", "pypi"),
    "runtime_prepare": ("host", "authority", "github", "pypi", "anchor"),
    "anchor_transition": ("runtime_prepare",),
    "runtime_promotion": ("runtime_prepare", "anchor_transition"),
    "runtime_recovery": ("runtime_promotion",),
    "reconcile": ("runtime_promotion", "runtime_recovery"),
    "credentials": ("reconcile",),
    "cleanup": ("credentials",),
}
GATES = {
    f"QLI-G{index:02d}": {"workstream": workstream, "qualification": "deferred"}
    for index, workstream in enumerate((
        "source-reconciliation", "machine-authority", "human-machine-separation",
        "protected-policy", "effective-isolation", "ephemeral-bootstrap", "one-shot-grant",
        "runtime-cutover", "runtime-recovery", "github-producer", "pypi-producer",
        "egress", "c3-discovery", "external-anchor", "independent-signer", "host-setup",
        "credential-lifecycle", "unified-cli", "durable-state", "resume", "terminal-status",
        "json-contract", "regressions", "resource-cleanup", "evidence", "documentation",
        "ql-v-handover", "publication", "production-boundary", "qualification-deferral",
    ), 1)
}


class RunStateError(ValueError):
    pass


_TERMINAL_FAILURE_STATES = {
    "blocked", "failed", "recovery-required", "uncertain", "incomplete",
}


def _fail(code: str):
    raise RunStateError(code)


def _utc(at: datetime | None = None) -> str:
    return (at or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")


def _hex(value: object, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def _name(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value) is not None


def binding_for(policy: dict, policy_digest: str, run_id: str, *, session_id: str,
                principal_id: str, operation_id: str | None = None,
                expires_at: str | None = None,
                purpose: str = "backend-runtime-promotion",
                capability: str = "qualification-machine",
                artifact_identity: str = "backend-runtime",
                artifact_digest: str | None = None,
                grant_identity: str = "pending-grant") -> dict:
    require_complete_qli_policy(policy)
    runtime = policy["runtime"]
    if not RUN_ID_RE.fullmatch(run_id) or not _name(session_id) or not _name(principal_id):
        _fail("QLI_RUN_IDENTITY_INVALID")
    operation_id = operation_id or secrets.token_hex(16)
    if not OPERATION_RE.fullmatch(operation_id):
        _fail("QLI_OPERATION_ID_INVALID")
    expires_at = expires_at or _utc(datetime.now(timezone.utc) + timedelta(minutes=10))
    if purpose not in {"backend-runtime-promotion", "backend-runtime-recovery",
                       "qualification-evidence"}:
        _fail("QLI_PURPOSE_INVALID")
    if not _name(capability) or not _name(artifact_identity) or not _name(grant_identity):
        _fail("QLI_BINDING_SCOPE_INVALID")
    artifact_digest = artifact_digest or runtime["source_sha256"]
    if not _hex(artifact_digest, 64):
        _fail("QLI_ARTIFACT_BINDING_INVALID")
    binding = {
        "repository": policy["repository"], "branch": policy["branch"],
        "candidate_commit": policy["source_head"], "candidate_tree": policy["source_tree"],
        "baseline_commit": runtime["baseline_sha"], "workspace_identity": policy["workspace"],
        "runtime_identity": policy["runtime_identity"], "qualification_run_id": run_id,
        "target_identity": policy["target_identity"], "principal_identity": principal_id,
        "session_identity": session_id, "grant_identity": grant_identity, "capability": capability,
        "purpose": purpose,
        "artifact_identity": artifact_identity,
        "artifact_digest": artifact_digest, "policy_digest": policy_digest,
        "policy_revision": policy["policy_revision"], "authority_epoch": policy["authority_epoch"],
        "delegation_revision": policy["delegation_revision"],
        "resource_scope": policy["resource_scope"], "trusted_key_pins": policy["trusted_key_pins"],
        "expires_at": expires_at, "operation_id": operation_id, "revocation_state": "active",
    }
    if (not _hex(binding["candidate_tree"], 40)
            or not _hex(policy_digest, 64) or not _hex(binding["workspace_identity"], 64)
            or not _hex(binding["runtime_identity"], 64) or not _hex(binding["target_identity"], 64)
            or not _hex(binding["artifact_digest"], 64)):
        _fail("QLI_RUN_BINDING_PIN_INVALID")
    return binding


def require_policy_binding(policy: dict, policy_digest: str, binding: object) -> dict:
    """Fence a persisted run to the currently approved source and policy."""
    if not isinstance(binding, dict):
        _fail("QLI_RUN_BINDING_INVALID")
    expected = {
        "repository": policy["repository"], "branch": policy["branch"],
        "candidate_commit": policy["source_head"], "candidate_tree": policy["source_tree"],
        "baseline_commit": policy["runtime"]["baseline_sha"],
        "workspace_identity": policy["workspace"],
        "runtime_identity": policy["runtime_identity"],
        "target_identity": policy["target_identity"], "policy_digest": policy_digest,
        "policy_revision": policy["policy_revision"],
        "authority_epoch": policy["authority_epoch"],
        "delegation_revision": policy["delegation_revision"],
        "resource_scope": policy["resource_scope"],
        "trusted_key_pins": policy["trusted_key_pins"],
    }
    if any(binding.get(key) != value for key, value in expected.items()):
        _fail("QLI_POLICY_OR_SOURCE_CHANGED")
    if not RUN_ID_RE.fullmatch(str(binding.get("qualification_run_id") or "")):
        _fail("QLI_RUN_IDENTITY_INVALID")
    return binding


def _atomic(path: Path, value: dict) -> None:
    if path.is_symlink() or not path.parent.is_dir():
        _fail("QLI_RUN_STATE_PATH_INVALID")
    raw = p.canonical(value) + b"\n"
    temporary = path.with_name("." + path.name + ".partial-" + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = None
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if descriptor is not None:
            os.close(descriptor)
        temporary.unlink(missing_ok=True)


def _owned_private_directory(path: Path, code: str) -> None:
    if path.is_symlink() or not path.is_dir():
        _fail(code)
    try:
        info = path.stat()
    except OSError as exc:
        raise RunStateError(code) from exc
    if (info.st_uid != os.geteuid() or info.st_nlink < 2
            or info.st_mode & 0o077):
        _fail(code)


def _validate_terminal_observation(stage: str, observation: object) -> dict:
    """Require a typed, sanitized stage outcome before recording readback."""
    if stage not in STAGES or not isinstance(observation, dict):
        _fail("QLI_STAGE_TERMINAL_INVALID")
    status = observation.get("status")
    if (not isinstance(status, str) or not status.strip()
            or observation.get("production_access") is True
            or observation.get("execution_authorization") is True
            or observation.get("sanitized") is not True):
        _fail("QLI_STAGE_TERMINAL_READBACK_INVALID")
    return observation


def _validate_success_observation(stage: str, observation: object) -> dict:
    """Require a successful stage outcome for the COMPLETE disposition."""
    value = _validate_terminal_observation(stage, observation)
    if value["status"].casefold() in _TERMINAL_FAILURE_STATES:
        _fail("QLI_TERMINAL_STAGE_NOT_SUCCESSFUL")
    return value


def _require_stage_admission(value: dict, stage: str, *, allow_unmet_prerequisites: bool) -> None:
    """Fence effect admission to successful earlier stages of this run."""
    if allow_unmet_prerequisites:
        parent = value["stages"].get("runtime_promotion")
        if stage != "runtime_recovery" or not isinstance(parent, dict) \
                or parent.get("state") != "started":
            _fail("QLI_STAGE_PREREQUISITE_INVALID")
        return
    for prerequisite in STAGE_PREREQUISITES[stage]:
        item = value["stages"].get(prerequisite)
        if not isinstance(item, dict) or item.get("state") != "observed":
            _fail("QLI_STAGE_PREREQUISITE_INCOMPLETE")
        _validate_success_observation(prerequisite, item.get("observation"))


class RunState:
    """Single-writer, crash-safe state for the unified QL-I coordinator."""

    def __init__(self, directory: Path, binding: dict, *, create: bool = False):
        candidate = directory.expanduser()
        if candidate.is_symlink():
            _fail("QLI_RUN_STATE_PATH_INVALID")
        self.directory = candidate.resolve(strict=True)
        _owned_private_directory(self.directory, "QLI_RUN_STATE_CUSTODY_INVALID")
        self.path = self.directory / "run-state.json"
        self.lock_path = self.directory / "run-state.lock"
        self.binding = binding
        self._held_lock = None
        if create:
            if self.path.exists() or self.path.is_symlink():
                _fail("QLI_EXISTING_RUN_USE_RESUME")
            run_id = binding["qualification_run_id"]
            if not RUN_ID_RE.fullmatch(run_id):
                _fail("QLI_RUN_IDENTITY_INVALID")
            _atomic(self.path, {"schema_version": VERSION, "run_id": run_id,
                "binding": binding, "created_at": _utc(), "updated_at": _utc(),
                "stages": {stage: {"state": "never_started"} for stage in STAGES},
                "terminal": None, "cleanup": {"state": "pending"},
                "terminal_history": [],
                "authority_binding": None,
                "resource_reservation": {
                    "state": "policy_bound",
                    "scope": binding["resource_scope"],
                    "scope_digest": p.digest(binding["resource_scope"]),
                    "observation": "deferred_until_qualification",
                },
                "execution_authorization": False, "production_access": False})

    def _read(self) -> dict:
        if self.path.is_symlink() or not self.path.is_file():
            _fail("QLI_RUN_STATE_PATH_INVALID")
        try:
            info = self.path.stat()
        except OSError as exc:
            raise RunStateError("QLI_RUN_STATE_PATH_INVALID") from exc
        if (info.st_uid != os.geteuid() or info.st_nlink != 1
                or info.st_mode & 0o077):
            _fail("QLI_RUN_STATE_CUSTODY_INVALID")
        try:
            value = p.load_json(self.path, limit=512 * 1024)
        except (OSError, ValueError, TypeError) as exc:
            raise RunStateError("QLI_RUN_STATE_INVALID") from exc
        if (not isinstance(value, dict) or value.get("schema_version") != VERSION
                or value.get("run_id") != self.binding["qualification_run_id"]
                or value.get("binding") != self.binding
                or set(value.get("stages", {})) != set(STAGES)):
            _fail("QLI_RUN_STATE_BINDING_CHANGED")
        return value

    @contextmanager
    def _with_lock(self):
        if self._held_lock is not None:
            yield self._held_lock
            return
        if self.lock_path.is_symlink():
            _fail("QLI_RUN_STATE_LOCK_INVALID")
        try:
            descriptor = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            try:
                handle = os.fdopen(descriptor, "a+")
            except BaseException:
                os.close(descriptor)
                raise
        except OSError as exc:
            raise RunStateError("QLI_RUN_STATE_LOCK_INVALID") from exc
        held = False
        try:
            info = os.fstat(handle.fileno())
            if (info.st_uid != os.geteuid() or info.st_nlink != 1
                    or info.st_mode & 0o077):
                _fail("QLI_RUN_STATE_LOCK_CUSTODY_INVALID")
            os.fchmod(handle.fileno(), 0o600)
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            self._held_lock = handle
            held = True
            yield handle
        finally:
            if held:
                self._held_lock = None
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                finally:
                    handle.close()
            else:
                handle.close()

    def read(self) -> dict:
        # Atomic replacement makes the JSON snapshot coherent.  A status/read
        # operation must not create a lock file, chmod it, or otherwise mutate
        # protected state.
        return self._read()

    def start(self, stage: str, *, operation_id: str | None = None) -> dict:
        if stage not in STAGES:
            _fail("QLI_STAGE_UNSUPPORTED")
        with self._with_lock() as handle:
            del handle
            value = self._read()
            current = value["stages"][stage]
            if current.get("state") == "observed":
                return value
            if current.get("state") == "started":
                _fail("QLI_STAGE_EFFECT_UNCERTAIN")
            operation_id = operation_id or secrets.token_hex(16)
            if not OPERATION_RE.fullmatch(operation_id):
                _fail("QLI_OPERATION_ID_INVALID")
            value["stages"][stage] = {"state": "started", "operation_id": operation_id,
                "started_at": _utc(), "binding_digest": p.digest(self.binding)}
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return value

    def terminal(self, stage: str, observation: dict) -> dict:
        if (isinstance(observation, dict)
                and (observation.get("production_access") is True
                     or observation.get("execution_authorization") is True)):
            _fail("QLI_PRODUCTION_BOUNDARY_VIOLATION")
        observation = _validate_terminal_observation(stage, observation)
        with self._with_lock() as handle:
            del handle
            value = self._read()
            current = value["stages"][stage]
            if current.get("state") == "observed":
                _validate_terminal_observation(stage, current.get("observation"))
                if current.get("observation_digest") != p.digest(observation):
                    _fail("QLI_STAGE_READBACK_CHANGED")
                return value
            if current.get("state") != "started":
                _fail("QLI_STAGE_NOT_STARTED")
            value["stages"][stage] = {**current, "state": "observed", "completed_at": _utc(),
                "observation_digest": p.digest(observation), "observation": observation}
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return value

    def _record_resource_observation_locked(self, value: dict, reservation: dict) -> None:
        if not isinstance(reservation, dict):
            _fail("QLI_RESOURCE_RESERVATION_INVALID")
        case_id = reservation.get("case_id")
        observation = reservation.get("observation")
        if not _name(case_id) or not isinstance(observation, dict):
            _fail("QLI_RESOURCE_RESERVATION_INVALID")
        scope_identity = observation.get("scope_identity")
        if (not _hex(scope_identity, 64) or reservation.get("scope_identity") != scope_identity
                or observation.get("population_drained") is not True):
            _fail("QLI_RESOURCE_OBSERVATION_INVALID")
        schema_version = str(observation.get("schema_version") or "")
        if not schema_version.startswith("pocketlab-lite.p4-case-resources/"):
            _fail("QLI_RESOURCE_OBSERVATION_INVALID")
        if len(p.canonical(observation)) > 256 * 1024:
            _fail("QLI_RESOURCE_OBSERVATION_LIMIT")
        observation_digest = p.digest(observation)
        if reservation.get("observation_digest") != observation_digest:
            _fail("QLI_RESOURCE_OBSERVATION_DIGEST_INVALID")
        current = value.get("resource_reservation")
        if (not isinstance(current, dict)
                or current.get("scope_digest") != p.digest(value["binding"]["resource_scope"])):
            _fail("QLI_RESOURCE_SCOPE_CHANGED")
        observations = current.get("observations", {})
        if not isinstance(observations, dict):
            _fail("QLI_RESOURCE_RESERVATION_INVALID")
        entry = {"case_id": case_id, "scope_identity": scope_identity,
                 "observation_digest": observation_digest, "observation": observation}
        prior = observations.get(case_id)
        if prior is not None and prior != entry:
            _fail("QLI_RESOURCE_OBSERVATION_CHANGED")
        observations[case_id] = entry
        value["resource_reservation"] = {
            **current, "state": "observed", "observation": "enhanced_p4_readback",
            "observations": observations,
        }

    def reconcile(self) -> dict:
        with self._with_lock() as handle:
            del handle
            value = self._read()
            uncertain = [stage for stage, state in value["stages"].items()
                         if state.get("state") == "started"]
            recovery_required = bool(uncertain)
            if (value.get("recovery_required") != recovery_required
                    or value.get("uncertain_stages") != uncertain):
                value["recovery_required"] = recovery_required
                value["uncertain_stages"] = uncertain
                value["updated_at"] = _utc()
                _atomic(self.path, value)
            return value

    def bind_authority(self, binding: dict) -> dict:
        """Record the actual ephemeral principal/session after bootstrap.

        The coordinator's initial run intent uses explicit pending identity
        markers; this transition is the only place those markers are replaced,
        and it is immutable thereafter.  Signer admission uses the recorded
        exact binding, never the intent marker.
        """
        if not isinstance(binding, dict):
            _fail("QLI_AUTHORITY_BINDING_INVALID")
        try:
            from qualification_independent_authority import _validate_binding
            _validate_binding(binding)
        except (ImportError, KeyError, TypeError, ValueError) as exc:
            raise RunStateError("QLI_AUTHORITY_BINDING_INVALID") from exc
        with self._with_lock() as handle:
            del handle
            value = self._read()
            current = value.get("authority_binding")
            if current is not None and current != binding:
                _fail("QLI_AUTHORITY_BINDING_CHANGED")
            value["authority_binding"] = binding
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return value

    def intent(self, stage: str, intent: dict) -> dict:
        """Persist a stage's exact external-effect intent before the effect."""
        if stage not in STAGES or not isinstance(intent, dict):
            _fail("QLI_STAGE_INTENT_INVALID")
        with self._with_lock() as handle:
            del handle
            value = self._read()
            current = value["stages"][stage]
            if current.get("state") != "started":
                _fail("QLI_STAGE_NOT_STARTED")
            if current.get("intent") is not None and current["intent"] != intent:
                _fail("QLI_STAGE_INTENT_CHANGED")
            value["stages"][stage] = {**current, "intent": intent,
                                       "intent_digest": p.digest(intent)}
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return value

    def update_intent(self, stage: str, fields: dict) -> dict:
        """Add response and readback fields without changing the original intent."""
        if stage not in STAGES or not isinstance(fields, dict):
            _fail("QLI_STAGE_INTENT_INVALID")
        with self._with_lock() as handle:
            del handle
            value = self._read()
            current = value["stages"][stage]
            intent = current.get("intent")
            if current.get("state") != "started" or not isinstance(intent, dict):
                _fail("QLI_STAGE_INTENT_UNPROVED")
            for key, item in fields.items():
                if key in intent and intent[key] != item:
                    _fail("QLI_STAGE_INTENT_CHANGED")
            merged = {**intent, **fields}
            value["stages"][stage] = {**current, "intent": merged,
                                       "intent_digest": p.digest(merged)}
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return value

    def record_resource_observation(self, reservation: dict) -> dict:
        """Bind an Enhanced resource observation to this run exactly once.

        Resource limits are policy-bound when the run is created.  A later
        producer readback may add measured cgroup/accounting evidence, but a
        changed observation is never silently replaced.
        """
        if not isinstance(reservation, dict):
            _fail("QLI_RESOURCE_RESERVATION_INVALID")
        case_id = reservation.get("case_id")
        observation = reservation.get("observation")
        if not _name(case_id) or not isinstance(observation, dict):
            _fail("QLI_RESOURCE_RESERVATION_INVALID")
        scope_identity = observation.get("scope_identity")
        if (not _hex(scope_identity, 64) or reservation.get("scope_identity") != scope_identity
                or observation.get("population_drained") is not True):
            _fail("QLI_RESOURCE_OBSERVATION_INVALID")
        schema_version = str(observation.get("schema_version") or "")
        if not schema_version.startswith("pocketlab-lite.p4-case-resources/"):
            _fail("QLI_RESOURCE_OBSERVATION_INVALID")
        if len(p.canonical(observation)) > 256 * 1024:
            _fail("QLI_RESOURCE_OBSERVATION_LIMIT")
        observation_digest = p.digest(observation)
        if reservation.get("observation_digest") != observation_digest:
            _fail("QLI_RESOURCE_OBSERVATION_DIGEST_INVALID")
        with self._with_lock() as handle:
            del handle
            value = self._read()
            self._record_resource_observation_locked(value, reservation)
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return value

    def effect(self, stage: str, action, *, before_effect=None,
               operation_id: str | None = None, recovering: bool = False,
               allow_unmet_prerequisites: bool = False) -> dict:
        """Claim, execute, and terminally record one effect under one lock.

        If ``action`` raises, the durable stage remains ``started`` and is
        therefore recoverable as uncertain.  Nested RunState mutations reuse
        this instance's held lock so existing owners keep their contracts.
        """
        if stage not in STAGES:
            _fail("QLI_STAGE_UNSUPPORTED")
        with self._with_lock() as handle:
            del handle
            value = self._read()
            current = value["stages"][stage]
            if current.get("state") == "observed":
                return _validate_terminal_observation(stage, current.get("observation"))
            _require_stage_admission(value, stage,
                                     allow_unmet_prerequisites=allow_unmet_prerequisites)
            if current.get("state") == "started":
                if not recovering:
                    _fail("QLI_STAGE_EFFECT_UNCERTAIN")
                started = current
            else:
                if recovering:
                    _fail("QLI_STAGE_NOT_STARTED")
                operation_id = operation_id or secrets.token_hex(16)
                if not OPERATION_RE.fullmatch(operation_id):
                    _fail("QLI_OPERATION_ID_INVALID")
                started = {"state": "started", "operation_id": operation_id,
                           "started_at": _utc(), "binding_digest": p.digest(self.binding)}
                value["stages"][stage] = started
                value["updated_at"] = _utc()
                _atomic(self.path, value)
            if before_effect is not None:
                before_effect(value)
            observation = _validate_terminal_observation(stage, action())
            reservation = observation.get("resource_reservation")
            if isinstance(reservation, dict):
                self._record_resource_observation_locked(value, reservation)
            value["stages"][stage] = {**started, "state": "observed", "completed_at": _utc(),
                                       "observation_digest": p.digest(observation),
                                       "observation": observation}
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return observation

    def recover_effect(self, stage: str, action, *, before_effect=None) -> dict:
        """Reconcile one already-started effect while holding run ownership."""
        return self.effect(stage, action, before_effect=before_effect, recovering=True)

    def terminal_disposition(self, status: str, *, reason: str, cleanup: dict) -> dict:
        if status not in {"complete", "blocked", "failed", "recovery-required"}:
            _fail("QLI_TERMINAL_STATUS_INVALID")
        with self._with_lock() as handle:
            del handle
            value = self._read()
            if status == "complete":
                for stage, item in value["stages"].items():
                    if item.get("state") == "observed":
                        _validate_success_observation(stage, item.get("observation"))
                for item in value["stages"].values():
                    if item.get("state") != "observed":
                        _fail("QLI_TERMINAL_INCOMPLETE")
                reservation = value.get("resource_reservation") or {}
                if reservation.get("state") != "observed":
                    _fail("QLI_TERMINAL_RESOURCE_READBACK_INCOMPLETE")
            existing = value.get("terminal")
            if existing is not None:
                if (existing.get("status") in {"blocked", "recovery-required"}
                        and status == "complete"):
                    history = value.setdefault("terminal_history", [])
                    if not isinstance(history, list):
                        _fail("QLI_TERMINAL_HISTORY_INVALID")
                    history.append({"from": existing, "resolved_at": _utc()})
                    value["terminal"] = {"status": status, "reason": reason[:160],
                                         "at": _utc(), "execution_authorization": False,
                                         "production_access": False}
                    value["cleanup"] = cleanup
                    value["updated_at"] = _utc()
                    _atomic(self.path, value)
                    return value
                if existing.get("status") != status or existing.get("reason") != reason[:160] or value.get("cleanup") != cleanup:
                    _fail("QLI_TERMINAL_DISPOSITION_CHANGED")
                return value
            if status == "complete" and any(item.get("state") != "observed" for item in value["stages"].values()):
                _fail("QLI_TERMINAL_INCOMPLETE")
            value["terminal"] = {"status": status, "reason": reason[:160],
                                 "at": _utc(), "execution_authorization": False,
                                 "production_access": False}
            value["cleanup"] = cleanup
            value["updated_at"] = _utc()
            _atomic(self.path, value)
            return value
