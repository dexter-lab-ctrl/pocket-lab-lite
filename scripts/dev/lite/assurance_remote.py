"""Remote intent and evidence prerequisites. No dispatch or permission from a document."""
from __future__ import annotations

from assurance_catalog import CONTROLLER, LANES
from assurance_contract import require
from assurance_experiments import STOP
from assurance_plan import INVALID, schema
from assurance_source import canonical, digest, read

# Target, perspective, existing catalog owner, tier, identity, disposal/evidence owner.
PERSPECTIVES = {
    "S1": ("checkout", "source", "supply", "L1", "developer", "toolchain"),
    "S2": ("termux", "caddy-tls", "ui-qualified", "L1", "ordinary-client", "browser"),
    "S3": ("termux", "signed-loopback", "security", "L1", "security-assurance-runner", "worker"),
    "S4": ("termux", "ordinary-workflow", "ui-qualified", "L2", "scoped-non-owner", "domain"),
    "S5": ("termux", "native-readback", "physical", "L1", "physical-owner", "physical"),
    "S6": ("disposable-devpc", "isolated", "isolated", "L3", "isolated-owner", "controller"),
}
REASONS = {
    "SOURCE_UNPROVEN": "Resolve the exact clean candidate and local base.",
    "OWNER_ONLY_DEFERRED": "Review identity, expiry, scope and receipts with the existing owner.",
    "FIXTURE_UNAVAILABLE": "Use the local fixture. Live preparation needs a scoped domain owner.",
    "ISOLATION_REQUIRED": "Use the existing disposable owner after separate admission.",
    "DEVICE_UNOBSERVED": "Obtain an approved physical observation. Connectivity cannot identify a device.",
    "CAPACITY_UNPROVEN": "Check full peak, inodes, accounting and physical reserve with Storage Doctor.",
    "CLAIM_UNPROVEN": "Only the producer can acquire or settle a scoped reservation.",
    "TOOL_UNOBSERVED": "Review applicable pinned tool receipts with the Dev-PC owner.",
    "EVIDENCE_INCOMPLETE": "Preserve original attempts and obtain owner readback.",
    "RECOVERY_REQUIRED": "Stop and retain evidence. Reconcile with the original owner before retrying.",
}
POLICY = "security/policies/opa/pocketlab/pocketlab.rego"
REQUIRED = ("baseline", "positive", "invariant", "after", "correlation", "terminal", "quiescence", "cleanup")


def perspective(key):
    require(key in PERSPECTIVES, "LANE_UNKNOWN")
    target, route, catalog_id, tier, principal, custody = PERSPECTIVES[key]
    lane = next(item for item in LANES if item.id == catalog_id)
    return dict(id=key, target=target, route=route, owner=lane.task, tier=tier,
                identity=principal, custody=custody, version=1)


def selected(reg, suite):
    require(suite in {"smoke", "standard", "deep", "adversarial"}, "SUITE_UNKNOWN")
    profile = reg["suites"][suite]
    ids = [*profile["scenarios"], *profile.get("external_scenarios", [])]
    require(set(profile["allowed_safety_classes"]) == {"PASSIVE", "SAFE_ACTIVE"}
            and 0 < len(ids) <= 128 and len(ids) == len(set(ids))
            and set(ids) <= reg["scenarios"].keys(), "REGISTRY_INVALID")
    for name in ids:
        row = reg["scenarios"][name]
        require(row["safety_class"] in profile["allowed_safety_classes"]
                and set(row.get("evidence_tools", [])) <= reg["tools"].keys(), "REGISTRY_INVALID")
    return sorted(ids)


def intent(root, plan, reg, suite, lane, scenarios, *, controller=None):
    """A single perspective of a suite. Other perspectives need separate evidence."""
    from assurance_remote_cases import coverage
    p = perspective(lane)
    src = plan["source"]
    require(plan["intent"] == "qualification" and plan["execution_authorization"] is False
            and src["workspace_state"] == "CLEAN" and src["checkout"] == "MATCH"
            and src["base_commit"] and not INVALID.intersection(plan["uncertainties"])
            and digest({k: v for k, v in plan.items() if k != "plan_id"}) == plan["plan_id"],
            "SOURCE_UNPROVEN")
    require(scenarios and scenarios == sorted(set(scenarios))
            and set(scenarios) <= set(selected(reg, suite)), "SCENARIO_UNKNOWN")
    applicable = {row["id"] for row in coverage(reg, suite, lane)}
    require(set(scenarios) <= applicable, "PERSPECTIVE_MISMATCH")
    if controller is not None:
        schema(root, "contract", controller)
        require(lane == "S6" and controller["source"] == src and controller["plan_id"] == plan["plan_id"]
                and controller["execution_authorization"] is False
                and controller["contract_id"] == digest({k: v for k, v in controller.items()
                                                         if k != "contract_id"}), "CONTRACT_STALE")
    payload = dict(schema_version="assurance-remote/v1", commit=src["candidate_commit"],
                   tree=src["candidate_tree"], plan=plan["plan_id"], registry=digest(reg["hashes"]),
                   mapping=reg["mapping"], policy_source=digest(read(root, POLICY)),
                   controller=controller["contract_id"] if controller else None,
                   suite=suite, perspective=p, scenarios=scenarios,
                   purpose="security.assurance", approval="NOT_ISSUED", execution_authorization=False,
                   concurrency=1, seconds=reg["suites"][suite]["maximum_seconds"],
                   evidence=list(REQUIRED), stop=list(STOP), retention="original-owner")
    value = dict(payload, intent_id=digest(payload))
    schema(root, "remote", value)
    return value


def reconcile(root, supplied, plan, reg, suite, lane, scenarios, *, controller=None):
    """Rebuild with owner-selected inputs, never derive expected scope from a receipt."""
    expected = intent(root, plan, reg, suite, lane, scenarios, controller=controller)
    require(canonical(supplied) == canonical(expected), "CONTRACT_STALE")
    return expected


def resource_gaps(cap, platform):
    # Controller peak is a planning reference, never a substitute claim for a tool.
    from assurance_edge import concerns
    issues = concerns(cap, platform)
    if (issues or platform not in {"linux", "wsl2"} or cap["producer"] != CONTROLLER
            or not cap["boundaries"] or any(type(cap[k]) is not int or cap[k] <= 0
                                            for k in ("peak_bytes", "peak_inodes"))):
        return ["CAPACITY_UNPROVEN", "CLAIM_UNPROVEN"]
    def enough(row, field, peak):
        free, reserve = row.get("free_" + field), row.get("reserve_" + field)
        return type(free) is int and type(reserve) is int and reserve >= 0 and free >= peak + reserve
    disks = [row for row in cap["boundaries"] if row["boundary"] == "filesystem"]
    if (not disks or not all(enough(row, "bytes", cap["peak_bytes"]) for row in cap["boundaries"])
            or not all(enough(row, "inodes", cap["peak_inodes"]) for row in disks)):
        return ["CAPACITY_UNPROVEN", "CLAIM_UNPROVEN"]
    return ["CLAIM_UNPROVEN"]


def controller_binding(root, value, proposal, run):
    """Read back the real M03 slot, R03 scope and R04 transaction. Never reserve."""
    from assurance_contract import revalidate
    schema(root, "remote", value)
    require(value["intent_id"] == digest({k: v for k, v in value.items() if k != "intent_id"})
            and value["perspective"] == perspective("S6") and value["controller"] == proposal["contract_id"]
            and value["plan"] == proposal["plan_id"] and value["commit"] == proposal["source"]["candidate_commit"]
            and value["tree"] == proposal["source"]["candidate_tree"], "CONTRACT_STALE")
    require(canonical(run["assurance"]["proposal"]) == canonical(proposal), "CONTRACT_STALE")
    revalidate(root, run)
    return dict(reservation=run["assurance"]["reservation_digest"], owner=run["assurance"]["owner_digest"],
                coordination=run["assurance"]["coordination_digest"], execution_authorization=False)
