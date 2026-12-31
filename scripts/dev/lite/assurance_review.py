"""An immutable view of a supplied private note chain. No authenticated Owner route."""
from __future__ import annotations

from datetime import datetime, timezone

from assurance_inputs import parse_json, read_owned
from assurance_plan import schema
from assurance_results import adapt
from assurance_security import utc
from assurance_source import digest
from assurance_trace import require

TRANSITIONS = {
    "OPEN": ("UNDER_REVIEW",),
    "REOPENED": ("UNDER_REVIEW",),
    "UNDER_REVIEW": ("CONFIRMED", "NOT_AFFECTED", "DEFERRED"),
    "CONFIRMED": ("REMEDIATION_PLANNED", "EXCEPTION_PROPOSED", "DEFERRED"),
    "REMEDIATION_PLANNED": ("FIX_PROPOSED", "DEFERRED"),
    "FIX_PROPOSED": ("REOPENED",),
    "DEFERRED": ("REOPENED",),
    "NOT_AFFECTED": ("REOPENED",),
    "EXCEPTION_PROPOSED": ("REOPENED",),
}


def binding(report, key):
    require(key in report["groups"])
    return digest([report["scope"], key, report["groups"][key], report["assessment"]["mapping"]])


def retest(root, proposed, current):
    tests = proposed["tests"]
    if not tests or tests["positive"] == tests["negative"]:
        return False
    raw = read_owned(root, "validation", tests["receipt"])
    proof = adapt(root, "validation", tests["receipt"], raw)
    meta = proof["meta"]
    selected = [c for c in parse_json(raw)["commands"]
                if digest(c["name"]) in (tests["positive"], tests["negative"])]
    if len(selected) != 2 or not all(
            c.get("p4_source_identity_stable") is True and c.get("p4_source_tree") == current["tree"]
            and c.get("source_commit") == proposed["fix"] for c in selected):
        return False
    return (meta["commit"] == proposed["fix"] == current["commit"] and
            meta["tree"] == current["tree"] and meta["tree"] is not None and
            all(proof["cases"].get(tests[k], {}).get("first") == "PASS" and
                proof["cases"][tests[k]]["attempts"] == 1 for k in ("positive", "negative")))


def review(root, note, origin, current, changes):
    schema(root, "review", note)
    key = note["group"]
    require(note["scope"] == binding(origin, key))
    state, previous, expires = "OPEN", None, None
    clock = datetime.now(timezone.utc)
    created = utc(origin["scope"]["completed"])
    history = []
    for event in note["events"]:
        new = event["state"]
        require(new in TRANSITIONS[state] and event["previous"] == previous)
        require(created <= utc(event["created"]) <= clock)
        created = utc(event["created"])
        if expires and expires <= created:
            require(new == "REOPENED")
        expires = utc(event["expires"]) if event["expires"] else None
        if new in ("EXCEPTION_PROPOSED", "DEFERRED", "NOT_AFFECTED"):
            require(expires and expires > created and event["evidence"] != origin["scope"]["receipt"])
        else:
            require(expires is None)
        if new == "NOT_AFFECTED":
            require(event["reason"] in ("VERSION_EXCLUDED", "FEATURE_DISABLED"))
        if new == "EXCEPTION_PROPOSED":
            require(event["reason"] == "COMPENSATING_CONTROL")
        if new == "FIX_PROPOSED":
            require(event["fix"] and event["fix"] != origin["scope"]["commit"]
                    and event["tests"] and event["reason"] == "RETEST")
        else:
            require(event["fix"] is None and event["tests"] is None)
        previous = digest([note["scope"], event])
        state = new
        history.append(dict(id=previous, state=state, at=event["created"], reason=event["reason"]))
    reason = "UNSIGNED_PROPOSAL"
    if expires and expires <= clock:
        state, reason = "REOPENED", "EXPIRED"
    elif current["scope"]["receipt"] != origin["scope"]["receipt"]:
        change = changes.get(key, {}).get("state")
        if (state == "FIX_PROPOSED" and change == "RESOLVED"
                and created <= utc(current["scope"]["completed"]) and retest(root, event, current["scope"])):
            state, reason = "VERIFIED_RESOLVED", "STATIC_COORDINATE_AND_REFERENCED_CASES_ONLY"
        else:
            state, reason = "REOPENED", "SCOPE_CHANGED"
    return dict(group=key, state=state, reason=reason, history=history, advisory=True,
                approved=False, applicability="UNKNOWN", execution_authorization=False)
