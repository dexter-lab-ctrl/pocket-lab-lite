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
