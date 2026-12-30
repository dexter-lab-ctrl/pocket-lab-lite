"""Declarative descriptions and receipt interpretation. No native dispatch."""
from __future__ import annotations

from assurance_catalog import LANES
from assurance_inputs import cleanup_state, isolated, outcome, parse_json, read_owned
from assurance_source import digest
from assurance_trace import Scope, capture, observe, opaque, project, require
from assurance_results import records

# Existing isolated scenario key, identity or invariant, steady state, workload,
# owner recovery, exercising fixture. None means there is no isolated scenario.
EXPERIMENTS = {
    "api-restart": ("owned_api_crash_recovery", "INV-09", "Owned API ready", "Restart owned API once",
                    "Wait for API readiness", "tests/dev/test_assurance_experiments.py"),
    "worker-restart": ("owned_worker_crash_recovery", "INV-02", "Owned worker ready", "Restart owned worker once",
                       "Check replacement and agent heartbeat", "tests/dev/test_assurance_experiments.py"),
    "agent-restart": ("owned_agent_crash_recovery", "INV-07", "Bound agent and supervisor", "Interrupt the marked agent group",
                      "Observe replacement and heartbeat", "tests/dev/test_assurance_experiments.py"),
    "nats-restart": ("nats_restart_reconnect", "INV-02", "Isolated JetStream ready", "Restart disposable broker",
                     "Require JetStream and agent reconnect", "tests/backend/test_lite_command_attention_audit_idempotency.py"),
    "webdav-503": ("webdav_503_retry", "INV-02", "Private destination ready", "One unavailable PUT",
                   "Check bounded retry and original bytes", "tests/dev/test_assurance_experiments.py"),
    "denial": ("destination_authorization_negative", "INV-01", "Bound destination", "Reject unknown destination",
               "Require rejection and unchanged destination", "tests/backend/test_lite_harness.py"),
    "delayed-view": (None, "INV-04", "Read only view", "Delay current trust observation",
                     "Rerender with fresh evidence", "src/lite/components/TrustedLifecyclePanel.test.jsx"),
    "migration-abort": (None, "INV-06", "Empty private store", "Fail a migration transaction",
                        "Verify rollback before valid migration", "tests/backend/test_lite_sqlite_migrations.py"),
    "newer-write": (None, "INV-05", "Interrupted simulation", "Commit after promoted image",
                    "Refuse restore and retain checkpoint", "tests/backend/test_lite_backend_runtime_promotion.py"),
}
REQUIRES = ("fixed-disposable-owner", "exact-source-run", "private-root", "independent-authorization",
            "capacity-and-claim", "known-process-identity", "verified-steady-state")
STOP = ("identity-change", "lost-authority", "unknown-capacity", "unrelated-effect", "deadline",
        "unexpected-result", "uncertain-cleanup")


def describe(key):
    scenario, rule, steady, workload, recovery, test = EXPERIMENTS[key]
    lane = next(item for item in LANES if item.id == "isolated")
    return dict(id=key, version=1, scenario=scenario, invariant=rule, steady=steady,
                workload=workload, recovery=recovery, test=test, target="disposable-fixture",
                prerequisites=list(REQUIRES), stop=list(STOP), concurrency=1, attempts=1,
                fixture_timeout_seconds=45, dispatch=False,
                cleanup="Original owner only. Retain evidence and claim on uncertainty.",
                evidence="assurance-trace/v1 and assurance-results/v1",
                native="OWNER_ONLY_DEFERRED" if scenario else "UNSUPPORTED",
                owner_route=lane.task if scenario else None)


def receipt(root, key, run, candidate):
    """Observe an existing run. A scenario label alone cannot establish recovery."""
    require(key in EXPERIMENTS and EXPERIMENTS[key][0] is not None)
    raw = read_owned(root, "isolated", run)
    doc = parse_json(raw)
    isolated(doc, run)
    from assurance_source import resolve
    commit, tree = resolve(root, candidate)
    return interpret(key, run, raw, doc, commit, tree)


def interpret(key, run, raw, doc, commit, tree):
    """Interpret the same retained bytes used by M09. No additional owner call."""
    require(key in EXPERIMENTS and EXPERIMENTS[key][0] is not None)
    scenario = EXPERIMENTS[key][0]
    require(commit == doc["candidate_sha"])
    scenarios = doc["scenarios"]
    baseline = scenarios.get("exact_candidate_runtime", {})
    scoped = baseline.get("status") == "PASS" and all(baseline.get(n) == commit
        for n in ("api", "worker", "node_agent", "supervisor"))
    actual = scenarios.get(scenario, {})
    reported = outcome(actual.get("status", "NOT_ASSESSED"))
    if key in ("api-restart", "worker-restart", "agent-restart"):
        observed = actual.get("old_pid_owned") is True and actual.get("new_pid_observed") is True
    elif key == "nats-restart":
        observed = actual.get("jetstream_after_restart") is True and actual.get("agent_heartbeat_after_restart") is True
    elif key == "webdav-503":
        observed = actual.get("terminal_status") in ("completed", "partial_storage_limit")
    else:
        observed = actual.get("rejected_status") == 422
    resources = scenarios.get("resource_budget", {})
    cleanup = cleanup_state(doc)
    recovery = "OBSERVED" if scoped and observed and reported == "PASS" else "PARTIAL"
    scope = Scope(run, opaque(scenario), 1, "isolated", "disposable", commit, tree, digest(raw))
    with capture(scope, ("runner", "recovery", "cleanup")):
        observe(scope, "runner", outcome(doc["status"]), case=scenario)
        observe(scope, "recovery", recovery, reason="CHECKPOINT")
        observe(scope, "cleanup", cleanup, reason="CHECKPOINT", case=scenario)
        trace = project()
    row = records("isolated", scope.case, reported, stage="scenario", trace=trace["identity"])
    return dict(baseline="OBSERVED" if scoped else "UNKNOWN", workload=outcome(doc["status"]),
                fault="OWNER_REPORTED" if actual else "UNOBSERVED", scenario=row,
                recovery=recovery, cleanup=cleanup, resources=outcome(resources.get("status", "UNKNOWN")),
                stop="RETAIN_INCOMPLETE" if cleanup != "PASS" else "REVIEW_OWNER_RECEIPT",
                trace=trace, authority="UNASSESSED", duplicate_effects="UNOBSERVED")


def catalog(root, args, command):
    from assurance_plan import schema
    key = args.experiment
    require(key is None or key in EXPERIMENTS)
    require(not args.run or (key and command == "experiments:describe"))
    rows = [describe(key)] if key else [describe(k) for k in sorted(EXPERIMENTS)]
    result = dict(schema_version="assurance-experiments/v1", command=command, experiments=rows,
                  execution_authorization=False)
    schema(root, "experiments", result)
    if args.run:
        return dict(command=command, catalog=result, observation=receipt(root, key, args.run, args.candidate),
                    execution_authorization=False)
    return result
