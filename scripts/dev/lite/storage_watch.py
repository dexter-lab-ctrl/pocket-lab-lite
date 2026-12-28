"""Storage Watch v1. Advisory facts from one committed Observe publication."""
from dataclasses import dataclass
import re
import time

import dev_storage_policy as p
import storage_observations as history
from dev_storage_planning import now_utc

UNKNOWN, CLEAR, WARNING, CRITICAL = -1, 0, 1, 2
RULES = ("physical", "managed", "growth", "coverage", "recovery", "admission", "lifecycle")
HEX = re.compile("[0-9a-f]{64}")


@dataclass(frozen=True)
class Fact:
    rule: str
    level: int
    reason: str
    resource: str = "workspace"
    producer: str = ""
    value: int | None = None
    target: int | None = None

    def fingerprint(self, workspace):
        return p.digest(["storage-watch/v1", workspace, self.rule, self.resource, self.producer])


def binding(row):
    return p.digest([row[k] for k in ("workspace", "source", "policy_digest", "config_digest", "platform")])


def transition(old, fact, comparable):
    """A positive finding stands alone. Only comparable negative evidence closes it."""
    if fact.level < CLEAR:
        return "uncertain"
    if not old or old["state"] == "resolved":
        return ("recurrence" if old else "open") if fact.level else "silent"
    if fact.level > old["level"]:
        return "escalation"
    if fact.level == old["level"]:
        return "refresh"
    if not comparable or fact.level:
        return "uncertain" if not comparable else "refresh"
    return "resolution"


def growth(rows, current, budget):
    # Reuse Insights comparisons. Three consecutive UTC days with increases
    # spanning at least the existing high/low band qualify as material.
    from storage_insights import window
    unknown = Fact("growth", UNKNOWN, "WATCH_HISTORY_INSUFFICIENT")
    if not rows or rows[-1]["run_id"] != current["run_id"]:
        return unknown
    end = p.instant(current["observed_at"])
    report = window(rows, 3, end)
    samples = report["observations"]
    if (report["missing_days"] or not report["deltas"]["managed_bytes"]
            or any(p.instant(a["observed_at"]) >= p.instant(b["observed_at"]) for a, b in zip(samples, samples[1:]))
            or any(r["managed_bytes"] is None or r["coverage"] != "complete" or r["unresolved"]
                   or binding(r) != binding(current) for r in samples)
            or samples[-1]["managed_bytes"] != current["managed_bytes"]):
        return unknown
    daily = {r["observed_at"][:10]: r["managed_bytes"] for r in samples}
    a, b, c = (daily[d] for d in report["dates"])
    band = budget["managed_bytes"] * (budget["high_percent"] - budget["low_percent"])
    if a < b < c and (c - a) * 100 >= band:
        return Fact("growth", WARNING, "WATCH_SUSTAINED_GROWTH", value=c-a, target=(band+99)//100)
    return Fact("growth", CLEAR, "WATCH_GROWTH_STOPPED") if a >= b >= c else unknown


def conditions(summary, row, policy, context, previous):
    from dev_storage_maintenance import hysteresis
    budget = policy["budgets"]
    capacity = summary.get("capacity") or {}
    host = capacity.get("physical_host") or {}
    volume = context.get("volume")
    if (row["platform"] == "wsl2" and capacity.get("physical_host_status") == "current"
            and HEX.fullmatch(volume or "") and row["physical_bytes"] is not None):
        band = host["pressure"]
        level = {"critical": CRITICAL, "high": WARNING, "warning": WARNING,
                 "normal": CLEAR}.get(band, UNKNOWN)
        yield Fact("physical", level, "WATCH_HOST_" + band.upper(), volume,
                   value=row["physical_bytes"], target=budget[
                       "host_emergency_bytes" if level == CRITICAL else "host_preferred_bytes"])
    used = row["managed_bytes"]
    band = hysteresis(used, budget)
    high = budget["managed_bytes"] * budget["high_percent"]
    yield Fact("managed", {"high": WARNING, "low": CLEAR}.get(band, UNKNOWN),
               "WATCH_MANAGED_" + band.upper(), value=used, target=(high+99)//100)
    if used is not None:
        yield Fact("coverage", CLEAR, "WATCH_COVERAGE_COMPLETE")
    elif previous and previous["binding"] == binding(row) and (
            previous["complete"] or previous["lost"]):
        yield Fact("coverage", WARNING, "WATCH_COVERAGE_LOST")
    try:
        yield growth(context.get("rows"), row, budget)
    except Exception:
        yield Fact("growth", UNKNOWN, "WATCH_HISTORY_INVALID")
    yield from context.get("additional", ())


def recovery(root, row, context, policy):
    """Correlate exact slots. A running producer alone is never an interruption."""
    import dev_storage_reservation as slots
    from dev_storage_p5_recovery import inspect
    status = inspect(root)
    token = status.get("reservation_id", "")
    producer = status.get("producer_id")
    if (producer not in slots.CANONICAL_PRODUCERS.values() or not re.fullmatch("[0-9a-f]{32}", token)
            or status.get("execution_authorization") is not False):
        return
    resource = p.digest(["reservation", token])
    state = status["status"]
    if state in {"completed", "abandoned", "retained_incomplete"}:
        for rule in ("recovery", "admission"):
            yield Fact(rule, CLEAR, "WATCH_SLOT_SETTLED", resource, producer)
        return
    if state in {"stopped_incomplete", "terminal_ready"}:
        yield Fact("recovery", CRITICAL, status["reason_codes"][0], resource, producer)
    if state not in {"active", "stopped_incomplete", "terminal_ready"}:
        return
    with slots.gate(root, shared=True) as (fd, workspace):
        active = slots.current(fd, workspace)
    if (not active or workspace != row["workspace"] or active["reservation_id"] != token
            or active["state"] != "active" or active["source_head"] != row["source"]["head"]
            or active["source_tree"] != row["source"]["tree"] or active["producer_id"] != producer
            or active["policy_digest"] != p.digest(policy)
            or p.instant(active["created_at"]) > p.instant(row["observed_at"])
            or slots.PEAKS.get(active["producer"]) != (active["peak_bytes"], active["peak_inodes"])):
        return
    code = reserve_failure(active, row, context, policy["budgets"])
    if code:
        yield Fact("admission", CRITICAL, code, resource, producer)


def reserve_failure(active, row, context, budget):
    """Only exact applicable measured boundaries can prove a full-peak shortfall."""
    from dev_storage_reservation import standard_admission, reserve_floor
    peak = active["peak_bytes"]
    if (row["platform"] == "wsl2" and row["physical_bytes"] is not None
            and HEX.fullmatch(context.get("volume") or "") and row["physical_bytes"] - peak < budget["host_emergency_bytes"]):
        return "P5_PHYSICAL_CAPACITY_INSUFFICIENT"
    for key, sample in context.get("devices", ()):
        if (key not in active["filesystems"] or not sample or sample["confidence"] != "verified"
                or sample["measurement_status"] != "current" or sample["observed_at"] != row["observed_at"]
                or not sample["inode_total"] or sample["inode_free"] is None):
            continue
        try:
            standard_admission([dict(filesystem_identity=key, free_bytes=sample["free_bytes"],
                                     free_inodes=sample["inode_free"])],
                               required_bytes=peak, required_inodes=active["peak_inodes"],
                               protected_free_bytes=reserve_floor(budget, peak, row["platform"]),
                               protected_free_inodes=(sample["inode_total"] * budget["inode_min_free_percent"] + 99)//100)
        except p.PolicyError as exc:
            if str(exc) in {"P4_ACCOUNTING_ENFORCEMENT_STANDARD_BYTES_INSUFFICIENT",
                            "P4_ACCOUNTING_ENFORCEMENT_STANDARD_INODES_INSUFFICIENT"}:
                return str(exc)


def supplement(root, row, context, policy):
    from dev_storage_observation import budget
    from dev_storage_receipts import open_store, lock
    with budget(time.monotonic() + 0.7):
        try:
            with open_store(root) as store, lock(store.domain, shared=True):
                store.require_clear()
        except p.PolicyError as exc:
            if str(exc) == "P3_UNRESOLVED_OPERATION":
                yield Fact("lifecycle", CRITICAL, str(exc))
        except OSError:
            pass
        else:
            yield Fact("lifecycle", CLEAR, "P3_FENCE_CLEAR")
        yield from recovery(root, row, context, policy)


def publish(root, summary, context, policy, workspace, digest, config):
    from dev_storage_maintenance import git
    from storage_watch_db import record
    from dev_storage_observation import budget
    with budget(time.monotonic() + 0.7):
        source = {"head": git(root, "rev-parse", "HEAD"), "tree": git(root, "rev-parse", "HEAD^{tree}")}
    row = history.compact(summary)
    if (summary["mode"] != "observe" or summary["freshness"] != "current"
            or not history.valid(row, workspace) or row["policy_digest"] != digest
            or row["config_digest"] != p.digest(config)
            or not p.fresh(row["observed_at"], p.instant(now_utc()), policy["evidence_max_age_seconds"])
            or row["source"] != source):
        return "WATCH_EVIDENCE_INCOMPATIBLE"
    context["additional"] = []
    try:
        context["additional"].extend(supplement(root, row, context, policy))
    except Exception:
        context["partial"] = True
    with budget(time.monotonic() + 1.5):
        result = record(root, row, lambda previous: conditions(summary, row, policy, context, previous))
    if result == "recorded":
        from storage_watch_delivery import dispatch
        dispatch(root, row)
    return "WATCH_SUPPLEMENT_UNAVAILABLE" if context.get("partial") else result
