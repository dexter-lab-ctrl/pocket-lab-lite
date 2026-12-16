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
from dev_storage_r01_live_policy import load, readiness
from dev_storage_fs import absolute_dir, require_private

PROFILE = "runtime-qualifier"
PURPOSE = "lifecycle.release.prepare.qualification"


class Blocked(ValueError):
    pass


def deny(code):
    raise Blocked(code)


def checked(run):
    policy, digest = load()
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


def machine_environment(run):
    """Public-only process approval; backend rechecks the independent policy."""
    validated, _, _ = checked(run)
    machine = validated["machine_authority"]
    principal = machine.get("principal_id", "")
    fingerprint = machine.get("key_fingerprint", "")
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
        if (binding.get("authority_type") != "qualification_machine"
                or binding.get("machine", {}).get("principal_id") != machine["principal_id"]
                or binding.get("machine", {}).get("run_id") != machine["run_id"]
                or binding.get("machine", {}).get("policy_digest") != machine["policy_digest"]
                or binding.get("release_preparation", {}).get("source_commit") != machine["candidate_sha"]
                or row["owner_id"] != machine["principal_id"] or not decision
                or decision["actor_type"] != "synthetic_machine" or decision["actor_id"] != machine["principal_id"]
                or decision["action_id"] != "lifecycle.release.prepare" or not decision["allow"]
                or decision["target_revision"] != row["binding_sha256"]):
            deny("QLI_RUNTIME_MACHINE_PROVENANCE_UNPROVED")
        return dict(row)


def prepare(run):
    run, policy, digest = checked(run)
    if run.get("machine_authority") is not None:
        deny("QLI_RUNTIME_MACHINE_ALREADY_STARTED")
    if (run.get("policy_reconciliation", {}).get("status") != "PASS"
            or run.get("candidate_trust_observation", {}).get("status") != "PASS"):
        deny("QLI_RUNTIME_REVIEW_NOT_READY")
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
    try:
        lease = harness.bootstrap_with_key(principal_id=machine["principal_id"], key=key,
                                          ttl_seconds=1200, request=request)
        proof = lease.get("bootstrap", {})
        token = lease.get("session_token")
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
        _read_grant(database, grant, machine)
        machine = {**machine, "grant_id": grant, "state": "admitted"}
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
                   "checkpoint_sha256": observed["checkpoint_sha256"], "preflight_sha256": observed["preflight_sha256"]}
        run = controller._write_phase(run, phase="machine_checkpoint_ready",
            next_action="independently_sign_exact_checkpoint", status="AWAITING_OPERATOR",
            machine_authority=machine)
        # Do not revoke the admitted session before native cutover/recovery.
        # The secret is discarded; bounded session and principal expiry remain.
        return {"status": "checkpoint_ready", "run_id": run["run_id"], "grant_id": grant,
                "checkpoint_sha256": machine["checkpoint_sha256"], "preflight_sha256": machine["preflight_sha256"],
                "authority_type": "qualification_machine", "production_execution": False}
    except BaseException:
        # No native cutover has been attempted here. Revoke only if the API
        # remains reachable; otherwise preserve the unresolved run for review.
        if token:
            try:
                request("POST", "/api/lite/harness/principal/revoke", headers={"X-Pocket-Lab-Harness-Session": token})
            except (OSError, ValueError):
                pass
        raise
    finally:
        token = None
        key = None


def activate(run, *, authorization, promotion_public_key, recovery_authorization, recovery_public_key):
    run, policy, _ = checked(run)
    machine = run.get("machine_authority") or {}
    if run.get("phase") != "machine_checkpoint_ready" or machine.get("state") != "checkpoint_ready":
        deny("QLI_RUNTIME_CHECKPOINT_NOT_CURRENT")
    grant = machine["grant_id"]
    _, _, database, _, _, _ = controller._candidate_review_context(run)
    if _read_grant(database, grant, machine)["state"] != "prepared":
        deny("QLI_RUNTIME_GRANT_NOT_PREPARED")
    # All four independently supplied files must remain inside this exact run;
    # the public key digests are administrator pins, never caller observations.
    paths = [controller._run_argument_path(run, Path(value), label) for value, label in (
        (authorization, "promotion authorization"), (promotion_public_key, "promotion key"),
        (recovery_authorization, "recovery authorization"), (recovery_public_key, "recovery key"))]
    auth, pub, rec, recpub = paths
    scope = policy["runtime"]
    if (controller._sha256(pub) != scope["promotion_key_sha256"]
            or controller._sha256(recpub) != scope["recovery_key_sha256"]):
        deny("QLI_RUNTIME_INDEPENDENT_KEY_PIN_CHANGED")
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
        status="PASS", machine_authority={**machine, "state": "committed"})
    return {"status": "committed", "run_id": run["run_id"], "grant_id": grant,
            "authority_type": "qualification_machine", "production_execution": False,
            "credential_cleanup": "pending_terminal_disposition"}


def revoke(run):
    run, _, _ = checked(run)
    machine = run.get("machine_authority") or {}
    if run.get("phase") != "committed" or machine.get("state") != "committed":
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "activate", "revoke"):
        cli = sub.add_parser(name)
        cli.add_argument("--run-root", required=True, type=Path)
        if name == "revoke":
            cli.add_argument("--confirm-recovery-disposed", action="store_true", required=True)
        if name == "activate":
            for arg in ("authorization", "promotion-public-key", "recovery-authorization", "recovery-public-key"):
                cli.add_argument("--" + arg, required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        run = controller._read_manifest(controller._manifest_path(args.run_root.resolve(strict=True)))
        if args.command == "prepare":
            result = prepare(run)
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
