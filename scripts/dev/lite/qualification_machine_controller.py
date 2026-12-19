#!/usr/bin/env python3
"""Machine-only continuation of the existing isolated runtime controller.

The independent host policy is required before effects. The controller owns
processes and the backend owns grants; this module never signs promotion or
recovery authorization. Independent review of the actual checkpoint is required
between prepare and activate. A started but unproved effect is never replayed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import urllib.request
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts.dev.lite import qualification_controller as controller
from scripts.dev.lite import harness
from dev_storage_r01_live_policy import load, readiness, require_complete_qli_policy
from dev_storage_fs import absolute_dir, require_private
from qualification_independent_authority import (SignerClient, request_document,
                                                  write_native_authorization)
from qualification_ql_i import binding_for

PROFILE = "runtime-qualifier"
PURPOSE = "lifecycle.release.prepare.qualification"


class Blocked(ValueError):
    pass


def deny(code):
    raise Blocked(code)


def checked(run):
    qli_run_id = str(run.get("qli_run_id") or _qli_run_id(run))
    previous = {name: os.environ.get(name) for name in (
        "POCKETLAB_COORDINATED_LIVE_QUALIFICATION",
        "POCKETLAB_RELEASE_COORDINATED_EXECUTION", "POCKETLAB_QLI_RUN_ID")}
    os.environ.update({"POCKETLAB_COORDINATED_LIVE_QUALIFICATION": "1",
                       "POCKETLAB_RELEASE_COORDINATED_EXECUTION": "1",
                       "POCKETLAB_QLI_RUN_ID": qli_run_id})
    try:
        policy, digest = load()
        require_complete_qli_policy(policy)
        readiness(ROOT, policy)
        validated = controller._validate_run(run)
        scope = policy.get("runtime")
        root = Path(validated["run_root"])
        if (not isinstance(scope, dict) or validated["candidate_sha"] != policy["source_head"]
                or validated["baseline_sha"] != scope["baseline_sha"]
                or root.resolve(strict=True) != root or root.parent != Path(scope["root_parent"])
                or not root.name.startswith("pocketlab-coordinated-runtime-")
                or root.is_relative_to(ROOT) or root.is_relative_to(policy["checkout"])):
            deny("QLI_RUNTIME_SCOPE_INVALID")
        with absolute_dir(root) as fd:
            require_private(fd)
        with absolute_dir(root.parent) as fd:
            require_private(fd)
        machine = validated.get("machine_authority")
        if machine is not None and (not isinstance(machine, dict) or machine.get("policy_digest") != digest
                or machine.get("candidate_sha") != policy["source_head"]
                or machine.get("run_id") != validated["run_id"]):
            deny("QLI_RUNTIME_POLICY_CHANGED")
        return validated, policy, digest
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _qli_run_id(run: dict) -> str:
    value = str(run.get("qli_run_id") or "")
    if re.fullmatch(r"[a-f0-9]{32}", value):
        return value
    return hashlib.sha256(("pocketlab-lite:qli:" + str(run["run_id"])).encode()).hexdigest()[:32]


def _authority_operation_material(run: dict, purpose: str) -> tuple[str, str]:
    """Derive retry-stable operation material from the immutable run identity."""
    qli_run_id = _qli_run_id(run)
    grant = str((run.get("machine_authority") or {}).get("grant_id") or "")
    if not re.fullmatch(r"[a-f0-9]{32}", qli_run_id) or not re.fullmatch(r"[a-f0-9]{32}", grant):
        deny("QLI_RUNTIME_AUTHORITY_IDENTITY_INVALID")
    seed = f"pocketlab-lite:qli-authority:{qli_run_id}:{grant}:{purpose}".encode()
    return hashlib.sha256(seed + b":operation").hexdigest()[:32], hashlib.sha256(seed + b":nonce").hexdigest()


def _ensure_machine_review(run: dict) -> dict:
    """Advance the existing runtime owners to the machine checkpoint safely."""
    current = dict(run)
    if not current.get("services", {}).get("started"):
        current = controller._start(current)
    if current.get("trust_review", {}).get("status") != "PASS":
        current = controller.trust_check(current)
    if current.get("candidate_review", {}).get("status") != "PASS":
        current = controller._candidate_review(current)
    if current.get("policy_reconciliation", {}).get("status") != "PASS":
        current = controller.candidate_policy_reconcile(current)
    if current.get("candidate_trust_observation", {}).get("status") != "PASS":
        current = controller.candidate_trust_check(current)
    return current


def machine_environment(run):
    """Public-only process approval; backend rechecks the independent policy."""
    validated, _, _ = checked(run)
    machine = validated["machine_authority"]
    principal = machine.get("principal_id", "")
    fingerprint = machine.get("key_fingerprint", "")
    qli_run_id = str(validated.get("qli_run_id") or _qli_run_id(validated))
    if (principal != "qli-runtime-" + validated["run_id"]
            or not re.fullmatch(r"sha256:[a-f0-9]{64}", fingerprint)):
        deny("QLI_RUNTIME_PRINCIPAL_INVALID")
    return {
        "POCKETLAB_QUALIFICATION_CANDIDATE_SHA": validated["candidate_sha"],
        "POCKETLAB_HARNESS_ENABLED": "1", "POCKETLAB_HARNESS_DESTRUCTIVE": "0",
        "POCKETLAB_QUALIFICATION_OWNER": "0", "POCKETLAB_TEST_AUTH_BYPASS": "0",
        "POCKETLAB_HARNESS_BOOTSTRAP_APPROVED": "1",
        "POCKETLAB_HARNESS_BOOTSTRAP_PROFILE": PROFILE,
        "POCKETLAB_HARNESS_BOOTSTRAP_PRINCIPAL_ID": principal,
        "POCKETLAB_HARNESS_BOOTSTRAP_PUBLIC_KEY_FINGERPRINT": fingerprint,
        "POCKETLAB_HARNESS_RUNTIME_ID": "qli-runtime-" + validated["run_id"],
        "POCKETLAB_QLI_RUN_ID": qli_run_id,
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def direct_request(origin):
    parsed = urlsplit(origin)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
            or not parsed.port or not 1024 <= parsed.port <= 65535
            or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment):
        deny("QLI_DIRECT_API_REQUIRED")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    allowed = {
        ("POST", "/api/lite/harness/bootstrap/grants"),
        ("POST", "/api/lite/harness/bootstrap/challenge"),
        ("POST", "/api/lite/harness/bootstrap/complete"),
        ("POST", "/api/lite/lifecycle/release/qualification/preparation"),
        ("POST", "/api/lite/harness/principal/revoke"),
    }
    def request(method, path, payload=None, headers=None):
        if (method, path) not in allowed:
            deny("QLI_RUNTIME_API_SCOPE_DENIED")
        req = urllib.request.Request(origin + path, method=method,
            data=json.dumps(payload or {}).encode(), headers={
                "Content-Type": "application/json", "Accept": "application/json", **(headers or {})})
        with opener.open(req, timeout=15) as response:
            raw = response.read(131073)
            if not 200 <= response.status < 300 or len(raw) > 131072:
                deny("QLI_RUNTIME_API_RESPONSE_INVALID")
            value = json.loads(raw)
            if not isinstance(value, dict):
                deny("QLI_RUNTIME_API_RESPONSE_INVALID")
            return value
    return request


def _read_grant(database, grant, machine):
    if not re.fullmatch(r"[a-f0-9]{32}", grant):
        deny("QLI_RUNTIME_GRANT_INVALID")
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=2) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM lite_lifecycle_release_execution WHERE grant_id=?", (grant,)).fetchone()
        if not row:
            deny("QLI_RUNTIME_GRANT_UNPROVED")
        binding = json.loads(row["binding_json"])
        decision = conn.execute("SELECT actor_type,actor_id,action_id,target_revision,allow FROM policy_decisions WHERE decision_id=?", (row["decision_id"],)).fetchone()
        qli = binding.get("qli_binding") if isinstance(binding.get("qli_binding"), dict) else {}
        qli_run = conn.execute(
            "SELECT grant_identity FROM qli_qualification_runs WHERE run_id=?",
            (qli.get("qualification_run_id"),),
        ).fetchone()
        if (binding.get("authority_type") != "qualification_machine"
                or binding.get("machine", {}).get("principal_id") != machine["principal_id"]
                or binding.get("machine", {}).get("run_id") != machine["run_id"]
                or binding.get("machine", {}).get("policy_digest") != machine["policy_digest"]
                or binding.get("release_preparation", {}).get("source_commit") != machine["candidate_sha"]
                or qli.get("candidate_commit") != machine.get("candidate_sha")
                or qli.get("candidate_tree") != machine.get("candidate_tree")
                or qli.get("baseline_commit") != machine.get("baseline_sha")
                or qli.get("runtime_identity") != machine.get("runtime_identity")
                or qli.get("target_identity") != machine.get("target_identity")
                or qli.get("policy_digest") != machine.get("policy_digest")
                or qli.get("policy_revision") != machine.get("policy_revision")
                or qli.get("authority_epoch") != machine.get("authority_epoch")
                or qli.get("delegation_revision") != machine.get("delegation_revision")
                or qli.get("grant_identity") != grant
                or (machine.get("operation_id") is not None
                    and qli.get("operation_id") != machine.get("operation_id"))
                or not qli_run or qli_run["grant_identity"] != grant
                or row["owner_id"] != machine["principal_id"] or not decision
                or decision["actor_type"] != "synthetic_machine" or decision["actor_id"] != machine["principal_id"]
                or decision["action_id"] != "lifecycle.release.prepare" or not decision["allow"]
                or decision["target_revision"] != row["binding_sha256"]):
            deny("QLI_RUNTIME_MACHINE_PROVENANCE_UNPROVED")
        return {**dict(row), "qli_binding": qli}


def prepare(run):
    run, policy, digest = checked(run)
    if run.get("machine_authority") is not None:
        deny("QLI_RUNTIME_MACHINE_ALREADY_STARTED")
    run = _ensure_machine_review(run)
    run, policy, digest = checked(run)
    controller._recheck_storage_admission(run)
    _, review, database, _, _, _ = controller._candidate_review_context(run)
    api = [item for item in review["services"] if item.get("name") == "candidate-api"]
    if len(api) != 1 or not controller._owned_process(int(api[0]["pid"]), run["run_id"]):
        deny("QLI_RUNTIME_API_OWNER_UNPROVED")
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    machine = {"run_id": run["run_id"], "candidate_sha": run["candidate_sha"], "policy_digest": digest,
               "principal_id": "qli-runtime-" + run["run_id"],
               "key_fingerprint": "sha256:" + hashlib.sha256(public).hexdigest(),
               "candidate_tree": policy["source_tree"], "baseline_sha": policy["runtime"]["baseline_sha"],
               "runtime_identity": policy["runtime_identity"], "target_identity": policy["target_identity"],
               "policy_revision": policy["policy_revision"], "authority_epoch": policy["authority_epoch"],
               "delegation_revision": policy["delegation_revision"],
               "private_key_persisted": False, "state": "starting"}
    run = controller._write_phase(run, phase="machine_admission_started",
        next_action="reconcile_if_interrupted", machine_authority=machine)
    # Restart just the already owned candidate API; retain its database and OPA.
    if not controller._stop_candidate_review_services({**run, "candidate_review": {"services": api}}):
        deny("QLI_RUNTIME_API_STOP_UNPROVED")
    deadline = time.monotonic() + 10
    while controller._owned_process(int(api[0]["pid"]), run["run_id"]):
        if time.monotonic() >= deadline:
            deny("QLI_RUNTIME_API_STOP_UNPROVED")
        time.sleep(0.1)
    validated, review, database, _, env, _ = controller._candidate_review_context(run)
    env["POCKETLAB_PROCESS_ROLE"] = "api"
    path = validated["paths_resolved"]["candidate"]
    server = path / "pocket-lab-final-structure/runtime/api_fastapi/pocket_lab_fastapi_server.py"
    service = controller._spawn_candidate_service(validated, "candidate-api",
        [sys.executable, str(server)], cwd=path, env=env, log_name="candidate-machine-api.log")
    review["services"] = [item for item in review["services"] if item.get("name") != "candidate-api"] + [service]
    run = controller._write_phase(run, phase="machine_admission_started",
        next_action="reconcile_if_interrupted", candidate_review=review)
    origin = "http://127.0.0.1:" + str(review["ports"]["api"])
    if review.get("api_url") != origin:
        deny("QLI_DIRECT_API_REQUIRED")
    deadline = time.monotonic() + 45
    while controller._runner()._http_json(origin + "/health")[0] != 200:
        if time.monotonic() >= deadline or not controller._owned_process(service["pid"], run["run_id"]):
            deny("QLI_RUNTIME_API_NOT_READY")
        time.sleep(1)
    request = direct_request(origin)
    token = None
    grant = None
    try:
        # Let the existing harness owner apply its current bounded session TTL;
        # QL-I does not extend or duplicate that credential policy here.
        lease = harness.bootstrap_with_key(principal_id=machine["principal_id"], key=key,
                                          request=request)
        proof = lease.get("bootstrap", {})
        token = lease.get("session_token")
        session = lease.get("session") if isinstance(lease.get("session"), dict) else {}
        session_id = session.get("harness_session_id")
        if (not isinstance(token, str) or not token or proof.get("profile") != PROFILE
                or proof.get("purpose") != PURPOSE or proof.get("revision_sha") != run["candidate_sha"]
                or proof.get("runtime_id") != "qli-runtime-" + run["run_id"]):
            deny("QLI_RUNTIME_BOOTSTRAP_UNPROVED")
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=2) as conn:
            row = conn.execute("SELECT boundary_revision FROM lite_lifecycle_workspace WHERE singleton_id=1").fetchone()
        if not row or type(row[0]) is not int:
            deny("QLI_RUNTIME_WORKSPACE_UNPROVED")
        result = request("POST", "/api/lite/lifecycle/release/qualification/preparation",
            {"expected_revision": row[0], "metadata_sha256": policy["runtime"]["metadata_sha256"], "confirm": True},
            {"X-Pocket-Lab-Harness-Session": token})
        grant = result.get("grant_id", "")
        if result.get("authority_type") != "qualification_machine" or result.get("cutover_authorized") is not False:
            deny("QLI_RUNTIME_MACHINE_GRANT_UNPROVED")
        grant_row = _read_grant(database, grant, machine)
        if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", session_id):
            deny("QLI_RUNTIME_SESSION_UNPROVED")
        qli_binding = grant_row.get("qli_binding") if isinstance(grant_row.get("qli_binding"), dict) else {}
        operation_id = str(qli_binding.get("operation_id") or "")
        if not re.fullmatch(r"[a-f0-9]{32}", operation_id):
            deny("QLI_RUNTIME_OPERATION_UNPROVED")
        machine = {**machine, "session_id": session_id, "grant_id": grant,
                   "operation_id": operation_id, "state": "admitted"}
        run = controller._write_phase(run, phase="machine_grant_admitted",
            next_action="native_checkpoint", machine_authority=machine)
        run = controller._ensure_prepared_handoff(run, grant)
        _read_grant(database, grant, machine)
        if not controller._stop_candidate_review_services(run):
            deny("QLI_RUNTIME_REVIEW_QUIESCENCE_UNPROVED")
        recovery = controller._prepare_baseline_recovery_snapshot(run)
        run = controller._write_phase(run, phase="machine_checkpoint_started",
            next_action="reconcile_if_interrupted", baseline_recovery_database=recovery["database"],
            baseline_recovery_snapshot=recovery)
        controller._wait_for_candidate_database_quiescence(run)
        run["candidate_review"] = {**run["candidate_review"], "services": [], "review_services_stopped": True}
        native_env = controller._candidate_runtime_env(run)
        result = controller._run([sys.executable, str(controller.PROMOTION), "prepare-coordinated",
            "--grant-id", grant], env=native_env, cwd=validated["paths_resolved"]["baseline"], timeout=600)
        observed = json.loads(result.stdout or "{}")
        if result.returncode or observed.get("status") != "checkpoint_ready":
            deny("QLI_RUNTIME_NATIVE_CHECKPOINT_UNPROVED")
        for field in ("checkpoint_sha256", "preflight_sha256"):
            if not re.fullmatch(r"[a-f0-9]{64}", observed.get(field, "")):
                deny("QLI_RUNTIME_NATIVE_CHECKPOINT_UNPROVED")
        machine = {**machine, "state": "checkpoint_ready",
                   "checkpoint_sha256": observed["checkpoint_sha256"],
                   "preflight_sha256": observed["preflight_sha256"],
                   "runtime_scope": observed.get("scope") if isinstance(observed.get("scope"), dict) else None,
                   "checkpoint_observation_digest": hashlib.sha256(
                       json.dumps(observed, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}
        run = controller._write_phase(run, phase="machine_checkpoint_ready",
            next_action="independently_sign_exact_checkpoint", status="AWAITING_OPERATOR",
            machine_authority=machine)
        # Do not revoke the admitted session before native cutover/recovery.
        # The secret is discarded; bounded session and principal expiry remain.
        return {"status": "checkpoint_ready", "run_id": run["run_id"], "grant_id": grant,
                "checkpoint_sha256": machine["checkpoint_sha256"], "preflight_sha256": machine["preflight_sha256"],
                "authority_type": "qualification_machine", "production_execution": False}
    except BaseException:
        # Before grant admission, a failed bootstrap may revoke its disposable
        # principal immediately.  Once a grant exists, the run may own a
        # checkpoint or recovery obligation; revoking then would destroy the
        # authority needed to reconcile an uncertain effect.  Preserve that
        # owner until the durable terminal disposition performs revocation.
        if token and not grant:
            try:
                request("POST", "/api/lite/harness/principal/revoke", headers={"X-Pocket-Lab-Harness-Session": token})
            except (OSError, ValueError):
                pass
        raise
    finally:
        token = None
        key = None


def _independent_authorities(run: dict, policy: dict, policy_digest: str) -> dict:
    machine = run.get("machine_authority") if isinstance(run.get("machine_authority"), dict) else {}
    scope = machine.get("runtime_scope") if isinstance(machine.get("runtime_scope"), dict) else {}
    required = ("checkpoint_sha256", "preflight_sha256", "grant_id", "session_id")
    if any(not isinstance(machine.get(key), str) or not machine.get(key) for key in required):
        deny("QLI_RUNTIME_CHECKPOINT_BINDING_INCOMPLETE")
    if (scope.get("source_commit") != run.get("candidate_sha")
            or scope.get("baseline_commit") != run.get("baseline_sha")
            or not isinstance(scope.get("target_schema"), int)
            or not re.fullmatch(r"[a-f0-9]{64}", str(scope.get("source_sha256") or ""))):
        deny("QLI_RUNTIME_SCOPE_BINDING_INVALID")
    root = Path(run["run_root"]).resolve(strict=True) / "state" / "backend-runtime" / "qli-authority"
    if root.exists() and root.is_symlink():
        deny("QLI_RUNTIME_AUTHORITY_PATH_INVALID")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    signer = SignerClient(policy, policy_digest=policy_digest, root=Path(run["run_root"]).resolve(strict=True))
    promotion_operation, promotion_nonce = _authority_operation_material(run, "promotion")
    recovery_operation, recovery_nonce = _authority_operation_material(run, "recovery")
    authority_intent = machine.get("authority_intent")
    device_id = "qualification-" + str(run["run_id"])
    promotion_claims = {
        "candidate_sha": str(scope["source_commit"]),
        "current_production_sha": str(scope["baseline_commit"]),
        "target_device_id": device_id,
        "target_schema": int(scope["target_schema"]),
        "artifact_sha256": str(scope["source_sha256"]),
        "checkpoint_sha256": str(machine["checkpoint_sha256"]),
        "backup_receipt_sha256": str(machine["checkpoint_sha256"]),
        "restore_receipt_sha256": str(machine["checkpoint_sha256"]),
        "preflight_sha256": str(machine["preflight_sha256"]),
        "grant_id": str(machine["grant_id"]),
        "target_identity": str(policy["target_identity"]),
        "audit_identity": "qli-independent-runtime",
    }
    recovery_claims = {
        "candidate_sha": str(scope["source_commit"]),
        "current_production_sha": str(scope["baseline_commit"]),
        "target_device_id": device_id,
        "checkpoint_sha256": str(machine["checkpoint_sha256"]),
        "grant_id": str(machine["grant_id"]),
        "target_identity": str(policy["target_identity"]),
        "audit_identity": "qli-independent-recovery",
    }
    if authority_intent is None:
        promotion_binding = binding_for(
            policy, policy_digest, _qli_run_id(run),
            session_id=str(machine["session_id"]), principal_id=str(machine["principal_id"]),
            operation_id=promotion_operation, purpose="backend-runtime-promotion",
            capability="runtime-promotion", artifact_identity="backend-runtime",
            artifact_digest=str(scope["source_sha256"]), grant_identity=str(machine["grant_id"]),
        )
        recovery_binding = binding_for(
            policy, policy_digest, _qli_run_id(run),
            session_id=str(machine["session_id"]), principal_id=str(machine["principal_id"]),
            operation_id=recovery_operation, purpose="backend-runtime-recovery",
            capability="runtime-recovery", artifact_identity="backend-runtime",
            artifact_digest=str(scope["source_sha256"]), grant_identity=str(machine["grant_id"]),
        )
        authority_intent = {
            "schema_version": "pocketlab-lite.qli-runtime-authority-intent/v1",
            "qualification_run_id": _qli_run_id(run),
            "grant_id": str(machine["grant_id"]),
            "promotion": request_document(
                purpose="promotion", binding=promotion_binding, claims=promotion_claims,
                nonce=promotion_nonce),
            "recovery": request_document(
                purpose="recovery", binding=recovery_binding, claims=recovery_claims,
                nonce=recovery_nonce),
        }
        run = controller._write_phase(
            run, phase="machine_authority_started",
            next_action="reconcile_independent_authority_response",
            machine_authority={**machine, "authority_intent": authority_intent},
        )
    if (not isinstance(authority_intent, dict)
            or authority_intent.get("schema_version") != "pocketlab-lite.qli-runtime-authority-intent/v1"
            or authority_intent.get("qualification_run_id") != _qli_run_id(run)
            or authority_intent.get("grant_id") != str(machine["grant_id"])
            or not isinstance(authority_intent.get("promotion"), dict)
            or not isinstance(authority_intent.get("recovery"), dict)):
        deny("QLI_RUNTIME_AUTHORITY_INTENT_INVALID")
    promotion_request = authority_intent["promotion"]
    recovery_request = authority_intent["recovery"]
    if (promotion_request.get("operation_id") != promotion_operation
            or promotion_request.get("nonce") != promotion_nonce
            or recovery_request.get("operation_id") != recovery_operation
            or recovery_request.get("nonce") != recovery_nonce):
        deny("QLI_RUNTIME_AUTHORITY_INTENT_CHANGED")
    # The exact request is retried after a dropped response.  The independent
    # ledger returns the already persisted signed response, or completes the
    # reserved request before any response is released to this client.
    promotion = signer.resume(promotion_request)
    recovery = signer.resume(recovery_request)
    promotion_file = root / "promotion-authorization.json"
    recovery_file = root / "recovery-authorization.json"
    promotion_observation = write_native_authorization(promotion_file, promotion)
    recovery_observation = write_native_authorization(recovery_file, recovery)
    return {
        "status": "independently_authorized",
        "promotion": promotion_observation,
        "recovery": recovery_observation,
        "promotion_key_pin": policy["authority"]["promotion_public_key"],
        "recovery_key_pin": policy["authority"]["recovery_public_key"],
        "operation_ids": [promotion["operation_id"], recovery["operation_id"]],
        "checkpoint_sha256": machine["checkpoint_sha256"],
        "preflight_sha256": machine["preflight_sha256"],
        "production_execution": False,
        "sanitized": True,
    }


def activate(run, *, authorization=None, promotion_public_key=None,
             recovery_authorization=None, recovery_public_key=None):
    run, policy, digest = checked(run)
    machine = run.get("machine_authority") or {}
    if run.get("phase") not in {"machine_checkpoint_ready", "machine_authority_started"} \
            or machine.get("state") != "checkpoint_ready":
        deny("QLI_RUNTIME_CHECKPOINT_NOT_CURRENT")
    grant = machine["grant_id"]
    _, _, database, _, _, _ = controller._candidate_review_context(run)
    if _read_grant(database, grant, machine)["state"] != "prepared":
        deny("QLI_RUNTIME_GRANT_NOT_PREPARED")
    supplied = (authorization, promotion_public_key, recovery_authorization, recovery_public_key)
    if any(value is None for value in supplied):
        if any(value is not None for value in supplied):
            deny("QLI_RUNTIME_AUTHORITY_INPUTS_INCOMPLETE")
        authority_observation = _independent_authorities(run, policy, digest)
        paths = [Path(authority_observation["promotion"]["authorization"]),
                 Path(authority_observation["promotion"]["public_key"]),
                 Path(authority_observation["recovery"]["authorization"]),
                 Path(authority_observation["recovery"]["public_key"])]
    else:
        # Diagnostic continuation remains possible only with all four files;
        # the unattended path above is the only routine source path and never
        # accepts an executor-owned private key.
        authority_observation = {"status": "administrator_supplied_signed_material",
                                 "production_execution": False, "sanitized": True}
        paths = [controller._run_argument_path(run, Path(value), label) for value, label in (
            (authorization, "promotion authorization"), (promotion_public_key, "promotion key"),
            (recovery_authorization, "recovery authorization"), (recovery_public_key, "recovery key"))]
    auth, pub, rec, recpub = paths
    scope = policy["runtime"]
    if (controller._sha256(pub) != scope["promotion_key_sha256"]
            or controller._sha256(recpub) != scope["recovery_key_sha256"]):
        deny("QLI_RUNTIME_INDEPENDENT_KEY_PIN_CHANGED")
    # _independent_authorities persists the exact request intent before the
    # signer call.  Reload it so the native cutover checkpoint retains the
    # retry/recovery evidence rather than overwriting the newer manifest.
    run = controller._read_manifest(controller._manifest_path(Path(run["run_root"])))
    machine = run.get("machine_authority") if isinstance(run.get("machine_authority"), dict) else machine
    env = controller._candidate_runtime_env(run)
    env.update(POCKETLAB_RELEASE_PROMOTION_KEY_SHA256=scope["promotion_key_sha256"],
               POCKETLAB_RELEASE_RECOVERY_KEY_SHA256=scope["recovery_key_sha256"])
    run = controller._write_phase(run, phase="machine_cutover_started",
        next_action="reconcile_native_journal_if_interrupted", machine_authority={**machine, "state": "cutover_started"})
    result = controller._run([sys.executable, str(controller.PROMOTION), "activate-coordinated",
        "--grant-id", grant, "--authorization", str(auth), "--promotion-public-key", str(pub),
        "--recovery-authorization", str(rec), "--recovery-public-key", str(recpub), "--confirm-cutover"],
        env=env, cwd=Path(run["run_root"]) / "baseline", timeout=600)
    observed = json.loads(result.stdout or "{}")
    if result.returncode or observed.get("status") != "committed":
        controller._write_phase(run, phase="recovery_required", next_action="reconcile_native_journal",
            status="BLOCKED", machine_authority={**machine, "state": "cutover_unproved"})
        deny("QLI_RUNTIME_CUTOVER_UNPROVED")
    controller._write_phase(run, phase="committed", next_action="separately_authorized_recovery_or_cleanup",
        status="PASS", authority_observation=authority_observation,
        machine_authority={**machine, "state": "committed"})
    return {"status": "committed", "run_id": run["run_id"], "grant_id": grant,
            "authority_type": "qualification_machine", "production_execution": False,
            "credential_cleanup": "pending_terminal_disposition",
            "authority_observation": authority_observation}


def _recovery_authority(run: dict, policy: dict, policy_digest: str, checkpoint_sha: str) -> dict:
    machine = run.get("machine_authority") if isinstance(run.get("machine_authority"), dict) else {}
    scope = machine.get("runtime_scope") if isinstance(machine.get("runtime_scope"), dict) else {}
    if (not re.fullmatch(r"[a-f0-9]{64}", checkpoint_sha)
            or scope.get("source_commit") != run.get("candidate_sha")
            or scope.get("baseline_commit") != run.get("baseline_sha")
            or not isinstance(scope.get("source_sha256"), str)):
        deny("QLI_RUNTIME_RECOVERY_BINDING_INVALID")
    signer = SignerClient(policy, policy_digest=policy_digest, root=Path(run["run_root"]).resolve(strict=True))
    operation_id, nonce = _authority_operation_material(run, "recovery-reconciliation")
    claims = {
        "candidate_sha": str(scope["source_commit"]),
        "current_production_sha": str(scope["baseline_commit"]),
        "target_device_id": "qualification-" + str(run["run_id"]),
        "checkpoint_sha256": checkpoint_sha,
        "grant_id": str(machine.get("grant_id") or ""),
        "target_identity": str(policy["target_identity"]),
        "audit_identity": "qli-independent-recovery",
    }
    intent = machine.get("recovery_authority_intent")
    if intent is None:
        binding = binding_for(
            policy, policy_digest, _qli_run_id(run),
            session_id=str(machine.get("session_id") or ""),
            principal_id=str(machine.get("principal_id") or ""),
            operation_id=operation_id, purpose="backend-runtime-recovery",
            capability="runtime-recovery", artifact_identity="backend-runtime",
            artifact_digest=str(scope["source_sha256"]),
            grant_identity=str(machine.get("grant_id") or ""),
        )
        intent = {
            "schema_version": "pocketlab-lite.qli-runtime-recovery-authority-intent/v1",
            "qualification_run_id": _qli_run_id(run),
            "grant_id": str(machine.get("grant_id") or ""),
            "checkpoint_sha256": checkpoint_sha,
            "request": request_document(
                purpose="recovery", binding=binding, claims=claims, nonce=nonce),
        }
        controller._write_phase(
            run, phase="recovery_authority_started",
            next_action="reconcile_recovery_authority_response",
            machine_authority={**machine, "recovery_authority_intent": intent},
        )
    if (not isinstance(intent, dict)
            or intent.get("schema_version") != "pocketlab-lite.qli-runtime-recovery-authority-intent/v1"
            or intent.get("qualification_run_id") != _qli_run_id(run)
            or intent.get("grant_id") != str(machine.get("grant_id") or "")
            or intent.get("checkpoint_sha256") != checkpoint_sha
            or not isinstance(intent.get("request"), dict)
            or intent["request"].get("operation_id") != operation_id
            or intent["request"].get("nonce") != nonce):
        deny("QLI_RUNTIME_RECOVERY_AUTHORITY_INTENT_CHANGED")
    result = signer.resume(intent["request"])
    root = Path(run["run_root"]).resolve(strict=True) / "state" / "backend-runtime" / "qli-authority"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    material = write_native_authorization(root / "recovery-authorization.json", result)
    return {"status": "independently_authorized", **material,
            "key_pin": policy["authority"]["recovery_public_key"],
            "operation_id": result["operation_id"], "production_execution": False,
            "sanitized": True}


def _default_journal(run: dict) -> Path:
    grant = str((run.get("machine_authority") or {}).get("grant_id") or "")
    if not re.fullmatch(r"[a-f0-9]{32}", grant):
        deny("QLI_RUNTIME_GRANT_INVALID")
    root = Path(run["run_root"]).resolve(strict=True)
    path = root / "state" / "backend-runtime" / "promotions" / grant / "journal.json"
    if path.is_symlink() or not path.is_file():
        deny("QLI_RUNTIME_RECOVERY_JOURNAL_UNAVAILABLE")
    return path


def recover(run: dict, *, journal: Path | None = None) -> dict:
    run, policy, digest = checked(run)
    machine = run.get("machine_authority") if isinstance(run.get("machine_authority"), dict) else {}
    if (run.get("phase") not in {"recovery_required", "recovery_authority_started"}
            and machine.get("state") not in {"cutover_started", "cutover_unproved", "committed"}):
        deny("QLI_RUNTIME_RECOVERY_NOT_AUTHORIZED")
    selected = _default_journal(run) if journal is None else controller._run_argument_path(run, journal, "recovery journal")
    try:
        payload = json.loads(selected.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        deny("QLI_RUNTIME_RECOVERY_JOURNAL_INVALID")
    checkpoint_sha = str(payload.get("checkpoint_sha256") or machine.get("checkpoint_sha256") or "")
    authority = _recovery_authority(run, policy, digest, checkpoint_sha)
    run = controller._read_manifest(controller._manifest_path(Path(run["run_root"])))
    auth = Path(authority["authorization"])
    public = Path(authority["public_key"])
    result = controller._recover(run, journal=selected, recovery_authorization=auth,
                                 recovery_public_key=public)
    status = result.get("recovery", {}).get("status") if isinstance(result.get("recovery"), dict) else None
    if status not in {"PASS", "NOT_RUN"}:
        deny("QLI_RUNTIME_RECOVERY_UNPROVED")
    if status == "PASS":
        result = controller._write_phase(
            result, phase="recovered", next_action="terminal_credential_revocation",
            status="PASS", machine_authority={**machine, "state": "recovered"},
            recovery_authority=authority)
    return {"status": "reconciled" if status == "PASS" else "blocked",
            "run_id": run["run_id"], "recovery": result.get("recovery"),
            "authority": authority, "production_execution": False,
            "sanitized": True}


def revoke(run):
    run, _, _ = checked(run)
    machine = run.get("machine_authority") or {}
    if (run.get("phase") not in {"committed", "recovered"}
            or machine.get("state") not in {"committed", "recovered"}):
        deny("QLI_RUNTIME_TERMINAL_DISPOSITION_REQUIRED")
    env = controller._candidate_runtime_env(run)
    result = controller._run([sys.executable, "-c",
        "import json,sys; from api_fastapi.services.lite_lifecycle_release_machine import revoke_terminal; print(json.dumps(revoke_terminal(sys.argv[1])))",
        machine["grant_id"]], env=env, cwd=Path(run["run_root"]) / "candidate", timeout=60)
    observed = json.loads(result.stdout or "{}")
    if result.returncode or observed.get("status") != "revoked" or observed.get("principal_id") != machine["principal_id"]:
        deny("QLI_RUNTIME_CREDENTIAL_REVOCATION_UNPROVED")
    controller._write_phase(run, phase="committed", next_action="cleanup", status="PASS",
        machine_authority={**machine, "state": "revoked", "credential_revocation": "backend_confirmed"})
    return {"status": "revoked", "run_id": run["run_id"], "production_execution": False}


def credential_status(run):
    """Read terminal grant/principal state without revoking or replaying it."""
    run, _, _ = checked(run)
    machine = run.get("machine_authority") if isinstance(run.get("machine_authority"), dict) else {}
    principal = str(machine.get("principal_id") or "")
    grant = str(machine.get("grant_id") or "")
    if not re.fullmatch(r"qli-runtime-[a-f0-9]{24}", principal) or not re.fullmatch(r"[a-f0-9]{32}", grant):
        deny("QLI_RUNTIME_CREDENTIAL_BINDING_INVALID")
    _, _, database, _, _, _ = controller._candidate_review_context(run)
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=2) as conn:
        conn.row_factory = sqlite3.Row
        grant_row = conn.execute(
            "SELECT state,revoked_at FROM lite_lifecycle_release_execution WHERE grant_id=?", (grant,)
        ).fetchone()
        principal_row = conn.execute(
            "SELECT enabled,revoked_at FROM synthetic_principals WHERE principal_id=?", (principal,)
        ).fetchone()
        active_sessions = conn.execute(
            "SELECT COUNT(*) AS count FROM harness_sessions WHERE principal_id=? AND status='active'", (principal,)
        ).fetchone()
    if (not grant_row or not principal_row or not active_sessions
            or grant_row["state"] not in {"committed", "rehearsed", "failed", "revoked"}
            or principal_row["enabled"] or not principal_row["revoked_at"]
            or int(active_sessions["count"] or 0) != 0):
        deny("QLI_RUNTIME_CREDENTIAL_REVOCATION_UNPROVED")
    return {"status": "revoked_readback", "grant_id": grant, "principal_id": principal,
            "grant_state": grant_row["state"], "active_sessions": 0,
            "production_execution": False, "sanitized": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "activate", "recover", "revoke"):
        cli = sub.add_parser(name)
        cli.add_argument("--run-root", required=True, type=Path)
        if name == "recover":
            cli.add_argument("--journal", type=Path)
        if name == "revoke":
            cli.add_argument("--confirm-recovery-disposed", action="store_true", required=True)
        if name == "activate":
            for arg in ("authorization", "promotion-public-key", "recovery-authorization", "recovery-public-key"):
                cli.add_argument("--" + arg, type=Path)
    args = parser.parse_args(argv)
    try:
        run = controller._read_manifest(controller._manifest_path(args.run_root.resolve(strict=True)))
        if args.command == "prepare":
            result = prepare(run)
        elif args.command == "recover":
            result = recover(run, journal=args.journal)
        elif args.command == "revoke":
            result = revoke(run)
        else:
            result = activate(run, authorization=args.authorization, promotion_public_key=args.promotion_public_key,
                recovery_authorization=args.recovery_authorization, recovery_public_key=args.recovery_public_key)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error) as exc:
        reason = str(exc)
        print(json.dumps({"status": "blocked", "reason_code": reason if re.fullmatch(r"QLI_[A-Z0-9_]+", reason) else "QLI_RUNTIME_EFFECT_UNPROVED",
                          "production_execution": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
