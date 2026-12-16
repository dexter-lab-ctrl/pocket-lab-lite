"""Backend owner for QL-I durable run and authority records.

The command-side JSON checkpoint is run-owned evidence.  This module is the
control-plane persistence owner for API/worker continuations after migration
0070.  It never treats a started stage as retryable and it never authorizes a
production operation.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any, Mapping

from ..db.connection import begin_immediate


RUN_ID = re.compile(r"^[a-f0-9]{32}$")
OPERATION_ID = re.compile(r"^[a-f0-9]{32}$")
SHA40 = re.compile(r"^[a-f0-9]{40}$")
SHA64 = re.compile(r"^[a-f0-9]{64}$")
IDENTITY = re.compile(r"^[A-Za-z0-9_.:-]{1,160}$")
REQUIRED_STAGES = {
    "host", "authority", "runtime_prepare", "github", "pypi", "anchor",
    "anchor_transition", "runtime_promotion", "runtime_recovery", "reconcile",
    "credentials", "cleanup",
}
RUN_PURPOSES = {
    "backend-runtime-promotion", "backend-runtime-recovery", "qualification-evidence",
    "lifecycle.release.prepare.qualification",
}


class QliRunStateError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _text(value: object, pattern: re.Pattern[str], code: str) -> str:
    result = str(value or "")
    if not pattern.fullmatch(result):
        raise QliRunStateError(code)
    return result


def _stage(value: object) -> str:
    result = _text(value, IDENTITY, "QLI_STAGE_INVALID")
    if result not in REQUIRED_STAGES:
        raise QliRunStateError("QLI_STAGE_INVALID")
    return result


def _json(value: object, code: str) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise QliRunStateError(code) from exc


def _digest(value: object) -> str:
    return hashlib.sha256(_json(value, "QLI_RESOURCE_OBSERVATION_INVALID").encode("utf-8")).hexdigest()


def _insert_run(tx, record: Mapping[str, Any]) -> dict[str, Any]:
    required = {
        "run_id", "schema_version", "repository", "branch", "candidate_commit", "candidate_tree",
        "baseline_commit", "workspace_identity", "runtime_identity", "target_identity", "policy_digest",
        "policy_revision", "authority_epoch", "delegation_revision", "stage_identity", "attempt_identity",
        "principal_identity", "session_identity", "grant_identity", "capability", "purpose",
        "artifact_identity", "artifact_digest", "resource_scope", "trusted_key_pins", "expires_at",
        "operation_id", "revocation_state",
    }
    if not isinstance(record, Mapping) or not required.issubset(record):
        raise QliRunStateError("QLI_RUN_RECORD_INVALID")
    run_id = _text(record["run_id"], RUN_ID, "QLI_RUN_ID_INVALID")
    if record["schema_version"] != "pocketlab-lite.qli-run-state/v1":
        raise QliRunStateError("QLI_RUN_SCHEMA_INVALID")
    if (record["purpose"] not in RUN_PURPOSES
            or record["revocation_state"] != "active"
            or not isinstance(record["resource_scope"], Mapping)
            or not isinstance(record["trusted_key_pins"], Mapping)):
        raise QliRunStateError("QLI_BINDING_SCOPE_INVALID")
    try:
        expiry = datetime.fromisoformat(str(record["expires_at"]).replace("Z", "+00:00"))
        if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise QliRunStateError("QLI_EXPIRY_INVALID") from exc
    candidate = _text(record["candidate_commit"], SHA40, "QLI_CANDIDATE_INVALID")
    baseline = _text(record["baseline_commit"], SHA40, "QLI_BASELINE_INVALID")
    if candidate == baseline:
        raise QliRunStateError("QLI_BASELINE_CANDIDATE_NOT_DISTINCT")
    row = {
        "run_id": run_id, "schema_version": str(record["schema_version"]),
        "repository": str(record["repository"]), "branch": str(record["branch"]),
        "candidate_commit": candidate, "candidate_tree": _text(record["candidate_tree"], SHA40, "QLI_TREE_INVALID"),
        "baseline_commit": baseline, "workspace_identity": _text(record["workspace_identity"], SHA64, "QLI_WORKSPACE_INVALID"),
        "runtime_identity": _text(record["runtime_identity"], SHA64, "QLI_RUNTIME_INVALID"),
        "target_identity": _text(record["target_identity"], SHA64, "QLI_TARGET_INVALID"),
        "policy_digest": _text(record["policy_digest"], SHA64, "QLI_POLICY_INVALID"),
        "policy_revision": str(record["policy_revision"]), "authority_epoch": str(record["authority_epoch"]),
        "delegation_revision": str(record["delegation_revision"]),
        "principal_identity": _text(record["principal_identity"], IDENTITY, "QLI_PRINCIPAL_INVALID"),
        "session_identity": _text(record["session_identity"], IDENTITY, "QLI_SESSION_INVALID"),
        "grant_identity": _text(record["grant_identity"], IDENTITY, "QLI_GRANT_INVALID"),
        "capability": _text(record["capability"], IDENTITY, "QLI_CAPABILITY_INVALID"),
        "purpose": _text(record["purpose"], IDENTITY, "QLI_PURPOSE_INVALID"),
        "artifact_identity": _text(record["artifact_identity"], IDENTITY, "QLI_ARTIFACT_IDENTITY_INVALID"),
        "artifact_digest": _text(record["artifact_digest"], SHA64, "QLI_ARTIFACT_DIGEST_INVALID"),
        "resource_scope_json": _json(record["resource_scope"], "QLI_RESOURCE_SCOPE_INVALID"),
        "trusted_key_pins_json": _json(record["trusted_key_pins"], "QLI_TRUSTED_PINS_INVALID"),
        "expires_at": str(record["expires_at"]),
        "operation_id": _text(record["operation_id"], OPERATION_ID, "QLI_OPERATION_INVALID"),
        "revocation_state": str(record["revocation_state"]),
        "resource_reservation_json": _json(
            record.get("resource_reservation", {
                "state": "policy_bound", "scope": record["resource_scope"],
                "scope_digest": _digest(record["resource_scope"]),
                "observation": "deferred_until_qualification",
            }),
            "QLI_RESOURCE_RESERVATION_INVALID"),
        "stage_identity": _text(record["stage_identity"], IDENTITY, "QLI_STAGE_INVALID"),
        "attempt_identity": _text(record["attempt_identity"], IDENTITY, "QLI_ATTEMPT_INVALID"),
        "state": "created", "started_at": _now(), "updated_at": _now(),
    }
    tx.execute(
        """INSERT INTO qli_qualification_runs(
            run_id,schema_version,repository,branch,candidate_commit,candidate_tree,
            baseline_commit,workspace_identity,runtime_identity,target_identity,policy_digest,
            policy_revision,authority_epoch,delegation_revision,principal_identity,session_identity,grant_identity,
            capability,purpose,artifact_identity,artifact_digest,resource_scope_json,trusted_key_pins_json,
            expires_at,operation_id,revocation_state,resource_reservation_json,stage_identity,attempt_identity,
            state,started_at,updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        tuple(row[key] for key in (
            "run_id", "schema_version", "repository", "branch", "candidate_commit", "candidate_tree",
            "baseline_commit", "workspace_identity", "runtime_identity", "target_identity", "policy_digest",
            "policy_revision", "authority_epoch", "delegation_revision", "principal_identity",
            "session_identity", "grant_identity", "capability", "purpose", "artifact_identity", "artifact_digest",
            "resource_scope_json", "trusted_key_pins_json", "expires_at", "operation_id", "revocation_state",
            "resource_reservation_json", "stage_identity", "attempt_identity", "state", "started_at", "updated_at")),
    )
    return {**row, "execution_authorization": False, "production_access": False, "sanitized": True}


def create_run(conn, record: Mapping[str, Any]) -> dict[str, Any]:
    with begin_immediate(conn) as tx:
        return _insert_run(tx, record)


def create_run_in_transaction(tx, record: Mapping[str, Any]) -> dict[str, Any]:
    """Create the run in the caller's existing admission transaction."""
    return _insert_run(tx, record)


def read_run(conn, run_id: str) -> dict[str, Any] | None:
    safe = _text(run_id, RUN_ID, "QLI_RUN_ID_INVALID")
    row = conn.execute("SELECT * FROM qli_qualification_runs WHERE run_id=?", (safe,)).fetchone()
    if row is None:
        return None
    value = dict(row)
    value["resource_scope"] = json.loads(value.pop("resource_scope_json") or "{}")
    value["trusted_key_pins"] = json.loads(value.pop("trusted_key_pins_json") or "{}")
    value["resource_reservation"] = json.loads(value.pop("resource_reservation_json") or "{}")
    value["cleanup_disposition"] = json.loads(value.pop("cleanup_disposition_json") or "{}")
    value["terminal_history"] = json.loads(value.pop("terminal_history_json") or "[]")
    value["execution_authorization"] = False
    value["production_access"] = False
    value["sanitized"] = True
    return value


def _start_stage(tx, *, run_id: str, stage: str, attempt: str, operation: str, binding_digest: str) -> dict[str, Any]:
    safe_run = _text(run_id, RUN_ID, "QLI_RUN_ID_INVALID")
    stage = _stage(stage)
    _text(attempt, IDENTITY, "QLI_ATTEMPT_INVALID")
    _text(operation, OPERATION_ID, "QLI_OPERATION_INVALID")
    _text(binding_digest, SHA64, "QLI_BINDING_DIGEST_INVALID")
    now = _now()
    run = tx.execute("SELECT state,terminal_status FROM qli_qualification_runs WHERE run_id=?", (safe_run,)).fetchone()
    if (run is None or run["terminal_status"] in {"complete", "failed"}
            or run["state"] == "recovery-required"):
        raise QliRunStateError("QLI_RUN_NOT_RESUMABLE")
    active = tx.execute(
        "SELECT stage_identity FROM qli_stage_attempts "
        "WHERE run_id=? AND state IN ('started','uncertain') LIMIT 1",
        (safe_run,),
    ).fetchone()
    if active is not None:
        raise QliRunStateError("QLI_STAGE_EFFECT_UNCERTAIN")
    prior = tx.execute(
        "SELECT state FROM qli_stage_attempts WHERE run_id=? AND stage_identity=? ORDER BY started_at DESC LIMIT 1",
        (safe_run, str(stage))).fetchone()
    if prior is not None and prior["state"] in {"started", "uncertain", "observed", "reconciled"}:
        raise QliRunStateError("QLI_STAGE_EFFECT_UNCERTAIN" if prior["state"] in {"started", "uncertain"}
                               else "QLI_STAGE_ALREADY_OBSERVED")
    tx.execute(
        "INSERT INTO qli_stage_attempts(run_id,stage_identity,attempt_identity,operation_identity,state,binding_digest,started_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
        (safe_run, str(stage), str(attempt), str(operation), "started", str(binding_digest), now, now),
    )
    tx.execute("UPDATE qli_qualification_runs SET state='running',stage_identity=?,attempt_identity=?,updated_at=? WHERE run_id=? AND state IN ('created','running','blocked')",
               (str(stage), str(attempt), now, safe_run))
    return {"run_id": safe_run, "stage_identity": str(stage), "attempt_identity": str(attempt),
            "operation_identity": str(operation), "state": "started", "binding_digest": str(binding_digest),
            "execution_authorization": False, "production_access": False, "sanitized": True}


def start_stage(conn, *, run_id: str, stage: str, attempt: str, operation: str, binding_digest: str) -> dict[str, Any]:
    with begin_immediate(conn) as tx:
        return _start_stage(tx, run_id=run_id, stage=stage, attempt=attempt,
                            operation=operation, binding_digest=binding_digest)


def start_stage_in_transaction(tx, *, run_id: str, stage: str, attempt: str,
                               operation: str, binding_digest: str) -> dict[str, Any]:
    return _start_stage(tx, run_id=run_id, stage=stage, attempt=attempt,
                        operation=operation, binding_digest=binding_digest)


def _observe_stage(tx, *, run_id: str, stage: str, attempt: str,
                   observation_digest: str, evidence_digest: str | None = None) -> dict[str, Any]:
    safe_run = _text(run_id, RUN_ID, "QLI_RUN_ID_INVALID")
    stage = _stage(stage)
    observation_digest = _text(observation_digest, SHA64, "QLI_OBSERVATION_DIGEST_INVALID")
    if evidence_digest is not None:
        _text(evidence_digest, SHA64, "QLI_EVIDENCE_DIGEST_INVALID")
    now = _now()
    row = tx.execute("SELECT * FROM qli_stage_attempts WHERE run_id=? AND stage_identity=? AND attempt_identity=?",
                     (safe_run, str(stage), str(attempt))).fetchone()
    if row is None or row["state"] != "started":
        raise QliRunStateError("QLI_STAGE_NOT_STARTED")
    tx.execute("UPDATE qli_stage_attempts SET state='observed',observation_digest=?,evidence_digest=?,terminal_at=?,updated_at=? WHERE run_id=? AND stage_identity=? AND attempt_identity=?",
               (observation_digest, evidence_digest, now, now, safe_run, str(stage), str(attempt)))
    tx.execute("UPDATE qli_qualification_runs SET updated_at=? WHERE run_id=?", (now, safe_run))
    return {"run_id": safe_run, "stage_identity": str(stage), "attempt_identity": str(attempt),
            "state": "observed", "observation_digest": observation_digest,
            "evidence_digest": evidence_digest, "execution_authorization": False,
            "production_access": False, "sanitized": True}


def observe_stage(conn, *, run_id: str, stage: str, attempt: str,
                  observation_digest: str, evidence_digest: str | None = None) -> dict[str, Any]:
    with begin_immediate(conn) as tx:
        return _observe_stage(tx, run_id=run_id, stage=stage, attempt=attempt,
                              observation_digest=observation_digest, evidence_digest=evidence_digest)


def observe_stage_in_transaction(tx, *, run_id: str, stage: str, attempt: str,
                                 observation_digest: str, evidence_digest: str | None = None) -> dict[str, Any]:
    return _observe_stage(tx, run_id=run_id, stage=stage, attempt=attempt,
                          observation_digest=observation_digest, evidence_digest=evidence_digest)


def record_resource_observation(conn, *, run_id: str, case_id: str,
                                observation: Mapping[str, Any]) -> dict[str, Any]:
    """Persist one exact Enhanced resource readback for a durable QL-I run."""
    safe_run = _text(run_id, RUN_ID, "QLI_RUN_ID_INVALID")
    case = _text(case_id, IDENTITY, "QLI_RESOURCE_CASE_INVALID")
    if not isinstance(observation, Mapping):
        raise QliRunStateError("QLI_RESOURCE_OBSERVATION_INVALID")
    observation = dict(observation)
    if (not re.fullmatch(r"[a-f0-9]{64}", str(observation.get("scope_identity") or ""))
            or observation.get("population_drained") is not True
            or not str(observation.get("schema_version") or "").startswith("pocketlab-lite.p4-case-resources/")):
        raise QliRunStateError("QLI_RESOURCE_OBSERVATION_INVALID")
    observation_json = _json(observation, "QLI_RESOURCE_OBSERVATION_INVALID")
    if len(observation_json.encode("utf-8")) > 256 * 1024:
        raise QliRunStateError("QLI_RESOURCE_OBSERVATION_LIMIT")
    observation_digest = hashlib.sha256(observation_json.encode("utf-8")).hexdigest()
    with begin_immediate(conn) as tx:
        row = tx.execute(
            "SELECT resource_scope_json,resource_reservation_json FROM qli_qualification_runs WHERE run_id=?",
            (safe_run,),
        ).fetchone()
        if row is None:
            raise QliRunStateError("QLI_RUN_NOT_FOUND")
        scope = json.loads(row["resource_scope_json"] or "{}")
        reservation = json.loads(row["resource_reservation_json"] or "{}")
        if not isinstance(scope, Mapping) or not isinstance(reservation, dict):
            raise QliRunStateError("QLI_RESOURCE_RESERVATION_INVALID")
        if reservation.get("scope_digest") != _digest(scope):
            raise QliRunStateError("QLI_RESOURCE_SCOPE_CHANGED")
        observations = reservation.get("observations", {})
        if not isinstance(observations, dict):
            raise QliRunStateError("QLI_RESOURCE_RESERVATION_INVALID")
        entry = {"case_id": case, "scope_identity": observation["scope_identity"],
                 "observation_digest": observation_digest, "observation": observation}
        prior = observations.get(case)
        if prior is not None and prior != entry:
            raise QliRunStateError("QLI_RESOURCE_OBSERVATION_CHANGED")
        observations[case] = entry
        updated = {**reservation, "state": "observed", "observation": "enhanced_p4_readback",
                   "observations": observations}
        tx.execute(
            "UPDATE qli_qualification_runs SET resource_reservation_json=?,updated_at=? WHERE run_id=?",
            (_json(updated, "QLI_RESOURCE_RESERVATION_INVALID"), _now(), safe_run),
        )
    return {"run_id": safe_run, "case_id": case, "state": "observed",
            "observation_digest": observation_digest, "execution_authorization": False,
            "production_access": False, "sanitized": True}


def terminal(conn, *, run_id: str, status: str, reason: str,
             cleanup: Mapping[str, Any]) -> dict[str, Any]:
    safe_run = _text(run_id, RUN_ID, "QLI_RUN_ID_INVALID")
    if status not in {"complete", "blocked", "failed", "recovery-required"}:
        raise QliRunStateError("QLI_TERMINAL_STATUS_INVALID")
    now = _now()
    with begin_immediate(conn) as tx:
        row = tx.execute(
            "SELECT state,terminal_status,terminal_reason,cleanup_disposition_json,terminal_history_json "
            "FROM qli_qualification_runs WHERE run_id=?", (safe_run,)).fetchone()
        if row is None:
            raise QliRunStateError("QLI_RUN_NOT_FOUND")
        reason = str(reason)[:160]
        cleanup_json = _json(cleanup, "QLI_CLEANUP_INVALID")
        history = json.loads(row["terminal_history_json"] or "[]")
        if not isinstance(history, list):
            raise QliRunStateError("QLI_TERMINAL_HISTORY_INVALID")

        active = tx.execute(
            "SELECT 1 FROM qli_stage_attempts WHERE run_id=? "
            "AND state IN ('started','uncertain') LIMIT 1",
            (safe_run,),
        ).fetchone()
        if active is not None and status in {"complete", "blocked", "failed"}:
            raise QliRunStateError("QLI_STAGE_EFFECT_UNCERTAIN")

        if row["terminal_status"] is not None:
            resumable = row["terminal_status"] in {"blocked", "recovery-required"} and status == "complete"
            same = (row["terminal_status"] == status and row["terminal_reason"] == reason
                    and row["cleanup_disposition_json"] == cleanup_json)
            if not resumable and not same:
                raise QliRunStateError("QLI_TERMINAL_DISPOSITION_CHANGED")
            if same:
                return {"run_id": safe_run, "status": status, "reason": reason,
                        "cleanup": dict(cleanup), "execution_authorization": False,
                        "production_access": False, "sanitized": True}
            history.append({"status": row["terminal_status"], "reason": row["terminal_reason"],
                            "resolved_at": now})

        if status == "complete":
            latest = {}
            for item in tx.execute("SELECT stage_identity,state FROM qli_stage_attempts WHERE run_id=? ORDER BY started_at ASC",
                                   (safe_run,)):
                latest[item["stage_identity"]] = item["state"]
            if set(latest) != REQUIRED_STAGES or any(state != "observed" for state in latest.values()):
                raise QliRunStateError("QLI_TERMINAL_INCOMPLETE")

        tx.execute("UPDATE qli_qualification_runs SET state=?,terminal_status=?,terminal_reason=?,terminal_at=?,cleanup_disposition_json=?,terminal_history_json=?,updated_at=? WHERE run_id=?",
                   (status, status, reason, now, cleanup_json,
                    _json(history, "QLI_TERMINAL_HISTORY_INVALID"), now, safe_run))
    return {"run_id": safe_run, "status": status, "reason": reason,
            "cleanup": dict(cleanup), "execution_authorization": False,
            "production_access": False, "sanitized": True}
