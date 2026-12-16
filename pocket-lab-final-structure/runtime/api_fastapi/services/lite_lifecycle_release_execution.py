"""Exact, one-shot release preparation through the existing release worker.

This authority does not permit code execution or cutover. A separately signed
native promotion AND recovery authorization must bind the prepared handoff.
Only the disposable qualification lane can prepare executable candidates.
"""
from __future__ import annotations

from datetime import timedelta
import json
import os
from pathlib import Path
import sqlite3
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field
from ..db.connection import connection, read_connection, begin_immediate, database_path
from . import lite_lifecycle_authority as authority, lite_infrastructure_automation as automation
from . import lite_release_trust_configuration as trust_config, lite_policy_opa as opa
from .lite_lifecycle_contract import canonical_bytes, digest, registry_revision, execution_capability_binding

ACTION = "lifecycle.release.prepare"
CLAIM = "lifecycle.release.claim"
EXECUTOR = "release-reconciler"


class ReleasePreparationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=0)
    metadata_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirm: Literal[True]


class ReleasePreparationRevoke(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=0)
    grant_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    confirm: Literal[True]


def gate():
    if os.environ.get("POCKETLAB_RELEASE_COORDINATED_EXECUTION") != "1":
        return False
    try:
        from . import qualification_context as q, release_runtime
        if not q.enabled() or not os.environ.get("POCKETLAB_STATE_DIR"):
            return False
        from urllib.parse import urlsplit
        endpoint = urlsplit(opa.OPA_BASE_URL)
        if (os.environ.get("POCKETLAB_OPA_URL", "").rstrip("/") != opa.OPA_BASE_URL
                or endpoint.scheme != "http" or endpoint.hostname != "127.0.0.1"
                or endpoint.port is None or endpoint.port == 8181
                or not 1024 <= endpoint.port <= 65535
                or endpoint.username or endpoint.password or endpoint.path or endpoint.query or endpoint.fragment):
            return False
        root = q.root()
        state = Path(os.environ["POCKETLAB_STATE_DIR"])
        paths = release_runtime.release_paths()
        current = paths["current_link"]
        for path in (state, database_path(), paths["staging_root"], paths["releases_dir"], current.parent):
            if q._resolved_without_symlink_escape(path, root) == root:
                return False
        if current.exists():
            current.resolve(strict=True).relative_to(paths["releases_dir"])
        return True
    except Exception:
        return False


def state_root():
    if not gate():
        raise PermissionError("coordinated_qualification_required")
    return Path(os.environ["POCKETLAB_STATE_DIR"]).resolve(strict=True)


def _execution_table_available(conn) -> bool:
    """Return whether the candidate execution schema is installed.

    Release review can run against an older, read-only baseline while the
    candidate migration is still a cutover prerequisite.  The absence of the
    table therefore means "no pending execution grant" for the review path;
    every actual grant/current/terminal path still fails closed below.
    """
    try:
        return bool(conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='lite_lifecycle_release_execution'"
        ).fetchone())
    except sqlite3.OperationalError:
        return False


def _receipt(conn):
    row = conn.execute("SELECT review_json FROM lite_release_trust_observation WHERE singleton_id=1 AND state='historical_evidence'").fetchone()
    return json.loads(row["review_json"]) if row else {}


def _scope(receipt, baseline):
    from .lite_policy_candidate_differential import supported_differential
    if (receipt.get("source_package", {}).get("state") != "verified_for_review"
            or receipt.get("provenance") != "verified" or receipt.get("authenticity") != "verified"
            or receipt.get("integrity") != "verified" or receipt.get("schema_range_matches") is not True
            or receipt.get("registry_revision") != registry_revision()
            or receipt.get("capability_review", {}).get("total") != 0
            or receipt.get("migration_review", {}).get("state") not in {"unchanged","review_required"}
            or receipt.get("migration_review", {}).get("applied_ledger", {}).get("state") != "ledger_matches"
            or receipt.get("coordinated_preflight", {}).get("state") != "isolated_preflight_checked"
            or receipt.get("coordinated_preflight", {}).get("migration_execution", {}).get("state") != "synthetic_schema_rehearsed"):
        raise PermissionError("coordinated_candidate_unproved")
    policy = receipt.get("policy_review", {})
    observation = receipt.get("policy_runtime_observation", {})
    if (observation.get("state") != "modules_match" or observation.get("manifest_data_identity") != "registered_roots_match"
            or observation.get("data_identity") != "registered_template_matches"
            or not (policy.get("state") == "source_unchanged" or supported_differential(policy.get("differential", {})))):
        raise PermissionError("coordinated_policy_unproved")
    import re
    hashes = {"metadata_sha256": receipt["metadata_sha256"], "source_sha256": receipt["source_package"]["sha256"],
              "frontend_sha256": receipt["artifact_sha256"], "policy_sha256": receipt["policy_sha256"],
              "migration_sha256": receipt["migration_inventory_sha256"]}
    if (any(not isinstance(v,str) or not re.fullmatch(r"[a-f0-9]{64}", v) for v in hashes.values())
            or not isinstance(baseline,str) or not re.fullmatch(r"[a-f0-9]{40}", baseline)
            or not re.fullmatch(r"[a-f0-9]{40}", receipt["source_commit"])):
        raise ValueError("coordinated_identity_unproved")
    current_schema = receipt.get("current_schema")
    target_schema = receipt["migration_review"].get("target_schema")
    if (type(current_schema) is not int or type(target_schema) is not int
            or not 1 <= current_schema <= target_schema <= 512
            or (receipt["migration_review"]["state"] == "unchanged" and current_schema != target_schema)
            or (receipt["migration_review"]["state"] == "review_required" and current_schema >= target_schema)):
        raise PermissionError("coordinated_schema_binding_invalid")
    return {**hashes, **execution_capability_binding(ACTION), "source_commit": receipt["source_commit"], "baseline_commit": baseline,
            "release_tag": receipt["release_tag"], "current_schema": receipt["current_schema"],
            "target_schema": receipt["migration_review"]["target_schema"],
            "policy_baseline": observation["observed_revision"], "purpose": EXECUTOR}


def binding_fields(conn, payload):
    if not gate() or not authority._trust(conn) or authority._prefs(conn)["profile"] != "recommended":
        raise PermissionError("coordinated_qualification_required")
    ws = authority._workspace(conn)
    if ws["boundary_revision"] != payload.expected_revision:
        raise ValueError("boundary_revision_changed")
    receipt = _receipt(conn)
    if receipt.get("metadata_sha256") != payload.metadata_sha256:
        raise ValueError("candidate_changed")
    row = conn.execute("SELECT installed_source_commit FROM release_runtime_projection WHERE owner='release'").fetchone()
    if not row:
        raise ValueError("coordinated_identity_unproved")
    scope = _scope(receipt, row["installed_source_commit"])
    if scope["policy_baseline"] != authority._policy(conn):
        raise ValueError("policy_revision_changed")
    return scope


def preview(context, payload):
    with read_connection() as conn:
        _, binding, fingerprint = authority._change(conn, context, ACTION, payload)
    return {"purpose":"lifecycle:" + fingerprint, "scope":binding["release_preparation"],
            "confirmation_required":True, "qualification_only":True,
            "cutover_authorized":False}


def admit(context, payload):
    authorized = authority._authorize(context, ACTION, payload)
    if authorized[3].get("reason_code") != "lifecycle_release_preparation_allowed":
        raise PermissionError("release_preparation_denied")
    from .lite_lifecycle_policy_execution import prove_loaded
    if not prove_loaded(authorized[1]["policy_revision"]):
        raise PermissionError("loaded_policy_identity_unproved")
    with connection() as conn:
        with begin_immediate(conn) as tx:
            owner, binding, decision = authority._consume(tx, context, ACTION, payload, authorized)
            now = authority._trusted_now(tx)
            if now is None:
                raise PermissionError("trusted_time_unavailable")
            stamp = now.isoformat()
            # Retire expired pre-cutover records without reviving authority.
            tx.execute("UPDATE lite_lifecycle_release_execution SET state='failed',reason_code='grant_expired',updated_at=? WHERE state IN ('pending','claimed','prepared') AND expires_at<=?", (stamp,stamp))
            if tx.execute("SELECT 1 FROM lite_lifecycle_release_execution WHERE state IN ('pending','claimed','prepared','cutover_claimed') LIMIT 1").fetchone():
                raise ValueError("coordinated_operation_in_progress")
            grant = uuid.uuid4().hex
            tx.execute("""INSERT INTO lite_lifecycle_release_execution(grant_id,owner_id,metadata_sha256,executor_principal,
                binding_json,binding_sha256,decision_id,issued_at,expires_at,state,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,'pending',?)""",
                (grant,owner,payload.metadata_sha256,EXECUTOR,canonical_bytes(binding).decode("ascii"),
                 digest(binding),decision["decision_id"],stamp,(now+timedelta(minutes=10)).isoformat(),stamp))
            rev = authority._advance(tx,authority._workspace(tx))
            authority._audit(tx,owner,"release_preparation_admitted",rev,decision_id=decision["decision_id"],grant_id=grant)
            return {"grant_id":grant,"state":"pending","revision":rev,"cutover_authorized":False}


def admit_machine(context, payload):
    """Separate direct-loopback synthetic authority; never an Owner step-up."""
    from . import lite_lifecycle_release_machine as machine, lite_harness as harness, lite_qli_run_state as qli_state
    # Allocate the opaque one-shot identity before policy admission so the
    # persisted OPA decision, grant row and QL-I run record share one value.
    grant = uuid.uuid4().hex
    harness.enforce_capability(context, action_id=ACTION,
        target_type="lifecycle_release_preparation", target_id="local_workspace")
    with read_connection() as conn:
        scope = binding_fields(conn, payload)
        binding, session_expiry = machine.binding_for(conn, context, payload, scope,
                                                      grant_identity=grant)
    fingerprint = digest(binding)
    decision = opa.evaluate_authorization(auth_context=context, action_id=ACTION,
        target_type="lifecycle_release_preparation", target_id="local_workspace",
        target_revision=fingerprint, target={"change_digest":fingerprint, "contract_version":1,
            "purpose":EXECUTOR,"execution_enabled":True,"authority_type":"qualification_machine",
            "approved_policy_digest":binding["machine"]["policy_digest"],
            "qli_binding":binding["qli_binding"],
            "grant_identity":binding["qli_binding"]["grant_identity"],
            "machine_binding":binding["machine"], "production_access":False},
        request_context={"confirmation_present":True})
    if (not decision.get("allow") or decision.get("reason_code")!="lifecycle_release_machine_preparation_allowed"
            or decision.get("policy_revision")!=binding["policy_revision"]
            or decision.get("continuation_approval_id") or decision.get("continuation_exception_id")):
        raise PermissionError("qualification_machine_preparation_denied")
    from .lite_lifecycle_policy_execution import prove_loaded
    if not prove_loaded(binding["policy_revision"]):
        raise PermissionError("loaded_policy_identity_unproved")
    with connection() as conn:
        with begin_immediate(conn) as tx:
            current_scope = binding_fields(tx, payload)
            again, expires = machine.binding_for(tx, context, payload, current_scope,
                                                grant_identity=grant)
            if again != binding or expires != session_expiry:
                raise PermissionError("qualification_machine_binding_changed")
            principal = binding["machine"]["principal_id"]
            evidence = tx.execute("""SELECT actor_type,actor_id,action_id,target_revision,allow,policy_revision
                FROM policy_decisions WHERE decision_id=?""",(decision["decision_id"],)).fetchone()
            if (not evidence or evidence["actor_type"]!="synthetic_machine"
                    or evidence["actor_id"]!=principal or evidence["action_id"]!=ACTION
                    or evidence["target_revision"]!=fingerprint or not evidence["allow"]
                    or evidence["policy_revision"]!=binding["policy_revision"]):
                raise PermissionError("policy_decision_binding_changed")
            now = authority._trusted_now(tx)
            if now is None:
                raise PermissionError("trusted_time_unavailable")
            stamp = now.isoformat()
            tx.execute("UPDATE lite_lifecycle_release_execution SET state='failed',reason_code='grant_expired',updated_at=? WHERE state IN ('pending','claimed','prepared') AND expires_at<=?", (stamp,stamp))
            if tx.execute("SELECT 1 FROM lite_lifecycle_release_execution WHERE state IN ('pending','claimed','prepared','cutover_claimed') LIMIT 1").fetchone():
                raise ValueError("coordinated_operation_in_progress")
            # Single operation per bootstrap principal, even after a terminal.
            if tx.execute("SELECT 1 FROM lite_lifecycle_release_execution WHERE owner_id=? LIMIT 1",(principal,)).fetchone():
                raise PermissionError("qualification_machine_grant_replayed")
            qli = binding["qli_binding"]
            qli_record = {
                "run_id": qli["qualification_run_id"],
                "schema_version": "pocketlab-lite.qli-run-state/v1",
                "repository": qli["repository"], "branch": qli["branch"],
                "candidate_commit": qli["candidate_commit"], "candidate_tree": qli["candidate_tree"],
                "baseline_commit": qli["baseline_commit"],
                "workspace_identity": qli["workspace_identity"],
                "runtime_identity": qli["runtime_identity"],
                "target_identity": qli["target_identity"],
                "policy_digest": qli["policy_digest"],
                "policy_revision": qli["policy_revision"],
                "authority_epoch": qli["authority_epoch"],
                "delegation_revision": qli["delegation_revision"],
                "principal_identity": qli["principal_identity"],
                "session_identity": qli["session_identity"],
                "grant_identity": grant,
                "capability": qli["capability"], "purpose": qli["purpose"],
                "artifact_identity": qli["artifact_identity"],
                "artifact_digest": qli["artifact_digest"],
                "resource_scope": qli["resource_scope"],
                "resource_reservation": {
                    "state": "policy_bound", "scope": qli["resource_scope"],
                    "scope_digest": digest(qli["resource_scope"]),
                    "observation": "deferred_until_qualification",
                },
                "trusted_key_pins": qli["trusted_key_pins"],
                "expires_at": qli["expires_at"], "operation_id": qli["operation_id"],
                "revocation_state": qli["revocation_state"],
                "stage_identity": "authority",
                "attempt_identity": qli["operation_id"],
            }
            qli_state.create_run_in_transaction(tx, qli_record)
            tx.execute("""INSERT INTO lite_lifecycle_release_execution(grant_id,owner_id,metadata_sha256,executor_principal,
                binding_json,binding_sha256,decision_id,issued_at,expires_at,state,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,'pending',?)""",
                (grant,principal,payload.metadata_sha256,EXECUTOR,canonical_bytes(binding).decode("ascii"),
                 fingerprint,decision["decision_id"],stamp,machine.expires_at(now,expires),stamp))
            rev = authority._advance(tx,authority._workspace(tx))
            authority._audit(tx,principal,"release_machine_preparation_admitted",rev,
                             decision_id=decision["decision_id"],grant_id=grant)
            qli_state.start_stage_in_transaction(
                tx, run_id=qli["qualification_run_id"], stage="authority",
                attempt=qli["operation_id"], operation=qli["operation_id"],
                binding_digest=fingerprint)
            qli_state.observe_stage_in_transaction(
                tx, run_id=qli["qualification_run_id"], stage="authority",
                attempt=qli["operation_id"],
                observation_digest=digest({"grant_id": grant, "decision_id": decision["decision_id"],
                                           "binding_digest": fingerprint}))
            return {"grant_id":grant,"state":"pending","revision":rev,
                    "authority_type":"qualification_machine","cutover_authorized":False}


def revoke(context,payload):
    with connection() as conn:
        with begin_immediate(conn) as tx:
            owner,_,_ = authority._owner(tx,context)
            ws = authority._workspace(tx)
            if ws["boundary_revision"] != payload.expected_revision:
                raise ValueError("boundary_revision_changed")
            row = tx.execute("SELECT state FROM lite_lifecycle_release_execution WHERE grant_id=? AND revoked_at IS NULL", (payload.grant_id,)).fetchone()
            if not row or row["state"] not in {"pending","claimed","prepared","cutover_claimed"}:
                raise ValueError("grant_not_current")
            # Revoking a consumed cutover grant is not cancellation. The
            # controller must reconcile the in-flight transaction.
            tx.execute("""UPDATE lite_lifecycle_release_execution SET revoked_at=?,updated_at=?,
                state=CASE WHEN state='cutover_claimed' THEN state ELSE 'revoked' END WHERE grant_id=?""",
                (authority._iso(),authority._iso(),payload.grant_id))
            rev = authority._advance(tx,ws)
            authority._audit(tx,owner,"release_preparation_revoked",rev,grant_id=payload.grant_id)
            return {"revision":rev,"state":"revoked","cutover_cancellation_guaranteed":False}


def _lease_dict(lease):
    return {"generation":lease.generation,"worker_generation":lease.worker_generation,"command_id":lease.command_id}


def _generation_fence_is_current(row, binding, workspace, *, allow=False):
    """Recognize only the epoch change performed by the target clone.

    A live cutover deliberately advances the workspace authority epoch while
    cloning the target database so inherited grants cannot cross generations.
    The already-claimed cutover is the sole exception: it must remain
    terminally observable until ``finish_cutover`` commits it.  The migration
    marks that row explicitly, and the completion path opts into this narrow
    check.  Ordinary callers continue to require an exact epoch match.
    """
    if not allow:
        return False
    try:
        return (
            row["state"] == "cutover_claimed"
            and row["reason_code"] == "generation_authority_fenced"
            and int(workspace["authority_epoch"]) == int(binding["authority_epoch"]) + 1
        )
    except (KeyError, TypeError, ValueError):
        return False


def current(conn,grant_id,*,lease=None,states=("pending","claimed","prepared"),
            allow_generation_fence=False):
    if not _execution_table_available(conn):
        raise PermissionError("release_preparation_schema_unavailable")
    row = conn.execute("SELECT * FROM lite_lifecycle_release_execution WHERE grant_id=?", (grant_id,)).fetchone()
    if not row or row["state"] not in states or row["revoked_at"] or not gate():
        raise PermissionError("release_preparation_not_current")
    binding = json.loads(row["binding_json"])
    scope = binding["release_preparation"]
    ws = authority._workspace(conn)
    prefs = authority._prefs(conn)
    if binding.get("authority_type") == "qualification_machine":
        from . import lite_lifecycle_release_machine as machine
        subject_current = machine.current(conn, row, binding, scope, release_lease=lease)
    elif "authority_type" not in binding:
        versions = automation._owner_versions(conn,row["owner_id"])
        subject_current = bool(versions and list(versions) == binding["versions"])
    else:
        subject_current = False
    enterprise = conn.execute("SELECT enabled FROM enterprise_configuration WHERE configuration_id=1").fetchone()
    release = conn.execute("SELECT installed_source_commit FROM release_runtime_projection WHERE owner='release'").fetchone()
    if (digest(binding) != row["binding_sha256"] or row["executor_principal"] != EXECUTOR
            or not subject_current or bool(enterprise and enterprise["enabled"])
            or ws["workspace_id"] != binding["workspace"]
            or (ws["authority_epoch"] != binding["authority_epoch"]
                and not _generation_fence_is_current(
                    row, binding, ws, allow=allow_generation_fence))
            or prefs["profile"] != "recommended" or prefs["revision"] != binding["profile_revision"]
            or authority._trust(conn, release_lease=lease) != binding["trust"]
            or not trust_config.future(row["expires_at"],authority._trusted_now(conn))
            or registry_revision() != binding["registry_revision"] or authority._policy(conn) != binding["policy_revision"]
            or not release or _scope(_receipt(conn),release["installed_source_commit"]) != scope):
        raise PermissionError("release_preparation_binding_changed")
    if lease and row["state"] != "pending" and (row["command_id"],row["lease_generation"],row["worker_generation"]) != (
            lease["command_id"],lease["generation"],lease["worker_generation"]):
        raise PermissionError("release_preparation_lease_changed")
    return dict(row), scope


def claim(lease):
    """The sole claim caller is the existing release worker, never HTTP."""
    from . import release_runtime
    release_runtime._require_worker()
    if not gate():
        return None
    lease_doc = _lease_dict(lease)
    with read_connection() as conn:
        if not _execution_table_available(conn):
            return None
        found = conn.execute("SELECT grant_id FROM lite_lifecycle_release_execution WHERE state='pending' AND revoked_at IS NULL").fetchone()
        if not found:
            return None
        row,scope = current(conn,found["grant_id"],lease=lease_doc,states=("pending",))
    from .lite_lifecycle_policy_execution import prove_loaded
    if not prove_loaded(scope["policy_baseline"]):
        raise PermissionError("loaded_policy_identity_unproved")
    decision = opa.evaluate_authorization(auth_context={"actor":{"type":"service","identity_id":EXECUTOR},
        "session":{"authenticated":True,"auth_method":"internal_worker"}},
        action_id=CLAIM,target_type="lifecycle_release_preparation",target_id=row["grant_id"],
        target_revision=row["binding_sha256"],target={"change_digest":row["binding_sha256"],
            "contract_version":1,"purpose":EXECUTOR,"execution_enabled":True,"grant_current":True},
        request_context={"confirmation_present":True})
    if (not decision.get("allow") or decision.get("reason_code")!="lifecycle_release_claim_allowed"
            or decision.get("policy_revision")!=scope["policy_baseline"]
            or decision.get("continuation_approval_id") or decision.get("continuation_exception_id")):
        raise PermissionError("release_preparation_claim_denied")
    with connection() as conn:
        with begin_immediate(conn) as tx:
            again,latest = current(tx,row["grant_id"],lease=lease_doc,states=("pending",))
            if again["binding_sha256"]!=row["binding_sha256"] or latest!=scope:
                raise PermissionError("release_preparation_binding_changed")
            changed = tx.execute("""UPDATE lite_lifecycle_release_execution SET state='claimed',command_id=?,
                lease_generation=?,worker_generation=?,claim_decision_id=?,updated_at=? WHERE grant_id=? AND state='pending'""",
                (lease.command_id,lease.generation,lease.worker_generation,decision["decision_id"],authority._iso(),row["grant_id"]))
            if changed.rowcount!=1:
                raise PermissionError("release_preparation_replay")
            authority._audit(tx,row["owner_id"],"release_preparation_claimed",authority._workspace(tx)["boundary_revision"],
                decision_id=decision["decision_id"],grant_id=row["grant_id"])
    return {"grant_id":row["grant_id"],"lease":lease_doc}


def finish(tx, lease, observation):
    if not _execution_table_available(tx):
        return
    lease_doc = _lease_dict(lease)
    row = tx.execute("""SELECT * FROM lite_lifecycle_release_execution WHERE state='claimed'
        AND command_id=? AND lease_generation=? AND worker_generation=?""",
        (lease.command_id,lease.generation,lease.worker_generation)).fetchone()
    if not row:
        return
    handoff = (observation.get("receipt") or {}).get("coordinated_handoff") or {}
    try:
        again,scope = current(tx,row["grant_id"],lease=lease_doc,states=("claimed",))
        import re
        valid = (handoff.get("state")=="prepared" and handoff.get("grant_id")==row["grant_id"]
            and re.fullmatch(r"[a-f0-9]{64}",str(handoff.get("handoff_sha256") or "")) is not None)
    except Exception:
        valid = False
    tx.execute("UPDATE lite_lifecycle_release_execution SET state=?,handoff_sha256=?,reason_code=?,updated_at=? WHERE grant_id=?",
        ("prepared" if valid else "failed",handoff.get("handoff_sha256") if valid else None,
         "" if valid else "release_preparation_unproved",authority._iso(),row["grant_id"]))
    authority._audit(tx,row["owner_id"],"release_preparation_prepared" if valid else "release_preparation_failed",
        authority._workspace(tx)["boundary_revision"],grant_id=row["grant_id"])


def summary(conn):
    return [dict(row) for row in conn.execute("""SELECT grant_id,metadata_sha256,state,expires_at,
        revoked_at,reason_code,handoff_sha256 FROM lite_lifecycle_release_execution ORDER BY issued_at DESC LIMIT 20""")]


def handoff_directory(grant_id):
    import re
    from . import qualification_context as q
    if not isinstance(grant_id,str) or not re.fullmatch(r"[a-f0-9]{32}",grant_id):
        raise ValueError("invalid_release_grant")
    parent = state_root() / "backend-runtime" / "coordinated"
    q._resolved_without_symlink_escape(parent, q.root())
    return parent / grant_id


def _asset_limits():
    from .lite_release_trust_runtime import FILES, MAX_ARTIFACT, MAX_BYTES
    from .lite_release_package import SOURCE_ASSET, MAX_SOURCE_BYTES
    return {**{name: MAX_ARTIFACT if name == "dist.zip" else MAX_BYTES for name in FILES.values()},
            SOURCE_ASSET:MAX_SOURCE_BYTES,"pocketlab-lite-capabilities.json":MAX_BYTES,
            "pocketlab-lite-trust.dsse.json":MAX_BYTES,"pocketlab-lite-provenance.jsonl":2*1024*1024}


def _sync_directory(path):
    fd = os.open(path,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def prepare_handoff(candidate,receipt,preparation,*,deadline_ns):
    """Only the verification child can materialize a claimed, exact handoff."""
    import hashlib
    import shutil
    import tempfile
    import time
    from .lite_release_trust_runtime import _open_controlled
    if os.environ.get("POCKETLAB_PROCESS_ROLE") != "release-subprocess":
        raise PermissionError("release_child_required")
    grant_id = preparation["grant_id"]
    with read_connection() as conn:
        row,scope = current(conn,grant_id,lease=preparation["lease"],states=("claimed",))
        if _scope(receipt,scope["baseline_commit"]) != scope:
            raise PermissionError("fresh_release_scope_changed")
    final = handoff_directory(grant_id)
    final.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if final.parent.stat().st_mode & 0o077 or final.exists() or final.is_symlink():
        raise PermissionError("unsafe_or_existing_handoff")
    with tempfile.TemporaryDirectory(prefix=".prepare-",dir=final.parent) as tmp:
        stage = Path(tmp)/"handoff"
        stage.mkdir(mode=0o700)
        assets = []
        for name,limit in sorted(_asset_limits().items()):
            with _open_controlled(candidate,name,limit) as (src,info):
                if shutil.disk_usage(stage).free < info.st_size+32*1024*1024:
                    raise OSError("handoff_disk_pressure")
                sha = hashlib.sha256()
                total = 0
                with (stage/name).open("xb") as dst:
                    while chunk := src.read(1024*1024):
                        if time.monotonic_ns() >= deadline_ns:
                            raise ValueError("handoff_deadline")
                        total += len(chunk)
                        if total > limit:
                            raise ValueError("handoff_asset_limit")
                        sha.update(chunk)
                        dst.write(chunk)
                    dst.flush()
                    os.fsync(dst.fileno())
                if total != info.st_size:
                    raise ValueError("handoff_asset_changed")
                (stage/name).chmod(0o400)
                assets.append({"name":name,"size_bytes":total,"sha256":sha.hexdigest()})
        manifest = {"schema_version":1,"grant_id":grant_id,"binding_sha256":row["binding_sha256"],
                    "scope":scope,"assets":assets}
        _verify_asset_binding(manifest,receipt)
        with (stage/"handoff.json").open("xb") as out:
            out.write(canonical_bytes(manifest))
            out.flush()
            os.fsync(out.fileno())
        (stage/"handoff.json").chmod(0o400)
        _sync_directory(stage)
        with read_connection() as conn:
            again,latest = current(conn,grant_id,lease=preparation["lease"],states=("claimed",))
            if again["binding_sha256"] != row["binding_sha256"] or latest != scope:
                raise PermissionError("handoff_authority_changed")
        if final.exists() or final.is_symlink():
            raise PermissionError("handoff_already_exists")
        stage.rename(final)
        _sync_directory(final.parent)
    return {"state":"prepared","grant_id":grant_id,"handoff_sha256":digest(manifest)}


def _verify_asset_binding(manifest,receipt):
    from .lite_release_trust_runtime import FILES
    from .lite_release_package import SOURCE_ASSET
    expected = {name:receipt[key] for key,name in FILES.items()}
    expected[SOURCE_ASSET] = receipt["source_package"]["sha256"]
    assets = {row["name"]:row["sha256"] for row in manifest["assets"]}
    if len(assets)!=len(manifest["assets"]) or set(assets)!=set(_asset_limits()):
        raise ValueError("handoff_asset_set_changed")
    if any(assets.get(name)!=sha for name,sha in expected.items()):
        raise ValueError("handoff_signed_asset_changed")


def read_handoff(grant_id,expected_sha256):
    """External controller uses fixed directory and authenticates every asset."""
    from .lite_release_trust_runtime import _read
    from .lite_release_trust import strict_json
    directory = handoff_directory(grant_id)
    raw = _read(directory,"handoff.json",64*1024)
    doc = strict_json(raw)
    if digest(doc)!=expected_sha256 or doc.get("grant_id")!=grant_id or doc.get("schema_version")!=1:
        raise PermissionError("handoff_digest_changed")
    assets = doc.get("assets",[])
    limits = _asset_limits()
    if len(assets)!=len(limits) or {a["name"] for a in assets}!=set(limits):
        raise ValueError("handoff_asset_set_changed")
    for asset in assets:
        if _read(directory,asset["name"],limits[asset["name"]],hash_only=True)!=asset["sha256"]:
            raise PermissionError("handoff_asset_changed")
    return directory,doc


def fail_claim(tx,lease):
    finish(tx,lease,{})


def claim_cutover(grant_id,handoff_sha256,authorization_sha256):
    """External owner only, after independent promotion/recovery verification.

    A successful claim consumes the preparation grant; it is not a production
    execution permit. Qualification uses a distinct offline database copy.
    """
    import re
    if os.environ.get("POCKETLAB_PROCESS_ROLE") != "coordinated-promotion-controller":
        raise PermissionError("external_promotion_controller_required")
    if not re.fullmatch(r"[a-f0-9]{64}",authorization_sha256):
        raise ValueError("promotion_authorization_invalid")
    with connection() as conn:
        with begin_immediate(conn) as tx:
            row,scope = current(tx,grant_id,states=("prepared",))
            if row["handoff_sha256"] != handoff_sha256:
                raise PermissionError("handoff_binding_changed")
            # Persisted admission provenance is disjoint. Never synthesize a
            # human decision from a harness principal.
            binding = json.loads(row["binding_json"])
            actor_type = ("synthetic_machine" if binding.get("authority_type") == "qualification_machine"
                          else "human")
            for decision_id,action,actor_type,actor_id in (
                    (row["decision_id"],ACTION,actor_type,row["owner_id"]),
                    (row["claim_decision_id"],CLAIM,"service",EXECUTOR)):
                evidence = tx.execute("""SELECT actor_type,actor_id,action_id,target_revision,allow,policy_revision
                    FROM policy_decisions WHERE decision_id=?""",(decision_id,)).fetchone()
                if (not evidence or evidence["actor_type"]!=actor_type or evidence["actor_id"]!=actor_id
                        or evidence["action_id"]!=action or not evidence["allow"]
                        or evidence["policy_revision"]!=scope["policy_baseline"]
                        or evidence["target_revision"]!=row["binding_sha256"]):
                    raise PermissionError("promotion_decision_binding_changed")
            tx.execute("""UPDATE lite_lifecycle_release_execution SET state='cutover_claimed',
                cutover_authorization_sha256=?,updated_at=? WHERE grant_id=? AND state='prepared'""",
                (authorization_sha256,authority._iso(),grant_id))
            authority._audit(tx,row["owner_id"],"release_cutover_rehearsal_claimed",
                authority._workspace(tx)["boundary_revision"],grant_id=grant_id)
            return scope


def finish_cutover(grant_id,authorization_sha256,*,rehearsed,verified=False):
    if os.environ.get("POCKETLAB_PROCESS_ROLE") != "coordinated-promotion-controller" or not gate():
        raise PermissionError("external_promotion_controller_required")
    with connection() as conn:
        with begin_immediate(conn) as tx:
            row = tx.execute("SELECT * FROM lite_lifecycle_release_execution WHERE grant_id=?",(grant_id,)).fetchone()
            if not row or row["state"]!="cutover_claimed" or row["cutover_authorization_sha256"]!=authorization_sha256:
                raise PermissionError("cutover_claim_changed")
            # Recheck current authority in the same write transaction as
            # terminal disposition; a stale controller read cannot prove success.
            state = "failed"
            if rehearsed or verified:
                try:
                    current(tx, grant_id, states=("cutover_claimed",),
                            allow_generation_fence=True)
                except (PermissionError, ValueError, KeyError):
                    pass
                else:
                    state = "rehearsed" if rehearsed else "committed"
            tx.execute("UPDATE lite_lifecycle_release_execution SET state=?,updated_at=?,reason_code=? WHERE grant_id=?",
                (state,authority._iso(),"" if state in {"rehearsed", "committed"} else "coordinated_rehearsal_failed",grant_id))
            authority._audit(tx,row["owner_id"],"release_cutover_"+state,
                authority._workspace(tx)["boundary_revision"],grant_id=grant_id)
            return state
