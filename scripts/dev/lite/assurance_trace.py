"""Attempt-local, disposable diagnostic capture. Never import this in the application."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import re
import time

from assurance_source import SHA, DIGEST, canonical, digest
from redaction_check import PATTERNS

# rank, source, safe join operands. No joins on time or arbitrary JSON keys.
LAYERS = {
    "runner": ("fixture", "case"),
    "browser": ("playwright", "case step request_id"),
    "api": ("fastapi", "request_id operation_id command_id trace_id route status_code"),
    "policy": ("opa", "request_id decision_id revision reason_code"),
    "command": ("nats", "command_id operation_id trace_id"),
    "event": ("nats", "event_id command_id trace_id generation"),
    "worker": ("worker", "command_id event_id delivery"),
    "agent": ("node-agent", "command_id event_id delivery"),
    "supervisor": ("supervisor", "operation_id"),
    "ack": ("jetstream", "command_id event_id delivery"),
    "journal": ("sqlite", "operation_id event_id generation"),
    "projection": ("prepared-read", "operation_id event_id generation"),
    "assertion": ("consumer", "generation case step expected observed"),
    "recovery": ("owner", "operation_id"),
    "cleanup": ("owner", "case operation_id"),
}
LINKS = {
    "browser": (("runner", "case"),),
    "api": (("browser", "request_id"),),
    "policy": (("api", "request_id"),),
    "command": (("api", "command_id"), ("api", "operation_id")),
    "event": (("command", "command_id"), ("command", "trace_id")),
    "worker": (("command", "command_id"), ("event", "event_id")),
    "agent": (("command", "command_id"), ("event", "event_id")),
    "ack": (("worker", "event_id delivery"), ("agent", "event_id delivery")),
    "journal": (("event", "event_id"), ("api", "operation_id")),
    "projection": (("journal", "operation_id generation"), ("event", "event_id")),
    "assertion": (("projection", "generation"), ("browser", "case step")),
    "recovery": (("journal", "operation_id"),),
    "cleanup": (("runner", "case"),),
}
STATES = ("PASS", "FAIL", "OBSERVED", "BLOCKED", "PARTIAL", "SKIPPED", "DEFERRED",
          "INTERRUPTED", "NOT_ASSESSED", "UNKNOWN", "RUNNING", "PREPARED", "AWAITING_OPERATOR")
REASONS = ("ASSERTION", "DENIED", "REPLAY", "MISSING", "TIMEOUT", "CONFLICT", "INVALID",
           "INTERRUPTED", "UNKNOWN", "RETRY", "REFUSED", "CHECKPOINT", "UNAVAILABLE")
LIMIT = 128
CURRENT = ContextVar("assurance_capture", default=None)


def require(condition):
    if not condition:
        raise ValueError("EVIDENCE_INVALID")


def opaque(value):
    require(type(value) in (str, int) and 0 < len(str(value)) <= 512)
    return digest(value)


def guarded(value):
    raw = canonical(value)
    require(len(raw) <= 240_000 and not any(p.search(raw.decode()) for p in PATTERNS.values()))
    return value


@dataclass(frozen=True)
class Scope:
    run: str
    case: str
    attempt: int
    owner: str
    target: str
    commit: str | None
    tree: str | None
    receipt: str
    contract: str | None = None
    plan: str | None = None

    def __post_init__(self):
        require(re.fullmatch(r"[a-f0-9]{24}|[a-f0-9]{64}", self.run))
        require(self.owner in ("fixture", "controller", "playwright", "isolated", "invariants", "resilience"))
        require(self.target in ("disposable", "mocked", "fixture", "unknown", "live-report"))
        require(type(self.attempt) is int and 1 <= self.attempt <= 32)
        require(DIGEST.fullmatch(self.case) and DIGEST.fullmatch(self.receipt))
        require(all(v is None or SHA.fullmatch(v) for v in (self.commit, self.tree)))
        require(all(v is None or DIGEST.fullmatch(v) for v in (self.plan, self.contract)))


@dataclass(frozen=True)
class Capture:
    scope: Scope
    stages: tuple
    start: int
    nodes: tuple = ()
    rejected: int = 0
    truncated: bool = False


@contextmanager
def capture(scope, stages=tuple(LAYERS)):
    require(isinstance(scope, Scope) and 0 < len(stages) <= len(LAYERS) and set(stages) <= LAYERS.keys())
    token = CURRENT.set(Capture(scope, tuple(dict.fromkeys(stages)), time.monotonic_ns()))
    try:
        yield scope
    finally:
        CURRENT.reset(token)


def observe(scope, stage, status="OBSERVED", *, reason="UNKNOWN", wall=None,
            elapsed=False, duration_ms=None, artifacts=(), **fields):
    """Capture failure is diagnostic only. Even copied async contexts never share a list."""
    state = CURRENT.get()
    if state is None:
        return False
    if len(state.nodes) >= LIMIT or time.monotonic_ns() - state.start > 2_000_000_000:
        CURRENT.set(replace(state, truncated=True))
        return False
    try:
        require(state.scope == scope and stage in state.stages and status in STATES and reason in REASONS)
        require(set(fields) <= set(LAYERS[stage][1].split()))
        require(duration_ms is None or type(duration_ms) is int and 0 <= duration_ms <= 86_400_000)
        refs = {}
        for key, value in fields.items():
            if value is None:
                continue
            if key == "status_code":
                require(type(value) is int and 100 <= value <= 599)
                refs[key] = value
            elif key == "route":
                require(value in ("harness-session", "session-revoke", "status", "command-attention"))
                refs[key] = value
            elif key == "delivery":
                require(type(value) is int and 0 < value <= 1_000_000)
                refs[key] = value
            else:
                refs[key] = opaque(value)
        require(len(artifacts) <= 8 and set(artifacts) <= {"trace", "screenshot", "video"})
        stamp = None
        if wall is not None:
            require(isinstance(wall, str) and len(wall) <= 40)
            dt = datetime.fromisoformat(wall.replace("Z", "+00:00"))
            require(dt.tzinfo is not None)
            stamp = dt.astimezone(timezone.utc).isoformat(timespec="seconds")
        node = dict(stage=stage, owner=LAYERS[stage][0], status=status, reason=reason, refs=refs,
                    artifacts=sorted(set(artifacts)), ordinal=len(state.nodes), wall_utc=stamp,
                    clock="source-second-uncertain" if stamp else "unobserved",
                    elapsed_ms=(time.monotonic_ns() - state.start) // 1_000_000 if elapsed else None,
                    duration_ms=duration_ms)
        CURRENT.set(replace(state, nodes=(*state.nodes, node)))
        return True
    except Exception:
        CURRENT.set(replace(state, rejected=state.rejected + 1))
        return False


def policy_result(scope, request_id, decision):
    """Accept the policy consumer's normalized result only at the fixture call site."""
    try:
        require(scope.target == "fixture" and type(decision["allow"]) is bool and request_id is not None)
        require(decision["policy_revision"] and decision["reason_code"])
        return observe(scope, "policy", "OBSERVED" if decision["allow"] else "BLOCKED",
                       request_id=request_id, revision=decision["policy_revision"],
                       reason_code=decision["reason_code"], reason="UNKNOWN" if decision["allow"] else "DENIED")
    except Exception:
        return observe(scope, "policy", "INVALID_RECORD")


def envelope(scope, row):
    try:
        require(row.get("schema_version", 1) in (1, 2))
        event = row.get("event_id", row.get("id"))
        trace = row.get("correlation_id", row.get("trace_id"))
        require(event and row.get("id", event) == event and row.get("trace_id", trace) == trace)
        data = row.get("data") or {}
        return observe(scope, "event", wall=row.get("occurred_at", row.get("time")),
                       event_id=event, trace_id=trace, generation=row.get("generation"),
                       command_id=data.get("command_id"))
    except Exception:
        return observe(scope, "event", "INVALID_RECORD")


def relationship(node, nodes):
    candidates = {}
    for stage, keys in LINKS.get(node["stage"], ()):
        for other in nodes:
            if other["stage"] != stage:
                continue
            if all(k in node["refs"] and node["refs"][k] == other["refs"].get(k)
                   for k in keys.split()):
                candidates[other["id"]] = keys
    if len(candidates) == 1:
        parent, key = next(iter(candidates.items()))
        return dict(parent=parent, relation="shared-reference", basis=key)
    return dict(parent=None, relation="ambiguous" if candidates else "unobserved", basis=None)


def project(*, interrupted=False):
    state = CURRENT.get()
    require(state is not None)
    scope = vars(state.scope).copy()
    nodes = []
    for original in state.nodes:
        stable = {k: v for k, v in original.items() if k not in ("wall_utc", "elapsed_ms", "duration_ms", "clock")}
        nodes.append(dict(original, id=digest([scope, stable])))
    for node in nodes:
        node.update(relationship(node, nodes))
    missing = [s for s in state.stages if not any(n["stage"] == s for n in nodes)]
    gaps = [n["ordinal"] for n in nodes if n["stage"] in LINKS and not n["parent"]]
    incomplete = bool(gaps or missing or state.rejected or state.truncated or interrupted or
                      not scope["commit"] or not scope["tree"] or any(
                          n["status"] in ("DEFERRED", "UNKNOWN", "PARTIAL", "INTERRUPTED", "RUNNING")
                          for n in nodes))
    return guarded(dict(schema_version="assurance-trace/v1", scope=scope, stages=list(state.stages),
                        nodes=nodes, missing=missing, gaps=gaps, rejected=state.rejected,
                        truncated=state.truncated, interrupted=interrupted,
                        identity=digest([scope, [n["id"] for n in nodes], missing, gaps,
                                         state.rejected, state.truncated, interrupted]),
                        completeness="PARTIAL" if incomplete else "OBSERVED_SCOPE",
                        execution_authorization=False))


def snapshot(**kwargs):
    """Use inside exception handlers without replacing an original assertion or cancellation."""
    try:
        return project(**kwargs)
    except Exception:
        return None


def restore_fixture(root, scope, identity, value):
    """Rebuild a typed local pytest observation. Never render free-form property content."""
    return _restore(root, scope, identity, value, tuple(LAYERS))


PRODUCT_STAGES = ("runner", "assertion", "cleanup")


def restore_product(root, scope, value):
    """Only the local product fixture may use this narrower capture."""
    require(scope.owner == "fixture" and isinstance(value, dict))
    return _restore(root, scope, value["identity"], value, PRODUCT_STAGES)


def _restore(root, scope, identity, value, stages):
    from assurance_plan import schema
    schema(root, "trace", value)
    require(value["scope"] == vars(scope) and identity == value["identity"])
    require(value["stages"] == list(stages) and scope.target == "fixture")
    base = []
    for ordinal, item in enumerate(value["nodes"]):
        owner, fields = LAYERS[item["stage"]]
        require(item["ordinal"] == ordinal and item["owner"] == owner)
        require(set(item["refs"]) <= set(fields.split()))
        stamp = item["wall_utc"]
        if stamp is not None:
            require(datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat(timespec="seconds") == stamp)
        base.append({k: v for k, v in item.items() if k not in ("id", "parent", "relation", "basis")})
    state = Capture(scope, stages, time.monotonic_ns(), tuple(base), value["rejected"], value["truncated"])
    token = CURRENT.set(state)
    try:
        expected = project(interrupted=value["interrupted"])
        require(canonical(value) == canonical(expected))
        return expected
    finally:
        CURRENT.reset(token)
