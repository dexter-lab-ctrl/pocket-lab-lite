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


def checkpoints(root, parent, item, suite, lease, scope):
    pair = item.get("observations_v1")
    if pair is None:
        return None
    schema(root, "checkpoints", pair)
    before, after = pair["before"], pair["after"]
    require(pair["binding"] == digest([parent["qualification_id"], item["qualification_id"], suite,
                                      parent["runtime"], parent["registry_hashes"], item["members_sha256_v1"],
                                      item.get("scope_v1"), before, after]))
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
    observations = checkpoints(root, parent, item, suite, lease, scope)
    if observations and observations["prepared_pair"]:
        prepared = observations["before"]["prepared"]
        report.update(runtime_artifact=prepared["artifact"], policy_revision=prepared["policy"])
    report.update(observations=observations, transport=lease, contributor=scope["receipt"], external=scope["state"],
                  signed_preflights=continuity or "UNKNOWN",
                  controls_ref=digest(projected["assessment"]), findings=projected["counts"],
                  scenarios=projected["scenarios"], tools=projected["tools"])
    if not observations or not observations["prepared_pair"]:
        report["limitations"].append("PREPARED_IDENTITY_UNPROVEN")
    if lease["state"] != "OBSERVED" or not scope["linked"] or continuity != "OBSERVED":
        report["limitations"].append("EVIDENCE_INCOMPLETE")
    if lease["cleanup"] != "CLOSED" or report["cleanup"] != "PASS":
        report["limitations"].append("RECOVERY_REQUIRED")
    return report


def physical_scope(root, doc, value):
    """Interpret an existing M09 Android pair. Its broader role is never an L1 grant."""
    from assurance_source import read
    require(doc["candidate_sha"] == value["commit"] and digest(doc["run_id"]) == value["run"])
    snap = doc["source_snapshot"]["manifest_sha256"]
    require(snap == value["artifact"] and DIGEST.fullmatch(snap))
    profile = doc["auth_profile"]
    facts = dict(role="UNKNOWN", route="UNKNOWN", component_proof="UNKNOWN", device_identity=None,
                 installed_artifact=None, snapshot=snap, observation="CANDIDATE_PAIR_ONLY",
                 execution_authorization=False, ordinary_origin=None, operation_scope="OWNER_ONLY_DEFERRED")
    if "profile" in profile:
        require(profile["profile"] == "qualification-owner + fleet-role-qualifier"
                and profile.get("owner_equivalent") is True and profile.get("test_auth_bypass") is False)
        facts["role"] = "SEPARATE_OWNER_EQUIVALENT"
    scenarios = doc.get("scenarios", {})
    for alias, key in (("transport", "ssh_reverse_transport"), ("tls", "tls_certificate_validation"),
                       ("server_phone", "server_phone_candidate_runtime"),
                       ("secondary_phone", "secondary_phone_candidate_runtime"),
                       ("resources", "resource_budget"), ("production_preservation", "production_preservation")):
        if key in scenarios:
            require(doc[alias] == scenarios[key])
    routes = doc.get("endpoint_classes")
    if routes is not None:
        require(routes == dict(api="ssh-local-forward-to-phone-loopback-https",
                               nats="ssh-reverse-to-dev-pc-loopback",
                               webdav="ssh-reverse-to-dev-pc-loopback-https",
                               control="ssh-reverse-to-dev-pc-local-api-forward"))
        transport = scenarios.get("ssh_reverse_transport", {})
        tls = scenarios.get("tls_certificate_validation", {})
        if transport.get("status") == tls.get("status") == "PASS":
            require(transport["gateway_ports"] is transport["wildcard_bindings"] is False
                    and transport["current_isolated_dev_pc_targets"] is True
                    and tls["global_android_trust_store_modified"] is tls["no_check_certificate_used"] is False
                    and all(tls[k] is True for k in ("verification_enabled", "temporary_ca_scoped",
                                                     "untrusted_ca_rejected", "hostname_mismatch_rejected")))
            facts["route"] = "CANDIDATE_REVERSE_LOOPBACK"
    staged = scenarios.get("candidate_staging", {})
    if staged.get("status") == "PASS":
        require(staged["manifest_sha256"] == snap and staged["candidate_sha"] == value["commit"]
                and staged["synthetic_media_only"] is True and staged["unexpected_symlinks"] is False
                and staged["production_configuration_files"] is False)
    exact = scenarios.get("exact_candidate_runtime", {})
    if exact.get("status") == "PASS":
        require(exact["snapshot_manifest_sha256"] == snap and exact["candidate_sha"] == value["commit"]
                and exact["snapshot_verified_on_server"] is exact["snapshot_verified_on_secondary"] is True)
        # Only repository constants are read. A receipt never chooses a path.
        paths = {"api": "api_fastapi/main.py", "worker": "workers/pocketlab_worker.py",
                 "node_agent": "agents/pocketlab_node_agent.py", "supervisor": "agents/pocketlab_agent_supervisor.py"}
        components = exact["component_source_files"]
        require(components.keys() == paths.keys())
        for role, suffix in paths.items():
            item = components[role]
            path = "pocket-lab-final-structure/runtime/" + suffix
            require(item["path"] == path and item["sha256"] == digest(read(root, path))
                    and item["process"]["owned"] is True)
        if exact.get("process_cwd_run_owned") is True and staged.get("status") == "PASS":
            facts["component_proof"] = "SOURCE_AND_OWNERSHIP_OBSERVED"
    for role, keys in (("server_phone", ("api_process_owned", "worker_process_owned", "api_loopback_only")),
                       ("secondary_phone", ("agent_process_owned", "supervisor_process_owned",
                                            "run_scoped_pm2_home", "synthetic_media_root"))):
        record = doc[role]
        facts[role] = "UNOBSERVED"
        if record.get("status") == "PASS" and all(record.get(k) is True for k in keys):
            require(record["production_pm2_used"] is False and
                    (role != "server_phone" or record["production_api_replaced"] is False))
            facts[role] = "PROCESS_OBSERVED"
    return facts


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
    pair = None
    if kind == "physical":
        raw = read_owned(root, "isolated", key)
        require(digest(raw) == value["receipt"])
        pair = physical_scope(root, parse_json(raw), value)
    recovery = None
    if kind == "isolated":
        raw = read_owned(root, kind, key)
        require(digest(raw) == value["receipt"])
        recovery = isolated_recovery(raw, key, value["commit"], value["tree"])
    if kind == "controller":
        from assurance_inputs import controller
        raw = read_owned(root, kind, key)
        require(digest(raw) == value["receipt"])
        native, _, _, contract, plan = controller(root, parse_json(raw), key)
        association = dict(contract=contract, plan=plan, cleaned=native["cleaned"],
                           ownership="RETAINED_ONLY", execution_authorization=False)
    return dict(owner=kind, controller=association, recovery=recovery, physical_scope=pair,
                receipt=value["receipt"], run=value["run"], artifact=value["artifact"],
                context_pin=digest(value["context"]),
                context_gaps=sorted(k for k, v in value["context"].items() if v is None),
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


def product_observation(root, source, module, symbol, verdict, value):
    """Validate a test-owned projection against local inputs, never against its own labels."""
    from assurance_remote_cases import OBSERVATIONS, product_definition, product_link
    require(isinstance(value, dict) and set(value) == {
        "version", "scenario", "scope", "definition", "clean", "resource", "baseline",
        "positive", "before", "control", "after", "terminal", "cleanup", "trace", "receipt"})
    name = value["scenario"]
    require(type(value["version"]) is int and value["version"] == 1 and name in OBSERVATIONS
            and value["receipt"] == digest({k: v for k, v in value.items() if k != "receipt"}))
    link = product_link(name)
    require(symbol == link["symbol"] and module == link["path"][:-3].replace("/", "."))
    definition = product_definition(root, name)
    scope = Scope(**value["scope"])
    require(scope.owner == scope.target == "fixture" and scope.attempt == 1
            and scope.contract is None and scope.plan is None and value["definition"] == definition
            and scope.case == digest([name, definition, scope.run])
            and scope.receipt == digest([scope.case, definition])
            and scope.commit and scope.tree and scope.commit == source["candidate_commit"]
            and scope.tree == source["candidate_tree"] and source["checkout"] == "MATCH"
            and source["workspace_state"] == "CLEAN" and value["clean"] is True)
    from assurance_remote import PERSPECTIVES
    from assurance_remote_cases import GROUPS
    pack, views = next((key, lanes.split()) for key, _, lanes, names in GROUPS if name in names.split())
    condition, effect = OBSERVATIONS[name]
    require(value["positive"] is None or value["positive"] is True)
    require(value["control"] in (condition, None) and value["cleanup"] in ("PASS", "UNKNOWN")
            and value["terminal"] in ("PASS", "INTERRUPTED", "FAIL"))
    trace = value["trace"]
    linked = False
    if trace is not None:
        from assurance_trace import restore_product, PRODUCT_STAGES
        restored = restore_product(root, scope, trace)
        nodes = restored["nodes"]
        # No implicit API, broker or worker span. Missing stages leave partial evidence.
        if (not restored["rejected"] and not restored["truncated"] and not restored["interrupted"]
                and [n["stage"] for n in nodes] == list(PRODUCT_STAGES)):
            linked = (all(n["refs"].get("case") == digest(scope.case) for n in nodes)
                      and nodes[0]["status"] == "OBSERVED" and nodes[1]["status"] == value["terminal"]
                      and nodes[2]["status"] == value["cleanup"]
                      and nodes[1]["refs"].get("expected") == digest(value["before"])
                      and nodes[1]["refs"].get("observed") == digest(value["after"]))
    for k in ("resource", "baseline", "before", "after"):
        require(value[k] is None or isinstance(value[k], str) and DIGEST.fullmatch(value[k]))
    complete = bool(value["positive"] and value["control"] == condition and value["resource"]
                    and linked and value["baseline"] and value["before"]
                    and value["before"] == value["after"]
                    and (value["baseline"] != value["before"]) == (effect == "one_effect"))
    terminal = outcome(verdict)
    state = ("FAIL" if "FAIL" in (terminal, value["terminal"]) else
             "INTERRUPTED" if value["terminal"] == "INTERRUPTED" else
             "OBSERVED" if complete and value["cleanup"] == terminal == "PASS" else "PARTIAL")
    return dict(scenario=name, property=link["property"], owner=link["path"], run=scope.run,
                symbol=symbol, definition=definition, pack=pack, required=views,
                levels=sorted({PERSPECTIVES[k][3] for k in views}), target="fixture", native=None,
                trace=trace["identity"] if trace else None, trace_linked=linked,
                resource=value["resource"], receipt=value["receipt"],
                positive=value["positive"], control=value["control"], effect=effect if complete else "UNKNOWN",
                baseline=value["baseline"], before=value["before"], after=value["after"],
                assertion=value["terminal"], terminal=terminal, cleanup=value["cleanup"], status=state)


def products(root, source, key):
    from assurance_results import junit
    require(DIGEST.fullmatch(key))
    raw = read_owned(root, "pytest", key)
    require(digest(raw) == key)
    markers = []
    rows = []
    for row in junit(raw, "pytest", products=markers):
        require(len(rows) < 512)
        rows.append(row)
    require(markers)
    items = [product_observation(root, source, *m) for m in markers]
    require(len({i["run"] for i in items}) == len(items))
    failed = any(r["status"] == "FAIL" for r in rows) or any(i["status"] == "FAIL" for i in items)
    from assurance_controls import EDITION, MAPPING, definitions
    from assurance_remote_cases import OBSERVATIONS, FIXTURES
    registry = definitions(root)
    for item in items:
        name = item["scenario"]
        spec = registry["scenarios"][name]
        # Nearby requirements are review obligations. An approval read does
        # not satisfy the ASVS recovery-object requirement on its own.
        item.update(controls=spec["controls"], attack_paths=spec["attack_paths"],
                    related_requirements=[f"v{EDITION}-{code}" for code, _, _, names, *_ in MAPPING
                                          if name in names], assessment="NOT_ASSESSED",
                    invariant=FIXTURES[name][2] if name in FIXTURES else None)
    missing = sorted(OBSERVATIONS.keys() - {i["scenario"] for i in items})
    clean = all(i["cleanup"] == "PASS" for i in items)
    return dict(owner="pytest", receipt=key, kind="PRODUCT_FIXTURE", observations=items,
                registry=digest(registry["hashes"]), mapping=registry["mapping"],
                missing=missing, original_failure=next((r["case"] for r in rows if r["status"] == "FAIL"), None),
                status="FAIL" if failed else "OBSERVED" if not missing and all(r["status"] == "PASS" for r in rows)
                and all(i["status"] == "OBSERVED" for i in items)
                else "PARTIAL", cleanup="PASS" if clean else "UNKNOWN", assessment="NOT_ASSESSED",
                qualified=False, execution_authorization=False, comparison="UNSUPPORTED",
                attempts="INDEPENDENT_FIXTURES", native=None)


def isolated_recovery(raw, key, commit, tree):
    """A restart and a broker probe cannot establish exactly one business effect."""
    from assurance_experiments import EXPERIMENTS, interpret
    from assurance_inputs import isolated, cleanup_state
    from assurance_remote_cases import RECOVERY

    doc = parse_json(raw)
    isolated(doc, key)
    require(doc["candidate_sha"] == commit)
    binding = doc.get("isolation_observation_v1")
    if binding is None:
        return dict(binding="UNOBSERVED", effects="UNKNOWN", experiments={}, next="RETAIN_INCOMPLETE")
    require(doc["repository"] == "dexter-lab-ctrl/pocket-lab-lite" and type(doc["schema_version"]) is int
            and utc(doc["started_at"]) <= utc(doc["finished_at"]) <= datetime.now(timezone.utc))
    require(set(binding) == {"state", "receipt", "broker_owned"} and DIGEST.fullmatch(binding["state"])
            and type(binding["broker_owned"]) is bool)
    facts = {k: doc[k] for k in ("run_id", "candidate_sha", "qualification_mode",
             "isolation_preflight", "process_provenance", "candidate_components", "auth_profile",
             "endpoint_classes", "scenarios", "started_at", "finished_at", "status")}
    require(binding["receipt"] == digest([binding["state"], binding["broker_owned"], facts]))
    auth, scenarios = doc["auth_profile"], doc["scenarios"]
    require(doc["endpoint_classes"] == dict(api="https_loopback", opa="http_loopback",
                                           nats="nats_loopback", webdav="https_loopback"))
    require(all(doc["candidate_components"].get(k) == commit
                for k in ("fastapi", "worker", "node_agent", "supervisor")))
    if auth.get("status") == "PASS":
        require(auth == scenarios.get("synthetic_authentication") and auth["profile"] == "security-assurance-runner"
                and auth["transport"] == "direct_loopback" and auth["owner_equivalent"] is False
                and auth["credential_values_excluded"] is True and auth["destructive"] is False)
    processes = doc["process_provenance"]
    owners = all(processes.get(role, {}).get(k) is True
                 for role in ("worker", "api", "node_agent", "supervisor")
                 for k in ("running", "owned", "source_tree_verified", "candidate_sha_bound"))
    broker = scenarios.get("isolated_nats_jetstream", {})
    steady = (owners and auth.get("status") == "PASS" and binding["broker_owned"]
              and all(processes.get("opa", {}).get(k) is True for k in ("running", "owned"))
              and broker.get("status") == "PASS" and broker.get("probe_stream_run_scoped") is True
              and broker.get("durable_consumer_redelivery") is True and broker.get("jetstream") is True)
    resources = scenarios.get("resource_budget", {})
    observed, budget = resources.get("observed", {}), resources.get("budget", {})
    limits = (("live_owned_processes", "max_live_owned_processes", 8),
              ("runtime_root_bytes", "max_root_bytes", 256 * 1024 * 1024),
              ("destination_bytes", "max_destination_bytes", 64 * 1024 * 1024))
    within = (resources.get("status") == "PASS" and budget.get("measurement") == "point_in_time_before_cleanup"
              and all(type(observed.get(k)) is int and type(budget.get(b)) is int
                      and 0 <= observed[k] <= budget[b] <= limit for k, b, limit in limits)
              and observed["live_owned_processes"] > 0)
    cleaned = cleanup_state(doc) == "PASS" and doc["cleanup"].get("synthetic_principals_revoked") is True
    experiments = {}
    for action in sorted({k for keys in RECOVERY.values() for k in keys if EXPERIMENTS[k][0]}):
        row = interpret(action, key, raw, doc, commit, tree)
        experiments[action] = dict(scenario=EXPERIMENTS[action][0], baseline=row["baseline"],
                                   terminal=row["scenario"]["status"], trace=row["trace"]["identity"],
                                   recovery=row["recovery"] if steady else "PARTIAL")
    complete = (steady and within and cleaned and outcome(doc["status"]) == "PASS"
                and all(r["recovery"] == "OBSERVED" for r in experiments.values()))
    return dict(binding=binding["receipt"], steady=steady, experiments=experiments,
                budget="POINT_IN_TIME" if within else "UNPROVEN", effects="UNKNOWN",
                cleanup="PASS" if cleaned else "PARTIAL", execution_authorization=False,
                next="REVIEW_OWNER_RECEIPT" if complete else "RETAIN_INCOMPLETE")
