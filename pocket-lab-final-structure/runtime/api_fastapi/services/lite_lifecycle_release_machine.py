"""Qualification-only machine admission into the existing release grant table."""
from __future__ import annotations

from datetime import timedelta
import hashlib
import json
import os
import re

from . import lite_harness as harness, qualification_context as q
from . import qualification_host_policy as host
from . import lite_lifecycle_authority as authority
from . import lite_release_trust_configuration as trust_config
from .lite_lifecycle_contract import registry_revision


def _deny():
    raise PermissionError("qualification_machine_authority_unproved")


def session_binding(conn, principal_id, session_id, scope, trust):
    """Re-read persisted synthetic identity; caller-provided role is irrelevant."""
    policy, policy_digest = host.approved()
    host.match_scope(policy, scope, trust)
    row = conn.execute("""SELECT s.*,p.enabled,p.revoked_at AS principal_revoked,
        p.expires_at AS principal_expires,p.principal_type,p.public_key_fingerprint,
        p.default_profile,p.environment_scope FROM harness_sessions s
        JOIN synthetic_principals p ON p.principal_id=s.principal_id
        WHERE s.harness_session_id=? AND s.principal_id=?""", (session_id, principal_id)).fetchone()
    now = authority._trusted_now(conn)
    if (not row or now is None or row["status"] != "active" or not row["enabled"]
            or row["principal_revoked"] or row["principal_type"] != "synthetic_machine"
            or row["principal_class"] != "qualification" or row["default_profile"] != host.PROFILE
            or row["environment_scope"] != "qualification" or row["purpose"] != host.PURPOSE
            or row["capability_profile"] != host.PROFILE or row["target_scope"] != harness.HARNESS_TARGET_SCOPE
            or row["target_device_id"] or row["destructive_allowed"]
            or row["runtime_id"] != harness._runtime_id()
            or row["principal_id"] != os.environ.get(harness.HARNESS_BOOTSTRAP_PRINCIPAL_ENV)
            or row["public_key_fingerprint"] != os.environ.get(harness.HARNESS_BOOTSTRAP_FINGERPRINT_ENV)
            or host.ACTION not in json.loads(row["capabilities_json"])
            or not all(trust_config.future(row[key], now) for key in ("expires_at", "principal_expires"))):
        _deny()
    # A general provisioning token cannot substitute for the one-use bootstrap.
    proof = conn.execute("""SELECT 1 FROM harness_audit_events
        WHERE harness_session_id=? AND principal_id=? AND reason_code='bootstrap_signature_verified'
        AND event_type='authentication_succeeded' AND result='accepted' LIMIT 1""",
        (session_id, principal_id)).fetchone()
    if not proof:
        _deny()
    return {"principal_id": principal_id, "session_id": session_id,
            "runtime_id": row["runtime_id"], "run_id": q.public_summary()["run_id"],
            "source_tree": policy["source_tree"], "policy_digest": policy_digest,
            "key_fingerprint": row["public_key_fingerprint"]}, row["expires_at"]


def binding_for(conn, context, payload, scope, *, grant_identity=None):
    actor, auth, session = context.get("actor", {}), context.get("authorization", {}), context.get("harness", {})
    if (actor.get("type") != "synthetic_machine" or auth.get("owner_authority")
            or auth.get("role") is not None or session.get("profile") != host.PROFILE
            or not context.get("session", {}).get("authenticated")
            or context.get("session", {}).get("auth_method") != harness.HARNESS_AUTH_METHOD
            or actor.get("identity_id") != session.get("principal_id")):
        _deny()
    policy, policy_digest = host.approved()
    principal = actor["identity_id"]
    qualification_run_id = os.environ.get("POCKETLAB_QLI_RUN_ID", "")
    if not re.fullmatch(r"[a-f0-9]{32}", qualification_run_id):
        _deny()
    trust = authority._trust(conn)
    machine, expires = session_binding(conn, principal, session["session_id"], scope, trust)
    ws = authority._workspace(conn)
    enterprise = conn.execute("SELECT enabled FROM enterprise_configuration WHERE configuration_id=1").fetchone()
    if enterprise and enterprise["enabled"]:
        _deny()
    operation_id = hashlib.sha256(json.dumps({
        "action": host.ACTION, "principal": principal,
        "session": session["session_id"], "candidate": policy["source_head"],
        "tree": policy["source_tree"], "baseline": policy["runtime"]["baseline_sha"],
        "qualification_run_id": qualification_run_id,
        "target_identity": policy["target_identity"],
        "workspace_identity": policy["workspace"],
        "runtime_identity": policy["runtime_identity"],
        "artifact_digest": policy["runtime"]["source_sha256"],
        "resource_scope": policy["resource_scope"],
        "trusted_key_pins": policy["trusted_key_pins"],
        "policy": policy_digest,
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:32]
    if grant_identity is None:
        grant_identity = hashlib.sha256(("pocketlab-lite:qli-grant:" + operation_id).encode()).hexdigest()[:32]
    if not re.fullmatch(r"[a-f0-9]{32}", str(grant_identity)):
        _deny()
    value = {"action": host.ACTION, "request": payload.model_dump(),
             "workspace": ws["workspace_id"], "boundary_revision": ws["boundary_revision"],
             "authority_epoch": ws["authority_epoch"], "delegation_revision": ws["delegation_revision"],
             # Existing owner_id column is the grant subject; provenance is
             # explicit and this never inserts a human identity or role.
             "owner": principal, "versions": [], "authority_type": "qualification_machine",
             "machine": machine, "profile_revision": authority._prefs(conn)["revision"],
             "registry_revision": registry_revision(), "trust": dict(trust),
             "policy_revision": authority._policy(conn), "release_preparation": scope,
             "qli_binding": {
                 "repository": policy["repository"], "branch": policy["branch"],
                 "candidate_commit": policy["source_head"], "candidate_tree": policy["source_tree"],
                 "baseline_commit": policy["runtime"]["baseline_sha"],
                 "workspace_identity": policy["workspace"],
                 "runtime_identity": policy["runtime_identity"],
                 "qualification_run_id": qualification_run_id,
                 "target_identity": policy["target_identity"],
                 "policy_digest": policy_digest,
                 "policy_revision": policy["policy_revision"],
                 "authority_epoch": policy["authority_epoch"],
                 "delegation_revision": policy["delegation_revision"],
                 "resource_scope": policy["resource_scope"],
                 "trusted_key_pins": policy["trusted_key_pins"],
                 "principal_identity": principal,
                 "session_identity": session["session_id"],
                 "capability": "lifecycle.release.prepare",
                 "purpose": host.PURPOSE,
                 "artifact_identity": "release-preparation",
                 "artifact_digest": policy["runtime"]["source_sha256"],
                 "expires_at": expires,
                 "operation_id": operation_id,
                 "grant_identity": str(grant_identity),
                 "revocation_state": "active",
                 "production_access": False,
             }}
    return value, expires


def current(conn, row, binding, scope, *, release_lease=None):
    machine = binding["machine"]
    observed, _ = session_binding(conn, row["owner_id"], machine["session_id"], scope,
                                  authority._trust(conn, release_lease=release_lease))
    return observed == machine and binding["owner"] == row["owner_id"] and binding["versions"] == []


def expires_at(now, session_expiry):
    end = harness._parse_iso(session_expiry)
    if end is None or end <= now:
        _deny()
    return min(end, now + timedelta(minutes=10)).isoformat()


def revoke_terminal(grant_id):
    """Run-owned terminal cleanup; no arbitrary principal selector or grant replay.

    The controller may call this only after disposing of the separately scoped
    recovery obligation. Revocation is deliberately not part of an active
    cutover transaction. The backend owns the principal/session transition.
    """
    import re
    from ..db.connection import read_connection
    if (os.environ.get("POCKETLAB_PROCESS_ROLE") != "coordinated-promotion-controller"
            or not isinstance(grant_id, str) or not re.fullmatch(r"[a-f0-9]{32}", grant_id)):
        _deny()
    policy, fingerprint = host.approved()
    principal = os.environ.get(harness.HARNESS_BOOTSTRAP_PRINCIPAL_ENV)
    if principal != "qli-runtime-" + q.public_summary()["run_id"]:
        _deny()
    with read_connection() as conn:
        row = conn.execute("SELECT owner_id,state,binding_json FROM lite_lifecycle_release_execution WHERE grant_id=?",
                           (grant_id,)).fetchone()
        if not row or row["state"] not in ("committed", "rehearsed", "failed", "revoked"):
            _deny()
        binding = json.loads(row["binding_json"])
        machine = binding.get("machine", {})
        if (row["owner_id"] != principal or binding.get("authority_type") != "qualification_machine"
                or machine.get("principal_id") != principal or machine.get("run_id") != q.public_summary()["run_id"]
                or machine.get("policy_digest") != fingerprint
                or binding.get("release_preparation", {}).get("source_commit") != policy["source_head"]):
            _deny()
    # Existing one-shot principal admission means a terminal grant cannot be
    # used to admit another operation while the credential is being revoked.
    result = harness.revoke_principal(principal, reason_code="qualification_terminal_cleanup")
    if result.get("enabled"):
        _deny()
    return {"status": "revoked", "principal_id": principal, "production_execution": False}
