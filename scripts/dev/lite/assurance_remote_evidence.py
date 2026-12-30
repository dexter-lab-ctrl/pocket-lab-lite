"""Interpret fixed receipts. Missing controls, attempts and authority remain explicit."""
from __future__ import annotations

from datetime import datetime, timezone

from assurance_inputs import SECURITY, outcome, parse_json, read_owned
from assurance_plan import schema
from assurance_results import adapt, records
from assurance_security import bundle, project, utc
from assurance_source import DIGEST, canonical, digest
from assurance_trace import Scope, capture, observe, require, snapshot
from security_assurance_runtime_tunnel import suite_route

FACTS = ("worktree", "qualification_environment", "test_auth_bypass", "qualification_owner",
         "destructive_gate", "api_health", "api_ready", "caddy", "nats", "jetstream",
         "worker_process", "resource_guard")


def transport(root, parent, child, reg, suite, scope):
    """A checksum associates the observation with a child. It never establishes device trust."""
    from assurance_source import read
    value = child["runtime_tunnel"]
    require(value.get("sanitized") is True)
    if "lease_v1" not in value:
        return dict(state="BLOCKED" if value.get("status") == "BLOCKED" else "UNBOUND",
                    cleanup="UNKNOWN", continuity="UNKNOWN")
    lease = value["lease_v1"]
    require(set(lease) == {"version", "run", "route", "lease", "seconds", "http", "continuity", "cleanup"}
            and type(lease["version"]) is int and lease["version"] == 1 and lease["http"] is False
            and DIGEST.fullmatch(lease["lease"]) and lease["route"] == suite_route(reg["tools"], suite)
            and type(lease["seconds"]) is int and lease["seconds"] == reg["suites"][suite]["maximum_seconds"]
            and lease["continuity"] in ("OBSERVED", "LOST")
            and lease["cleanup"] in ("CLOSED", "PENDING", "RECOVERY_REQUIRED"))
    runtime = parent["runtime"]["runtime_id"]
    require(isinstance(runtime, str) and 0 < len(runtime) <= 128 and parent["runtime"]["preflight_status"] == "ready")
    pin = scope["producer"]
    require(pin and pin["adapter"] == digest(read(root, "scripts/dev/lite/security_assurance_toolchain.py"))
            and pin["rules"] == digest(read(root, "security/assurance/semgrep-rules.yml")))
    expected = digest([child["manifest"]["qualification_id"], suite, pin, reg["hashes"],
                       [parent["qualification_id"], runtime]])
    require(lease["run"] == expected and value["status"] in {"READY", "BLOCKED"}
            and value["created_by_harness"] is True and value["raw_addresses_persisted_in_assurance_evidence"] is False)
    state = ("RECOVERY_REQUIRED" if lease["cleanup"] != "CLOSED" else "BLOCKED"
             if value["status"] == "BLOCKED" or lease["continuity"] != "OBSERVED" else "OBSERVED")
    return dict(state=state, receipt=digest(lease), target=digest(runtime), route=lease["route"],
                cleanup=lease["cleanup"], continuity=lease["continuity"])


def checkpoints(root, item, suite, lease, scope):
    pair = item.get("observations_v1")
    if pair is None:
        return None
    schema(root, "checkpoints", pair)
    before, after = pair["before"], pair["after"]
    for sample in (before, after):
        if sample is None:
            continue
        require(sample["suite"] == suite and set(sample["facts"]) == set(FACTS))
        require(all(sample["facts"][k] is True for k in
                    ("qualification_environment", "api_ready", "worker_process", "resource_guard")))
        require(sample["opa_ready"] is None if suite == "adversarial" else sample["opa_ready"] is True)
    same = bool(after and before["prepared"] and before["prepared"] == after["prepared"])
    if item.get("scope_v1") == "OBSERVED":
        require(after is not None and before["prepared"] == after["prepared"])
    linked = bool(same and lease["state"] == "OBSERVED" and scope["linked"]
                  and item.get("scope_v1") == "OBSERVED")
    return dict(route="signed-loopback", role="security-assurance-runner", prepared_pair=linked,
                before=before, after=after, physical_device=None, ordinary_origin=None,
                execution_authorization=False)


def security(root, reg, source, key, suite):
    require(SECURITY.fullmatch(key) and suite in reg["suites"])
    raw = read_owned(root, "security", key)
    parent = parse_json(raw)
    native = adapt(root, "security", key, raw)
    meta = native["meta"]
    require(meta["commit"] == source["candidate_commit"] and meta["tree"] == source["candidate_tree"]
            and meta["tree"] and source["checkout"] == "MATCH" and source["workspace_state"] == "CLEAN"
            and parent["runtime"]["revision_sha"] == meta["commit"]
            and parent["identity"]["target_scope"] == "local_server_host_only"
            and parent["identity"]["profile"] == "security-assurance-runner"
            and parent["identity"]["purpose"] == "security.assurance"
            and utc(parent["started_at"]) <= utc(parent["completed_at"]) <= datetime.now(timezone.utc)
            and all(parent["registry_hashes"].get(k) in (v, "sha256:" + v) for k, v in reg["hashes"].items()))
    facts = parent.get("preflight_v1")
    if facts is not None:
        require(set(facts) == {"version", "suite", "facts"} and type(facts["version"]) is int
                and facts["version"] == 1 and facts["suite"] == "smoke" and set(facts["facts"]) == set(FACTS)
                and all(v is None or type(v) is bool for v in facts["facts"].values()))
    phone = parent["phone_runs"].get(suite, {})
    require(phone.get("suite_id") in (None, suite))
    run_id, operation = phone.get("run_id"), phone.get("worker_operation_id")
    receipt = None
    if run_id:
        import re
        require(isinstance(run_id, str) and re.fullmatch("assurance-[0-9a-f]{32}", run_id))
        require(operation in (None, run_id))
        if operation and phone.get("revision_sha") == meta["commit"] and phone.get("suite_id") == suite:
            receipt = digest([key, suite, run_id, meta["commit"]])
    report = dict(owner="unified", run=digest(key), receipt=digest(raw), suite=suite,
                  worker_receipt=receipt, policy_revision=None, runtime_artifact=None,
                  scenario_version="1.1.0", registry=digest(reg["hashes"]),
                  worker=outcome(phone.get("status", "NOT_RUN")), cleanup=outcome(parent["cleanup"]["status"]),
                  smoke_preflight=facts, observed=parent["completed_at"], health=native["health"],
                  transport=None, assessment="NOT_ASSESSED", verified=False, qualified=False,
                  original_attempt=None, retries=None, effects=None, physical_identity=None,
                  limitations=["NO_EFFECT_PROOF", "ATTEMPTS_UNOBSERVED", "DEVICE_UNOBSERVED"])
    if suite == "smoke" or suite not in parent["toolchain_suites"]:
        return report
    item = parent["toolchain_suites"][suite]
    data, proof = bundle(item["qualification_id"], suite, transport=True)
    require(item["members_sha256_v1"] == proof)
    projected = project(root, reg, key, suite, raw, data, proof)
    scope = projected["scope"]
    lease = transport(root, parent, data, reg, suite, scope)
    continuity = item.get("scope_v1")
    require(continuity in (None, "OBSERVED", "INCOMPLETE"))
    observations = checkpoints(root, item, suite, lease, scope)
    if observations and observations["prepared_pair"]:
        prepared = observations["before"]["prepared"]
        report.update(runtime_artifact=prepared["artifact"], policy_revision=prepared["policy"])
    report.update(observations=observations, transport=lease, contributor=scope["receipt"], external=scope["state"],
                  signed_preflights=continuity or "UNKNOWN",
                  controls_ref=digest(projected["assessment"]), findings=projected["counts"],
                  scenarios=projected["scenarios"], tools=projected["tools"])
    if lease["state"] != "OBSERVED" or not scope["linked"] or continuity != "OBSERVED":
        report["limitations"].append("EVIDENCE_INCOMPLETE")
    if lease["cleanup"] != "CLOSED" or report["cleanup"] != "PASS":
        report["limitations"].append("RECOVERY_REQUIRED")
    return report


def device(root, source, kind, key, prior=None):
    from assurance_performance import compare, load
    require(kind in {"physical", "android", "isolated", "controller"})
    value = load(root, kind, key)
    schema(root, "performance", value)
    require(value["commit"] == source["candidate_commit"] and value["tree"] == source["candidate_tree"]
            and value["tree"] and source["checkout"] == "MATCH" and source["workspace_state"] == "CLEAN")
    other = None
    if prior:
        require(prior != key)
        other = load(root, kind, prior)
        schema(root, "performance", other)
    association = None
    if kind == "controller":
        from assurance_inputs import controller
        raw = read_owned(root, kind, key)
        require(digest(raw) == value["receipt"])
        native, _, _, contract, plan = controller(root, parse_json(raw), key)
        association = dict(contract=contract, plan=plan, cleaned=native["cleaned"],
                           ownership="RETAINED_ONLY", execution_authorization=False)
    return dict(owner=kind, controller=association, receipt=value["receipt"], run=value["run"], artifact=value["artifact"],
                perspective=value["context"]["lane"], status=value["status"], cleanup=value["cleanup"],
                measurements=value["metrics"], attempts=value["attempts"], missing=value["missing"],
                comparison=compare(value, other) if prior or kind == "android" else None,
                assessment="NOT_ASSESSED", verified=False, qualified=False)


def fixture_attempt(intent, realm, number):
    """Summarize a completed local double. No input from files, CLI or a remote client."""
    from assurance_remote_fixture import Realm, assertion
    require(type(realm) is Realm and realm.state == "CLOSED" and realm.revoked and realm.proof)
    b, proof = realm.scope, realm.proof
    require(intent["schema_version"] == "assurance-remote/v1" and intent["execution_authorization"] is False
            and intent["approval"] == "NOT_ISSUED"
            and digest({k: v for k, v in intent.items() if k != "intent_id"}) == b.intent)
    require(b.intent == intent["intent_id"] and b.scenario in intent["scenarios"]
            and b.lane == intent["perspective"]["id"] and b.tree == intent["tree"]
            and b.commit == intent["commit"] and realm.cleanup == digest([b.key, proof["after"], "absent"])
            and proof["baseline"] == realm.baseline and realm._read() is None)
    case = digest([b.intent, b.scenario, b.lane, b.seed, b.realm])
    scope = Scope(b.run, case, number, "fixture", "fixture", b.commit, b.tree,
                  digest([b.key, number, proof, realm.cleanup]), plan=intent["plan"])
    status = assertion(proof["positive"], proof["denied"], proof["before"], proof["after"])
    require(status == proof["outcome"])
    with capture(scope, ("runner", "assertion", "cleanup")):
        observe(scope, "runner", case=case)
        observe(scope, "assertion", status, case=case, expected=proof["before"], observed=proof["after"])
        observe(scope, "cleanup", "PASS", case=case)
        timeline = snapshot()
    row = records("invariants", case, status, attempt=number, stage="scenario",
                  reason="AssertionError" if status == "FAIL" else None,
                  trace=timeline["identity"] if timeline else None, detail=scope.receipt)
    return dict(binding=b.key, scope=vars(scope), result=row, cleanup=realm.cleanup,
                observations=dict(proof), timeline=timeline, execution_authorization=False)


def series(attempts):
    """Keep every original M05 result. A later success cannot erase an earlier failure."""
    require(0 < len(attempts) <= 8 and len(canonical(attempts)) <= 120000)
    first = attempts[0]["scope"]
    seen = set()
    for index, attempt in enumerate(attempts, 1):
        scope, result = attempt["scope"], attempt["result"]
        require(all(scope[k] == first[k] for k in ("run", "case", "commit", "tree", "plan"))
                and scope["target"] == "fixture" and scope["attempt"] == result["attempt"] == index
                and result["case"] == first["case"] and scope["receipt"] not in seen
                and scope["receipt"] == digest([attempt["binding"], index, attempt["observations"], attempt["cleanup"]])
                and attempt["observations"]["outcome"] == result["native"]
                and result["trace"] and result["trace"] == attempt["timeline"]["identity"]
                and attempt["timeline"]["scope"] == scope
                and attempt["execution_authorization"] is False)
        seen.add(scope["receipt"])
    return dict(original=attempts[0]["result"], retries=[r["result"] for r in attempts[1:]],
                retained_failure=any(r["result"]["status"] == "FAIL" for r in attempts),
                evidence=digest(attempts), perspective="fixture", execution_authorization=False,
                native_qualified=False)
