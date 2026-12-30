"""Reviewed associations to existing scenarios. These are coverage requirements, never argv."""
from __future__ import annotations

from assurance_controls import EDITION, MAPPING
from assurance_experiments import EXPERIMENTS
from assurance_invariants import INVARIANTS
from assurance_source import digest
from assurance_trace import require

# Name, positive control, negative observation and state to retain.
PACKS = {
    "access": ("Identity and access", "Read the owned object", "Foreign role denied with unchanged object"),
    "fleet": ("Fleet and invitations", "Accept a bound invitation once", "Reject reuse without another enrollment"),
    "policy": ("Policy and approvals", "Current scoped decision", "Expired scope denied without a new grant"),
    "command": ("Command integrity", "One acknowledged effect", "Duplicate delivery leaves one receipt"),
    "browser": ("PWA and offline", "Fresh same-origin view", "Revoked context cannot reuse protected state"),
    "transport": ("Proxy and listeners", "Expected route and identity", "No proof forwarding or unintended exposure"),
    "supply": ("Source and artifacts", "Known manifest matches", "Mismatched bytes cannot authorize activation"),
    "recovery": ("Durable recovery", "Current committed generation", "Old restore cannot replace newer writes"),
    "resource": ("Resource admission", "Within-budget observation", "Refuse missing capacity without work"),
    "evidence": ("Evidence integrity", "Current scoped receipt", "Unbound evidence cannot establish a pass"),
}

# Each scenario occurs once. Additional perspectives are obligations, never extra cases.
# Pack, components, perspectives, scenario IDs.
GROUPS = (
    ("access", "FastAPI OPA", "S3", "harness-default-off harness-auth-boundary adversarial-negative-auth-probes"),
    ("access", "FastAPI Access OPA", "S2 S4", "authorization-resource-boundary"),
    ("access", "FastAPI Recovery SQLite", "S2 S4", "recovery-object-authorization"),
    ("access", "FastAPI Apps Worker", "S3 S4", "app-install-authority-boundary"),
    ("access", "PWA Access", "S2 S4", "webauthn-challenge-boundary webauthn-origin-rpid-mismatch"),
    ("fleet", "Fleet FastAPI SQLite", "S3 S4", "device-invite-replay-and-misbinding"),
    ("fleet", "Fleet Agent Supervisor", "S2 S5", "remote-access-truthfulness"),
    ("policy", "OPA Rules", "S3", "policy-readiness"),
    ("policy", "OPA Rules SQLite", "S3 S4", "approval-continuation-replay temporary-exception-scope-bypass"),
    ("policy", "OPA Rules Recovery", "S3 S6", "policy-known-good-recovery"),
    ("command", "NATS JetStream Worker", "S3", "control-plane-ownership"),
    ("command", "NATS JetStream Worker SQLite", "S3 S6",
     "nats-command-replay-integrity worker-reconnect-command-integrity duplicate-operation-flood"),
    ("browser", "PWA Caddy FastAPI", "S2", "browser-origin-control-plane-bypass browser-network-egress-contract service-worker-version-integrity cookie-security-posture"),
    ("browser", "PWA Access FastAPI", "S2 S4", "owner-session-lifecycle pwa-offline-secret-retention cross-origin-session-abuse csrf-protected-mutation websocket-auth-boundary"),
    ("transport", "Caddy FastAPI", "S2 S3", "caddy-proof-strip proxy-header-trust-confusion hidden-route-and-debug-surface"),
    ("transport", "Caddy", "S2", "tls-identity-drift"),
    ("transport", "Caddy Termux", "S2 S5", "tailnet-service-exposure"),
    ("transport", "Android Termux PM2 Agent Supervisor", "S5", "android-termux-host-hardening"),
    ("transport", "Termux FastAPI", "S1 S5", "runtime-env-secret-boundary"),
    ("supply", "Release Apps", "S1", "release-artifact-tamper dependency-confusion-and-lock-integrity app-package-provenance"),
    ("supply", "Release FastAPI", "S1 S3", "source-boundaries threat-model-integrity attack-path-inventory"),
    ("recovery", "SQLite Recovery", "S6", "restore-transaction-integrity backup-confidentiality-integrity"),
    ("recovery", "FastAPI SQLite", "S6", "malformed-api-state-machine"),
    ("resource", "FastAPI Worker NATS Agent Supervisor PM2 Termux", "S3 S5", "runtime-readiness"),
    ("resource", "FastAPI Worker", "S6", "rate-limit-and-admission-resilience slow-client-resource-exhaustion"),
    ("evidence", "Evidence Worker SQLite", "S3", "evidence-redaction security-projection audit-event-attribution"),
    ("evidence", "Evidence", "S1 S6", "security-evidence-poisoning"),
    ("evidence", "Evidence PWA", "S1 S2", "unicode-log-and-ui-injection"),
)

# Representative offline adapters, M06 rule, optional related M07 experiment.
FIXTURES = {
    "authorization-resource-boundary": ("S4", "scoped-read", "INV-01", "denial"),
    "device-invite-replay-and-misbinding": ("S4", "one-use", "INV-03", None),
    "temporary-exception-scope-bypass": ("S4", "expiry", "INV-03", None),
    "nats-command-replay-integrity": ("S6", "one-effect", "INV-02", "nats-restart"),
    "restore-transaction-integrity": ("S6", "newer-write", "INV-05", "newer-write"),
}


def associations(scenarios, lanes):
    result = {}
    for pack, components, views, names in GROUPS:
        require(pack in PACKS and set(views.split()) <= set(lanes) and components)
        for name in names.split():
            require(name not in result and name in scenarios)
            result[name] = (pack, components.split(), views.split())
    require(result.keys() == scenarios.keys() and {r[0] for r in result.values()} == PACKS.keys())
    for name, (lane, _, rule, experiment) in FIXTURES.items():
        require(lane in result[name][2] and rule in INVARIANTS
                and (experiment is None or experiment in EXPERIMENTS))
    return result


def applicability(name, lane):
    if name.startswith("webauthn-"):
        return "HUMAN_REVIEW_REQUIRED"
    if name in FIXTURES and FIXTURES[name][0] == lane:
        return "FIXTURE_ONLY"
    return {"S1": "SOURCE_REVIEW", "S2": "ROUTE_EVIDENCE_REQUIRED", "S3": "WORKER_EVIDENCE_REQUIRED",
            "S4": "FIXTURE_UNAVAILABLE", "S5": "NATIVE_EVIDENCE_REQUIRED",
            "S6": "ISOLATION_REQUIRED"}[lane]


def tool_ids(reg, suite, name, lane):
    """Only list contributors compatible with this perspective. Never invoke a mixed suite."""
    row = reg["scenarios"][name]
    ids = []
    for key in row.get("evidence_tools", []):
        spec = reg["tools"][key]
        mode, target = spec["execution_lane"], spec["fixed_target"]
        if suite not in spec["suite_membership"]:
            continue
        if ((lane == "S1" and mode == "dev_pc_static")
                or (lane == "S2" and mode == "dev_pc_live_runtime"
                    and target in {"approved_server_phone_caddy_tls_tunnel", "fixed_caddy_browser_runtime"})
                or (lane == "S3" and mode == "dev_pc_live_runtime" and target == "approved_server_phone_api_tunnel")
                or (lane in {"S3", "S5"} and mode == "server_phone_worker")):
            ids.append(key)
    return sorted(ids)


def coverage(reg, suite, lane=None, scenario=None):
    from assurance_remote import PERSPECTIVES, selected
    index = associations(reg["scenarios"], PERSPECTIVES)
    names = selected(reg, suite)
    require(lane is None or lane in PERSPECTIVES)
    require(scenario is None or scenario in names)
    rows = []
    for name in names:
        pack, components, views = index[name]
        if (scenario and scenario != name) or (lane and lane not in views):
            continue
        spec = reg["scenarios"][name]
        selected_views = [lane] if lane else views
        rows.append(dict(id=name, definition=digest(spec), version="1.1.0", pack=pack, components=components,
                         precondition=spec["precondition"], invariant=spec["expected_invariant"],
                         cleanup=spec["cleanup"], evidence=spec["normalized_evidence"],
                         required=views, adapter=spec["execution"], safety=spec["safety_class"],
                         capability=spec["required_capability"], fixture=FIXTURES.get(name),
                         controls=spec["controls"], paths=spec["attack_paths"], stride=spec["stride"],
                         owasp=spec["owasp"], asvs=[f"v{EDITION}-{code}" for code, _, _, refs, *_ in MAPPING
                                                  if name in refs],
                         tools={key: tool_ids(reg, suite, name, key) for key in selected_views},
                         contributors=sorted(spec.get("evidence_tools", [])),
                         applicability={key: applicability(name, key) for key in selected_views}))
    require(rows)
    return rows


# Exact source links for the property exercised, never commands. Missing entries
# retain the original adapter and explicit evidence gap. One scenario, many views.
PRODUCT = {
    "tailnet-service-exposure": ("security_assurance_360", "runtime_360_uses_only_fixed_runtime_targets", "Forwarded ports leave peer exposure partial"),
    "hidden-route-and-debug-surface": ("security_assurance_360", "runtime_360_uses_only_fixed_runtime_targets", "Diagnostic response classification with doubles"),
    "cross-origin-session-abuse": ("security_assurance_360", "runtime_360_uses_only_fixed_runtime_targets", "Ordinary fixture response only"),
    "slow-client-resource-exhaustion": ("security_assurance_360", "runtime_360_reports_hostile_websocket_as_real_security_finding", "Availability classification only, no load"),
    "malformed-api-state-machine": ("workload_admission", "request_size_limit_rejects_before_operation_or_nats_publish", "Size limit and no publish only"),
    "dependency-confusion-and-lock-integrity": ("security_assurance_360", "runtime_360_deep_provenance_stays_fixed_and_explicit", "Provenance result double only"),
    "runtime-env-secret-boundary": ("security_assurance_360", "runtime_360_deep_provenance_stays_fixed_and_explicit", "Partial evidence classification only"),
    "browser-origin-control-plane-bypass": ("security_assurance_360", "browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets", "Browser source restrictions only"),
    "service-worker-version-integrity": ("security_assurance_360", "browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets", "Origin check source only, version proof pending"),
    "pwa-offline-secret-retention": ("security_assurance_360", "browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets", "Adapter scope only, see desktop offline fixture"),
    "threat-model-integrity": ("security_assurance", "redaction_source_boundaries_and_attack_path_mapping", "Registered attack path coverage only"),
    "tls-identity-drift": ("dev/assurance_remote_transport", "advanced_transport_keeps_certificate_and_name_checks", "SNI and TLS failure with a transport double"),
    "security-evidence-poisoning": ("dev/assurance_remote", "advanced_product_xml_retains_initial_failure", "Reader binding and first failure"),
    "websocket-auth-boundary": ("security_assurance_360", "runtime_360_reports_hostile_websocket_as_real_security_finding", "Finding classification with transport doubles"),
    "browser-network-egress-contract": ("security_assurance_360", "browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets", "Adapter scope only"),
    "app-package-provenance": ("security_assurance_360", "runtime_360_deep_provenance_stays_fixed_and_explicit", "Missing registered artifact remains unassessed"),
    "unicode-log-and-ui-injection": ("security_f11_events_contract", "security_f11_sse_payload_is_bounded_and_sanitized", "Bounded event output only"),
    "duplicate-operation-flood": ("workload_admission", "advanced_admission_does_not_run_cancelled_queue_entry", "Single bounded queue only"),
    "audit-event-attribution": ("command_attention_audit_idempotency", "assurance_event_delivery_state", "Projection and audit cardinality"),
    "worker-reconnect-command-integrity": ("security_assurance", "run_lease_checkpoint_and_resume_keep_one_run_id", "Domain checkpoint only"),
    "authorization-resource-boundary": ("policy_approvals_p3_1", "advanced_operator_object_scope", "Own and foreign approval reads"),
    "device-invite-replay-and-misbinding": ("fleet_multi_role_invites_governance", "advanced_invite_transition", "Sequential enrollment and audit"),
    "cookie-security-posture": ("identity_rules_authorization", "advanced_session_revocation", "Secure, strict session cookie"),
    "harness-default-off": ("harness", "default_off_and_production_startup_are_fail_closed", "Startup flags"),
    "harness-auth-boundary": ("security_assurance", "profile_has_assurance_capabilities_without_generic_authority", "Profile boundary"),
    "adversarial-negative-auth-probes": ("security_assurance_controls", "negative_auth_probe_is_fixed_and_never_sends_authority_material", "Fixed adapter only"),
    "app-install-authority-boundary": ("identity_rules_authorization", "catalog_policy_unavailable_fails_closed_before_nats", "No submission on policy outage"),
    "recovery-object-authorization": ("harness", "recovery_authorize_issues_and_consumes_one_use_receipt", "Receipt only, human object access open"),
    "webauthn-challenge-boundary": ("identity_passkeys_rules_p1", "passkey_login_replay_counter_and_step_up_are_server_recorded", "Fixture ceremony only"),
    "webauthn-origin-rpid-mismatch": ("identity_passkeys_rules_p1", "owner_claim_wrong_origin_and_existing_owner_fail_closed", "Origin fixture only"),
    "remote-access-truthfulness": ("devices_durable_enrollment", "missing_live_snapshot_retains_enrollment_and_projects_offline", "Device projection only"),
    "policy-readiness": ("policy_opa_readiness", "wait_for_opa_revision_tolerates_transient_restart", "Revision readiness"),
    "policy-known-good-recovery": ("policy_opa_readiness", "state_repair_restores_database_known_good", "Supervisor database repair"),
    "approval-continuation-replay": ("policy_approvals_p3_1", "app_remove_approval_is_exact_app_action_revision_and_single_use", "Action and revision fence"),
    "temporary-exception-scope-bypass": ("policy_approvals_p3_1", "advanced_exception_expiry", "Contract, actor and exact expiry"),
    "control-plane-ownership": ("security_assurance", "worker_command_is_bound_to_durable_runtime_envelope", "Worker envelope"),
    "nats-command-replay-integrity": ("security_assurance", "advanced_terminal_redelivery", "Worker domain and SQLite terminal, broker separate"),
    "owner-session-lifecycle": ("identity_rules_authorization", "advanced_session_revocation", "Logout and stale session read"),
    "csrf-protected-mutation": ("identity_rules_authorization", "identity_http_session_requires_csrf_for_writes", "HTTP application boundary"),
    "caddy-proof-strip": ("security_assurance_controls", "caddy_probe_requires_harness_namespace_denial", "Proxy decision with transport doubles"),
    "proxy-header-trust-confusion": ("harness", "bootstrap_rejects_wrong_key_and_forwarded_transport", "Direct request guard"),
    "android-termux-host-hardening": ("runtime_identity", "advanced_signed_preflight_projects_only_current_source", "Prepared process identity only"),
    "release-artifact-tamper": ("release_provenance", "advanced_provenance_is_bound_to_candidate", "Qualification provenance only"),
    "source-boundaries": ("security_assurance", "redaction_source_boundaries_and_attack_path_mapping", "Source contract"),
    "attack-path-inventory": ("security_assurance", "redaction_source_boundaries_and_attack_path_mapping", "Path classification"),
    "restore-transaction-integrity": ("backend_runtime_promotion", "interrupted_cutover_requires_fresh_recovery_and_preserves_checkpoint", "Private cutover simulation"),
    "backup-confidentiality-integrity": ("recovery", "restore_point_metadata_is_bounded_and_media_paths_fail_closed", "Metadata only"),
    "runtime-readiness": ("security_assurance", "preflight_distinguishes_pm2_online_from_api_readiness", "Process versus service readiness"),
    "rate-limit-and-admission-resilience": ("workload_admission", "reservation_overload_returns_503_without_run_or_publish", "Admission only"),
    "evidence-redaction": ("security_assurance", "redaction_source_boundaries_and_attack_path_mapping", "Redaction contract"),
    "security-projection": ("security_worker_sqlite_commit", "terminal_finalizer_fails_closed_when_sqlite_write_is_missing", "Durable completion fence"),
}
NEEDS = {
    "S1": "Pinned checkout, dependency and artifact provenance",
    "S2": "Approved ordinary Caddy origin, certificate and browser context",
    "S3": "Direct signed scope, runtime, revision and worker receipt",
    "S4": "No native disposable identity, resource and revocation owner",
    "S5": "Fresh physical role, approved device, artifact and bounded workload",
    "S6": "Private Dev-PC process, state root, claim and cleanup owner",
}


def product_link(name):
    if name not in PRODUCT:
        return None
    module, test, property_name = PRODUCT[name]
    path = (f"tests/dev/test_{module[4:]}.py" if module.startswith("dev/") else
            f"tests/backend/test_lite_{module}.py")
    return dict(path=path, symbol="test_" + test,
                property=property_name)


# Only existing M07 keys. Related recovery is not proof of a domain effect.
RECOVERY = {
    "nats-command-replay-integrity": ("nats-restart",),
    "worker-reconnect-command-integrity": ("worker-restart", "nats-restart"),
    "restore-transaction-integrity": ("newer-write", "migration-abort"),
}


def progression(reg, cases):
    from assurance_remote import PERSPECTIVES
    require(set(PRODUCT) <= reg["scenarios"].keys() and NEEDS.keys() == PERSPECTIVES.keys()
            and OBSERVATIONS.keys() <= PRODUCT.keys() and RECOVERY.keys() <= reg["scenarios"].keys())
    rows = {}
    for row in cases:
        name, required = row["id"], row["required"]
        levels = sorted({PERSPECTIVES[key][3] for key in required})
        product = product_link(name)
        native = ("HUMAN_REVIEW_REQUIRED" if name.startswith("webauthn-") else
                  "ISOLATED_ONLY" if "S6" in required else
                  "OWNER_ONLY_DEFERRED" if "S4" in required else
                  "SOURCE_ONLY" if required == ["S1"] else "OBSERVATION_REQUIRED")
        recovery = RECOVERY.get(name, ())
        require(not recovery or "S6" in required and set(recovery) <= EXPERIMENTS.keys())
        rows[name] = dict(pack=row["pack"], levels=levels, required=required, native=native,
                          experiments={key: EXPERIMENTS[key][0] for key in recovery},
                          definition=row["definition"], product=product,
                          components=row["components"], adapter=row["adapter"],
                          owners={key: PERSPECTIVES[key][5] for key in required},
                          expected=OBSERVATIONS.get(name),
                          memory=row["fixture"][1] if row["fixture"] else None,
                          proof="SOURCE_LINK_ONLY" if product else "NO_PRODUCT_LINK",
                          assessed=False)
    return dict(schema_version="assurance-progression/v1", registry=digest(reg["hashes"]),
                tools=len(reg["tools"]), prerequisites=NEEDS, cases=rows,
                execution_authorization=False, independently_accepted=False)


# The non-mutating observation is compared with the state immediately after
# the positive control. A committed transition must also change the baseline.
OBSERVATIONS = {
    "nats-command-replay-integrity": ("terminal_unchanged", "one_effect"),
    "authorization-resource-boundary": ("approval_read_forbidden", "unchanged"),
    "device-invite-replay-and-misbinding": ("used", "one_effect"),
    "temporary-exception-scope-bypass": ("expired", "unchanged"),
    "owner-session-lifecycle": ("signed_out", "one_effect"),
}


def product_definition(root, name):
    from assurance_remote import POLICY
    from assurance_source import read
    require(name in OBSERVATIONS)
    link = product_link(name)
    paths = (link["path"], "tests/backend/conftest.py", "scripts/dev/lite/assurance_remote_cases.py",
             "scripts/dev/lite/assurance_trace.py", "security/assurance/scenarios.yaml", POLICY)
    return digest([name, link, OBSERVATIONS[name], [digest(read(root, path)) for path in paths]])
